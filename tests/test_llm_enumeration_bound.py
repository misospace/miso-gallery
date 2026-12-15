"""Regression tests for issues #423, #708, and #729.

The LLM enumeration endpoints (/api/llm/images, /api/llm/folders,
/api/llm/recent) must search and page across more than the first
GALLERY_SCAN_LIMIT items. Previously iter_gallery_items truncated its
collection at GALLERY_SCAN_LIMIT, so media sorting beyond the bound was
unreachable and has_more promised results the API could not return.

Issue #708: those same endpoints derived has_more from
``scanned_count >= GALLERY_SCAN_LIMIT`` even though the walk is bound by
LLM_ENUMERATION_LIMIT, so a fully-enumerated gallery of 5,000-50,000 files
reported has_more=true on the last page and machine clients looped forever.
has_more must reflect only whether the walk stopped at its enumeration bound
with eligible items unseen (mirroring recent_gallery_entries, issue #689).

Issue #729: for galleries above LLM_ENUMERATION_LIMIT the truncated walk
kept has_more=true on every page — including empty pages past the last
enumerable item — so clients paging until has_more=false never terminated.
A page starting at or beyond the enumeration window must be terminal
(has_more=false), with an explicit ``truncated`` field telling clients the
scan hit the cap rather than the gallery being fully enumerated.
"""

import llm_api
from conftest import auth_header, build_client

# Valid 1x1 PNG (same bytes as the shared conftest fixtures) so /api/llm/images
# can build metadata for every enumerated item and count matches total.
_MINIMAL_PNG = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82'


def _ordered_walk(real_walk):
    """Wrap os.walk to yield dirs/files in sorted order for deterministic scans."""

    def walk(top, **kwargs):
        for dirpath, dirnames, filenames in real_walk(top, **kwargs):
            dirnames.sort()
            yield dirpath, dirnames, sorted(filenames)

    return walk


def test_iter_gallery_items_returns_items_beyond_scan_limit(tmp_path, monkeypatch):
    """A caller requesting LLM_ENUMERATION_LIMIT gets items past GALLERY_SCAN_LIMIT."""
    import app  # per-test import: other suites' bootstraps pop/re-create app between tests

    monkeypatch.setattr(app, "DATA_FOLDER", tmp_path)
    monkeypatch.setattr(app, "GALLERY_SCAN_LIMIT", 5)
    for i in range(8):
        (tmp_path / f"img_{i:03d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")

    items = app.iter_gallery_items(kind="media", limit=llm_api.LLM_ENUMERATION_LIMIT)

    assert len(items) == 8
    assert (tmp_path / "img_007.jpg") in items


def test_iter_gallery_items_default_limit_still_bounded(tmp_path, monkeypatch):
    """The default call still respects GALLERY_SCAN_LIMIT as a safety bound."""
    import app  # per-test import: other suites' bootstraps pop/re-create app between tests

    monkeypatch.setattr(app, "DATA_FOLDER", tmp_path)
    monkeypatch.setattr(app, "GALLERY_SCAN_LIMIT", 5)
    for i in range(8):
        (tmp_path / f"img_{i:03d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")

    items = app.iter_gallery_items(kind="media")

    assert len(items) == 5


def test_scan_gallery_items_reports_truncation_only_beyond_cap(tmp_path, monkeypatch):
    """scan_gallery_items flags truncation only for an eligible item beyond the cap."""
    import app  # per-test import: other suites' bootstraps pop/re-create app between tests

    monkeypatch.setattr(app, "DATA_FOLDER", tmp_path)
    monkeypatch.setattr(app, "GALLERY_SCAN_LIMIT", 5)
    for i in range(5):
        (tmp_path / f"img_{i:03d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")
    # Trailing ineligible entries (non-media) never flag truncation (issue #689).
    (tmp_path / "README.md").write_text("not media")

    items, truncated = app.scan_gallery_items(kind="media")
    assert len(items) == 5
    assert truncated is False

    # One eligible file past the cap flips the flag.
    (tmp_path / "img_005.jpg").write_bytes(b"\xff\xd8\xff\xe0")
    app._invalidate_gallery_scan_cache()
    items, truncated = app.scan_gallery_items(kind="media")
    assert len(items) == 5
    assert truncated is True


