# Virtual environment detection
VENV = .venv
BIN = $(VENV)/bin

# If venv doesn't exist, use system binaries
ifeq (,$(wildcard $(VENV)))
    PYTHON = python3
    RUFF = ruff
    MYPY = mypy
    BANDIT = bandit
    PNPM = pnpm
else
    PYTHON = $(BIN)/python3
    RUFF = $(BIN)/ruff
    MYPY = $(BIN)/mypy
    BANDIT = $(BIN)/bandit
    PNPM = pnpm
endif

# Deterministic figure rendering: pin numerical thread pools to one thread and
# fix the hash seed BEFORE the interpreter starts, so multi-threaded reductions
# and set ordering cannot perturb the committed SVG/PNG bytes across machines
# (this is what made the heavy compute figures flaky on CI). The scripts also
# set the thread vars internally; PYTHONHASHSEED can only be set from here.
FIGURE_ENV = OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
	NUMEXPR_NUM_THREADS=1 NUMBA_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
	PYTHONHASHSEED=0

# Where the generators write down what the Spanish tables could not translate,
# for `make figure-language` to read afterwards (see
# scripts/figure_language_audit.py). Recording only happens when this is set,
# it costs nothing measurable, and it cannot change a rendered byte; the
# directory is under build/, which is gitignored.
FIGURE_LANGUAGE_DIR = build/figure-language
FIGURE_LANGUAGE_ENV = PHONOMETRY_FIGURE_LANGUAGE_AUDIT=$(FIGURE_LANGUAGE_DIR)

# Where the generators write down which annotations cannot be read -- a curve
# drawn behind the letters, or something painted over them -- for `make
# figure-annotations` to read afterwards (see
# scripts/figure_annotation_audit.py). Recording only happens when this is
# set, because unlike the language one it costs renders: the light pass of
# each language is drawn a few more times, with pieces taken away, to count
# the pixels. It cannot change a rendered byte -- every artist it hides,
# unstrokes or lifts is put back before the figure is written, and the whole
# corpus regenerates byte for byte -- and the directory is under
# build/, which is gitignored.
FIGURE_ANNOTATION_DIR = build/figure-annotations
FIGURE_ANNOTATION_ENV = PHONOMETRY_FIGURE_ANNOTATION_AUDIT=$(FIGURE_ANNOTATION_DIR)

# Where the generators write down which tick labels run into each other --
# minor labels the scale writes beside major ticks set by hand, and any two
# labels of one axis that touch -- for `make figure-ticks` to read afterwards
# (see scripts/figure_tick_audit.py). One layout pass per language of each
# figure with nothing painted, and it cannot change a written byte; the
# directory is under build/, which is gitignored.
FIGURE_TICK_DIR = build/figure-ticks
FIGURE_TICK_ENV = PHONOMETRY_FIGURE_TICK_AUDIT=$(FIGURE_TICK_DIR)

# `[full]` rather than a bare `-e .`: a development environment wants every
# optional path importable, numba included, so `make test-perf` can exercise
# the jitted kernel here the way the tests-perf job does in CI. numba stays out
# of requirements-dev.txt on purpose: the main test matrix installs that file,
# and numba caps numpy (`<2.6` today), so declaring it there would hold the
# matrix back from the next numpy the day it ships, which is the one thing the
# perf job's separate environment exists to prevent.
install: site-deps
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pip install -r requirements-dev.txt
	$(PYTHON) -m pip install -e ".[full]"

# The site's dependencies, which `make llms` needs as well as the site build:
# the llms files are written from the pages' Markdown copies, and the copies
# from the page sources by site/scripts/agent-md.mjs, which parses them with
# the same unified packages the site's MDX pipeline loads. Node 24 runs it (it
# loads two TypeScript data modules by stripping their types), and pnpm comes
# from corepack at the version site/package.json pins in `packageManager`.
site-deps:
	@node -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 24 ? 0 : 1)' 2>/dev/null || { \
		echo "make site-deps: Node 24 or newer is needed (found: $$(node --version 2>/dev/null || echo none)); install it from https://nodejs.org/ and run make again."; \
		exit 1; }
	@command -v corepack >/dev/null 2>&1 || { \
		echo "make site-deps: corepack is missing; it ships with Node 24, so reinstall Node or install it with npm install --global corepack."; \
		exit 1; }
	cd site && corepack enable && pnpm install --frozen-lockfile

lint:
	$(RUFF) check .
	$(RUFF) format --check .
	$(MYPY)

format:
	$(RUFF) check --fix .
	$(RUFF) format .

security:
	$(BANDIT) -r src

snyk:
	@echo "Running Snyk..."
	@if [ -f .env ]; then export $$(cat .env | xargs) && $(PNPM) exec snyk test --all-projects; else $(PNPM) exec snyk test --all-projects; fi

sonar:
	@echo "Running SonarQube Scanner..."
	@if [ -f .env ]; then export $$(cat .env | xargs) && $(PNPM) exec sonar-scanner; else $(PNPM) exec sonar-scanner; fi

graphs:
	# Clear the generated SVG/WebP first so a figure that is no longer produced
	# is actually removed (the generators only overwrite, never delete, so a
	# stale orphan would otherwise survive and slip past the staleness check).
	# Animations (*.gif/*.webm) come from the separate `animations` target and
	# are deliberately preserved.
	find .github/images -maxdepth 1 -type f \( -name '*.svg' -o -name '*.png' -o -name '*.webp' \) -delete
	# The language recording is per run, and the fragments accumulate: empty
	# the directory here so `make figure-language` cannot be answered by an
	# older, partial run.
	rm -rf $(FIGURE_LANGUAGE_DIR)
	# Same reasoning for the annotation measurement: it is per run, and a
	# leftover fragment would let `make figure-annotations` answer about a
	# figure this run never drew.
	rm -rf $(FIGURE_ANNOTATION_DIR)
	# And for the tick-label measurement.
	rm -rf $(FIGURE_TICK_DIR)
	# The committed figures are drawn on NumPy, whatever the shell asks for.
	env -u PHONOMETRY_COMPUTE $(FIGURE_ENV) $(FIGURE_LANGUAGE_ENV) $(FIGURE_ANNOTATION_ENV) $(FIGURE_TICK_ENV) $(PYTHON) scripts/generate_graphs.py
	$(FIGURE_ENV) $(FIGURE_LANGUAGE_ENV) $(PYTHON) scripts/generate_diagrams.py

# Every shaded region has to be visible against the page it is drawn on, on
# both themes; the staleness check cannot see that. Deliberately a target of
# its own rather than the tail of `graphs`: a contrast failure inside the
# generation step aborts it, and everything meant to run after generation
# (the staleness compare above all) is then skipped, so one illegible fill
# reads as "the figures could not be regenerated" instead of "this fill is
# invisible".
figure-contrast:
	$(PYTHON) scripts/check_figure_contrast.py

# A label mathtext cannot parse does not degrade into a worse label: generation
# raises and the figure is never written, which `check_figures` then reports as
# staleness -- sending the reader after a data change rather than a typo. This
# parses every `$...$` in the sources instead, in seconds, and covers labels no
# example exercises. It earns its place on a combination rather than a typo:
# `^{\prime}` is a good prime and `^{\prime}^{\prime}` is a double superscript
# matplotlib refuses, which is what a mechanical prime substitution makes of a
# double prime, and did make of three labels here.
mathtext:
	$(PYTHON) scripts/check_mathtext.py

# generate_api_docs copies the mathematics of a docstring to the site verbatim,
# and KaTeX reads what the docstring actually holds: `\\mathrm` is a line break
# with a `mathrm` after it, which it refuses, swallowing the rest of the block.
# The spelling is right in one kind of docstring and wrong in the other, so this
# reads the VALUE Python builds rather than the text of the file. It also
# refuses a bare command KaTeX will not take as a sub- or superscript (write
# |dL_n|_{\max}, not |dL_n|_\max), in the docstrings and in the hand-written
# pages. The site's own check catches both after a full build; this costs a
# second.
docstring-math:
	$(PYTHON) scripts/check_docstring_math.py

