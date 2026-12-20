"""Regression tests for issue #773: /favicon.ico serves a small default icon."""

import io

from PIL import Image

from conftest import build_client

FAVICON_MAX_BYTES = 16 * 1024


def test_favicon_serves_small_default_icon(monkeypatch, tmp_path):
    client, _ = build_client(monkeypatch, tmp_path, extra_env={"FAVICON_URL": ""})

    resp = client.get("/favicon.ico")

    assert resp.status_code == 200
    assert resp.content_type.startswith("image/")
    assert 0 < len(resp.data) <= FAVICON_MAX_BYTES
    with Image.open(io.BytesIO(resp.data)) as icon:
        assert icon.format == "ICO"


def test_favicon_never_falls_back_to_oversized_logo(monkeypatch, tmp_path):
    client, _ = build_client(monkeypatch, tmp_path, extra_env={"FAVICON_URL": ""})
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    (assets_dir / "miso-gallery-logo.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 2048)
    import app as app_module

    monkeypatch.setattr(app_module.app, "root_path", str(tmp_path))

    resp = client.get("/favicon.ico")

    assert resp.status_code == 204
    assert resp.data == b""


def test_favicon_redirects_to_configured_url(monkeypatch, tmp_path):
    client, _ = build_client(
        monkeypatch, tmp_path, extra_env={"FAVICON_URL": "https://example.com/icon.png"}
    )

    resp = client.get("/favicon.ico")

    assert resp.status_code == 302
    assert resp.headers["Location"] == "https://example.com/icon.png"
