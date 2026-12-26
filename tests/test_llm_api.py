import contextlib
import sys
import time
from pathlib import Path

import pytest

import llm_api
from conftest import auth_header, build_client


def _reset_rate_limiters():
    """Clear rate-limiter state so unrelated 429s cannot mask validation asserts."""
    from security import FALLBACK_LIMITER, _primary_limiter

    FALLBACK_LIMITER.reset()
    if _primary_limiter is not None and _primary_limiter is not FALLBACK_LIMITER:
        client = getattr(_primary_limiter, "_client", None)
        prefix = getattr(_primary_limiter, "_prefix", "")
        if client is not None and prefix:
            with contextlib.suppress(Exception):
                keys = list(client.scan_iter(match=f"{prefix}:*"))
                if keys:
                    client.delete(*keys)


@pytest.fixture(autouse=True)
def reset_rate_limiters():
    """Reset rate limiter state before each test to avoid cross-test interference."""
    _reset_rate_limiters()


def _fresh_app():
    """The freshly re-imported ``app`` module that the LLM routes actually run in.

    ``build_client`` pops and re-imports ``app`` (re-pointing its ``DATA_FOLDER``
    at the test's tmp dir), so a top-level ``import app`` would be stale; this
    grabs the live module the routes share globals with.
    """
    return sys.modules["app"]


def _fresh_webhook_tasks():
    """The freshly re-imported ``webhook_tasks`` module owning the task subprocess.

    ``build_client`` pops and re-imports ``app`` (and with it ``webhook_tasks``,
    which binds ``WEBHOOK_SECRET`` and the task slot at import time), so a
    top-level ``import webhook_tasks`` would be stale; this grabs the live
    module whose ``subprocess`` the task runner actually calls.
    """
    return sys.modules["webhook_tasks"]


def test_llm_api_requires_configured_valid_bearer_token(monkeypatch, tmp_path):
    client, _ = build_client(monkeypatch, tmp_path)

    assert client.get("/api/llm/images").status_code == 401
    assert client.get("/api/llm/images", headers=auth_header("wrong")).status_code == 401
    assert client.get("/api/llm/images", headers=auth_header()).status_code == 200


def test_llm_api_non_ascii_bearer_token_rejected(monkeypatch, tmp_path):
    """A non-ASCII bearer token must fail closed with 401, not 500 (issue #653).

    ``secrets.compare_digest()`` only accepts ASCII ``str`` arguments, so the
    raw ``str`` comparison raised ``TypeError: comparing strings with
    non-ASCII characters is not supported`` and the request escaped as an
    HTTP 500 instead of the normal unauthorized response.
    """
    client, _ = build_client(monkeypatch, tmp_path)

    resp = client.get("/api/llm/images", headers=auth_header("agent-ké"))

    assert resp.status_code == 401
    assert resp.get_json()["error"] == "Bearer token required"

    # The ASCII happy path is unaffected by the byte-encoding comparison.
    assert client.get("/api/llm/images", headers=auth_header()).status_code == 200


def test_llm_api_non_ascii_bearer_token_matches_configured_key(monkeypatch, tmp_path):
    """A configured non-ASCII API key still authenticates (issue #653).

    Comparing the UTF-8 byte encodings keeps the check constant-time and
    lets a legitimately non-ASCII key match, while a wrong non-ASCII token
    still fails closed with a 401.
    """
    client, _ = build_client(
        monkeypatch,
        tmp_path,
        api_keys=None,
        extra_env={"LLM_READ_API_KEYS": "agent-ké"},
    )

    ok = client.get("/api/llm/images", headers=auth_header("agent-ké"))
    assert ok.status_code == 200

    wrong = client.get("/api/llm/images", headers=auth_header("agent-kéx"))
    assert wrong.status_code == 401
    assert wrong.get_json()["error"] == "Bearer token required"


def test_llm_api_reports_unconfigured_keys(monkeypatch, tmp_path):
    client, _ = build_client(monkeypatch, tmp_path, api_keys=None, auth_type="none")

    resp = client.get("/api/llm/images")

    assert resp.status_code == 403
    assert resp.get_json()["error"] == "LLM API keys are not configured"


def test_llm_images_search_metadata_recent_and_folders(monkeypatch, tmp_path):
    client, _ = build_client(monkeypatch, tmp_path)

    images = client.get("/api/llm/images?q=cat", headers=auth_header())
    assert images.status_code == 200
    payload = images.get_json()
    assert payload["count"] == 1
    assert payload["images"][0]["rel_path"] == "cats/cat.jpg"

    image = client.get("/api/llm/image/cats/cat.jpg", headers=auth_header())
    assert image.status_code == 200
    assert image.get_json()["media_type"] == "image"

    recent = client.get("/api/llm/recent?limit=2", headers=auth_header())
    assert recent.status_code == 200
    assert recent.get_json()["count"] == 2

    folders = client.get("/api/llm/folders", headers=auth_header())
    assert folders.status_code == 200
    folders_payload = folders.get_json()
    assert any(folder["rel_path"] == "cats" for folder in folders_payload["folders"])
    # The fixture has one real subfolder ("cats"); the synthetic root must
    # not be counted in ``total`` (issue #480 review).
    assert folders_payload["total"] == 1


def test_llm_image_rejects_symlink_outside_data_folder(monkeypatch, tmp_path):
    """#447: a symlink under DATA_FOLDER pointing outside must return 404."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    (data_dir / "foo.png").symlink_to("/etc/passwd")

    resp = client.get("/api/llm/image/foo.png", headers=auth_header())
    assert resp.status_code == 404


def test_llm_image_serves_symlink_inside_data_folder(monkeypatch, tmp_path):
    """#447: a symlink resolving back inside DATA_FOLDER is still served."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    (data_dir / "foo.png").symlink_to(data_dir / "cats" / "cat.jpg")

    resp = client.get("/api/llm/image/foo.png", headers=auth_header())
    assert resp.status_code == 200
    assert resp.get_json()["name"] == "foo.png"


def test_llm_image_rejects_symlink_into_excluded_path(monkeypatch, tmp_path):
    """#611: a symlink resolving into .trash/, .thumb_cache/ or another
    dot-prefixed path must return 404, not the metadata of hidden media.

    is_media_file() accepts a symlink whose target stays inside DATA_FOLDER,
    so the old lexical-only check let <data>/link.png -> .trash/secret.png
    return the size and mtime of a deleted file to a read-scoped key.
    """
    client, data_dir = build_client(monkeypatch, tmp_path)

    trash = data_dir / ".trash"
    trash.mkdir()
    (trash / "secret.png").write_bytes(b"trashed media bytes")
    hidden = data_dir / ".hidden"
    hidden.mkdir()
    (hidden / "known.png").write_bytes(b"hidden media bytes")
    cache = data_dir / ".thumb_cache"
    (cache / "cached.png").write_bytes(b"cached media bytes")

    # Absolute target, relative target, thumbnail cache, and a symlinked
    # excluded directory: the request path is lexically ordinary in each case.
    (data_dir / "link.png").symlink_to(trash / "secret.png")
    (data_dir / "rel_link.png").symlink_to(Path(".trash/secret.png"))
    (data_dir / "cache_link.png").symlink_to(cache / "cached.png")
    (data_dir / "dir_link").symlink_to(hidden, target_is_directory=True)

    for request_path in ("link.png", "rel_link.png", "cache_link.png", "dir_link/known.png"):
        resp = client.get(f"/api/llm/image/{request_path}", headers=auth_header())
        assert resp.status_code == 404, f"{request_path} must return 404"
        assert resp.get_json() == {"error": "Image not found"}