# Every helper that takes a `language` defaults to English, so a call that does
# not pass the caller's on raises nothing and puts an English string or decimal
# point into the Spanish figure. On a log frequency axis nothing repairs it:
# localize_axes skips that axis because its labels are fixed strings by then.
# This reads the calls, following each helper through the imports, a result's
# .plot() through the class of its receiver, and a **kwargs through what it can
# carry. Static and dependency-free.
language-forwarding:
	$(PYTHON) scripts/check_language_forwarding.py

# Matplotlib aliases seven artist properties, and since 3.3 a call that receives
# both spellings of one is a TypeError. A renderer that defaults its own colour
# with kwargs.setdefault("color", ...) therefore refuses every caller who wrote
# c= instead. style_default() defaults a property only when neither spelling is
# there; this reads the tree and holds every renderer to it.
plot-style-defaults:
	$(PYTHON) scripts/check_plot_style_defaults.py

# ISO 80000-1 groups long numbers in threes, and the standards this library
# reads print them that way, so the corpus writes 6.251 5 and 101 325. Written
# with an ordinary space a line break can fall inside the number and leave half
# of it on the next line, reading as two numbers. This asks for U+202F, and it
# knows the two shapes that are not groupings at all: an array's printed output
# and a value followed by its unit.
digit-grouping:
	$(PYTHON) scripts/check_digit_grouping.py

# ISO 80000-2 sets a subscript by what it is, so a glyph pair can honestly take
# both slopes: the z of the ISO 9613-2 barrier screening is a path-length
# difference and the z of the ISO 2631-5 dose is a direction, and both
# documents print D_z. The decision therefore belongs to the file, which opens
# with the standard it implements -- and inside one file two slopes for one
# symbol is a page contradicting itself. That is what this reads. It needs no
# dependencies and no generation run.
subscripts:
	$(PYTHON) scripts/check_subscript_slope.py

# ISO 80000-2 prints the mathematical constants upright, e = 2.718 281 828 ...
# beside pi, and an italic e is a variable. KaTeX and mathtext set a bare letter
# italic, so the exponential is upright only where the source writes
# \mathrm{e}, and the corpus had both, a few lines apart on one page. This
# reads every formula of the docstrings, the guides in both languages and
# the errata register, and the label source of every figure and plate, and
# fails on an exponent hung on an italic e. Static and dependency-free.
euler-number:
	$(PYTHON) scripts/check_euler_number.py

# The decimal marker, both ways round. English text writes the point, a value
# restated from a standard that prints a comma among them, and keeps the comma
# only where it transcribes the print (quotation marks, a block quote, the print
# field of an errata entry, the printed column of the conformance report): the
# English half reads every tracked file by its structure and fails on any other
# comma between digits (rules P9 and F58). The Spanish half is the blind spot of
# the save-time comma pass, which is guarded by `"$" not in s` and so leaves an
# English point in a Spanish label that carries mathematics anywhere: it reads
# the translation tables and fails on such a value (rule F29). `--labels` and
# `--english` run one half each.
decimal-comma:
	$(PYTHON) scripts/check_decimal_comma.py --strict

# The words of the Spanish tables, read for the marks a keyboard without the
# Spanish layout drops. Twenty-nine entries shipped as "Correccion", "medicion"
# and "aqui", and every other gate was green: the language gate saw translated
# strings and the figures matched their generator. This fails on a Spanish
# value carrying a form that is never correct without its accent or eñe, in the
# tables, in the labels of every published Spanish figure and in the example
# fiches whose builders ask for Spanish. It also holds the translation glossary,
# there and in the Spanish pages: «seno» for the waveform (the glossary's
# «sinusoide») and «incertidumbre extendida» (the GUM's «incertidumbre
# expandida») shipped in about fifty places with every gate green, and «media
# cuadrática», the quadratic mean, or «cuadrado medio» for the mean square
# («valor cuadrático medio») in two diagrams, two figures, two renderers, seven
# pages and an erratum, and «presupuesto», which is money, for a budget of
# decibels, absorption or error (a «balance») in sixteen pages and a diagram.
# «Cuadrado medio» passes only in a sentence of an analysis of variance, one
# that names the analysis, the mean square by its row, or the header of its
# table.
spanish-accents:
	$(PYTHON) scripts/check_spanish_accents.py

# The same defect read from the other end: not the labels a pass might miss but
# the ones it did miss, in the figures as committed. Three machines write the
# Spanish decimal comma (the library's localize_axes, format_frequency_axis
# where a caller hands it the language, and the save-time pass), and a panel
# none of them reached -- a zoom inset, a contour colorbar, the z of a 3-D
# array, a log axis of distances -- shipped `31.5` beside `52,4` with every
# gate green. This reads the committed SVGs, where matplotlib records the text
# it drew, and fails on a label that is a number with a point in it.
figure-decimal-point:
	$(PYTHON) scripts/check_figure_decimal_point.py

# A legend is an opaque plate placed by hand and sized by its longest label,
# which is a defect waiting to happen in a bilingual corpus: the Spanish label
# is routinely half again as long, so a box that clears the data in one
# language reaches back over it in the other, and the drawing passes every
# other gate while the reader loses a reading. This reads the committed SVGs
# for a plotted point under a legend frame, so it costs seconds and needs no
# `make graphs` first. Stdlib only.
figure-legends:
	$(PYTHON) scripts/check_figure_legends.py

# The other thing a legend can land on is a tick label, and a curve can too:
# the radial labels of a polar plot sit inside it on one ray, and an inset
# writes its labels over the data of the panel it sits in. The tick audit
# measures the labels of one axis against each other and the annotation audit
# measures the labels a generator places, so neither sees it. This reads the
# committed SVGs for a legend, a stroke or a marker over any tick label, with
# the clip each one is drawn through, and needs no `make graphs` first.
# Stdlib only.
figure-tick-clearance:
	$(PYTHON) scripts/check_figure_tick_clearance.py

# A label placed by hand can land on a tick label, on another label, or under
# a curve, a guide line or the spine a note runs out through, and the tick
# gate measures marks over a tick label but not a text, while the annotation
# audit leaves the plates out. This reads the committed SVGs, figures and
# plates alike, glyph by glyph, so a label turned on a 3-D plate is read along
# its own baseline, and fails on a text drawn over another or a stroke run
# across one; the leader of an annotation, the grid and a line behind a chip
# pass. Needs no `make graphs` first. Stdlib only.
figure-text-clearance:
	$(PYTHON) scripts/check_figure_text_clearance.py

# The corpus signs a negative number with U+2212, and three things still wrote
# the hyphen-minus: the polar angle formatter, which ignores
# axes.unicode_minus; a reading built with an f-string; and the plates, which
# set the characters they are given. This reads the string every committed
# SVG records beside its outlines, all four variants, and fails on a hyphen
# in front of a number that is not a designation, a range or an exponent.
# Stdlib only.
figure-minus-sign:
	$(PYTHON) scripts/check_figure_minus_sign.py

# The Python fences of a documentation page form one sequential example, and
# one shipped page used names its own figure block defined further down --
# while a same-named variable from a different room sat in scope, so reading
# top to bottom produced numbers that were not the annotated ones. This reads
# every page's fences in order and fails on a name no earlier fence defined,
# unless the page registers it as a reader-owned placeholder. Stdlib only.
fence-names:
	$(PYTHON) scripts/check_fence_names.py

# A link to the ISO catalogue or the IEC webstore carries only a number, and
# 96 of them opened another document or another edition than the one their
# page cites before this check. It holds every such link to the designation
# scripts/catalogue_ids.json pins for its number; `--refresh` pins a new one
# from the catalogues and is the only step that needs the network. Stdlib only.
catalogue-links:
	$(PYTHON) scripts/check_catalogue_links.py

