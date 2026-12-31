import re
from pathlib import Path


def test_dockerfile_packages_tag_store():
    dockerfile = Path("Dockerfile").read_text()
    copy_commands = [
        line.split()
        for line in dockerfile.splitlines()
        if line.strip().startswith("COPY ")
    ]

    assert any("tag_store.py" in command[1:-1] for command in copy_commands)


def test_dockerfile_packages_thumbnails():
    dockerfile = Path("Dockerfile").read_text()
    copy_commands = [
        line.split()
        for line in dockerfile.splitlines()
        if line.strip().startswith("COPY ")
    ]

    assert any("thumbnails.py" in command[1:-1] for command in copy_commands)


def test_dockerfile_packages_oidc():
    dockerfile = Path("Dockerfile").read_text()
    copy_commands = [
        line.split()
        for line in dockerfile.splitlines()
        if line.strip().startswith("COPY ")
    ]

    assert any("oidc.py" in command[1:-1] for command in copy_commands)


def test_dockerfile_packages_llm_api():
    dockerfile = Path("Dockerfile").read_text()
    copy_commands = [
        line.split()
        for line in dockerfile.splitlines()
        if line.strip().startswith("COPY ")
    ]

    assert any("llm_api.py" in command[1:-1] for command in copy_commands)


def test_dockerfile_packages_gallery_scan():
    dockerfile = Path("Dockerfile").read_text()
    copy_commands = [
        line.split()
        for line in dockerfile.splitlines()
        if line.strip().startswith("COPY ")
    ]

    assert any("gallery_scan.py" in command[1:-1] for command in copy_commands)


def test_dockerfile_uses_entrypoint():
    """Dockerfile should use entrypoint.sh instead of hardcoded CMD."""
    dockerfile = Path("Dockerfile").read_text()
    assert "entrypoint.sh" in dockerfile
    assert "ENTRYPOINT" in dockerfile
    # Should NOT have hardcoded workers in CMD
    lines = [line.strip() for line in dockerfile.splitlines() if line.strip().startswith("CMD")]
    assert not any("--workers" in line for line in lines), (
        "Worker count should not be hardcoded in CMD"
    )


def test_dockerfile_documents_rate_limiter_limitation():
    """Dockerfile should document the in-memory rate limiter limitation."""
    dockerfile = Path("Dockerfile").read_text()
    assert "rate limiter" in dockerfile.lower() or "rate limiting" in dockerfile.lower()


def test_entrypoint_script_exists():
    """entrypoint.sh must exist and be executable."""
    entrypoint = Path("entrypoint.sh")
    assert entrypoint.exists(), "entrypoint.sh is missing"
    assert entrypoint.stat().st_mode & 0o111, "entrypoint.sh is not executable"


def test_entrypoint_uses_web_concurrency():
    """entrypoint.sh should read WEB_CONCURRENCY env var."""
    entrypoint = Path("entrypoint.sh").read_text()
    assert "WEB_CONCURRENCY" in entrypoint
    assert "gunicorn" in entrypoint
    # Should have a default value
    assert ":=" in entrypoint or "${WEB_CONCURRENCY:-" in entrypoint


def test_entrypoint_documents_rate_limiter_warning():
    """entrypoint.sh should warn about in-memory rate limiter with multiple workers."""
    entrypoint = Path("entrypoint.sh").read_text()
    assert "rate limiter" in entrypoint.lower() or "rate limiting" in entrypoint.lower()


def test_entrypoint_gunicorn_timeout_at_least_max_task_timeout():
    """Gunicorn --timeout must be >= max WEBHOOK_TASK_TIMEOUT (120s).

    Regression test for issue #385: webhook tasks can run up to 120s, but
    gunicorn's default 30s worker timeout would kill the worker mid-task.
    """
    entrypoint = Path("entrypoint.sh").read_text()
    match = re.search(r"--timeout\s+(\d+)", entrypoint)
    assert match, "entrypoint.sh should set --timeout for gunicorn"
    timeout = int(match.group(1))
    # Max webhook task timeout is 120s (hard-coded cap in app.py)
    max_task_timeout = 120
    assert timeout >= max_task_timeout, (
        f"gunicorn --timeout ({timeout}s) must be >= max WEBHOOK_TASK_TIMEOUT ({max_task_timeout}s)"
    )


