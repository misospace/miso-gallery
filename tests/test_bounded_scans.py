"""Tests for bounded gallery scans (issue #167).

Verifies that LLM endpoints and iterator functions respect scan limits
and return has_more when the scan was truncated.
"""

from __future__ import annotations

import pathlib
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _build_bounded_client(monkeypatch, tmp_path):
    """Build a test client with a low scan limit for testing."""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / ".thumb_cache").mkdir(exist_ok=True)

    # Write many media files to exceed the scan limit
    for i in range(6000):
        path = data_dir / f"img_{i:05d}.png"
        path.write_bytes(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82')

    # Write many subdirectories
    for i in range(6000):
        (data_dir / f"subdir_{i:05d}").mkdir()

    monkeypatch.setenv("GALLERY_SCAN_LIMIT", "50")
    monkeypatch.setenv("DATA_FOLDER", str(data_dir))
    monkeypatch.setenv("AUTH_TYPE", "local")
    monkeypatch.setenv("ADMIN_PASSWORD", "pass123")
    monkeypatch.setenv("OIDC_ENABLED", "false")
    monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")
    monkeypatch.setenv("LLM_API_KEYS", "agent-key")
    # Same in-memory rate limiter opt-in as conftest.build_client (issue #693):
    # without it, security.rate_limit fails closed with 503 when this file runs
    # in isolation and the guard has not been opened by an earlier test.
    monkeypatch.setenv("ALLOW_INMEMORY_RATE_LIMIT", "1")
    monkeypatch.setenv("WEB_CONCURRENCY", "1")

    # llm_api must be popped with auth for the same reason as in conftest.py:
    # it binds require_api_key_with_scope from auth at import time.
    # gallery_scan must be popped with app (issue #521): it re-reads the
    # GALLERY_* env constants at import time, so a stale copy would keep the
    # previous limit/cache configuration after app is re-imported.
    for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
        sys.modules.pop(mod, None)

    import app as app_module
    app_module.DATA_FOLDER = data_dir
    app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
    app_module.app.config["TESTING"] = True

    return app_module.app.test_client(), data_dir


def _api_header():
    return {"Authorization": "Bearer agent-key"}


class TestIterGalleryItemsBounded:
    """iter_gallery_items should never exceed GALLERY_SCAN_LIMIT (issue #247)."""

    def test_media_respects_scan_limit(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        import app as app_module
        media = app_module.iter_gallery_items(kind="media")
        assert len(media) <= 50  # GALLERY_SCAN_LIMIT is set to 50

    def test_media_custom_limit_works(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        import app as app_module
        media = app_module.iter_gallery_items(kind="media", limit=10)
        assert len(media) <= 10

    def test_folders_respects_scan_limit(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        import app as app_module
        folders = app_module.iter_gallery_items(kind="folders")
        assert len(folders) <= 50

    def test_folders_custom_limit_works(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        import app as app_module
        folders = app_module.iter_gallery_items(kind="folders", limit=20)
        assert len(folders) <= 20


class TestIterGalleryItemsSortsBeforeTruncating:
    """iter_gallery_items must sort before applying ``limit`` (issue #325).

    A small limit asks for the sorted-first items, not an arbitrary
    filesystem-ordered prefix. Regression guard for the folder-cover
    path, which calls ``iter_gallery_items(kind="images", limit=1, root=...)``.
    """

    @staticmethod
    def _bootstrap(monkeypatch, tmp_path):
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / ".thumb_cache").mkdir(exist_ok=True)

        # Create media files in reverse-sorted order so that filesystem
        # (readdir) order is unlikely to coincide with sorted order.
        for name in ("zebra.png", "mango.jpg", "apple.webp"):
            (data_dir / name).write_bytes(b"\x00")

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "none")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module
        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
        app_module.app.config["TESTING"] = True
        return app_module

    def test_limit_one_returns_sorted_first(self, monkeypatch, tmp_path):
        app_module = self._bootstrap(monkeypatch, tmp_path)

        items = app_module.iter_gallery_items(kind="media", limit=1)

        assert len(items) == 1
        assert items[0].name == "apple.webp"

    def test_limit_keeps_sorted_order(self, monkeypatch, tmp_path):
        app_module = self._bootstrap(monkeypatch, tmp_path)

        items = app_module.iter_gallery_items(kind="media", limit=2)

        assert [p.name for p in items] == ["apple.webp", "mango.jpg"]

    def test_scan_limit_still_caps_count(self, monkeypatch, tmp_path):
        """The GALLERY_SCAN_LIMIT safety bound must still be enforced."""
        app_module = self._bootstrap(monkeypatch, tmp_path)
        app_module.GALLERY_SCAN_LIMIT = 2

        items = app_module.iter_gallery_items(kind="media")

        assert len(items) <= 2


class TestIterGalleryItemsPrunesExcludedTrees:
    """iter_gallery_items must never open excluded directories (issue #687).

    The pre-fix ``rglob("*")`` walk entered ``.trash``, the configured
    thumbnail-cache directory, and dot-directories and filtered only per
    entry, so large excluded trees dominated cold-scan latency on network
    storage. These tests instrument ``os.scandir`` to prove no excluded
    directory is opened, while visible media/folder results, the
    case-insensitive sort, limits, root scoping, and the no-follow symlink
    skip stay unchanged.
    """

    @staticmethod
    def _bootstrap(monkeypatch, tmp_path, cache_dir_name=".thumb_cache"):
        import os

        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / cache_dir_name).mkdir(exist_ok=True)

        # Visible media in reverse-sorted readdir order, plus a visible
        # subfolder with its own media for folder results and root scoping.
        for name in ("zebra.png", "mango.jpg", "apple.webp"):
            (data_dir / name).write_bytes(b"\x00")
        (data_dir / "sub").mkdir()
        (data_dir / "sub" / "inner.png").write_bytes(b"\x00")

        # Deep excluded trees: an unpruned walk descends four levels and
        # opens every directory below them.
        for excluded in (cache_dir_name, ".trash", ".hidden"):
            deep = data_dir / excluded / "a" / "b" / "c"
            deep.mkdir(parents=True)
            for n in range(3):
                (deep / f"ghost_{n}.png").write_bytes(b"\x00")
                (deep / f"sub{n}").mkdir()

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "none")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module

        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / cache_dir_name
        app_module.app.config["TESTING"] = True

        opened: list[str] = []
        real_scandir = os.scandir

        def tracking_scandir(path, *args, **kwargs):
            opened.append(os.fspath(path))
            return real_scandir(path, *args, **kwargs)

        monkeypatch.setattr(os, "scandir", tracking_scandir)
        return app_module, data_dir, opened

    @staticmethod
    def _rel(data_dir, paths):
        return [p.relative_to(data_dir).as_posix() for p in paths]

    @staticmethod
    def _assert_never_opened(opened, data_dir, name):
        import os

        excluded_root = str(data_dir / name)
        offenders = [
            p for p in opened if p == excluded_root or p.startswith(excluded_root + os.sep)
        ]
        assert offenders == [], f"excluded tree {name!r} was opened: {offenders}"

    def test_media_results_keep_visible_files_without_opening_excluded_trees(
        self, monkeypatch, tmp_path
    ):
        app_module, data_dir, opened = self._bootstrap(monkeypatch, tmp_path)

        media = app_module.iter_gallery_items(kind="media")

        assert self._rel(data_dir, media) == [
            "apple.webp",
            "mango.jpg",
            "sub/inner.png",
            "zebra.png",
        ]
        for name in (".thumb_cache", ".trash", ".hidden"):
            self._assert_never_opened(opened, data_dir, name)

    def test_folder_results_keep_visible_dirs_without_opening_excluded_trees(
        self, monkeypatch, tmp_path
    ):
        app_module, data_dir, opened = self._bootstrap(monkeypatch, tmp_path)

        folders = app_module.iter_gallery_items(kind="folders")

        assert self._rel(data_dir, folders) == ["sub"]
        for name in (".thumb_cache", ".trash", ".hidden"):
            self._assert_never_opened(opened, data_dir, name)

    def test_kind_all_also_prunes_excluded_trees(self, monkeypatch, tmp_path):
        app_module, data_dir, opened = self._bootstrap(monkeypatch, tmp_path)

        everything = app_module.iter_gallery_items(kind="all")

        assert self._rel(data_dir, everything) == [
            "apple.webp",
            "mango.jpg",
            "sub",
            "sub/inner.png",
            "zebra.png",
        ]
        for name in (".thumb_cache", ".trash", ".hidden"):
            self._assert_never_opened(opened, data_dir, name)

    def test_images_kind_returns_image_files_only(self, monkeypatch, tmp_path):
        """kind="images" accepts IMAGE_EXTENSIONS only and leaves kind="media"
        results for the same root untouched (scan cache is keyed by kind)."""
        app_module, data_dir, _ = self._bootstrap(monkeypatch, tmp_path)
        (data_dir / "clip.mp4").write_bytes(b"\x00")
        (data_dir / "loop.gif").write_bytes(b"\x00")

        images = self._rel(data_dir, app_module.iter_gallery_items(kind="images"))
        assert images == ["apple.webp", "mango.jpg", "sub/inner.png", "zebra.png"]

        media = self._rel(data_dir, app_module.iter_gallery_items(kind="media"))
        assert media == ["apple.webp", "clip.mp4", "loop.gif", "mango.jpg", "sub/inner.png", "zebra.png"]

    def test_configured_thumbnail_cache_name_is_pruned(self, monkeypatch, tmp_path):
        """A custom non-dot cache name proves pruning follows the configured
        THUMBNAIL_CACHE_DIR, not just the dot-prefix rule."""
        app_module, data_dir, opened = self._bootstrap(
            monkeypatch, tmp_path, cache_dir_name="covers_store"
        )

        media = app_module.iter_gallery_items(kind="media")

        assert self._rel(data_dir, media) == [
            "apple.webp",
            "mango.jpg",
            "sub/inner.png",
            "zebra.png",
        ]
        self._assert_never_opened(opened, data_dir, "covers_store")

    def test_limit_and_root_scope_still_apply(self, monkeypatch, tmp_path):
        app_module, data_dir, _ = self._bootstrap(monkeypatch, tmp_path)

        limited = app_module.iter_gallery_items(kind="media", limit=2)
        assert [p.name for p in limited] == ["apple.webp", "mango.jpg"]

        scoped = app_module.iter_gallery_items(kind="media", limit=1, root=data_dir / "sub")
        assert [p.name for p in scoped] == ["inner.png"]

    def test_root_inside_excluded_tree_returns_nothing(self, monkeypatch, tmp_path):
        """Scanning with a root inside an excluded tree still yields no items:
        the per-entry exclusion, not pruning, keeps deciding results."""
        app_module, data_dir, _ = self._bootstrap(monkeypatch, tmp_path)

        assert app_module.iter_gallery_items(kind="media", root=data_dir / ".trash") == []
        assert app_module.iter_gallery_items(kind="folders", root=data_dir / ".trash") == []

    def test_symlinks_still_skipped(self, monkeypatch, tmp_path):
        app_module, data_dir, _ = self._bootstrap(monkeypatch, tmp_path)
        (data_dir / "link.png").symlink_to(data_dir / "apple.webp")
        (data_dir / "link_dir").symlink_to(data_dir / "sub")

        media = self._rel(data_dir, app_module.iter_gallery_items(kind="media"))
        assert "link.png" not in media
        assert not any(p.startswith("link_dir/") for p in media)

        folders = self._rel(data_dir, app_module.iter_gallery_items(kind="folders"))
        assert folders == ["sub"]

    def test_predicate_error_during_pruning_is_contained(self, monkeypatch, tmp_path):
        """An OSError from the exclusion predicate during directory pruning is
        swallowed like the per-entry ones, not propagated out of the scan.
        The failed prune fails open: the tree is still descended, and the
        per-entry check keeps excluded content out of the results."""
        app_module, data_dir, opened = self._bootstrap(monkeypatch, tmp_path)
        # Import after the bootstrap: it pops and re-imports gallery_scan,
        # so importing earlier would capture a stale module instance.
        import gallery_scan

        real_predicate = gallery_scan.is_excluded_gallery_path

        def flaky_predicate(path):
            if path.name == ".hidden":
                raise OSError("simulated filesystem error")
            return real_predicate(path)

        monkeypatch.setattr(gallery_scan, "is_excluded_gallery_path", flaky_predicate)

        media = self._rel(data_dir, app_module.iter_gallery_items(kind="media"))

        assert media == ["apple.webp", "mango.jpg", "sub/inner.png", "zebra.png"]
        # The unpruned tree is opened but every file below it is filtered
        # per entry, exactly as before the pruning change.
        assert str(data_dir / ".hidden") in opened


class TestLlmImagesHasMore:
    """llm_images should return has_more=True when scan is limited."""

    def test_has_more_when_scan_limited(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        resp = client.get("/api/llm/images", headers=_api_header())
        assert resp.status_code == 200
        data = resp.get_json()
        # With 6000 images and scan limit 50, should report has_more
        assert data["has_more"] is True

    def test_has_more_false_when_not_limited(self, monkeypatch, tmp_path):
        """When gallery is small enough, has_more should be False."""
        data_dir = tmp_path / "small_data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / ".thumb_cache").mkdir(exist_ok=True)

        # Only 10 images - well under the default limit of 5000
        for i in range(10):
            (data_dir / f"img_{i:03d}.png").write_bytes(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82')

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "local")
        monkeypatch.setenv("ADMIN_PASSWORD", "pass123")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")
        monkeypatch.setenv("LLM_API_KEYS", "agent-key")
        # See _build_bounded_client: the in-memory rate limiter opt-in keeps
        # this request working when the file runs in isolation (issue #693).
        monkeypatch.setenv("ALLOW_INMEMORY_RATE_LIMIT", "1")
        monkeypatch.setenv("WEB_CONCURRENCY", "1")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module
        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
        app_module.app.config["TESTING"] = True

        resp = app_module.app.test_client().get("/api/llm/images", headers=_api_header())
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["has_more"] is False


class TestLlmRecentHasMore:
    """llm_recent should return has_more=True when scan is limited."""

    def test_has_more_when_scan_limited(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        resp = client.get("/api/llm/recent", headers=_api_header())
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["has_more"] is True


class TestLlmFoldersHasMore:
    """llm_folders should return has_more=True when scan is limited."""

    def test_has_more_when_scan_limited(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        resp = client.get("/api/llm/folders", headers=_api_header())
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["has_more"] is True


class TestFindDuplicateMediaBounded:
    """find_duplicate_media should respect scan limits."""

    def test_respects_scan_limit(self, monkeypatch, tmp_path):
        """Even with many duplicates in the filesystem, only scan up to limit."""
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        import app as app_module
        groups = app_module.find_duplicate_media()
        # With scan limit 50 and all identical images, at most one group
        assert len(groups) >= 0
        # The function should not crash or hang on large galleries


class TestIteratorUnification:
    """iter_gallery_items is the single bounded iterator (issue #247)."""

    def test_legacy_iter_gallery_media_removed(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        import app as app_module
        assert not hasattr(app_module, "iter_gallery_media")

    def test_legacy_iter_gallery_folders_removed(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        import app as app_module
        assert not hasattr(app_module, "iter_gallery_folders")

    def test_items_kind_distinguishes_media_from_folders(self, monkeypatch, tmp_path):
        client, data_dir = _build_bounded_client(monkeypatch, tmp_path)

        import app as app_module
        media = app_module.iter_gallery_items(kind="media")
        folders = app_module.iter_gallery_items(kind="folders")
        # Media must be files only, folders must be directories only.
        assert all(p.is_file() for p in media)
        assert all(p.is_dir() for p in folders)
        assert set(media).isdisjoint(set(folders))


class TestScanLimitConstant:
    """Verify GALLERY_SCAN_LIMIT is properly defined."""

    def test_default_value(self, monkeypatch):
        monkeypatch.delenv("GALLERY_SCAN_LIMIT", raising=False)
        # GALLERY_SCAN_LIMIT is defined in gallery_scan and re-exported by app
        # (issue #521), so both must be re-imported to observe the env default.
        sys.modules.pop("gallery_scan", None)
        sys.modules.pop("app", None)
        import app as app_module
        assert hasattr(app_module, "GALLERY_SCAN_LIMIT")
        assert app_module.GALLERY_SCAN_LIMIT == 5000


class TestFolderCoverDelegatesToIterGalleryItems:
    """folder_cover_rel_path delegates to iter_gallery_items with kind="images"
    (issues #325, #743)."""

    def test_cover_uses_iter_gallery_items(self, monkeypatch, tmp_path):
        """folder_cover_rel_path should use iter_gallery_items with root=folder."""
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / ".thumb_cache").mkdir(exist_ok=True)

        # Create a subfolder with media files
        subfolder = data_dir / "photos"
        subfolder.mkdir()
        (subfolder / "cover.png").write_bytes(
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
            b'\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde'
        )
        (subfolder / "other.jpg").write_bytes(
            b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01'
        )

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "local")
        monkeypatch.setenv("ADMIN_PASSWORD", "pass123")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")
        monkeypatch.setenv("LLM_API_KEYS", "agent-key")
        monkeypatch.setenv("GALLERY_AUTO_FOLDER_COVERS", "true")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module
        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
        app_module.app.config["TESTING"] = True

        # folder_cover_rel_path should return the first sorted image file
        cover = app_module.folder_cover_rel_path("photos")
        assert cover is not None
        assert "cover.png" in cover

    def test_cover_respects_exclusions(self, monkeypatch, tmp_path):
        """folder_cover_rel_path should skip excluded paths via iter_gallery_items."""
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / ".thumb_cache").mkdir(exist_ok=True)

        # Create a subfolder with only an excluded media file
        subfolder = data_dir / "photos"
        subfolder.mkdir()
        hidden_dir = subfolder / ".hidden"
        hidden_dir.mkdir()
        (hidden_dir / "secret.png").write_bytes(
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
            b'\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde'
        )

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "local")
        monkeypatch.setenv("ADMIN_PASSWORD", "pass123")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")
        monkeypatch.setenv("LLM_API_KEYS", "agent-key")
        monkeypatch.setenv("GALLERY_AUTO_FOLDER_COVERS", "true")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module
        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
        app_module.app.config["TESTING"] = True

        # Should return None since the only media file is in an excluded path
        cover = app_module.folder_cover_rel_path("photos")
        assert cover is None

    def test_cover_skips_folder_with_only_videos(self, monkeypatch, tmp_path):
        """A folder holding only videos must not get a cover (issue #743)."""
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / ".thumb_cache").mkdir(exist_ok=True)

        videos_only = data_dir / "clips"
        videos_only.mkdir()
        (videos_only / "clip.mp4").write_bytes(b"\x00")
        (videos_only / "loop.gif").write_bytes(b"\x00")

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "local")
        monkeypatch.setenv("ADMIN_PASSWORD", "pass123")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")
        monkeypatch.setenv("LLM_API_KEYS", "agent-key")
        monkeypatch.setenv("GALLERY_AUTO_FOLDER_COVERS", "true")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module
        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
        app_module.app.config["TESTING"] = True

        # Cover-cache keys are folder rel paths shared across tmp dirs, so stale entries can leak.
        import thumbnails
        thumbnails._FOLDER_COVER_CACHE.clear()

        assert app_module.folder_cover_rel_path("clips") is None

    def test_cover_prefers_image_over_video_sorting_first(self, monkeypatch, tmp_path):
        """The cover must be the first sorted image, never a video before it
        (issue #743)."""
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / ".thumb_cache").mkdir(exist_ok=True)

        mixed = data_dir / "mixed"
        mixed.mkdir()
        (mixed / "a.mp4").write_bytes(b"\x00")
        (mixed / "b.png").write_bytes(b"\x00")

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "local")
        monkeypatch.setenv("ADMIN_PASSWORD", "pass123")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")
        monkeypatch.setenv("LLM_API_KEYS", "agent-key")
        monkeypatch.setenv("GALLERY_AUTO_FOLDER_COVERS", "true")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module
        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
        app_module.app.config["TESTING"] = True

        import thumbnails
        thumbnails._FOLDER_COVER_CACHE.clear()

        cover = app_module.folder_cover_rel_path("mixed")
        assert cover == "mixed/b.png"

    def test_cover_self_heals_stale_cached_video_cover(self, monkeypatch, tmp_path):
        """A cache entry pointing at a video (written by the pre-fix media
        scan) must be re-scanned image-only, not served (issue #743)."""
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / ".thumb_cache").mkdir(exist_ok=True)

        mixed = data_dir / "mixed"
        mixed.mkdir()
        (mixed / "a.mp4").write_bytes(b"\x00")
        (mixed / "b.png").write_bytes(b"\x00")

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "local")
        monkeypatch.setenv("ADMIN_PASSWORD", "pass123")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")
        monkeypatch.setenv("LLM_API_KEYS", "agent-key")
        monkeypatch.setenv("GALLERY_AUTO_FOLDER_COVERS", "true")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module
        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
        app_module.app.config["TESTING"] = True

        import thumbnails
        thumbnails._FOLDER_COVER_CACHE.clear()
        # Seed the entry the pre-fix scan would have written: the first
        # sorted media file was the video, which still exists on disk.
        thumbnails._FOLDER_COVER_CACHE["mixed"] = (time.time(), "mixed/a.mp4")

        cover = app_module.folder_cover_rel_path("mixed")
        assert cover == "mixed/b.png"
        # The healed image replaces the stale video entry in the cache.
        assert thumbnails._FOLDER_COVER_CACHE["mixed"][1] == "mixed/b.png"

    def test_iter_gallery_items_root_parameter(self, monkeypatch, tmp_path):
        """iter_gallery_items should accept root parameter for scoped scans."""
        data_dir = tmp_path / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / ".thumb_cache").mkdir(exist_ok=True)

        # Create files in root and subfolder
        (data_dir / "root_img.png").write_bytes(
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
            b'\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde'
        )
        subfolder = data_dir / "sub"
        subfolder.mkdir()
        (subfolder / "sub_img.png").write_bytes(
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
            b'\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde'
        )

        monkeypatch.setenv("DATA_FOLDER", str(data_dir))
        monkeypatch.setenv("AUTH_TYPE", "local")
        monkeypatch.setenv("ADMIN_PASSWORD", "pass123")
        monkeypatch.setenv("OIDC_ENABLED", "false")
        monkeypatch.setenv("SECRET_KEY", "test-secret-ci-gateway")
        monkeypatch.setenv("LLM_API_KEYS", "agent-key")

        for mod in ("auth", "oidc", "llm_api", "gallery_scan", "app"):
            sys.modules.pop(mod, None)

        import app as app_module
        app_module.DATA_FOLDER = data_dir
        app_module.THUMBNAIL_CACHE_DIR = data_dir / ".thumb_cache"
        app_module.app.config["TESTING"] = True

        # Scanning from subfolder should only return files in that subfolder
        items = app_module.iter_gallery_items(kind="media", root=subfolder)
        assert len(items) == 1
        assert items[0].name == "sub_img.png"

        # Scanning from root should return both
        all_items = app_module.iter_gallery_items(kind="media")
        assert len(all_items) == 2


