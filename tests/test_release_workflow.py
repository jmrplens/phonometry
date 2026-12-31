#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The release workflow's guarantees, read off the workflow files themselves.

The release cannot be exercised end to end by a test: it uploads to PyPI, and
a version can be uploaded once. What it promises can still be read from the
YAML, and these tests hold the promises a careless edit would break without
any run failing until the day of a release:

- a manual run is a rehearsal, and no step that publishes, tags or attests
  runs in one;
- the only identity that can upload is an OIDC token in a job that holds
  nothing else, and no workflow reads a stored PyPI token any more;
- no job is granted a token by default;
- neither phonometry nor the PyOctaveBand stub is uploaded from a commit on
  which Python CI did not succeed: the upload waits for that run, nothing on
  the way lets it go ahead after the wait failed, and the wait has the time it
  allows itself;
- the Python CI run that wait reads on a merge commit is never cancelled: only
  a newer run of the same pull request cancels a run, and a cancelled run
  posts nothing on the pull request;
- the built wheel is verified on the same platforms and Python versions the
  test suite runs on;
- every file the GitHub Release carries has build provenance, and the
  checksum file is named for its version, as SECURITY.md says;
- every build of either package, the ones uploaded to PyPI and the ones CI
  makes on a pull request, uses the setuptools ``requirements-release.txt``
  pins and fails on a warning, the SBOM step alone left out, and the release
  builds twice and holds the second build to the checksum file of the first;
- the bridge is built at its commit's time, its wheel is checked for stray
  files, and CI builds that wheel twice and compares the two;
- every pull request builds the release the same way, twice on Linux, and
  once more on macOS against the checksum file of the Linux build, so a
  bump of the pins or a difference between the two systems shows before a
  release depends on it;
- after a release, a job on another operating system rebuilds the tag the
  way SECURITY.md tells anyone to and compares it with PyPI, holding no
  token; in a rehearsal it rebuilds the commit and compares it with the run's
  own files, which publishes nothing;
- the GitLab mirror is dispatched from a job of its own, the only one that
  can dispatch a workflow, so a failed dispatch neither fails the GitHub
  Release job nor keeps the rebuild from running;
- every tool a publishing workflow installs comes from a pinned requirements
  file, and the build checks the classifiers against the list PyPI takes.
