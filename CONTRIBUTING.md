# Contributing to phonometry

Thank you for your interest in contributing to phonometry! We welcome contributions from the community to help improve this project.

## 💬 Where to Ask

Not every contribution starts with code. [Discussions](https://github.com/jmrplens/phonometry/discussions)
is the right place for anything that is not yet a defect or a pull request:

| You want to | Go to |
|---|---|
| Ask how to compute or measure something with the library | [Q&A](https://github.com/jmrplens/phonometry/discussions/categories/q-a) |
| Ask whether a clause or edition is implemented, report a value that disagrees with the standard or with a reference implementation, or flag a defect in a published standard | [Standards & conformance](https://github.com/jmrplens/phonometry/discussions/categories/standards-conformance) |
| Propose a standard, method or feature | [Ideas](https://github.com/jmrplens/phonometry/discussions/categories/ideas) |
| Give feedback on the guides, figures or animations | [Documentation & learning](https://github.com/jmrplens/phonometry/discussions/categories/documentation-learning) |
| Share a measurement, study or tool you built | [Show and tell](https://github.com/jmrplens/phonometry/discussions/categories/show-and-tell) |
| Report a reproducible failure with no standard in play, or work on an agreed change | [Issues](https://github.com/jmrplens/phonometry/issues) |
| Report a suspected security vulnerability | Privately, following the [security policy](SECURITY.md) |

A discrepancy against a standard or a reference implementation belongs in
Standards & conformance even when it reproduces every time, because settling it
means reading the clause first. Issues is for crashes, results that contradict
the library's own documentation, and broken installations.

The documentation is published in English and Spanish, and both languages are
welcome in Discussions.

Two conventions worth knowing before posting about a standard:

- Cite clauses, tables and equations by number rather than pasting substantial
  verbatim text. Standards are copyrighted.
- A proposal moves faster when it names reference data the implementation can be
  validated against. Methods here are implemented from the standard and checked
  against reference values, never from a textbook summary alone.

Participation is governed by our [Code of Conduct](CODE_OF_CONDUCT.md).

## 🛠️ Development Setup

To set up your development environment:

1. **Clone the repository:**
   ```bash
   git clone https://github.com/jmrplens/phonometry.git
   cd phonometry
   ```

   The documentation figures under `.github/images/` are in the tree and you
   will not need them to work on the code; a partial clone leaves them out
   (see [Cloning without the figures](#cloning-without-the-figures) below).

2. **Create a virtual environment:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows use: .venv\Scripts\activate
   ```

3. **Install dependencies and the package:**
   Install both production and development dependencies to run tests and
   linters, then phonometry itself in editable mode, as CI does.
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt
   pip install -e ".[full]"
   ```

4. **Install the site's dependencies:**
   `make llms` writes `llms.txt` from the site's own pages, and reads them
   with the site's Markdown parser, so it needs Node 24 and the site's
   packages as well as Python. pnpm comes from corepack, which ships with
   Node, at the version `site/package.json` pins.
   ```bash
   cd site
   corepack enable
   pnpm install --frozen-lockfile
   cd ..
   ```
   `make site-deps` runs the same and stops with a message when Node 24 or
   corepack is missing; `make install` runs it and the three lines above.

## ✅ Code Quality Standards

We enforce strict code quality standards. Before submitting a Pull Request, please ensure your code passes the following checks:

### 1. Type Checking (MyPy)
We use strict type checking. Ensure no errors are reported. Run it bare: the
paths it checks are `files` under `[tool.mypy]` in `pyproject.toml`, the same
list CI checks:
```bash
mypy
```

### 2. Linting & Formatting (Ruff)
We use `ruff` for fast linting and formatting.
```bash
ruff check .
ruff format --check .
```

The guard scripts CI runs in its three guard jobs run here as one target
each, with the same arguments and in the same order, and each target names
every guard that failed, by the id of its CI step:
```bash
make guards-prose     # the prose, the pages and the markdown (stdlib only)
make guards-source    # the source read as text (stdlib only)
make guards-package   # the guards that import the package
```

### 3. Testing (Pytest)
Run the full test suite to ensure no regressions. We aim for 100% code coverage.
```bash
pytest tests/
```
To check coverage locally:
```bash
pytest --cov=src/phonometry --cov-report=term-missing tests/
```
A warning filter in the pytest configuration names a builtin class, never
an imported one, or coverage misses every line that runs when the package
is imported ([T25](docs/contributing/tests.md#t25)).

A test still running after fifteen minutes ends the run
(`faulthandler_timeout` in `pyproject.toml`): pytest prints the stack of
every thread, the test's own frames among them. Under `-n` the controller
also names the test and fails it, and the run stops once the other workers
have run the tests already sent to them; the tests still queued do not run.
Without `-n` the process ends at the stacks, with no summary. pytest lifts
the limit when a test fails, and [`tests/hang_guard.py`](tests/hang_guard.py)
sets it again, so the teardown of a failed test has fifteen minutes from the
failure. `-o faulthandler_timeout=0` lifts the limit for a session that
needs longer.
A wait on another process or thread carries a bound of its own
([T24](docs/contributing/tests.md#t24)).

How a test is written, from where its expected values come from to how it
waits on an error or a warning, is in the [Tests](docs/contributing/tests.md)
page of the style guide. `make raises-blocks` runs
[`scripts/check_raises_blocks.py`](scripts/check_raises_blocks.py), which holds
an error or warning block to one call ([T7](docs/contributing/tests.md#t7)).

### 3a. Pinned versions and dependency floors

phonometry supports Python 3.12 and newer, and the test matrix runs 3.12,
3.13 and 3.14. Two sets of versions describe its dependencies, and they answer
different questions:

- **The pins** in `requirements*.txt` are what this repository develops, tests
  and draws its figures with. They are exact and stay at the latest releases:
  Dependabot proposes each upgrade and the suite decides. It does so with the
  `increase-if-necessary` strategy, which moves an exact pin and leaves a
  floor that already admits the new release where it is; the `increase`
  strategy would raise every floor to the newest release in the same pull
  request, and `tests/test_minimum_requirements.py` refuses it.
- **The floors** in `pyproject.toml`, under `[project.dependencies]` and
  `[project.optional-dependencies]`, are what a user may install. Each one is
  the oldest release the library's tests pass with, on each supported Python,
  measured with every other floor installed beside it, and the comment above
  them says what each one rests on. The `minimum-versions` CI job runs on
  every supported Python, installs exactly that Python's floors and runs the
  library's tests on them, so a floor that stops being true fails the pull
  request that made it so.

The rule: keep the pins at the latest releases, keep the floors measured, and
**never raise a floor without a failure measured at it**. When new code needs
a newer release, the `minimum-versions` job is what says so; raise that floor
to the oldest release that passes, and write the failure beside it. A floor
raised on a guess turns away every user whose environment would have worked.
A release above the floor that is broken while the ones around it work is
excluded beside the floor rather than raising the floor past it, and the
comment says why: `svglib>=0.9.1,!=1.4.0`, since 1.4.0 stops `.report()` at a
debugger prompt.

A floor can differ from one Python to the next. The oldest release of a
compiled dependency often has no wheel for a newer Python: NumPy 2.0.2,
SciPy 1.14.0, numba 0.60.0 and torch 2.3.0 have none for 3.13 or 3.14, where
a resolver held at them builds from source or finds nothing. Such a Python
gets a floor of its own, the oldest release that installs from a wheel there
and passes the tests there, written once per Python behind a marker:

```toml
"numpy>=2.0.2; python_version<'3.13'",
"numpy>=2.1.0; python_version=='3.13'",
"numpy>=2.3.2; python_version>='3.14'",
```

The markers of a distribution give every supported Python exactly one floor,
and the last of them stays open above, so a Python newer than the ones the
classifiers name still gets one. When a new Python joins the classifiers,
measure each floor there the same way, in a clean image of that Python with
no compiler, and split the last marker if it needs a newer one. Leave the
floors of the older Pythons as they are: a newer Python's wheel says nothing
about them. Nor does a newer Python take a lower floor than the one before
it, which `tests/test_minimum_requirements.py` refuses: the last marker
covers Pythons nobody has measured yet, and conda-forge's recipe
([conda-forge/phonometry-feedstock](https://github.com/conda-forge/phonometry-feedstock)),
which has one constraint for every Python, takes the floor of the oldest. reportlab
4.2.5 renders a fiche on 3.14, where the deprecated name it reads is gone,
and warns on 3.12 and 3.13, so `reportlab>=4.3.0` holds for all three.

The job reads the floors with
[`scripts/minimum_requirements.py`](scripts/minimum_requirements.py), which
prints those of the Python it runs on. It also refuses a requirement that is
anything but one `>=` floor, `!=` exclusions of releases above it and one
marker on `python_version` (`<`, `==` or `>=` a release), markers that leave
a supported Python with no floor or with two, and, with `--check`, an
environment where pip settled on anything else. To run it as the job does,
in a fresh environment of the Python whose floors you test:

```bash
python scripts/minimum_requirements.py > minimum-requirements.txt
pip install -r minimum-requirements.txt pytest pytest-xdist pypdf pypdfium2 pystoi pyyaml jsonschema
pip install --no-deps -e .
python scripts/minimum_requirements.py --check
NUMBA_DISABLE_JIT=0 pytest -n auto --without-pinned-stack --without-whole-tree
```

The figure, diagram and badge tooling is tied to the pinned stack its
committed artefacts are drawn with, so `--without-pinned-stack` leaves every
test module marked `pinned_stack` out of the run before importing it: some of
them import names the floor matplotlib does not have, and a module that fails
on import is an error whatever mark it carries. Which modules carry the mark is
[T18](docs/contributing/tests.md#t18).

`--without-whole-tree` leaves out the tests that read the repository whole,
the guards, censuses and generators run over the package, the scripts, the
documentation, the site and the committed figures: what they judge is the
repository's own text, which no dependency floor changes, and the Linux legs
of the test matrix run them. The numba job leaves them out for the same
reason, and so do the macOS legs and two of the three Windows ones: the text
is the same on every system, and the Windows leg on 3.13 runs them for the
faults of paths and encodings only Windows shows. Which tests carry the
`whole_tree` mark, and how the suite holds a new one to it, is
[T26](docs/contributing/tests.md#t26).

The NumPy floor is also why a guard asks a value its rank before it reads it
as one number: `float()`, `int()` and `math` take a one-element array as its
element on NumPy 2.0 to 2.3 and refuse it from 2.4 on. How a guard does that
is [X6](docs/contributing/numerics.md#x6).

### 3b. Oracle data (committed vs local)

Some suites are validated against reference material that is too large or not
redistributable. Each of them keeps a small committed oracle under
`tests/data/<dataset>/` (a derived measurement series, or a lossless extract of
a representative subset) and prefers a full local copy when one is available.
Resolution order, applied by `tests/oracle_data.py`: the dataset's environment
variable, then the gitignored `tests/data-local/<dataset>/`, then the committed
data, which is what CI runs. What is committed and which tests may skip are
[T5](docs/contributing/tests.md#t5) and [T6](docs/contributing/tests.md#t6).
`pytest` prints which copy each dataset resolved to in its run header.

To run a suite against the full original set, drop it in `tests/data-local/`:

| Dataset | `tests/data-local/…` | Environment override |
| :--- | :--- | :--- |
| [stipa.info STIPA verification bench](https://stipa.info/download-test-signals/) | `stipa-verification/` | `STIPA_VERIFICATION_DATA` |
| [EBU loudness test set](https://tech.ebu.ch/publications/ebu_loudness_test_set) | `ebu-loudness-test-set/` | `EBU_LOUDNESS_TEST_SET` |
| NORAH2 V2.0.74 public release | `norah2/NORAH2_V2.0.74_public.zip` | `NORAH2_DATA` (extraction root) |

See `tests/data/README.md` for the convention and what each committed oracle
can and cannot assert.

### 4. Documentation media (auto-generated)

Every figure, diagram, animation and report preview in the documentation is
generated with the library itself, never hand-made. There are two pipelines,
and they end in two different places. What separates them is whether CI can
regenerate the output on a pull request: the figures, yes; the clips, no,
because a clip takes minutes to compute and four video encodes, and an
encoder is not bit-reproducible across machines anyway.

| What | Made by | Lives in | Checked by CI |
| --- | --- | --- | --- |
| Figures: SVG, and lossless WebP for the few rasters an SVG would bloat | `make graphs` | `.github/images`, this repository | `check_figures.py` regenerates every one and compares within tolerance |
| Animation clips: WebM in four language and theme variants, plus two GIF editions for GitHub | `make animations` | `images/` of [phonometry-assets](https://github.com/jmrplens/phonometry-assets) | `check_animation_freshness.py`: every file present at the locked commit, fingerprint of the drawing code unchanged |
| Poster stills: one lossy WebP per clip variant | `make posters`, and `make animations` on the way | with the clips | with the clips |
| Example `.report()` fiches: PDF and WebP preview | `make reports` | `.github/reports`, this repository | `check_reports.py` |

The clips live apart because they are binary and re-encoded whole whenever
the code that draws one changes, and kept here every re-encode stayed in the
history of every clone. The figures stay because they are text: git stores a
new revision of one as a small delta, and regenerating and comparing them on
every pull request is what catches an unintended change to a plotted result.

#### Figures

If your change alters filter responses, weighting curves or any other plotted
behaviour, regenerate the figures and commit the affected ones together with
the code change:

```bash
make graphs   # runs both: python scripts/generate_graphs.py && python scripts/generate_diagrams.py
make figures  # the same generation, then the legibility and staleness checks CI runs
```

`make figures` then reads every figure for what makes it hard to read, the
English one and the Spanish one, because Spanish prose is longer and grows into
curves the English strings clear: its contrast and its language, a label
across a curve ([F44](docs/contributing/docs-and-figures.md#f44)), the tick labels of
an axis ([F35](docs/contributing/docs-and-figures.md#f35)), anything drawn over a tick
label ([F45](docs/contributing/docs-and-figures.md#f45)), a label placed by hand
([F46](docs/contributing/docs-and-figures.md#f46)), the decimal marker of a Spanish
number and the sign of a negative one. The script behind each target says what
it measures and keeps its exemptions, each with its reason.

When adding a feature with visual output, write its builder in the package the
two commands are a front end for and register it there
([F41](docs/contributing/docs-and-figures.md#f41)): `make graphs` walks the registry,
so a function added to `scripts/generate_graphs.py` or
`scripts/generate_diagrams.py` is never drawn. Reference the resulting image
from the docs, and commit exactly what the generation wrote
([F40](docs/contributing/docs-and-figures.md#f40)).

#### Clips

Every clip, rendered here or on a node, is written into a local checkout of
the assets repository and published from it in the same command. Where that
checkout is:

- `PHONOMETRY_ASSETS_DIR` in `.env`, naming the `images/` directory of a
  checkout; or otherwise
- `../phonometry-assets`, a sibling of this repository, which `make assets`
  clones, and fast-forwards when it already exists.

Nothing falls back to `.github/images`. A clip written there would be reported
by `check_figures.py` as a figure nobody committed
([F51](docs/contributing/docs-and-figures.md#f51)).

```bash
make assets                             # once: the checkout
# every clip, here: NumPy and SVT-AV1, with the ffmpeg the clips are calibrated on
ffmpeg_dir="$(make -s clip-ffmpeg)" && PATH="$ffmpeg_dir:$PATH" make animations
# one clip
ffmpeg_dir="$(make -s clip-ffmpeg)" && PATH="$ffmpeg_dir:$PATH" make animations ANIM=anim_<name>
make posters                            # only the stills, no re-encode
make animation-audit ANIM=anim_<name>   # inspect every frame, encode nothing
```

A clip renders on this machine by default: its field steps on NumPy and its
WebM is encoded as AV1 by SVT-AV1 on the CPU, at the quality NVENC gives the
clips and in a smaller file, so it is publishable as it is. That setting is
calibrated on SVT-AV1 4, the library in the ffmpeg build the node image pins
(`docker/node/Dockerfile`), and a CRF means something else on another
SVT-AV1 major: a render whose ffmpeg has another one is refused before the
first field is computed, naming the version it found. On Linux on x86_64,
`make clip-ffmpeg` downloads that build once, checks it against the pinned
SHA-256 and prints the directory of its `ffmpeg` and `ffprobe`, which the
lines above put first on `PATH` for the one command. A fetch that fails says
why in one line and exits with an error, so the `&&` stops there and nothing
renders.
Elsewhere, use an ffmpeg whose SVT-AV1 is 4.x, or render on a node.

Where a clip's field is computed is recorded per clip in
`figures.registry._ANIM_DEVICES`, measured: a small grid stays on NumPy, a
large one goes to a GPU when one is named. With an NVIDIA GPU and CuPy here,
`PHONOMETRY_COMPUTE=cupy make animations CLIP_ENCODER=av1_nvenc` steps the
large fields on it and encodes with NVENC, under the rules a node keeps: two
clips at a time, each with half of the GPU memory free when the run starts
(the card may be shared with other programs), the NVENC sessions the card
allows shared between them, and a clip measured to need more rendered after
the others, alone.

To render on a GPU node instead, name it in your hosts file (the guide page
on sending a simulation to a remote node explains the file and the node
image), build the image on it once with `make node-image HOST=<node>`, and
ask it:

```bash
PHONOMETRY_COMPUTE=cupy@<node> make clip-node-check    # can it render? nothing is rendered
PHONOMETRY_COMPUTE=cupy@<node> make animations         # the stale clips, on the node
PHONOMETRY_COMPUTE=cupy@<node> make animations ANIM=anim_<name> FORCE=1   # one clip, fresh or not
PHONOMETRY_COMPUTE=cupy@<node> make animation-audit    # the frame audit, on the node
```

A node run renders only the clips whose fingerprint has moved, and `FORCE=1`
renders the fresh ones too. A run here renders every clip it is given, so
`FORCE=1` without a host in `PHONOMETRY_COMPUTE` stops the run before
anything is rendered. A node encodes with NVENC when `PHONOMETRY_COMPUTE`
names a GPU and with SVT-AV1 when it names the CPU (`cpu@<node>`);
`CLIP_ENCODER=` names the encoder instead.

What travels is this checkout as `git archive` of HEAD (`src`, `scripts` and
the few files a render reads), so the node renders exactly the committed
code: a tracked file with changes, or an untracked one under `scripts/` or
`src/`, stops the run before anything is sent; the stamps a run writes into
the manifest, and the `assets.lock` it publishes, wait for your commit and
stop nothing. The node checks that it has what a clip needs (the encoder, a
software AV1 decoder for the posters and GIFs, WebP, the pinned figure
stack, and the GPU memory and RAM each clip was measured to need, beside
whatever else runs there) and renders two clips at a time, each in its four
variants, a clip that needs more than half of what is free running alone.
Each clip's ten files come back as soon as it is done and are checked here
(names, sizes, first bytes, and the fingerprint the node computed against
this checkout's) before they are copied into the assets checkout and the
clip is stamped; a run that is interrupted keeps every clip that arrived,
and the next run renders only the rest. Ctrl-C ends everything the run
started on the node. A run that cannot go on, for an archive larger than a
node takes or a frame the run did not ask for, stops with a
`clip_transport.NodeRunError` that says why in one line.

To read the clips back before they are published, render with `PUBLISH=no`,
run `make clip-codecs`, which reads every WebM in the assets checkout and
confirms it is AV1 from the encoder its manifest line names, and then
publish with `python scripts/publish_assets.py`.

A clip that shows a simulated field is tied to what the engines compute,
not to their source: its fingerprint covers `engine-digests.json`, the
golden digests of the engines' NumPy numbers, which one CI job measures and
checks (`make engine-digests RUN=<run id>` takes the file that job
measured). Rewording an engine moves no clip; a change meant to move the
engines' numbers moves the digests, and then every field clip is stale until
it is rendered again. Scenes step their engine where
[F61](docs/contributing/docs-and-figures.md#f61) says.

Before a clip is encoded, every frame of it is held to the gates the figures
pass ([F60](docs/contributing/docs-and-figures.md#f60)):
`scripts/clip_frame_audit.py` draws each frame, in the order the animation
draws it, as the SVG the figures are saved as, and reads it for a label a line
strikes through or a later fill paints over, a mark over a tick label, a
legend or a label's chip over a datum, tick labels run together, a fill or a
line the page swallows, a hyphen for a minus and, in Spanish, a decimal
point. The four variants of a clip are inspected before any of them is
encoded, so a finding in one stops the clip: it names the clip, the variant,
the frame and the finding, and nothing is encoded or published.
`make animation-audit` runs the same inspection without rendering a video,
stamping a fingerprint or publishing anything, and lists every finding with
the frames it holds over: the way to look at a clip after changing its
drawing code, and at every clip after changing the audit or a checker. A
finding that is a decision goes in the gate's own exemption table, keyed for
the clip the way that table keys a figure, with the reason. No CI job runs the
audit, because CI cannot render a clip; the freshness check
(`scripts/check_animation_freshness.py`) fails a change to a clip's drawing
code, in `scripts/figures`, in the `phonometry._plot` helpers it draws with
or in the encode path of `phonometry.io`, until the clip is rendered again,
and the render runs the audit.

After rendering, `make animations` and `make posters` publish what they
wrote: `scripts/publish_assets.py` stages `images/` in the assets checkout,
commits with a message naming the clips and the commit here they were rendered
from, pushes to that repository's `main`, and writes the resulting commit into
`assets.lock` here, and in the same step `site/src/data/clip-names.json`, the
hash each published WebM is served under at that commit
(`scripts/clip_names.py`). It refuses a checkout that is off `main` or carries
changes outside `images/`, so a stray file is never published under a message
about clips, and it does nothing when a render changed no bytes. `PUBLISH=no`
on either target renders without pushing, for a look.

Your commit in this repository is then three text files:

- `scripts/animation_fingerprints.txt`, the fingerprint of the code each clip
  was drawn by. The render stamps it, and so does `make posters`, because the
  poster extractor is part of that code: a change to how a poster is cut marks
  every clip stale, and re-extracting is the answer that renders nothing.
  Each line also names the ffmpeg encoder that wrote the clip's WebM
  (`av1_nvenc` or `libsvtav1`); re-extracting the posters keeps the one
  recorded, and `make clip-codecs` checks every published WebM against it.
- `assets.lock`, the assets commit the clips were published to.
- `site/src/data/clip-names.json`, the first 16 hex digits of the git blob id
  of each WebM at that commit, which the site names the clip by. After a lock
  edited by hand, or one a rebase brought in, `make clip-names` writes it
  again from the assets checkout at the lock (`make assets` first, if that
  commit is not there yet); docs.yml fails a pull request whose record does
  not match its lock.

This works from any branch. A clip is published the moment it is rendered and
reaches the published site the moment the branch merges and the lock moves
with it, because the site is built against the locked commit and not against
that repository's `main`, and the deploy uploads each clip to the clip host
under a name its bytes give, never over another. So publishing to the assets
repository's `main` can no longer change what the live site plays, and an
abandoned branch cannot change what `main` shows; it only leaves files nothing
references in the assets repository.

#### How each consumer gets the media

- **The site** serves its own copy of everything. `site/scripts/stage-media.mjs`
  copies the figures from `.github/images`, the WebM and posters from the
  assets checkout and the fiches from `.github/reports` into `public/media`
  before the build, and the docs workflow makes the assets checkout at the
  commit `assets.lock` records. `Video.astro`, `ThemeImage.astro` and
  `ReportPreview.astro` author the raw URL and `src/lib/media.mjs` rewrites it
  to the local copy. Each WebM is staged under a content-addressed name,
  `<stem>.<hash>.webm`, the hash read from `site/src/data/clip-names.json`, so
  the pages, the Markdown copies and `make llms` name the clips with no
  checkout; the build refuses a WebM whose bytes do not give its hash
  (`PHONOMETRY_UNPUBLISHED_CLIPS=1` stages a `--no-publish` render under the
  locked name, for a look, and no such build can deploy). The deploy uploads
  every clip the clip host lacks under that name and never overwrites one. A
  missing assets checkout stops the build rather than warning, since a site
  without its videos is broken.
- **The GitHub README and the GitHub edition of the guides under `docs/`**
  load figures from this repository and clips from the assets repository,
  both through `raw.githubusercontent.com`, because GitHub renders them with no
  build step.
- **The PyPI README** is generated from the GitHub one by `make pypi-readme`,
  which pins every link into this repository to the release tag and every
  poster to the commit `assets.lock` records, so a published page keeps the
  images it was released with.
- **CI** never fetches a clip to check one. The quality job does a blobless
  fetch of the locked assets commit, lists the names in its tree and hands
  `check_animation_freshness.py` that list.

#### Cloning without the figures

The figures are in this repository's tree and history, and you will not need
them to work on the code. A partial clone leaves them out and brings a working
tree of the code alone:

```bash
git clone --filter=blob:none --no-checkout https://github.com/jmrplens/phonometry.git
cd phonometry
git sparse-checkout set --cone src tests scripts docs
git checkout main
```

Cone mode keeps the root files, so `pyproject.toml`, the `Makefile` and the
requirements are there. `git sparse-checkout add .github` brings the figures
in later, and only then does git fetch them.

Building the site needs `git sparse-checkout add site .github` and a clone
with its full history: the date each page last changed is read from git, so
a blobless clone like this one works, and a shallow one (`--depth`) or an
archive of the tree stops the build.

### 5. Conformance report (auto-generated)
`docs/CONFORMANCE.md` is generated by `scripts/conformance_report.py` from the
library's own computations against the standards, never hand-edited. If the
conformance gate of CI's `guards-package` job flags it as stale (or you changed
a check, `src/phonometry`, or a reference table), regenerate and commit it:

```bash
make conformance   # writes docs/CONFORMANCE.md, then the counts quoted from it
```

The `counts` of `docs/conformance.json`, which the report's header line
prints (`N/N conformance checks pass across D domains, against G normative
designations and F further published sources`), are the only place those
integers are authoritative. Nothing else states them by hand:

- the Astro pages import them from `site/src/data/conformance-stats.mjs`, which
  reads that document at build time;
- everything with no build step to interpolate through (`.zenodo.json`, the
  files of `docs/` written by hand, the READMEs at the root and the one the
  PyOctaveBand stub publishes, the landing-page meta descriptions and the
  JSON-LD blocks in the site frontmatter) is rewritten by the second step
  of `make conformance`, which is
  `scripts/check_conformance_claims.py --write`. It replaces only the digits of
  a recognised claim, so unrelated numbers and the surrounding prose are left
  alone, and it reads a claim line by line, so a count stays on the line of
  its noun.

The same script refuses a count of standards beside conformance wording,
anywhere it reads and in the generated files (`docs/CONFORMANCE.md`, the llms
files and the banner). `counts.citation_groups`, the citation strings cut at
their first colon or " Annex", was once published as that count; the claim
states the normative designations and the further published sources the
citations name. That figure is refused as a count of standards in any
sentence, in bold or before a no-break space as much as plain, and the site
withholds it from every page: `site/src/data/conformance-stats.mjs` drops it
and the content schema does not name it.

Run `make conformance` and commit whatever it changes
([F6](docs/contributing/docs-and-figures.md#f6)). The read-only `python scripts/check_conformance_claims.py` is the CI
gate, and is worth running after every rebase: a file that quotes two counts and
only disagrees on one merges without a conflict and comes out silently wrong.

Optionally run `make install-hooks` once to install a pre-commit hook that does
this automatically when relevant sources change; the CI check is the enforcement,
the hook is just convenience.

### 5a. API reference and llms files (auto-generated)
Two more sets of committed files are generated, and CI fails when either is
stale:

```bash
make api-docs   # site/src/content/docs/reference/api/ and site/src/generated/api-sidebar.mjs
make llms       # llms.txt, and the GitHub edition of the guides under docs/
```

The GitHub edition is every English guide, overview and start page of the
site and the reference pages written as guides (the glossary, the
bibliography, the theory pages and the determinism page), less the pages
`EDITION_LEFT_OUT` names in `site/src/lib/agent-md/edition.mjs`, each with its
reason; the API reference, the catalogues and the errata families have no file
in it. Each page is plain Markdown at `docs/<route>.md`, or at
`docs/<route>/index.md` for a page written as its folder's index, written from
the page's own source, so a page's GitHub copy changes when the page does:
commit both. A change to a page's frontmatter `references` changes the
bibliography, which the site build writes from them, and its copy in the
edition with it. A new guide joins the edition by its kind, and two lists name
it: its route goes into `site/src/lib/agent-md/test/edition-routes.json`,
which `pnpm run test:agent-md` holds the edition to in both directions, and
its line into `docs/README.md`, the edition's front door, written by hand,
without which `make llms` fails.

`make api-docs` reads every public module's `__all__` and docstrings, so run it
after changing a public name, a signature or a docstring. `make llms` reads
every page of the site, through the Markdown copy `site/scripts/agent-md.mjs`
writes of it, so run it after changing any page, a component a page uses or
its Markdown writer (it needs the site's dependencies, step 4 of the setup).
Commit whatever each changes: the CI steps `guards-package/api-docs` and
`guards-prose/llms` diff those paths and fail on any difference.

The shards under `/llms/` and `llms-full.txt` are not committed. Each page in
them is its Markdown copy, whose header carries the day the page was first
published and last changed, and a committed file cannot carry the date of the
commit that commits it. The site build writes them (`site/package.json`
`prebuild`, which runs `scripts/generate_llms.py --build` on the copies it has
just written), and the build's check of the copies fails when a page they carry
differs from its copy.

A shard's name, once published, is kept: agents are told to fetch these files
and keep the links. `site/src/data/llms-shards.json` records every name the
site has published, and `make llms` adds the names it writes (commit it with
`llms.txt`). An area published in one file that comes to need parts keeps its
own name as a short file listing them; an area published in parts is cut into
at least as many again. A recorded name the generator can no longer write stops
it. If a regrouping really retires one, move the name from `published` to
`redirects`, mapped to the file that now covers its subject (its first part, if
it has several), and the old name answers with a 301 from the next deploy on
(5b).

### 5b. Retired site addresses (auto-generated map)

A page that moves keeps answering at its old address. In `site/`,
`pnpm run redirects` derives `src/data/redirects.mjs` from the rename history
of the content tree, and `pnpm run check:redirects` fails the docs job until
the map is current. The build writes a stub page for every old address, which
is all a static host without redirects can serve. phonometry.dev answers the
same addresses with a permanent 301 from a `_redirects` file the deploy writes
beside the build from the same map (`redirectPairs()` in
`site/scripts/cloudflare-redirects.mjs`), so a change to `redirects.mjs` or to
the `redirects` of `src/data/llms-shards.json` reaches the site with the next
deploy and nothing else to do. That file also leads each retired address's
Markdown copy (`<address>index.md`) to the copy of the page it moved to, and
each retired llms shard name to the file that now covers its subject;
neither has a stub to fall back on.

The site was published under `docs.jmrp.io/phonometry/` before it moved to the
root of phonometry.dev. Every address there answers a permanent 301 to the same
page on phonometry.dev, from two Cloudflare Bulk Redirects lists in the jmrp.io
account: `phonometry_retired_v2`, which sends every address the old site had
retired, its Markdown copy, its retired shard names and every page written
without its trailing slash straight to the final page here, in one hop, and
`phonometry_moved`, which sends everything else under `/phonometry` to the same
path here. `node scripts/cloudflare-redirects.mjs --legacy` prints the items of
the first from the build in `dist/` and the legacy origin in
`src/data/site-targets.json`. Both lists are a snapshot taken when the site
moved, and stay as they are: an address retired after the move never existed on
docs.jmrp.io, and the catch-all sends it here, where `_redirects` answers it.
The credentials for that account stay with the maintainer, never in this
repository.

### 5c. Deploying phonometry.dev

phonometry.dev is the canonical site, served at the root from a Cloudflare
Worker whose pages and files are Static Assets that run no code, so the daily
request quota of Workers Free cannot stop them. Code runs only for the visitor
beacon and the files agents read (Markdown copies, llms files, sitemaps), each
request logged to Analytics Engine in the layout docs.jmrp.io's edge Worker
writes, and a quota guard in the same account switches that code off at 95 %
of the day. robots.txt stays a plain asset, so a spent quota can never answer
it with the 429 that Google reads as a server error. Everything about it lives
in `site/worker/`, and its README says what is served from where, what is
logged, how it is deployed and how it is rolled back. Five things touch the
rest of the repository:

- `site/src/data/site-targets.json` names the one host the site is built for,
  phonometry.dev at the root, and the host it was published on before (its
  `legacy` origin, read only by the redirect list of 5b). The build reads it
  through `site/src/data/site.mjs`, and the Python generators that write site
  links (`generate_api_docs.py`, `generate_site_reports.py`, `generate_llms.py`)
  through `scripts/site_target.py`. `PHONOMETRY_SITE` may name that host;
  any other value stops the build. A site link is written root-relative, with
  no base path and no old host ([F76](docs/contributing/docs-and-figures.md#f76)).
- The docs job runs the Worker's tests (`node --test 'worker/test/*.test.mjs'`
  in `site/`) and stages every build with `--check`, so a pull request that
  would break the site fails there.
- `.github/workflows/site-deploy.yml` deploys every docs.yml build of main:
  docs.yml calls it after the build, in the same run (job `deploy-site`), and
  it can also be run by hand on an earlier docs.yml run to put that build
  back. Nothing deploys GitHub Pages any more: its last deployment, the old
  build under `/phonometry/`, stays published as it was. The Cloudflare
  tokens are secrets of the environment it deploys to, which the maintainer
  holds, and the call passes each by name. It stages the build with the beacon
  (`stage.mjs --beacon`, in the staged copy only) and uploads the full Worker
  and its assets-only twin as a tagged pair; while the quota guard holds the
  code paths off, it puts the assets-only half live instead, under the guard's
  mark, so the guard switches that deploy back on at 00:00 UTC. The quota
  alert (80 %) and the quota guard (95 %) live in the Cloudflare account, not
  in GitHub. Since every run on main deploys, a rollback by hand holds only
  until the next one: the repository variable `SITE_DEPLOY_HOLD` set to
  `true` skips `deploy-site` until it is cleared, which is done once main
  carries the fix (the README's "Rolling back"). The repository variable
  `INDEXNOW_HOLD` set to `true` skips the IndexNow job, so a change of host is
  announced only once it is proven.
- The beacon is the one script the deploy adds to every page; its size, its
  fields and what the Worker accepts from it are tested in
  `site/worker/test/beacon.test.mjs`, and the staging check refuses a page
  without exactly one closing body tag.
- Every page's Content-Security-Policy, the meta tag in
  `site/astro.config.mjs` and the Worker's header, allows the clip hosts of
  `mediaOrigins` in `site/src/data/site-targets.json`, because the site
  redirects each clip to one of them (`clipBase` in the same file). The
  deploy uploads every clip it stages that the clip host lacks, under its
  content-addressed name, with an R2 token held as two more secrets of the
  same environment (`site/worker/scripts/upload-clips.mjs`), and then checks
  that every clip answers at the clip host's address with its size. A new
  clip host is added there first.

### 5d. Actions event policies for the labeler and the assignment

`.github/workflows/labeler.yml` and `.github/workflows/auto-assign.yml` run on
`pull_request_target`, so that pull requests from forks are labelled and
assigned too: under `pull_request` GitHub gives them a read-only token. Since
December 2, 2026, GitHub refuses to start that event in a public repository
unless an Actions event policy allows it, and a refused run ends in
`startup_failure` with no job, no log and no check on the pull request. A
policy is a repository setting, not a file, and the maintainer holds one for
each workflow (Settings, Actions, Policies, or the REST endpoint
`repos/jmrplens/phonometry/actions/policies`):

| Name | Workflow, and no other | Events allowed |
| --- | --- | --- |
| Allow pull_request_target for the labeler | `.github/workflows/labeler.yml` | `pull_request_target`, `workflow_dispatch` |
| Allow pull_request_target for the assignment | `.github/workflows/auto-assign.yml` | `issues`, `pull_request_target`, `workflow_dispatch` |

Both are active, with the rule that restricts action events. It lets the
covered workflow run on the listed events and no other, so a trigger added to
either workflow is added to its policy in the same change. Neither workflow
checks out or runs the code of a pull request, and neither may start to. With
`pull_request_target` GitHub runs the workflow file of the base branch, so a
pull request cannot change what the policy lets run.

To check them, `gh run list --workflow labeler.yml --limit 5`, and the same with
`auto-assign.yml`, shows `success` or `skipped` on the latest pull requests; a
run of 0 s in `startup_failure` means the policy of that workflow is missing or
no longer covers the event. Pull requests opened while the event was
refused are labelled by hand, one number per line; the labeler warns about any
line that is not a pull request number and skips it:

```bash
gh workflow run labeler.yml -f pr-number="$(printf '%s\n' 1206 1211 1212)"
```

An issue or a pull request that no run assigned is assigned the same way, one
number a run: `gh workflow run auto-assign.yml -f number=1268`.

### 6. Filing an errata entry

`docs/ERRATA.md` records every defect this project claims to have found in a
published standard, guidance document, textbook or paper. Each entry is a
permanent, public statement about a named issuing body or a living author, so
it carries a higher evidential bar than the rest of the documentation.

> **The page rule.** Every errata entry whose claim depends on the exact
> characters of a formula, constant, coefficient, symbol, inequality or table
> cell must be verified against the **page as printed**, read as an image, and
> its Evidence bullet cites that page as [F57](docs/contributing/docs-and-figures.md#f57) says.
> Extracted text may locate a page; it may never be
> quoted as "the print". Establish the page offset empirically. Before filing,
> run the entry's own arithmetic against the familiar irrationals: if the ratio
> between printed and derived is within 0.5 % of √2, √3, π, 2π, 1/√2, ln 2 or a
> small integer, treat the entry as unproven until the page has been read as an
> image, because that ratio is the signature of a lost glyph rather than an
> author's error.

The rule exists because text extraction silently deletes glyphs. Of the
twenty-five source documents the glyph census covers, twenty-two emit
no `√` (U+221A) at all over their whole text layer, so every radical in them
extracts as if it were not there: `f_T/√2` becomes `f_T/2`. Eleven of the
twenty-five emit no `−` (U+2212) either, while emitting ASCII hyphens, and
several replace `+` with a `þ` ligature. An entry drafted on that basis accused an
author of printing `2/(3 π)` where the page prints `2/(√3 π)`; three
independent extractors agreed with each other and all three were wrong. It was
caught in review before it reached this registry. The registry's
own ISO/PAS 20065 entry is the live example: `pdftotext` reads DIN 45681's
`f_T/√2` back as `f_T/2` on both edges, which makes the DIN and ISO prints look
identical when they are not.

An entry is a `## ` heading that names the document and the place, then its
bullets in this order: **Location** (the clause, table or formula, with its
printed folio), **The print** (what the page prints, quoted as printed),
**The problem**, **Evidence** (how the claim was established, citing the page),
**Library behaviour** (what the library implements, and the test or check that
pins it) and **Status**. Status says whether the defect has been reported to
its issuing body or author: `unreported` until the maintainer reports it, then
`reported` with the date and the reference. Every entry closes with its Status,
in both registers.

Practical notes:

- Render with `pypdfium2` (or any renderer) into a **private temporary
  directory per call**. Writing intermediate images to a fixed path and reading
  back "the last one" races with any other render running at the same time and
  can return a page from a different document.
- 200 dpi is enough to read a heading; use 400 to 1200 dpi for a single
  formula, especially to tell `+` from `−` or to see a radical.
- The page offset differs per document and drifts inside one document
  (books omit blank versos), so confirm the printed folio on the render itself
  rather than assuming a constant offset.
- How the Evidence bullet cites the page is [F57](docs/contributing/docs-and-figures.md#f57), and
  the procedure stays out of the entry ([P10](docs/contributing/prose.md#p10)): the
  resolution you rendered at is on this page because you need it, never in the
  registry.

Five checks run in CI over the registers
([`scripts/check_errata_evidence.py`](scripts/check_errata_evidence.py)):

```bash
python scripts/check_errata_evidence.py          # every check
python scripts/check_errata_evidence.py --ratios # only the irrational-ratio linter
```

1. **The ratio linter** parses each entry for printed-versus-derived value
   pairs and flags any ratio within 0.5 % of √2, √3, π, 2π, 1/√2, ln 2 or a
   small integer. A flagged entry is not necessarily wrong (a genuine
   factor-of-ten misprint trips it too), but it must then cite, in the same
   entry, the page it read ([F57](docs/contributing/docs-and-figures.md#f57)).
   The withdrawn entry above tripped it twice on its own text.
2. **The page-citation check** requires every entry to cite the page it quotes,
   or to be listed, with a reason, in the allowlist at the top of the script
   ([F57](docs/contributing/docs-and-figures.md#f57) says how that list may
   change). A line whose entry now cites its page fails the build until it is
   deleted.
3. **The procedure check** rejects an entry that says how its page was read:
   a dpi figure, or the word render. That belongs here, not in a public
   statement about someone else's document.
4. **The record check** requires every entry, in both registers, to close with
   its Status bullet.
5. **The count check** requires the two registers to hold the same number of
   entries.

A Spanish edition of the registry lives in
[`docs/ERRATA.es.md`](docs/ERRATA.es.md), translated entry for entry, and
`make site-reports` (and its CI step) fails while the two editions differ in
entry count, order, or the document each heading names
([F59](docs/contributing/docs-and-figures.md#f59)). How both quote the print, its mathematics
and its separators is [F58](docs/contributing/docs-and-figures.md#f58). The English wording is
the authoritative one, and the ratio, page-citation and procedure checks
read it alone.

On the site, each entry is published on the page of the document family its
heading names, under `/reference/errata/`. A heading that opens with a
standard's designation lands on that series' page (`ISO 3743-2:2018` on
`iso-3743`, `DIN EN ISO 717-1:2021` on `iso-717`), created the first time the
series has an entry. A heading that opens with an author or an issuer lands on
the page of its row in `SOURCES` in `scripts/generate_site_reports.py`; for a
source the registry has not cited before, `make site-reports` stops and asks
for that row, which names the page. A heading that opens with a designation
the script does not read (`ISO/IEC 17025:2017`) stops it too, and asks for
the prefix to be taught to `_DESIGNATION` rather than for a row, which would
file a standard among the books.

Each page names the documents it corrects through their entry in the site's
bibliography, so the document an entry corrects has to be cited by a page:
the edition its heading prints, for a standard, and the works its `SOURCES`
row lists, for any other source. `make site-reports` stops on one that no
page cites, and `python scripts/generate_site_reports.py --list-unmatched`
lists them all: add each to the references of the guide that implements it
and its Spanish twin, then run `make llms`. Where the registry spells a cited
document otherwise than the guides and the two are one text, add the
spelling to `DESIGNATED_AS` instead; an adoption whose defects may be its
own, a translation above all, is cited under its own designation
([F59](docs/contributing/docs-and-figures.md#f59)). The generator writes
those works into each page's `corrects` field, and the site names them in the
page's structured data as what the page is about, beside the software; a work
the bibliography of the page's language does not define stops the site build,
and `check:structured-data` fails a page whose structured data names other
works than its `corrects` lists, or in another order.

The registry's introduction is also the introduction of the errata index on
the site, less the paragraphs the index says in its own words, which
`said_on_index` in the generator lists. An edit to one of those would reach no
page, so `make site-reports` stops on it: carry the edit to the index's
introduction above the marker, then pin the digest the stop prints.

A second script is a contributor tool rather than a gate:

```bash
python scripts/glyph_census.py plan/some-standard.pdf ...
```

It reports, per document, whether the text layer emits any `√` or `−`, and how
many C0 control characters and `þ ð ¼` ligatures it produces. A maths-bearing
document with zero `√` has invisible radicals and must not be read through its
text layer.

An OCR pass over a rendered crop, compared against the extraction, is the
screen that would have caught that entry directly; `tesseract` is not
installed in this environment, so it is not wired up. If it is added, the
comparison has to be **asymmetric**: flag tokens that OCR sees and the
extraction lacks, which is the direction a dropped glyph shows up in.

## 🧭 Style

How phonometry names things, shapes its API, writes docstrings and comments,
handles numbers, writes tests, documents and draws, and words its prose is in
the [contributor style guide](docs/contributing/index.md): read the index, then
the page for the area you are changing. Every rule there says which check
enforces it.

- [Naming](docs/contributing/naming.md)
- [API shape](docs/contributing/api.md)
- [Docstrings and comments](docs/contributing/docstrings.md)
- [Numbers and data](docs/contributing/numerics.md)
- [Tests](docs/contributing/tests.md)
- [Documentation and figures](docs/contributing/docs-and-figures.md)
- [Prose, commits and pull requests](docs/contributing/prose.md)

## 📦 Releasing

Releases are fully automated from the repository-root `VERSION` file:

1. Open a PR that bumps `VERSION` (semver) and carries everything that has
   to move with it. Bumping `VERSION` on its own turns the build red.
   - Move the `[Unreleased]` CHANGELOG section under a heading for the new
     version, dated the day the PR merges (UTC), and leave an empty
     `[Unreleased]` above it for the next changes. At the foot of the file,
     `[Unreleased]` then compares the new tag with `HEAD`, and the new
     version gets a link that compares the previous release with its tag.
   - Update `CITATION.cff`'s `version` and `date-released` to match.
     `site/src/data/citation.mjs` fails the build when the CFF's `version`
     differs from `VERSION`, or when its `date-released` is later than the
     CHANGELOG heading for that version, and the docs workflow runs on any
     PR touching any of them.
   - Write the new version into the citations of the About page by hand, the
     APA line and the BibTeX `version`, in its two site editions
     (`site/src/content/docs/start/about.md` and
     `site/src/content/docs/es/start/about.md`), and the year of both beside
     it in the first release of a year:
     `site/src/data/citation.mjs` fails the build when either names a
     version other than `VERSION` or a year other than that of its CHANGELOG
     heading. The GitHub edition,
     `docs/start/about.md`, is written from the English page by `make llms`,
     run last as below.
   - Write the new version into the `__version__` row of
     `docs/reference/api/index.md` by hand. `make api-docs` leaves that cell
     alone, and `scripts/check_api_reference.py` fails when it differs from
     the installed `phonometry.__version__`, so reinstall first
     (`pip install -e .`): the version an installed package reports comes
     from its metadata, not from `VERSION`.
   - Run `make conformance`, which writes the new version into
     `docs/conformance.json` and regenerates `docs/CONFORMANCE.md` and the
     badges.
   - Run `make pypi-readme` and commit `README_PYPI.md`. The PyPI page pins
     every link into this repository to the release tag and reads that tag
     from `VERSION`, so a bump on its own leaves the whole guide map on the
     published page pointing at the previous release. The packaging tests
     fail until the page is regenerated.
   - Run `make llms` last: `llms.txt` and its shards read `VERSION`,
     `docs/conformance.json`, the About page and the API table, so it has to
     come after every edit above, or the check that the llms files are up to
     date fails.
2. Before merging it, rehearse the release: run the **Release** workflow by
   hand on the PR's branch (Actions, Release, Run workflow). A manual run is
   always a rehearsal and no input turns it into a release. It reads the
   version and its CHANGELOG section, waits for the PR's CI, builds the sdist
   and the wheel with `scripts/build_release.py` under `PYTHONWARNINGS=error`,
   so a warning the build prints fails it, and with the list of classifiers
   PyPI takes installed, so a classifier PyPI would refuse at the upload fails
   it too, builds them again and refuses the run if a byte differs, checks both
   against git and checks the licence each declares and carries, installs the
   wheel with every extra on Linux, macOS and Windows with each supported
   Python and runs the conformance report on it, writes the checksum file, the
   SBOM and the release notes, refuses an SBOM the release could not attest,
   asks PyPI for an upload token with this workflow's identity, which proves
   the trusted publisher is configured, without uploading anything, and
   rebuilds the commit on macOS and compares the files with the ones the run
   built. The job summary shows the notes the release will carry. The build and
   the rebuild on macOS are not new to a rehearsal: Python CI makes them on
   every pull request, so a change to `requirements-release.txt` or to what the
   sdist carries that breaks them shows on that pull request. A rehearsal
   proves the commit it ran on and no other: when the branch moves on, run it
   again on the new head, which is the commit that will be merged, whatever
   the earlier rehearsal concluded. A push while the rehearsal waits also
   cancels the PR's CI run it waits for, since a newer push cancels a PR's run
   on the commit it replaces, and the rehearsal stops with
   `Python CI concluded 'cancelled'`.
3. When the PR merges to `main`, the same workflow runs for real: it uploads to
   PyPI through trusted publishing (no token is stored; PyPI attaches a signed
   PEP 740 attestation to each file), creates the GitHub Release with its tag,
   the files, the checksum file `phonometry-<version>.sha256` and the SBOM,
   records the build provenance of every one of them and attests the SBOM for
   the wheel, dispatches the GitLab mirror, installs the published version back
   from PyPI on every platform and verifies the PEP 740 attestation of the
   wheel there with the verifier `requirements-attestations.txt` pins (Python
   CI installs that file and verifies the newest release on PyPI with it on
   every pull request, so a pin it cannot install shows there first), and
   clones the new tag on macOS, rebuilds it as `SECURITY.md` tells anyone to
   and compares the files with PyPI's. The rebuild runs after the upload, so a
   failure there does not stop the release: it says the release cannot be
   rebuilt to the same bytes, which is a defect to fix in the next one. The
   mirror is dispatched from a job of its own, which the rebuild does not wait
   for: if the dispatch fails, re-running the failed jobs runs it again alone.
   Zenodo registers the DOI from the release webhook.
   `SECURITY.md` says how anyone can verify and rebuild the files.
4. The docs deploy of the release tells IndexNow only the pages whose text
   changed, and the lines of a Markdown copy that name the release are left
   out of that comparison, so a release that takes back something every page
   said (a banner naming the version on PyPI, for instance) reaches the
   engines through no page at all. After such a release, once the deploy of
   the merge has finished, run the **Docs** workflow by hand on `main`
   (Actions, Docs, Run workflow) with **Send IndexNow every URL of the site
   once** ticked: that deploy sends every URL of the sitemap and keeps its
   record, so the deploys after it go back to sending what changed.
5. After the upload, conda-forge's bot opens a pull request on
   [conda-forge/phonometry-feedstock](https://github.com/conda-forge/phonometry-feedstock)
   that moves `recipe/recipe.yaml` to the new version and the hash of its
   source distribution on PyPI. Before merging it, compare the recipe's
   `requirements` with `pyproject.toml`: NumPy and SciPy under `run` and every
   extra's package under `run_constraints`, each at the floor `pyproject.toml`
   gives for Python 3.12, under its conda-forge name (`matplotlib-base`,
   `pysoundfile`, `pytorch`). A release that raises a floor or adds a
   dependency changes that line in the same pull request. Merge it once its
   build passes; the package then reaches the `conda-forge` channel, and
   [conda and mamba](https://phonometry.dev/start/environments/conda/)
   names the version it was last checked with.

Never push tags manually; the workflow is idempotent (an existing tag is
skipped). The trusted publisher is configured on pypi.org, in the project's
publishing settings: owner `jmrplens`, repository `phonometry`, workflow
`release.yml`, no environment. The PyOctaveBand bridge is published by hand
from `publish-stub.yml` (Actions, Publish PyOctaveBand transition stub, Run
workflow on `main`), through its own trusted publisher, which names that
workflow. It waits for Python CI on the commit as the release does, builds
with the setuptools `requirements-release.txt` pins as the release does,
under `PYTHONWARNINGS=error` and at the commit's time (`SOURCE_DATE_EPOCH`),
so its wheel is the one a rebuild of the commit gives, which Python CI checks
on every pull request by building it twice, checks the wheel with
`check-wheel-contents` and the pin, the licence and the `py.typed` marker of
the built files with `scripts/check_stub_metadata.py`, and only then
uploads.

## 🚀 How to Contribute

### Reporting Bugs
Search the [Issues](https://github.com/jmrplens/phonometry/issues) first, then open a
new one. There is a form for each kind:

| Form | For |
|---|---|
| Bug report | A crash, a result that contradicts the library's own documentation, or a broken installation |
| Conformance defect | A disagreement with a standard that has already been established, usually in a discussion |
| Implement a standard or method | An agreed work item, once the scope and the reference data are settled |
| Documentation defect | A wrong value or formula, an example that no longer runs, a broken link |

Pull requests are labelled automatically from the paths they touch, through
`.github/labeler.yml`. Adding a package under `src/phonometry/` means adding its
`area:` entry there too.

### Pull Requests
1. **Fork** the repository.
2. **Create a branch** for your feature (`git checkout -b feature/amazing-feature`).
3. **Commit** your changes, with messages written as
   [Prose, commits and pull requests](docs/contributing/prose.md) asks.
4. **Verify** your code using the commands above (`pytest`, `mypy`, `ruff`).
5. **Push** to your fork and **Open a Pull Request**.

The pull request description is prefilled from
[`.github/pull_request_template.md`](.github/pull_request_template.md). Its
checklist is the CI gates written out, including the regeneration steps above
and the rule that matters most here: a new normative implementation names the
numeric oracle it was validated against, independent of the implementation
([T3](docs/contributing/tests.md#t3)).

Python CI starts the test legs, the numba and floors suites, the figures, the
snippets, the remote node and the macOS job with the run, and its short jobs
one after another in two lanes, one from the lint job and one from the release
build, so a run does not fill the runner queue with short jobs while other pull
requests wait. Each short job keeps its own check: a red one leaves the rest
of its lane to run, and "Re-run failed jobs" also re-runs the jobs after it in
its lane. A job starts with the run only when it holds a macOS runner or takes
longer than a quarter of the lane bound, and waits on another only to read an
artifact it uploads. The lanes and the durations they are balanced on are in
[`tests/ci_lanes.json`](tests/ci_lanes.json).

A pull request runs the jobs its files reach, not every job. Each job that can
skip has a reach in [`scripts/ci_scope.py`](scripts/ci_scope.py): the paths it
reads and the scripts it runs, each script with every module of `scripts/` and
of `tests/` it imports, however deep (the figure and fiche generators import
the shared test fixtures, so a fixture reaches them). The other test legs and
the numba and floors suites read the tests, the scripts, the stub and the
digests and locks the tests compare against; the figures read the committed
figures, the test data and the clips' manifest; the fiches read the committed
fiches and the pages that embed them; the snippets read the pages, `docs/`, the
READMEs, `llms.txt` and the test data some guides load; the jobs that run a
part of the suite read all of `tests/`, every module their tests import (the
engine scenarios of `scripts/`) and the engine records. One leg of the test
suite (Linux on Python 3.13, the leg SonarCloud and the pull request comment
read), lint, the three guard groups, the release build and its macOS rebuild,
SonarCloud and the comment run on every pull request. The library,
`pyproject.toml`, the requirement files, `VERSION`, the Makefile,
`python-app.yml` and its scripts reach every job, and so does a file the map
does not know, a module of `scripts/` or `tests/` the change removes, a push, a
run dispatched by hand and any doubt. The scope job writes, job by job, which
changed file reaches it, or why every job runs. A new job, or a new kind of
file, takes a side in the map: `tests/test_ci_scope.py` fails on a job that
neither runs always nor skips on its own name, on a tracked file the map does
not know, and on a pattern that matches no file.

### Manufacturers' data

The library publishes the tables of books and standards, with the page each
row was read from, and no manufacturer's data sheet, declaration of
performance or test report. A sheet is revised under the same title, its terms
rarely allow copying it, and the value a project needs is the one on the
sheet the project was specified against. So such data is never merged, from an
issue or from a pull request, however it is offered. Keep it in a catalogue
file of your own and read it with `phonometry.io.read_catalogue`, as
[Your own catalogues](docs/io/material-catalogues.md) shows: that is what the
reader is for, and a problem with how it reads your file is a bug report that
needs the shape of the file, not its numbers.

### Security

A suspected vulnerability goes through
[GitHub's private reporting](https://github.com/jmrplens/phonometry/security/advisories/new)
rather than an issue or a discussion. The [security policy](SECURITY.md) sets
out what is treated as a vulnerability, what is not (a value that disagrees with
a standard is a conformance defect, not a security issue), and what response to
expect.

## License
By contributing to this project, you agree that your contributions will be licensed under the project's [LICENSE](LICENSE) file.
