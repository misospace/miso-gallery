from pathlib import Path

REPO = Path(__file__).parents[1]


def test_ui_doc_names_all_six_pages_and_shared_places():
    doc = (REPO / "docs" / "ui.md").read_text()
    for name in (
        "index.html",
        "recent.html",
        "trash.html",
        "login.html",
        "settings.html",
        "about.html",
        "templates/service-worker.js",
        "CORE_ASSETS",
        "STATIC_URL_PATTERNS",
        "CACHE_VERSION",
        "Dockerfile",
        "pyproject.toml",
        "docs/licensing.md",
    ):
        assert name in doc, f"{name} is missing from docs/ui.md"
    assert "PWA_THEME_COLOR" in doc
    assert "issue #799" in doc and "issue #801" in doc


def test_ui_doc_covers_verified_updates_and_separate_stages():
    doc = (REPO / "docs" / "ui.md").read_text()
    for width in ("390", "768", "1440", "1920", "2560", "3440", "5120"):
        assert width in doc, f"{width}px width is missing from docs/ui.md"
    for term in ("digest", "manifest", "release", "home-ops", "live"):
        assert term in doc, f"{term} is missing from docs/ui.md"
    for check in (
        "Resizing",
        "Keyboard focus",
        "Active navigation",
        "Long labels",
        "Contrast",
    ):
        assert check in doc, f"{check} check is missing from docs/ui.md"
    for theme in ("light", "dark"):
        assert theme in doc, f"{theme} theme is missing from docs/ui.md"
    for stage in (
        "Stage 1: automated tests",
        "Stage 2: browser pass",
        "Stage 3: release verification",
        "Stage 4: home-ops verification",
        "Stage 5: live verification",
    ):
        assert stage in doc, f"{stage} is missing from docs/ui.md"
    archive_verify = doc.index("Verify the archive before you extract it")
    manifest_check = doc.index("per-file manifest")
    copy_verified = doc.index("Copy only the verified files")
    assert archive_verify < manifest_check < copy_verified, (
        "docs/ui.md must verify the archive digest, then the per-file "
        "manifest, then copy only verified files"
    )