# A private constant nothing reads is either a leftover or the trace of a check
# that was planned and never written; the sweep that added this found one of
# each. Stdlib only.
dead-constants:
	$(PYTHON) scripts/check_dead_constants.py

# A pytest.raises, pytest.warns or pytest.deprecated_call block passes on
# whatever call inside it raises or warns, so a block that also builds its
# input passes on a refusal from the builder. Ruff holds the block to one
# statement; this holds the statement to one call that could raise or warn, as
# SonarCloud does (S5778, S9088) once a pull request is already open. Stdlib
# only.
raises-blocks:
	$(PYTHON) scripts/check_raises_blocks.py

# A name a caller or the environment hands a reader can hold a named pipe, a
# device or a directory: opening a pipe waits for a writer that may never come,
# and reading a device never ends. Every reader in src opens a file through
# the shared check of _internal/json_input.py, or asks it before a reader of
# another library opens the name itself; this fails on a read that does
# neither. Run on the tree before the readers were moved onto the check it
# found fifteen. Stdlib only.
regular-file-reads:
	$(PYTHON) scripts/check_regular_file_reads.py

# np.asarray(x, dtype=np.float64) gives back the real part of a complex value
# with no more than a ComplexWarning, parses a text and reads a bytearray in a
# list as the codes of its characters; its complex twin parses the text too.
# Every caller's value the library converts goes through real_array or
# complex_array of _internal/validation.py, or a check of it on every path
# first; this fails on a conversion that does neither, and --census lists
# every conversion with what it reads (--source reads another copy of the
# library with its own checks). Run on the tree before the sweep it found
# 1049. Stdlib only.
real-conversions:
	$(PYTHON) scripts/check_real_conversions.py

# Every level is a ratio to an ISO 1683 reference value, and the package
# publishes them once, in phonometry.metrology.REFERENCE_VALUES. This
# fails on a reference value in src that is typed out again instead of read
# from the table, and on one that differs from it without naming the document
# it comes from. On the tree it was written against it found forty-three.
# Stdlib only.
reference-values:
	$(PYTHON) scripts/check_reference_values.py

# A margin of two readings that is 6 dB in decimal comes out either side of
# 6 dB in binary, so a verdict read straight off the comparison turns on the
# last bit. This fails on a computed decimal compared with a printed limit, or
# with zero, that is neither settled through phonometry._internal.boundary nor
# compared with a named slack, unless scripts/boundary_comparison_exemptions.tsv
# lists it with the reason it cannot sit on the limit. Stdlib only.
boundary-comparisons:
	$(PYTHON) scripts/check_boundary_comparisons.py

# np.asarray hands back the caller's own array when it is already of the asked
# type, so a result that keeps it shares memory with the caller, and the
# caller's next in-place edit changes a result already computed. A public
# record that can hold an array inherits phonometry._internal.frozen.OwnsArrays,
# which copies every array it is built with (an array a factory allocates and
# passes through handed_over is sealed instead of copied), so this fails on
# such a record that does not, and on a copy written around an array handed to
# one (the record makes it; a second one is waste). Then it follows every
# parameter through the package to the places an array is kept that make no
# copy of their own (object.__setattr__, a plain class's attributes, read_only
# calls) and fails on one that is not a copy (read_only_copy, for anything
# that is not such a record), and on any handed_over call it cannot prove is
# the only holder of a new array. A record a caller builds converts each list,
# tuple, array or dict it holds into one of its own; a field stored back as it
# was given, or wrapped by MappingProxyType without a copy, is no conversion.
# On the tree it was written against it found 349 places in 121 files, and
# then 428 records without the base. Stdlib only.
array-aliasing:
	$(PYTHON) scripts/check_array_aliasing.py

# A notebook displays the last expression of a cell whole, and a dataclass
# record with nothing else to show is its repr: every field, and every array
# as numpy prints it, in full up to a thousand values. A public record
# inherits phonometry._internal.display.RichDisplay (through OwnsArrays when
# it can hold an array, which counts only while OwnsArrays extends it), which
# gives Jupyter a table of its fields and IPython the same table as text, so
# this fails on a public record that does not, or that sets the table aside
# with a _repr_html_ or _repr_pretty_ of its own. On the tree it was written
# against, before the display, it found all 673 public records. Stdlib only.
record-display:
	$(PYTHON) scripts/check_record_display.py

# A multi-panel .plot() returns the axes it is handed, or a tuple of the axes
# it makes, and a polar plot returns a polar axes: the caller's ax, view or
# quantity decides which. Annotated as one union, the return makes every
# typed caller narrow what the call already fixed. This fails on a return
# that names one axes and several (a tuple, a list or an array of them) with
# no overload heads before it, on a head that returns such a union, and on a
# function that reaches a polar axes (making one, or calling a function that
# returns or reaches one) with no head that returns PolarAxes and a return
# that leaves it unsaid: a plain Axes, Any, or panels none of which is polar.
# A function of a number or an array of them is the same case: it fails on a
# return that names a single value and an array (float | NDArray, a grade or
# an array of grades) with no heads, and on a head that returns that union
# unless its siblings return the value alone and the array alone. So is a
# function that takes a Signal or an array and returns a record of the
# package or an array (Signal | ndarray, a TimeWeightedEnvelope or an array,
# a tuple of either): the record and the array each need a head; the method
# forms of the weighting filter, the EQ cascade and the time weighting had
# none while their functions did.
# Annotations are read through the package's aliases and imports, and a
# projection through the module constant that holds it. On the tree it was
# written against it found 74 such plots, one of which (_plot_one_quantity)
# it now exempts, and 108 functions of a number or an array, of which the
# reducers, the data-dependent ones and the private helpers behind the
# overloads stay exempt with their reasons. Stdlib only.
return-overloads:
	$(PYTHON) scripts/check_return_overloads.py

# A function that hands its levels to np.asarray takes a list, a tuple, an
# array of any dtype and a nested list, and annotated list[float] or
# NDArray[np.float64] it makes a type checker refuse most of them; list is
# invariant besides, so a list[int] is no list[float]. This fails on a public
# parameter that holds an array or a sequence of numbers and no ArrayLike
# while its body converts it (np.asarray and its kin, or a function of the
# package whose parameter is ArrayLike, followed through helpers six calls
# deep, through the local names and copies bound to it, and through a loop
# over a vararg or over a literal of parameters), on one converted item by
# item whose item type takes no sequence of numbers, on an overload head
# that takes such a parameter narrower, and on a public parameter that holds
# list, dict or set anywhere. Annotations are read through the package's
# aliases and imports. On the tree it was written against it found 559
# parameters of 313 functions and methods, 534 converted and 25 holding a
# list or a dict, two exempt label lists among them, which keep their
# reasons. It holds one number the same way: a count, a band fraction or a
# flag that reaches a validator taking a numpy integer (require_count,
# require_band_fraction, an isinstance check that lets one through) or
# np.bool_, or a public function that takes one, admits np.integer[Any] or
# np.bool_, a record field kept as given included, and so does a whole number
# a scalar check such as require_scalar reads; a value handed to a record's
# generated constructor is followed into its __post_init__, and from there
# into a function handed the record and the field's name
# (_hold_cells(self, "ix", "iy")); an item a body unpacks or indexes
# (ny, nx = shape; shape[0]) answers to the annotation's items, and an element
# of an item it unpacks (ix, iy = entry) to the elements of its items; a field
# a caller-built record stores is admitted by its constructor or listed in
# CONSTRUCTOR_EXEMPT, and a store that gives the field back as it was given,
# itself or wrapped by MappingProxyType, read_only or cast, converts nothing; a
# mapping keyed by float stands beside one keyed by int; and fs, fraction and
# the other scalar quantities of the vocabulary keep one family of numbers
# across the API, each exception in FAMILY_EXEMPT with its reason. On the tree
# before that part it found 231 counts, band fractions and flags, 43 counts a
# scalar check read as one number, 11 mappings and 40 sample rates; once it
# followed a field handed by its name with its record, the ten cell indices
# of the FDTD sources and the plane-wave offset; and once it read unpacked and
# indexed items, the probes of FDTD2D.plot_geometry and the target pair of
# room.shaped_sweep_signal. Stdlib only.
parameter-annotations:
	$(PYTHON) scripts/check_parameter_annotations.py

