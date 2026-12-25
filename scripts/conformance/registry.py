#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The check registry, and the Outcome vocabulary every check speaks.

A conformance check is an argument-free callable returning an :class:`Outcome`
- what the standard says, what the library computed, the difference between
them and the verdict - registered under a domain, a standard designation and a
quantity by the :func:`register` decorator. That decorator is the only way
into :data:`CHECKS`, and :data:`CHECKS` keeps registration order, so the order
the domain modules are imported in is the order of the report.

:func:`numeric` is the builder nearly every check uses. It applies an absolute
or relative tolerance and records what the comparison was: the two values, the
published limit it was judged against, the signed deviation between them and
the decimals the check reports at. :func:`mask`, :func:`record` and
:func:`count` are the builders for the three comparisons that are not one
scalar against another.

An :class:`Outcome` is data first and three strings second. It used to be the
three strings alone, which meant the limit a check was judged against - the
number a metrology library is most often asked for - existed nowhere after the
comparison, and the deviation survived only as pre-formatted text with five
different meanings ("exact", "-", "headroom +0.003 dB", "sum 32.0 dB"). The
strings are still carried, because a check may legitimately describe its two
sides in prose, but they are now the fallback rather than the record.

:class:`Verdict` is an enum, not a bool, for a reason that had already bitten:
``numpy.float64`` is a subclass of ``float``, so a numpy scalar reached
:func:`numeric` with mypy's blessing and ``abs(delta) <= limit`` handed back a
``numpy.bool_``, which is not JSON-serialisable. Nine checks did this and
nothing noticed, because the only consumer was ``if outcome.passed``. Every
value crossing this boundary is now coerced to a built-in type.

