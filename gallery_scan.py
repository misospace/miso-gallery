"""Gallery scanning, media metadata, pagination, and the scan cache.

Extracted from ``app.py`` (issue #521) following the sibling-module pattern
used by ``thumbnails.py`` / ``llm_api.py``.

This module resolves ``DATA_FOLDER``, ``THUMBNAIL_CACHE_DIR``, ``TAG_DATABASE``,
``IMAGE_EXTENSIONS``/``VIDEO_EXTENSIONS`` and the gallery scan/pagination
constants through the live ``app`` module at call time (see ``_app()`` below):
``app.py`` re-imports every symbol defined here, so ``app.X`` stays the single
patch surface the routes, ``llm_api``/``thumbnails`` and the test suite use
(``monkeypatch.setattr(app, "GALLERY_SCAN_LIMIT", ...)`` and friends must keep
working exactly as before the move). The scan cache dict itself is module
local; ``app._gallery_scan_cache`` re-exports the identical object, so the
mutation-based test interactions (``clear()`` / item assignment) behave as
before. ``tests/conftest.py`` re-imports this module together with ``app`` so
environment-derived constants, the cache, and the ``_tag_store`` singleton are
rebuilt per test bootstrap, as they were when all of this lived in ``app.py``.
"""

from __future__ import annotations

import contextlib
import hashlib
import heapq
import os
import stat
import time
from collections import OrderedDict
from pathlib import Path

from flask import abort, url_for

from tag_store import TagStore


def _app():
    """Return the live ``app`` module.

    The helpers below rely on ``DATA_FOLDER``, ``THUMBNAIL_CACHE_DIR``,
    ``TAG_DATABASE``, ``IMAGE_EXTENSIONS``/``VIDEO_EXTENSIONS`` and the
    constants re-exported into ``app.py`` below. Resolving them through the
    module at call time keeps monkeypatching of ``app`` attributes effective
    and avoids a circular import.
    """
    import app

    return app


# Bounded pagination defaults for gallery endpoints
GALLERY_PAGE_DEFAULT = 50
GALLERY_PAGE_MAX = 500
GALLERY_SCAN_LIMIT = int(os.environ.get("GALLERY_SCAN_LIMIT", "5000"))

# Shared filesystem scan cache (TTL-based) to avoid redundant scan passes
GALLERY_SCAN_CACHE_TTL = max(int(os.environ.get("GALLERY_SCAN_CACHE_TTL", "10") or 10), 1)
# LRU cap on distinct (kind, limit, root) keys so repeated scans of many
# subfolders/limits cannot retain memory indefinitely (issue #420).
GALLERY_SCAN_CACHE_MAX_ENTRIES = 256
_gallery_scan_cache: OrderedDict[str, tuple[float, object]] = OrderedDict()


def _paginate(items, page=1, per_page=GALLERY_PAGE_DEFAULT):
    """Return (paginated_items, total_count, page, per_page, has_more)."""
    total = len(items)
    start = (page - 1) * per_page
    end = start + per_page
    paginated = items[start:end]
    has_more = end < total
    return paginated, total, page, per_page, has_more


def _apply_scan_limit(has_more: bool, scanned_count: int) -> bool:
    """More results may exist beyond the page when the scan hit GALLERY_SCAN_LIMIT."""
    return has_more or scanned_count >= _app().GALLERY_SCAN_LIMIT


def _parse_pagination(args):
    """Parse pagination query params from request.args. Returns (page, per_page)."""
    app = _app()
    try:
        page = max(1, int(args.get("page", "1")))
    except (ValueError, TypeError):
        page = 1
    try:
        per_page = max(1, min(app.GALLERY_PAGE_MAX, int(args.get("limit", str(app.GALLERY_PAGE_DEFAULT)))))
    except (ValueError, TypeError):
        per_page = app.GALLERY_PAGE_DEFAULT
    return page, per_page


def sanitize_rel_path(rel_path: str) -> str:
    # Normalize backslashes to slashes *before* normpath (issue #649): on
    # POSIX, ``foo\..\..`` is one opaque component, so normalizing first is a
    # no-op and the later replacement would yield live, un-normalized ``../``
    # segments that never trip the ``..`` abort below.
    normalized = os.path.normpath(rel_path.replace("\\", "/")).replace("\\", "/").lstrip("/")
    if normalized.startswith(".."):
        abort(404)
    return normalized