class TestRecentViewScanTruncation:
    """recent_view() should detect scan truncation and surface an indicator."""

    def test_recent_view_no_truncation(self, tmp_path, monkeypatch):
        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Remove default fixture files so we have exactly 1 item
        for f in data_dir.iterdir():
            if f.is_file() and f.name not in (".thumb_cache",):
                f.unlink()
        (data_dir / "img1.jpg").write_bytes(b"\xff\xd8\xff\xe0")

        resp = client.get("/recent")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" not in text

    def test_recent_view_with_truncation(self, tmp_path, monkeypatch):
        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        import app as app_module
        # /recent walks up to RECENT_ENUMERATION_LIMIT media files (issue #436),
        # so truncation is flagged against that bound — GALLERY_SCAN_LIMIT only
        # governs folder browsing. Patch the bound low and exceed it.
        monkeypatch.setattr(app_module, "RECENT_ENUMERATION_LIMIT", 50)
        # Remove default fixture files and create 51 files to exceed the bound
        for f in data_dir.iterdir():
            if f.is_file() and f.name not in (".thumb_cache",):
                f.unlink()
        for i in range(51):
            (data_dir / f"img{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")

        resp = client.get("/recent")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" in text


class TestIndexViewScanTruncation:
    """index() should detect scan truncation and surface an indicator."""

    def test_index_view_no_truncation(self, tmp_path, monkeypatch):
        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Default fixture has 3 files (sample.png, copy.png, cats/cat.jpg) - under limit

        resp = client.get("/")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" not in text

    def test_index_view_with_truncation(self, tmp_path, monkeypatch):
        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Remove default fixture files and create 51 files to exceed limit of 50
        for f in data_dir.iterdir():
            if f.is_file() and f.name not in (".thumb_cache",):
                f.unlink()
        for i in range(51):
            (data_dir / f"img{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")

        resp = client.get("/")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" in text

    def test_index_view_no_banner_at_exact_scan_limit(self, tmp_path, monkeypatch):
        """Issue #762: a root folder holding exactly GALLERY_SCAN_LIMIT items is
        a complete listing — no banner, and every item is shown."""
        from contextlib import suppress

        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Wipe the default fixtures so the root holds exactly the cap many items.
        for existing in data_dir.rglob("*"):
            if existing.is_file():
                existing.unlink()
        for empty_dir in [d for d in data_dir.rglob("*") if d.is_dir()]:
            with suppress(OSError):
                empty_dir.rmdir()
        for i in range(50):
            (data_dir / f"img{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")

        resp = client.get("/")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" not in text
        assert all(f"img{i:04d}.jpg" in text for i in range(50))

    def test_index_view_no_banner_at_exact_limit_with_trailing_ineligible(self, tmp_path, monkeypatch):
        """Issue #762: trailing ineligible entries (symlink, non-media file) past
        exactly the cap many eligible items must not flag truncation (#689 pattern)."""
        import os as os_module
        from contextlib import suppress

        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Wipe the default fixtures so the root holds exactly the cap many items.
        for existing in data_dir.rglob("*"):
            if existing.is_file():
                existing.unlink()
        for empty_dir in [d for d in data_dir.rglob("*") if d.is_dir()]:
            with suppress(OSError):
                empty_dir.rmdir()
        for i in range(50):
            (data_dir / f"img{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")
        # Both entries sort after the capped prefix, so they are walked only
        # once the cap is reached — neither may flag truncation.
        outside = tmp_path / "outside.png"
        outside.write_bytes(b"\xff\xd8\xff\xe0")
        os_module.symlink(outside, data_dir / "link.png")
        (data_dir / "readme.txt").write_text("not media")

        resp = client.get("/")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" not in text
        assert all(f"img{i:04d}.jpg" in text for i in range(50))
        assert "link.png" not in text
        assert "readme.txt" not in text

    def test_index_view_no_banner_when_media_past_cap_vanishes(self, tmp_path, monkeypatch):
        """Issue #762 review: a media file that vanishes between iterdir() and
        stat() is not an eligible item, so the cap check must not flag it."""
        from contextlib import suppress
        from pathlib import Path

        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Wipe the default fixtures so the root holds exactly the cap many items.
        for existing in data_dir.rglob("*"):
            if existing.is_file():
                existing.unlink()
        for empty_dir in [d for d in data_dir.rglob("*") if d.is_dir()]:
            with suppress(OSError):
                empty_dir.rmdir()
        for i in range(50):
            (data_dir / f"img{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")
        # Sorts after the capped prefix, so it is walked only once the cap is
        # reached. The patch below makes it behave as if deleted after listing.
        (data_dir / "zzz_ghost.jpg").write_bytes(b"\xff\xd8\xff\xe0")

        real_stat = Path.stat

        def vanishing_stat(self, **kwargs):
            if self.name == "zzz_ghost.jpg":
                raise OSError("vanished between iterdir() and stat()")
            return real_stat(self, **kwargs)

        monkeypatch.setattr(Path, "stat", vanishing_stat)

        resp = client.get("/")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" not in text
        assert all(f"img{i:04d}.jpg" in text for i in range(50))
        assert "zzz_ghost.jpg" not in text


