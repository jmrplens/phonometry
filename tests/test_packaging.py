#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Packaging guarantees: PEP 561 typing marker shipped with the package, and
the generated PyPI long description in sync with the GitHub README.

The long description also has a property the README does not: PyPI freezes it
at upload and never lets it be edited again, so a link it carries to ``main``
goes stale the first time the tree moves under it. The description published
with 3.3.0 was measured with 34 of its 38 repository links dead, all of them
guides that had since been filed into subdirectories. The generator pins those
links to the release tag instead, and the tests below hold that pin: no ``main``
ref may reach the page, every ref must be the tag of the version in ``VERSION``,
and every path behind one must exist in this checkout, which is the tree the tag
will be cut from, and be tracked, because a tag carries a commit and a commit
carries only what git has been told about. Existing is the weaker half of that
pair: a generated artefact that is present and never added passes it and is
absent from the release all the same, which is the failure reported in #735 for
the brand images and the conformance badge.

Those three hold the page PyPI serves, not the copy committed here. Between
releases ``VERSION`` still names the last release, so the committed copy pins
to a tag that already exists and whose tree predates the README it was
generated from: 86 of its 95 paths are absent from ``v3.3.0``. That state
cannot be gated without giving up the property that matters, so the page says
so in its own header and a test below holds the sentence there.

The last test guards the other thing the install prose quoted from outside
this repository: the NumPy ceiling numba declares. The pages said numba
declares ``numpy<2.5``, so ``phonometry[full]`` "resolves NumPy below 2.5
while a plain install gets the newest release", and advised installing
``phonometry[plot,report]`` to keep NumPy current. numba 0.67.0 declares
``numpy<2.6``, NumPy is at 2.5.2, and ``pip install --dry-run
phonometry[full]`` resolves numba 0.67.0 with NumPy 2.5.2, so the ceiling,
the consequence and the workaround were all wrong at once. The number came
from another project's metadata, which nothing here regenerates and nothing
here can gate, so the prose keeps the mechanism and drops the number.