def source_file_path(rel_path: str) -> Path:
    return _app().DATA_FOLDER / sanitize_rel_path(rel_path)


def format_size(size: int) -> str:
    value = float(size)
    for unit in ["B", "KB", "MB", "GB"]:
        if value < 1024:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def is_media_file(path: Path, image_only: bool = False) -> bool:
    app = _app()
    accepted_suffixes = app.IMAGE_EXTENSIONS if image_only else app.IMAGE_EXTENSIONS + app.VIDEO_EXTENSIONS
    if not path.is_file() or path.suffix.lower() not in accepted_suffixes:
        return False
    # Reject symlinks that resolve outside DATA_FOLDER (e.g. foo.png -> /etc/passwd).
    # Symlinks that stay inside DATA_FOLDER are still served.
    try:
        path.resolve().relative_to(app.DATA_FOLDER.resolve())
    except ValueError:
        return False
    return True


def is_excluded_gallery_path(path: Path) -> bool:
    app = _app()
    try:
        rel_parts = path.relative_to(app.DATA_FOLDER).parts
    except ValueError:
        return True
    return any(part in {app.THUMBNAIL_CACHE_DIR.name, ".trash"} or part.startswith(".") for part in rel_parts)


def is_gallery_root_path(path: Path) -> bool:
    """True when *path* resolves to DATA_FOLDER itself.

    ``sanitize_path`` accepts the empty string and ``os.path.normpath("")``
    is ``"."``, so a bulk-delete folder entry like ``""`` or ``"."`` resolves
    to DATA_FOLDER (issue #662). Moving DATA_FOLDER into its own ``.trash/``
    subdirectory is not a harmless no-op: the rename fails with EINVAL and
    ``move_to_trash`` then falls back to ``shutil.copytree`` +
    ``shutil.rmtree``, which recursively copies the gallery into the trash
    directory before the copy fails, and a successful copy would be followed
    by the removal of DATA_FOLDER itself. The gallery survived only because
    that copy failed and the partial copy was cleaned up, so the caller must
    reject the entry explicitly.

    Both sides are resolved, so a symlink inside DATA_FOLDER that points at
    DATA_FOLDER is rejected too. Selections that cannot be resolved at all
    (NUL bytes, symlink loops) are rejected as well: they cannot be proven
    to differ from DATA_FOLDER, so the guard fails closed.
    """
    app = _app()
    try:
        return path.resolve() == app.DATA_FOLDER.resolve()
    except (OSError, RuntimeError, ValueError):
        # RuntimeError: a symlink loop raises it on the declared Python floor
        # (< 3.13). On Python >= 3.13 resolve() no longer raises for a loop
        # and returns the unresolved path instead; that path is not
        # DATA_FOLDER and is skipped later because it cannot be stat()ed.
        # ValueError: resolve() calls lstat(), which rejects strings with an
        # embedded NUL byte. Such a selection passes sanitize_path() (it
        # strips NULs before looking for ".."), so without this lane
        # /bulk-delete would answer 500 instead of denying the entry.
        return True


def is_excluded_media_path(path: Path) -> bool:
    """Return True when a media path must not be served.

    Shared guard for the public media routes (/images/, /view/, /thumb/) and
    the metadata routes (/api/llm/image/, /api/image-metadata/), so all of
    them apply one rule (issue #611). The gallery deliberately hides the
    trash directory (.trash/), the thumbnail cache (.thumb_cache/) and any
    dot-prefixed directory or file. The lexical check
    (is_excluded_gallery_path) covers those, but it does not follow symlinks:
    is_media_file() accepts a symlink whose target stays inside DATA_FOLDER,
    so <data>/link.png -> <data>/.trash/secret.png would bypass it. Resolving
    the path closes that bypass; a path that cannot be resolved inside
    DATA_FOLDER is excluded as well (fail closed).
    """
    app = _app()
    if is_excluded_gallery_path(path):
        return True
    try:
        resolved_parts = path.resolve().relative_to(app.DATA_FOLDER.resolve()).parts
    except (ValueError, OSError, RuntimeError):
        # RuntimeError: a symlink loop raises it on the declared Python floor
        # (< 3.13); unresolvable paths must not be served.
        return True
    return any(part.startswith(".") for part in resolved_parts)


