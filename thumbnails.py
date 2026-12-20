from __future__ import annotations

import contextlib
import hashlib
import os
import tempfile
import time
from collections import OrderedDict
from pathlib import Path

from PIL import Image, UnidentifiedImageError

THUMBNAIL_MAX_SIZE = 400

_TEMP_FILE_PREFIX = ".thumb-tmp."
# Sweep cutoff for SIGKILL-abandoned temp files; in-flight saves keep fresh mtimes and unique names (issue #707).
_STALE_TEMP_MAX_AGE_SECONDS = 3600


def _installed_cache_mode(umask: int) -> int:
    """Installed cache-entry permissions: 0644 masked by umask, as a direct save produced, never world-writable."""
    return 0o644 & ~umask


# Snapshot once at import with a restrictive temporary mask: read/restore is process-wide and the app never changes the umask at runtime (issue #707 review).
_UMASK = os.umask(0o077)
os.umask(_UMASK)
_INSTALLED_CACHE_MODE = _installed_cache_mode(_UMASK)

AUTO_FOLDER_COVERS_ENABLED = False
FOLDER_COVER_CACHE_TTL = 3600
_FOLDER_COVER_CACHE: OrderedDict[str, tuple[float, str | None]] = OrderedDict()
_FOLDER_COVER_MAX_SIZE = 1024

# Cache identity binding (issue #515):
# A digest of the full normalized relative path is the *first* segment of the
# cache filename. Distinct gallery-relative paths (e.g. ``a/b.png`` vs
# ``a__b.png``) therefore produce distinct cache identities even when their
# mtime_ns and size match. The legacy format
# ``<rel_path-with-/-as-__>.<mtime_ns>.<size>.jpg`` was not injective in
# ``rel_path`` and caused one cached JPEG to be reused across distinct files.
_THUMBNAIL_PATH_IDENTITY_LEN = 16


def _thumbnail_path_identity(rel_path: str) -> str:
    """Return a short, collision-resistant identity for a normalized relative path.

    The identity is the leading ``_THUMBNAIL_PATH_IDENTITY_LEN`` hex chars of
    SHA-256 over ``rel_path`` (UTF-8). It is used as the prefix of every
    thumbnail cache filename written by ``thumbnail_filename`` and matched by
    ``batch_remove_thumbnails``, making the cache identity injective in the
    gallery-relative path (issue #515).
    """
    return hashlib.sha256(rel_path.encode("utf-8")).hexdigest()[:_THUMBNAIL_PATH_IDENTITY_LEN]


def load_env_config() -> None:
    """(Re)read folder-cover settings from the environment.

    Called once at import and again by ``app.py`` after importing the module so
    that reloading ``app`` re-reads ``GALLERY_AUTO_FOLDER_COVERS`` /
    ``GALLERY_COVER_CACHE_TTL`` exactly as the pre-extraction module-level
    constants did.
    """
    global AUTO_FOLDER_COVERS_ENABLED, FOLDER_COVER_CACHE_TTL
    AUTO_FOLDER_COVERS_ENABLED = os.environ.get("GALLERY_AUTO_FOLDER_COVERS", "false").strip().lower() in {"1", "true", "yes", "on"}
    FOLDER_COVER_CACHE_TTL = max(int(os.environ.get("GALLERY_COVER_CACHE_TTL", "3600") or 3600), 0)


load_env_config()


def _remember_folder_cover(folder_rel_path: str, now: float, cover_rel: str | None) -> None:
    """Store a folder-cover cache entry, keeping the cache within its LRU cap."""
    _FOLDER_COVER_CACHE[folder_rel_path] = (now, cover_rel)
    while len(_FOLDER_COVER_CACHE) > _FOLDER_COVER_MAX_SIZE:
        _FOLDER_COVER_CACHE.popitem(last=False)


def _app():
    """Return the live ``app`` module.

    The helpers below rely on ``DATA_FOLDER``, ``THUMBNAIL_CACHE_DIR``,
    ``IMAGE_EXTENSIONS``, ``GALLERY_SCAN_LIMIT``, ``sanitize_rel_path``,
    ``is_excluded_gallery_path`` and ``iter_gallery_items``. The scan helpers
    moved to ``gallery_scan.py`` (issue #521) and ``app.py`` re-imports them,
    so resolving everything through ``app`` at call time keeps monkeypatching
    of ``app`` attributes effective and avoids a circular import.
    """
    import app

    return app