Next to it, the pages that say what pip builds from source where PyPI has no
wheel are held to name each tool such a build runs from ``PATH``. The Jupyter
page named Rust for pywinpty, whose build also runs ``nuget.exe`` and panics
without it, and the Docker page named LLVM for llvmlite, whose build runs
``cmake`` and then ``make``. Neither said that on ``linux/arm/v5``, which no
manylinux wheel serves, NumPy's build backend asks for ninja and patchelf and
pyzmq's for cmake, which pip then builds from source with ``make`` and
autoreconf. A reader who installed what the pages listed reached a build that
stopped.
"""

import pathlib
import re
import sys
import tomllib

import child_process
import pytest

import phonometry

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SCRIPTS = str(_ROOT / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import generate_pypi_readme

#: A URL into this repository on the PyPI page, whatever ref it names. Group
#: ``ref`` is the branch or tag, group ``path`` the repo-relative path, with
#: any anchor or query left off.
_REPO_URL = re.compile(
    r"https://(?:github\.com/jmrplens/phonometry/blob"
    r"|raw\.githubusercontent\.com/jmrplens/phonometry)"
    r"/(?P<ref>[^/]+)/(?P<path>[^)\"'\s#?]+)"
)

#: A page of the documentation site, as a link of the README names it.
_SITE_URL = re.compile(r"https://phonometry\.dev/(?P<route>[\w./-]*)")

#: Where the pages of the site are written, one file or one index per route.
_SITE_PAGES = _ROOT / "site" / "src" / "content" / "docs"

#: Every authored copy of the ``[full]`` NumPy caveat, in both languages, plus
#: the generator that writes it into the llms artifacts. README_PYPI.md,
#: llms.txt, the GitHub edition under docs/ and the shards and llms-full.txt
#: the site build writes are derived from these, so holding the sources holds
#: every copy.
_INSTALL_CAVEAT_PAGES = (
    "README.md",
    "site/src/content/docs/start/getting-started.mdx",
    "site/src/content/docs/es/start/getting-started.mdx",
    "scripts/generate_llms.py",
)

#: The opening of that caveat in each language, so the test cannot pass by the
#: paragraph having been deleted.
_CAVEAT_OPENINGS = ("One caveat about `[full]`", "Un matiz sobre `[full]`")

#: A NumPy version bound stated in prose: a requirement specifier, or the same
#: thing spelled out in English or Spanish.
_NUMPY_BOUND = re.compile(
    r"numpy\s*(?:[<>]=?|[=!~]=)\s*\d"
    r"|numpy\s+(?:below|under|above|over|por debajo de|por encima de)\s+\d",
    re.IGNORECASE,
)

#: What a build from source needs on ``PATH`` and pip does not install, for
#: each thing a paragraph of the Environments pages names: a package pip
#: builds where PyPI has no wheel for it, or a platform where pip builds the
#: build tools too. pywinpty's build.rs (3.1.2, and winpty-rs 1.0.8 under it)
#: runs ``nuget.exe`` to fetch the ConPTY binaries its sdist leaves out and
#: panics without it. llvmlite's ffi/build.py (0.50.0, whose sdist declares no
#: build requirement) refuses to start without ``cmake`` and has it write Unix
#: Makefiles, which ``make`` runs. ``linux/arm/v5`` is soft-float, so pip
#: takes no manylinux wheel there: meson-python, which builds NumPy, SciPy and
#: matplotlib, asks for ninja and patchelf when they are not on ``PATH``, and
#: scikit-build-core, which builds pyzmq for JupyterLab, asks for cmake and
#: ninja, and pip builds each of those from its sdist with ``make`` and
#: autoreconf unless the system's own are on ``PATH``. The Docker page installs
#: no pyzmq, so it names no cmake there. No version is held here: a release
#: number belongs to those projects, and the tool a build runs is what the
#: reader has to install.
_SOURCE_BUILD_TOOLS = {
    ("jupyter", "pywinpty"): ("Rust", "`nuget.exe`"),
    ("jupyter", "`linux/arm/v5`"): ("ninja", "patchelf", "cmake"),
    ("docker", "llvmlite"): ("LLVM", "`cmake`", "`make`"),
    ("docker", "`linux/arm/v5`"): ("ninja", "patchelf"),
}

#: The two copies of each Environments page written by hand: the site page in
#: English and in Spanish. The GitHub edition under docs/, llms-full.txt and
#: site/public/llms/ are written from the English page, so holding these holds
#: them.
_ENVIRONMENT_PAGE_COPIES = (
    "site/src/content/docs/start/environments/{}.md",
    "site/src/content/docs/es/start/environments/{}.md",
)

#: Every page that says what one of those builds takes, with what it says it
#: of and the tools that build runs.
_SOURCE_BUILD_PAGES = tuple(
    (copy.format(page), subject, tools)
    for (page, subject), tools in _SOURCE_BUILD_TOOLS.items()
    for copy in _ENVIRONMENT_PAGE_COPIES
)


def _committed_pypi_readme() -> str:
    return (_ROOT / "README_PYPI.md").read_text(encoding="utf-8")


def test_py_typed_marker_is_shipped() -> None:
    pkg_dir = pathlib.Path(phonometry.__file__).parent
    assert (pkg_dir / "py.typed").exists(), "PEP 561 marker missing from package"


def test_pyproject_readme_is_the_generated_pypi_variant() -> None:
    with (_ROOT / "pyproject.toml").open("rb") as handle:
        pyproject = tomllib.load(handle)
    assert pyproject["project"]["readme"] == "README_PYPI.md"


def test_pypi_readme_matches_generator() -> None:
    """README_PYPI.md is exactly what the generator derives from README.md.

    The generator now reads ``VERSION`` too, so this is also the gate that
    makes a version bump regenerate the page: bump without regenerating and
    every pinned link still names the previous tag, and this fails.
    """
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    tag = f"v{generate_pypi_readme.version()}"
    assets = generate_pypi_readme.assets_commit()
    assert _committed_pypi_readme() == generate_pypi_readme.pypi_readme(
        readme, tag, assets
    ), "README_PYPI.md is stale; regenerate it with `make pypi-readme`"


def test_pypi_readme_has_no_stripped_markup() -> None:
    """PyPI's renderer drops <picture>/<source>; none may reach the page."""
    committed = _committed_pypi_readme()
    assert "<picture>" not in committed
    assert "<source" not in committed
    assert ".gif" not in committed, "animated GIFs stay out of the PyPI page"