def test_llm_write_endpoints_reject_symlink_into_excluded_path(monkeypatch, tmp_path):
    """#611 review: the tags/delete/bulk-delete guards apply the same
    resolved-path rule. A symlink into an excluded path is neither taggable
    nor movable media, so a write-scoped key cannot act on it or its target."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    trash = data_dir / ".trash"
    trash.mkdir()
    (trash / "secret.png").write_bytes(b"trashed media bytes")
    (data_dir / "link.png").symlink_to(trash / "secret.png")

    delete = client.post("/api/llm/delete", json={"rel_path": "link.png"}, headers=auth_header())
    assert delete.status_code == 404
    assert (data_dir / "link.png").is_symlink()
    assert (trash / "secret.png").exists()

    bulk = client.post(
        "/api/llm/bulk-delete", json={"rel_paths": ["link.png", "sample.png"]}, headers=auth_header()
    )
    assert bulk.status_code == 200
    body = bulk.get_json()
    assert body["deleted"] == ["sample.png"]
    assert body["skipped"] == ["link.png"]

    tags = client.post("/api/llm/tags", json={"rel_path": "link.png", "tags": ["doomed"]}, headers=auth_header())
    assert tags.status_code == 200
    assert tags.get_json()["updated"] == []


def test_llm_delete_and_bulk_delete_do_not_require_csrf(monkeypatch, tmp_path):
    client, data_dir = build_client(monkeypatch, tmp_path)

    delete = client.post("/api/llm/delete", json={"rel_path": "cats/cat.jpg"}, headers=auth_header())
    assert delete.status_code == 200
    assert delete.get_json()["deleted"] is True
    assert not (data_dir / "cats" / "cat.jpg").exists()

    bulk = client.post("/api/llm/bulk-delete", json={"rel_paths": ["sample.png"]}, headers=auth_header())
    assert bulk.status_code == 200
    assert bulk.get_json()["deleted"] == ["sample.png"]
    assert not (data_dir / "sample.png").exists()


def test_llm_dedup_dry_run_and_remove(monkeypatch, tmp_path):
    client, data_dir = build_client(monkeypatch, tmp_path)

    dry_run = client.post("/api/llm/dedup", json={}, headers=auth_header())
    assert dry_run.status_code == 200
    dry_payload = dry_run.get_json()
    assert dry_payload["dry_run"] is True
    assert dry_payload["group_count"] == 1
    assert "removed" not in dry_payload
    assert "deleted_count" in dry_payload
    assert "skipped_count" in dry_payload

    remove = client.post("/api/llm/dedup", json={"remove": True}, headers=auth_header())
    assert remove.status_code == 200
    payload = remove.get_json()
    assert payload["dry_run"] is False
    assert payload["removed"] == ["sample.png"]
    assert not (data_dir / "sample.png").exists()


def test_llm_tags_and_task_run(monkeypatch, tmp_path):
    monkeypatch.setenv("WEBHOOK_ENABLED", "true")
    monkeypatch.setenv("WEBHOOK_TASK_ECHO", "python3 -c \"import sys;print(sys.argv[1])\" {params.value}")
    client, _ = build_client(monkeypatch, tmp_path)

    tags = client.post(
        "/api/llm/tags",
        json={"rel_path": "sample.png", "tag": "miso", "action": "add"},
        headers=auth_header(),
    )
    assert tags.status_code == 200
    assert tags.get_json()["updated"] == ["sample.png"]

    task = client.post(
        "/api/llm/task/run",
        json={"task": "echo", "params": {"value": "hello"}},
        headers=auth_header(),
    )
    assert task.status_code == 200
    assert task.get_json()["stdout"].strip() == "hello"


def test_tags_persist_and_are_included_in_image_metadata(monkeypatch, tmp_path):
    import importlib

    tag_database = tmp_path / "tags.sqlite3"
    client, _ = build_client(
        monkeypatch,
        tmp_path,
        extra_env={"TAG_DATABASE": str(tag_database)},
    )
    with client.session_transaction() as session:
        session["authenticated"] = True
        session["csrf_token"] = "test-csrf-token"

    browser_tag = client.post(
        "/tag",
        data={
            "rel_path": "sample.png",
            "tag": " favorite ",
            "csrf_token": "test-csrf-token",
        },
    )
    assert browser_tag.status_code == 200

    api_tag = client.post(
        "/api/llm/tags",
        json={
            "images": ["sample.png"],
            "tags": ["portrait", " portrait "],
            "action": "add",
        },
        headers=auth_header(),
    )
    assert api_tag.status_code == 200
    assert api_tag.get_json()["tags"] == ["portrait"]
    assert tag_database.exists()

    # Recreate the application to prove the tags came from durable storage.
    import app

    reloaded_app = importlib.reload(app)
    reloaded_client = reloaded_app.app.test_client()
    images = reloaded_client.get(
        "/api/llm/images?q=sample",
        headers=auth_header(),
    )
    assert images.status_code == 200
    assert images.get_json()["images"][0]["tags"] == ["favorite", "portrait"]

    remove_tag = reloaded_client.post(
        "/api/llm/tags",
        json={"rel_path": "sample.png", "tag": "portrait", "action": "remove"},
        headers=auth_header(),
    )
    assert remove_tag.status_code == 200
    image = reloaded_client.get(
        "/api/llm/image/sample.png",
        headers=auth_header(),
    )
    assert image.get_json()["tags"] == ["favorite"]


def test_add_tag_batch_inserts_multiple_tags_single_request(monkeypatch, tmp_path):
    """Regression test for #330: /tag route accepts multiple tags via tags[] form field."""
    import importlib

    tag_database = tmp_path / "tags.sqlite3"
    client, _ = build_client(
        monkeypatch,
        tmp_path,
        extra_env={"TAG_DATABASE": str(tag_database)},
    )
    with client.session_transaction() as session:
        session["authenticated"] = True
        session["csrf_token"] = "test-csrf-token"

    # Batch insert multiple tags in a single request using tags[] form field
    batch_tag = client.post(
        "/tag",
        data={
            "rel_path": "sample.png",
            "tags[]": ["alpha", "beta", "gamma"],
            "csrf_token": "test-csrf-token",
        },
    )
    assert batch_tag.status_code == 200

    # Verify all tags were added via durable storage
    import app

    reloaded_app = importlib.reload(app)
    reloaded_client = reloaded_app.app.test_client()
    images = reloaded_client.get(
        "/api/llm/images?q=sample",
        headers=auth_header(),
    )
    assert images.status_code == 200
    tags = images.get_json()["images"][0]["tags"]
    assert set(tags) == {"alpha", "beta", "gamma"}