# numpy gives np.ndarray, np.dtype and its abstract scalar types (np.floating,
# np.integer, np.number and the others) default type arguments only from 2.3,
# and the package runs on 2.0.2. Below 2.3 a type checker reads a bare
# np.ndarray as ndarray[Unknown, Unknown] and a bare np.floating as
# floating[Unknown], so every public name annotated with one is partly
# unknown to it, and mypy reports a [type-arg] error for each. The package
# wrote 3000, and pyright's --verifytypes read 86.9% of its public names as
# known at NumPy 2.1.0. This fails on a numpy array or abstract scalar type
# written without the type arguments it takes below 2.3, in any type
# expression of src/phonometry (parameters, *args and **kwargs, returns,
# annotated assignments and dataclass fields, type aliases, the bounds of a
# type parameter and the type handed to cast, TypeVar and NewType), read
# through the imports of the module and of each function around it and the
# package's own re-exports, a string annotation included. An array whose
# dtype is left open (NDArray[Any]) and np.generic are listed for review and
# never fail. Stdlib only.
bare-array-annotations:
	$(PYTHON) scripts/check_bare_array_annotations.py

# A pressure of 101 325 and a pressure of 101.325 are both legitimate values
# in this tree, so a bare `pressure` loses its unit the moment a caller types
# a number. This holds every public pressure, temperature and humidity to a
# name that ends in its unit, or in a suffix that says it carries none, holds
# every published constant that is a single number, and every published table
# whose name says a quantity, to the same rule, and refuses a unit spelled the
# way the tree retired (_seconds, _degrees, _km_h, _db_s, _knots, an _h that
# means hours) on any public name. Needs the package importable: the surface
# it checks is the one a caller reaches.
parameter-units:
	$(PYTHON) scripts/check_parameter_units.py

# The library is written in American English, and an identifier is where the
# spelling stops being style: a caller types it. This holds every public module
# path, name, parameter, field and enum member, and every value a caller types
# (a Literal choice, a default, an enum value, a key of a published table, a
# string of a published tuple), to the American spelling (center, program,
# fiber, story, vapor, modeling, normalized...), and in situ to in_situ. The
# -ise, -yse, -our, -tre and -bre endings are read as whole families.
# catalogue is the one British form kept, and a string a source prints is
# exempt by location. Needs the package importable, for the same reason
# parameter-units does.
identifier-spelling:
	$(PYTHON) scripts/check_identifier_spelling.py

# A choice typed `str` takes any string a caller types, and a misspelling
# surfaces only when the call runs, if at all. This holds every public
# parameter and record field that the code treats as one of a fixed set of
# strings (a validator, an `in` against strings, a lookup by key, two quoted
# options in its docstring, or the same parameter handed on to one that does)
# to a `Literal` of its options; a string open by its nature is listed with its
# reason. Each Literal choice reaches require_choice on every path, and a
# choice written in several parts (a single name, each key and each value of
# Boundary | Mapping[Side, Boundary | float]) in each of them, and no Literal
# lists a value every call refuses, whatever the other arguments. Needs the
# package importable, for the same reason parameter-units does.
choice-literals:
	$(PYTHON) scripts/check_choice_literals.py

# A published table is shared by the whole process, and a dict behind a
# `Mapping` annotation or a writeable array lets one caller change a printed
# number for every caller after it. This holds every value reachable from a
# public name to immutable containers all the way down. Needs the package
# importable, for the same reason parameter-units does.
frozen-constants:
	$(PYTHON) scripts/check_frozen_constants.py

# A number transcribed from a book is only checkable if the next reader can
# open the same page, and nothing used to require that a published value say
# which one. This holds every record carrying a `source` to the grammar the
# errata registry uses, and every table transcribed from a book or a paper to a
# banner that names both its PDF page and its printed folio. Needs the package
# importable, for the same reason parameter-units does.
published-sources:
	$(PYTHON) scripts/check_published_sources.py

# A catalogue nobody can see is a catalogue nobody has. Every PUBLISHED_*
# mapping the package exposes has to reach /reference/catalogues/, which is the
# only place a reader who is not reading Python meets these rows at all. When
# this was first run it found six, two of them years old. Needs the package
# importable, like the two guards above it.
published-catalogues:
	$(PYTHON) scripts/check_published_catalogues_reach_the_page.py

# The solids catalogue holds the same material from up to four books, and two
# densities that disagree are a digit somebody typed wrong: every density the
# script does not already accept agrees across these tables to within 2.6 per
# cent. It puts the books side by side and fails above 8 per cent, so a real
# spread passes without a word, while reporting the moduli and speeds, which do
# disagree by thirty per cent without anybody being wrong. Needs the package
# importable, for the same reason published-sources does.
solid-agreement:
	$(PYTHON) scripts/check_solid_agreement.py

# The other half of the same idea, over every catalogue rather than the solids
# alone: where two books print one material and credit one study for it, they
# are two readings of one measurement and cannot exclude each other. Agreement
# is an overlap and not an equality, because a book that prints an interval and
# a book that prints a value inside it are saying the same thing at two
# resolutions. Needs the package importable.
shared-sources:
	$(PYTHON) scripts/check_shared_sources.py

# A conformance row that computes the expected value itself is comparing a
# formula with a second copy of it, and reports Pass whatever the library does.
# This resolves what each row reaches, through its helpers and whatever name
# the module's imports gave the library, and fails on one that reaches nothing
# and does not say why in ORACLE_ONLY. Stdlib only.
conformance-rows:
	$(PYTHON) scripts/check_conformance_rows.py

# Refuse a conformance row that rounds the value it judges or adds a slack to
# its limit (T29).
conformance-rounding:
	$(PYTHON) scripts/check_conformance_rounding.py

# Refuse a conformance row that does not say where its limit comes from, or
# says it in a word its tolerance contradicts (T30). Reads the committed
# artefact. Stdlib only.
conformance-basis:
	$(PYTHON) scripts/check_conformance_basis.py

# The artefact's closed vocabularies (verdict, comparison shape, tolerance
# mode, document kind, relation) are stated three times: the Python enums that
# produce them, the Zod schema that validates the artefact into the site, and
# the label maps that word two of them in English and Spanish. A value added to
# the first and missing from the second stops the site build on every row that
# carries it; missing from the third it prints untranslated. This compares the
# three, both ways, so a vocabulary that grows or shrinks moves everywhere at
# once. Stdlib only.
conformance-vocabulary:
	$(PYTHON) scripts/check_conformance_vocabulary.py

# The Spanish variant of a figure is the English one with its strings looked
# up in a table at save time, so a string nobody added to the table ships in
# English inside `X_es.svg` and every other gate stays green: the page is
# Spanish, the figure in it is not. This reads what the generation run above
# wrote down and fails on any untranslated string the committed baseline does
# not already record -- and on a baseline line that is no longer true. Needs a
# `make graphs` first; it is answering about that run, not about the tree.
figure-language:
	$(PYTHON) scripts/check_figure_language.py --audit $(FIGURE_LANGUAGE_DIR)

# A label drawn across a curve with nothing behind it is hard to read, and a
# label something is painted over cannot be read at all. No other gate can see
# either: the figure matches its generator, its colours pass the contrast
# checks, and `svg.fonttype = "path"` means the committed file has no text node
# to look for the label in. The generation run above counts, for every label of
# both language editions, how many of its glyph pixels a stroke paints under
# them and how many never reach the page; this fails on any at or above the
# calibrated threshold and prints the band below it for a person to judge.
# Needs a `make graphs` first; it is answering about that run, not about the
# tree.
figure-annotations:
	$(PYTHON) scripts/check_figure_annotations.py --audit $(FIGURE_ANNOTATION_DIR)