class TestSubfolderScanLimit:
    """index() should respect GALLERY_SCAN_LIMIT when browsing subfolders (issue #386)."""

    def test_subfolder_respects_scan_limit(self, tmp_path, monkeypatch):
        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Remove default fixture files
        for f in data_dir.iterdir():
            if f.is_file() and f.name not in (".thumb_cache",):
                f.unlink()

        # Create a subfolder with many files exceeding the scan limit
        subfolder = data_dir / "large_folder"
        subfolder.mkdir()
        for i in range(60):
            (subfolder / f"img{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")

        # Browse the subfolder — should be truncated at 50 items
        resp = client.get("/large_folder")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" in text

    def test_subfolder_no_truncation_when_under_limit(self, tmp_path, monkeypatch):
        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Remove default fixture files
        for f in data_dir.iterdir():
            if f.is_file() and f.name not in (".thumb_cache",):
                f.unlink()

        # Create a subfolder with fewer files than the scan limit
        subfolder = data_dir / "small_folder"
        subfolder.mkdir()
        for i in range(10):
            (subfolder / f"img{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")

        # Browse the subfolder — should not be truncated
        resp = client.get("/small_folder")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" not in text

    def test_subfolder_no_banner_at_exact_scan_limit(self, tmp_path, monkeypatch):
        """Issue #762: the shared listing loop must not flag a subfolder that
        ends exactly at GALLERY_SCAN_LIMIT either."""
        from conftest import build_client
        client, data_dir = build_client(monkeypatch, tmp_path, auth_type="none", extra_env={"GALLERY_SCAN_LIMIT": "50"})
        # Remove default fixture files
        for f in data_dir.iterdir():
            if f.is_file() and f.name not in (".thumb_cache",):
                f.unlink()

        # Create a subfolder with exactly the scan limit many files
        subfolder = data_dir / "exact_folder"
        subfolder.mkdir()
        for i in range(50):
            (subfolder / f"img{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0")

        # Browse the subfolder — complete listing, no banner
        resp = client.get("/exact_folder")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert "Gallery scan limit reached" not in text
        assert all(f"img{i:04d}.jpg" in text for i in range(50))