def test_add_tag_single_tag_backward_compatible(monkeypatch, tmp_path):
    """Single-tag `tag` field still works for backward compatibility."""
    import importlib

    tag_database = tmp_path / "tags.sqlite3"
    client, _ = build_client(
        monkeypatch,
        tmp_path,
        extra_env={"TAG_DATABASE": str(tag_database)},
    )
    with client.session_transaction() as session:
        session["authenticated"] = True
        session["csrf_token"] = "test-csrf-token"

    single_tag = client.post(
        "/tag",
        data={
            "rel_path": "copy.png",
            "tag": "solo",
            "csrf_token": "test-csrf-token",
        },
    )
    assert single_tag.status_code == 200

    import app

    reloaded_app = importlib.reload(app)
    reloaded_client = reloaded_app.app.test_client()
    images = reloaded_client.get(
        "/api/llm/images?q=copy",
        headers=auth_header(),
    )
    assert images.status_code == 200
    assert images.get_json()["images"][0]["tags"] == ["solo"]


def test_sanitize_rel_path_normalizes_backslashes_before_normpath():
    """#649: backslashes are slash-normalized before normpath, so a
    backslashed ``..`` escape aborts instead of surviving as live ``../``."""
    from werkzeug.exceptions import NotFound

    import gallery_scan

    assert gallery_scan.sanitize_rel_path("a\\b\\c.png") == "a/b/c.png"
    with pytest.raises(NotFound):
        gallery_scan.sanitize_rel_path("foo\\..\\..\\secret.png")
    with pytest.raises(NotFound):
        gallery_scan.sanitize_rel_path("..\\..\\secret.png")


def test_add_tag_rejects_backslash_traversal_payload(monkeypatch, tmp_path):
    """#649: /tag must reject backslash-escaped parent-directory payloads and
    write no tag rows, like the sanitize_path-guarded routes."""
    tag_database = tmp_path / "tags.sqlite3"
    client, _ = build_client(
        monkeypatch,
        tmp_path,
        extra_env={"TAG_DATABASE": str(tag_database)},
    )
    with client.session_transaction() as session:
        session["authenticated"] = True
        session["csrf_token"] = "test-csrf-token"

    escape = client.post(
        "/tag",
        data={"rel_path": "foo\\..\\..\\secret.png", "tag": "sneaky", "csrf_token": "test-csrf-token"},
    )
    # ``sanitize_path`` rejects the payload (it contains ``..``); the 404
    # abort for the same shape is covered at the unit level by
    # ``test_sanitize_rel_path_normalizes_backslashes_before_normpath``.
    assert escape.status_code == 400

    absolute = client.post(
        "/tag",
        data={"rel_path": "/etc/passwd", "tag": "sneaky", "csrf_token": "test-csrf-token"},
    )
    assert absolute.status_code == 400

    store = _fresh_app()._tag_store()
    assert store.get_tags("foo/../../secret.png") == []
    assert store.get_tags("etc/passwd") == []


def test_add_tag_rejects_nonservable_media(monkeypatch, tmp_path):
    """#649: /tag matches /api/llm/tags — nonexistent or hidden paths write
    no tag rows; real servable media still tags fine."""
    tag_database = tmp_path / "tags.sqlite3"
    client, _ = build_client(
        monkeypatch,
        tmp_path,
        extra_env={"TAG_DATABASE": str(tag_database)},
    )
    with client.session_transaction() as session:
        session["authenticated"] = True
        session["csrf_token"] = "test-csrf-token"

    missing = client.post(
        "/tag",
        data={"rel_path": "missing.png", "tag": "ghost", "csrf_token": "test-csrf-token"},
    )
    assert missing.status_code == 404

    hidden = client.post(
        "/tag",
        data={"rel_path": ".thumb_cache/ghost.png", "tag": "ghost", "csrf_token": "test-csrf-token"},
    )
    assert hidden.status_code == 404

    store = _fresh_app()._tag_store()
    assert store.get_tags("missing.png") == []
    assert store.get_tags(".thumb_cache/ghost.png") == []

    ok = client.post(
        "/tag",
        data={"rel_path": "sample.png", "tag": "real", "csrf_token": "test-csrf-token"},
    )
    assert ok.status_code == 200
    assert store.get_tags("sample.png") == ["real"]

    # A backslash-nested path inside the gallery normalizes and tags cleanly.
    nested = client.post(
        "/tag",
        data={"rel_path": "cats\\cat.jpg", "tag": "nested", "csrf_token": "test-csrf-token"},
    )
    assert nested.status_code == 200
    assert store.get_tags("cats/cat.jpg") == ["nested"]


def test_read_key_rejected_from_task_run(monkeypatch, tmp_path):
    monkeypatch.setenv("WEBHOOK_ENABLED", "true")
    monkeypatch.setenv("WEBHOOK_TASK_ECHO", "python3 -c \"import sys;print(sys.argv[1])\" {params.value}")
    client, _ = build_client(
        monkeypatch,
        tmp_path,
        api_keys=None,
        extra_env={
            "LLM_READ_API_KEYS": "read-only-key",
            "LLM_WRITE_API_KEYS": "write-secret-key",
        },
    )

    read_task = client.post(
        "/api/llm/task/run",
        json={"task": "echo", "params": {"value": "hello"}},
        headers=auth_header("read-only-key"),
    )
    assert read_task.status_code == 401

    write_task = client.post(
        "/api/llm/task/run",
        json={"task": "echo", "params": {"value": "hello"}},
        headers=auth_header("write-secret-key"),
    )
    assert write_task.status_code == 200
    assert write_task.get_json()["stdout"].strip() == "hello"


def test_write_key_can_access_read_endpoints(monkeypatch, tmp_path):
    """Write-scoped keys should be accepted on read endpoints."""
    client, _ = build_client(monkeypatch, tmp_path, api_keys="write-only-key")

    # Write key should work on read endpoints
    images = client.get("/api/llm/images", headers=auth_header("write-only-key"))
    assert images.status_code == 200


def test_read_key_rejected_from_write_endpoints(monkeypatch, tmp_path):
    """Read-scoped keys should be rejected from write endpoints."""
    client, data_dir = build_client(
        monkeypatch,
        tmp_path,
        auth_type="local",
        extra_env={
            "LLM_READ_API_KEYS": "read-only-key",
            "LLM_WRITE_API_KEYS": "write-secret-key",
        },
    )

    # Read key should NOT work on delete endpoint (requires write scope)
    delete = client.post("/api/llm/delete", json={"rel_path": "cats/cat.jpg"}, headers=auth_header("read-only-key"))
    assert delete.status_code == 401

    # Read key should NOT work on bulk-delete
    bulk = client.post("/api/llm/bulk-delete", json={"rel_paths": ["cats/cat.jpg"]}, headers=auth_header("read-only-key"))
    assert bulk.status_code == 401

    # Tag changes are writes even though tags appear in read metadata.
    tags = client.post(
        "/api/llm/tags",
        json={"rel_path": "sample.png", "tag": "miso", "action": "add"},
        headers=auth_header("read-only-key"),
    )
    assert tags.status_code == 401