# A band axis set by hand on a logarithmic scale keeps matplotlib's own minor
# labels between the bands unless the minor formatter is cleared, and an axis
# that should read "125 250 500" reads "2 × 10²50 4 × 10²500". Nothing else
# sees it: the figure matches its generator, the annotation audit measures the
# labels a generator places and not the ones an axis draws, and the committed
# file has no text node to find a tick in. The generation run above measures
# every axis of both language editions; this fails on minor labels left to
# the scale beside major ticks set by hand, and on any two labels of one axis
# that touch. Needs a `make graphs` first; it is answering about that run, not
# about the tree.
figure-ticks:
	$(PYTHON) scripts/check_figure_ticks.py --audit $(FIGURE_TICK_DIR)

# What to run locally before committing a figure change: regenerate, then
# verify legibility and staleness the way CI does, each as its own step.
# Recipe lines rather than prerequisites: prerequisites are free to run
# concurrently under `make -j`, which would let the contrast checker parse the
# SVGs while the generators are still deleting and rewriting them.
figures:
	# First, because it reads the sources and costs seconds: a label that
	# cannot parse aborts the generation below, and finding that out from the
	# traceback of a four-hundred-figure run is the slow way round.
	$(MAKE) mathtext
	$(PYTHON) scripts/check_decimal_comma.py --labels
	$(MAKE) graphs
	$(MAKE) figure-contrast
	$(MAKE) figure-language
	$(MAKE) figure-annotations
	$(MAKE) figure-ticks
	$(MAKE) figure-decimal-point
	$(MAKE) figure-legends
	$(MAKE) figure-tick-clearance
	$(MAKE) figure-text-clearance
	$(MAKE) figure-minus-sign
	$(PYTHON) scripts/check_figures.py

# Regenerate the Tier-1 documentation animations (WebM for the site, GIF for
# the GitHub docs). Kept out of `graphs`/CI because the ffmpeg encoding is slow
# and video is not byte-reproducible across platforms; run manually to refresh.
# The clips are binary and re-encoded whole whenever the code drawing one
# changes, and kept in this repository they made a clone of the code download
# gigabytes of old video. They live in jmrplens/phonometry-assets instead, in
# a checkout beside this one (or wherever PHONOMETRY_ASSETS_DIR in .env says),
# which this clones or fast-forwards. scripts/assets_dir.py is the one place
# that knows the path.
assets:
	$(PYTHON) -c "import sys; sys.path.insert(0, 'scripts'); import assets_dir; print(assets_dir.checkout_root(assets_dir.clips_dir()))" > .assets-checkout
	@dir=$$(cat .assets-checkout); rm -f .assets-checkout; \
	if [ -d "$$dir/.git" ]; then git -C "$$dir" pull -q --ff-only origin main && echo "$$dir is up to date"; \
	else git clone -q git@github.com:jmrplens/phonometry-assets.git "$$dir" && echo "cloned into $$dir"; fi

# The names the site serves the locked clips under, site/src/data/clip-names.json:
# the hash of each published WebM at the commit assets.lock records, read from
# the clips checkout (see `assets`). publish_assets.py writes it with the lock;
# this is for a lock edited by hand, or brought in by a rebase. docs.yml fails
# a pull request whose file does not match its lock. CHECK=1 only compares.
clip-names:
	$(PYTHON) scripts/clip_names.py $(if $(CHECK),--check)

# Renders into the assets checkout (see `assets`) and then publishes what it
# rendered: commits and pushes there, and writes the resulting commit into
# assets.lock here, so the code and the clips say which version goes with
# which. Still records language fragments into the same directory as `make
# graphs`, so `make figure-language` afterwards sees figures, plates and
# clips at once. PUBLISH=no renders without pushing, for a look. Before a
# clip is encoded, every frame of its four variants is held to the figure
# gates (see `animation-audit`): a finding stops the render, naming the clip,
# the variant, the frame and the finding, and nothing of the clip is encoded
# or published. ANIM=anim_<name> renders one clip; CLIP_ENCODER=av1_nvenc
# encodes on an NVIDIA GPU here (the default is SVT-AV1 on the CPU,
# publishable with SVT-AV1 4, the major the clips are calibrated on:
# `clip-ffmpeg` fetches the build the node image pins, to put first on
# PATH). With a host in PHONOMETRY_COMPUTE
# (PHONOMETRY_COMPUTE=cupy@nas make animations), the clips are rendered on
# that node (scripts/clip_transport.py), only the stale ones unless FORCE=1,
# and copied and stamped here as each comes back; FORCE=1 without a host
# there stops the run, as only a node run skips the fresh clips. With a GPU
# here (PHONOMETRY_COMPUTE=cupy), two clips render at a time, as on a node.
animations: assets
	$(FIGURE_LANGUAGE_ENV) $(PYTHON) scripts/generate_graphs.py --animations $(if $(ANIM),--anim $(ANIM)) $(if $(CLIP_ENCODER),--clip-encoder $(CLIP_ENCODER)) $(if $(FORCE),--force)
	@if [ "$(PUBLISH)" != "no" ]; then $(PYTHON) scripts/publish_assets.py; fi

# Whether the node in PHONOMETRY_COMPUTE can render the clips: its encoder,
# a software AV1 decoder, WebP, the pinned figure stack, the free memory of
# its GPU, and one NVENC frame or the SVT-AV1 the clips were calibrated for.
# Nothing is rendered.
clip-node-check:
	$(PYTHON) scripts/clip_transport.py --check $(if $(CLIP_ENCODER),--clip-encoder $(CLIP_ENCODER))

# The ffmpeg build the node image pins (docker/node/Dockerfile), for a CPU
# render of the clips on this machine (Linux on x86_64): downloaded once into
# ~/.cache/phonometry/ffmpeg/<sha256>, checked against the pinned SHA-256,
# cut to ffmpeg and ffprobe, and its directory printed, for
#   ffmpeg_dir="$(make -s clip-ffmpeg)" && PATH="$ffmpeg_dir:$PATH" make animations
# A fetch that fails says why in one line and exits 1, so the && stops there
# and nothing runs with an empty entry on PATH.
clip-ffmpeg:
	@$(PYTHON) scripts/node_ffmpeg.py fetch

# The clips are never regenerated in CI, so nothing else can tell that the
# code drawing one has moved since the clip was published -- which is how
# twelve of them kept an ASCII hyphen in their Spanish tick labels for months
# after that was repaired. Each render stamps a fingerprint of the code that
# drew the clip; this recomputes them from the sources (no rendering, a couple
# of seconds) and names every clip whose fingerprint has moved. Locally it
# looks in the assets checkout for the files; CI hands it a manifest instead.
animation-freshness:
	$(PYTHON) scripts/check_animation_freshness.py

# Every published clip is AV1 in WebM, written by the encoder its manifest
# line names (scripts/check_clip_codecs.py), read with the ffprobe on PATH.
# Runs where the clips are: after a render, before publishing; CI never
# fetches them.
clip-codecs:
	$(PYTHON) scripts/check_clip_codecs.py