def _add_media(data_dir, names):
    for name in names:
        (data_dir / name).write_bytes(_MINIMAL_PNG)


def test_llm_images_has_more_false_for_fully_enumerated_gallery(monkeypatch, tmp_path):
    """Issue #708: a gallery larger than GALLERY_SCAN_LIMIT but fully enumerated
    within LLM_ENUMERATION_LIMIT reports has_more=false on the single page."""
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "5"})
    # conftest fixtures (sample.png, copy.png, cats/cat.jpg) plus eight = 11 media.
    _add_media(data_dir, [f"img_{i:03d}.png" for i in range(8)])

    payload = client.get("/api/llm/images?limit=500", headers=auth_header()).get_json()
    assert payload["total"] == 11
    assert payload["count"] == 11
    assert payload["has_more"] is False


def test_llm_recent_has_more_false_for_fully_enumerated_gallery(monkeypatch, tmp_path):
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "5"})
    _add_media(data_dir, [f"img_{i:03d}.png" for i in range(8)])

    payload = client.get("/api/llm/recent?limit=500", headers=auth_header()).get_json()
    assert payload["total"] == 11
    assert payload["has_more"] is False


def test_llm_folders_has_more_false_for_fully_enumerated_gallery(monkeypatch, tmp_path):
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "5"})
    # conftest 'cats' subdir plus six = 7 folders, above GALLERY_SCAN_LIMIT (5).
    for i in range(6):
        (data_dir / f"folder_{i:02d}").mkdir()

    payload = client.get("/api/llm/folders?limit=500", headers=auth_header()).get_json()
    assert payload["total"] == 7
    assert payload["has_more"] is False


def test_llm_images_has_more_true_only_at_enumeration_bound(monkeypatch, tmp_path):
    """Issue #708 acceptance: has_more is true only when the walk stops at the
    enumeration bound (LLM_ENUMERATION_LIMIT) with eligible media unseen."""
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "5"})
    import llm_api as live_llm  # rebind to the live module app re-imported via build_client

    monkeypatch.setattr(live_llm, "LLM_ENUMERATION_LIMIT", 5)
    # 3 fixtures + 5 = 8 eligible media, above the enumeration bound of 5.
    _add_media(data_dir, [f"img_{i:03d}.png" for i in range(5)])

    payload = client.get("/api/llm/images?limit=500", headers=auth_header()).get_json()
    # Only the bound (5) is enumerable, but more eligible media exists unseen.
    assert payload["total"] == 5
    assert payload["has_more"] is True


def test_llm_images_no_false_truncation_from_trailing_ineligible(monkeypatch, tmp_path):
    """Issue #708 (mirroring #689): exactly the bound of eligible media plus
    trailing ineligible entries must report has_more=false."""
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "4"})
    import llm_api as live_llm  # rebind to the live module app re-imported via build_client

    monkeypatch.setattr(live_llm, "LLM_ENUMERATION_LIMIT", 4)
    # Eligible: copy.png, sample.png (root), photo.png (root), cats/cat.jpg = 4.
    _add_media(data_dir, ["photo.png"])
    # docs/ sorts after cats/, so its non-media files are walked only after the
    # count already reached the bound — the old code flagged any of them.
    (data_dir / "docs").mkdir()
    (data_dir / "docs" / "README.md").write_text("not media")
    (data_dir / "docs" / "notes.txt").write_text("not media")

    with monkeypatch.context() as m:
        m.setattr(llm_api.os, "walk", _ordered_walk(llm_api.os.walk))
        payload = client.get("/api/llm/images?limit=500", headers=auth_header()).get_json()
    assert payload["total"] == 4
    assert payload["has_more"] is False