def test_llm_bulk_delete_dry_run(monkeypatch, tmp_path):
    """Bulk delete dry_run mode should report targets without deleting."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    # Verify files exist before dry run
    assert (data_dir / "cats" / "cat.jpg").exists()

    # Dry run should report what would be deleted but not delete anything
    dry_run = client.post("/api/llm/bulk-delete", json={"rel_paths": ["cats/cat.jpg"], "dry_run": True}, headers=auth_header())
    assert dry_run.status_code == 200
    payload = dry_run.get_json()
    assert payload["dry_run"] is True
    assert "cats/cat.jpg" in payload["deleted"]
    assert (data_dir / "cats" / "cat.jpg").exists()

    # Actual delete should remove the file
    actual = client.post("/api/llm/bulk-delete", json={"rel_paths": ["cats/cat.jpg"]}, headers=auth_header())
    assert actual.status_code == 200
    assert not (data_dir / "cats" / "cat.jpg").exists()


def test_llm_browser_session_rejected_on_llm_endpoints(monkeypatch, tmp_path):
    """Browser session auth should be rejected on LLM API endpoints."""
    client, _ = build_client(monkeypatch, tmp_path, api_keys="test-key", auth_type="local")

    # Simulate browser session by setting session cookie
    with client.session_transaction() as sess:
        sess["authenticated"] = True
        sess["user_id"] = "test-user"

    # Should be rejected on read endpoint
    resp = client.get("/api/llm/images")
    assert resp.status_code == 403
    assert "Browser sessions are not accepted" in resp.get_json()["error"]

    # Should also be rejected on write endpoint
    delete_resp = client.post("/api/llm/delete", json={"rel_path": "cats/cat.jpg"})
    assert delete_resp.status_code == 403


def test_llm_dedup_dry_run_default(monkeypatch, tmp_path):
    """Dedup without remove flag should default to dry_run mode."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    # Verify files exist
    assert (data_dir / "sample.png").exists()
    assert (data_dir / "copy.png").exists()

    # No remove flag - should be dry_run
    resp = client.post("/api/llm/dedup", json={}, headers=auth_header())
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["dry_run"] is True
    # Files should still exist
    assert (data_dir / "sample.png").exists()
    assert (data_dir / "copy.png").exists()


def test_llm_delete_dry_run(monkeypatch, tmp_path):
    """Single delete dry_run mode should report without deleting."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    # Verify file exists
    assert (data_dir / "cats" / "cat.jpg").exists()

    # Dry run should not delete
    dry_run = client.post("/api/llm/delete", json={"rel_path": "cats/cat.jpg", "dry_run": True}, headers=auth_header())
    assert dry_run.status_code == 200
    payload = dry_run.get_json()
    assert payload.get("dry_run") is True
    # File should still exist
    assert (data_dir / "cats" / "cat.jpg").exists()

    # Actual delete should remove
    actual = client.post("/api/llm/delete", json={"rel_path": "cats/cat.jpg"}, headers=auth_header())
    assert actual.status_code == 200
    assert not (data_dir / "cats" / "cat.jpg").exists()


# Non-boolean destructive flags must fail closed before any mutation (#572).
_NON_BOOLEAN_VALUES = ["false", "true", 1, 0, 3.5, [], ["x"], {"a": 1}, None]


def _trash_entries(data_dir):
    trash = data_dir / ".trash"
    return list(trash.iterdir()) if trash.exists() else []


def test_llm_dedup_rejects_non_boolean_remove_and_delete_flags(monkeypatch, tmp_path):
    """#572: non-boolean remove/delete must 400 with gallery and trash untouched.

    The string "false" is truthy in Python, so the pre-fix ``bool(payload.get(...))``
    coerced it into authorizing deletion. Any present non-boolean value must be
    rejected before find_duplicate_media scans or move_to_trash runs, including
    the legacy ``delete`` alias and a valid false paired with an invalid alias.
    """
    client, data_dir = build_client(monkeypatch, tmp_path)

    for bad in _NON_BOOLEAN_VALUES:
        for flag in ("remove", "delete"):
            _reset_rate_limiters()
            resp = client.post("/api/llm/dedup", json={flag: bad}, headers=auth_header())
            assert resp.status_code == 400, (flag, bad)
            assert f"{flag} must be a boolean" in resp.get_json()["error"]

    _reset_rate_limiters()
    mixed = client.post("/api/llm/dedup", json={"remove": False, "delete": "false"}, headers=auth_header())
    assert mixed.status_code == 400

    assert (data_dir / "sample.png").exists()
    assert (data_dir / "copy.png").exists()
    assert _trash_entries(data_dir) == []


def test_llm_dedup_boolean_flags_preserve_behavior(monkeypatch, tmp_path):
    """#572: remove:false stays read-only; valid true (incl. legacy alias) deletes."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    false_run = client.post("/api/llm/dedup", json={"remove": False}, headers=auth_header())
    assert false_run.status_code == 200
    assert false_run.get_json()["dry_run"] is True
    assert (data_dir / "sample.png").exists()
    assert (data_dir / "copy.png").exists()

    alias = client.post("/api/llm/dedup", json={"delete": True}, headers=auth_header())
    assert alias.status_code == 200
    payload = alias.get_json()
    assert payload["dry_run"] is False
    assert payload["removed"] == ["sample.png"]
    assert not (data_dir / "sample.png").exists()


def test_llm_delete_rejects_non_boolean_dry_run(monkeypatch, tmp_path):
    """#572: /api/llm/delete must reject non-boolean dry_run before trashing."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    for bad in _NON_BOOLEAN_VALUES:
        _reset_rate_limiters()
        resp = client.post(
            "/api/llm/delete", json={"rel_path": "cats/cat.jpg", "dry_run": bad}, headers=auth_header()
        )
        assert resp.status_code == 400, bad
        assert "dry_run must be a boolean" in resp.get_json()["error"]
        assert (data_dir / "cats" / "cat.jpg").exists()
    assert _trash_entries(data_dir) == []

    false_run = client.post(
        "/api/llm/delete", json={"rel_path": "cats/cat.jpg", "dry_run": False}, headers=auth_header()
    )
    assert false_run.status_code == 200
    assert false_run.get_json()["dry_run"] is False
    assert not (data_dir / "cats" / "cat.jpg").exists()


def test_llm_bulk_delete_rejects_non_boolean_dry_run(monkeypatch, tmp_path):
    """#572: /api/llm/bulk-delete must reject non-boolean dry_run before trashing."""
    client, data_dir = build_client(monkeypatch, tmp_path)

    for bad in _NON_BOOLEAN_VALUES:
        _reset_rate_limiters()
        resp = client.post(
            "/api/llm/bulk-delete", json={"rel_paths": ["sample.png"], "dry_run": bad}, headers=auth_header()
        )
        assert resp.status_code == 400, bad
        assert "dry_run must be a boolean" in resp.get_json()["error"]
        assert (data_dir / "sample.png").exists()
    assert _trash_entries(data_dir) == []

    false_run = client.post(
        "/api/llm/bulk-delete", json={"rel_paths": ["sample.png"], "dry_run": False}, headers=auth_header()
    )
    assert false_run.status_code == 200
    assert false_run.get_json()["dry_run"] is False
    assert not (data_dir / "sample.png").exists()