# The gates above read the committed SVGs for a label a line strikes through
# or a later fill paints over, a mark over a tick label, a legend or a label's
# chip over a datum, a fill or a line the page swallows, a hyphen for a minus
# and a Spanish decimal point. A clip has no committed drawing for them to
# read, and the EPNL flyover clip shipped its "microphone" label struck
# through by the ground line. So every render draws each frame of a clip as
# the SVG the figures are saved as, in the order the animation draws it, and
# holds its four variants to those gates before any of them is encoded
# (scripts/clip_frame_audit.py). This target runs the same inspection without
# the render: every frame of every clip in its four variants, no video, no
# fingerprint stamped, nothing published, and every finding listed with the
# frames it holds over. ANIM=anim_<name> inspects one clip; the field clips
# step their simulation; with a host in PHONOMETRY_COMPUTE the inspection
# runs on that node. No CI job runs it,
# because CI cannot render a clip: the freshness check fails a change to a
# clip's drawing code (scripts/figures, the phonometry._plot helpers it draws
# with, and the encode path of phonometry.io) until the clip is rendered
# again, and the render runs this audit. A change to the audit or to a
# checker moves no fingerprint: run this over every clip after one.
animation-audit:
	$(FIGURE_ENV) $(PYTHON) scripts/generate_graphs.py --animations --audit-only $(if $(ANIM),--anim $(ANIM))

# Re-extract only the deferred-loading poster stills (anim_*_poster.webp) from
# the published animation WebMs, without the slow clip re-encode, and publish
# them the same way `animations` does. Posters are lossy WebP at the quality
# scripts/figures/media.py fixes, and live with the clips, outside the figure
# pipeline (`graphs` deletion and the check_figures.py staleness compare).
posters: assets
	$(PYTHON) scripts/generate_graphs.py --posters
	@if [ "$(PUBLISH)" != "no" ]; then $(PYTHON) scripts/publish_assets.py; fi

# Regenerate the brand mark and every icon derived from it (.github/brand and
# the site's favicon, touch icon and PWA icons). Deliberately outside `graphs`:
# that target wipes .github/images first, and these are design assets rather
# than computed figures, so they are refreshed only when the mark changes.
brand:
	$(PYTHON) scripts/generate_brand.py

# llms.txt and the GitHub edition under docs/, from the site's own pages, in
# one run of agent-md.mjs: it dumps the English routes and the Markdown copy of
# every page the llms files carry, without the two dated header lines llms.txt
# does not state, and writes every page of the edition (docs/<route>.md) from
# its source; generate_llms.py then writes the index from the dump, and adds
# every shard name it writes to site/src/data/llms-shards.json. The shards
# and llms-full.txt carry those dates, so the site build writes them
# (site/package.json `prebuild`) and they are not committed. The run fails
# before it writes when docs/README.md, which is kept by hand, does not link
# every page of the edition.
llms: site-deps
	cd site && node scripts/agent-md.mjs --dump ../build/agent-md --undated --docs ../docs
	$(PYTHON) scripts/generate_llms.py --pages build/agent-md

# Regenerate README_PYPI.md (the PyPI long description) from README.md:
# theme-aware <picture> elements collapse to their light <img> fallback and
# animated GIFs to poster stills, because PyPI strips <picture>/<source>.
# The packaging tests fail if the committed file drifts.
pypi-readme:
	$(PYTHON) scripts/generate_pypi_readme.py

# Run every Python snippet the guides print, in both languages and in the files
# of docs/ written by hand, hold each output comment to what its print wrote, hold the two
# languages to the same API and reject a block that shadows a name it imported
# (see the doc-snippets job in python-app.yml). `make snippets-static` skips
# the execution and output passes, which are the slow half.
snippets:
	$(PYTHON) scripts/check_doc_snippets.py

snippets-static:
	$(PYTHON) scripts/check_doc_snippets.py --static

# Catch a paragraph that wraps onto a "-" or a ">", which CommonMark reads as a
# new block and which then either takes the site build down or publishes a
# quoted block in the middle of a sentence (see the markdown-hazards step of
# the guards-prose job in python-app.yml).
hazards:
	$(PYTHON) scripts/check_markdown_hazards.py

# Refuse an install command that leaves its extras unquoted, which zsh reads
# as a glob and stops on before pip runs. Stdlib only.
quoted-extras:
	$(PYTHON) scripts/check_quoted_extras.py

# Where a fence of a page closes is decided once, the way CommonMark decides
# it, in scripts/markdown_fences.py and in its JavaScript twin for the site,
# site/src/lib/markdown-fences.mjs. This fails on a script or a piece of the
# site's code that works it out by itself (a flag flipped on three backticks, a
# slice compared with a marker, a regular expression for one), which is how
# eight readers each came to read a fence shown inside another fence inside
# out. Stdlib only.
fence-readers:
	$(PYTHON) scripts/check_fence_readers.py

# Where an inline code span opens and closes is decided in
# scripts/markdown_spans.py, as CommonMark decides it, and in
# site/scripts/shared/markdown-spans.mjs for the site's scripts. This fails on
# a script or a piece of the site's code that reads a span with a pattern of
# its own (a backtick, anything but a backtick, a backtick), which misreads a
# span of two backticks, an escaped backtick and a span that holds a
# backslash. Stdlib only.
span-readers:
	$(PYTHON) scripts/check_span_readers.py

# Refuse an em dash in the prose the project publishes: the pages, the
# CHANGELOG, the README, the docstrings the API reference is drawn from and the
# text drawn into the figures (rule P6). Stdlib only.
em-dashes:
	$(PYTHON) scripts/check_em_dashes.py

# Catch a C0 control character in a text file. A form feed in a raw docstring
# is what \frac looks like once the backslash and the f have been eaten, and
# the published formula then loses its fraction with nothing reporting it.
control-characters:
	$(PYTHON) scripts/check_control_characters.py

# Every "we cover X" / "we do not cover Y" the guides declare, one line each,
# read off the <Scope>/<ScopeClaim> markup. Not a gate: it is the list an audit
# holds against the library, and its not-covered half is a backlog with the
# reasoning already attached. Add `--html site/dist` after a build to read the
# rendered pages instead, which also checks the components emitted what the
# pages asked for.
claims:
	$(PYTHON) scripts/list_coverage_claims.py

# Fail when a public name has no row in the curated API quick table,
# docs/reference/api/index.md. It imports the package.
api-reference:
	$(PYTHON) scripts/check_api_reference.py

# Regenerate the committed Starlight API reference (site/src/content/docs/
# reference/api + site/src/generated/api-sidebar.mjs) from the source
# docstrings. CI fails if this drifts (see the api-docs step of the
# guards-package job in python-app.yml).
api-docs:
	$(PYTHON) scripts/generate_api_docs.py

# Hold every entry of docs/ERRATA.md to the page it cites: the evidence is the
# printed page, not the text a PDF extracts from it. Stdlib only.
errata-evidence:
	$(PYTHON) scripts/check_errata_evidence.py

# Transplant docs/ERRATA.md and docs/ERRATA.es.md into their Starlight pages:
# one page per document family under site/src/content/docs/{,es/}reference/errata/,
# and the index there, below the hand-written introduction it keeps. It writes
# nothing and fails when a family corrects a work no page cites, which the
# bibliography then cannot name (rule F59). CI fails on that, and if the pages
# drift (see the `site-reports` step of the guards-prose job in python-app.yml).
site-reports:
	$(PYTHON) scripts/generate_site_reports.py

# Dump the published catalogues (solids, porous materials, fluids) into the
# module the site imports at build time. The rows live in the package and the
# loader adds what follows from them, so the page shows what the library holds
# rather than a second reading of the same books. CI runs the --check form and
# fails if the committed module drifts (see the `catalogue-data` step of the
# guards-package job in python-app.yml).
catalogue-data:
	$(PYTHON) scripts/generate_catalogue_data.py

# Write the JSON Schema of a catalogue file (every published row class) into
# site/public/schemas/, where the site serves it for an editor to complete a
# catalogue file with. CI runs the --check form and fails if the committed
# file drifts from a fresh run (see the `catalogue-schema` step of the
# guards-package job in python-app.yml).
catalogue-schema:
	$(PYTHON) scripts/generate_catalogue_schema.py

# Lighthouse over a fixed sample of built pages, against a local preview
# server (BASE_URL overrides for the live site; `-- --desktop` for desktop
# throttling). Needs `pnpm build` in site/ first; summary on stdout, JSON
# reports in site/lighthouse-results/ (gitignored).
lighthouse:
	cd site && pnpm run lighthouse