def ensure_thumbnail_cache_dir() -> None:
    _app().THUMBNAIL_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def thumbnail_filename(rel_path: str, source_path: Path) -> str:
    """Build a cache filename that uniquely identifies this relative path *and* source stat.

    The leading segment is a digest of the full normalized relative path so
    that distinct gallery-relative paths cannot collide on a single cached
    JPEG even when their mtime_ns and size are identical (issue #515). Legacy
    cache files written by earlier builds (which used the path with ``/``
    swapped for ``__`` and lacked the digest) are not matched by this format
    and are left in place; subsequent regeneration under the new contract
    simply writes additional files alongside them. They are never deleted
    automatically — see ``test_thumbnail_maintenance`` for the legacy-handling
    coverage.
    """
    file_stat = source_path.stat()
    identity = _thumbnail_path_identity(rel_path)
    return f"{identity}.{file_stat.st_mtime_ns}.{file_stat.st_size}.jpg"


def generate_thumbnail(source_path: Path, output_path: Path) -> None:
    with Image.open(source_path) as img:
        img = img.convert("RGB")
        img.thumbnail((THUMBNAIL_MAX_SIZE, THUMBNAIL_MAX_SIZE), Image.Resampling.LANCZOS)
        # The dotted prefix keeps the first segment empty, so _cache_entry_identity never matches a temp file (issue #707).
        fd, tmp_name = tempfile.mkstemp(dir=output_path.parent, prefix=_TEMP_FILE_PREFIX, suffix=".jpg")
        tmp_path = Path(tmp_name)
        try:
            # Set mkstemp's 0600 to the umask-aware mode a direct save would have created (issue #707 review).
            os.fchmod(fd, _INSTALLED_CACHE_MODE)
            img.save(tmp_path, format="JPEG", quality=85, optimize=True)
            os.replace(tmp_path, output_path)
        except BaseException:
            with contextlib.suppress(OSError):
                tmp_path.unlink()
            raise
        finally:
            os.close(fd)


def _cache_entry_identity(name: str) -> str:
    """Return the path-identity segment of a thumbnail cache filename.

    ``thumbnail_filename`` writes the identity digest as the first
    dot-delimited segment; this is the read side of that contract (issue #688),
    so cleanup matches by exact segment equality with one lookup per entry.
    """
    return name.split(".", 1)[0]


def batch_remove_thumbnails(rel_paths: list[str]) -> None:
    """Remove all cached thumbnails matching any of the given rel_paths in a single dir walk.

    Replaces per-path loops (issue #249). One call == one `iterdir()` regardless
    of how many paths are passed, and each entry costs at most one set
    membership test (issue #688) instead of a scan over every requested prefix.

    Match is by the exact path-identity digest written by ``thumbnail_filename``
    as the first dot-delimited segment of the cache filename (issue #515), so
    unrelated paths cannot share a cache file with any requested path even when
    their mtime+size happen to match, and a name that only shares the leading
    characters of an identity (without the exact segment boundary) never matches.
    """
    if not rel_paths:
        return
    app = _app()
    ensure_thumbnail_cache_dir()
    identities = {
        _thumbnail_path_identity(app.sanitize_rel_path(rel_path))
        for rel_path in rel_paths
    }
    for cached_file in app.THUMBNAIL_CACHE_DIR.iterdir():
        if cached_file.is_symlink():
            # #445: never unlink through a symlink (a stale bind-mount / NFS
            # target would be deleted as the app user).
            continue
        # The cache format puts the identity digest before the first dot, so
        # this first-segment lookup equals an identity exactly when the old
        # ``startswith(identity + ".")`` scan would have matched (issue #688).
        if _cache_entry_identity(cached_file.name) in identities:
            with contextlib.suppress(OSError):
                cached_file.unlink()


def remove_thumbnail_cache_for(rel_path: str) -> None:
    """Remove cached thumbnails for a single rel_path.

    Thin wrapper over batch_remove_thumbnails so existing single-path callers
    keep working; bulk callers should call batch_remove_thumbnails directly.
    """
    batch_remove_thumbnails([rel_path])


def _sweep_stale_temp_files() -> int:
    """Delete ``.thumb-tmp.*`` files abandoned by a crash, returning the count removed.

    A process SIGKILLed mid-save leaves its temp file behind (issue #707 review).
    mkstemp names are unique and an active save keeps the mtime fresh, so the age
    cutoff cannot reach a temp file any process is still writing.
    """
    app = _app()
    cutoff = time.time() - _STALE_TEMP_MAX_AGE_SECONDS
    removed = 0
    with contextlib.suppress(OSError):
        for entry in app.THUMBNAIL_CACHE_DIR.iterdir():
            if not entry.name.startswith(_TEMP_FILE_PREFIX):
                continue
            try:
                # #445: never unlink through a symlink, same rule as batch_remove_thumbnails.
                if entry.is_symlink() or entry.stat().st_mtime > cutoff:
                    continue
                entry.unlink()
                removed += 1
            except OSError:
                continue
    return removed