def _page_until_terminal(client, path, *, max_pages=10):
    """Page ``path`` until has_more=false; return (pages, iteration_cap_hit)."""
    pages = []
    page = 1
    while page <= max_pages:
        payload = client.get(f"{path}?limit=2&page={page}", headers=auth_header()).get_json()
        pages.append(payload)
        if not payload["has_more"]:
            return pages, False
        page += 1
    return pages, True


def test_llm_images_paging_terminates_above_enumeration_bound(monkeypatch, tmp_path):
    """Issue #729: for a gallery above the enumeration bound, paging reaches a
    terminal page (has_more=false) instead of looping on empty pages forever."""
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "5"})
    import llm_api as live_llm

    monkeypatch.setattr(live_llm, "LLM_ENUMERATION_LIMIT", 5)
    # 3 fixtures + 5 = 8 eligible media, above the enumeration bound of 5.
    _add_media(data_dir, [f"img_{i:03d}.png" for i in range(5)])

    pages, cap_hit = _page_until_terminal(client, "/api/llm/images")
    assert cap_hit is False, "paging never reached a terminal page"
    # 5 enumerable items at per_page=2: pages of 2, 2, 1, then the terminal empty page.
    assert [len(p["images"]) for p in pages] == [2, 2, 1, 0]
    seen = [item["rel_path"] for p in pages for item in p["images"]]
    assert len(seen) == 5 == len(set(seen))
    # The terminal page says the scan was capped, not that the gallery is done.
    assert pages[-1]["truncated"] is True
    assert pages[-1]["total"] == 5


def test_llm_recent_paging_terminates_above_enumeration_bound(monkeypatch, tmp_path):
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "5"})
    import llm_api as live_llm

    monkeypatch.setattr(live_llm, "LLM_ENUMERATION_LIMIT", 5)
    _add_media(data_dir, [f"img_{i:03d}.png" for i in range(5)])

    pages, cap_hit = _page_until_terminal(client, "/api/llm/recent")
    assert cap_hit is False, "paging never reached a terminal page"
    assert [len(p["images"]) for p in pages] == [2, 2, 1, 0]
    seen = [item["rel_path"] for p in pages for item in p["images"]]
    assert len(seen) == 5 == len(set(seen))
    assert pages[-1]["truncated"] is True


def test_llm_folders_paging_terminates_above_enumeration_bound(monkeypatch, tmp_path):
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "5"})
    import llm_api as live_llm

    monkeypatch.setattr(live_llm, "LLM_ENUMERATION_LIMIT", 5)
    # conftest 'cats' plus six = 7 folders, above the enumeration bound of 5.
    for i in range(6):
        (data_dir / f"folder_{i:02d}").mkdir()

    pages, cap_hit = _page_until_terminal(client, "/api/llm/folders")
    assert cap_hit is False, "paging never reached a terminal page"
    # The window holds the synthetic root plus the 5 scanned folders.
    assert [len(p["folders"]) for p in pages] == [2, 2, 2, 0]
    seen = [entry["rel_path"] for p in pages for entry in p["folders"]]
    assert len(seen) == 6 == len(set(seen))
    assert pages[-1]["truncated"] is True


def test_llm_images_truncated_false_for_fully_enumerated_gallery(monkeypatch, tmp_path):
    """The explicit truncated field is false when the walk enumerated the whole
    gallery, so clients can tell 'no more pages' from 'scan hit the cap'."""
    client, data_dir = build_client(monkeypatch, tmp_path, extra_env={"GALLERY_SCAN_LIMIT": "5"})
    _add_media(data_dir, [f"img_{i:03d}.png" for i in range(2)])

    payload = client.get("/api/llm/images?limit=500", headers=auth_header()).get_json()
    assert payload["truncated"] is False
    assert payload["has_more"] is False
