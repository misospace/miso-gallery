"""Shared shell (issue #800): all pages render through templates/base.html."""

import pytest

from conftest import build_client


def _build_client(monkeypatch, tmp_path):
    client, _data_dir = build_client(monkeypatch, tmp_path, auth_type="none")
    return client


@pytest.mark.parametrize(
    ("path", "expected_href"),
    [
        ("/", "/"),
        ("/recent", "/recent"),
        ("/trash", "/trash"),
        ("/settings", "/settings"),
        ("/about", "/about"),
        ("/login", None),
    ],
)
def test_shared_shell_pages(monkeypatch, tmp_path, path, expected_href):
    client = _build_client(monkeypatch, tmp_path)
    resp = client.get(path)
    assert resp.status_code == 200, f"{path}: expected 200, got {resp.status_code}"
    html = resp.get_data(as_text=True)

    assert "--accent:#f5a623" in html or "--accent: #f5a623" in html
    assert "--gutter:16px" in html
    assert "@media (min-width: 640px)" in html
    assert "--gutter:24px" in html
    assert "@media (min-width: 1024px)" in html
    assert "--gutter:32px" in html
    assert "max-width:1000px" not in html
    assert "max-width:900px" not in html
    assert "https://cdn" not in html
    assert "http://" not in html

    if expected_href is None:
        assert 'aria-current="page"' not in html
    else:
        assert html.count('aria-current="page"') == 1
        assert f'href="{expected_href}" aria-current="page"' in html
        assert "<footer" in html


@pytest.mark.parametrize("path", ["/recent", "/trash", "/settings", "/about"])
def test_default_shell_nav_pages(monkeypatch, tmp_path, path):
    client = _build_client(monkeypatch, tmp_path)
    html = client.get(path).get_data(as_text=True)
    assert 'class="shell-nav"' in html
    assert 'aria-label="Primary"' in html


def test_index_uses_drawer_with_single_aria_current(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)
    html = client.get("/").get_data(as_text=True)
    assert 'id="drawer"' in html
    assert html.count('aria-current="page"') == 1
    assert 'href="/" aria-current="page"' in html
    assert "/assets/image-metadata.js" in html


def test_trash_wraps_table_in_table_scroll(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)
    html = client.get("/trash").get_data(as_text=True)
    assert '<div class="table-scroll" tabindex="0">' in html
    assert ".table-scroll" in html
    assert "overflow-x:auto" in html


def test_login_has_no_shell_chrome_and_uses_login_body(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)
    html = client.get("/login").get_data(as_text=True)
    assert '<body class="login-body">' in html
    assert "max-width:420px" in html
    assert "class=\"shell-nav\"" not in html
    assert "<footer" not in html
