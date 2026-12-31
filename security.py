"""Security helpers for Miso Gallery."""

from __future__ import annotations

import json
import logging
import os
import secrets
import time
from dataclasses import dataclass
from functools import wraps
from ipaddress import ip_address, ip_network
from threading import Lock
from typing import Any, NamedTuple

from flask import g, jsonify, request, session

try:
    import redis
except ImportError:  # pragma: no cover - optional dependency in some environments
    redis = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RateLimitConfig:
    max_requests: int
    window: int


def _to_positive_int(value: Any, fallback: int) -> int:
    """Parse a positive integer, returning ``fallback`` on garbage or non-positive input."""
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return fallback
    return parsed if parsed > 0 else fallback


def _env_int(name: str, default: int, *, minimum: int = 1) -> int:
    """Return an env var as an int, falling back to ``default`` with a warning on invalid input."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        parsed = int(raw)
    except ValueError:
        logger.warning("Invalid %s=%r; using default %d", name, raw, default)
        return default
    if parsed < minimum:
        logger.warning("Invalid %s=%r (below minimum %d); using default %d", name, raw, minimum, default)
        return default
    return parsed


def _load_route_overrides() -> dict[str, RateLimitConfig]:
    """Load endpoint-specific rate limit overrides from RATE_LIMIT_ROUTE_LIMITS.

    Expected format:
      {"auth": {"max_requests": 5, "window": 300}, "thumb": {"max_requests": 200, "window": 60}}
    """

    raw = os.environ.get("RATE_LIMIT_ROUTE_LIMITS", "").strip()
    if not raw:
        return {}

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Invalid RATE_LIMIT_ROUTE_LIMITS JSON; using decorator defaults")
        return {}

    if not isinstance(parsed, dict):
        logger.warning("RATE_LIMIT_ROUTE_LIMITS must be a JSON object; using decorator defaults")
        return {}

    overrides: dict[str, RateLimitConfig] = {}
    for endpoint, values in parsed.items():
        if not isinstance(endpoint, str) or not endpoint:
            continue
        if not isinstance(values, dict):
            continue

        max_requests = _to_positive_int(values.get("max_requests"), 0)
        window = _to_positive_int(values.get("window"), 0)
        if max_requests > 0 and window > 0:
            overrides[endpoint] = RateLimitConfig(max_requests=max_requests, window=window)

    return overrides


INMEMORY_RATE_LIMIT_MAX_KEYS = _to_positive_int(
    os.environ.get("INMEMORY_RATE_LIMIT_MAX_KEYS"), 10000
)
INMEMORY_RATE_LIMIT_CLEANUP_INTERVAL = _to_positive_int(
    os.environ.get("INMEMORY_RATE_LIMIT_CLEANUP_INTERVAL"), 60
)


class InMemoryRateLimiter:
    """Fallback in-memory limiter (single-process only).

    The limiter keeps one sliding-window history per client-IP/endpoint key.
    That key space is attacker-influenced, so the store is bounded:

    - Maximum cardinality: ``INMEMORY_RATE_LIMIT_MAX_KEYS`` tracked keys
      (default 10000), overridable with the same-named environment variable.
    - Cleanup interval: ``INMEMORY_RATE_LIMIT_CLEANUP_INTERVAL`` seconds
      (default 60). Expired histories are reclaimed on that cadence, and
      additionally whenever the store is at capacity (at most once per
      second), so expired room is normally reclaimed before a capacity
      decision; a brand-new key can still be denied for up to a second
      after room frees.
    - Overflow policy: expired entries are reclaimed first; tracked keys are
      never evicted (evicting a live key would reset its remaining quota and
      hand out extra retries); a brand-new key is denied (fail closed) while
      the store is at capacity.
    """

    class _Entry(NamedTuple):
        """Tracked key state: its pruned request history plus the timestamp at
        which that whole history becomes fully expired."""

        history: list[float]
        expires_at: float

    # A full store is attacker-reachable, so capacity-triggered sweeps are
    # spaced out: without this floor every request would rescan the whole
    # store once the cap is reached.
    _CAPACITY_SWEEP_MIN_INTERVAL = 1.0

    def __init__(
        self,
        max_keys: int | None = None,
        cleanup_interval: int | None = None,
    ) -> None:
        # Module globals are read at construction time so tests can patch them.
        resolved_max_keys = (
            INMEMORY_RATE_LIMIT_MAX_KEYS if max_keys is None else max_keys
        )
        resolved_interval = (
            INMEMORY_RATE_LIMIT_CLEANUP_INTERVAL
            if cleanup_interval is None
            else cleanup_interval
        )
        self._max_keys = _to_positive_int(resolved_max_keys, 1)
        self._cleanup_interval = _to_positive_int(resolved_interval, 1)
        self._storage: dict[str, InMemoryRateLimiter._Entry] = {}
        self._lock = Lock()
        self._last_cleanup = 0.0
        self._last_capacity_sweep = 0.0
        self._last_overflow_log = 0.0

    def allow(self, key: str, max_requests: int, window: int) -> bool:
        now = time.time()
        with self._lock:
            self._reclaim_expired(now)

            tracked = key in self._storage
            if not tracked and len(self._storage) >= self._max_keys:
                # Capacity reached: fail closed for brand-new keys. Tracked
                # keys keep their exact sliding-window limit; evicting a live
                # key would silently grant it extra retries.
                self._log_overflow(now)
                return False

            entry = self._storage.get(key)
            history = [
                ts for ts in (entry.history if entry is not None else [])
                if now - ts < window
            ]
            if len(history) >= max_requests:
                expires_at = self._expiry(history, now, window)
                self._storage[key] = self._Entry(history, expires_at)
                return False
            history.append(now)
            self._storage[key] = self._Entry(history, now + window)
            return True

    def reset(self) -> None:
        """Clear all rate-limit state (for testing)."""
        with self._lock:
            self._storage.clear()
            self._last_cleanup = 0.0
            self._last_capacity_sweep = 0.0
            self._last_overflow_log = 0.0

    def _reclaim_expired(self, now: float) -> None:
        """Drop tracked keys whose whole history has expired.

        Only fully expired entries are removed, so reclaiming them cannot
        weaken any limit. Runs on the cleanup interval and, when the store is
        at capacity, at most once per second, so expired room is reclaimed
        before a capacity decision (a brand-new key can still be denied for
        up to a second after room frees). Must be called with ``self._lock``
        held.
        """
        interval_elapsed = now - self._last_cleanup >= self._cleanup_interval
        at_capacity = len(self._storage) >= self._max_keys
        capacity_due = (
            at_capacity
            and now - self._last_capacity_sweep >= self._CAPACITY_SWEEP_MIN_INTERVAL
        )
        if not (interval_elapsed or capacity_due):
            return

        expired = [
            key
            for key, entry in self._storage.items()
            if entry.expires_at <= now
        ]
        for key in expired:
            del self._storage[key]
        self._last_cleanup = now
        if at_capacity:
            self._last_capacity_sweep = now

    @staticmethod
    def _expiry(history: list[float], now: float, window: int) -> float:
        """Return the time at which ``history`` is fully expired."""
        if not history:
            return now
        return max(history) + window

    def _log_overflow(self, now: float) -> None:
        """Warn (throttled) that new keys are denied at capacity."""
        if now - self._last_overflow_log < self._cleanup_interval:
            return
        self._last_overflow_log = now
        logger.warning(
            "In-memory rate limiter reached its key cap (%d); denying new keys "
            "until expired entries are reclaimed.",
            self._max_keys,
        )


class RedisRateLimiter:
    """Redis/Dragonfly-backed limiter using a sorted-set sliding window."""

    LUA_SCRIPT = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local max_requests = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
local count = redis.call('ZCARD', key)
if count >= max_requests then
  return 0
end

redis.call('ZADD', key, now, member)
redis.call('EXPIRE', key, math.ceil(window))
return 1
"""

    def __init__(self, redis_url: str, prefix: str) -> None:
        if redis is None:  # pragma: no cover
            raise RuntimeError("redis package not installed")

        self._client = redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=1,
            health_check_interval=30,
        )
        self._prefix = prefix
        self._script = self._client.register_script(self.LUA_SCRIPT)
        self._client.ping()

    def allow(self, key: str, max_requests: int, window: int) -> bool:
        now = time.time()
        redis_key = f"{self._prefix}:{key}"
        member = f"{now}:{secrets.token_hex(8)}"
        allowed = self._script(keys=[redis_key], args=[now, window, max_requests, member])
        return bool(int(allowed))