def is_servable_media(path: Path) -> bool:
    """True when *path* is existing media the gallery may serve or mutate.

    The shared guard composed by every media-serving and media-mutating
    route (issue #611): the path exists, ``is_media_file()`` accepts it, and
    ``is_excluded_media_path()`` does not reject it. Resolved through the
    live ``app`` module so monkeypatching of either predicate stays
    effective, like the helpers it composes.
    """
    app = _app()
    return path.exists() and app.is_media_file(path) and not app.is_excluded_media_path(path)


def _gallery_item_rel_path(item: Path) -> str | None:
    """Gallery-relative POSIX path for a walked item, or ``None`` if it is
    no longer usable.

    ``iter_gallery_items`` swallows ``OSError``/``PermissionError`` *during* the
    bounded walk, but the post-walk steps (the ``/api/llm/recent`` sort key, the
    ``/api/llm/images`` ``media_metadata`` page, and the ``/api/llm/folders``
    ``relative_to`` calls) run after the walk has returned. A file that vanished
    or became unreadable between the walk and those steps raises ``OSError`` or
    ``ValueError`` from ``Path.stat``/``relative_to`` — which, unguarded, returns
    500 for the whole request even though only one file is bad. These helpers
    let callers drop the unreadable item instead (issue #480).
    """
    try:
        return item.relative_to(_app().DATA_FOLDER).as_posix()
    except (OSError, ValueError):
        return None


def _tag_store() -> TagStore:
    """Get or create the singleton TagStore instance.

    Caches the TagStore at module scope so each Gunicorn worker process builds
    exactly one store (issue #633). The singleton caches the store, not a
    connection: the store itself keeps one SQLite connection per thread and
    reuses it across operations, so the WAL PRAGMAs and schema DDL run only
    when a connection is first opened and steady-state tag reads and writes no
    longer pay a connect per operation (the previous per-call churn was
    costly on NFS-backed data folders).
    """
    if not hasattr(_tag_store, "_instance"):
        _tag_store._instance = TagStore(_app().TAG_DATABASE)
    return _tag_store._instance


def media_metadata(path: Path, tags: list[str] | None = None) -> dict[str, object]:
    app = _app()
    rel_path = path.relative_to(app.DATA_FOLDER).as_posix()
    file_stat = path.stat()
    media_type = "video" if path.suffix.lower() in app.VIDEO_EXTENSIONS else "image"
    return {
        "name": path.name,
        "rel_path": rel_path,
        "media_type": media_type,
        "tags": _tag_store().get_tags(rel_path) if tags is None else tags,
        "size": file_stat.st_size,
        "size_human": format_size(file_stat.st_size),
        "modified": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(file_stat.st_mtime)),
        "mtime": file_stat.st_mtime,
        "view_url": url_for("view", filename=rel_path),
        "thumb_url": url_for("thumb", filename=rel_path),
    }



def _invalidate_gallery_scan_cache() -> None:
    """Clear the shared filesystem scan cache.

    Call this after any write operation (delete, upload, tag, move) so that
    subsequent reads re-scan the gallery directory tree instead of returning a
    stale snapshot.
    """
    _gallery_scan_cache.clear()


def _cached_scan_result(cache_key: tuple, now: float) -> object | None:
    """Return the cached payload for *cache_key* while it is fresh, else ``None``.

    Single source for the shared scan-cache read policy: a hit refreshes the
    key's LRU position so hot keys survive eviction, and an expired entry is
    dropped instead of lingering.
    """
    cached = _gallery_scan_cache.get(cache_key)
    if cached is None:
        return None
    ts, payload = cached
    if now - ts < _app().GALLERY_SCAN_CACHE_TTL:
        _gallery_scan_cache.move_to_end(cache_key)
        return payload
    del _gallery_scan_cache[cache_key]
    return None


def _store_scan_result(cache_key: tuple, now: float, payload: object) -> None:
    """Cache *payload*, evicting the oldest keys past the LRU cap (issue #420)."""
    _gallery_scan_cache[cache_key] = (now, payload)
    while len(_gallery_scan_cache) > _app().GALLERY_SCAN_CACHE_MAX_ENTRIES:
        _gallery_scan_cache.popitem(last=False)


