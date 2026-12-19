"""Regression tests for issue #773: /favicon.ico serves a small default icon."""

from conftest import build_client

FAVICON_MAX_BYTES = 16 * 1024


def test_favicon_serves_small_default_icon(monkeypatch, tmp_path):
    client, _ = build_client(monkeypatch, tmp_path, extra_env={"FAVICON_URL": ""})

    resp = client.get("/favicon.ico")

    assert resp.status_code == 200
    assert resp.content_type.startswith("image/")
    assert 0 < len(resp.data) <= FAVICON_MAX_BYTES


def test_favicon_redirects_to_configured_url(monkeypatch, tmp_path):
    client, _ = build_client(
        monkeypatch, tmp_path, extra_env={"FAVICON_URL": "https://example.com/icon.png"}
    )

    resp = client.get("/favicon.ico")

    assert resp.status_code == 302
    assert resp.headers["Location"] == "https://example.com/icon.png"
