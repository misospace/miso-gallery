#!/usr/bin/env python3
"""
Storage health probe for miso-gallery.

Provides health check endpoint for DATA_FOLDER/NFS path:
- read/list test
- optional safe write test
- clear unhealthy signal/logs
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import jsonify

DATA_FOLDER = Path(os.environ.get("DATA_FOLDER", "/data"))
THUMBNAIL_CACHE_DIR = DATA_FOLDER / ".thumb_cache"
STORAGE_HEALTH_SIGNAL_FILE = Path(
    os.environ.get("STORAGE_HEALTH_SIGNAL_FILE", "/tmp/miso-gallery-storage-unhealthy.signal")
)


def check_storage_read(path: Path) -> tuple[bool, str]:
    """Check if we can read from the storage path."""
    try:
        if not path.exists():
            return False, "Path does not exist"
        if not os.access(path, os.R_OK):
            return False, "Path is not readable"
        list(path.iterdir())
        return True, "Read access OK"
    except PermissionError:
        return False, "Permission denied reading"
    except OSError:
        return False, "OS error reading"


def check_storage_write(path: Path) -> tuple[bool, str]:
    """Check if we can write to the storage path (safe test)."""
    tmp_path: str | None = None
    try:
        if not path.exists():
            return False, "Path does not exist"
        if not os.access(path, os.W_OK):
            return False, "Path is not writable"

        with tempfile.NamedTemporaryFile(dir=path, delete=False) as tmp:
            tmp_path = tmp.name
            tmp.write(b"health probe write test")

        return True, "Write access OK"
    except PermissionError:
        return False, "Permission denied writing"
    except OSError:
        return False, "OS error writing"
    finally:
        if tmp_path is not None:
            with contextlib.suppress(OSError):
                os.unlink(tmp_path)


def update_unhealthy_signal(health: dict[str, Any]) -> None:
    """Persist or clear unhealthy storage signal file."""
    try:
        if health["status"] == "unhealthy":
            STORAGE_HEALTH_SIGNAL_FILE.parent.mkdir(parents=True, exist_ok=True)
            STORAGE_HEALTH_SIGNAL_FILE.write_text(
                (
                    f"status={health['status']}\n"
                    f"timestamp={health['timestamp']}\n"
                    f"data_folder={DATA_FOLDER}\n"
                    f"thumbnail_cache={THUMBNAIL_CACHE_DIR}\n"
                ),
                encoding="utf-8",
            )
        elif STORAGE_HEALTH_SIGNAL_FILE.exists():
            STORAGE_HEALTH_SIGNAL_FILE.unlink()
    except OSError:
        # Signal file update should not break the health endpoint.
        pass


def _new_health_payload() -> dict[str, Any]:
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checks": {
            "data_folder": {},
            "thumbnail_cache": {},
        },
    }


STORAGE_PROBE_TARGETS: tuple[str, ...] = ("data_folder", "thumbnail_cache")


def _collect_storage_health(kinds: tuple[str, ...]) -> dict[str, Any]:
    """Run the given probe kinds against both storage targets and merge results.

    One shared loop for the three endpoint variants (read-only, write-only,
    comprehensive): every variant probed the same two paths with the same
    checkers. Paths and checkers resolve through module globals at call time,
    so tests keep monkeypatching ``DATA_FOLDER`` / ``check_storage_read`` etc.
    """
    checkers = {"read": check_storage_read, "write": check_storage_write}
    paths = {"data_folder": DATA_FOLDER, "thumbnail_cache": THUMBNAIL_CACHE_DIR}

    health: dict[str, Any] = _new_health_payload()
    all_ok = True
    for target in STORAGE_PROBE_TARGETS:
        for kind in kinds:
            ok, message = checkers[kind](paths[target])
            health["checks"][target][kind] = {
                "ok": ok,
                "message": message,
            }
            all_ok = all_ok and ok

    if not all_ok:
        health["status"] = "unhealthy"

    return health


def get_storage_read_health() -> dict[str, Any]:
    """Get read-only storage health status without write probes or signal updates."""
    return _collect_storage_health(("read",))


def get_storage_write_health() -> dict[str, Any]:
    """Get write-probe storage health status."""
    health = _collect_storage_health(("write",))
    update_unhealthy_signal(health)
    return health


def get_storage_health() -> dict[str, Any]:
    """Get comprehensive storage health status."""
    health = _collect_storage_health(("read", "write"))
    update_unhealthy_signal(health)
    return health


def _storage_probe_response(health: dict[str, Any], kind: str | None = None) -> tuple[Any, int]:
    """JSON response for a collected storage health payload.

    Without *kind* the payload is returned as collected; with *kind* only that
    probe kind's checks are projected out of it, so the read and write
    endpoints report exactly the checks they ran. The status code mirrors the
    payload status: 200 while healthy, 503 otherwise.
    """
    checks = health["checks"]
    if kind is not None:
        checks = {target: checks[target][kind] for target in STORAGE_PROBE_TARGETS}
    status_code = 200 if health["status"] == "healthy" else 503
    return (
        jsonify({"status": health["status"], "timestamp": health["timestamp"], "checks": checks}),
        status_code,
    )


def storage_health() -> tuple[Any, int]:
    """Return storage health status."""
    return _storage_probe_response(get_storage_health())


def storage_health_read() -> tuple[Any, int]:
    """Return read-only storage health status."""
    return _storage_probe_response(get_storage_read_health(), "read")


def storage_health_write() -> tuple[Any, int]:
    """Return write-capable storage health status."""
    return _storage_probe_response(get_storage_write_health(), "write")


def health() -> tuple[Any, int]:
    """Return root health endpoint with version and read-only storage status.

    Root /health is intentionally read-only to avoid write probes mutating
    storage during ordinary health checks (e.g. on NFS or during load).
    Write-capable probes are available on /health/storage/write.
    """
    storage_health_data = get_storage_read_health()
    # Deferred import: app.py imports this module while it is still executing,
    # so a module-level import of app would be circular. By call time app is
    # fully initialized (it registers this function as the /health route), and
    # its release-please-managed DEFAULT_APP_VERSION is the shipped version.
    # Issue #631: the previous hard-coded "v0.1.x" fallback drifted behind the
    # bundled app.
    import app

    app_version = os.environ.get("APP_VERSION") or app.DEFAULT_APP_VERSION

    health_data = {
        "status": storage_health_data["status"],
        "version": app_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "storage": {
            "status": storage_health_data["status"],
            "data_folder": storage_health_data["checks"]["data_folder"],
            "thumbnail_cache": storage_health_data["checks"]["thumbnail_cache"],
        },
    }

    status_code = 200 if health_data["status"] == "healthy" else 503
    return jsonify(health_data), status_code
