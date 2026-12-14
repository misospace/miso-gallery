import re
from unittest.mock import patch

from PIL import Image

from conftest import build_client


def _build_client(monkeypatch, tmp_path):
    """Build client using shared bootstrap, then add per-test data."""
    client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none")

    # Real image that can be thumbnailed (use same name as conftest fixture)
    img = Image.new("RGB", (64, 64), color="red")
    (data_dir / "cats").mkdir(parents=True, exist_ok=True)
    img.save(data_dir / "cats" / "cat.jpg")

    # Files that should never appear in /recent
    (data_dir / ".thumb_cache").mkdir(parents=True, exist_ok=True)
    img.save(data_dir / ".thumb_cache" / "cache.png")
    (data_dir / ".trash").mkdir(parents=True, exist_ok=True)
    img.save(data_dir / ".trash" / "trash.png")

    return client


def _ordered_walk(real_walk):
    """Wrap os.walk to yield directories/files in sorted order.

    Deterministic walk order regardless of filesystem readdir order, so
    tests can assert which files the bounded scan counts before it stops.
    """

    def walk(top, **kwargs):
        for dirpath, dirnames, filenames in real_walk(top, **kwargs):
            # Sort dirnames in place: os.walk's topdown pruning relies on
            # mutating the yielded list, so a copy must not be passed up.
            dirnames.sort()
            yield dirpath, dirnames, sorted(filenames)

    return walk


def test_recent_cards_have_valid_view_and_thumb_links(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)

    resp = client.get("/recent")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    assert 'id="refreshRecentBtn"' in html
    assert "↻ Refresh" in html

    # Should include real image from data folder
    assert "cats/cat.jpg" in html

    # Should not include internal cache/trash files
    assert ".thumb_cache" not in html
    assert "/.trash/" not in html

    # Find view and thumb URLs rendered in cards
    view_urls = re.findall(r'href="(/view/[^"]+)"', html)
    thumb_urls = re.findall(r'src="(/thumb/[^"]+)"', html)

    assert view_urls, "No /view links rendered in /recent cards"
    assert thumb_urls, "No /thumb links rendered in /recent cards"

    # Smoke: each rendered thumbnail URL should resolve
    for url in thumb_urls:
        t = client.get(url)
        assert t.status_code == 200, f"Broken thumbnail URL: {url}"
        assert t.headers.get("Content-Type", "").startswith("image/")


def test_recent_cards_render_details_panel(monkeypatch, tmp_path):
    client = _build_client(monkeypatch, tmp_path)

    resp = client.get("/recent")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    assert "<summary>Details</summary>" in html
    assert 'Path</span><span class="image-details-value">cats/cat.jpg' in html
    assert "content-visibility:auto" in html
    assert "contain-intrinsic-size:260px 320px" in html
    assert "fetchpriority=\"low\"" in html


def test_recent_view_uses_recent_gallery_entries(monkeypatch, tmp_path):
    """Regression test (issue #436): recent_view must delegate to the bounded
    recent scan rather than enumerating the gallery itself."""
    client = _build_client(monkeypatch, tmp_path)

    with patch("app.recent_gallery_entries", wraps=None) as mock_scan:
        mock_scan.return_value = ([], False)
        resp = client.get("/recent")
        assert resp.status_code == 200
        mock_scan.assert_called_once_with(50)


def test_recent_gallery_entries_newest_first_beyond_gallery_scan_limit(monkeypatch, tmp_path):
    """The recent walk must be bounded by RECENT_ENUMERATION_LIMIT, not
    GALLERY_SCAN_LIMIT (issue #436), and return newest-first ordering."""
    import os as os_module

    _build_client(monkeypatch, tmp_path)
    data_dir = tmp_path / "data"
    import app as app_module  # after _build_client: conftest re-imports the module

    monkeypatch.setattr(app_module, "GALLERY_SCAN_LIMIT", 3)
    # Year-2033 mtimes: unambiguously newer than the conftest fixture files.
    base = 2_000_000_000
    for i in range(10):
        img = Image.new("RGB", (8, 8), color="blue")
        target = data_dir / f"img_{i:02d}.png"
        img.save(target)
        os_module.utime(target, (base + i, base + i))

    entries, truncated = app_module.recent_gallery_entries(5)
    assert truncated is False
    assert [rel for rel, _, _ in entries] == [f"img_{i:02d}.png" for i in range(9, 4, -1)]


