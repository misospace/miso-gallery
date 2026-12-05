"""Regression tests for .github/workflows/build.yaml concurrency groups.

Issue #726: the build job's concurrency group was keyed only by workflow and
architecture, so pull-request builds shared the group with main-push builds.
GitHub replaces an existing pending job when a newer job queues in the same
group, so PR traffic could cancel a pending main build and leave the
multi-architecture manifest unpublished.

The group must separate pull-request events from pushes (and each PR from
every other PR) while keeping per-architecture isolation. The merge job must
still wait on both architecture jobs so main builds publish the manifest.

Like ``test_build_workflow_fork_guard``, the workflow is parsed with a tiny
line-based scanner so no new dependencies are required.
"""

import re
from pathlib import Path

REPO = Path(__file__).parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "build.yaml"

JOB_INDENT = 2


def _workflow_text():
    assert WORKFLOW.exists(), f"{WORKFLOW} is missing"
    return WORKFLOW.read_text()


def _build_job_lines():
    """Return the lines of the ``build`` job (from ``  build:`` to the next
    top-level job key or end of file)."""
    lines = _workflow_text().splitlines()
    job_marker = re.compile(rf"^ {{{JOB_INDENT}}}[A-Za-z_][A-Za-z0-9_-]*:\s*$")
    start = None
    end = len(lines)
    for i, line in enumerate(lines):
        if re.match(rf"^ {{{JOB_INDENT}}}build:\s*$", line):
            start = i
        elif start is not None and job_marker.match(line):
            end = i
            break
    assert start is not None, "build.yaml must define a 'build' job"
    return lines[start:end]


def _concurrency_group_template():
    """Return the raw ``concurrency.group`` value of the build job."""
    job_lines = _build_job_lines()
    in_concurrency = False
    concurrency_indent = None
    for line in job_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if not in_concurrency:
            if stripped == "concurrency:":
                in_concurrency = True
                concurrency_indent = indent
            continue
        if indent <= concurrency_indent:
            break
        match = re.match(r"^\s*group:\s*(.+?)\s*$", line)
        if match:
            return match.group(1)
    raise AssertionError("build job must declare concurrency.group")


def _render(template, context):
    """Render ``${{ ... }}`` expressions in ``template`` against ``context``.

    Supports dotted property access and ``||`` chains with GitHub expression
    semantics: a missing property yields null (falsy), so evaluation falls
    through to the next operand.
    """

    def resolve(expr):
        value = context
        for part in expr.strip().split("."):
            if not isinstance(value, dict) or part not in value:
                return None
            value = value[part]
        return value

    def replace(match):
        for operand in match.group(1).split("||"):
            value = resolve(operand)
            if value is not None and value is not False:
                return str(value)
        return ""

    return re.sub(r"\$\{\{\s*(.+?)\s*\}\}", replace, template)


def _push_context(arch):
    return {
        "github": {
            "workflow": "Build",
            "event_name": "push",
            "ref": "refs/heads/main",
            "repository": "misospace/miso-gallery",
            "event": {},
        },
        "matrix": {"arch": arch},
    }


def _pr_context(arch, number=730):
    return {
        "github": {
            "workflow": "Build",
            "event_name": "pull_request",
            "ref": f"refs/pull/{number}/merge",
            "repository": "misospace/miso-gallery",
            "event": {
                "pull_request": {
                    "number": number,
                    "head": {"repo": {"full_name": "misospace/miso-gallery"}},
                }
            },
        },
        "matrix": {"arch": arch},
    }


def test_build_job_declares_a_concurrency_group():
    template = _concurrency_group_template()
    assert "${{" in template, "concurrency.group must be a template expression"


def test_pull_request_and_main_push_never_share_a_concurrency_group():
    """The core issue #726 invariant: rendered groups for pull_request events
    must differ from rendered groups for main pushes, on every architecture."""
    template = _concurrency_group_template()
    for arch in ("amd64", "arm64"):
        main_group = _render(template, _push_context(arch))
        for number in (1, 730, 99999):
            pr_group = _render(template, _pr_context(arch, number))
            assert pr_group != main_group, (
                f"PR #{number} shares concurrency group {main_group!r} with main push"
            )


def test_each_pull_request_has_its_own_concurrency_group():
    """One PR's queued build must not evict another PR's pending build."""
    template = _concurrency_group_template()
    groups = {
        _render(template, _pr_context("amd64", number))
        for number in (1, 2, 3, 730)
    }
    assert len(groups) == 4, f"expected one group per PR; got {sorted(groups)}"


def test_architecture_isolation_is_retained():
    """amd64 and arm64 jobs must stay in separate groups so neither cancels
    the other's pending build."""
    template = _concurrency_group_template()
    assert _render(template, _push_context("amd64")) != _render(
        template, _push_context("arm64")
    )
    assert _render(template, _pr_context("amd64")) != _render(
        template, _pr_context("arm64")
    )


def test_group_resolves_to_a_stable_main_push_identity():
    """Main pushes (event without pull_request) still resolve to a single
    non-empty group per architecture so back-to-back main pushes queue
    instead of racing."""
    template = _concurrency_group_template()
    first = _render(template, _push_context("amd64"))
    second = _render(template, _push_context("amd64"))
    assert first != ""
    assert first == second


def test_merge_job_still_waits_for_the_build_matrix():
    """Manifest publication (issue #726 acceptance) requires the merge job to
    keep ``needs: build`` so it runs only after both architecture jobs."""
    lines = _workflow_text().splitlines()
    merge_start = None
    for i, line in enumerate(lines):
        if re.match(rf"^ {{{JOB_INDENT}}}merge:\s*$", line):
            merge_start = i
            break
    assert merge_start is not None, "build.yaml must define a 'merge' job"
    needs_pattern = re.compile(r"^ {4}needs:\s*\[?([^\]]*?)\]?\s*$")
    for line in lines[merge_start:]:
        match = needs_pattern.match(line)
        if match:
            needs = [job.strip().strip("'\"") for job in match.group(1).split(",")]
            assert "build" in needs, "merge job must keep 'needs: build'"
            break
    else:
        raise AssertionError("merge job must declare needs: build")