def test_pypi_readme_pins_every_repository_link_to_the_release_tag() -> None:
    """No link on the frozen page may resolve against a moving branch.

    A ``blob/main`` URL is right on the day of upload and wrong forever after,
    because the description cannot be re-edited while ``main`` can. Every one
    of them has to name the tag of the version being published.
    """
    tag = f"v{generate_pypi_readme.version()}"
    refs = {match["ref"] for match in _REPO_URL.finditer(_committed_pypi_readme())}
    assert refs, "no repository links found; the pattern stopped matching"
    assert refs == {tag}, (
        f"README_PYPI.md resolves repository links against {sorted(refs - {tag})}; "
        f"a published description is frozen, so every one must name {tag}"
    )


def test_pinned_pypi_links_resolve_in_this_checkout() -> None:
    """Every pinned path exists in the tree the tag will be cut from.

    This is the release-time guarantee and nothing wider. At the release commit
    the tag does not exist yet, so checking the working tree verifies what the
    tag will point at without waiting for the workflow to create it; for the
    rest of the cycle the tag does exist, and this says nothing about it, since
    the tree it names is the *previous* release and is not what the next page
    will be published from. Resolving these paths against the pinned tag would
    therefore fail on ``main`` almost always while telling us nothing about the
    page being published.
    """
    dangling = sorted(
        match["path"]
        for match in _REPO_URL.finditer(_committed_pypi_readme())
        if not (_ROOT / match["path"]).exists()
    )
    assert not dangling, (
        "README_PYPI.md links to paths that are not in this checkout, so they "
        f"will not be in the release tag either: {dangling}"
    )


def _site_page_exists(route: str, pages: pathlib.Path = _SITE_PAGES) -> bool:
    """Whether a page of the site is written at ``route``, with its slash.

    :param route: The path of the address after the host, empty for the home.
    :param pages: The folder the pages are written in.
    :return: ``True`` when the route is the one the site serves a page at.
    """
    if route and not route.endswith("/"):
        return False
    stem = route.rstrip("/")
    names = [f"{stem}/index" if stem else "index", *([stem] if stem else [])]
    return any(
        (pages / f"{name}{suffix}").is_file()
        for name in names
        for suffix in (".md", ".mdx")
    )


def test_readme_links_to_the_site_open_a_page_of_it() -> None:
    """Every phonometry.dev address the README links is a page of the site.

    The README links the site's sections beside the repository's files, and
    PyPI freezes the copy a release uploads: a section moved or misspelled
    would answer 404, or a redirect when only its closing slash is missing,
    from a page nobody can edit again.
    """
    text = (_ROOT / "README.md").read_text(encoding="utf-8")
    routes = [match["route"] for match in _SITE_URL.finditer(text)]
    assert routes, "README.md no longer links to phonometry.dev"
    dangling = sorted({route for route in routes if not _site_page_exists(route)})
    assert not dangling, (
        "README.md links to addresses of phonometry.dev at which the site has "
        f"no page: {dangling}"
    )


@pytest.mark.parametrize(
    "route", ["signals/filter/", "signals/filters", "signals/filters.md"]
)
def test_a_site_address_without_a_page_is_told_apart(route: str) -> None:
    """A misspelled section, a missing slash and a file name are no page."""
    assert _site_page_exists("signals/filters/")
    assert not _site_page_exists(route)


def _tracked(paths: list[str], root: pathlib.Path = _ROOT) -> set[str]:
    """The subset of *paths* git has under version control, inside *root*.

    One call for the whole list: ``git ls-files`` echoes back only what it
    tracks, so what it leaves out is the answer. It reads the index, which
    is what the next commit will carry, and the release commit is made and
    tagged in one step, so the index and that commit are the same thing
    where this runs. *root* is a parameter so the predicate can be asked
    about a repository built for the purpose.
    """
    # Fixed argv, paths from our own page
    listed = child_process.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", *paths],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=120,
    ).stdout
    return set(listed.split("\0")) - {""}


def _git(root: pathlib.Path, *args: str) -> None:
    """Run one git command in *root*, for building a fixture repository."""
    # Fixed argv, arguments from this file
    child_process.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=120,
    )