def test_recent_gallery_entries_exclusions(monkeypatch, tmp_path):
    """Hidden files/dirs, .trash, and symlinks never surface; videos do."""
    import os as os_module

    _build_client(monkeypatch, tmp_path)
    data_dir = tmp_path / "data"
    import app as app_module  # after _build_client: conftest re-imports the module

    outside = tmp_path / "outside.png"
    Image.new("RGB", (8, 8), color="red").save(outside)
    (data_dir / ".hidden").mkdir()
    Image.new("RGB", (8, 8), color="red").save(data_dir / ".hidden" / "hidden.png")
    Image.new("RGB", (8, 8), color="red").save(data_dir / ".DS_Store", format="PNG")
    Image.new("RGB", (8, 8), color="red").save(data_dir / ".trash" / "trashed.png")
    os_module.symlink(outside, data_dir / "escape.png")
    Image.new("RGB", (8, 8), color="red").save(data_dir / "real.png")
    (data_dir / "clip.mp4").write_bytes(b"\x00" * 64)

    entries, truncated = app_module.recent_gallery_entries(50)
    rels = {rel for rel, _, _ in entries}
    assert truncated is False
    assert "real.png" in rels
    assert "clip.mp4" in rels
    assert "escape.png" not in rels
    assert ".DS_Store" not in rels
    assert "trashed.png" not in rels
    assert not any(rel.startswith(".hidden") for rel in rels)


def test_recent_gallery_entries_cached_until_invalidation(monkeypatch, tmp_path):
    """Repeat calls within the TTL reuse the cached walk; writes invalidate it."""
    _build_client(monkeypatch, tmp_path)
    import app as app_module  # after _build_client: conftest re-imports the module

    calls = {"walk": 0}
    real_walk = app_module.os.walk

    def counting_walk(top, **kwargs):
        calls["walk"] += 1
        return real_walk(top, **kwargs)

    monkeypatch.setattr(app_module.os, "walk", counting_walk)

    first = app_module.recent_gallery_entries(50)
    second = app_module.recent_gallery_entries(50)
    assert calls["walk"] == 1
    assert first == second

    app_module._invalidate_gallery_scan_cache()
    third = app_module.recent_gallery_entries(50)
    assert calls["walk"] == 2
    assert third[0] == first[0]


def test_recent_banner_hidden_when_gallery_exceeds_gallery_scan_limit(monkeypatch, tmp_path):
    """Regression: /recent walks RECENT_ENUMERATION_LIMIT (issue #436), so a
    gallery larger than GALLERY_SCAN_LIMIT must not show the truncation banner
    — the old code compared the enumerated count against GALLERY_SCAN_LIMIT
    and flagged every library over 5000 files as truncated."""
    client = _build_client(monkeypatch, tmp_path)
    data_dir = tmp_path / "data"
    import app as app_module  # after _build_client: conftest re-imports the module

    monkeypatch.setattr(app_module, "GALLERY_SCAN_LIMIT", 2)
    for i in range(5):
        img = Image.new("RGB", (8, 8), color="blue")
        img.save(data_dir / f"img_{i}.png")

    html = client.get("/recent").get_data(as_text=True)
    assert "Gallery scan limit reached" not in html


def test_recent_banner_shown_when_enumeration_bound_hit(monkeypatch, tmp_path):
    """The truncation banner must still fire — naming the real bound — when the
    enumeration stops at RECENT_ENUMERATION_LIMIT with media left unseen."""
    client = _build_client(monkeypatch, tmp_path)
    data_dir = tmp_path / "data"
    import app as app_module  # after _build_client: conftest re-imports the module

    monkeypatch.setattr(app_module, "RECENT_ENUMERATION_LIMIT", 3)
    for i in range(5):
        img = Image.new("RGB", (8, 8), color="green")
        img.save(data_dir / f"img_{i}.png")

    html = client.get("/recent").get_data(as_text=True)
    assert "Gallery scan limit reached" in html
    assert "first 3 items" in html


def test_recent_no_truncation_when_only_ineligible_entries_follow_limit(monkeypatch, tmp_path):
    """Regression (issue #689): exactly RECENT_ENUMERATION_LIMIT eligible
    media files plus trailing ineligible entries (non-media names, hidden
    file, symlink) must NOT report scan_truncated — the old code flagged any
    filename encountered after the count reached the limit."""
    import os as os_module
    _build_client(monkeypatch, tmp_path)
    data_dir = tmp_path / "data"
    import app as app_module  # after _build_client: conftest re-imports the module

    # Eligible media: the 3 conftest/_build_client fixtures (copy.png,
    # sample.png, cats/cat.jpg) plus photo.png = exactly the limit. docs/
    # sorts after cats/, so *every* ineligible entry below is walked only
    # after the count reached the bound — each trailing filter path
    # (suffix miss, hidden name, non-regular file) is exercised beyond it,
    # where the old code's per-filename limit check tripped.
    monkeypatch.setattr(app_module, "RECENT_ENUMERATION_LIMIT", 4)
    Image.new("RGB", (8, 8), color="blue").save(data_dir / "photo.png")
    outside = tmp_path / "outside.png"
    Image.new("RGB", (8, 8), color="red").save(outside)
    (data_dir / "docs").mkdir()
    (data_dir / "docs" / "README.md").write_text("not media")
    (data_dir / "docs" / "notes.txt").write_text("not media")
    (data_dir / "docs" / ".dotfile.png").write_bytes(b"hidden")
    os_module.symlink(outside, data_dir / "docs" / "link.png")

    # os.walk is a process-wide attribute; scope the patch to the scan call.
    with monkeypatch.context() as m:
        m.setattr(app_module.os, "walk", _ordered_walk(app_module.os.walk))
        entries, truncated = app_module.recent_gallery_entries(50)
    assert truncated is False
    assert sorted(rel for rel, _, _ in entries) == [
        "cats/cat.jpg",
        "copy.png",
        "photo.png",
        "sample.png",
    ]


