"""LLM REST API (/api/llm/*) extracted from app.py (issue #519).

The nine view functions keep their original endpoint names (``llm_images``,
``llm_image``, ``llm_recent``, ``llm_folders``, ``llm_tags``, ``llm_delete``,
``llm_bulk_delete``, ``llm_dedup``, ``llm_task_run``), URL paths, auth scopes,
and rate limits. They are registered onto the Flask app by
:func:`register_llm_routes`, which ``app.py`` calls with its
``log_security_event`` audit logger so this module stays free of app wiring
and importing ``app`` here never becomes circular.
"""

from __future__ import annotations

import os
from pathlib import Path

from flask import request

from auth import require_api_key_with_scope
from security import rate_limit, sanitize_path
from tag_store import MAX_TAG_CHARS, MAX_TAGS_PER_REQUEST, normalize_tags
from thumbnails import batch_remove_thumbnails, remove_thumbnail_cache_for
from trash import move_to_trash
from webhook_tasks import _validate_task_name

# Destructive-operation guardrails for the LLM endpoints (issue #199)
LLM_BULK_DELETE_MAX_ITEMS = int(os.environ.get("LLM_BULK_DELETE_MAX_ITEMS", "500"))
LLM_DEDUP_MAX_REMOVALS = int(os.environ.get("LLM_DEDUP_MAX_REMOVALS", "200"))

# LLM enumeration endpoints (/api/llm/images, /api/llm/folders, /api/llm/recent)
# must search and page across the whole gallery, not just the first
# GALLERY_SCAN_LIMIT items (issue #423). They request this higher bound so a
# very large gallery cannot make a single request walk the tree unboundedly.
LLM_ENUMERATION_LIMIT = 50_000


def load_env_config() -> None:
    """(Re)read the LLM guardrail limits from the environment.

    Called once at import and again by ``app.py`` after importing the module so
    that reloading ``app`` re-reads ``LLM_BULK_DELETE_MAX_ITEMS`` /
    ``LLM_DEDUP_MAX_REMOVALS`` exactly as the pre-extraction module-level
    constants did.
    """
    global LLM_BULK_DELETE_MAX_ITEMS, LLM_DEDUP_MAX_REMOVALS
    LLM_BULK_DELETE_MAX_ITEMS = int(os.environ.get("LLM_BULK_DELETE_MAX_ITEMS", "500"))
    LLM_DEDUP_MAX_REMOVALS = int(os.environ.get("LLM_DEDUP_MAX_REMOVALS", "200"))


load_env_config()


def _non_object_json_body_error() -> tuple[dict, int]:
    """Return a fresh 400 response for a request body that is not a JSON object.

    The body is built per call rather than shared from a module-level
    constant: it is handed to Flask's JSON provider as the response body, so
    a shared dict could carry an in-place mutation across requests.
    """
    return {"error": "JSON body must be an object"}, 400


def json_object_payload() -> tuple[dict | None, tuple[dict, int] | None]:
    """Parse the request JSON body, requiring a JSON object when one is present.

    Returns ``(payload, None)`` on success, or ``(None, (body, status))`` for
    the caller to return directly. A body that parses to a non-object (array,
    string, number, boolean, null) or fails to parse is rejected with 400
    before any endpoint touches payload fields (issue #574): the historical
    ``request.get_json(silent=True) or {}`` only caught falsy parses, so a
    truthy non-object reached ``.get()`` and raised ``AttributeError`` — an
    HTTP 500 for what is a client mistake. An absent body keeps the empty-dict
    fallback so existing missing-body behavior (field-level 400s, dedup
    dry-run, 404 on disabled task runs) is unchanged.
    """
    body = request.get_json(silent=True)
    if isinstance(body, dict):
        return body, None
    if body is not None:
        return None, _non_object_json_body_error()
    # ``get_json(silent=True)`` collapses absent, malformed, and literal
    # ``null`` bodies to None. A JSON content type with a non-blank body is
    # one of the latter two: reject it instead of silently treating it as an
    # empty payload. A blank body is treated as absent.
    if request.is_json and request.get_data(as_text=True).strip():
        return None, _non_object_json_body_error()
    return {}, None


def _invalid_bool_flag(payload: dict, *keys: str) -> str | None:
    """Return the first key in ``keys`` that is present but not a JSON boolean.

    Destructive/behavioral LLM flags (``remove``, ``delete``, ``dry_run``) must
    be JSON booleans (issue #572): Python truthiness made the string ``"false"``
    authorize deletion, and ``bool(...)`` silently accepted any arbitrary value.
    A present-but-non-boolean value fails closed with a 400 before any file or
    thumbnail mutation; absent keys keep their documented defaults.
    """
    for key in keys:
        if key in payload and not isinstance(payload[key], bool):
            return key
    return None