def test_tracked_reports_a_file_that_is_there_and_untracked(
    tmp_path: pathlib.Path,
) -> None:
    """The predicate answers both ways, or it proves nothing.

    The failure this guards against is not a missing file, it is a file that
    is *there* and absent from the commit anyway, so that is what it is
    asked about: a repository with one committed page and one generated
    artefact beside it that nobody added. `exists()` cannot tell them apart
    and this must.
    """
    _git(tmp_path, "init", "--quiet")
    _git(tmp_path, "config", "user.email", "packaging@example.invalid")
    _git(tmp_path, "config", "user.name", "packaging test")
    (tmp_path / "README.md").write_text("committed\n", encoding="utf-8")
    _git(tmp_path, "add", "README.md")
    _git(tmp_path, "commit", "--quiet", "-m", "initial")
    (tmp_path / "generated.svg").write_text("<svg/>\n", encoding="utf-8")
    assert (tmp_path / "generated.svg").exists()
    assert _tracked(["README.md", "generated.svg"], tmp_path) == {"README.md"}
    assert _tracked(["never-written.svg"], tmp_path) == set()


@pytest.mark.git_checkout
def test_pinned_pypi_links_are_tracked_by_git() -> None:
    """Existing in the tree is not enough: the tag carries only what is tracked.

    A tag points at a commit, and a commit holds tracked files. A path that
    is present but ignored or simply never added satisfies the test above
    and is still absent from the release, which is the shape of the report
    in #735: a URL that answers on a working tree and 404s on the tag. Every
    generated artefact this page names (the conformance badge, the brand
    images, the animation posters) is committed today, and this is what says
    so at the release commit rather than after the upload.
    """
    paths = sorted(
        {match["path"] for match in _REPO_URL.finditer(_committed_pypi_readme())}
    )
    assert paths, "no repository links found; the pattern stopped matching"
    untracked = sorted(set(paths) - _tracked(paths))
    assert not untracked, (
        "README_PYPI.md links to paths git does not track, so the release tag "
        f"will not carry them however present they look here: {untracked}"
    )


def test_pypi_readme_header_warns_that_its_links_are_dead_on_main() -> None:
    """The committed page tells its reader the pinned links do not resolve.

    The pin is right on the page PyPI serves and wrong in the repository for
    the whole stretch between releases: ``VERSION`` still names the last
    release, so the tag exists and its tree predates the README the page was
    generated from. Resolving the committed page against ``git ls-tree -r
    v3.3.0`` puts 86 of its 95 paths outside that tree, the banner at the top
    of the page included, and the checks above cannot see it because they ask
    about the tree the *next* tag is cut from. So the page carries the warning
    itself, and this holds it there.
    """
    header = _committed_pypi_readme().split("-->", 1)[0]
    assert "do not resolve from main" in header, (
        "README_PYPI.md must warn that its links are pinned to the release tag "
        "and not to main, or a reader follows one from the repository and gets "
        "a 404"
    )


