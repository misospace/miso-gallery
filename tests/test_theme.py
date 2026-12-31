import re
from pathlib import Path

import pytest

from conftest import build_client

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ("index.html", "recent.html", "trash.html", "settings.html", "about.html", "login.html")
ROUTES = ("/", "/recent", "/trash", "/settings", "/about", "/login")

SCRIPT_TAG = '<script src="/assets/theme.js"></script>'
CSS_LINK = '<link rel="stylesheet" href="/assets/theme.css">'


@pytest.fixture
def client(monkeypatch, tmp_path):
    c, _ = build_client(monkeypatch, tmp_path, auth_type="none")
    return c


@pytest.fixture(scope="module")
def theme_js_source():
    return (ROOT / "assets" / "theme.js").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def theme_css_source():
    return (ROOT / "assets" / "theme.css").read_text(encoding="utf-8")


@pytest.mark.parametrize("route", ROUTES)
def test_pages_load_theme_assets_blocking_in_head(client, route):
    resp = client.get(route)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    assert html.count(SCRIPT_TAG) == 1, route
    assert html.count(CSS_LINK) == 1, route
    assert html.index(SCRIPT_TAG) < html.index("</head>"), route
    assert re.search(
        r'<meta name="theme-color" content="[^"]*">\s*' + re.escape(SCRIPT_TAG) + r"\s*" + re.escape(CSS_LINK),
        html,
    ), route


@pytest.mark.parametrize("name", TEMPLATES)
def test_template_files_have_exactly_one_theme_asset(name):
    source = (ROOT / "templates" / name).read_text(encoding="utf-8")
    assert source.count(SCRIPT_TAG) == 1, name
    assert source.count(CSS_LINK) == 1, name
    assert source.index(SCRIPT_TAG) < source.index("</head>"), name


def test_theme_js_served(client):
    resp = client.get("/assets/theme.js")
    assert resp.status_code == 200
    assert b"miso-theme" in resp.data


def test_theme_css_served(client):
    resp = client.get("/assets/theme.css")
    assert resp.status_code == 200
    assert b'[data-theme="light"]' in resp.data


def test_theme_js_source(theme_js_source):
    assert "miso-theme" in theme_js_source
    for value in ("'light'", "'dark'", "'system'"):
        assert value in theme_js_source
    assert "matchMedia('(prefers-color-scheme: dark)')" in theme_js_source
    assert "localStorage.getItem" in theme_js_source
    assert "localStorage.setItem" in theme_js_source
    assert "'storage'" in theme_js_source
    assert "data-theme" in theme_js_source
    assert 'meta[name="theme-color"]' in theme_js_source
    assert "try" in theme_js_source and "catch" in theme_js_source
    assert "miso-theme-toggle" in theme_js_source
    assert "innerHTML" not in theme_js_source


def test_theme_css_source(theme_css_source):
    assert '[data-theme="light"]' in theme_css_source
    assert '[data-theme="dark"]' in theme_css_source
    assert "html[data-theme=\"light\"] body" in theme_css_source
    assert "html[data-theme=\"dark\"] body" in theme_css_source
    assert "var(--bg)" in theme_css_source
    assert "var(--fg)" in theme_css_source
    assert ".miso-theme-toggle" in theme_css_source
    for token in ("--bg:", "--fg:", "--surface:", "--surface-2:", "--border:", "--muted:", "--accent:"):
        assert token in theme_css_source


def test_app_has_no_theme_state():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "data-theme" not in source
    assert "miso-theme" not in source