# The HTML /recent page has the same bounded-enumeration problem as the LLM
# endpoints (issue #436): it must show the globally newest media even when
# the newest file lives beyond the first GALLERY_SCAN_LIMIT items in the
# recursive traversal. We request this higher bound for the same reason as
# llm_api.LLM_ENUMERATION_LIMIT, so a single request walks at most this many files.
RECENT_ENUMERATION_LIMIT = 50_000


def scan_gallery_items(
    kind: str = "media",
    limit: int | None = None,
    root: Path | None = None,
) -> tuple[list[Path], bool]:
    """Centralized bounded gallery scan returning ``(items, scan_truncated)``.

    Single bounded walk behind :func:`iter_gallery_items` (folder covers and
    duplicate detection) and the LLM enumeration endpoints.

    Results are cached per-process with a short TTL (GALLERY_SCAN_CACHE_TTL)
    so repeated scans within the window reuse a snapshot instead of re-walking
    the entire gallery directory tree. Small-limit queries (e.g. folder covers
    with limit=1) bypass the cache to maintain immediate consistency when files
    are added or deleted directly on disk.

    ``scan_truncated`` is True only when the walk stopped at the collection cap
    with a further *eligible* item left unseen, mirroring
    :func:`recent_gallery_entries` (issue #689): trailing ineligible entries
    (non-media names, hidden files, symlinks) never flag truncation, and a
    gallery that fits entirely under the cap is reported as complete. Callers
    that page over the result derive ``has_more`` from this flag instead of
    comparing ``len(items)`` against ``GALLERY_SCAN_LIMIT`` — the enumeration is
    bound by the requested ``limit`` (``LLM_ENUMERATION_LIMIT`` for the LLM
    endpoints, issue #423), so a fully-enumerated gallery larger than
    ``GALLERY_SCAN_LIMIT`` must not report more results (issue #708).

    Args:
        kind: "media" (files only), "images" (image files only), "folders"
        (dirs only), or "all" (both).
        limit: Maximum items to return. Defaults to GALLERY_SCAN_LIMIT.
        root: Optional root directory to scan. Defaults to DATA_FOLDER.

    Returns:
        ``(sorted_items, scan_truncated)``: the sorted Path objects within the
        bound and whether the walk stopped early with eligible items unseen.
    """
    app = _app()
    effective_limit = limit if limit is not None else app.GALLERY_SCAN_LIMIT
    scan_root = root if root is not None else app.DATA_FOLDER

    # Cache key includes kind, limit, and root so each unique query is cached separately.
    cache_key = (kind, effective_limit, str(scan_root))

    # Check cache (skip for small limits to maintain immediate consistency)
    now = time.time()
    if effective_limit > 1:
        cached_results = _cached_scan_result(cache_key, now)
        if cached_results is not None:
            return cached_results

    results: list[Path] = []
    scan_truncated = False
    # Collect first, sort second, then truncate. Collecting before truncating is
    # required so a small limit (e.g. folder covers asking for a single image)
    # returns the sorted-first item rather than an arbitrary filesystem-ordered
    # prefix. The collection cap is the scan safety bound (GALLERY_SCAN_LIMIT);
    # the requested limit only constrains how many we return.
    # The collection cap is the larger of the requested limit and the scan
    # safety bound, so callers that ask for more than GALLERY_SCAN_LIMIT
    # (e.g. the LLM enumeration endpoints, issue #423) are not silently
    # truncated to the safety bound.
    collection_cap = max(effective_limit, app.GALLERY_SCAN_LIMIT)
    # Prune excluded directories before descending into them (issue #687):
    # ``rglob("*")`` opened ``.trash``, the thumbnail cache, and every dot
    # directory on each cold scan and filtered only per entry, so large
    # excluded trees dominated scan latency on network storage even though
    # nothing below them can ever be returned. ``os.walk`` with in-place
    # ``dirnames`` pruning skips those subtrees wholesale, the way
    # ``recent_gallery_entries`` already does. ``is_excluded_gallery_path``
    # stays the single exclusion rule at both levels: pruning applies it to
    # directories, the per-entry check below still decides every file, so the
    # result set is identical to the filtered rglob. The default
    # ``followlinks=False`` never descends into symlinked directories,
    # matching the no-follow behavior of the symlink skip below.
    for dirpath, dirnames, filenames in os.walk(scan_root):
        with contextlib.suppress(OSError):
            # Same error containment as the per-entry checks below. The
            # predicate is purely lexical today, but if it ever gains a
            # filesystem call and raises here, keep the unpruned listing:
            # the per-entry check still decides every item, so excluded
            # paths cannot enter ``results`` either way.
            dirnames[:] = [d for d in dirnames if not is_excluded_gallery_path(Path(dirpath) / d)]
        # A media item is never a directory, so for ``media``/``images`` only
        # the file names are listed. ``is_media_file()`` stays a file-only
        # predicate (never called on directory entries) and the walk does no
        # per-entry work on directories it can only discard.
        names = filenames if kind in ("media", "images") else [*dirnames, *filenames]
        for name in names:
            item = Path(dirpath) / name
            try:
                # Skip symlinks to prevent filesystem traversal outside the data root.
                if item.is_symlink():
                    continue
                # is_media_file() rejects non-files itself, so no separate
                # is_file() probe (one stat fewer per media item per scan).
                if kind in ("media", "images") and not is_media_file(item, image_only=(kind == "images")):
                    continue
                if kind == "folders" and not item.is_dir():
                    continue
                # "all" accepts everything
                if is_excluded_gallery_path(item):
                    continue
            except (OSError, PermissionError):
                continue
            # Item is fully eligible here. When the collection already sits at
            # the cap this is the (cap+1)-th eligible item, so the walk is
            # genuinely truncated; the check runs only after every eligibility
            # filter so trailing ineligible entries never flag it (issue #708,
            # mirroring recent_gallery_entries / issue #689).
            if len(results) >= collection_cap:
                scan_truncated = True
                break
            results.append(item)
        if scan_truncated:
            break
    sorted_results = sorted(results, key=lambda p: p.relative_to(app.DATA_FOLDER).as_posix().lower())[:effective_limit]

    # Cache stores ``(items, scan_truncated)`` so a cache hit reports the same
    # truncation state as the cold walk.
    payload = (sorted_results, scan_truncated)

    # Store in cache (only for larger queries), evicting the oldest entry
    # once the cap is exceeded so the cache stays bounded (issue #420).
    if effective_limit > 1:
        _store_scan_result(cache_key, now, payload)
    return payload