def _page_images(app_module, paginated) -> list[dict[str, object]]:
    """Build the ``images`` list for a paginated media endpoint.

    Shared tail of ``llm_images`` and ``llm_recent``: re-resolve each page item
    against DATA_FOLDER (issue #480) so a vanished file cannot raise here, load
    the page's tags in one tag-store query, then emit ``media_metadata`` per
    item, dropping items that vanish between the walk and metadata so the page
    stays 200.
    """
    page_rel: dict[Path, str] = {}
    for item in paginated:
        rel_path = app_module._gallery_item_rel_path(item)
        if rel_path is not None:
            page_rel[item] = rel_path
    tags_by_path = app_module._tag_store().get_tags_for_paths(list(page_rel.values()))
    images: list[dict[str, object]] = []
    for item in paginated:
        rel_path = page_rel.get(item)
        if rel_path is None:
            continue
        try:
            images.append(app_module.media_metadata(item, tags_by_path.get(rel_path, [])))
        except (OSError, ValueError):
            continue
    return images


def _page_has_more(has_more: bool, scan_truncated: bool, page: int, per_page: int, total: int) -> bool:
    """Merge in-window paging with scan truncation into a terminal ``has_more``.

    ``has_more`` comes from ``_paginate``: more items remain inside the
    collected window. ``scan_truncated`` says the walk stopped at the
    enumeration cap with eligible items unseen (#708), so while the requested
    page still starts inside the window ``has_more`` stays true. A page
    starting at or beyond the window is the terminal page — empty past the
    cap — and reports ``has_more=false`` so clients stop paging (#729); the
    ``truncated`` response field says the scan was capped rather than the
    gallery fully enumerated.
    """
    return has_more or (scan_truncated and (page - 1) * per_page < total)


def _app():
    """Return the live ``app`` module.

    The endpoints below rely on ``DATA_FOLDER`` and the gallery-scan/pagination
    helpers, the tag-store singleton, ``media_metadata`` and
    ``find_duplicate_media``. The scan/media helpers live in
    ``gallery_scan.py`` (issue #521) and the configured-task runner lives in
    ``webhook_tasks.py`` (issue #497); ``app.py`` re-imports the moved
    symbols, so resolving through ``app`` at call time keeps monkeypatching of
    ``app`` attributes effective and avoids a circular import.
    """
    import app

    return app