"""

from __future__ import annotations

import pathlib
import re
import shlex
import subprocess
import sys
import tomllib
from typing import Any

import pytest
import yaml
from packaging.requirements import Requirement

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_WORKFLOWS = _ROOT / ".github" / "workflows"

#: What a release step does that a rehearsal must never do.
_PUBLISHING_ACTIONS = (
    "pypa/gh-action-pypi-publish",
    "actions/attest-build-provenance",
    "actions/attest-sbom",
)
_PUBLISHING_COMMANDS = ("gh release create", "gh workflow run")
_GUARD = "env.REHEARSAL != 'true'"

#: The step that waits for Python CI on the commit being published.
_CI_WAIT = "Require a green Python CI on this commit"

#: Where the wait sets the time it gives Python CI to finish, in seconds.
_FINISH_DEADLINE = re.compile(r"finish_deadline=\$\(\( SECONDS \+ (\d+) \)\)")

#: The condition the wait runs under in each workflow: the release skips it for
#: a version already tagged, which publishes nothing, and the stub always runs it.
_CI_WAIT_CONDITION = {
    "release.yml": "steps.version.outputs.skip != 'true'",
    "publish-stub.yml": None,
}

#: A status function in a job's ``if``. Without one a job runs only when every
#: job it needs succeeded; with ``always()``, ``!cancelled()``, ``failure()`` or
#: ``success() || ...`` it can run after one of them failed.
_STATUS_FUNCTION = re.compile(r"\b(?:always|success|failure|cancelled)\s*\(")


def _load(name: str) -> dict[str, Any]:
    return yaml.safe_load((_WORKFLOWS / name).read_text(encoding="utf-8"))


def _steps(workflow: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [
        (job_id, step)
        for job_id, job in workflow["jobs"].items()
        for step in job.get("steps", [])
    ]


def _publishes(step: dict[str, Any]) -> bool:
    uses = step.get("uses", "")
    run = step.get("run", "")
    return uses.startswith(_PUBLISHING_ACTIONS) or any(
        command in run for command in _PUBLISHING_COMMANDS
    )


def _upstream(workflow: dict[str, Any], job: str) -> set[str]:
    """Every job *job* waits for, directly or through another."""
    needs = workflow["jobs"][job].get("needs", [])
    direct = {needs} if isinstance(needs, str) else set(needs)
    return direct.union(*(_upstream(workflow, other) for other in direct))


def _uploaders(workflow: dict[str, Any]) -> set[str]:
    """The jobs that upload to PyPI."""
    return {
        job
        for job, step in _steps(workflow)
        if step.get("uses", "").startswith("pypa/gh-action-pypi-publish")
    }


def _between(workflow: dict[str, Any], first: str, last: str) -> set[str]:
    """Every job on a chain of ``needs`` from *first* to *last*, both included."""
    return {
        job
        for job in workflow["jobs"]
        if (job == first or first in _upstream(workflow, job))
        and (job == last or job in _upstream(workflow, last))
    }


def _ci_wait(workflow: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """The job that waits for Python CI, and the step that does the waiting."""
    found = [
        (job, step) for job, step in _steps(workflow) if step.get("name") == _CI_WAIT
    ]
    assert len(found) == 1, f"expected one step named {_CI_WAIT!r}, found {len(found)}"
    return found[0]


def test_the_stub_is_published_only_after_the_wait_for_ci() -> None:
    """The stub waits for Python CI before anything is built, as the release does.

    A version number cannot be uploaded twice, and the stub's build job holds
    ten minutes and no Actions permission, which is why the wait is a job of
    its own that the build needs. The step is the release's own, so a later
    change to how long it waits, or to what it accepts, reaches both or fails
    here.
    """
    stub = _load("publish-stub.yml")
    job, step = _ci_wait(stub)
    assert job == "preflight"
    assert stub["jobs"][job]["permissions"] == {"actions": "read"}
    assert not any("uses" in other for other in stub["jobs"][job]["steps"]), (
        "the wait reads the API, not the checkout, and runs no action"
    )
    uploading = _uploaders(stub)
    assert uploading
    for name in uploading:
        assert job in _upstream(stub, name), f"{name} does not wait for {job}"
    assert job in _upstream(stub, "build"), "the build runs before CI has passed"
    _, released = _ci_wait(_load("release.yml"))
    assert step["run"] == released["run"]
    assert step["env"] == released["env"]


@pytest.mark.parametrize("name", ["release.yml", "publish-stub.yml"])
def test_nothing_lets_the_upload_go_ahead_after_the_wait_for_ci_failed(
    name: str,
) -> None:
    """A failed wait stops every job between it and the upload.

    The ``needs`` alone do not say so. A step whose ``if`` is false does not
    run, a step or a job marked ``continue-on-error`` counts as passed when it
    fails, and a job whose ``if`` calls a status function runs after a job it
    needs failed. Each is one line, and with any of them the wait is still
    there, still the release's word for word, and nothing waits for it.
    """
    workflow = _load(name)
    job, step = _ci_wait(workflow)
    assert "continue-on-error" not in step, f"{name}: the wait may fail and pass"
    assert step.get("if") == _CI_WAIT_CONDITION[name], (
        f"{name}: the wait runs under {step.get('if')!r}"
    )
    uploaders = _uploaders(workflow)
    assert uploaders, f"{name} no longer uploads through trusted publishing"
    for uploader in uploaders:
        assert job in _upstream(workflow, uploader), f"{uploader} does not wait"
        for between in sorted(_between(workflow, job, uploader)):
            settings = workflow["jobs"][between]
            assert "continue-on-error" not in settings, (
                f"{name}: {between} lets {uploader} run after it failed"
            )
            condition = str(settings.get("if", ""))
            assert not _STATUS_FUNCTION.search(condition), (
                f"{name}: {between} runs under {condition!r}, which does not "
                f"stop at a failed {job}"
            )


@pytest.mark.parametrize("name", ["release.yml", "publish-stub.yml"])
def test_the_wait_for_ci_ends_before_its_job_is_killed(name: str) -> None:
    """The job's ceiling lies above the wait's own deadline.

    Below it, the runner kills the job mid-wait with a cancellation that names
    no cause, where the wait would have said what it was still waiting on.
    """
    workflow = _load(name)
    job, step = _ci_wait(workflow)
    deadline = _FINISH_DEADLINE.search(step["run"])
    assert deadline is not None, f"{name}: the wait no longer sets finish_deadline"
    timeout_seconds = 60 * int(workflow["jobs"][job]["timeout-minutes"])
    assert timeout_seconds > int(deadline.group(1)), (
        f"{name}: {job} is killed after {timeout_seconds} s, before the wait "
        f"gives up at {deadline.group(1)} s"
    )


#: The concurrency of Python CI: a pull request's runs share a group and a
#: newer one cancels the older, while a push or a dispatched run, which has no
#: pull request number, falls back on its own run id and shares its group with
#: nothing. The group names the workflow because groups span the repository.
#: A re-run (attempt 2 or later) cancels nothing, so re-running the jobs of an
#: older commit waits for the newer head's run instead of cancelling it.
_CI_CONCURRENCY = {
    "group": "python-app-${{ github.event.pull_request.number || github.run_id }}",
    "cancel-in-progress": (
        "${{ github.event_name == 'pull_request' && github.run_attempt == 1 }}"
    ),
}

#: When the pull request comment is posted: after a red ``quality`` or
#: ``tests`` job as after a green one, in a pull request run, never in a
#: cancelled run, nor in one from a fork, whose token cannot post it.
_PR_COMMENT_CONDITION = (
    "${{ !cancelled() && github.event_name == 'pull_request' && "
    "!github.event.pull_request.head.repo.fork }}"
)


def test_only_a_newer_run_of_the_same_pull_request_cancels_python_ci() -> None:
    """The run the release waits for on main finishes, whatever is pushed next.

    The wait reads the newest Python CI run on the commit, whatever its event,
    and any conclusion but success stops the release. A group shared by push
    runs, or ``cancel-in-progress`` true for every event, lets the next merge
    to main cancel the run of the one before, and that release then stops on
    a cancelled run that found nothing wrong.
    """
    concurrency = _load("python-app.yml").get("concurrency")
    assert isinstance(concurrency, dict), (
        "Python CI has no concurrency block, so a push to a pull request no "
        "longer cancels the run of the commit it replaces"
    )
    cancels = concurrency.get("cancel-in-progress")
    assert cancels == _CI_CONCURRENCY["cancel-in-progress"], (
        f"Python CI cancels under {cancels!r}; only the first attempt of a pull "
        "request run may cancel another run"
    )
    assert concurrency.get("group") == _CI_CONCURRENCY["group"], (
        f"Python CI groups its runs as {concurrency.get('group')!r}; a push or "
        "a dispatched run must fall back on its own run id"
    )


def test_a_cancelled_run_leaves_the_pull_request_comment_alone() -> None:
    """The comment is posted after a red job, but not from a cancelled run.

    ``always()`` runs the job in a run a newer push cancelled, which holds
    the results of whatever finished before the cancel, none at all on a run
    cancelled early, and rewrites the sticky comment from them, "No test
    results found." in the second case.
    """
    condition = str(_load("python-app.yml")["jobs"]["pr-comment"].get("if", ""))
    assert "always()" not in condition, (
        f"pr-comment runs under {condition!r}, which includes a cancelled run"
    )
    assert "success()" not in condition, (
        f"pr-comment runs under {condition!r}, which skips it after a red job, "
        "the run whose comment matters most"
    )
    # The whole condition, so that neither half can be loosened: with ``||``
    # in place of ``&&`` a cancelled pull request run posts again.
    assert condition == _PR_COMMENT_CONDITION, (
        f"pr-comment runs under {condition!r}, not {_PR_COMMENT_CONDITION!r}: "
        "after a red job, only in a pull request run, never in a cancelled one"
    )


def test_a_manual_run_is_a_rehearsal() -> None:
    release = _load("release.yml")
    assert (
        release["env"]["REHEARSAL"] == "${{ github.event_name == 'workflow_dispatch' }}"
    )


def test_no_step_that_publishes_runs_in_a_rehearsal() -> None:
    release = _load("release.yml")
    publishing = [(job, step) for job, step in _steps(release) if _publishes(step)]
    assert len(publishing) >= 5, (
        "the release no longer uploads, attests, tags and dispatches"
    )
    unguarded = [
        f"{job}: {step.get('name', step.get('uses'))}"
        for job, step in publishing
        if _GUARD not in step.get("if", "")
    ]
    assert unguarded == []


def test_a_rehearsal_proves_the_trusted_publisher_without_uploading() -> None:
    release = _load("release.yml")
    proof = [
        step
        for _, step in _steps(release)
        if "_/oidc/mint-token" in step.get("run", "")
    ]
    assert len(proof) == 1
    assert proof[0]["if"] == "env.REHEARSAL == 'true'"
    assert "workflow release.yml" in proof[0]["run"], (
        "the message must name this file, which is what PyPI matches"
    )


@pytest.mark.parametrize("name", ["release.yml", "publish-stub.yml"])
def test_no_job_inherits_a_token(name: str) -> None:
    workflow = _load(name)
    assert workflow["permissions"] == {}
    assert all("permissions" in job for job in workflow["jobs"].values())


@pytest.mark.parametrize("name", ["release.yml", "publish-stub.yml"])
def test_the_upload_holds_nothing_but_its_oidc_token(name: str) -> None:
    workflow = _load(name)
    uploading = _uploaders(workflow)
    assert uploading, f"{name} no longer uploads through trusted publishing"
    for job in uploading:
        assert workflow["jobs"][job]["permissions"] == {"id-token": "write"}
        assert not any(
            "actions/checkout" in step.get("uses", "")
            for step in workflow["jobs"][job]["steps"]
        )


def test_no_workflow_reads_a_stored_pypi_token() -> None:
    readers = [
        path.name
        for path in _WORKFLOWS.glob("*.yml")
        if "PYPI_TOKEN" in path.read_text(encoding="utf-8")
    ]
    assert readers == []


def test_the_wheel_is_verified_where_the_suite_runs() -> None:
    verify = _load("release.yml")["jobs"]["verify"]["strategy"]["matrix"]
    tests = _load("python-app.yml")["jobs"]["tests"]["strategy"]["matrix"]
    assert verify["os"] == tests["os"]
    assert verify["python-version"] == tests["python-version"]


def test_the_mirror_is_dispatched_rather_than_triggered_by_another_run() -> None:
    mirror = _load("gitlab-mirror.yml")
    triggers = mirror.get("on", mirror.get(True))
    assert "workflow_run" not in triggers
    assert "workflow_dispatch" in triggers
    dispatches = [
        step["run"]
        for _, step in _steps(_load("release.yml"))
        if "gh workflow run" in step.get("run", "")
    ]
    assert dispatches == [
        'gh workflow run gitlab-mirror.yml --repo "$GITHUB_REPOSITORY" --ref main'
    ]


def test_a_failed_dispatch_of_the_mirror_leaves_the_release_and_the_rebuild_alone() -> (
    None
):
    """The dispatch runs in a job of its own, after the release, and nothing waits for it.

    Inside the GitHub Release job, a failed dispatch failed that job after the
    tag and the release existed, the rebuild that needs it was skipped, and
    running the failed jobs again could not bring the rebuild back, since the
    release step then refuses a tag that already has a release.
    """
    release = _load("release.yml")
    jobs = release["jobs"]
    dispatching = {
        job for job, step in _steps(release) if "gh workflow run" in step.get("run", "")
    }
    assert dispatching == {"mirror"}
    assert jobs["mirror"]["permissions"] == {"actions": "write"}
    assert jobs["mirror"]["if"] == "github.event_name != 'workflow_dispatch'"
    assert "github-release" in _upstream(release, "mirror")
    writers = sorted(
        job
        for job, settings in jobs.items()
        if settings["permissions"].get("actions") == "write"
    )
    assert writers == ["mirror"], "only the mirror's job may dispatch a workflow"
    waiting = sorted(job for job in jobs if "mirror" in _upstream(release, job))
    assert waiting == [], f"{waiting} would not run after a failed dispatch"
    steps = jobs["github-release"]["steps"]
    creates = next(
        index
        for index, step in enumerate(steps)
        if "gh release create" in step.get("run", "")
    )
    after = [
        step.get("name", step.get("uses"))
        for step in steps[creates + 1 :]
        if step.get("if") != "env.REHEARSAL == 'true'"
    ]
    assert after == [], f"a release runs {after} after the release exists"


# ==========================================================================
# Provenance for every file, and a build anyone can repeat
# ==========================================================================
#: Where a release's files lie when the GitHub Release job attests and uploads
#: them: the sdist and the wheel, and the checksum file and the SBOM.
_RELEASE_GLOBS = {"dist/*", "extras/*"}

#: The checksum file, as the build job names it and as SECURITY.md shows it.
_CHECKSUM_FILE = re.compile(r"phonometry-(?:\$VERSION|\d+\.\d+\.\d+)\.sha256")


def _security_section(heading: str) -> str:
    text = (_ROOT / "SECURITY.md").read_text(encoding="utf-8")
    start = text.index(f"## {heading}\n")
    end = text.find("\n## ", start + 1)
    return text[start : end if end != -1 else None]


def _bash_blocks(text: str) -> str:
    """The commands of every ``bash`` block of *text*, a line ending in a backslash joined to the next."""
    blocks = re.findall(r"```bash\n(.*?)```", text, flags=re.DOTALL)
    return re.sub(r"\\\n\s*", "", "\n".join(blocks))


def _job_runs(workflow: dict[str, Any], job: str) -> str:
    return "\n".join(
        step.get("run", "") for step in workflow["jobs"][job].get("steps", [])
    )


def _python_of(workflow: dict[str, Any], job: str) -> str:
    """The Python a job's steps run: the one its setup puts on the path.

    A setup with ``update-environment: false`` installs a Python that a step
    calls by its path alone, and leaves the job's own where it was.
    """
    versions = [
        step["with"]["python-version"]
        for step in workflow["jobs"][job]["steps"]
        if step.get("uses", "").startswith("actions/setup-python@")
        and step["with"].get("update-environment", True) is not False
    ]
    assert len(versions) == 1, f"{job} sets up {len(versions)} Pythons"
    return str(versions[0])


def test_every_file_the_release_uploads_is_attested() -> None:
    """The provenance names the same globs the release uploads, and nothing less.

    It named ``dist/*`` alone, while the release also uploaded the checksum
    file and the SBOM, so two of its four files could not be traced to the
    run that wrote them.
    """
    job = _load("release.yml")["jobs"]["github-release"]
    attested = [
        step["with"]["subject-path"]
        for step in job["steps"]
        if step.get("uses", "").startswith("actions/attest-build-provenance@")
    ]
    assert len(attested) == 1
    assert set(attested[0].split()) == _RELEASE_GLOBS
    uploads = [
        step["run"]
        for step in job["steps"]
        if "gh release create" in step.get("run", "")
    ]
    assert len(uploads) == 1
    assert set(re.findall(r"(?:dist|extras)/\S*", uploads[0])) == _RELEASE_GLOBS
    downloaded = {
        step["with"]["path"]
        for step in job["steps"]
        if step.get("uses", "").startswith("actions/download-artifact@")
    }
    assert {glob.removesuffix("/*") for glob in _RELEASE_GLOBS} <= downloaded


def test_the_checksum_file_is_named_for_its_version_where_it_is_written_and_read() -> (
    None
):
    build = _job_runs(_load("release.yml"), "build")
    assert _CHECKSUM_FILE.search(build), (
        "the build job writes no phonometry-$VERSION.sha256"
    )
    for document in ("SECURITY.md", "CONTRIBUTING.md"):
        text = (_ROOT / document).read_text(encoding="utf-8")
        assert "SHA256SUMS" not in text, f"{document} still names SHA256SUMS"
    assert _CHECKSUM_FILE.search(_security_section("Verifying a release"))
    for path in _WORKFLOWS.glob("*.yml"):
        assert "SHA256SUMS" not in path.read_text(encoding="utf-8"), path.name


#: A command that builds a distribution of phonometry or of the bridge.
_BUILDS = re.compile(r"-m build\b|\bpip wheel\b|scripts/build_release\.py")
#: Installing the pinned release tooling, from the checkout or from a clone.
_INSTALLS_PINS = re.compile(r"-m pip install -r \S*requirements-release\.txt")


@pytest.mark.parametrize("name", ["release.yml", "publish-stub.yml", "python-app.yml"])
def test_every_build_uses_the_pinned_back_end(name: str) -> None:
    """The setuptools of ``requirements-release.txt``, not the newest of the day.

    ``python -m build`` and ``pip wheel`` make an environment of their own and
    install whatever setuptools is newest into it, so two builds of one commit
    a week apart could differ; every build of either package, the ones that
    reach PyPI and the ones CI makes on a pull request, uses the pinned one in
    place, through ``--no-isolation`` directly or through
    ``scripts/build_release.py``. On a pull request a bump of the pins that
    breaks a build then fails where it can still be fixed.
    """
    workflow = _load(name)
    builders = sorted(
        job for job in workflow["jobs"] if _BUILDS.search(_job_runs(workflow, job))
    )
    assert builders, f"{name}: no job builds anything"
    for uploader in _uploaders(workflow):
        assert set(builders) & _upstream(workflow, uploader), (
            f"{name}: nothing upstream of {uploader} builds what it uploads"
        )
    for job in builders:
        runs = _job_runs(workflow, job)
        assert _INSTALLS_PINS.search(runs), f"{name}: {job} builds without the pins"
        assert not re.search(r"\bpip wheel\b", runs), f"{name}: {job} runs pip wheel"
        commands = re.findall(r"-m build\b[^\n]*", runs)
        assert all("--no-isolation" in command for command in commands), commands


#: A build command run with warnings as errors, set on its own line.
_STRICT_ON_THE_LINE = re.compile(r"(?:^|\s)PYTHONWARNINGS=error\s")


def _strict_env(env: object) -> bool:
    return isinstance(env, dict) and env.get("PYTHONWARNINGS") == "error"


@pytest.mark.parametrize("name", ["release.yml", "publish-stub.yml", "python-app.yml"])
def test_every_build_fails_on_a_warning(name: str) -> None:
    """``PYTHONWARNINGS=error`` on every build of either package.

    setuptools printed nine "Package would be ignored" blocks on every build
    of the release, one per data directory, and nothing failed: the warnings
    sat in the job log, and the first build that met them under strict
    warnings was a user's. Each build runs with the variable in its step's
    ``env`` or on its own command line, so a warning the pinned back end
    prints fails the pull request that brings it.
    """
    workflow = _load(name)
    lax = []
    for job, step in _steps(workflow):
        if _strict_env(step.get("env")):
            continue
        lax += [
            f"{job}: {line.strip()}"
            for line in step.get("run", "").splitlines()
            if (found := _BUILDS.search(line))
            and not _STRICT_ON_THE_LINE.search(line[: found.start()])
        ]
    assert lax == []


def test_the_sbom_is_written_without_strict_warnings() -> None:
    """cyclonedx-bom 7.6.0 and 8.0.1 warn about themselves and exit 1 under it.

    They raise DeprecationWarnings and a ResourceWarning of their own, which
    say nothing about the package, so the variable stays off the step, its
    job and its workflow.
    """
    workflow = _load("release.yml")
    assert not _strict_env(workflow.get("env"))
    sbom = [
        (job, step)
        for job, step in _steps(workflow)
        if "cyclonedx" in step.get("run", "")
    ]
    assert sbom, "release.yml writes no SBOM; update this test"
    for job, step in sbom:
        assert not _strict_env(workflow["jobs"][job].get("env")), job
        assert not _strict_env(step.get("env")), job
        assert "PYTHONWARNINGS" not in step["run"], job


#: The commit's time, which setuptools writes into every member of the wheel.
_COMMIT_TIME = "SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)"


@pytest.mark.parametrize(
    ("name", "job"),
    [("python-app.yml", "built-package"), ("publish-stub.yml", "build")],
)
def test_the_bridge_is_built_at_its_commit_time_and_its_wheel_checked(
    name: str, job: str
) -> None:
    """The stub's wheel gives the same bytes from one commit, and no stray file.

    Without ``SOURCE_DATE_EPOCH`` setuptools stamps every member with the time
    of the build, so two builds of one commit a second apart differ; with it
    the wheel is the commit's alone. ``check-wheel-contents`` reads it for
    stray or duplicated files, as the release reads phonometry's wheel.
    """
    runs = _job_runs(_load(name), job)
    builds = [line.strip() for line in runs.splitlines() if "-m build" in line]
    assert builds
    assert all(_COMMIT_TIME in line for line in builds), builds
    assert "check-wheel-contents stub/dist/*.whl" in runs


def test_ci_builds_the_bridge_wheel_twice_and_compares_the_two() -> None:
    """A second wheel of the commit, byte for byte the first."""
    runs = _job_runs(_load("python-app.yml"), "built-package")
    wheels = [
        line for line in runs.splitlines() if "-m build" in line and "--wheel" in line
    ]
    assert len(wheels) == 1, wheels
    assert re.search(r'cmp stub/dist/\*\.whl "\$RUNNER_TEMP"/\S+/\*\.whl', runs)


def test_the_pinned_back_end_satisfies_both_packages() -> None:
    """``--no-isolation`` builds with what is installed, so the pins must fit."""
    pins = {}
    for line in (
        (_ROOT / "requirements-release.txt").read_text(encoding="utf-8").splitlines()
    ):
        line = line.split("#", 1)[0].strip()
        if line:
            requirement = Requirement(line)
            (pinned,) = requirement.specifier
            assert pinned.operator == "==", f"{line} is not an exact pin"
            pins[requirement.name.lower()] = pinned.version
    assert "setuptools" in pins
    for project in ("pyproject.toml", "stub/pyproject.toml"):
        with (_ROOT / project).open("rb") as handle:
            requires = tomllib.load(handle)["build-system"]["requires"]
        for entry in requires:
            requirement = Requirement(entry)
            name = requirement.name.lower()
            assert name in pins, f"{project} builds with {name}, which nothing pins"
            assert requirement.specifier.contains(pins[name]), (
                f"{project} asks for {entry}, and the release pins {name} {pins[name]}"
            )


def _pins(name: str) -> dict[str, str]:
    """The exact pins of requirements file *name*, by normalised name."""
    pins = {}
    for line in (_ROOT / name).read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            requirement = Requirement(line)
            (pinned,) = requirement.specifier
            assert pinned.operator == "==", f"{name}: {line} is not an exact pin"
            pins[re.sub(r"[-_.]+", "-", requirement.name).lower()] = pinned.version
    return pins


def test_the_build_holds_the_classifiers_to_the_list_pypi_takes() -> None:
    """setuptools checks ``project.classifiers`` only when trove-classifiers is there.

    Without it a classifier PyPI does not know builds, passes ``twine check
    --strict`` and a rehearsal, and is refused by PyPI at the upload, which
    only a release makes. ``scripts/build_release.py`` builds without
    isolation in the environment ``requirements-release.txt`` makes, so the
    list it pins is the one the build reads, in a rehearsal and on every pull
    request.
    """
    assert "trove-classifiers" in _pins("requirements-release.txt")


#: A requirements file of the repository, from the checkout or from a clone.
_PINNED_FILE = re.compile(r"(?:source/)?requirements(?:-[a-z]+)?\.txt")
#: What a publishing workflow installs by name rather than from a pinned file:
#: pip itself, the wheel the run built and the version it published.
_INSTALLED_BY_NAME = frozenset(
    {
        "pip",
        "dist/phonometry-$VERSION-py3-none-any.whl",
        "dist/phonometry-$VERSION-py3-none-any.whl[full]",
        "phonometry==$VERSION",
    }
)


def _installed(line: str) -> list[str]:
    """What the ``pip install`` command of *line* installs, each ``-r`` file as ``-r FILE``."""
    if not re.search(r"\bpip\b.*\binstall\b", line):
        return []
    lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    tokens = list(lexer)
    if "pip" not in tokens or "install" not in tokens[tokens.index("pip") :]:
        return []
    arguments = tokens[tokens.index("install", tokens.index("pip")) + 1 :]
    found = []
    while arguments and arguments[0] not in {";", "&&", "||", "|"}:
        argument = arguments.pop(0)
        if argument == "-r":
            found.append(f"-r {arguments.pop(0)}")
        elif not argument.startswith("-"):
            found.append(argument)
    return found


@pytest.mark.parametrize("name", ["release.yml", "publish-stub.yml"])
def test_every_tool_a_publishing_workflow_installs_is_pinned(name: str) -> None:
    """A tool installed by name is whatever version came out that morning.

    The attestation of the wheel on PyPI was verified with the
    ``pypi-attestations`` of the day, which no rehearsal runs, so a release
    would have been the first run to meet a new one.
    """
    unpinned = [
        f"{job}: {item}"
        for job, step in _steps(_load(name))
        for line in re.sub(r"\\\n\s*", " ", step.get("run", "")).splitlines()
        for item in _installed(line)
        if not (
            _PINNED_FILE.fullmatch(item.removeprefix("-r "))
            if item.startswith("-r ")
            else item in _INSTALLED_BY_NAME
        )
    ]
    assert unpinned == []


def test_the_reading_of_a_pip_command_line() -> None:
    assert _installed(
        'python -m pip install --no-cache-dir "phonometry==$VERSION"; then'
    ) == ["phonometry==$VERSION"]
    assert _installed(
        'python -m pip --python "$X/bin/python" install --no-cache-dir "dist/a.whl"'
    ) == ["dist/a.whl"]
    assert _installed(
        '"$B/bin/python" -m pip install -r source/requirements-release.txt'
    ) == ["-r source/requirements-release.txt"]
    assert _installed("python -m pip install --upgrade pip") == ["pip"]
    assert _installed("python -m pip install --no-cache-dir pypi-attestations") == [
        "pypi-attestations"
    ]
    assert _installed("python -m pypi_attestations verify pypi") == []


def test_the_release_builds_twice_and_holds_the_second_to_the_first() -> None:
    build = _load("release.yml")["jobs"]["build"]
    runs = [step.get("run", "") for step in build["steps"]]
    builds = [run for run in runs if "scripts/build_release.py" in run]
    assert len(builds) == 2, builds
    assert "--check" not in builds[0]
    assert re.search(r"--check \S*phonometry-\$VERSION\.sha256", builds[1])
    assert not any("python -m build" in run for run in runs)


def test_the_rebuild_runs_after_the_release_holding_no_token() -> None:
    """On another operating system, after the tag and the upload exist."""
    release = _load("release.yml")
    rebuild = release["jobs"]["rebuild"]
    assert rebuild["runs-on"] == "macos-latest"
    assert release["jobs"]["build"]["runs-on"] != rebuild["runs-on"]
    assert rebuild["permissions"] == {}
    assert {"publish", "github-release"} <= _upstream(release, "rebuild")
    assert "mirror" not in _upstream(release, "rebuild")
    assert "continue-on-error" not in rebuild
    assert not any(_publishes(step) for step in rebuild["steps"])
    assert _python_of(release, "rebuild") == _python_of(release, "build")


def test_the_rebuild_compares_a_rehearsal_with_its_run_and_a_release_with_pypi() -> (
    None
):
    steps = _load("release.yml")["jobs"]["rebuild"]["steps"]
    rehearsal = "env.REHEARSAL == 'true'"
    release = "env.REHEARSAL != 'true'"
    comparisons = {
        step.get("if"): step["run"]
        for step in steps
        if "scripts/build_release.py" in step.get("run", "")
    }
    assert set(comparisons) == {rehearsal, release}
    assert "--check-pypi" in comparisons[release]
    assert _CHECKSUM_FILE.search(comparisons[rehearsal])
    fetched = [
        step
        for step in steps
        if step.get("uses", "").startswith("actions/download-artifact@")
    ]
    assert [(step.get("if"), step["with"]["name"]) for step in fetched] == [
        (rehearsal, "release-extras")
    ]
    clone = next(step["run"] for step in steps if "git clone" in step.get("run", ""))
    assert '--branch "$TAG"' in clone
    assert '"$GITHUB_SHA"' in clone
    assert clone.count("autocrlf") == 2, "each way of fetching sets core.autocrlf"


def test_the_rebuild_follows_the_recipe_security_md_gives() -> None:
    """What the page tells anyone to run is what the release runs on itself."""
    recipe = _bash_blocks(_security_section("Rebuilding a release"))
    release = _load("release.yml")
    job = _job_runs(release, "rebuild")
    for fragment in (
        "--depth 1 --branch",
        "--config core.autocrlf=false",
        "-m venv",
        "-m pip install -r",
        "requirements-release.txt",
        "scripts/build_release.py --outdir",
        "--check-pypi",
    ):
        assert fragment in recipe, f"SECURITY.md no longer says {fragment!r}"
        assert fragment in job, f"the rebuild job no longer runs {fragment!r}"
    assert f"python{_python_of(release, 'build')} -m venv" in recipe


def test_every_pull_request_builds_the_release_twice_and_on_macos() -> None:
    """What the release builds, built on a pull request the same way.

    A bump of ``setuptools`` or ``build`` that breaks the build or lets the
    machine into the files, and a new file setuptools packs without
    ``eol=lf``, fail on the pull request rather than in a rehearsal or in
    the release; the rebuild on macOS, held to the Linux build's checksum
    file, shows a difference between the two systems before anything is
    published.
    """
    ci = _load("python-app.yml")
    triggers = ci.get("on", ci.get(True))
    assert "pull_request" in triggers
    linux, macos = ci["jobs"]["release-build"], ci["jobs"]["release-rebuild-macos"]
    release = _load("release.yml")
    assert linux["runs-on"] == release["jobs"]["build"]["runs-on"]
    assert macos["runs-on"] == release["jobs"]["rebuild"]["runs-on"]
    for job in ("release-build", "release-rebuild-macos"):
        settings = ci["jobs"][job]
        assert "if" not in settings, f"{job} does not run on every pull request"
        assert "continue-on-error" not in settings
        assert settings["permissions"] == {"contents": "read"}
        assert _python_of(ci, job) == _python_of(release, "build")
    assert "release-build" in _upstream(ci, "release-rebuild-macos")

    runs = [step.get("run", "") for step in linux["steps"]]
    builds = [run for run in runs if "scripts/build_release.py" in run]
    assert len(builds) == 2, builds
    assert "--check" not in builds[0]
    assert re.search(
        r'--check "\$RUNNER_TEMP/\S*phonometry-\$VERSION\.sha256"', builds[1]
    )
    written = "\n".join(run for run in runs if "sha256sum" in run)
    assert re.search(r'> "\$RUNNER_TEMP/\S*phonometry-\$VERSION\.sha256"', written), (
        "the checksum file is written in the checkout, which the build refuses"
    )
    assert "scripts/check_release_artifacts.py dist --version" in "\n".join(runs)
    uploaded = [
        step["with"]
        for step in linux["steps"]
        if step.get("uses", "").startswith("actions/upload-artifact@")
    ]
    downloaded = [
        step["with"]
        for step in macos["steps"]
        if step.get("uses", "").startswith("actions/download-artifact@")
    ]
    assert len(uploaded) == len(downloaded) == 1
    assert uploaded[0]["name"] == downloaded[0]["name"]
    assert uploaded[0]["path"].startswith("${{ runner.temp }}")
    assert downloaded[0]["path"].startswith("${{ runner.temp }}")
    rebuilt = [
        step["run"]
        for step in macos["steps"]
        if "scripts/build_release.py" in step.get("run", "")
    ]
    assert len(rebuilt) == 1
    assert re.search(
        r'--check "\$RUNNER_TEMP/\S*phonometry-\$VERSION\.sha256"',
        re.sub(r"\\\n\s*", "", rebuilt[0]),
    )


def test_every_pull_request_runs_the_release_verifier_on_the_newest_release() -> None:
    """The verifier a release checks its wheel with runs on every pull request.

    Dependabot moved ``sigstore-models`` to 0.0.7 in
    ``requirements-attestations.txt`` while ``sigstore`` 4.5.1 requires 0.0.6
    exactly: every job of Python CI passed, since none of them installed the
    file, and the release would have been the first run to fail to install
    its verifier. The job that builds the release on every pull request now
    installs the file on the Python and the system the release verifies with,
    and verifies the newest release already on PyPI.
    """
    confirm = _load("release.yml")["jobs"]["confirm"]
    (released,) = [
        step
        for step in confirm["steps"]
        if "pypi_attestations verify pypi" in step.get("run", "")
    ]
    system = re.search(r"matrix\.os == '([^']+)'", released["if"])
    python = re.search(r"matrix\.python-version == '([^']+)'", released["if"])
    assert system, released["if"]
    assert python, released["if"]

    build = _load("python-app.yml")["jobs"]["release-build"]
    assert build["runs-on"] == system[1]
    (setup,) = [step for step in build["steps"] if step.get("id") == "verifier-python"]
    assert setup["uses"].startswith("actions/setup-python@")
    assert setup["with"] == {"python-version": python[1], "update-environment": False}
    (rehearsal,) = [
        step
        for step in build["steps"]
        if "pypi_attestations verify pypi" in step.get("run", "")
    ]
    assert "if" not in setup
    assert "if" not in rehearsal
    assert rehearsal["env"] == {
        "VERIFIER_PYTHON": "${{ steps.verifier-python.outputs.python-path }}"
    }
    run = re.sub(r"\\\n\s*", " ", rehearsal["run"])
    assert '"$VERIFIER_PYTHON" -m venv' in run
    assert "-m pip install --no-cache-dir -r requirements-attestations.txt" in run
    assert "-m pip check" in run
    assert "https://pypi.org/pypi/phonometry/json" in run
    repository = re.search(
        r"--repository (\S+)", re.sub(r"\\\n\s*", " ", released["run"])
    )
    assert repository
    assert f"--repository {repository[1]}" in run
    assert '"pypi:phonometry-$PUBLISHED-py3-none-any.whl"' in run


_NOT_SERVED = "Could not find the artifact 'phonometry-9.9.9-py3-none-any.whl' on PyPI"
_NO_PROVENANCE = 'Provenance for file "phonometry-9.9.9-py3-none-any.whl" was not found'
_NO_ANSWER = "Error trying to get information for 'phonometry-9.9.9-py3-none-any.whl'"
_CUT_OFF = "Error downloading file: the connection was closed"


@pytest.mark.parametrize(
    ("answers", "calls", "code", "said"),
    [
        (["ok"], 1, 0, None),
        ([_NOT_SERVED, _NO_PROVENANCE, "ok"], 3, 0, None),
        ([_NO_ANSWER, _CUT_OFF, "ok"], 3, 0, None),
        (["Verification failed for phonometry"], 1, 1, "does not verify"),
        ([_NOT_SERVED, "Verification failed for phonometry"], 2, 1, "does not verify"),
        ([_NOT_SERVED] * 10, 10, 1, "after ten attempts"),
    ],
)
@pytest.mark.skipif(sys.platform != "linux", reason="the step runs in bash on Linux")
def test_the_attestation_check_waits_for_pypi_and_for_nothing_else(
    tmp_path: pathlib.Path, answers: list[str], calls: int, code: int, said: str | None
) -> None:
    """The step asks again while PyPI does not serve the file, and only then.

    The check of 4.2.0 ran 31 s after the upload, before the index listed the
    wheel, and turned a good release red.
    """
    (step,) = [
        step
        for step in _load("release.yml")["jobs"]["confirm"]["steps"]
        if "pypi_attestations verify pypi" in step.get("run", "")
    ]
    fakes = tmp_path / "bin"
    fakes.mkdir()
    (tmp_path / "answers").write_text("\n".join(answers) + "\n", encoding="utf-8")
    (tmp_path / "calls").write_text("", encoding="utf-8")
    python = f"""#!/bin/bash
[ "$2" = pip ] && exit 0
echo call >> "{tmp_path}/calls"
answer=$(sed -n "$(wc -l < "{tmp_path}/calls")p" "{tmp_path}/answers")
[ "$answer" = ok ] && exit 0
echo "$answer" >&2
exit 1
"""
    for name, text in (("python", python), ("sleep", "#!/bin/bash\n")):
        (fakes / name).write_text(text, encoding="utf-8")
        (fakes / name).chmod(0o755)
    done = subprocess.run(
        ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", step["run"]],
        env={
            **step["env"],
            "PATH": f"{fakes}:/usr/bin:/bin",
            "VERSION": "9.9.9",
            "RUNNER_TEMP": str(tmp_path),
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert done.returncode == code, done.stdout + done.stderr
    assert (tmp_path / "calls").read_text(encoding="utf-8").count("call") == calls
    errors = [line for line in done.stdout.splitlines() if line.startswith("::error::")]
    assert len(errors) == (said is not None)
    if said is not None:
        assert said in errors[0]