def iter_gallery_items(
    kind: str = "media",
    limit: int | None = None,
    root: Path | None = None,
) -> list[Path]:
    """Bounded gallery scan returning only the sorted items.

    Thin wrapper over :func:`scan_gallery_items`; call that directly when you
    also need to know whether the walk was truncated (the LLM endpoints do).
    """
    return scan_gallery_items(kind, limit, root)[0]


def recent_gallery_entries(
    max_items: int,
    root: Path | None = None,
) -> tuple[list[tuple[str, float, int]], bool]:
    """Return the globally newest media as (rel_path, mtime, size), newest first.

    Backs the HTML /recent page (issue #436). Unlike iter_gallery_items +
    per-path Path.stat(), this walk costs a single lstat per file and
    heap-selects the newest max_items entries during the walk instead of
    materialising the whole enumeration, so large galleries stay cheap to
    serve. The walk is safety-bounded by RECENT_ENUMERATION_LIMIT media files
    and applies the same exclusions as iter_gallery_items (symlinks,
    dot-files/dot-dirs, .thumb_cache, .trash).

    Args:
        max_items: Number of newest entries to return.
        root: Optional root directory to scan. Defaults to DATA_FOLDER.

    Returns:
        (entries, scan_truncated) where scan_truncated is True only when the
        walk found an additional eligible media file beyond
        RECENT_ENUMERATION_LIMIT (Issue #349); trailing ineligible entries
        never flag truncation (Issue #689). Results are cached in
        _gallery_scan_cache, sharing the TTL and the
        _invalidate_gallery_scan_cache() invalidation with iter_gallery_items.
    """
    app = _app()
    scan_root = root if root is not None else app.DATA_FOLDER
    max_items = max(1, max_items)
    cache_key = ("recent", max_items, str(scan_root))
    now = time.time()
    payload = _cached_scan_result(cache_key, now)
    if payload is not None:
        return payload

    # Media suffix lookup; IMAGE_EXTENSIONS and VIDEO_EXTENSIONS are already
    # lowercase. Built once per (uncached) walk from the live app attributes.
    media_suffixes = frozenset(app.IMAGE_EXTENSIONS + app.VIDEO_EXTENSIONS)
    pruned_dir_names = {app.THUMBNAIL_CACHE_DIR.name, ".trash"}
    data_root = str(scan_root)
    # Min-heap of (mtime, lowercase rel path, rel path, size): the root is the
    # worst kept entry (oldest, ties by path), so a newer candidate evicts it.
    # The lowercase rel path as second field reproduces iter_gallery_items'
    # path ordering as the mtime tie-break.
    heap: list[tuple[float, str, str, int]] = []
    scanned = 0
    scan_truncated = False

    for dirpath, dirnames, filenames in os.walk(data_root):
        # Prune excluded directories instead of walking into them and
        # filtering per entry — everything below them is excluded too, so
        # this matches is_excluded_gallery_path while skipping whole subtrees.
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in pruned_dir_names]
        for name in filenames:
            if name.startswith(".") or name in pruned_dir_names:
                continue
            if os.path.splitext(name)[1].lower() not in media_suffixes:
                continue
            entry_path = os.path.join(dirpath, name)
            try:
                # Single lstat per file: the mode also rejects symlinks
                # (including to-file links that escape DATA_FOLDER), FIFOs
                # and sockets, matching the symlink skip in iter_gallery_items.
                st = os.lstat(entry_path)
            except OSError:
                # Vanished mid-walk / NFS attribute cache inconsistency.
                continue
            if not stat.S_ISREG(st.st_mode):
                continue
            if scanned >= app.RECENT_ENUMERATION_LIMIT:
                # A further *eligible* media file exists beyond the bound:
                # the newest items may hide past it (Issue #349). Trailing
                # ineligible entries (READMEs, hidden files, symlinks) must
                # not flag truncation (Issue #689), so this check runs only
                # after every eligibility filter.
                scan_truncated = True
                break
            scanned += 1
            rel = os.path.relpath(entry_path, data_root).replace(os.sep, "/")
            key = (st.st_mtime, rel.lower())
            if len(heap) < max_items:
                heapq.heappush(heap, (*key, rel, st.st_size))
            elif key > heap[0][:2]:
                heapq.heapreplace(heap, (*key, rel, st.st_size))
        else:
            continue
        break  # scan bound hit: stop the walk entirely

    entries = [
        (rel, mtime, size)
        for mtime, _order, rel, size in sorted(heap, key=lambda item: (-item[0], item[1]))
    ]
    payload = (entries, scan_truncated)
    _store_scan_result(cache_key, now, payload)
    return payload


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    handle = path.open("rb")
    try:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    finally:
        handle.close()
    return digest.hexdigest()