FALLBACK_LIMITER = InMemoryRateLimiter()


# Lazy-loaded route overrides and primary limiter so that:
# - tests can inject mock limiters without module-level patching
# - environment changes can be picked up via refresh_route_overrides() / refresh_primary_limiter()
_route_limit_overrides: dict[str, RateLimitConfig] | None = None
_primary_limiter: RedisRateLimiter | InMemoryRateLimiter | None = None


def _allow_inmemory_opt_in() -> bool:
    """True when the operator explicitly opted in to the per-process in-memory limiter."""
    return os.environ.get("ALLOW_INMEMORY_RATE_LIMIT", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def _build_primary_limiter() -> RedisRateLimiter | InMemoryRateLimiter:
    redis_url = os.environ.get("RATE_LIMIT_REDIS_URL") or os.environ.get("REDIS_URL")
    redis_prefix = os.environ.get("RATE_LIMIT_PREFIX", "miso-gallery:ratelimit")

    if not redis_url:
        # SECURITY: an in-memory limiter is per-process. With WEB_CONCURRENCY > 1 the
        # effective rate-limit quota is multiplied by the worker count, silently
        # weakening brute-force and webhook protection. Refuse to start in any
        # deployment that looks production-shaped so the operator cannot ship the
        # weak default by accident. The explicit opt-out below is intended only for
        # local single-worker development (see entrypoint.sh / README).
        allow_inmemory = _allow_inmemory_opt_in()
        workers_raw = os.environ.get("WEB_CONCURRENCY", "").strip()
        workers = _to_positive_int(workers_raw, 1)
        multi_worker = workers > 1

        if allow_inmemory and not multi_worker:
            logger.warning(
                "ALLOW_INMEMORY_RATE_LIMIT=1 with WEB_CONCURRENCY=1; "
                "using in-memory rate limiter (single-process only)."
            )
            return FALLBACK_LIMITER

        if allow_inmemory and multi_worker:
            raise RuntimeError(
                "ALLOW_INMEMORY_RATE_LIMIT=1 is set but WEB_CONCURRENCY="
                f"{workers} > 1. The in-memory rate limiter is per-worker and would "
                "multiply the effective quota; set WEB_CONCURRENCY=1 or configure "
                "REDIS_URL / RATE_LIMIT_REDIS_URL."
            )

        raise RuntimeError(
            "No REDIS_URL or RATE_LIMIT_REDIS_URL configured. The in-memory rate "
            "limiter (security.py:InMemoryRateLimiter) is per-process and is NOT "
            "safe for multi-worker deployments -- with WEB_CONCURRENCY > 1 the "
            "effective request quota is multiplied by the worker count, weakening "
            "brute-force and webhook protection. Configure REDIS_URL (or "
            "RATE_LIMIT_REDIS_URL) before starting the app. For local development "
            "with a single worker, set ALLOW_INMEMORY_RATE_LIMIT=1 and "
            "WEB_CONCURRENCY=1."
        )

    try:
        limiter = RedisRateLimiter(redis_url=redis_url, prefix=redis_prefix)
        logger.info("Rate limiter backend: redis")
        return limiter
    except Exception as exc:
        # The Redis backend failed to initialize. Do NOT silently degrade to the
        # in-memory fallback: that is exactly the weak configuration this guard
        # is meant to stop. The operator must fix the Redis configuration or
        # explicitly opt out for a single-worker dev setup. The opt-in is honored
        # only when it is also safe (single worker), mirroring the no-Redis branch
        # above: at WEB_CONCURRENCY > 1 the per-process fallback would multiply
        # the effective quota by the worker count.
        allow_inmemory = _allow_inmemory_opt_in()
        workers = _to_positive_int(os.environ.get("WEB_CONCURRENCY", "").strip(), 1)

        if allow_inmemory and workers <= 1:
            logger.warning(
                "Failed to initialize Redis rate limiter (%s); "
                "ALLOW_INMEMORY_RATE_LIMIT=1 set with WEB_CONCURRENCY=1, "
                "using in-memory fallback (single-process only).",
                exc,
            )
            return FALLBACK_LIMITER

        if allow_inmemory and workers > 1:
            raise RuntimeError(
                f"Failed to initialize Redis rate limiter ({exc}) and "
                f"ALLOW_INMEMORY_RATE_LIMIT=1 is set but WEB_CONCURRENCY={workers} "
                "> 1. The in-memory fallback is per-worker and would multiply the "
                "effective quota; fix REDIS_URL / RATE_LIMIT_REDIS_URL, or set "
                "WEB_CONCURRENCY=1 for local development only."
            ) from exc

        raise RuntimeError(
            f"Failed to initialize Redis rate limiter ({exc}). Refusing to fall "
            "back to the per-process in-memory limiter because that is unsafe "
            "for multi-worker deployments. Fix REDIS_URL / "
            "RATE_LIMIT_REDIS_URL, or set ALLOW_INMEMORY_RATE_LIMIT=1 together "
            "with WEB_CONCURRENCY=1 for local development only."
        ) from exc


def get_route_limit_overrides() -> dict[str, RateLimitConfig]:
    """Return the current route limit overrides, loading lazily on first call."""
    global _route_limit_overrides
    if _route_limit_overrides is None:
        _route_limit_overrides = _load_route_overrides()
    return _route_limit_overrides


def refresh_route_overrides() -> dict[str, RateLimitConfig]:
    """Reload route limit overrides from the current environment."""
    global _route_limit_overrides
    _route_limit_overrides = _load_route_overrides()
    return _route_limit_overrides


def get_primary_limiter() -> RedisRateLimiter | InMemoryRateLimiter:
    """Return the primary rate limiter, building it lazily on first call."""
    global _primary_limiter
    if _primary_limiter is None:
        _primary_limiter = _build_primary_limiter()
    return _primary_limiter


def refresh_primary_limiter() -> RedisRateLimiter | InMemoryRateLimiter:
    """Rebuild the primary rate limiter from the current environment."""
    global _primary_limiter
    _primary_limiter = _build_primary_limiter()
    return _primary_limiter


def _is_trusted_source(source_addr: str | None) -> bool:
    """Check if the source address is a trusted proxy.

    Trusted sources are configured via the TRUSTED_PROXIES environment
    variable (comma-separated IPv4/IPv6 addresses or CIDR ranges).

    When TRUST_PROXY is set to "true" or "1", all sources are trusted
    (legacy/compatibility mode — not recommended for production).

    Returns True when:
      - TRUST_PROXY is enabled (legacy mode), or
      - source_addr matches a configured TRUSTED_PROXIES entry.
    """
    trust_all = os.environ.get("TRUST_PROXY", "").strip().lower()
    if trust_all in ("true", "1"):
        return True

    trusted_raw = os.environ.get("TRUSTED_PROXIES", "").strip()
    if not trusted_raw:
        return False

    if not source_addr:
        return False

    try:
        addr = ip_address(source_addr)
    except ValueError:
        return False

    for entry in trusted_raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        try:
            if "/" in entry:
                if addr in ip_network(entry, strict=False):
                    return True
            else:
                if addr == ip_address(entry):
                    return True
        except ValueError:
            continue

    return False


def _client_ip() -> str:
    """Return the client IP for rate-limiting.

    By default, uses request.remote_addr directly — X-Forwarded-For and
    CF-Connecting-IP are ignored unless the source is a configured trusted
    proxy (TRUSTED_PROXIES) or TRUST_PROXY is enabled.

    When TRUST_PROXY=true, forwarding headers are honoured (legacy mode).
    When TRUSTED_PROXIES is set, only requests from those IPs will have
    their forwarding headers trusted.

    Reverse-proxy deployment note:
      - If a reverse proxy terminates TLS and forwards the real client IP
        via X-Forwarded-For, add the proxy's address to TRUSTED_PROXIES.
        Example: TRUSTED_PROXIES=10.0.0.1,172.16.0.0/12
      - When behind a trusted proxy, ensure the proxy strips or overwrites
        X-Forwarded-For from untrusted sources to prevent spoofing.
      - Cloudflare users: set TRUSTED_PROXIES to Cloudflare's IP ranges
        (https://www.cloudflare.com/ips/) and enable TRUST_PROXY=true, or
        use CF-Connecting-IP which Cloudflare signs via their API.
    """
    source = request.remote_addr

    # Only honour forwarding headers from trusted sources
    if _is_trusted_source(source):
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            first = forwarded.split(",", 1)[0].strip()
            if first:
                return first

        cf_ip = request.headers.get("CF-Connecting-IP", "").strip()
        if cf_ip:
            return cf_ip

    return source or "unknown"


def _effective_config(endpoint: str, default_max_requests: int, default_window: int) -> RateLimitConfig:
    override = get_route_limit_overrides().get(endpoint)
    if override:
        return override
    return RateLimitConfig(max_requests=default_max_requests, window=default_window)


def rate_limit(max_requests: int = 30, window: int = 60):
    """Rate limit decorator with Redis/Dragonfly backend.

    When the primary limiter raises at runtime, the request is denied with a 503
    (fail closed) so a broken shared limiter can never silently widen the
    effective quota. The per-process in-memory fallback is only used when the
    operator has explicitly opted in via ALLOW_INMEMORY_RATE_LIMIT.
    """

    default_max = _to_positive_int(max_requests, 30)
    default_window = _to_positive_int(window, 60)

    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            endpoint = request.endpoint or "unknown"
            config = _effective_config(endpoint, default_max, default_window)
            key = f"{_client_ip()}:{endpoint}"

            try:
                allowed = get_primary_limiter().allow(key, config.max_requests, config.window)
            except Exception as exc:
                if _allow_inmemory_opt_in():
                    logger.warning("Primary limiter failed (%s); using in-memory fallback", exc)
                    allowed = FALLBACK_LIMITER.allow(key, config.max_requests, config.window)
                else:
                    # SECURITY: do NOT silently degrade to the per-process fallback.
                    # With multiple workers it would multiply the effective quota;
                    # deny the request instead and tell the operator how to fix it.
                    logger.error(
                        "Primary rate limiter failed (%s); denying this request "
                        "fail-closed. The per-process in-memory fallback is NOT "
                        "being used because ALLOW_INMEMORY_RATE_LIMIT is not set. "
                        "Fix REDIS_URL / RATE_LIMIT_REDIS_URL, or set "
                        "ALLOW_INMEMORY_RATE_LIMIT=1 with WEB_CONCURRENCY=1 for "
                        "single-worker local development.",
                        exc,
                    )
                    return (
                        jsonify(
                            {
                                "error": "Rate limiting unavailable",
                                "max_requests": config.max_requests,
                                "window": config.window,
                            }
                        ),
                        503,
                    )

            if not allowed:
                return (
                    jsonify(
                        {
                            "error": "Rate limit exceeded",
                            "max_requests": config.max_requests,
                            "window": config.window,
                        }
                    ),
                    429,
                )
            return f(*args, **kwargs)

        return decorated

    return decorator


def sanitize_path(path: str) -> bool:
    path = str(path or "")
    # Reject embedded null bytes instead of stripping them for the check
    # (issue #654). Stripping let ``a\x00b.png`` pass the guard while the
    # caller kept using the null byte, so the checked string was not the
    # string used downstream; and stripping would alias the payload onto
    # ``ab.png``, mutating a file the caller never named. Null bytes are
    # never valid in gallery-relative paths, and ``os.stat``/``open``/
    # ``os.path.realpath`` raise ``ValueError: embedded null byte`` on them
    # (only ``Path.exists()`` swallows it), so every guarded route must stop
    # the payload here and return 400/404 instead of an unhandled error.
    if "\x00" in path:
        return False
    return not (".." in path or path.startswith("/"))


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' https: data:; style-src 'self' 'unsafe-inline'; script-src 'self'",
}


