"""Regression tests for the batched thumbnail cache cleanup helper (issue #249).

The cleanup matcher uses the leading path-identity digest written by
``thumbnails.thumbnail_filename`` (issue #515), so these tests construct cache
files using the same digest helper to stay aligned with the on-disk shape.
"""
import os
import threading
import time

from PIL import Image

import thumbnails
from thumbnails import _thumbnail_path_identity


def _make_cached_file(cache_dir, rel_path, stat_value):
    """Create a fake cached thumbnail with the same on-disk shape the real code uses."""
    identity = _thumbnail_path_identity(rel_path)
    return cache_dir / f"{identity}.{stat_value}.1.jpg"


def test_batch_remove_thumbnails_removes_all_matching_paths_in_one_walk(monkeypatch, tmp_path):
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    # ensure_thumbnail_cache_dir() is a no-op for these tests — the cache already exists.
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    target_a = _make_cached_file(cache, "cats/cat", "111")
    target_b = _make_cached_file(cache, "dogs/dog", "222")
    target_c = _make_cached_file(cache, "sub/dir/img", "333")
    survivor = _make_cached_file(cache, "unrelated__x", "444")
    for f in (target_a, target_b, target_c, survivor):
        f.write_bytes(b"x")

    app_module.batch_remove_thumbnails(["cats/cat", "dogs/dog", "sub/dir/img"])

    assert not target_a.exists()
    assert not target_b.exists()
    assert not target_c.exists()
    assert survivor.exists(), "unrelated cache file must not be deleted"


def test_batch_remove_thumbnails_noop_on_empty(monkeypatch, tmp_path):
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)
    # Must not raise even when the path list is empty or the cache is empty.
    app_module.batch_remove_thumbnails([])
    app_module.batch_remove_thumbnails(["any/path"])


def test_remove_thumbnail_cache_for_delegates_to_batch(monkeypatch, tmp_path):
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    target = _make_cached_file(cache, "cats/cat", "111")
    other = _make_cached_file(cache, "dogs/dog", "222")
    target.write_bytes(b"x")
    other.write_bytes(b"x")

    app_module.remove_thumbnail_cache_for("cats/cat")

    assert not target.exists()
    assert other.exists()


def test_batch_remove_thumbnails_does_not_delete_legacy_path_swapped_files(monkeypatch, tmp_path):
    """Issue #515: cache files written by the old ``<path-swap>.<mtime>.<size>.jpg``
    contract must NOT be deleted by ``batch_remove_thumbnails`` matching the new
    digest-based identity. The two formats share no prefix (the legacy one has
    no hex-digest segment), so a delete for any current path must leave legacy
    files alone and vice versa — the cleanup contract is intentionally scoped to
    files it actually authored.
    """
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    # Legacy file shape: ``<rel_path with / swapped for __>.<mtime_ns>.<size>.jpg``.
    legacy = cache / "cats__cat.111.1.jpg"
    legacy.write_bytes(b"legacy")

    # Deleting the modern cache entry for the same rel_path must not touch the
    # legacy file (the cleanup contract does not own legacy entries — they are
    # orphans handled by future regeneration, never by unsafe bulk delete).
    app_module.remove_thumbnail_cache_for("cats/cat")
    assert legacy.exists(), "legacy cache file must NOT be deleted by modern cleanup"


def test_batch_remove_thumbnails_isolates_colliding_path_names(monkeypatch, tmp_path):
    """Issue #515: ``a/b.png`` and ``a__b.png`` are distinct paths whose legacy
    cache names collapsed to ``a__b.png``; the new identity digest must keep
    each path's cache files fully isolated under arbitrary stat values.
    """
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    nested = _make_cached_file(cache, "a/b.png", "100")
    flat = _make_cached_file(cache, "a__b.png", "100")
    nested.write_bytes(b"n")
    flat.write_bytes(b"f")

    app_module.batch_remove_thumbnails(["a/b.png"])

    assert not nested.exists(), "the nested-path cache entry must be deleted"
    assert flat.exists(), "the flat-name cache entry must NOT be deleted (distinct path)"

    app_module.batch_remove_thumbnails(["a__b.png"])

    assert not flat.exists()
    assert not nested.exists()


def test_batch_remove_thumbnails_deletes_every_version_of_each_identity(monkeypatch, tmp_path):
    """Issue #688: every cached version (distinct stat values) of each requested
    identity is removed by the same single walk, while other identities keep
    all of their versions."""
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    targets = [
        _make_cached_file(cache, rel, stat_value)
        for rel, stat_values in (("cats/cat", ("111", "222")), ("dogs/dog", ("333", "444")))
        for stat_value in stat_values
    ]
    survivors = [
        _make_cached_file(cache, "unrelated/a", stat_value) for stat_value in ("555", "666")
    ]
    for f in targets + survivors:
        f.write_bytes(b"x")

    app_module.batch_remove_thumbnails(["cats/cat", "dogs/dog"])

    assert not any(f.exists() for f in targets), (
        "every version of a requested identity must be deleted"
    )
    assert all(f.exists() for f in survivors), (
        "no version of an unrequested identity may be deleted"
    )