# ---------------------------------------------------------------------------
# Regression tests for issue #574: the LLM mutation endpoints parsed bodies
# with ``request.get_json(silent=True) or {}``, which only hides the falsy
# parses, so a valid JSON array/string/number/boolean reached ``.get()`` and
# raised AttributeError -> HTTP 500 instead of a client validation error.
# ---------------------------------------------------------------------------

_NON_OBJECT_JSON_BODIES = [
    '["not-an-object"]',  # array
    '"just-a-string"',  # string
    "123",  # number
    "3.5",  # number
    "true",  # boolean
    "false",  # boolean (falsy parses the old `or {}` silently swallowed)
    "0",  # number (falsy parse, same)
    "null",  # null
    "{",  # malformed JSON with a JSON content type
]

_LLM_MUTATION_ROUTES = [
    "/api/llm/tags",
    "/api/llm/delete",
    "/api/llm/bulk-delete",
    "/api/llm/dedup",
    "/api/llm/task/run",
]


def test_llm_mutation_endpoints_reject_non_object_json_bodies(monkeypatch, tmp_path):
    """#574: arrays/strings/numbers/booleans/null must 400, not 500, with no mutation."""
    import thumbnails

    client, data_dir = build_client(monkeypatch, tmp_path)

    # A cached thumbnail for sample.png makes "no thumbnail was purged"
    # observable: the purge path deletes cache files by identity prefix, so
    # this file would have been removed by a body that reached that code.
    thumb_file = data_dir / ".thumb_cache" / thumbnails.thumbnail_filename(
        "sample.png", data_dir / "sample.png"
    )
    thumb_file.write_bytes(b"cached-thumbnail")

    for route in _LLM_MUTATION_ROUTES:
        for raw in _NON_OBJECT_JSON_BODIES:
            _reset_rate_limiters()
            resp = client.post(
                route, data=raw, content_type="application/json", headers=auth_header()
            )
            assert resp.status_code == 400, (route, raw, resp.status_code)
            assert "must be an object" in resp.get_json()["error"], (route, raw)

    # No gallery file was trashed, no tag was written, and no thumbnail was
    # purged en route.
    assert (data_dir / "sample.png").exists()
    assert (data_dir / "copy.png").exists()
    assert (data_dir / "cats" / "cat.jpg").exists()
    assert _trash_entries(data_dir) == []
    # The tag store is opened lazily on first use, so a rejected body must
    # never have created its SQLite database.
    assert not (data_dir / ".miso-gallery-tags.sqlite3").exists()
    assert thumb_file.exists()

    # Control: the cached thumbnail is purgeable, so its survival above is
    # meaningful rather than vacuous.
    thumbnails.batch_remove_thumbnails(["sample.png"])
    assert not thumb_file.exists()


def test_llm_task_run_non_object_body_does_not_spawn_subprocess(monkeypatch, tmp_path):
    """#574: with webhooks enabled, a non-object body must 400 before any task spawns."""
    monkeypatch.setenv("WEBHOOK_ENABLED", "true")
    monkeypatch.setenv("WEBHOOK_TASK_ECHO", "python3 -c \"import sys;print(sys.argv[1])\" {params.value}")
    client, _ = build_client(monkeypatch, tmp_path)

    webhook_tasks_module = _fresh_webhook_tasks()

    def _boom(*args, **kwargs):
        raise AssertionError(f"task subprocess must not run: {args}")

    monkeypatch.setattr(webhook_tasks_module.subprocess, "Popen", _boom)

    for raw in _NON_OBJECT_JSON_BODIES:
        _reset_rate_limiters()
        resp = client.post(
            "/api/llm/task/run", data=raw, content_type="application/json", headers=auth_header()
        )
        assert resp.status_code == 400, (raw, resp.status_code)
        assert "must be an object" in resp.get_json()["error"]


# ---------------------------------------------------------------------------
# #582: non-string ``task`` values on /api/llm/task/run must be rejected with
# a consistent 400 JSON error before task-name validation runs. A truthy
# non-string (5, 3.5, ["echo"], {"task": "echo"}, True) previously passed the
# old ``if task:`` gate and TypeError'd inside ``_validate_task_name``'s regex
# match as HTTP 500; falsy non-strings (None, 0, False, [], {}) slipped past
# the gate and only 400'd via ``str()``-coercion in ``run_configured_task``
# ("Invalid task name: '0'", "'None'"). Cover both so the rejection is uniform
# instead of status-500/400-by-truthiness.
# ---------------------------------------------------------------------------

_NON_STRING_TASK_VALUES = [
    5,  # truthy int
    3.5,  # truthy float
    True,  # truthy bool
    0,  # falsy int (str(0) -> "0", was a coerced 400)
    False,  # falsy bool (str(False) -> "False", was a coerced 400)
    None,  # falsy JSON null (str(None) -> "None", was a coerced 400)
    [],  # falsy empty array
    ["echo"],  # truthy array
    {},  # falsy empty object
    {"task": "echo"},  # truthy object
]


def test_llm_task_run_rejects_non_string_task_values(monkeypatch, tmp_path):
    """#582: numbers, booleans, null, arrays, and objects must 400, not 500."""
    import thumbnails

    monkeypatch.setenv("WEBHOOK_ENABLED", "true")
    monkeypatch.setenv("WEBHOOK_TASK_ECHO", "python3 -c \"import sys;print(sys.argv[1])\" {params.value}")
    client, data_dir = build_client(monkeypatch, tmp_path)

    webhook_tasks_module = _fresh_webhook_tasks()

    def _boom(*args, **kwargs):
        raise AssertionError(f"task subprocess must not run: {args}")

    monkeypatch.setattr(webhook_tasks_module.subprocess, "Popen", _boom)

    # A cached thumbnail for sample.png makes "no gallery state mutated"
    # observable: the purge path deletes cache files by identity prefix, so a
    # body that reached the run path would have removed this file.
    thumb_file = data_dir / ".thumb_cache" / thumbnails.thumbnail_filename(
        "sample.png", data_dir / "sample.png"
    )
    thumb_file.write_bytes(b"cached-thumbnail")

    for raw in _NON_STRING_TASK_VALUES:
        _reset_rate_limiters()
        resp = client.post("/api/llm/task/run", json={"task": raw}, headers=auth_header())
        assert resp.status_code == 400, (raw, resp.status_code)
        assert resp.get_json() == {"error": "task must be a string"}, raw

    # No task subprocess ran, and no gallery state mutated.
    assert (data_dir / "sample.png").exists()
    assert (data_dir / "copy.png").exists()
    assert (data_dir / "cats" / "cat.jpg").exists()
    assert _trash_entries(data_dir) == []
    # The tag store is opened lazily on first use, so a rejected body must
    # never have created its SQLite database (mirror of the #574 sibling).
    assert not (data_dir / ".miso-gallery-tags.sqlite3").exists()
    assert thumb_file.exists()

    # Control: string tasks with invalid characters still reach name validation.
    _reset_rate_limiters()
    invalid_name = client.post("/api/llm/task/run", json={"task": "echo;"}, headers=auth_header())
    assert invalid_name.status_code == 400
    assert "Invalid task name" in invalid_name.get_json()["error"]