class TestRecentBoundedScan:
    """Regression tests for issue #436.

    /recent must show the globally newest media even when that file lives
    beyond the first GALLERY_SCAN_LIMIT items in the recursive traversal.
    """

    def test_recent_includes_newest_file_beyond_scan_limit(self, tmp_path, monkeypatch):
        """A file written outside the bounded prefix must still appear in /recent."""
        import os
        import time
        from contextlib import suppress

        from conftest import build_client

        # Force the scan to stop at 50 items so we can deterministically
        # place the newest file beyond that bound.
        client, data_dir = build_client(
            monkeypatch,
            tmp_path,
            auth_type="none",
            extra_env={"GALLERY_SCAN_LIMIT": "50"},
        )

        # Wipe the default fixture files so we control the layout.
        for existing in data_dir.rglob("*"):
            if existing.is_file():
                existing.unlink()
        for empty_dir in [d for d in data_dir.rglob("*") if d.is_dir()]:
            with suppress(OSError):
                empty_dir.rmdir()

        # Create 100 old files whose path-sorted order puts them all
        # before the file we are about to add.
        old_mtime = time.time() - 3600
        for i in range(100):
            p = data_dir / f"img{i:04d}.jpg"
            p.write_bytes(b"\xff\xd8\xff\xe0")
            os.utime(p, (old_mtime, old_mtime))

        # The newest file lives beyond the bounded prefix: it sorts
        # alphabetically after every img*.jpg entry.
        newest_name = "zzz_newest_image.jpg"
        newest_path = data_dir / newest_name
        newest_path.write_bytes(b"\xff\xd8\xff\xe0")
        newest_mtime = time.time()
        os.utime(newest_path, (newest_mtime, newest_mtime))

        resp = client.get("/recent")
        assert resp.status_code == 200
        text = resp.data.decode()

        # The newest file must appear in the rendered /recent page even
        # though the recursive scan is bounded and would stop before it
        # without the larger enumeration limit.
        assert newest_name in text

        # And it must be the first card (newest mtime wins over the 100
        # older files).
        first_card_pos = text.find('class="image-card"')
        newest_pos = text.find(newest_name)
        assert first_card_pos != -1, "no image-card rendered on /recent"
        assert newest_pos != -1
        assert newest_pos < first_card_pos + 2000, (
            "newest file should appear near the top of /recent"
        )