def test_release_procedure_regenerates_the_pypi_page() -> None:
    """The documented release steps include the regeneration a bump needs.

    ``VERSION`` is an input to this page now, so a release PR that bumps it and
    stops there leaves every pinned link naming the previous tag. Nothing
    closes that gap on its own: no workflow calls the generator, the pre-commit
    hook rewrites only ``docs/CONFORMANCE.md``, and the pull request template
    asks for ``make pypi-readme`` "after editing README.md", which a
    version-only bump does not do. It fails safe, because the two tests above
    turn the release PR red, but the checklist a maintainer follows has to name
    the step rather than leave it to be discovered from a failure.
    """
    contributing = (_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    releasing = contributing.split("## 📦 Releasing", 1)[-1].split("\n## ", 1)[0]
    assert "make pypi-readme" in releasing, (
        "CONTRIBUTING.md's release procedure must ask for `make pypi-readme`; "
        "bumping VERSION without it pins the published page to the previous tag"
    )


def test_the_full_extra_caveat_quotes_no_numpy_version() -> None:
    """The install caveat states the mechanism, never a version number.

    Any number here is a copy of numba's declared NumPy ceiling. This
    repository does not own it, does not regenerate it and has no gate that
    could notice it moving, so it goes stale silently and takes the advice
    around it with it: the ceiling numba declared moved to ``<2.6``, and the
    pages went on telling readers to give up numba to keep NumPy current when
    ``[full]`` was already resolving the newest NumPy there is.
    """
    for name in _INSTALL_CAVEAT_PAGES:
        text = (_ROOT / name).read_text(encoding="utf-8")
        assert any(opening in text for opening in _CAVEAT_OPENINGS), (
            f"{name} no longer carries the `[full]` caveat; the copies written "
            "by hand must stay in step"
        )
        quoted = _NUMPY_BOUND.search(text)
        assert quoted is None, (
            f"{name} quotes a NumPy bound ({quoted.group(0)!r}) that belongs to "
            "another project's metadata; nothing here regenerates it, so state "
            "the mechanism instead of the number"
        )


@pytest.mark.parametrize(
    ("name", "subject", "tools"),
    _SOURCE_BUILD_PAGES,
    ids=[f"{name}:{subject.strip('`')}" for name, subject, _ in _SOURCE_BUILD_PAGES],
)
def test_a_build_from_source_names_every_tool_it_runs(
    name: str, subject: str, tools: tuple[str, ...]
) -> None:
    """A page that says pip builds a package names each tool that build runs.

    A build that does not find a tool on ``PATH`` stops there, whatever
    compilers are installed, so a list of what the build takes that leaves
    one out sends the reader into a failed build. The Jupyter page named Rust
    alone for pywinpty and the Docker page LLVM alone for llvmlite, and
    neither said that on ``linux/arm/v5`` NumPy's build backend asks for
    ninja and patchelf and pyzmq's for cmake, which pip then builds with
    ``make`` and autoreconf.
    """
    text = (_ROOT / name).read_text(encoding="utf-8")
    paragraphs = [" ".join(block.split()) for block in text.split("\n\n")]
    naming = [paragraph for paragraph in paragraphs if subject in paragraph]
    assert naming, f"{name} no longer says what the builds of {subject} take"
    missing = [
        tool for tool in tools if not any(tool in paragraph for paragraph in naming)
    ]
    assert missing == [], (
        f"{name} says pip builds from source for {subject} without naming "
        f"{', '.join(missing)}, which that build runs from PATH"
    )


def test_pinning_leaves_unrelated_urls_alone() -> None:
    """Only the ref moves: other hosts, other refs and the path are untouched."""
    text = (
        "[guide](https://github.com/jmrplens/phonometry/blob/main/docs/main/x.md) "
        "[dir](https://github.com/jmrplens/phonometry/tree/main/docs/) "
        "![img](https://raw.githubusercontent.com/jmrplens/phonometry/main/a.svg) "
        "[ci](https://github.com/jmrplens/phonometry/actions/workflows/main.yml) "
        "[badge](https://img.shields.io/pypi/v/phonometry?logo=main) "
        "[tagged](https://github.com/jmrplens/phonometry/blob/v1.0.0/LICENSE)"
    )
    assert generate_pypi_readme.pin_to_tag(text, "v9.9.9", "0" * 40) == (
        "[guide](https://github.com/jmrplens/phonometry/blob/v9.9.9/docs/main/x.md) "
        "[dir](https://github.com/jmrplens/phonometry/tree/v9.9.9/docs/) "
        "![img](https://raw.githubusercontent.com/jmrplens/phonometry/v9.9.9/a.svg) "
        "[ci](https://github.com/jmrplens/phonometry/actions/workflows/main.yml) "
        "[badge](https://img.shields.io/pypi/v/phonometry?logo=main) "
        "[tagged](https://github.com/jmrplens/phonometry/blob/v1.0.0/LICENSE)"
    )


def test_pinning_leaves_other_repositories_alone() -> None:
    """A third party's ``main`` link is theirs, and our tag does not exist there.

    Rewriting it would invent a ref in somebody else's repository and publish
    a 404, which is the exact failure the pinning exists to prevent in ours.
    """
    text = (
        "[toolbox](https://github.com/Universite-Gustave-Eiffel/acoustic-toolbox"
        "/blob/main/README.md) "
        "[numpy](https://github.com/numpy/numpy/tree/main/doc/) "
        "![logo](https://raw.githubusercontent.com/scipy/scipy/main/doc/logo.svg) "
        "[ours](https://github.com/jmrplens/phonometry/blob/main/LICENSE)"
    )
    pinned = generate_pypi_readme.pin_to_tag(text, "v9.9.9", "0" * 40)
    assert "acoustic-toolbox/blob/main/README.md" in pinned
    assert "numpy/numpy/tree/main/doc/" in pinned
    assert "scipy/scipy/main/doc/logo.svg" in pinned
    assert "jmrplens/phonometry/blob/v9.9.9/LICENSE" in pinned


def test_the_posters_pin_to_the_assets_commit_and_not_to_the_tag() -> None:
    """The assets repository has no release tags; its lock commit is the pin.

    A poster pinned to our tag would 404 over there. Pinned to the commit
    ``assets.lock`` records it names exactly the file the release's clips
    were rendered into, and that commit never moves.
    """
    text = (
        "![poster](https://raw.githubusercontent.com/jmrplens/phonometry-assets"
        "/main/images/anim_x_poster.webp) "
        "![fig](https://raw.githubusercontent.com/jmrplens/phonometry/main/a.svg)"
    )
    pinned = generate_pypi_readme.pin_to_tag(text, "v9.9.9", "abc123")
    assert "phonometry-assets/abc123/images/anim_x_poster.webp" in pinned
    assert "phonometry-assets/v9.9.9" not in pinned
    assert "jmrplens/phonometry/v9.9.9/a.svg" in pinned


# ==========================================================================
# The release workflow's two version regexes
# ==========================================================================
#: Every version the release workflow has to decide about, with what it must
#: decide: whether the VERSION file is valid at all, and whether the GitHub
#: Release it creates is a pre-release. The forms with a separator are here
#: because they are the trap: ``4.0.0-rc1`` and ``04.00.00`` both read like a
#: version, and the build back end normalises both, so the artefact check two
#: steps later would look for a wheel that does not exist. A developmental
#: release of a post-release is here because PEP 440 counts it as a
#: pre-release and the marker does not sit where the others do.
_RELEASE_VERSIONS = (
    ("3.3.0", True, False),
    ("4.0.0", True, False),
    ("4.0.0rc1", True, True),
    ("4.0.0a1", True, True),
    ("4.0.0b2", True, True),
    ("4.0.0.dev3", True, True),
    ("4.0.0.post1", True, False),
    ("4.0.0.post1.dev1", True, True),
    ("4.0.0-rc1", False, False),
    ("4.0.0_rc1", False, False),
    ("4.0", False, False),
    ("v4.0.0", False, False),
    ("4.0.0rc", False, False),
    ("04.00.00", False, False),
    ("4.0.0rc01", False, False),
)


def _release_workflow_patterns() -> tuple[str, str]:
    """The valid-version and the pre-release regex, read off the workflow."""
    text = (_ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    found = re.findall(r"grep -Eq '([^']+)'", text)
    assert len(found) == 2, f"expected two version regexes, found {len(found)}"
    return found[0], found[1]


@pytest.mark.parametrize(("version", "valid", "pre"), _RELEASE_VERSIONS)
def test_release_workflow_accepts_exactly_the_pep440_normal_form(
    version: str, *, valid: bool, pre: bool
) -> None:
    """A release candidate has to reach PyPI, and a mis-typed one must not.

    ``prerelease: false`` used to be a literal and the guard rejected any
    version whose suffix carried no separator, so ``4.0.0rc1`` could not be
    released at all and ``4.0.0-rc1`` would have gone out marked as the
    latest stable release.
    """
    del pre
    accepted, _ = _release_workflow_patterns()
    assert bool(re.search(accepted, version)) is valid


@pytest.mark.parametrize(("version", "valid", "pre"), _RELEASE_VERSIONS)
def test_release_workflow_marks_a_candidate_as_a_pre_release(
    version: str, *, valid: bool, pre: bool
) -> None:
    """The flag is read off the version, never set by hand."""
    if not valid:
        pytest.skip("not a version the workflow would release at all")
    _, prerelease = _release_workflow_patterns()
    assert bool(re.search(prerelease, version)) is pre


def _package_data_patterns() -> tuple[str, ...]:
    """The globs ``pyproject.toml`` ships alongside the modules."""
    with (_ROOT / "pyproject.toml").open("rb") as handle:
        pyproject = tomllib.load(handle)
    return tuple(pyproject["tool"]["setuptools"]["package-data"]["phonometry"])


def test_every_packaged_data_file_is_declared() -> None:
    """A data file the wheel leaves behind is a catalogue that is empty on install.

    Nothing in the suite would notice: the tests import from ``src``, where the
    file is always there. The failure only appears in an installed package, and
    only when someone reads the table.
    """
    package = _ROOT / "src" / "phonometry"
    patterns = _package_data_patterns()
    undeclared = sorted(
        path.relative_to(package).as_posix()
        for path in package.rglob("*")
        if path.is_file()
        and "data" in path.relative_to(package).parts
        and not any(path.relative_to(package).match(pattern) for pattern in patterns)
    )
    assert undeclared == []