def test_llm_task_run_non_string_task_type_precedes_webhook_disabled_gate(monkeypatch, tmp_path):
    """#582: the field-type rejection fails before the webhook 404 gate.

    The body-shape check (#574) already treats malformed requests this way --
    a non-object body 400s even when webhooks are disabled -- so the field-type
    guard sits in the same validation layer, ahead of ``run_configured_task``.
    String tasks keep hitting the disabled gate (404) unchanged.
    """
    client, _ = build_client(monkeypatch, tmp_path, extra_env={"WEBHOOK_ENABLED": "false"})

    _reset_rate_limiters()
    resp = client.post("/api/llm/task/run", json={"task": {"name": "echo"}}, headers=auth_header())
    assert resp.status_code == 400
    assert resp.get_json() == {"error": "task must be a string"}

    _reset_rate_limiters()
    string_task = client.post("/api/llm/task/run", json={"task": "echo"}, headers=auth_header())
    assert string_task.status_code == 404
    assert "disabled" in string_task.get_json()["error"]


def test_llm_mutation_endpoints_keep_absent_and_empty_body_behavior(monkeypatch, tmp_path):
    """#574: absent and empty-object bodies keep their pre-fix fallback behavior.

    The fix must only reject *present* bodies that parse to a non-object. An
    absent body still falls back to an empty payload: dedup runs its dry run,
    task/run keeps failing on the webhook-disabled gate (404) rather than on
    body shape, and ``{}`` still passes the shape check. A body sent with a
    non-JSON content type is not parsed as JSON at all, so it also falls back
    to the empty payload and fails on field validation, not on body shape.
    A blank body (whitespace only) carries no JSON value either, so it is
    treated as an absent body rather than as a malformed one.
    """
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"WEBHOOK_ENABLED": "false"})

    _reset_rate_limiters()
    dedup = client.post("/api/llm/dedup", headers=auth_header())
    assert dedup.status_code == 200
    assert dedup.get_json()["dry_run"] is True
    assert (data_dir / "sample.png").exists()

    _reset_rate_limiters()
    task = client.post("/api/llm/task/run", headers=auth_header())
    assert task.status_code == 404
    assert "disabled" in task.get_json()["error"]

    _reset_rate_limiters()
    empty = client.post("/api/llm/dedup", json={}, headers=auth_header())
    assert empty.status_code == 200

    _reset_rate_limiters()
    text_body = client.post(
        "/api/llm/tags",
        data='{"rel_paths": ["sample.png"], "tags": ["portrait"], "action": "add"}',
        content_type="text/plain",
        headers=auth_header(),
    )
    assert text_body.status_code == 400
    assert "must be an object" not in text_body.get_json()["error"]
    assert "rel_paths/images" in text_body.get_json()["error"]
    # The non-JSON body was not applied as a tag mutation either.
    assert not (data_dir / ".miso-gallery-tags.sqlite3").exists()

    # A blank body (whitespace only) sent with a JSON content type carries no
    # JSON value, so it is an absent body, not a malformed one: the shape
    # check must not claim it, and the empty-payload fallback must still
    # apply.
    for blank in ("   ", "\n", "\t"):
        _reset_rate_limiters()
        blank_dedup = client.post(
            "/api/llm/dedup", data=blank, content_type="application/json", headers=auth_header()
        )
        assert blank_dedup.status_code == 200, (blank, blank_dedup.status_code)
        assert blank_dedup.get_json()["dry_run"] is True, blank

        _reset_rate_limiters()
        blank_task = client.post(
            "/api/llm/task/run", data=blank, content_type="application/json", headers=auth_header()
        )
        assert blank_task.status_code == 404, (blank, blank_task.status_code)
        assert "disabled" in blank_task.get_json()["error"], blank

        _reset_rate_limiters()
        blank_tags = client.post(
            "/api/llm/tags", data=blank, content_type="application/json", headers=auth_header()
        )
        assert blank_tags.status_code == 400, (blank, blank_tags.status_code)
        assert "must be an object" not in blank_tags.get_json()["error"], blank
        assert "rel_paths/images" in blank_tags.get_json()["error"], blank

    # The blank bodies were not applied as a tag mutation either.
    assert not (data_dir / ".miso-gallery-tags.sqlite3").exists()


def test_legacy_llm_api_keys_work_as_both_read_and_write(monkeypatch, tmp_path):
    """Legacy LLM_API_KEYS should function as both read and write keys.

    This ensures backward compatibility: a single LLM_API_KEYS value
    grants full access (read + write), matching the documented legacy behavior.
    """
    client, data_dir = build_client(
        monkeypatch,
        tmp_path,
        api_keys="legacy-all-access-key",
        extra_env={
            "LLM_READ_API_KEYS": "",
            "LLM_WRITE_API_KEYS": "",
        },
    )

    # Legacy key should work on read endpoints
    images = client.get("/api/llm/images", headers=auth_header("legacy-all-access-key"))
    assert images.status_code == 200

    # Legacy key should also work on write endpoints
    delete = client.post(
        "/api/llm/delete",
        json={"rel_path": "sample.png"},
        headers=auth_header("legacy-all-access-key"),
    )
    assert delete.status_code == 200
    assert delete.get_json()["deleted"] is True
    assert not (data_dir / "sample.png").exists()


def test_explicit_read_keys_only_rejects_write(monkeypatch, tmp_path):
    """When only LLM_READ_API_KEYS is set, write endpoints should be rejected."""
    client, data_dir = build_client(
        monkeypatch,
        tmp_path,
        api_keys=None,
        extra_env={
            "LLM_READ_API_KEYS": "read-only-key",
            "LLM_WRITE_API_KEYS": "",
        },
    )

    # Read should work
    images = client.get("/api/llm/images", headers=auth_header("read-only-key"))
    assert images.status_code == 200

    # Write should be rejected (no write keys configured)
    delete = client.post(
        "/api/llm/delete",
        json={"rel_path": "sample.png"},
        headers=auth_header("read-only-key"),
    )
    assert delete.status_code == 403
    assert "Write API keys are not configured" in delete.get_json()["error"]