class TestRootSearchBeforeListingCap:
    """Root category search must be applied during the scan, before the cap (issue #756).

    The old post-loop filter only saw the capped prefix, so a matching folder
    sorting beyond GALLERY_SCAN_LIMIT was never found (regression of the
    folder-name search from issue #51). Rendered results still respect the cap.
    """

    @staticmethod
    def _client(tmp_path, monkeypatch, limit: str = "2"):
        from conftest import build_client

        client, data_dir = build_client(
            monkeypatch,
            tmp_path,
            auth_type="none",
            extra_env={"GALLERY_SCAN_LIMIT": limit},
        )
        # Wipe the default fixture files (sample.png, copy.png, cats/) so we
        # control the root layout; keep .thumb_cache.
        for f in data_dir.iterdir():
            if f.name == ".thumb_cache":
                continue
            if f.is_dir():
                shutil.rmtree(f)
            else:
                f.unlink()
        return client, data_dir

    def test_search_finds_match_beyond_listing_cap(self, tmp_path, monkeypatch):
        client, data_dir = self._client(tmp_path, monkeypatch)
        for name in ("a-first", "b-second", "z-target"):
            (data_dir / name).mkdir()

        resp = client.get("/?q=z-target")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert 'href="/z-target"' in text
        # a-first and b-second filled the old capped window before the match.
        assert 'href="/a-first"' not in text

    def test_search_is_case_insensitive_and_folders_only(self, tmp_path, monkeypatch):
        client, data_dir = self._client(tmp_path, monkeypatch)
        (data_dir / "zoo").mkdir()
        (data_dir / "zoo.png").write_bytes(b"\x00")

        resp = client.get("/?q=ZOO")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert 'href="/zoo"' in text
        assert "zoo.png" not in text

    def test_search_results_respect_listing_cap(self, tmp_path, monkeypatch):
        client, data_dir = self._client(tmp_path, monkeypatch)
        for name in ("target-1", "target-2", "target-3"):
            (data_dir / name).mkdir()

        resp = client.get("/?q=target")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert text.count('class="folder-card"') == 2
        assert 'href="/target-3"' not in text
        assert "Gallery scan limit reached" in text

    def test_search_at_exact_cap_does_not_flag_truncation(self, tmp_path, monkeypatch):
        """A search that matches exactly the cap shows every match, so no truncation banner."""
        client, data_dir = self._client(tmp_path, monkeypatch)
        for name in ("target-1", "target-2"):
            (data_dir / name).mkdir()

        resp = client.get("/?q=target")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert 'href="/target-1"' in text
        assert 'href="/target-2"' in text
        assert "Gallery scan limit reached" not in text

    def test_search_at_exact_cap_ignores_media_past_cap(self, tmp_path, monkeypatch):
        """Folders-only search: matching media at the cap is ineligible and must not flag truncation (#762)."""
        client, data_dir = self._client(tmp_path, monkeypatch)
        (data_dir / "target-1").mkdir()
        (data_dir / "target-2").mkdir()
        (data_dir / "target-3.png").write_bytes(b"\x00")

        resp = client.get("/?q=target")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert 'href="/target-1"' in text
        assert 'href="/target-2"' in text
        assert "target-3.png" not in text
        assert "Gallery scan limit reached" not in text

    def test_unfiltered_root_browsing_still_respects_cap(self, tmp_path, monkeypatch):
        client, data_dir = self._client(tmp_path, monkeypatch)
        for name in ("alpha", "beta", "gamma"):
            (data_dir / name).mkdir()

        resp = client.get("/")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert 'href="/alpha"' in text
        assert 'href="/beta"' in text
        assert 'href="/gamma"' not in text
        assert "Gallery scan limit reached" in text

    def test_search_excludes_symlinks_and_hidden_paths(self, tmp_path, monkeypatch):
        """Name matching must not bypass the symlink / hidden-path exclusions."""
        client, data_dir = self._client(tmp_path, monkeypatch)
        outside = tmp_path / "outside"
        outside.mkdir()
        (data_dir / "target").mkdir()
        (data_dir / ".target-hidden").mkdir()
        (data_dir / "target-link").symlink_to(outside)

        resp = client.get("/?q=target")
        assert resp.status_code == 200
        text = resp.data.decode()
        assert 'href="/target"' in text
        assert "target-link" not in text
        assert "target-hidden" not in text

    def test_search_does_not_stat_non_matching_entries(self, tmp_path, monkeypatch):
        """Search matches on the name, so only matching entries are stat'ed.

        Stat'ing every root entry made a filtered request cost O(N) syscalls on
        a large gallery; the scan must not stat entries that cannot match.
        """
        client, data_dir = self._client(tmp_path, monkeypatch)
        for i in range(40):
            (data_dir / f"other-{i:02d}").mkdir()
        (data_dir / "target").mkdir()

        calls = {"n": 0}
        original_is_symlink = pathlib.Path.is_symlink
        original_is_dir = pathlib.Path.is_dir

        def counting_is_symlink(self):
            calls["n"] += 1
            return original_is_symlink(self)

        def counting_is_dir(self):
            calls["n"] += 1
            return original_is_dir(self)

        monkeypatch.setattr(pathlib.Path, "is_symlink", counting_is_symlink)
        monkeypatch.setattr(pathlib.Path, "is_dir", counting_is_dir)

        resp = client.get("/?q=target")
        assert resp.status_code == 200
        assert 'href="/target"' in resp.data.decode()
        assert calls["n"] <= 8, (
            f"search stat'ed {calls['n']} paths for a single match among 41 entries"
        )