# Regenerate the committed example .report() fiches under .github/reports/,
# which the documentation links to as rendered normative-report examples. CI
# fails if this drifts (see the `reports` job in python-app.yml). The compare
# is tolerance-aware rather than a byte diff, for the same reason the figures'
# is: the embedded vector plot differs by ~1 ULP across CPUs. See
# scripts/check_reports.py.
#
# Renders into a scratch directory and swaps it in only once the whole set is
# written. Clearing the output first, which is how this used to work, means a
# generator that dies halfway leaves the working tree stripped of the committed
# examples and the maintainer reaching for `git checkout`. The clearing itself
# has to stay, because the generator only overwrites and never deletes, so a
# fiche that is no longer produced would survive as a stale orphan and slip
# past the staleness check; it just belongs after a successful run rather than
# before an attempted one. The trap covers the interrupted run the same way.
reports:
	set -e; \
	tmp=$$(mktemp -d .github/reports.tmp.XXXXXX); \
	old=$$(mktemp -d .github/reports.old.XXXXXX); \
	trap 'if [ -d "$$old"/current ]; then rm -rf .github/reports; mv "$$old"/current .github/reports; fi; rm -rf "$$tmp" "$$old"' EXIT INT TERM HUP; \
	$(FIGURE_ENV) $(PYTHON) scripts/generate_reports.py --output-dir "$$tmp"; \
	[ -n "$$(ls -A "$$tmp")" ] || { echo "no fiche was generated" >&2; exit 1; }; \
	mv .github/reports "$$old"/current; \
	mv "$$tmp" .github/reports; \
	mv "$$old"/current "$$old"/replaced; \
	rm -rf "$$old"

# Regenerate the committed numerical conformance evidence, then bring every
# count quoted from it into line. The chain is: the checks write
# docs/conformance.json, docs/CONFORMANCE.md is rendered from that document, and
# the counts quoted in prose are read from it too.
#
# The artefact is rewritten only when a fresh run differs from it by more than
# the numeric tolerance, so a value that wobbles in its last digit across BLAS
# builds leaves the committed bytes alone - which is what lets the Markdown keep
# a byte diff, being a pure function of bytes that are themselves committed.
#
# The --file-header flag prepends the "do not hand-edit" note, and --output has
# the script write the file itself with line feeds: printed through a redirect,
# the report took a carriage return before every line feed on Windows. The badges step
# redraws the verdict marks and the summary banner under .github/badges from the
# same artefact, so the count on the banner is always the tree's own; it is
# deliberately not under `graphs`, which empties .github/images of SVGs before
# every figure run. The claims step rewrites the counts in the prose that has no
# build step to interpolate them through (.zenodo.json, the files of docs/
# written by hand, the site frontmatter); the Astro page bodies import them
# from site/src/data/conformance-stats.mjs and need nothing. The last two steps
# are the read-only validations CI also runs: the artefact against itself, and
# its vocabularies against the site that has to accept and word them. CI fails
# if any output drifts (see the `conformance` step of the guards-package job
# in python-app.yml).
conformance:
	$(PYTHON) scripts/conformance_report.py --file-header --output docs/CONFORMANCE.md
	$(PYTHON) scripts/conformance_badges.py
	$(PYTHON) scripts/check_conformance_claims.py --write
	$(PYTHON) scripts/check_conformance_artifact.py
	$(PYTHON) scripts/check_conformance_basis.py
	$(PYTHON) scripts/check_conformance_vocabulary.py

# Optional convenience: install a git pre-commit hook that regenerates
# docs/CONFORMANCE.md when the library source or the report generator changes.
# The CI staleness check is the enforcement; this only saves a round-trip.
install-hooks:
	@mkdir -p .git/hooks
	@cp hooks/pre-commit .git/hooks/pre-commit
	@chmod +x .git/hooks/pre-commit
	@echo "Installed .git/hooks/pre-commit (regenerates docs/CONFORMANCE.md when src/scripts change)."

# Pin every numerical thread pool to one thread so the pytest-xdist workers
# (one per core) do not each spawn a nested BLAS/OpenMP pool and oversubscribe
# the CPU. With one worker per core already saturating the machine, nested
# threads only add contention: measured ~25% faster wall-clock and ~40% less
# total CPU on this suite. (PYTHONHASHSEED is deliberately left unset here so
# the tests still exercise randomised hash/set ordering.)
TEST_ENV = OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
	NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMBA_NUM_THREADS=1

# -n auto fans the suite out across all CPU cores via pytest-xdist (workers are
# separate processes; pytest-cov combines their coverage data automatically).
test:
	$(TEST_ENV) $(PYTHON) -m pytest -n auto tests/

coverage:
	$(TEST_ENV) $(PYTHON) -m pytest -n auto --cov=src/phonometry --cov-report=term-missing tests/

# The jitted kernel, which the plain `test` target never reaches: conftest.py
# disables the JIT by default so coverage can trace inside the kernels, and
# `NUMBA_DISABLE_JIT=0` is what the tests-perf job in CI sets to exercise the
# compiled path. This target is that job, run here. It needs the optional
# extra: `pip install numba` (deliberately outside requirements-dev, since
# numba caps numpy and the main matrix must stay free to move ahead of it).
test-perf:
	$(TEST_ENV) NUMBA_DISABLE_JIT=0 $(PYTHON) -m pytest -n auto tests/

# The CuPy proof in gpu-parity.lock, run where CuPy and an NVIDIA GPU are
# (docker/node/Dockerfile builds such an environment). Rerun it after any
# change to the engines, fdtd.py, elastic_fdtd.py and _backends.py under
# src/phonometry/simulation/, or to scripts/engine_scenarios.py:
# tests/simulation/test_gpu_parity_lock.py fails until the lock carries their
# new fingerprint. src goes first on the path, so the engine measured is this
# checkout's and not an installed one; the script refuses any other.
gpu-parity:
	PYTHONPATH=src $(TEST_ENV) $(PYTHON) scripts/gpu_parity.py --write

# The node image a remote simulation runs in (docker/node/Dockerfile), built
# on the node itself over ssh: HOST names an entry of the hosts file whose
# runner is docker, and the image is tagged with that entry's image. TARGET=cpu
# builds it for a node without an NVIDIA GPU (the default is gpu). src goes
# first on the path, so the hosts reader and the bootstrap are this checkout's.
node-image:
	PYTHONPATH=src $(PYTHON) scripts/node_image.py --host "$(HOST)" --target "$(or $(TARGET),gpu)"

# The FDTD engines' NumPy numbers as golden digests (engine-digests.json). The
# bits depend on the environment the file records (the C library's libm and
# NumPy's SIMD dispatch), and the committed file is the one the engine-digests
# CI job measured: when a change is meant to move what the engines compute,
# take that job's artifact with `make engine-digests RUN=<run id>`. Without
# RUN this measures here and compares, on NumPy whatever PHONOMETRY_COMPUTE
# says and with NumPy's AVX-512 kernels switched off as in that job; where the
# environment differs from the file's, a moved digest may be that alone.
engine-digests:
	@if [ -n "$(RUN)" ]; then \
		rm -rf build/engine-digests && \
		gh run download "$(RUN)" -n engine-digests-measured -D build/engine-digests && \
		cp build/engine-digests/engine-digests.measured.json engine-digests.json; \
	else \
		env -u PHONOMETRY_COMPUTE NPY_DISABLE_CPU_FEATURES="$$(PYTHONPATH=src $(PYTHON) scripts/engine_digests.py --avx512-features)" PYTHONPATH=src $(PYTHON) scripts/engine_digests.py; \
	fi

