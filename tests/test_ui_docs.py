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