def find_duplicate_media(limit: int | None = None) -> list[dict[str, object]]:
    """Find duplicate media files by size then SHA-256 hash.

    Args:
        limit: Maximum number of duplicate groups to return. Defaults to GALLERY_SCAN_LIMIT.
               Applied only to the final output (hash phase is bounded by iter_gallery_items(kind="media")).
    """
    app = _app()
    effective_limit = limit if limit is not None else app.GALLERY_SCAN_LIMIT
    by_size: dict[int, list[Path]] = {}
    for item in iter_gallery_items(kind="media"):
        try:
            by_size.setdefault(item.stat().st_size, []).append(item)
        except OSError:
            continue

    groups: list[dict[str, object]] = []
    for same_size in by_size.values():
        if len(same_size) < 2:
            continue
        by_hash: dict[str, list[Path]] = {}
        for item in same_size:
            try:
                by_hash.setdefault(file_sha256(item), []).append(item)
            except OSError:
                continue
        for digest, matches in by_hash.items():
            if len(matches) < 2:
                continue
            if len(groups) >= effective_limit:
                return groups
            matches = sorted(matches, key=lambda p: p.relative_to(app.DATA_FOLDER).as_posix().lower())
            try:
                size = matches[0].stat().st_size
            except OSError:
                # Vanished between hashing and the group build (issue #668).
                continue
            groups.append(
                {
                    "hash": digest,
                    "size": size,
                    "keep": matches[0].relative_to(app.DATA_FOLDER).as_posix(),
                    "duplicates": [p.relative_to(app.DATA_FOLDER).as_posix() for p in matches[1:]],
                    "all": [p.relative_to(app.DATA_FOLDER).as_posix() for p in matches],
                }
            )
    return groups