# pyright --verifytypes on the package as a user installs it: a wheel built
# here, in an environment of its own beside the pyright requirements-dev.txt
# pins, where pyright reads the installed package rather than src/. It fails
# below a type completeness of 100%, as the type-completeness step of CI's
# built-package job does on the release's own build of the wheel. setuptools
# stages the build in build/lib, which is cleared first so a module deleted
# since cannot ride along.
TYPE_COMPLETENESS_DIR = build/type-completeness
type-completeness:
	rm -rf $(TYPE_COMPLETENESS_DIR) build/lib build/bdist.*
	$(PYTHON) -m pip wheel --no-deps --wheel-dir $(TYPE_COMPLETENESS_DIR)/dist .
	$(PYTHON) -m venv $(TYPE_COMPLETENESS_DIR)/user
	grep -E '^pyright\[nodejs\]==' requirements-dev.txt | cut -d' ' -f1 > $(TYPE_COMPLETENESS_DIR)/pyright-pin.txt
	$(TYPE_COMPLETENESS_DIR)/user/bin/python -m pip install $(TYPE_COMPLETENESS_DIR)/dist/phonometry-*.whl -r $(TYPE_COMPLETENESS_DIR)/pyright-pin.txt
	PATH="$(CURDIR)/$(TYPE_COMPLETENESS_DIR)/user/bin:$$PATH" VIRTUAL_ENV="$(CURDIR)/$(TYPE_COMPLETENESS_DIR)/user" \
		pyright --verifytypes phonometry --ignoreexternal

# The guards of each group of Python CI, as its job runs them: the same
# commands, in the same order, and each one runs whatever another reports, so
# one run names every guard that fails. They read the tree and write nothing;
# the gates that regenerate a committed file and diff it (make conformance,
# make api-docs, make llms) stay targets of their own. A test holds each list
# to its job (tests/test_repository_config.py). guards-package imports the
# package; the other two run on the standard library.
guards-prose:
	@failed=""; \
	$(PYTHON) scripts/check_errata_evidence.py || failed="$$failed errata-evidence"; \
	$(PYTHON) scripts/generate_site_reports.py --check || failed="$$failed site-reports"; \
	$(PYTHON) scripts/check_catalogue_links.py || failed="$$failed catalogue-links"; \
	$(PYTHON) scripts/check_euler_number.py || failed="$$failed euler-number"; \
	$(PYTHON) scripts/check_control_characters.py || failed="$$failed control-characters"; \
	$(PYTHON) scripts/check_plot_style_defaults.py || failed="$$failed plot-style-defaults"; \
	$(PYTHON) scripts/check_subscript_slope.py || failed="$$failed subscript-slope"; \
	$(PYTHON) scripts/check_markdown_hazards.py || failed="$$failed markdown-hazards"; \
	$(PYTHON) scripts/check_docstring_math.py || failed="$$failed docstring-math"; \
	$(PYTHON) scripts/check_quoted_extras.py || failed="$$failed quoted-extras"; \
	$(PYTHON) scripts/check_fence_names.py || failed="$$failed fence-names"; \
	$(PYTHON) scripts/check_span_readers.py || failed="$$failed span-readers"; \
	$(PYTHON) scripts/check_spanish_accents.py || failed="$$failed spanish-accents"; \
	$(PYTHON) scripts/check_fence_readers.py || failed="$$failed fence-readers"; \
	$(PYTHON) scripts/check_digit_grouping.py || failed="$$failed digit-grouping"; \
	$(PYTHON) scripts/check_decimal_comma.py --english --strict || failed="$$failed decimal-comma"; \
	$(PYTHON) scripts/check_em_dashes.py || failed="$$failed em-dashes"; \
	$(PYTHON) scripts/check_language_forwarding.py || failed="$$failed language-forwarding"; \
	if [ -n "$$failed" ]; then echo "failed:$$failed" >&2; exit 1; fi

guards-source:
	@failed=""; \
	$(PYTHON) scripts/check_conformance_rows.py || failed="$$failed conformance-rows"; \
	$(PYTHON) scripts/check_conformance_rounding.py || failed="$$failed conformance-rounding"; \
	$(PYTHON) scripts/check_reference_values.py || failed="$$failed reference-values"; \
	$(PYTHON) scripts/check_dead_constants.py || failed="$$failed dead-constants"; \
	$(PYTHON) scripts/check_raises_blocks.py || failed="$$failed raises-blocks"; \
	$(PYTHON) scripts/check_record_display.py || failed="$$failed record-display"; \
	$(PYTHON) scripts/check_bare_array_annotations.py || failed="$$failed bare-array-annotations"; \
	$(PYTHON) scripts/check_regular_file_reads.py || failed="$$failed regular-file-reads"; \
	$(PYTHON) scripts/check_return_overloads.py || failed="$$failed return-overloads"; \
	$(PYTHON) scripts/check_boundary_comparisons.py || failed="$$failed boundary-comparisons"; \
	$(PYTHON) scripts/check_real_conversions.py || failed="$$failed real-conversions"; \
	$(PYTHON) scripts/check_array_aliasing.py || failed="$$failed array-aliasing"; \
	$(PYTHON) scripts/check_parameter_annotations.py || failed="$$failed parameter-annotations"; \
	if [ -n "$$failed" ]; then echo "failed:$$failed" >&2; exit 1; fi

guards-package:
	@failed=""; \
	$(PYTHON) scripts/check_solid_agreement.py || failed="$$failed solid-agreement"; \
	$(PYTHON) scripts/check_published_catalogues_reach_the_page.py || failed="$$failed published-catalogues"; \
	$(PYTHON) scripts/check_conformance_artifact.py || failed="$$failed conformance-artifact"; \
	$(PYTHON) scripts/check_conformance_basis.py || failed="$$failed conformance-basis"; \
	$(PYTHON) scripts/check_conformance_vocabulary.py || failed="$$failed conformance-vocabulary"; \
	$(PYTHON) scripts/generate_catalogue_schema.py --check || failed="$$failed catalogue-schema"; \
	$(PYTHON) scripts/generate_catalogue_data.py --check || failed="$$failed catalogue-data"; \
	$(PYTHON) scripts/check_shared_sources.py || failed="$$failed shared-sources"; \
	$(PYTHON) scripts/check_frozen_constants.py || failed="$$failed frozen-constants"; \
	$(PYTHON) scripts/check_published_sources.py || failed="$$failed published-sources"; \
	$(PYTHON) scripts/check_identifier_spelling.py || failed="$$failed identifier-spelling"; \
	$(PYTHON) scripts/check_conformance_claims.py || failed="$$failed conformance-claims"; \
	$(PYTHON) scripts/check_api_reference.py || failed="$$failed api-reference"; \
	$(PYTHON) scripts/check_parameter_units.py || failed="$$failed parameter-units"; \
	$(PYTHON) scripts/check_choice_literals.py || failed="$$failed choice-literals"; \
	if [ -n "$$failed" ]; then echo "failed:$$failed" >&2; exit 1; fi

check: lint security test

.PHONY: install site-deps clip-names lint format security snyk sonar graphs figure-contrast figure-language \
	figure-annotations figure-ticks figures reports \
	assets animations clip-node-check clip-ffmpeg animation-freshness clip-codecs animation-audit posters brand lighthouse \
	llms pypi-readme api-docs site-reports conformance install-hooks test test-perf gpu-parity node-image engine-digests type-completeness coverage check \
	snippets snippets-static claims subscripts euler-number docstring-math language-forwarding \
	fence-names catalogue-links fence-readers span-readers decimal-comma spanish-accents figure-decimal-point figure-legends figure-tick-clearance \
	figure-text-clearance figure-minus-sign control-characters hazards dead-constants raises-blocks regular-file-reads real-conversions reference-values \
	boundary-comparisons array-aliasing record-display return-overloads parameter-annotations bare-array-annotations \
	conformance-rows conformance-rounding conformance-basis conformance-vocabulary parameter-units identifier-spelling choice-literals frozen-constants published-sources \
	solid-agreement shared-sources catalogue-data catalogue-schema published-catalogues \
	em-dashes quoted-extras errata-evidence api-reference guards-prose guards-source guards-package