def test_batch_remove_thumbnails_requires_exact_first_segment_match(monkeypatch, tmp_path):
    """Issue #688: only the exact first dot-delimited segment of a cache filename
    identifies a path. A name sharing the leading characters of an identity
    without the segment boundary — or truncating it — must survive, as must
    unrelated files in the cache dir."""
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    identity = _thumbnail_path_identity("cats/cat")
    exact = cache / f"{identity}.111.1.jpg"
    longer = cache / f"{identity}extra.111.1.jpg"
    truncated = cache / f"{identity[:-1]}.111.1.jpg"
    junk = cache / "not-a-cache-entry.txt"
    for f in (exact, longer, truncated, junk):
        f.write_bytes(b"x")

    app_module.batch_remove_thumbnails(["cats/cat", "other/img"])

    assert not exact.exists(), "the exact identity segment must be deleted"
    assert longer.exists(), "a name extending the identity without a dot must survive"
    assert truncated.exists(), "a name truncating the identity must survive"
    assert junk.exists(), "an unrelated file must survive"


def test_batch_remove_thumbnails_deletes_extensionless_identity_file(monkeypatch, tmp_path):
    """Issue #688 documented delta: a cache file named exactly ``<identity>``,
    with no dot-delimited stat suffix, is now deleted. ``thumbnail_filename``
    never writes this shape, so it is unreachable in practice; the old
    ``startswith(identity + ".")`` scan left such a file in place, and this
    test pins the new first-segment behavior deliberately."""
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    identity = _thumbnail_path_identity("cats/cat")
    extensionless = cache / identity
    other_identity_file = cache / _thumbnail_path_identity("other/img")
    for f in (extensionless, other_identity_file):
        f.write_bytes(b"x")

    app_module.batch_remove_thumbnails(["cats/cat"])

    assert not extensionless.exists(), (
        "a file named exactly the requested identity must be deleted"
    )
    assert other_identity_file.exists(), (
        "a file named exactly an unrequested identity must survive"
    )


def test_batch_remove_thumbnails_walks_the_cache_dir_exactly_once(monkeypatch, tmp_path):
    """Issue #688: one cleanup call performs a single directory walk and at most
    one identity membership test per entry — never a per-prefix rescan."""
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    class CountingCacheDir(type(cache)):
        calls = 0

        def iterdir(self):
            CountingCacheDir.calls += 1
            return super().iterdir()

    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", CountingCacheDir(cache))

    identity_checks = []
    original = thumbnails._cache_entry_identity

    def counting(name):
        identity_checks.append(name)
        return original(name)

    monkeypatch.setattr(thumbnails, "_cache_entry_identity", counting)

    requested = [f"path/{i}" for i in range(5)]
    for i, rel in enumerate(requested):
        _make_cached_file(cache, rel, str(100 + i)).write_bytes(b"x")
    survivor = _make_cached_file(cache, "unrelated", "999")
    survivor.write_bytes(b"x")

    app_module.batch_remove_thumbnails(requested)

    assert CountingCacheDir.calls == 1, "cleanup must walk the cache dir exactly once"
    assert len(identity_checks) == 6, (
        "each of the 6 cache entries must cost exactly one identity check, "
        f"got {identity_checks!r}"
    )
    remaining = {p.name for p in cache.iterdir()}
    assert remaining == {survivor.name}, "only the unrequested cache entry may remain"


def test_generate_thumbnail_never_exposes_partial_final_file(monkeypatch, tmp_path):
    """Issue #707: the JPEG is rendered to a temp file and installed with
    ``os.replace``, so a reader never sees a truncated file under the final name."""
    cache = tmp_path / "cache"
    cache.mkdir()
    final = cache / "entry.jpg"
    source = tmp_path / "src.png"
    Image.new("RGB", (64, 64), color="red").save(source)

    real_save = Image.Image.save
    started = threading.Event()
    release = threading.Event()

    def slow_save(self, fp, *args, **kwargs):
        with open(fp, "wb") as fh:
            fh.write(b"\xff\xd8\xff" + b"\x00" * 100)
        started.set()
        assert release.wait(timeout=5)
        return real_save(self, fp, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "save", slow_save)

    thread = threading.Thread(target=thumbnails.generate_thumbnail, args=(source, final))
    thread.start()
    assert started.wait(timeout=5)
    assert not final.exists(), "final path must not exist while the save is mid-flight"
    release.set()
    thread.join(timeout=5)
    assert not thread.is_alive()

    with Image.open(final) as img:
        img.verify()


def test_generate_thumbnail_failure_leaves_no_final_and_no_temp(monkeypatch, tmp_path):
    """Issue #707: a failed save unlinks the temp file and never installs the final name."""
    cache = tmp_path / "cache"
    cache.mkdir()
    final = cache / "entry.jpg"
    source = tmp_path / "src.png"
    Image.new("RGB", (64, 64), color="red").save(source)

    def failing_save(self, fp, *args, **kwargs):
        with open(fp, "wb") as fh:
            fh.write(b"\xff\xd8\xff")
        raise OSError("disk failure")

    monkeypatch.setattr(Image.Image, "save", failing_save)

    try:
        thumbnails.generate_thumbnail(source, final)
    except OSError:
        pass
    else:
        raise AssertionError("generate_thumbnail must propagate the save failure")

    assert not final.exists()
    assert list(cache.iterdir()) == [], "no temp file may be left behind"