def test_mixed_keys_respect_scope_boundaries(monkeypatch, tmp_path):
    """When both explicit read and write keys are set, legacy fallback is bypassed."""
    client, data_dir = build_client(
        monkeypatch,
        tmp_path,
        api_keys=None,
        extra_env={
            "LLM_API_KEYS": "legacy-key",  # should be ignored when explicit keys exist
            "LLM_READ_API_KEYS": "explicit-read",
            "LLM_WRITE_API_KEYS": "explicit-write",
        },
    )

    # Explicit read key works on read endpoints
    images = client.get("/api/llm/images", headers=auth_header("explicit-read"))
    assert images.status_code == 200

    # Explicit write key works on read endpoints (write implies read)
    images_w = client.get("/api/llm/images", headers=auth_header("explicit-write"))
    assert images_w.status_code == 200

    # Write key works on write endpoints
    delete_w = client.post(
        "/api/llm/delete",
        json={"rel_path": "sample.png"},
        headers=auth_header("explicit-write"),
    )
    assert delete_w.status_code == 200
    assert not (data_dir / "sample.png").exists()

    # Legacy key should NOT work when explicit read+write keys are configured
    images_legacy = client.get("/api/llm/images", headers=auth_header("legacy-key"))
    assert images_legacy.status_code == 401

    # Read-only key should NOT work on write endpoints
    delete_read = client.post(
        "/api/llm/delete",
        json={"rel_path": "copy.png"},
        headers=auth_header("explicit-read"),
    )
    assert delete_read.status_code == 401


def test_write_only_key_can_access_read_endpoints(monkeypatch, tmp_path):
    """When only LLM_WRITE_API_KEYS is set (no explicit read keys),
    write keys should be accepted on read endpoints since write implies read."""
    client, _ = build_client(
        monkeypatch,
        tmp_path,
        api_keys=None,
        extra_env={
            "LLM_READ_API_KEYS": "",
            "LLM_WRITE_API_KEYS": "write-only-key",
        },
    )

    # Write key should work on read endpoints (write implies read)
    images = client.get("/api/llm/images", headers=auth_header("write-only-key"))
    assert images.status_code == 200


def test_bulk_delete_invalid_path_logs_security_event(monkeypatch, tmp_path, caplog):
    """Regression for #280: invalid paths in bulk_delete must emit a security event log."""
    import logging

    client, data_dir = build_client(monkeypatch, tmp_path)

    caplog.set_level(logging.INFO, logger="app")

    resp = client.post(
        "/api/llm/bulk-delete",
        json={
            "rel_paths": ["../../etc/passwd", "/abs/path.jpg"],
        },
        headers=auth_header(),
    )

    assert resp.status_code == 200
    # Real file must not be touched.
    assert (data_dir / "cats" / "cat.jpg").exists()
    # Security event must be logged for each rejected path.
    msgs = [r.message for r in caplog.records]
    assert any('"event":"llm_bulk_delete"' in m and '"outcome":"denied"' in m for m in msgs), (
        f"Expected llm_bulk_delete denied security event, got: {msgs}"
    )


def test_tag_store_is_singleton(monkeypatch, tmp_path):
    """Regression for #327: _tag_store() must return the same TagStore instance per process."""
    from app import _tag_store

    # Reset any cached instance from previous tests
    if hasattr(_tag_store, "_instance"):
        delattr(_tag_store, "_instance")

    monkeypatch.setenv("TAG_DATABASE", str(tmp_path / "tags.db"))

    store1 = _tag_store()
    store2 = _tag_store()

    assert store1 is store2, "_tag_store() should return the same instance on repeated calls"


def test_tag_store_enables_wal_mode(tmp_path):
    """Regression for #350: TagStore must enable WAL mode to avoid contention under concurrent workers."""
    from tag_store import TagStore

    store = TagStore(tmp_path / "tags.db")

    # Verify WAL mode is enabled on the connection used by _connect
    with store._connect() as conn:
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert journal_mode == "wal", (
            f"Expected journal_mode=WAL for concurrent worker access, got {journal_mode}"
        )


# ---------------------------------------------------------------------------
# Regression tests for issue #480: /api/llm/recent, /api/llm/images and
# /api/llm/folders must stay 200 when a single file under DATA_FOLDER becomes
# unreadable between the bounded walk and the post-walk sort/metadata step.
# ---------------------------------------------------------------------------


def test_llm_recent_survives_file_vanishing_between_walk_and_sort(monkeypatch, tmp_path):
    """/api/llm/recent: one file that is gone by the time the sort runs must not
    500 the request — the surviving files are returned and the unreadable count
    is reported in ``skipped_count``.
    """
    client, data_dir = build_client(monkeypatch, tmp_path)
    app = _fresh_app()

    # Seed a deterministic scan snapshot (the walk returns it as-is; the
    # endpoint then stats each entry, which is where the vanished file would
    # have raised an uncaught OSError before the fix).
    app._gallery_scan_cache.clear()
    a = data_dir / "a.png"
    b = data_dir / "b.png"
    a.write_bytes(b"\x89PNG")
    b.write_bytes(b"\x89PNG")
    app._gallery_scan_cache[("media", llm_api.LLM_ENUMERATION_LIMIT, str(data_dir))] = (
        time.time(),
        ([a, b], False),
    )

    # The race: a.png has vanished (or is unreadable) by the time the endpoint
    # walks the snapshot.
    a.unlink()

    resp = client.get("/api/llm/recent", headers=auth_header())
    assert resp.status_code == 200, resp.get_data(as_text=True)
    payload = resp.get_json()
    assert payload["skipped_count"] == 1
    assert payload["count"] == 1
    assert [img["rel_path"] for img in payload["images"]] == ["b.png"]