This module also puts ``tests/`` on ``sys.path``. The expected values are not
re-typed for the report: the checks read the same ``reference_data`` tables the
test suite reads, and the ``iso12354_building`` and ``diffuser_prediction``
helpers it shares, so the report and the tests can never validate the library
against different numbers.
"""

from __future__ import annotations

import enum
import functools
import importlib
import math
import pathlib
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from decimal import ROUND_CEILING, Decimal
from typing import TYPE_CHECKING

from .units import canonical_unit

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from types import ModuleType

    import numpy as np
    from numpy.typing import ArrayLike

# The checks do not re-type their expected values: they read the test suite's
# shared tables (``reference_data``) and its worked-example helpers
# (``iso12354_building``, ``diffuser_prediction``) straight from ``tests/``,
# which is what this puts on the path. Two copies of a normative table could
# drift; one cannot.
_ROOT = pathlib.Path(__file__).resolve().parents[2]
_TESTS = _ROOT / "tests"
_DATA = _TESTS / "data"
for _p in (str(_TESTS),):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def aircraft_test_data(name: str) -> ModuleType:
    """A transcription module of printed tables from the aircraft test suite.

    The rows read the tables the tests read, so the report and the suite hold
    one copy of each printed value. It lives here, beside the path set-up,
    because more than one domain reads these modules and a domain importing
    another would register that domain's checks first and reorder the report.

    :param name: The module under ``tests/aircraft``, such as
        ``"iso3891_tables_data"``.
    :return: The imported module.
    """
    tests_dir = str(_TESTS / "aircraft")
    if tests_dir not in sys.path:
        sys.path.insert(0, tests_dir)
    return importlib.import_module(name)


class Verdict(enum.StrEnum):
    """What a check decided, as a name rather than a bit.

    ``BY_DESIGN`` is not reachable from a registered check and is used by the
    showcase panels: the Chebyshev-I, elliptic and Bessel architectures cannot
    meet the IEC 61260-1 mask by construction, which the report has always said
    in a display string where nothing could count it.
    """

    PASS = "pass"
    FAIL = "fail"
    BY_DESIGN = "by-design"
    NOT_APPLICABLE = "not-applicable"


class Kind(enum.StrEnum):
    """The shape of the comparison a check makes.

    Four shapes cover every registered check. ``SCALAR`` is one number against
    another within a tolerance; ``MASK`` is a response judged against an
    acceptance band, where what matters is the headroom to the nearest edge;
    ``RECORD`` is a set of named values compared exactly (the ISO 717 single
    numbers, ``Rw (C; Ctr)``); ``COUNT`` is a tally of agreeing fields, which
    is what the byte-for-byte metadata checks report.
    """

    SCALAR = "scalar"
    MASK = "mask"
    RECORD = "record"
    COUNT = "count"


class ToleranceMode(enum.StrEnum):
    """How a tolerance value is applied to the deviation.

    Replaces the boolean ``rel=``, which could express two of these and never
    the third: a mask limit is a band that varies with frequency, so the number
    the deviation is judged against is the band edge carried in
    :class:`Binding`, not a single figure.
    """

    ABSOLUTE = "absolute"
    RELATIVE = "relative"
    MASK = "mask"


class Basis(enum.StrEnum):
    """Where the limit a row is judged against comes from.

    A closed vocabulary, one name per origin a limit can have, so a reader of
    the report learns from the row itself why its window is as wide as it is,
    and a guard (``scripts/check_conformance_basis.py``) can hold the name to
    the tolerance the row applies.

    * ``PRINTED_DIGIT``: half a unit of the last digit the source prints the
      expected value to.
    * ``CLAUSE``: a tolerance a clause of the source states, named in
      :attr:`Check.clause` or by the clause the row cites.
    * ``CLOSED_FORM``: an expected value computed from a closed form. Where
      the computation has no error of method of its own, the row is built by
      :func:`exact` and judged at machine rounding, :func:`machine_rounding`
      of the larger of the expected value and the operands' scale; where it
      has one (a limit taken at a finite parameter, a truncated series, a
      quadrature, grid or time step, a finite difference, an iteration
      stopped on a tolerance), the row is built by :func:`bounded` with the
      size of that error's bound, and states where the bound comes from in
      :attr:`Check.bound` and :attr:`Check.bound_es`; its tolerance is the
      bound plus machine rounding, at most :data:`NUMERICAL_CEILING` of the
      larger of 1 and the expected value. ``scripts/check_conformance_basis.py``
      enforces both.
    * ``PROPAGATED``: a limit propagated from the half units of
      :attr:`Check.terms` rounded inputs the source prints.
    * ``WORST_OF_CELLS``: the worst of :attr:`Outcome.cells` printed cells,
      each at half a unit of its last digit. Where the library is exact, the
      deviations are the source's rounding errors, so the worst of N spends
      about N/(N+1) of its allowance.
    * ``SIMULATION``: a simulation or a statistical or signal estimate,
      held to the error of its own method: a grid convergence index, the
      sampling error of its draws, or the bias the estimator carries.
    * ``MASK``: an acceptance band a clause states, judged at its binding
      point.
    * ``RECORD``: a fact compared exactly (a single number the source rounds
      itself, a field, a verdict).
    * ``REFERENCE_IMPLEMENTATION``: the value a reference implementation
      computes when run as the source prints it, the program published with
      the source or an independent implementation of its text, named in
      :attr:`Check.clause`. The limit is the precision that implementation
      gives its result to, carried to the row's quantity, or a numerical
      tolerance where it is read unrounded.
    """

    PRINTED_DIGIT = "printed-digit"
    CLAUSE = "clause"
    CLOSED_FORM = "closed-form"
    PROPAGATED = "propagated"
    WORST_OF_CELLS = "worst-of-cells"
    SIMULATION = "simulation"
    MASK = "mask"
    RECORD = "record"
    REFERENCE_IMPLEMENTATION = "reference-implementation"


#: The largest tolerance, as a fraction of the larger of 1 and the expected
#: value, that is a numerical tolerance on a closed form rather than a printed
#: or stated one.
NUMERICAL_CEILING = 1e-4

#: The spacing of doubles at 1, 2.220446049250313e-16.
MACHINE_EPSILON = sys.float_info.epsilon

#: How many times ``MACHINE_EPSILON`` of its scale a closed form with no
#: error of method may deviate and still be exact to machine rounding. Not a
#: count of the operations on each path, which would overstate the error by
#: orders of magnitude, but measured: over every closed-form row of the
#: report, evaluated on glibc and on musl, at the oldest NumPy and SciPy the
#: package supports, without the JIT and under AVX512, the worst deviation of
#: a direct evaluation is 23.4 eps S and the largest move of one row between
#: those builds 8 eps S. Their sum, 31.4, is under the next power of two. A
#: row that has no error of method and deviates by more fails, because its
#: evaluation is then less accurate than the arithmetic allows.
ROUNDING_MULTIPLE = 32


#: The operand scale of a row that subtracts or compares sound levels in
#: decibels: the levels of the report lie below 128 dB, whose ulp is
#: 2.8e-14 dB, so a residue of such levels is held to machine rounding of
#: 128 dB rather than of its own 0.
LEVEL_SCALE = 128.0

#: The operand scale of a row that subtracts or compares angles in degrees,
#: which lie within a turn.
ANGLE_SCALE = 360.0


def machine_rounding(expected: float, scale: float | None = None) -> float:
    """The machine rounding a closed form is exact to, as an absolute limit.

    :param expected: The closed form evaluated.
    :param scale: The magnitude of the operands the row subtracts or compares,
        where it exceeds the expected value: a residue or an identity that
        expects 0, or a small difference of larger quantities. One ulp of a
        level of 100 dB is 1.4e-14 dB, whatever the difference is.
    :return: ``ROUNDING_MULTIPLE * MACHINE_EPSILON * S`` with
        ``S = max(|expected|, scale)``.
    """
    return ROUNDING_MULTIPLE * MACHINE_EPSILON * max(abs(float(expected)), scale or 0.0)


def fft_rounding(points: int, stages: int = 0) -> float:
    """Higham's bound on the rounding of a computed FFT, relative to its norm.

    *Accuracy and Stability of Numerical Algorithms*, 2nd ed., Theorem 24.2:
    the computed transform y of an N-point record satisfies
    ``||y - y_exact|| / ||y_exact|| <= L eta / (1 - L eta)`` with ``L`` the
    number of butterfly stages, ``log2 N`` rounded up, and
    ``eta = mu + gamma_4 (sqrt(2) + mu)``, ``gamma_n = n u / (1 - n u)``,
    ``u = MACHINE_EPSILON / 2`` and ``mu`` the error of the computed weights,
    which pocketfft computes to within ``u``. A bin ``k`` carries it as
    ``||y|| / |y_k|`` times this, and a squared quantity twice.

    :param points: N, the length of the transform.
    :param stages: Stages to count beyond ``log2 N``: one for the rounding of
        each sample of a synthesised record, which enters the transform as one
        more relative error of its norm.
    :return: The bound, a fraction of the norm of the transform.
    """
    u = MACHINE_EPSILON / 2.0
    mu = u
    eta = mu + 4.0 * u / (1.0 - 4.0 * u) * (math.sqrt(2.0) + mu)
    depth = (math.ceil(math.log2(points)) + stages) * eta
    return depth / (1.0 - depth)


@dataclass(frozen=True)
class Tolerance:
    """The published limit a deviation is judged against.

    First-class because a limit that exists only inside the comparison cannot
    be reported: "how much of its published tolerance does this check consume"
    is unanswerable from a pass mark alone.
    """

    mode: ToleranceMode
    value: float | None = None


@dataclass(frozen=True)
class Binding:
    """Where a mask check binds, and the band it must sit inside there.

    A mask is judged at its least comfortable point, so the frequency and the
    two edges of the acceptance band at that point are the evidence; the
    headroom is their difference and is therefore not stored.
    """

    frequency_hz: float | None = None
    lower: float | None = None
    upper: float | None = None


@dataclass(frozen=True)
class Side:
    """One side of a comparison: the normative value, or what was computed.

    ``value`` and ``record`` are mutually exclusive - a side is one number or a
    set of named ones, never both. ``label`` is prose the report shows in place
    of the formatted number, for a side whose meaning does not survive being
    printed as a figure ("class 1", "bext v2 fields byte-identical").
    ``printed`` is the source's own spelling of the value, trailing zeros kept
    (``"26.0"``, ``"20"``), or for the worst of N printed cells the spelling of
    a cell at the last digit the table prints: what a printed-digit limit is
    half a unit of, which the float alone cannot say.
    """

    value: float | None = None
    label: str | None = None
    record: Mapping[str, float] | None = None
    printed: str | None = None


@dataclass(frozen=True)
class Deviation:
    """How far the computed side fell from the expected one.

    ``value`` is signed and in the check's unit: for a scalar it is
    ``computed - expected``, for a mask it is the headroom to the binding edge,
    for a count it is the number of fields that disagreed. ``label`` carries
    the deviation of a check that has not been converted to data yet, so the
    report can still print what it always printed.
    """

    value: float | None = None
    label: str | None = None


@dataclass(frozen=True)
class Outcome:
    """The result of a single conformance check, as data and as three columns.

    The three strings are what the Markdown report prints. Everything below
    them is the same result as data, which is what the artefact carries and
    what lets a consumer rank checks by the fraction of their published
    tolerance they consume.

    A check that supplies only the strings still works - four of them live in a
    module this pipeline does not own - and its shape is inferred by
    :func:`_inferred`, which is why ``kind`` and ``deviation`` have defaults.
    A deviation left out, or given empty, is read back from ``delta``, so
    every outcome holds one; a verdict given as ``numpy.bool_`` is stored as
    the ``bool`` it is.

    ``cells`` is how many printed cells a row judges at once, where its
    deviation is the worst of them; ``share`` says the deviation is that worst
    cell's share of its own allowance, judged against 1, rather than a value
    in the row's unit. ``scale`` is the magnitude of the operands a closed
    form built by :func:`exact` or :func:`bounded` subtracts or compares,
    where it exceeds the expected value, and ``bound`` the size of the error
    of method a closed form built by :func:`bounded` is held to, before
    machine rounding is added.
    """

    expected: str
    computed: str
    delta: str
    passed: bool
    kind: Kind = Kind.SCALAR
    unit: str | None = None
    tolerance: Tolerance | None = None
    deviation: Deviation = field(default_factory=Deviation)
    precision: int = 4
    expected_data: Side = field(default_factory=Side)
    computed_data: Side = field(default_factory=Side)
    binding: Binding | None = None
    cells: int | None = None
    share: bool = False
    scale: float | None = None
    bound: float | None = None

    if TYPE_CHECKING:

        def __init__(
            self,
            expected: str,
            computed: str,
            delta: str,
            # The verdict is the fourth field, taken by position as every check
            # builds an outcome: the stub repeats the record's own order.
            passed: bool | np.bool_,  # noqa: FBT001
            kind: Kind = Kind.SCALAR,
            unit: str | None = None,
            tolerance: Tolerance | None = None,
            deviation: Deviation = ...,
            precision: int = 4,
            expected_data: Side = ...,
            computed_data: Side = ...,
            binding: Binding | None = None,
            cells: int | None = None,
            share: bool = False,  # noqa: FBT001, FBT002
            scale: float | None = None,
            bound: float | None = None,
        ) -> None: ...

    def __post_init__(self) -> None:
        """Coerce the verdict to a built-in ``bool`` and fill in the shape.

        ``numpy.bool_`` is not JSON-serialisable and ``numpy.float64`` passes
        every ``isinstance(x, float)`` test there is, so a numpy scalar reached
        this constructor unchallenged on nine checks. Coercing here is the only
        place that catches the ones built by hand.
        """
        object.__setattr__(self, "passed", bool(self.passed))
        if self.tolerance is None:
            object.__setattr__(self, "kind", _inferred_kind(self.expected, self.delta))
        if _is_blank(self.deviation):
            object.__setattr__(self, "deviation", _inferred(self.delta))
        if _is_empty(self.expected_data):
            object.__setattr__(self, "expected_data", Side(label=self.expected))
        if _is_empty(self.computed_data):
            object.__setattr__(self, "computed_data", Side(label=self.computed))

    @property
    def verdict(self) -> Verdict:
        """The verdict as a name. Decided at full precision, before rounding."""
        return Verdict.PASS if self.passed else Verdict.FAIL


@dataclass(frozen=True)
class Check:
    """A registered (standard, quantity) conformance check.

    ``basis`` says where the limit the row is judged against comes from;
    ``clause`` names the clause a :attr:`Basis.CLAUSE` tolerance is stated in
    where it is not the clause the row cites, or the implementation a
    :attr:`Basis.REFERENCE_IMPLEMENTATION` row runs, ``terms`` is how many
    rounded inputs a :attr:`Basis.PROPAGATED` limit is propagated from, and
    ``bound`` says where the bound of the error of method of a
    :attr:`Basis.CLOSED_FORM` row comes from (the first neglected term, the
    quadrature's error, the solver's tolerance), in English, and
    ``bound_es`` in Spanish, since the site sets it inside a Spanish
    sentence.
    """

    domain: str
    standard: str
    quantity: str
    run: Callable[[], Outcome]
    basis: Basis | None = None
    clause: str | None = None
    terms: int | None = None
    bound: str | None = None
    bound_es: str | None = None


CHECKS: list[Check] = []


def register(
    domain: str,
    standard: str,
    quantity: str,
    *,
    basis: Basis | None = None,
    clause: str | None = None,
    terms: int | None = None,
    bound: str | None = None,
    bound_es: str | None = None,
) -> Callable[[Callable[[], Outcome]], Callable[[], Outcome]]:
    """Register a check callable under a domain / standard / quantity.

    :param domain: The report section the row belongs to.
    :param standard: The citation, designation and clause.
    :param quantity: What the row compares.
    :param basis: Where the row's limit comes from. Every row declares one;
        ``scripts/check_conformance_basis.py`` fails a row without it.
    :param clause: The clause a :attr:`Basis.CLAUSE` tolerance is stated in,
        where it is not the clause the citation names, or the implementation a
        :attr:`Basis.REFERENCE_IMPLEMENTATION` row runs.
    :param terms: How many rounded printed inputs a :attr:`Basis.PROPAGATED`
        limit is propagated from.
    :param bound: Where the bound of the error of method of a
        :attr:`Basis.CLOSED_FORM` row comes from, in a few English words the
        report prints after "from"; the row builds its outcome with
        :func:`bounded`, which carries the bound's size. A closed form without
        an error of method is exact to machine rounding, states none and
        builds its outcome with :func:`exact`.
    :param bound_es: The same source in Spanish, which the site prints after
        "según".
    :return: The decorator.
    :raises ValueError: If *bound* is given to a row that is not a closed
        form, or is empty, or comes without its Spanish.
    """
    if bound is not None or bound_es is not None:
        stated = bool(bound and bound.strip()) and bool(bound_es and bound_es.strip())
        if basis is not Basis.CLOSED_FORM or not stated:
            msg = (
                "bound= and bound_es= state, in English and in Spanish, where the "
                "bound of a closed form's error of method comes from."
            )
            raise ValueError(msg)

    def deco(fn: Callable[[], Outcome]) -> Callable[[], Outcome]:
        # Checks are deterministic and argument-free, so the outcome is
        # cached per process: rendering the full report and re-running an
        # individual check in the same process computes the check once.
        CHECKS.append(
            Check(
                domain,
                standard,
                quantity,
                functools.cache(fn),
                basis=basis,
                clause=clause,
                terms=terms,
                bound=bound,
                bound_es=bound_es,
            )
        )
        return fn

    return deco


# A signed decimal with an optional unit and nothing else: the shape of a
# delta string that still carries one number, so an outcome built before the
# builders existed can be read back as data rather than as text.
_LONE_NUMBER = re.compile(r"^(?P<value>[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(?: \S+)?$")

# The same, behind the word the mask checks prefix it with.
_HEADROOM = re.compile(r"^headroom (?P<value>[-+]?\d+(?:\.\d+)?)(?: \S+)?$")


def _inferred(delta: str) -> Deviation:
    """Read a deviation back out of a pre-formatted delta string.

    The compatibility path, for checks that hand this module three strings and
    no data. Two shapes carry exactly one number - ``"+0.036 ft"`` and
    ``"headroom +0.003 dB"`` - and are recovered; anything else (``"exact"``,
    ``"-"``, ``"sum 32.0 dB"``, ``"+0.12 / -0.34 Hz"``) is two quantities or
    none, so the string is kept as a label and the value stays ``None`` rather
    than being guessed at.

    :param delta: The delta column as the check formatted it.
    :return: The deviation, with ``value`` set only when the string is
        unambiguously one number.
    """
    for pattern in (_LONE_NUMBER, _HEADROOM):
        match = pattern.match(delta)
        if match is not None:
            return Deviation(value=float(match["value"]), label=delta)
    return Deviation(label=delta)


def _is_blank(deviation: Deviation) -> bool:
    """Whether a deviation carries nothing, so the delta string is all there is."""
    return deviation.value is None and deviation.label is None


def _is_empty(side: Side) -> bool:
    """Whether a side carries nothing, so the display string is all there is."""
    return side.value is None and side.label is None and side.record is None


def _inferred_kind(expected: str, delta: str) -> Kind:
    """Read the shape of a comparison back out of its two display strings.

    The same compatibility path as :func:`_inferred`, for a check that supplies
    no tolerance. Three rules, each keyed on the report's own vocabulary rather
    than on a guess: a delta that names a headroom is a mask; an expected side
    that reads ``class N`` is also a mask, because a filter class *is* the
    verdict of the IEC 61260-1 attenuation mask and its margin is the headroom
    to it; a delta that is one number is a scalar. Everything else compares
    named things exactly, which is what a record is.

    :param expected: The expected column as the check formatted it.
    :param delta: The delta column as the check formatted it.
    :return: The inferred shape.
    """
    if delta.startswith("headroom ") or expected.startswith("class "):
        return Kind.MASK
    if _LONE_NUMBER.match(delta):
        return Kind.SCALAR
    return Kind.RECORD


#: Decimals a deviation is never reported coarser than, whatever precision the
#: check displays its *values* at. A precision is chosen to suit the value - a
#: distance of 5 280 ft reads at zero decimals - and the deviation from it is a
#: much smaller number, so applying the same precision to both would report a
#: real deviation of 0.036 ft as zero. This is the floor the old
#: ``_DELTA_PLACES`` was, with its cap removed: a check that declares more
#: decimals now gets them, and no check gets fewer than three.
_MIN_DEVIATION_PLACES = 3

#: How many stored steps of a deviation its limit spans at least. The share of
#: its tolerance a check spends is read from the stored deviation, so the step
#: has to resolve the share: at the precision a value is printed to, a
#: tolerance of half a printed unit is five steps, and every deviation from 90 %
#: of the limit up was stored as the limit itself and read as 100 %. A step of
#: a hundredth of the limit keeps the stored share within half a point of the
#: share the check spent.
_SHARE_STEPS = 100


def deviation_places(precision: int, limit: float | None = None) -> int:
    """Decimals a deviation is reported at.

    Never fewer than the check's precision or three, and never so few that one
    step of the last decimal is more than a hundredth of the limit the
    deviation is judged against.

    :param precision: Decimals the check reports its values at.
    :param limit: The absolute limit the deviation is judged against: the
        tolerance, the tolerance times the expected value where it is relative,
        or half the width of a mask's band. ``None`` or zero where there is no
        limit to resolve a share of.
    :return: The decimals.
    """
    places = max(precision, _MIN_DEVIATION_PLACES)
    if limit is None or not math.isfinite(limit) or limit <= 0.0:
        return places
    # A tolerance is a printed decimal, so the quotient sits on a power of ten
    # one rounding away from it; the 1e-9 keeps -log10(1e-5) from reading as
    # 5.000000000000001 and asking for a sixth decimal.
    return max(places, math.ceil(-math.log10(limit / _SHARE_STEPS) - 1e-9))


def _snap(value: float, eps: float = 5e-4) -> float:
    """Snap a near-zero value to +0 so displays avoid a spurious ``-0.00``."""
    return 0.0 if abs(value) < eps else value


def _fmt(value: float, unit: str = "", places: int = 4) -> str:
    """Compact fixed/again-significant formatting with an optional unit."""
    if not math.isfinite(value):
        # str() and not a sign test: a NaN is neither side of zero, and read
        # as "value > 0" it printed as "-inf".
        return str(value)
    text = f"{value:.{places}f}".rstrip("0").rstrip(".")
    if text in ("", "-0"):
        text = "0"
    return f"{text} {unit}".strip()


#: Below this magnitude a computed value is not the library's answer but the
#: arithmetic's own noise: the residue of an identity that holds exactly on
#: paper, whose leading digits, not only its last, change from one CPU to the
#: next when a vectorised path runs on one runner and not on another. The
#: artefact stores it as the zero it is a residue of, and a label says it is
#: below this rather than printing digits no second machine would reproduce.
NOISE_FLOOR = 1e-12


def residue_text(value: float, unit: str = "", spec: str = ".3g") -> str:
    """*value* for a label, or "below 1e-12" when it is arithmetic noise.

    :param value: A computed deviation or residue.
    :param unit: Appended after a space when given.
    :param spec: The format of a value at or above :data:`NOISE_FLOOR`.
    :return: The text a computed label prints for it.
    """
    text = f"below {NOISE_FLOOR:g}" if abs(value) < NOISE_FLOOR else f"{value:{spec}}"
    return f"{text} {unit}".rstrip()


def printed_cell(cell: float | None) -> float:
    """The value of a table cell the check reads, which the print fills.

    The oracle tables keep a printed blank as ``None``, so a row of one types
    every cell ``float | None``; a check that reads a cell the standard fills
    says so here instead of trusting the position.

    :param cell: The cell as the oracle table stores it.
    :return: Its value.
    :raises ValueError: If the table leaves that cell blank.
    """
    if cell is None:
        msg = "the check reads a cell its table leaves blank"
        raise ValueError(msg)
    return cell


#: The share of its own limit a deviation may exceed it by and still sit on
#: it. A limit is a printed decimal and a deviation is a difference of binary
#: floats, so a value that lies exactly on the limit on paper (a computed 0.125
#: against a printed 0.1 at a tolerance of 0.025, a cell half a unit from its
#: print) lands a few units in the last place either side of it and passes or
#: fails on the machine. The slack is relative because the limit is: a check
#: that judges a share of its allowance against 1 has lost the magnitude of the
#: cells, and an absolute slack would mean a different thing in each row. It
#: is applied here and nowhere else, never added to a row's tolerance, so the
#: limit the artefact publishes stays the printed one (rule X2 of the style
#: guide).
TIE_SLACK = 1e-9


def within(deviation: float, limit: float) -> bool:
    """Whether a deviation lies inside its limit, a decimal tie included.

    :param deviation: The signed deviation, in the unit of the limit.
    :param limit: The absolute limit, zero or positive.
    :return: ``True`` when ``|deviation|`` is at most the limit, up to
        :data:`TIE_SLACK` of it.
    """
    return abs(deviation) <= limit * (1.0 + TIE_SLACK)


def reaches(value: float, target: float) -> bool:
    """Whether a value reaches a positive target, a decimal tie included.

    The one-sided form of :func:`within`, for a check that a quantity the
    library reports (how far a verification reached, the frequency a band was
    checked to) gets as far as a target it is computed to meet: a value that
    falls short of it by no more than :data:`TIE_SLACK` of the target sits on
    it.

    :param value: The value reached.
    :param target: The target, positive.
    :return: ``True`` when the value is at least the target, up to
        :data:`TIE_SLACK` of it.
    """
    return value >= target * (1.0 - TIE_SLACK)


def within_cells(deviation: ArrayLike, limit: ArrayLike) -> np.ndarray:
    """Which cells of a table lie inside their limit, a decimal tie included.

    The cell-wise form of :func:`within`, for a check that counts the cells of
    a printed table that agree with the library, each against its own limit.

    :param deviation: The signed deviation of each cell.
    :param limit: The absolute limit of each cell, or one for all.
    :return: A boolean array, ``True`` where the cell is within its limit.
    """
    # The registry imports numpy lazily.
    import numpy as np  # noqa: PLC0415

    inside: np.ndarray = np.abs(np.asarray(deviation, dtype=float)) <= np.asarray(
        limit, dtype=float
    ) * (1.0 + TIE_SLACK)
    return inside


def expected_places(precision: int, limit: float | None) -> int:
    """Decimals an expected value is printed at beside its limit.

    The value a check is judged against is printed as finely as the limit
    beside it, so a value read to six decimals never stands beside a limit of
    1e-9 that its last printed digit is coarser than.

    :param precision: Decimals the check reports its values at.
    :param limit: The absolute limit, or ``None`` where there is none.
    :return: The decimals.
    """
    if limit is None or not math.isfinite(limit) or limit <= 0.0:
        return precision
    return max(precision, deviation_places(precision, limit))


def numeric(
    expected: float,
    computed: float,
    tol: float,
    *,
    unit: str = "",
    rel: bool = False,
    places: int = 4,
    expected_label: str | None = None,
    computed_label: str | None = None,
    cells: int | None = None,
    share: bool = False,
    printed: str | None = None,
) -> Outcome:
    """Build an Outcome for ``|computed - expected| <= tol`` (abs or rel).

    Every argument is coerced to a built-in ``float`` on the way in. A caller
    that hands over a ``numpy.float64`` - which is a subclass of ``float``, so
    no annotation and no type checker objects - would otherwise make
    ``abs(delta) <= limit`` a ``numpy.bool_``, and nine checks did exactly that
    until the outcome had to be serialised.

    :param expected: The value the standard publishes.
    :param computed: The value the library computes.
    :param tol: The published limit, absolute or as a fraction of ``expected``.
    :param unit: Unit of both values, in any spelling
        :func:`~conformance.units.canonical_unit` knows.
    :param rel: Judge ``tol`` as a fraction of ``|expected|`` rather than as an
        absolute limit.
    :param places: Decimals this check reports at, for both the report and the
        artefact.
    :param expected_label: Prose to print instead of the formatted expected
        value; the value itself is still recorded.
    :param computed_label: Prose to print instead of the formatted computed
        value, for a check whose result reads as a sentence ("max absolute
        deviation 0.000 dB"); the value itself is still recorded.
    :param cells: How many printed cells the deviation is the worst of, for a
        row that judges a table at once.
    :param share: The deviation is the worst cell's share of its own
        allowance, judged against a *tol* of 1, rather than a value in *unit*.
    :param printed: The source's spelling of the expected value, trailing
        zeros kept, where its shortest spelling is not the print (``"26.0"``
        for 26.0, ``"1.00000"`` for 1.0); or, for the worst of N printed cells,
        a cell at the last digit the table prints (:func:`cell_print`). A
        printed-digit or worst-of-cells limit is held to half a unit of it.
    :return: The outcome, with its verdict decided at full precision.
    :raises ValueError: If *printed* is not a finite decimal spelling.
    """
    if printed is not None:
        half_unit(printed)
    expected, computed, tol = float(expected), float(computed), float(tol)
    delta = computed - expected
    limit = tol * abs(expected) if rel else tol
    passed = within(delta, limit)
    tol_txt = (
        f"{tol * 100:g}%" if rel else _fmt(tol, unit, deviation_places(places, tol))
    )
    exp_txt = expected_label or _fmt(expected, unit, expected_places(places, limit))
    mode = ToleranceMode.RELATIVE if rel else ToleranceMode.ABSOLUTE
    return Outcome(
        expected=f"{exp_txt} (+/-{tol_txt})" if not expected_label else exp_txt,
        computed=computed_label or _fmt(computed, unit, places),
        # The report prints the deviation at the check's own precision, with a
        # three-decimal floor and fine enough to resolve a hundredth of the
        # limit. It used to be capped at three decimals so the committed
        # Markdown survived a byte diff across numpy/scipy/BLAS builds; the
        # artefact is compared within a tolerance instead, so the evidence no
        # longer has to be rounded away to keep a text diff quiet.
        delta=_fmt(delta, unit, deviation_places(places, limit)),
        passed=passed,
        kind=Kind.SCALAR,
        unit=canonical_unit(unit),
        tolerance=Tolerance(mode, tol),
        deviation=Deviation(value=delta),
        precision=places,
        expected_data=Side(value=expected, label=expected_label, printed=printed),
        computed_data=Side(value=computed, label=computed_label),
        cells=None if cells is None else int(cells),
        share=share,
    )


#: The deviation of a closed form within machine rounding, as the report
#: prints it in place of the digits, which are the CPU's and not the
#: library's. One word: the row's basis already says it is machine rounding.
EXACT_TEXT = "exact"


def exact(
    expected: float,
    computed: float,
    *,
    scale: float | None = None,
    unit: str = "",
    places: int = 4,
    expected_label: str | None = None,
    computed_label: str | None = None,
    cells: int | None = None,
) -> Outcome:
    """Build an Outcome for a closed form judged at machine rounding.

    For a row whose computation has no error of method of its own: no limit
    taken at a finite parameter, truncated series, quadrature, grid, time
    step, finite difference, iteration stopped on a tolerance, estimator or
    window. Its deviation is then the rounding of two evaluations of one
    form, and the limit is :func:`machine_rounding`, not a tolerance chosen
    for it. A deviation beyond it fails: the evaluation is less accurate
    than the arithmetic allows, or the expected value is a decimal written
    out by hand.

    :param expected: The closed form evaluated in the row.
    :param computed: The value the library computes.
    :param scale: The magnitude of the operands the row subtracts or
        compares, required where the expected value is 0 or a small
        difference of larger quantities, and at least ``|expected|``.
    :param unit: Unit of both values.
    :param places: Decimals this check reports at.
    :param expected_label: Prose to print instead of the expected value.
    :param computed_label: Prose to print instead of the computed value.
    :param cells: How many values the deviation is the worst of, for a row
        that judges a table of evaluations at once.
    :return: The outcome, its verdict decided at full precision.
    :raises ValueError: If *scale* is below ``|expected|`` or not finite, or
        the expected value is 0 and no scale is given.
    """
    expected = float(expected)
    if scale is not None:
        scale = float(scale)
        if not math.isfinite(scale) or scale < abs(expected):
            msg = (
                f"exact(..., scale={scale!r}) is the magnitude of the operands, "
                f"at least |expected| = {abs(expected)!r}."
            )
            raise ValueError(msg)
    limit = machine_rounding(expected, scale)
    if limit <= 0.0:
        msg = (
            "exact(...) of an expected 0 states the magnitude of the operands "
            "it subtracts or compares with scale=."
        )
        raise ValueError(msg)
    outcome = numeric(
        expected,
        computed,
        limit,
        unit=unit,
        places=places,
        expected_label=expected_label,
        computed_label=computed_label,
        cells=cells,
    )
    if not outcome.passed:
        return replace(outcome, scale=scale)
    return replace(
        outcome,
        scale=scale,
        expected=expected_label or _fmt(expected, unit, places),
        delta=EXACT_TEXT,
    )


def _significant_ceiling(value: float, digits: int = 2) -> float:
    """*value* rounded up to *digits* significant digits, so a bound stays one."""
    number = Decimal(repr(float(value)))
    quantum = Decimal(1).scaleb(number.adjusted() - digits + 1)
    return float((number / quantum).to_integral_value(rounding=ROUND_CEILING) * quantum)


def bounded(
    expected: float,
    computed: float,
    *,
    bound: float,
    scale: float | None = None,
    unit: str = "",
    places: int = 4,
    expected_label: str | None = None,
    computed_label: str | None = None,
    cells: int | None = None,
) -> Outcome:
    """Build an Outcome for a closed form with an error of method of its own.

    For a row whose computation takes a limit at a finite parameter,
    truncates a series, integrates on a grid or a time step, differences
    finitely or stops an iteration on a tolerance. The row derives the size of
    that error's bound (the first neglected term, the quadrature's error, the
    solver's stopping tolerance) and states where it comes from in
    ``register(..., bound=..., bound_es=...)``. The limit is that bound,
    rounded up to two significant digits so the report can print it whole,
    plus :func:`machine_rounding` of the two evaluations, as an absolute
    tolerance: the tolerance is derived, never chosen.

    :param expected: The closed form evaluated in the row.
    :param computed: The value the library computes.
    :param bound: The size of the error of method's bound, in *unit*: a
        positive, finite number.
    :param scale: The magnitude of the operands the row subtracts or
        compares, where it exceeds the expected value.
    :param unit: Unit of both values.
    :param places: Decimals this check reports at.
    :param expected_label: Prose to print instead of the expected value.
    :param computed_label: Prose to print instead of the computed value.
    :param cells: How many values the deviation is the worst of.
    :return: The outcome, its verdict decided at full precision.
    :raises ValueError: If *bound* is not positive and finite, or *scale* is
        below ``|expected|``.
    """
    bound = float(bound)
    if not math.isfinite(bound) or bound <= 0.0:
        msg = f"bounded(..., bound={bound!r}) is the size of an error, positive."
        raise ValueError(msg)
    if scale is not None and (not math.isfinite(scale) or scale < abs(float(expected))):
        msg = (
            f"bounded(..., scale={scale!r}) is the magnitude of the operands, "
            f"at least |expected| = {abs(float(expected))!r}."
        )
        raise ValueError(msg)
    stated = _significant_ceiling(bound)
    outcome = numeric(
        expected,
        computed,
        stated + machine_rounding(expected, scale),
        unit=unit,
        places=places,
        expected_label=expected_label,
        computed_label=computed_label,
        cells=cells,
    )
    return replace(outcome, scale=None if scale is None else float(scale), bound=stated)


def _cells(table: object) -> Iterator[float]:
    """Every number in a nesting of sequences, arrays and mappings."""
    if table is None:
        return
    if isinstance(table, Mapping):
        for value in table.values():
            yield from _cells(value)
        return
    if isinstance(table, (str, bytes)):
        msg = f"a printed table holds numbers, not {table!r}"
        raise TypeError(msg)
    try:
        items = iter(table)  # type: ignore[call-overload]
    except TypeError:
        yield float(table)  # type: ignore[arg-type]
        return
    for item in items:
        yield from _cells(item)


def shortest_spelling(value: float) -> str:
    """The shortest decimal spelling of *value*, an integer written without a point.

    ``20.0`` spells ``"20"``, whose last digit is the unit, and ``2.5``
    spells ``"2.5"``: the spelling a source that prints no trailing zero
    gives, and the one a printed-digit limit is held to where a row names no
    other.

    :param value: A finite value.
    :return: The spelling.
    """
    text = repr(float(value))
    return text.removesuffix(".0")


def cell_print(*tables: object) -> str:
    """The spelling of a printed cell at the last digit a table prints.

    The cells are held as floats, which keep no trailing zero, so the finest
    shortest spelling among them is the table's last printed digit wherever
    one cell uses it, which in a table of more than a few cells one does. A
    table whose every cell ends in a zero the float drops spells its print
    explicitly instead.

    :param tables: The printed cells, in any nesting of sequences, arrays and
        mappings (whose values are read); a blank (``None`` or NaN) is
        skipped.
    :return: The shortest spelling of the cell with the most decimals.
    :raises ValueError: If no cell is printed.
    """
    spellings = [
        shortest_spelling(cell) for cell in _cells(tables) if math.isfinite(cell)
    ]
    if not spellings:
        msg = "cell_print takes at least one printed cell."
        raise ValueError(msg)

    def decimals(text: str) -> int:
        exponent = Decimal(text).as_tuple().exponent
        return -exponent if isinstance(exponent, int) else 0

    return max(spellings, key=decimals)


def spelled_as(value: float, *tables: object) -> str:
    """*value* spelled to the last digit its table prints.

    For a row that judges one cell of a printed table, the worst of them or
    the one it names: the cell keeps the decimals the table prints, which
    :func:`cell_print` reads off the finest of its cells, where the float
    alone would drop a trailing zero.

    :param value: The cell, one of the printed values.
    :param tables: The table it is printed in.
    :return: The spelling.
    """
    exponent = Decimal(cell_print(*tables)).as_tuple().exponent
    if not isinstance(exponent, int) or exponent >= 0:
        return shortest_spelling(value)
    return f"{float(value):.{-exponent}f}"


def half_unit(printed: str) -> float:
    """Half a unit in the last place of a value as the page prints it.

    :param printed: The value as printed, in a decimal spelling that keeps its
        trailing zeros (``"0.30"``, ``"96.0"``, ``"8.8e-4"``).
    :return: The absolute bound the print allows.
    """
    exponent = Decimal(printed).as_tuple().exponent
    if not isinstance(exponent, int):
        msg = f"{printed!r} is not a finite printed value"
        raise ValueError(msg)
    return float(Decimal(5) * Decimal(10) ** (exponent - 1))


def printed_share(
    printed: Mapping[str, str],
    computed: Mapping[str, float],
    *,
    bound: Mapping[str, float] | None = None,
    expected_label: str | None = None,
) -> Outcome:
    """Judge named values each against its own printed figure.

    Each value spends a share of its allowance, half a unit of its printed
    figure or the bound given for it, and the worst share is the deviation,
    judged against 1. A row of figures printed at different precisions is
    then one outcome whose utilisation is the share its worst value spent. The
    computed values are compared as they come; nothing is rounded, and a value
    exactly on its allowance passes by the same :data:`TIE_SLACK` as
    :func:`numeric` gives.

    :param printed: The page's values, as text that keeps the printed digits.
    :param computed: The library's values under the same names.
    :param bound: An absolute allowance per name where it is not half a unit
        of the printed figure, such as one propagated from printed inputs.
    :param expected_label: Prose for the expected side.
    :return: The outcome.
    :raises ValueError: If the two sides do not carry the same names, or a
        bound is not positive.
    """
    if set(printed) != set(computed):
        msg = (
            f"printed_share compares different names: printed {sorted(printed)}, "
            f"computed {sorted(computed)}."
        )
        raise ValueError(msg)
    allowance = {
        name: (bound or {}).get(name) or half_unit(text)
        for name, text in printed.items()
    }
    if any(value <= 0.0 for value in allowance.values()):
        msg = "printed_share takes positive allowances."
        raise ValueError(msg)
    shares = {
        name: abs(float(computed[name]) - float(Decimal(text))) / allowance[name]
        for name, text in printed.items()
    }
    worst = max(shares, key=lambda name: shares[name])
    return numeric(
        0.0,
        shares[worst],
        1.0,
        places=3,
        expected_label=expected_label
        or "every value inside half a unit of its printed figure",
        computed_label=(
            f"worst {worst}: {float(computed[worst]):.6g} against "
            f"{printed[worst]}, {shares[worst]:.3f} of its allowance"
        ),
        cells=len(printed),
        share=True,
    )


def _headroom(deviation: float, lower: float | None, upper: float | None) -> float:
    """Distance from ``deviation`` to the nearest edge of its band.

    A missing edge is unbounded on that side. With neither edge the deviation
    is already the headroom, which is how a check that knows its margin but not
    the band that produced it reports. A deviation that is not finite sits at
    no distance from an edge, and its headroom is NaN: ``min`` read a NaN
    beside the infinity of a missing edge as that infinity, so a NaN margin
    printed "headroom inf".
    """
    if not math.isfinite(deviation):
        return math.nan
    if lower is None and upper is None:
        return deviation
    to_upper = math.inf if upper is None else upper - deviation
    to_lower = math.inf if lower is None else deviation - lower
    return min(to_upper, to_lower)


def mask(
    *,
    expected: str,
    computed: str,
    deviation: float,
    lower: float | None = None,
    upper: float | None = None,
    frequency_hz: float | None = None,
    unit: str = "",
    places: int = 3,
) -> Outcome:
    """Build an Outcome for a value judged against an acceptance band.

    A mask has no single limit: the band varies with frequency, and it may be
    asymmetric about the nominal value, so what decides the verdict is the
    headroom to the nearest edge at the point where that headroom is least. The
    band edges there are recorded, and the signed deviation with them, so the
    headroom stays derivable rather than being the only thing kept.

    :param expected: What the band requires, in prose.
    :param computed: What was measured, in prose.
    :param deviation: Signed deviation from nominal, or the margin itself when
        no band is given. One that is not finite fails: it is no measurement
        of the axis, and a check reads its failure that way where the library
        gave it nothing to measure.
    :param lower: Lower edge of the acceptance band, ``None`` if unbounded.
    :param upper: Upper edge, ``None`` if unbounded.
    :param frequency_hz: Frequency the band binds at, when there is one.
    :param unit: Unit of the deviation and of the band edges.
    :param places: Decimals to report the headroom at.
    :return: The outcome, verdict decided at full precision.
    """
    deviation = float(deviation)
    headroom = _headroom(deviation, lower, upper)
    half = None if lower is None or upper is None else (upper - lower) / 2.0
    return Outcome(
        expected=expected,
        computed=computed,
        delta=f"headroom {_fmt(headroom, unit, deviation_places(places, half))}",
        passed=math.isfinite(deviation) and headroom >= 0.0,
        kind=Kind.MASK,
        unit=canonical_unit(unit),
        tolerance=Tolerance(ToleranceMode.MASK, 0.0),
        deviation=Deviation(value=deviation),
        precision=places,
        expected_data=Side(label=expected),
        computed_data=Side(label=computed),
        binding=Binding(frequency_hz=frequency_hz, lower=lower, upper=upper),
    )


def record[K: str](
    expected: Mapping[K, float],
    computed: Mapping[K, float],
    *,
    unit: str = "",
    label: str | None = None,
    computed_label: str | None = None,
) -> Outcome:
    """Build an Outcome for named values that must match exactly.

    The ISO 717 single numbers are the case this exists for: ``Rw (C; Ctr)`` is
    three integers read off one table, and a tolerance would be meaningless
    because the standard rounds them itself. Equality is therefore the whole
    comparison, and the deviation is the count of names that disagreed.

    :param expected: The names and values the standard publishes.
    :param computed: The names and values the library produced.
    :param unit: Unit shared by every value.
    :param label: Prose for the expected side; defaults to ``k = v`` pairs.
    :param computed_label: Prose for the computed side; same default.
    :return: The outcome, passing only on an exact match of every name.
    :raises ValueError: If the two sides do not carry the same names, which is
        a mistake in the check rather than a failure of the library.
    """
    if set(expected) != set(computed):
        msg = (
            f"record check compares different names: expected "
            f"{sorted(expected)}, computed {sorted(computed)}."
        )
        raise ValueError(msg)
    # The names may be a Literal vocabulary of the library (a mapping keyed by
    # vehicle category); the outcome records them as the text they are.
    expected_values: dict[str, float] = {
        name: float(value) for name, value in expected.items()
    }
    computed_values: dict[str, float] = {
        name: float(value) for name, value in computed.items()
    }
    differing = sum(
        1 for name in expected_values if expected_values[name] != computed_values[name]
    )
    expected_text = label or _pairs(expected_values, unit)
    computed_text = computed_label or _pairs(computed_values, unit)
    return Outcome(
        expected=expected_text,
        computed=computed_text,
        delta="exact" if not differing else f"{differing} differ",
        passed=not differing,
        kind=Kind.RECORD,
        unit=canonical_unit(unit),
        tolerance=Tolerance(ToleranceMode.ABSOLUTE, 0.0),
        deviation=Deviation(value=float(differing)),
        precision=0,
        expected_data=Side(label=expected_text, record=expected_values),
        computed_data=Side(label=computed_text, record=computed_values),
    )


def count(
    matching: int,
    total: int,
    *,
    subject: str,
    expected_label: str | None = None,
) -> Outcome:
    """Build an Outcome for a tally of fields that had to agree.

    The byte-for-byte metadata checks report ``N/N`` of something, and the
    thing being counted was written into the unit column, where ``"mismatches"``
    sat among the newtons and the pascals. A count has no unit; it has a
    subject.

    :param matching: How many agreed.
    :param total: How many were compared.
    :param subject: What was counted, e.g. ``"bext fields"``.
    :param expected_label: Prose for the expected side, when ``all N subject``
        is not how the check reads.
    :return: The outcome, passing only when every one agreed.
    """
    matching, total = int(matching), int(total)
    expected_text = expected_label or f"{total}/{total} {subject}"
    computed_text = f"{matching}/{total} {subject}"
    return Outcome(
        expected=expected_text,
        computed=computed_text,
        delta="exact" if matching == total else f"{total - matching} differ",
        passed=matching == total,
        kind=Kind.COUNT,
        unit=None,
        tolerance=Tolerance(ToleranceMode.ABSOLUTE, 0.0),
        deviation=Deviation(value=float(total - matching)),
        precision=0,
        expected_data=Side(value=float(total), label=expected_text),
        computed_data=Side(value=float(matching), label=computed_text),
    )


def _pairs(values: Mapping[str, float], unit: str) -> str:
    """Render named values as the report has always printed them."""
    return "; ".join(
        f"{name} = {_fmt(value, unit, 4)}" for name, value in values.items()
    )