def add_security_headers(response):
    for header, value in SECURITY_HEADERS.items():
        if header == "Content-Security-Policy":
            value = value.replace("script-src 'self'", f"script-src 'self' 'nonce-{g.csp_nonce}'")
        response.headers[header] = value
    return response


def csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(24)
        session["csrf_token"] = token
    return token


def validate_csrf(submitted: str | None) -> bool:
    token = session.get("csrf_token")
    return bool(token and submitted and submitted == token)


def is_safe_redirect_url(url: str | None) -> bool:
    if not url:
        return True
    from urllib.parse import urlsplit

    # A leading backslash is never a legitimate relative path. Browsers
    # (WHATWG URL spec) normalize "\\evil.com" to "//evil.com"
    # (protocol-relative), so reject any URL starting with a backslash.
    if url.startswith("\\"):
        return False

    # Normalize remaining backslashes to "/" before parsing, so that
    # mid-URL backslashes (e.g. "/path\\evil.com") are also caught.
    normalized = url.replace("\\", "/")
    split = urlsplit(normalized)
    if split.netloc != "" or split.scheme != "":
        return False
    if normalized.startswith("//"):
        return False
    # A bare dot-prefixed path (".evil.com") is not a normal relative path;
    # reject it while still allowing "./foo" and "../foo".
    return not (normalized.startswith(".") and not normalized.startswith(("./", "../")))