def run_thumbnail_integrity_check(limit: int | None = None) -> dict[str, int]:
    """Check thumbnails and regenerate missing/invalid entries on demand.

    A maintenance run also sweeps temp files abandoned by a crashed writer
    (issue #707 review); the returned stats shape is unchanged.

    Args:
        limit: Maximum files to scan. Defaults to GALLERY_SCAN_LIMIT.
    """
    app = _app()
    effective_limit = limit if limit is not None else app.GALLERY_SCAN_LIMIT

    ensure_thumbnail_cache_dir()
    _sweep_stale_temp_files()
    stats = {"checked": 0, "regenerated": 0, "failed": 0}

    for item in app.DATA_FOLDER.rglob("*"):
        try:
            if item.is_symlink():
                # #445: never generate a thumbnail from a symlink target
                # (arbitrary file content outside DATA_FOLDER).
                continue
            if not item.is_file() or item.suffix.lower() not in app.IMAGE_EXTENSIONS:
                continue
        except OSError:
            # Vanished or unreadable between the walk and these per-entry stat calls (issue #700).
            continue
        # Same exclusion rule as every other gallery walk: the thumbnail cache,
        # ``.trash``, and dot-prefixed paths.
        if app.is_excluded_gallery_path(item):
            continue

        # Issue #775: an over-limit candidate must not be counted as checked.
        if stats["checked"] >= effective_limit:
            break
        stats["checked"] += 1
        rel_posix = item.relative_to(app.DATA_FOLDER).as_posix()

        try:
            cached_name = thumbnail_filename(rel_posix, item)
        except OSError:
            # Vanished since the walk — nothing to check (issue #668).
            continue
        cached_path = app.THUMBNAIL_CACHE_DIR / cached_name

        needs_regen = not cached_path.exists()
        if not needs_regen:
            try:
                with Image.open(cached_path) as thumb_img:
                    thumb_img.verify()
            except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
                needs_regen = True

        if not needs_regen:
            continue

        try:
            generate_thumbnail(item, cached_path)
            stats["regenerated"] += 1
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            stats["failed"] += 1

    return stats


def folder_cover_rel_path(folder_rel_path: str) -> str | None:
    """Return a cached auto-cover image rel path for a folder, if available."""

    if not AUTO_FOLDER_COVERS_ENABLED:
        return None

    app = _app()
    now = time.time()
    cached = _FOLDER_COVER_CACHE.get(folder_rel_path)
    if cached and now - cached[0] < FOLDER_COVER_CACHE_TTL:
        # Move to end (most recently used) for LRU ordering.
        _FOLDER_COVER_CACHE.move_to_end(folder_rel_path)
        cached_rel = cached[1]
        if cached_rel is None:
            # Short-circuit: folder was previously scanned and had no media.
            return None
        # Re-validate the backing file still exists and resolves within DATA_FOLDER.
        try:
            cached_path = (app.DATA_FOLDER / app.sanitize_rel_path(cached_rel)).resolve()
            cached_path.relative_to(app.DATA_FOLDER.resolve())
        except ValueError:
            # Resolved path escapes DATA_FOLDER (e.g. symlink) — treat as missing.
            _remember_folder_cover(folder_rel_path, now, None)
            return None
        if cached_path.exists() and cached_path.is_file() and cached_path.suffix.lower() in app.IMAGE_EXTENSIONS:
            return cached_rel
        # Stale entry — fall through to re-scan.

    folder_path = app.DATA_FOLDER / app.sanitize_rel_path(folder_rel_path) if folder_rel_path else app.DATA_FOLDER
    if not folder_path.exists() or not folder_path.is_dir():
        _remember_folder_cover(folder_rel_path, now, None)
        return None

    # Delegate to iter_gallery_items for bounded, exclusion-aware scanning.
    items = app.iter_gallery_items(kind="images", limit=1, root=folder_path)

    if not items:
        _remember_folder_cover(folder_rel_path, now, None)
        return None

    # Validate the discovered cover resolves within DATA_FOLDER.
    try:
        resolved = items[0].resolve()
        resolved.relative_to(app.DATA_FOLDER.resolve())
    except ValueError:
        # Symlink or other escape — treat as no cover.
        _remember_folder_cover(folder_rel_path, now, None)
        return None

    cover_rel = items[0].relative_to(app.DATA_FOLDER).as_posix()
    _remember_folder_cover(folder_rel_path, now, cover_rel)
    return cover_rel