def test_recent_truncation_and_results_with_one_eligible_beyond_limit(monkeypatch, tmp_path):
    """Issue #689 acceptance: one eligible image beyond the limit reports
    truncation and does not join the results — here it lives in cats/, a
    directory walked only after the count already reached the bound in the
    root, proving the walk does not short-circuit the outer directory loop."""
    _build_client(monkeypatch, tmp_path)
    data_dir = tmp_path / "data"
    import app as app_module  # after _build_client: conftest re-imports the module

    # Eligible: copy.png + sample.png (fixtures) + img_0..img_2 = exactly
    # the bound of 5, all in the root; cats/cat.jpg is then the first
    # eligible file beyond it.
    monkeypatch.setattr(app_module, "RECENT_ENUMERATION_LIMIT", 5)
    for i in range(3):
        Image.new("RGB", (8, 8), color="blue").save(data_dir / f"img_{i}.png")

    # os.walk is a process-wide attribute; scope the patch to the scan call.
    with monkeypatch.context() as m:
        m.setattr(app_module.os, "walk", _ordered_walk(app_module.os.walk))
        entries, truncated = app_module.recent_gallery_entries(50)
    assert truncated is True
    assert sorted(rel for rel, _, _ in entries) == [
        "copy.png",
        "img_0.png",
        "img_1.png",
        "img_2.png",
        "sample.png",
    ]


def test_recent_renders_video_preview_not_image_tag(monkeypatch, tmp_path):
    """Regression (issue #757): a video on Recent must render a <video> preview,
    never an <img> pointing at the video response, while keeping a working
    media link and not autoplaying. Images keep rendering image thumbnails."""
    client = _build_client(monkeypatch, tmp_path)
    data_dir = tmp_path / "data"
    (data_dir / "recent-clip.mp4").write_bytes(b"\x00" * 256)

    html = client.get("/recent").get_data(as_text=True)

    video_srcs = re.findall(r'<video[^>]*\bsrc="([^"]+)"', html)
    img_srcs = re.findall(r'<img[^>]*\bsrc="([^"]+)"', html)

    video_thumb = "/thumb/recent-clip.mp4"
    assert video_thumb in video_srcs, "Video card did not render a <video> preview"
    assert video_thumb not in img_srcs, "Video card still points an <img> at a video"

    video_tags = re.findall(r"<video\b[^>]*>", html)
    assert video_tags, "No <video> element rendered"
    assert not any("autoplay" in tag for tag in video_tags), "Video preview autoplays"
    assert all('loading="lazy"' in tag for tag in video_tags), "Video preview omits lazy loading"

    # The card keeps a working link to the media itself.
    view_links = re.findall(r'href="(/view/recent-clip\.mp4)"', html)
    assert view_links, "Video card lost its media link"
    media = client.get("/view/recent-clip.mp4")
    assert media.status_code == 200
    assert media.headers.get("Content-Type", "").startswith("video/")

    # Image cards still render real image thumbnails.
    assert "/thumb/cats/cat.jpg" in img_srcs
    image = client.get("/thumb/cats/cat.jpg")
    assert image.status_code == 200
    assert image.headers.get("Content-Type", "").startswith("image/")


def test_recent_renders_gif_preview_as_image_not_video(monkeypatch, tmp_path):
    """Regression (issue #757 review): /thumb serves GIF as image/gif, which no
    browser decodes inside <video>. GIF cards must keep the working <img>."""
    client = _build_client(monkeypatch, tmp_path)
    data_dir = tmp_path / "data"
    Image.new("P", (32, 32), color=0).save(data_dir / "loop.gif", format="GIF")

    html = client.get("/recent").get_data(as_text=True)

    video_srcs = re.findall(r'<video[^>]*\bsrc="([^"]+)"', html)
    img_srcs = re.findall(r'<img[^>]*\bsrc="([^"]+)"', html)
    assert "/thumb/loop.gif" in img_srcs, "GIF card lost its image preview"
    assert "/thumb/loop.gif" not in video_srcs, "GIF card renders an undecodable <video>"

    gif = client.get("/thumb/loop.gif")
    assert gif.status_code == 200
    assert gif.headers.get("Content-Type", "").startswith("image/")