def test_dockerfile_creates_appuser_group():
    """Dockerfile should create a dedicated appuser group."""
    dockerfile = Path("Dockerfile").read_text()
    assert "groupadd" in dockerfile
    assert "appuser" in dockerfile


def test_dockerfile_creates_appuser_user():
    """Dockerfile should create a dedicated appuser user with numeric UID."""
    dockerfile = Path("Dockerfile").read_text()
    assert "useradd" in dockerfile
    # Must use a numeric UID (DL3066 compliance)
    assert "-u 10001" in dockerfile


def test_dockerfile_uses_appuser():
    """Dockerfile should switch to appuser before ENTRYPOINT."""
    dockerfile = Path("Dockerfile").read_text()
    lines = dockerfile.splitlines()
    user_line = None
    entrypoint_line = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("USER"):
            user_line = i
        if stripped.startswith("ENTRYPOINT"):
            entrypoint_line = i
    assert user_line is not None, "No USER directive found"
    assert entrypoint_line is not None, "No ENTRYPOINT directive found"
    assert user_line < entrypoint_line, "USER must come before ENTRYPOINT"
    # Must use numeric UID (DL3066 compliance)
    assert "USER 10001" in dockerfile


def test_dockerfile_chowns_data():
    """Dockerfile should chown /data to appuser."""
    dockerfile = Path("Dockerfile").read_text()
    assert "chown" in dockerfile
    assert "/data" in dockerfile


def test_dockerfile_packages_assets():
    """Dockerfile should copy assets/ into the image at an assets destination."""
    dockerfile = Path("Dockerfile").read_text()
    copy_commands = [
        line.split()
        for line in dockerfile.splitlines()
        if line.strip().startswith("COPY ")
    ]

    def asset_basename(token):
        return token.rstrip("/").rsplit("/", 1)[-1]

    assert any(
        asset_basename(command[-1]) == "assets"
        and any(
            asset_basename(source) == "assets" for source in command[1:-1]
        )
        for command in copy_commands
    )


def test_assets_present_in_repo():
    """Tracked static assets must exist in the repo for the image to serve them."""
    for name in (
        "icon-192.png",
        "icon-512.png",
        "miso-gallery-logo.png",
        "favicon.ico",
        "theme.js",
        "theme.css",
        "image-metadata.js",
    ):
        asset = Path("assets") / name
        assert asset.exists(), f"assets/{name} is missing"
# Regression guard for issue #502 (assets excluded from the Docker build
# context): the authoritative check is the "Verify asset endpoints in built
# image" step in .github/workflows/tests.yaml, which builds miso-gallery:test
# and asserts /favicon.ico, /assets/icon-192.png, and /assets/icon-512.png
# return HTTP 200, image/*, non-empty bodies. A local .dockerignore matcher
# was removed (issue #506) because it approximated Docker semantics
# (no ordered ! re-inclusions, incomplete pattern support) and could reject
# valid .dockerignore configurations.


def test_service_worker_template_loads_from_repo():
    """The repo checkout must always ship a non-empty templates/service-worker.js."""
    import app

    assert app.SERVICE_WORKER_TEMPLATE, "templates/service-worker.js must be non-empty"


def test_dockerfile_packages_templates():
    """Dockerfile should copy templates/ into the image (issue #547: Docker is the deploy path)."""
    dockerfile = Path("Dockerfile").read_text()
    copy_commands = [
        line.split()
        for line in dockerfile.splitlines()
        if line.strip().startswith("COPY ")
    ]
    assert any("templates/" in command[1:-1] for command in copy_commands)


def test_missing_service_worker_error_names_packaging_decision(tmp_path):
    """The service-worker loader raises a message naming the library-only decision and its recovery paths (issue #547)."""
    import pytest

    from app import _load_service_worker_template

    with pytest.raises(RuntimeError) as excinfo:
        _load_service_worker_template(str(tmp_path / "templates" / "service-worker.js"))
    message = str(excinfo.value)
    assert "installed (pip) copy" in message
    assert "partial source checkout" in message
    assert "Docker is the supported deploy path" in message
    assert "Packaging invariant" in message
    assert "docs/runbook.md" in message