def register_llm_routes(app, log_security_event) -> None:
    """Register the /api/llm/* REST routes on ``app``.

    ``log_security_event`` is the app's structured audit logger; it is passed
    in (rather than imported from ``app``) to keep this module importable
    without the Flask app module.
    """

    @app.route("/api/llm/images")
    @require_api_key_with_scope("read")
    @rate_limit(max_requests=60, window=60)
    def llm_images():
        app_module = _app()
        query = request.args.get("q", "").strip().lower()
        page, per_page = app_module._parse_pagination(request.args)
        all_media, scan_truncated = app_module.scan_gallery_items(
            kind="media", limit=LLM_ENUMERATION_LIMIT
        )
        filtered: list[Path] = []
        # Guard the post-walk relative_to() calls (issue #480): a path that no longer
        # resolves against DATA_FOLDER is dropped rather than raising ValueError and
        # returning 500 for the whole request.
        for item in all_media:
            rel_path = app_module._gallery_item_rel_path(item)
            if rel_path is None:
                continue
            # rel_path always ends in item.name, so a query matching the name
            # also matches rel_path; one containment test decides both.
            if query and query not in rel_path.lower():
                continue
            filtered.append(item)
        paginated, total, pg, pp, has_more = app_module._paginate(filtered, page=page, per_page=per_page)
        # Truncated scans keep has_more true inside the window (#708); pages starting past it are terminal (#729).
        has_more = _page_has_more(has_more, scan_truncated, pg, pp, total)
        images = _page_images(app_module, paginated)
        return {
            "images": images,
            "count": len(images),
            "total": total,
            "page": pg,
            "per_page": pp,
            "has_more": has_more,
            "truncated": scan_truncated,
        }

    @app.route("/api/llm/image/<path:relpath>")
    @require_api_key_with_scope("read")
    @rate_limit(max_requests=60, window=60)
    def llm_image(relpath: str):
        app_module = _app()
        if not sanitize_path(relpath):
            return {"error": "Invalid path"}, 400
        media_path = app_module.source_file_path(relpath)
        # One shared guard for every media-serving route (issue #611): reject
        # a symlink that resolves outside DATA_FOLDER (e.g. foo.png ->
        # /etc/passwd, #447) or into a hidden path such as .trash/, so a
        # read-scoped LLM API key holder cannot obtain media_metadata() for
        # trashed media or an arbitrary filesystem target.
        if not app_module.is_servable_media(media_path):
            return {"error": "Image not found"}, 404
        return app_module.media_metadata(media_path)

    @app.route("/api/llm/recent")
    @require_api_key_with_scope("read")
    @rate_limit(max_requests=60, window=60)
    def llm_recent():
        app_module = _app()
        page, per_page = app_module._parse_pagination(request.args)
        # Guard the post-walk sort key (issue #480): the gallery scan swallows
        # OSError during the walk, but the sort's stat() runs afterwards, so a file
        # that vanished (or hit an NFS attr-cache blip) between the walk and the sort
        # raised an uncaught OSError, returning 500 for the whole request. Capture the
        # mtime in the guarded loop instead: a file whose stat raises here is dropped
        # and counted, and the sort uses the captured value so no second stat can race.
        all_media: list[tuple[float, Path]] = []
        skipped = 0
        scanned_items, scan_truncated = app_module.scan_gallery_items(
            kind="media", limit=LLM_ENUMERATION_LIMIT
        )
        for item in scanned_items:
            try:
                mtime = item.stat().st_mtime
            except (OSError, ValueError):
                skipped += 1
                continue
            all_media.append((mtime, item))
        all_media.sort(key=lambda entry: entry[0], reverse=True)
        paginated, total, pg, pp, has_more = app_module._paginate(all_media, page=page, per_page=per_page)
        # Truncated scans keep has_more true inside the window (#708); pages starting past it are terminal (#729).
        has_more = _page_has_more(has_more, scan_truncated, pg, pp, total)
        images = _page_images(app_module, [item for _mtime, item in paginated])
        return {
            "images": images,
            "count": len(images),
            "total": total,
            "page": pg,
            "per_page": pp,
            "has_more": has_more,
            "truncated": scan_truncated,
            "skipped_count": skipped,
        }

    @app.route("/api/llm/folders")
    @require_api_key_with_scope("read")
    @rate_limit(max_requests=60, window=60)
    def llm_folders():
        app_module = _app()
        page, per_page = app_module._parse_pagination(request.args)
        all_folders = [{"rel_path": "", "name": "", "parent": None}]
        scanned_folders, scan_truncated = app_module.scan_gallery_items(
            kind="folders", limit=LLM_ENUMERATION_LIMIT
        )
        # Guard the post-walk relative_to() calls (issue #480): folder.relative_to and
        # its parent's relative_to raise ValueError if the directory is no longer
        # relative to DATA_FOLDER (e.g. moved or replaced by a symlink mid-walk).
        # Without this guard a single such folder returns 500 for the whole request;
        # skip it and continue with the rest of the page instead.
        for folder in scanned_folders:
            try:
                rel_path = folder.relative_to(app_module.DATA_FOLDER).as_posix()
                parent = (
                    ""
                    if folder.parent == app_module.DATA_FOLDER
                    else folder.parent.relative_to(app_module.DATA_FOLDER).as_posix()
                )
            except (OSError, ValueError):
                continue
            all_folders.append({"rel_path": rel_path, "name": folder.name, "parent": parent})
        paginated, total, pg, pp, has_more = app_module._paginate(all_folders, page=page, per_page=per_page)
        # total excludes the synthetic root so it matches has_more's math (issue #480).
        visible_count = len(all_folders) - 1
        # Truncated scans keep has_more true inside the window (#708); pages starting past it are terminal (#729).
        has_more = _page_has_more(has_more, scan_truncated, pg, pp, total)
        return {
            "folders": paginated,
            "count": len(paginated),
            "total": visible_count,
            "page": pg,
            "per_page": pp,
            "has_more": has_more,
            "truncated": scan_truncated,
        }

    @app.route("/api/llm/tags", methods=["POST"])
    @require_api_key_with_scope("write")
    @rate_limit(max_requests=30, window=60)
    def llm_tags():
        app_module = _app()
        payload, payload_error = json_object_payload()
        if payload_error is not None:
            log_security_event("llm_tags", "rejected", reason="non_object_json_body")
            return payload_error
        rel_paths = payload.get("rel_paths") or payload.get("images") or payload.get("rel_path")
        tags = payload.get("tags") or payload.get("tag")
        action = str(payload.get("action", "add")).strip().lower()
        if isinstance(rel_paths, str):
            rel_paths = [rel_paths]
        if isinstance(tags, str):
            tags = [tags]
        if not isinstance(rel_paths, list) or not isinstance(tags, list) or action not in {"add", "remove"}:
            return {"error": "rel_paths/images, tags, and action=add|remove are required"}, 400
        # Count cap applies to the raw list before dedup so batches of many
        # duplicate entries cannot bypass it; the length cap is enforced for
        # adds only, so tags stored before the cap can still be removed.
        if len(tags) > MAX_TAGS_PER_REQUEST:
            log_security_event("llm_tags", "rejected", reason="tag_limit_exceeded")
            return {"error": f"Too many tags (max {MAX_TAGS_PER_REQUEST} per request)"}, 400
        normalized_tags = normalize_tags(tags)
        if action == "add" and any(len(tag) > MAX_TAG_CHARS for tag in normalized_tags):
            log_security_event("llm_tags", "rejected", reason="tag_limit_exceeded")
            return {"error": f"Tag exceeds maximum length of {MAX_TAG_CHARS} characters"}, 400
        store = app_module._tag_store()
        updated = []
        for rel_path in rel_paths:
            if not isinstance(rel_path, str) or not sanitize_path(rel_path):
                continue
            safe_rel_path = app_module.sanitize_rel_path(rel_path)
            media_path = app_module.source_file_path(safe_rel_path)
            if app_module.is_servable_media(media_path):
                if action == "remove":
                    store.remove_tags(safe_rel_path, normalized_tags)
                else:
                    store.add_tags(safe_rel_path, normalized_tags)
                updated.append(safe_rel_path)
        log_security_event("llm_tags", "success", action=action, updated=len(updated), tags=normalized_tags)
        return {"status": "ok", "action": action, "updated": updated, "tags": normalized_tags}

    @app.route("/api/llm/delete", methods=["POST"])
    @require_api_key_with_scope("write")
    @rate_limit(max_requests=20, window=60)
    def llm_delete():
        app_module = _app()
        payload, payload_error = json_object_payload()
        if payload_error is not None:
            log_security_event("llm_delete", "rejected", reason="non_object_json_body")
            return payload_error
        rel_path = str(payload.get("rel_path") or payload.get("image") or "")
        if not rel_path or not sanitize_path(rel_path):
            return {"error": "Valid rel_path is required"}, 400
        safe_rel_path = app_module.sanitize_rel_path(rel_path)
        media_path = app_module.source_file_path(safe_rel_path)
        # The resolved-path guard (issue #611): a symlink into .trash/ or
        # another hidden path is not movable media, so a write-scoped key
        # cannot move it or its trash entry.
        if not app_module.is_servable_media(media_path):
            return {"error": "Image not found"}, 404
        invalid = _invalid_bool_flag(payload, "dry_run")
        if invalid is not None:
            log_security_event("llm_delete", "rejected", reason="non_boolean_flag", flag=invalid)
            return {"error": "dry_run must be a boolean"}, 400
        dry_run = payload.get("dry_run", False)
        moved = False
        if not dry_run:
            moved = move_to_trash(media_path, app_module.DATA_FOLDER)
            if moved:
                remove_thumbnail_cache_for(safe_rel_path)
        log_security_event("llm_delete", "success" if (moved and not dry_run) else "dry_run", target=safe_rel_path, dry_run=dry_run)
        app_module._invalidate_gallery_scan_cache()
        return {"deleted": moved if not dry_run else True, "rel_path": safe_rel_path, "dry_run": dry_run}, 200

    @app.route("/api/llm/bulk-delete", methods=["POST"])
    @require_api_key_with_scope("write")
    @rate_limit(max_requests=10, window=60)
    def llm_bulk_delete():
        app_module = _app()
        payload, payload_error = json_object_payload()
        if payload_error is not None:
            log_security_event("llm_bulk_delete", "rejected", reason="non_object_json_body")
            return payload_error
        rel_paths = payload.get("rel_paths") or payload.get("images") or []
        if not isinstance(rel_paths, list):
            return {"error": "rel_paths/images must be a list"}, 400
        # Guard: cap item count (issue #199)
        if len(rel_paths) > LLM_BULK_DELETE_MAX_ITEMS:
            log_security_event("llm_bulk_delete", "rejected", reason="exceeds_max_items", count=len(rel_paths), max_items=LLM_BULK_DELETE_MAX_ITEMS)
            return {"error": f"Too many items. Maximum is {LLM_BULK_DELETE_MAX_ITEMS}."}, 422
        invalid = _invalid_bool_flag(payload, "dry_run")
        if invalid is not None:
            log_security_event("llm_bulk_delete", "rejected", reason="non_boolean_flag", flag=invalid)
            return {"error": "dry_run must be a boolean"}, 400
        dry_run = payload.get("dry_run", False)
        deleted = []
        skipped = []
        purged_thumbnails: list[str] = []
        for rel_path in rel_paths:
            if not isinstance(rel_path, str) or not sanitize_path(rel_path):
                log_security_event("llm_bulk_delete", "denied", reason="invalid_path", rel_path=str(rel_path))
                skipped.append(str(rel_path))
                continue
            safe_rel_path = app_module.sanitize_rel_path(rel_path)
            media_path = app_module.source_file_path(safe_rel_path)
            if not app_module.is_servable_media(media_path):
                skipped.append(safe_rel_path)
                continue
            if dry_run:
                deleted.append(safe_rel_path)
            elif move_to_trash(media_path, app_module.DATA_FOLDER):
                purged_thumbnails.append(safe_rel_path)
                deleted.append(safe_rel_path)
            else:
                skipped.append(safe_rel_path)
        if purged_thumbnails:
            batch_remove_thumbnails(purged_thumbnails)
        log_security_event("llm_bulk_delete", "success" if (deleted and not dry_run) else "dry_run", deleted=len(deleted), skipped=len(skipped), dry_run=dry_run)
        app_module._invalidate_gallery_scan_cache()
        return {"deleted": deleted, "skipped": skipped, "deleted_count": len(deleted), "skipped_count": len(skipped), "dry_run": dry_run}

    @app.route("/api/llm/dedup", methods=["POST"])
    @require_api_key_with_scope("write")
    @rate_limit(max_requests=5, window=60)
    def llm_dedup():
        app_module = _app()
        payload, payload_error = json_object_payload()
        if payload_error is not None:
            log_security_event("llm_dedup", "rejected", reason="non_object_json_body")
            return payload_error
        invalid = _invalid_bool_flag(payload, "remove", "delete")
        if invalid is not None:
            log_security_event("llm_dedup", "rejected", reason="non_boolean_flag", flag=invalid)
            return {"error": f"{invalid} must be a boolean"}, 400
        remove = bool(payload.get("remove") or payload.get("delete"))
        try:
            limit = max(1, min(100, int(payload.get("limit", "0") or "0"))) if payload.get("limit") else None
        except (ValueError, TypeError):
            limit = None
        groups = app_module.find_duplicate_media()
        if limit is not None:
            groups = groups[:limit]
        removed = []
        if remove:
            # Guard: cap total removal count (issue #199)
            estimated_removals = sum(len(g["duplicates"]) for g in groups)
            if estimated_removals > LLM_DEDUP_MAX_REMOVALS:
                log_security_event("llm_dedup", "rejected", reason="exceeds_max_removals", estimated=estimated_removals, max_removals=LLM_DEDUP_MAX_REMOVALS)
                return {"error": f"Too many duplicates to remove. Maximum is {LLM_DEDUP_MAX_REMOVALS}."}, 422
            for group in groups:
                for rel_path in group["duplicates"]:
                    media_path = app_module.source_file_path(str(rel_path))
                    if media_path.exists() and move_to_trash(media_path, app_module.DATA_FOLDER):
                        removed.append(str(rel_path))
            if removed:
                batch_remove_thumbnails([str(r) for r in removed])
        log_security_event("llm_dedup", "success", groups=len(groups), removed=len(removed), dry_run=not remove)
        if remove:
            return {"duplicate_groups": groups, "group_count": len(groups), "dry_run": False, "removed": removed, "deleted_count": len(removed)}
        return {"duplicate_groups": groups, "group_count": len(groups), "dry_run": True, "skipped_count": 0, "deleted_count": 0}

    @app.route("/api/llm/task/run", methods=["POST"])
    @require_api_key_with_scope("write")
    @rate_limit(max_requests=10, window=60)
    def llm_task_run():
        app_module = _app()
        data, payload_error = json_object_payload()
        if payload_error is not None:
            log_security_event("llm_task_run", "rejected", reason="non_object_json_body")
            return payload_error
        task = data.get("task", "")
        if not isinstance(task, str):
            # Guard (issue #582): a truthy non-string task passes the falsy check
            # below and raises TypeError inside _validate_task_name -> HTTP 500.
            log_security_event("llm_task_run", "rejected", reason="invalid_task_value_type")
            return {"error": "task must be a string"}, 400
        if task:
            validation_error = _validate_task_name(task)
            if validation_error is not None:
                return {"error": validation_error}, 400
        body, status = app_module.run_configured_task(data, log_security_event)
        app_module._invalidate_gallery_scan_cache()
        return body, status
