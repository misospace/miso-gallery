"""Structural tests for the AGPL artifact-compliance checks (issue #713).

The compliance contract has four enforcement points: the Dockerfile copies the
required notices into the image, the compliance script checks the notices and
the license label, the Tests workflow runs the script against the locally
built image, and the Release workflow runs it against the published tag with
the tag revision pinned. The licensing doc must inventory the bundled runtime
dependencies. The workflows are parsed with a tiny line-based scanner so the
tests stay free of new dependencies, matching
``test_build_workflow_concurrency``.
"""

import re
from pathlib import Path

REPO = Path(__file__).parents[1]
DOC_DIR = "/usr/share/doc/miso-gallery"


def test_compliance_script_exists_and_is_executable():
    script = REPO / "scripts" / "check_image_compliance.sh"
    assert script.exists(), "scripts/check_image_compliance.sh is missing"
    assert script.stat().st_mode & 0o111, "compliance script is not executable"


def test_compliance_script_checks_notices_label_and_revision():
    text = (REPO / "scripts" / "check_image_compliance.sh").read_text()
    assert "$DOC_DIR/LICENSE" in text
    assert "$DOC_DIR/NOTICE" in text
    assert "$DOC_DIR/LICENSES/GPL-3.0.txt" in text
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in text
    assert "AGPL-3.0-only" in text
    assert "org.opencontainers.image.licenses" in text
    assert "--revision" in text
    assert "org.opencontainers.image.revision" in text


def test_dockerfile_copies_required_notices():
    dockerfile = (REPO / "Dockerfile").read_text()
    assert f"COPY LICENSE NOTICE {DOC_DIR}/" in dockerfile
    assert f"COPY LICENSES/GPL-3.0.txt {DOC_DIR}/LICENSES/GPL-3.0.txt" in dockerfile
    assert 'org.opencontainers.image.licenses="AGPL-3.0-only"' in dockerfile


def test_tests_workflow_verifies_built_image_notices():
    text = (REPO / ".github" / "workflows" / "tests.yaml").read_text()
    assert "scripts/check_image_compliance.sh miso-gallery:test" in text


def _job_block(workflow_text, job_name):
    """Return the lines of a top-level job block (2-space-indented key)."""
    lines = workflow_text.splitlines()
    job_marker = re.compile(r"^  [A-Za-z_][A-Za-z0-9_-]*:\s*$")
    start = None
    end = len(lines)
    for i, line in enumerate(lines):
        if line == f"  {job_name}:":
            start = i
        elif start is not None and job_marker.match(line):
            end = i
            break
    assert start is not None, f"job {job_name} is missing from the workflow"
    return lines[start:end]


def test_release_workflow_compliance_job_checks_published_image():
    text = (REPO / ".github" / "workflows" / "release.yaml").read_text()
    body = "\n".join(_job_block(text, "compliance"))
    assert "needs: [resolve-release, merge]" in body
    assert "packages: read" in body
    assert "scripts/check_image_compliance.sh" in body
    assert "--revision" in body
    assert "needs.resolve-release.outputs.sha" in body
    assert "needs.resolve-release.outputs.version" in body


def test_release_workflow_pins_license_and_revision_labels():
    text = (REPO / ".github" / "workflows" / "release.yaml").read_text()
    assert "org.opencontainers.image.licenses=AGPL-3.0-only" in text
    assert (
        "org.opencontainers.image.revision=${{ needs.resolve-release.outputs.sha }}"
        in text
    )


def _requirement_names():
    names = []
    for line in (REPO / "requirements.txt").read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        names.append(re.split(r"[><=!~;\s\[]", line, maxsplit=1)[0].lower())
    return names


def test_licensing_doc_inventories_runtime_requirements():
    doc = (REPO / "docs" / "licensing.md").read_text().lower()
    for name in _requirement_names():
        assert name in doc, f"{name} is missing from the docs/licensing.md inventory"


def test_licensing_doc_documents_verification_and_open_questions():
    doc = (REPO / "docs" / "licensing.md").read_text()
    assert "scripts/check_image_compliance.sh" in doc
    assert "Open questions" in doc