def test_dockerfile_healthcheck_probes_health_endpoint():
    """Dockerfile should define a HEALTHCHECK backed by the read-only /health endpoint (issue #789)."""
    dockerfile = Path("Dockerfile").read_text()
    assert "HEALTHCHECK" in dockerfile
    cmd_lines = [line for line in dockerfile.splitlines() if line.strip().startswith("CMD ")]
    assert any("/health" in line and "PORT" in line for line in cmd_lines), (
        "HEALTHCHECK must probe /health on the PORT the entrypoint binds"
    )


def test_dockerfile_healthcheck_uses_json_form():
    """HEALTHCHECK CMD must use JSON/exec form (DL3025), not shell form."""
    dockerfile = Path("Dockerfile").read_text()
    healthcheck_lines = [
        line for line in dockerfile.splitlines() if "HEALTHCHECK" in line or line.strip().startswith("CMD [")
    ]
    for line in healthcheck_lines:
        if line.strip().startswith("CMD "):
            assert line.strip().startswith("CMD ["), (
                "HEALTHCHECK CMD must use JSON/exec form per DL3025, not shell form"
            )


def test_entrypoint_creates_thumbnail_cache_dir():
    """entrypoint.sh must pre-create .thumb_cache so /health is healthy on fresh volumes (issue #789)."""
    entrypoint = Path("entrypoint.sh").read_text()
    assert ".thumb_cache" in entrypoint, (
        "entrypoint.sh must create .thumb_cache at startup so /health does not report it missing"
    )
    assert "DATA_FOLDER" in entrypoint, (
        "entrypoint.sh must respect DATA_FOLDER env var when creating .thumb_cache"
    )


def test_entrypoint_thumbnail_cache_mkdir_is_best_effort():
    """A non-writable DATA_FOLDER must not abort startup (issue #789 review).

    Under ``set -e`` a bare ``mkdir -p ... .thumb_cache`` turns a cache-write
    limitation into a container that never starts; the app previously created
    the cache lazily and only /health reported it. The mkdir must be guarded
    (``if !`` / ``||``) so gunicorn still launches and /health stays truthful.
    """
    entrypoint = Path("entrypoint.sh").read_text()
    cache_mkdir_lines = [
        line.strip()
        for line in entrypoint.splitlines()
        if "mkdir" in line and ".thumb_cache" in line
    ]
    assert cache_mkdir_lines, "entrypoint.sh must still pre-create .thumb_cache"
    for line in cache_mkdir_lines:
        assert line.startswith("if !") or "||" in line, (
            "the .thumb_cache mkdir must be best-effort: a non-writable "
            "DATA_FOLDER must not abort startup under set -e (issue #789 review)"
        )


def test_entrypoint_thumb_cache_matches_app_data_folder_semantics():
    """DATA_FOLDER resolution must match app.py/health.py (issue #789 review).

    Both resolve ``os.environ.get("DATA_FOLDER", "/data")``: unset means /data,
    an explicit empty string means the working directory (``Path("")``). A
    ``${DATA_FOLDER:-/data}`` expansion collapses the empty case to /data and
    pre-creates the cache where the app never looks, leaving /health failing.
    """
    entrypoint = Path("entrypoint.sh").read_text()
    assert "${DATA_FOLDER-/data}" in entrypoint, (
        "unset DATA_FOLDER must default to /data without collapsing an "
        "explicit empty value: use ${DATA_FOLDER-/data}, not ${DATA_FOLDER:-/data}"
    )
    assert re.search(r"\$\{[A-Za-z_][A-Za-z0-9_]*:-\.\}", entrypoint), (
        "an empty DATA_FOLDER must resolve to the working directory, matching "
        "Path(os.environ.get('DATA_FOLDER', '/data')) in app.py/health.py"
    )


def test_install_stays_library_only():
    """Enforce the issue #547 decision: no package-data / MANIFEST.in may ship data dirs."""
    pyproject = Path("pyproject.toml").read_text()
    assert "[tool.setuptools.package-data]" not in pyproject, (
        "issue #547: the install is library-only; templates/ and assets/ must not ship in the wheel"
    )
    assert not Path("MANIFEST.in").exists(), (
        "issue #547: MANIFEST.in is not used; the install is library-only"
    )