def test_concurrent_generate_thumbnail_single_identity_yields_valid_jpeg(tmp_path):
    """Issue #707: concurrent writers to one output path leave a single valid JPEG."""
    cache = tmp_path / "cache"
    cache.mkdir()
    final = cache / "entry.jpg"
    source = tmp_path / "src.png"
    Image.effect_noise((256, 256), 100).convert("RGB").save(source)

    worker_count = 8
    barrier = threading.Barrier(worker_count)
    errors = []

    def worker():
        try:
            barrier.wait(timeout=10)
            thumbnails.generate_thumbnail(source, final)
        except BaseException as exc:  # surfaced via the errors list
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(worker_count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert not errors, f"concurrent generation raised: {errors!r}"
    with Image.open(final) as img:
        img.verify()
    assert list(cache.iterdir()) == [final], "no temp leftovers may remain in the cache dir"


def test_cleanup_never_touches_inflight_temp_files(monkeypatch, tmp_path):
    """Issue #707: the ``.thumb-tmp.`` prefix yields an empty first segment, so
    cache cleanup never deletes an in-flight temp file nor treats it as an entry."""
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    inflight = cache / ".thumb-tmp.abc123.jpg"
    inflight.write_bytes(b"partial")
    entry = _make_cached_file(cache, "cats/cat", "111")
    entry.write_bytes(b"x")

    thumbnails.batch_remove_thumbnails(["cats/cat"])

    assert not entry.exists(), "the matching cache entry must be deleted"
    assert inflight.exists(), "an in-flight temp file must never be deleted by cleanup"


def test_installed_cache_mode_tracks_umask():
    """Issue #707 review: the installed mode masks 0644 by the deployment umask and is capped at 0644."""
    assert thumbnails._installed_cache_mode(0o022) == 0o644
    assert thumbnails._installed_cache_mode(0o077) == 0o600
    assert thumbnails._installed_cache_mode(0o007) == 0o640
    assert thumbnails._installed_cache_mode(0o000) == 0o644


def test_generate_thumbnail_installs_entry_with_direct_save_permissions(tmp_path):
    """Issue #707 review: the installed entry carries 0644 masked by the process umask,
    the mode the pre-change direct ``open(path, "wb")`` save produced."""
    cache = tmp_path / "cache"
    cache.mkdir()
    final = cache / "entry.jpg"
    source = tmp_path / "src.png"
    Image.new("RGB", (64, 64), color="red").save(source)

    saved_umask = os.umask(0o022)
    os.umask(saved_umask)
    assert thumbnails._installed_cache_mode(saved_umask) == thumbnails._INSTALLED_CACHE_MODE

    thumbnails.generate_thumbnail(source, final)

    assert final.stat().st_mode & 0o777 == thumbnails._installed_cache_mode(saved_umask)


def test_integrity_check_sweeps_abandoned_temp_files(monkeypatch, tmp_path):
    """Issue #707 review: a maintenance run removes ``.thumb-tmp.*`` files left
    by a SIGKILLed writer, while fresh temps and real cache entries survive."""
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(app_module, "DATA_FOLDER", data)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    abandoned = cache / ".thumb-tmp.abandoned.jpg"
    abandoned.write_bytes(b"partial")
    old = time.time() - 2 * thumbnails._STALE_TEMP_MAX_AGE_SECONDS
    os.utime(abandoned, (old, old))
    inflight = cache / ".thumb-tmp.inflight.jpg"
    inflight.write_bytes(b"partial")
    entry = _make_cached_file(cache, "cats/cat", "111")
    entry.write_bytes(b"x")

    thumbnails.run_thumbnail_integrity_check()

    assert not abandoned.exists(), "an abandoned temp file must be swept"
    assert inflight.exists(), "a temp file inside the age cutoff must survive the sweep"
    assert entry.exists(), "real cache entries must never be swept"


def test_sweep_never_unlinks_through_symlink(monkeypatch, tmp_path):
    """Issue #707 review: the sweeper follows the #445 rule and leaves a planted
    ``.thumb-tmp.*`` symlink (and its external target) untouched."""
    import app as app_module

    cache = tmp_path / "thumbs"
    cache.mkdir()
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(app_module, "THUMBNAIL_CACHE_DIR", cache)
    monkeypatch.setattr(app_module, "DATA_FOLDER", data)
    monkeypatch.setattr(thumbnails, "ensure_thumbnail_cache_dir", lambda: None)

    external = tmp_path / "victim.jpg"
    external.write_bytes(b"precious")
    old = time.time() - 2 * thumbnails._STALE_TEMP_MAX_AGE_SECONDS
    os.utime(external, (old, old))
    link = cache / ".thumb-tmp.planted.jpg"
    link.symlink_to(external)

    removed = thumbnails._sweep_stale_temp_files()

    assert removed == 0
    assert link.is_symlink()
    assert external.exists(), "the sweep must never unlink through a symlink"
