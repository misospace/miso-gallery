"""Regression tests for issue #742: header breadcrumb folder links must be URL-encoded.

The index header breadcrumb used to build hrefs by hand ("/" + html.escape(path)),
so folder names containing spaces, `#`, `?`, `%`, or `&` produced broken links.
It now builds them with url_for("index", subpath=...) wrapped in
html.escape(..., quote=True), matching the drawer breadcrumbs (nav_crumbs) and
folder tiles. Note: the deepest (current) folder renders as a plain-text crumb,
so parent hrefs are observed by requesting a path one level below the folder.
"""

from __future__ import annotations

import html
import re

from conftest import build_client

_BREADCRUMB_RE = re.compile(r'<div class="breadcrumb">(.*?)</div>', re.DOTALL)
_ANCHOR_RE = re.compile(r'<a href="([^"]+)">([^<]*)</a>')
_DRAWER_ANCHOR_RE = re.compile(r'<a href="([^"]+)"[^>]*>\s*📁 ([^<]+)</a>')
_BARE_AMP_RE = re.compile(r"&(?!amp;)")


def _build_client(monkeypatch, tmp_path):
    client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none")
    return client, data_dir


def _breadcrumb(page_html: str) -> str:
    match = _BREADCRUMB_RE.search(page_html)
    assert match, 'no <div class="breadcrumb"> block in rendered HTML'
    return match.group(1)


def test_nested_tricky_names_render_encoded_breadcrumb_href(monkeypatch, tmp_path):
    client, data_dir = _build_client(monkeypatch, tmp_path)
    (data_dir / "summer 2024" / "trip#2").mkdir(parents=True)

    resp = client.get("/summer%202024/trip%232")
    assert resp.status_code == 200

    bc = _breadcrumb(resp.get_data(as_text=True))
    assert 'href="/summer%202024"' in bc
    assert 'href="/summer 2024"' not in bc


def test_ancestor_hash_or_question_crumb_href_reaches_parent_listing(monkeypatch, tmp_path):
    client, data_dir = _build_client(monkeypatch, tmp_path)
    (data_dir / "2026 #Trips" / "Snow").mkdir(parents=True)
    (data_dir / "q?mark" / "inner").mkdir(parents=True)

    cases = (
        ("/2026%20%23Trips/Snow", "2026 #Trips", "/2026%20%23Trips"),
        ("/q%3Fmark/inner", "q?mark", "/q%3Fmark"),
    )
    for request_path, folder, expected_href in cases:
        resp = client.get(request_path)
        assert resp.status_code == 200
        page = resp.get_data(as_text=True)

        header = {html.unescape(text): href for href, text in _ANCHOR_RE.findall(_breadcrumb(page))}
        assert header.get(folder) == expected_href, (
            f"{request_path}: header crumb href {header.get(folder)!r} != {expected_href!r}"
        )

        drawer = {html.unescape(name): href for href, name in _DRAWER_ANCHOR_RE.findall(page)}
        assert drawer.get(folder) == header[folder], f"{request_path}: drawer href differs from header"

        # Following the crumb must open the parent listing with the folder as current crumb.
        parent = client.get(header[folder])
        assert parent.status_code == 200
        parent_bc = _breadcrumb(parent.get_data(as_text=True))
        assert parent_bc.strip().endswith(html.escape(folder)), (
            f"{header[folder]!r} did not render {folder!r} as the current folder"
        )


def test_ampersand_folder_href_has_no_bare_amp(monkeypatch, tmp_path):
    client, data_dir = _build_client(monkeypatch, tmp_path)
    (data_dir / "a & b" / "inner").mkdir(parents=True)

    resp = client.get("/a%20%26%20b/inner")
    assert resp.status_code == 200

    bc = _breadcrumb(resp.get_data(as_text=True))
    assert 'href="/a%20&amp;%20b"' in bc

    hrefs = [href for href, _ in _ANCHOR_RE.findall(bc)]
    amp_href = next(h for h in hrefs if h.startswith("/a%20"))
    assert not _BARE_AMP_RE.search(amp_href), f"bare & inside href attribute: {amp_href!r}"
    # The browser-decoded attribute must equal url_for's raw output (round-trip).
    assert html.unescape(amp_href) == "/a%20&%20b"

    # The folder itself still renders (current-folder text crumb) without error.
    assert client.get("/a%20%26%20b").status_code == 200


def test_header_crumb_href_matches_drawer_crumb_href(monkeypatch, tmp_path):
    client, data_dir = _build_client(monkeypatch, tmp_path)
    (data_dir / "summer 2024" / "trip#2").mkdir(parents=True)
    (data_dir / "a & b" / "inner").mkdir(parents=True)

    cases = (("/summer%202024/trip%232", "summer 2024"), ("/a%20%26%20b/inner", "a & b"))
    for request_path, folder in cases:
        resp = client.get(request_path)
        assert resp.status_code == 200
        page = resp.get_data(as_text=True)

        header = {html.unescape(text): href for href, text in _ANCHOR_RE.findall(_breadcrumb(page))}
        drawer = {html.unescape(name): href for href, name in _DRAWER_ANCHOR_RE.findall(page)}
        assert folder in header, f"{request_path}: no header crumb for {folder!r}"
        assert folder in drawer, f"{request_path}: no drawer crumb for {folder!r}"
        assert header[folder] == drawer[folder], (
            f"{request_path}: header href {header[folder]!r} != drawer href {drawer[folder]!r}"
        )


def test_current_folder_crumb_is_plain_text(monkeypatch, tmp_path):
    client, data_dir = _build_client(monkeypatch, tmp_path)
    (data_dir / "summer 2024" / "trip#2").mkdir(parents=True)

    resp = client.get("/summer%202024/trip%232")
    assert resp.status_code == 200

    bc = _breadcrumb(resp.get_data(as_text=True))
    assert [text for _, text in _ANCHOR_RE.findall(bc)] == ["Home", "summer 2024"]
    assert bc.strip().endswith("trip#2")
    assert not re.search(r"<a[^>]*>[^<]*trip#2", bc), "current folder must not be an anchor"


def test_plain_folder_breadcrumb_regression(monkeypatch, tmp_path):
    client, data_dir = _build_client(monkeypatch, tmp_path)
    (data_dir / "cats" / "nested").mkdir()

    resp = client.get("/cats")
    assert resp.status_code == 200
    bc = _breadcrumb(resp.get_data(as_text=True))
    assert bc.strip() == '<a href="/">Home</a> / cats'

    resp = client.get("/cats/nested")
    assert resp.status_code == 200
    bc = _breadcrumb(resp.get_data(as_text=True))
    assert 'href="/cats"' in bc
    assert ">cats</a>" in bc