def test_llm_images_survives_file_vanishing_between_walk_and_metadata(monkeypatch, tmp_path):
    """/api/llm/images: an unreadable file must be skipped from the page instead
    of 500-ing the whole request (media_metadata's stat/relative_to guard).
    """
    client, data_dir = build_client(monkeypatch, tmp_path)
    app = _fresh_app()

    a = data_dir / "a.png"
    b = data_dir / "b.png"
    a.write_bytes(b"\x89PNG")
    b.write_bytes(b"\x89PNG")

    # Patch Path.stat so that only a.png's stat raises — this exercises the
    # post-walk metadata step's guard (the walk itself is bypassed via the
    # seeded cache below) without relying on an OS-specific read failure.
    original_stat = Path.stat

    def flaky_stat(self, *args, **kwargs):
        if self == a:
            raise OSError("simulated unreadable file (NFS attr-cache blip)")
        return original_stat(self, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", flaky_stat)

    # Deterministic snapshot: walk returns these paths; metadata then stats them.
    app._gallery_scan_cache.clear()
    app._gallery_scan_cache[("media", llm_api.LLM_ENUMERATION_LIMIT, str(data_dir))] = (
        time.time(),
        ([a, b], False),
    )

    resp = client.get("/api/llm/images", headers=auth_header())
    assert resp.status_code == 200, resp.get_data(as_text=True)
    payload = resp.get_json()
    assert payload["count"] == 1
    assert [img["rel_path"] for img in payload["images"]] == ["b.png"]


def test_llm_folders_survives_relative_to_no_longer_resolving(monkeypatch, tmp_path):
    """/api/llm/folders: a folder whose relative_to no longer resolves must be
    skipped and the rest of the page returned instead of a 500.
    """
    client, data_dir = build_client(monkeypatch, tmp_path)
    app = _fresh_app()

    # A directory that is NOT under DATA_FOLDER; its relative_to(DATA_FOLDER)
    # raises ValueError — exactly the mid-walk "replaced by a symlink / moved"
    # race the issue describes.
    stray = tmp_path / "stray"
    stray.mkdir(exist_ok=True)

    original_relative_to = Path.relative_to

    def flaky_relative_to(self, other):
        if self == stray:
            raise ValueError("simulated path no longer relative to DATA_FOLDER")
        return original_relative_to(self, other)

    monkeypatch.setattr(Path, "relative_to", flaky_relative_to)

    # Deterministic snapshot: the stray folder is in the returned list.
    app._gallery_scan_cache.clear()
    app._gallery_scan_cache[("folders", llm_api.LLM_ENUMERATION_LIMIT, str(data_dir))] = (
        time.time(),
        ([stray], False),
    )

    resp = client.get("/api/llm/folders", headers=auth_header())
    assert resp.status_code == 200, resp.get_data(as_text=True)
    payload = resp.get_json()
    # The root entry is always present; the stray folder must have been skipped.
    assert [f["rel_path"] for f in payload["folders"]] == [""]
    # total/has_more must reflect the user-visible folder count, not include
    # the synthetic root. Under heavy mid-walk churn (every walked folder
    # unreadable) the response would otherwise report total=1 (just the
    # root) while has_more's math used 0 visible folders — misleading
    # machine clients (issue #480 review).
    assert payload["total"] == 0
    assert payload["has_more"] is False


def test_tag_route_rejects_overlong_tag(monkeypatch, tmp_path):
    """Regression #669: /tag rejects a tag longer than MAX_TAG_CHARS with 400."""
    from tag_store import MAX_TAG_CHARS

    client, _ = build_client(monkeypatch, tmp_path)
    with client.session_transaction() as session:
        session["authenticated"] = True
        session["csrf_token"] = "test-csrf-token"

    resp = client.post(
        "/tag",
        data={
            "rel_path": "sample.png",
            "tags[]": ["ok", "x" * (MAX_TAG_CHARS + 1)],
            "csrf_token": "test-csrf-token",
        },
    )
    assert resp.status_code == 400
    assert "maximum length" in resp.get_json()["error"]


def test_tag_route_rejects_too_many_tags(monkeypatch, tmp_path):
    """Regression #669: /tag rejects requests exceeding MAX_TAGS_PER_REQUEST."""
    from tag_store import MAX_TAGS_PER_REQUEST

    client, _ = build_client(monkeypatch, tmp_path)
    with client.session_transaction() as session:
        session["authenticated"] = True
        session["csrf_token"] = "test-csrf-token"

    resp = client.post(
        "/tag",
        data={
            "rel_path": "sample.png",
            "tags[]": [f"tag{i}" for i in range(MAX_TAGS_PER_REQUEST + 1)],
            "csrf_token": "test-csrf-token",
        },
    )
    assert resp.status_code == 400
    assert "Too many tags" in resp.get_json()["error"]


def test_llm_tags_rejects_overlong_tag(monkeypatch, tmp_path):
    """Regression #669: /api/llm/tags rejects a tag longer than MAX_TAG_CHARS."""
    from tag_store import MAX_TAG_CHARS

    client, _ = build_client(monkeypatch, tmp_path)
    resp = client.post(
        "/api/llm/tags",
        json={"rel_path": "sample.png", "tags": ["x" * (MAX_TAG_CHARS + 1)]},
        headers=auth_header(),
    )
    assert resp.status_code == 400
    assert "maximum length" in resp.get_json()["error"]


def test_llm_tags_rejects_too_many_tags(monkeypatch, tmp_path):
    """Regression #669: /api/llm/tags rejects requests exceeding MAX_TAGS_PER_REQUEST."""
    from tag_store import MAX_TAGS_PER_REQUEST

    client, _ = build_client(monkeypatch, tmp_path)
    resp = client.post(
        "/api/llm/tags",
        json={"rel_path": "sample.png", "tags": [f"tag{i}" for i in range(MAX_TAGS_PER_REQUEST + 1)]},
        headers=auth_header(),
    )
    assert resp.status_code == 400
    assert "Too many tags" in resp.get_json()["error"]


def test_tags_at_caps_are_accepted(monkeypatch, tmp_path):
    """Regression #669: tags exactly at the caps still behave as before."""
    from tag_store import MAX_TAGS_PER_REQUEST

    client, _ = build_client(monkeypatch, tmp_path)
    resp = client.post(
        "/api/llm/tags",
        json={"rel_path": "sample.png", "tags": [f"tag{i}" for i in range(MAX_TAGS_PER_REQUEST)]},
        headers=auth_header(),
    )
    assert resp.status_code == 200
    assert len(resp.get_json()["tags"]) == MAX_TAGS_PER_REQUEST


def test_llm_tags_count_cap_applies_before_dedup(monkeypatch, tmp_path):
    """Regression #669 review fix: duplicate entries cannot bypass the count cap."""
    from tag_store import MAX_TAGS_PER_REQUEST

    client, _ = build_client(monkeypatch, tmp_path)
    resp = client.post(
        "/api/llm/tags",
        json={"rel_path": "sample.png", "tags": ["dup"] * (MAX_TAGS_PER_REQUEST + 1)},
        headers=auth_header(),
    )
    assert resp.status_code == 400
    assert "Too many tags" in resp.get_json()["error"]


def test_llm_tags_remove_allows_overlong_tags(monkeypatch, tmp_path):
    """Regression #669 review fix: removal is not blocked by the length cap."""
    import tag_store
    from tag_store import MAX_TAG_CHARS

    client, _ = build_client(monkeypatch, tmp_path, extra_env={"TAG_DATABASE": str(tmp_path / "tags.sqlite3")})
    # Seed an over-long tag directly through the store, bypassing route caps.
    store = tag_store.TagStore(tmp_path / "tags.sqlite3")
    store.add_tags("sample.png", ["x" * (MAX_TAG_CHARS + 1)])
    resp = client.post(
        "/api/llm/tags",
        json={"rel_path": "sample.png", "tags": ["x" * (MAX_TAG_CHARS + 1)], "action": "remove"},
        headers=auth_header(),
    )
    assert resp.status_code == 200
    assert store.get_tags("sample.png") == []
