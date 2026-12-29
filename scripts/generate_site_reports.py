#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Render the committed evidence documents as Starlight pages.

The documents that carry the project's numerical evidence live under ``docs/``
and are the authority for their own content. This script owns one of them:

* ``docs/ERRATA.md`` - the hand-maintained registry of defects found in the
  published sources the library implements from.

It used to own the conformance report too. That one is now structured data,
``docs/conformance.json``, and its pages render from it through a component
rather than carrying a copy of its text, so a transplant would be copying a
rendering of the same rows into a page that already has the rows.

The registry used to be reachable only on GitHub: the site merely described it
and linked out. This script transplants it into Starlight pages so the site
renders the evidence itself, without anyone ever hand-copying a table.

**One page per document family, and an index.** The registry was one page
until it outgrew what a search engine reads of one: Googlebot fetches the
first 2 MB of a page, counted uncompressed, and indexes nothing past it, and
the typeset mathematics of 351 entries came to 4.9 MB, so two thirds of the
registry never reached the index. Each entry now lands on the page of the
document family it is about (:func:`family_of`): ``ISO 3743-1:2010`` and
``ISO 3743-2:2018`` on ``/reference/errata/iso-3743/``, a book on a page named
after its authors. ``/reference/errata/`` keeps its hand-written introduction
and what only the registry's own says (:func:`index_preamble`, which pins
by its digest each paragraph of the registry's introduction the index says in
its own words, so an edit to one stops the run instead of reaching no page),
and lists every family with every entry in it (through
``src/components/ErrataFamily.astro``, which reads the anchors off the family
pages as the build renders them); a link written against the old single page,
``/reference/errata/#<entry>``, still lands on the entry, because the index
sends a fragment it does not hold to the page that does
(``src/components/ErrataRouter.astro``).

The family pages are generated whole, frontmatter included. The index keeps
its hand-written introduction above a marker line, and everything below the
marker is replaced on every run. The transformation is purely textual and
deterministic (no timestamps, no environment-dependent text), so CI can diff a
fresh run against the committed pages exactly like it does for the generated
API reference (see the ``site-reports`` step of the ``guards-prose`` job in
.github/workflows/python-app.yml).

The Spanish pages transplant ``docs/ERRATA.es.md``, the hand-maintained
entry-for-entry translation of the registry. The English wording stays the
authoritative one (it is what has been or will be communicated to the issuing
bodies; both introductions say so), and this script holds the two editions
together: same number of ``##`` entries, same order, and each pair of headings
naming the same source document. A run fails before writing anything when the
editions drift. Entry *i* of the Spanish edition goes to the family page of
entry *i* of the English one, so the two languages split identically even
where a heading is translated past recognition ("Anexo 16 de la OACI").

**Every family names a document the bibliography describes.** An errata page
is about the documents its entries correct, and the site describes each
document it relies on once, on ``/reference/bibliography/``, from the
``references`` its pages declare. A run reads those references and stops when
a work a family corrects has no entry there in either language, or more than
one, naming each: a standards family corrects the editions its headings print
(:data:`DESIGNATED_AS` holds the ones the registry spells otherwise than the
guides), any other family the works its :data:`SOURCES` row lists.
``--list-unmatched`` prints that list and writes nothing. Each family page
names its works in a ``corrects`` field, by the fragment of each one's ``@id``
on the bibliography of its language, and the site names them in the page's
structured data as what the page is about (``site/src/lib/citations.mjs``,
``correctedWorks``); not in ``references``, which would rank an errata page
with the guides written to the documents it corrects.

Stdlib only. Regenerate with ``make site-reports``.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import pathlib
import posixpath
import re
import sys
import unicodedata
from typing import TYPE_CHECKING, Literal

from markdown_spans import drop_inline_spans_by_block, lines_read_whole
from site_target import base_path

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

ROOT = pathlib.Path(__file__).resolve().parent.parent
#: The two errata registers, written by hand in each language.
ERRATA = ROOT / "docs" / "ERRATA.md"
ERRATA_ES = ROOT / "docs" / "ERRATA.es.md"
CONTENT = ROOT / "site" / "src" / "content" / "docs"

#: Blob root used to rewrite the source documents' repo-relative links, which
#: point at files (tests, modules) that have no page on the site.
BLOB = "https://github.com/jmrplens/phonometry/blob/main"

#: The site's base path, which every internal link carries: that of the build
#: made with PHONOMETRY_SITE unset (site/src/data/site-targets.json, which the
#: build reads too).
SITE_BASE = base_path(None)

#: Where the errata pages live, under ``site/src/content/docs`` (and under
#: ``es/`` for the Spanish ones).
ERRATA_DIR = "reference/errata"

#: Everything below this line in the index page is generated. The marker is
#: written back on every run, so a page that lost it is simply re-marked. The
#: index is MDX, which has no HTML comments, so the marker is an MDX comment.
BEGIN = (
    "{{/* BEGIN GENERATED BODY - transplanted from {source} by "
    "scripts/generate_site_reports.py (`make site-reports`). "
    "Edit the source document, never the text below. */}}"
)
END = "{/* END GENERATED BODY */}"

#: The first line of every family page, which this script writes whole. It is
#: also how a stale page is recognised as this script's to delete: a file in
#: the errata folder without it was written by hand and is left alone.
PAGE_MARKER = (
    "<!-- Generated from docs/{source} by scripts/generate_site_reports.py "
    "(`make site-reports`). Edit the source document, never this page. -->"
)

#: A markdown link target: ``](target)``. Bare enough for these two documents,
#: which contain no reference-style links and no parentheses inside targets.
_LINK_RE = re.compile(r"\]\((?P<target>[^)\s]+)\)")

#: Absolute or in-page targets that must be left alone.
_ABSOLUTE_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)")

#: The longest frontmatter description a generated page may carry. The site
#: checks every built page at 160 characters (scripts/check-descriptions.mjs);
#: refusing here, a little under, names the family instead of a URL.
MAX_DESCRIPTION = 155

#: The longest frontmatter title the site's pages carry (the pull request
#: pipeline builds the site, and its titles are held to this).
MAX_TITLE = 57

Lang = Literal["en", "es"]


def rewrite_links(body: str, *, relative_to: str) -> str:
    """Point repo-relative markdown links at the GitHub blob.

    ``docs/ERRATA.md`` cites source modules and regression tests with paths
    relative to ``docs/`` (``../tests/reference_data/``). Those files have no
    route on the site, so the site copy must reach them on GitHub.

    :param body: Markdown body to rewrite.
    :type body: str
    :param relative_to: Repo-relative directory the links resolve against.
    :type relative_to: str
    :return: The body with every repo-relative link turned into a blob URL.
    :rtype: str
    """

    def replace(match: re.Match[str]) -> str:
        target = match.group("target")
        if _ABSOLUTE_RE.match(target):
            return match.group(0)
        path, _, anchor = target.partition("#")
        resolved = posixpath.normpath(posixpath.join(relative_to, path))
        return f"]({BLOB}/{resolved}{'#' + anchor if anchor else ''})"

    return _LINK_RE.sub(replace, body)


def body_from(source: pathlib.Path, *, start: re.Pattern[str]) -> str:
    """Return the source document from its first ``start`` line onwards.

    Drops whatever precedes it: the "do not hand-edit" file banner, the
    back-link to the docs index and the H1 (the page frontmatter supplies the
    site's own title, and a second H1 would break the heading order).

    :param source: Document to read.
    :type source: pathlib.Path
    :param start: Pattern matching the first line to keep.
    :type start: re.Pattern[str]
    :return: The retained body, with trailing whitespace stripped.
    :rtype: str
    :raises SystemExit: If no line matches ``start``.
    """
    lines = source.read_text(encoding="utf8").splitlines()
    for index, line in enumerate(lines):
        if start.match(line):
            body = "\n".join(lines[index:]).rstrip()
            return rewrite_links(body, relative_to=source.parent.name)
    sys.exit(
        f"{source.relative_to(ROOT)}: no line matches {start.pattern!r}. "
        "The document layout changed; update scripts/generate_site_reports.py."
    )


@dataclasses.dataclass(frozen=True)
class SaidOnIndex:
    """A paragraph of the registry's introduction the index says in its own words.

    The index printed both introductions, one after the other, and said twice
    that a defect listed is not a defect of the method; so the index leaves
    such a paragraph out (:func:`index_preamble`). Left out, an edit to it
    would reach no page, so it is pinned as it reads: a change to it stops the
    run until the index's introduction has been read again against it.
    """

    #: The words the paragraph opens with, which find it in the registry.
    opening: str
    #: :func:`paragraph_digest` of the paragraph as the index's introduction
    #: was last checked against it.
    digest: str
    #: The words the index's introduction says it in.
    words: str


@dataclasses.dataclass(frozen=True)
class Edition:
    """One language of the registry: where it is read and where it lands."""

    lang: Lang
    #: Document under ``docs/`` whose text is transplanted.
    source: pathlib.Path
    #: Pattern matching the first source line to keep (the registry's own
    #: introduction, which explains how to read every entry).
    start: re.Pattern[str]
    #: The paragraphs of the registry's introduction the index leaves out,
    #: because the index's own introduction says them. One stays left out only
    #: while it reads as pinned here and the index's introduction still
    #: carries the words it is said in (:func:`index_preamble`).
    said_on_index: tuple[SaidOnIndex, ...] = ()

    @property
    def folder(self) -> str:
        """The errata folder of this language, relative to the content root."""
        return ERRATA_DIR if self.lang == "en" else f"es/{ERRATA_DIR}"

    @property
    def index(self) -> str:
        """The index page of this language, relative to the content root."""
        return f"{self.folder}/index.mdx"


EDITIONS: tuple[Edition, ...] = (
    # The conformance report is not here. It used to be transplanted into two
    # pages, 109 kB of English table each, the Spanish one differing only in its
    # first heading. Those pages now render from ``docs/conformance.json``
    # through ``src/components/Conformance.astro``, which can do what a
    # transplanted table could not: rank the checks by how much of their
    # published tolerance they consume, filter, and give every row an anchor.
    # ``docs/CONFORMANCE.md`` stays as the text copy a GitHub reader and an
    # agent get; it is simply no longer copied into the site.
    Edition(
        lang="en",
        source=ERRATA,
        start=re.compile(r"^During the clean-room implementation"),
        said_on_index=(
            SaidOnIndex(
                "During the clean-room implementation",
                "7479672f3147b425cd939952cf3d606c97be80e92ae4a5427ba075235dc4b2f7",
                "Implementing a standard clean-room",
            ),
            SaidOnIndex(
                "The registry covers every kind",
                "393cb37e0af7f571039a044fd2c685b2ac69fddacbc5ab14425939f6eeba3a8f",
                "covers every kind of published source",
            ),
            SaidOnIndex(
                "Entries describe the specific printed",
                "8a3926e293102d5c6b26c89d50d54fdd38b7a9e6e0f406ac7e9cd3ee65666d9e",
                "never a defect of the *method*",
            ),
        ),
    ),
    Edition(
        lang="es",
        source=ERRATA_ES,
        start=re.compile(r"^Durante la implementación en sala limpia"),
        said_on_index=(
            SaidOnIndex(
                "Durante la implementación en sala limpia",
                "11e4e183e11c8cb875302939cb363c6c5fd07ef1a38715bebfc8330768911e3b",
                "Implementar una norma en sala limpia",
            ),
            SaidOnIndex(
                "El registro cubre todos los tipos",
                "fccf14e1f5ad30a5a6ed398871d0ee05fe373c5dbae04a83e646420981c0d203",
                "todos los tipos de fuente publicada",
            ),
            SaidOnIndex(
                "Las entradas describen las ediciones",
                "dcd88743bd70a4f22d93def8c77ef68852b8788a5bb85f7bddf7d87430af9941",
                "nunca es un defecto del *método*",
            ),
            SaidOnIndex(
                "Esta edición española traduce",
                "491ce21e5d75bef713771d6e4e3e07ad9e3c38508f28d7ffa87b886e41c56577",
                "La redacción autoritativa es la inglesa",
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Families: which page an entry belongs on.
# ---------------------------------------------------------------------------

#: A standard's designation as the registry writes one, from its adoption
#: prefix to its number: ``ISO 3743-2:2018``, ``UNE-EN ISO 9614-1:2010``,
#: ``E DIN 4150-2:2023-08``, ``IEC TS 61400-11-2:2024``, ``ECMA-418-1:2024``,
#: ``ITU-R BS.468-4``, ``ANSI S3.5-1997``, ``VDI 2081 Blatt 1:2001``. The
#: ``rest`` group runs to the end of the designation (parts, edition,
#: amendments), never into the prose after it.
#:
#: A national body's adoption prefix (``UNE-``, ``BS ``, ``DIN ``) is read
#: before the issuer, so ``DIN EN ISO 717-1`` is ISO 717 and ``DIN EN 61260``
#: is EN 61260; a standard of DIN's own (``DIN 4150-3``) leaves no issuer
#: after the prefix, and the expression falls back to reading DIN as the
#: issuer. ``ISO/IEC`` is not read: whether a joint document belongs on an
#: ISO page or one of its own is a choice to make the day the registry first
#: cites one, and until then :func:`family_of` stops on it and says so.
_DESIGNATION = re.compile(
    r"(?:UNE-|BS |DIN )?(?P<draft>E )?"
    r"(?P<issuer>EN ISO|ISO(?:/(?:TS|TR|PAS|DIS))?|IEC(?: TS| TR)?|EN|CEN(?:/TS)?|DIN|ECMA"
    r"|ITU-R BS|ANSI(?:/ASA)?|VDI)"
    r"(?P<sep>[ .-])(?P<number>S?\d+(?:\.\d+)?)(?P<rest>[^\s,()\"'«»“”]*(?: Blatt [^\s,()]+)?)"
)

#: The body a family is keyed on, for each way the registry writes an issuer:
#: a technical specification, report or draft of ISO is still ISO, a European
#: adoption of an ISO standard (``EN ISO``) is that standard, a CEN technical
#: specification belongs with the EN series of its number, and ANSI/ASA is
#: ANSI as the Acoustical Society publishes it.
_CANONICAL_ISSUER = {
    "EN ISO": "ISO",
    "ISO/TS": "ISO",
    "ISO/TR": "ISO",
    "ISO/PAS": "ISO",
    "ISO/DIS": "ISO",
    "IEC TS": "IEC",
    "IEC TR": "IEC",
    "CEN": "EN",
    "CEN/TS": "EN",
    "ANSI/ASA": "ANSI",
}

#: A heading that opens with what reads as a standard's designation, one or
#: more capitalised issuer words and a number (``ISO/IEC 17025``,
#: ``ASTM C423``), which :data:`_DESIGNATION` does not know. It tells the two
#: fixes apart when :func:`family_of` stops: a standard needs its prefix
#: taught to the expression, and a row in :data:`SOURCES` would file it under
#: the books and papers.
_LOOKS_LIKE_A_DESIGNATION = re.compile(r"^(?:[A-Z]{2,}[ /.-])+[A-Z]*\s?S?\d")

#: Families that are one document line under two issuers. EN 12354:2000 was
#: replaced by EN ISO 12354:2017, and EN 61260 and EN 61094 are the CENELEC
#: adoptions of the IEC series, so a reader looking for either finds both on
#: one page. Keyed and valued by slug; a slug never moves once published.
ALIASES = {
    "en-12354": "iso-12354",
    "en-61260": "iec-61260",
    "en-61094": "iec-61094",
}

#: The order the standards groups are listed in on the index, by issuer.
_ISSUER_ORDER = ("ISO", "IEC", "EN", "DIN", "ANSI", "ECMA", "ITU-R BS", "VDI")


@dataclasses.dataclass(frozen=True)
class Work:
    """A document an errata family corrects, as the site's bibliography names it.

    The bibliography is what the guides cite: every entry of a page's
    frontmatter ``references`` is a work, described once on
    ``/reference/bibliography/`` and named from every page that cites it
    (``site/src/lib/citations.mjs``). A work is found there by what names it
    the same way on every page: a standard by its designation, a work with a
    DOI by the DOI, and anything else by its type, the surname of its first
    author or its organization, and its year, with the title where one author
    or body issued two works of a kind in one year.

    A Spanish page writes some designations in Spanish ("Recomendación UIT-R
    BS.468-4", "8.ª ed."); ``designation_es`` is the designation there, where
    it differs.
    """

    designation: str | None = None
    designation_es: str | None = None
    doi: str | None = None
    #: The frontmatter ``type`` (``book``, ``report``, ...).
    kind: str | None = None
    #: The first author's surname, or the organization written out.
    who: str | None = None
    year: int | None = None
    title: str | None = None

    def matches(self, ref: Mapping[str, object], lang: Lang) -> bool:
        """Whether a frontmatter reference describes this work.

        :param ref: One entry of a page's ``references``.
        :type ref: Mapping[str, object]
        :param lang: The language of the page it is on.
        :type lang: Lang
        :return: ``True`` when every field this work is named by agrees.
        :rtype: bool
        """
        if self.designation is not None:
            wanted = (
                self.designation_es
                if lang == "es" and self.designation_es
                else self.designation
            )
            return ref.get("type") == "standard" and ref.get("designation") == wanted
        if self.doi is not None:
            return str(ref.get("doi", "")).lower() == self.doi.lower()
        authors = ref.get("authors")
        first = authors[0] if isinstance(authors, list) and authors else None
        surname = str(first).split(",")[0].strip() if first is not None else None
        return (
            ref.get("type") == self.kind
            and self.who in (surname, ref.get("organization"))
            and ref.get("year") == self.year
            and (self.title is None or ref.get("title") == self.title)
        )

    def __str__(self) -> str:
        """The work as a message names it."""
        if self.designation is not None:
            return self.designation
        if self.doi is not None:
            return f"doi:{self.doi}"
        title = f", {self.title!r}" if self.title else ""
        return f"{self.kind} by {self.who} ({self.year}){title}"


@dataclasses.dataclass(frozen=True)
class Source:
    """A published source that is not a standard: a book, a paper, a guide.

    Their headings name them in prose ("Long, Architectural Acoustics 2e
    (2014)", "Allard & Atalla 2e (2009)"), which no rule reads reliably, so
    each is listed here by hand with the name its page carries and the works
    it corrects. A heading that matches neither a designation nor a row here
    fails the run, which is how a new kind of source gets its row.
    """

    #: URL segment of the family page. Never changed once published.
    slug: str
    #: Matched against the start of the English heading.
    pattern: re.Pattern[str]
    #: The name the page and the index use, per language.
    name_en: str
    name_es: str
    #: The Spanish article the name takes in running text ("el", "la"), so a
    #: title reads "Erratas del Anexo 16 de la OACI" and not "de Anexo 16".
    #: Empty for an author or a designation, which take none.
    article_es: str = ""
    #: The works the family's entries correct, as the bibliography names them
    #: (:class:`Work`). Every one has to be there, in both languages.
    corrects: tuple[Work, ...] = ()


def _source(
    slug: str,
    pattern: str,
    name_en: str,
    name_es: str | None = None,
    article_es: str = "",
    *,
    corrects: tuple[Work, ...],
) -> Source:
    return Source(
        slug, re.compile(pattern), name_en, name_es or name_en, article_es, corrects
    )


SOURCES: tuple[Source, ...] = (
    _source(
        "ainslie",
        r"Ainslie\b",
        "Ainslie (2010)",
        corrects=(Work(doi="10.1007/978-3-540-87662-5"),),
    ),
    _source(
        "allard-atalla",
        r"Allard & Atalla\b",
        "Allard & Atalla (2009)",
        corrects=(Work(doi="10.1002/9780470747339"),),
    ),
    _source(
        "arau-puchades",
        r"Arau-Puchades\b",
        "Arau-Puchades (1999)",
        corrects=(Work(kind="book", who="Arau-Puchades", year=1999),),
    ),
    _source(
        "ashrae",
        r"ASHRAE\b",
        "ASHRAE (2019)",
        corrects=(
            Work(
                kind="report",
                who="American Society of Heating, Refrigerating and Air-Conditioning Engineers",
                year=2019,
            ),
        ),
    ),
    _source(
        "attenborough-van-renterghem",
        r"Attenborough & Van Renterghem\b",
        "Attenborough & Van Renterghem (2021)",
        corrects=(Work(doi="10.1201/9780429470806"),),
    ),
    _source(
        "barham-barrera-figueroa-avison",
        r"Barham\b",
        "Barham, Barrera-Figueroa & Avison (2014)",
        corrects=(Work(doi="10.1088/0026-1394/51/3/129"),),
    ),
    _source(
        "bendat-piersol",
        r"Bendat & Piersol\b",
        "Bendat & Piersol (2010)",
        corrects=(Work(doi="10.1002/9781118032428"),),
    ),
    _source(
        "bies-hansen-howard",
        r"Bies\b",
        "Bies, Hansen & Howard (2017)",
        corrects=(Work(doi="10.1201/9781351228152"),),
    ),
    _source(
        "cox-dantonio",
        r"Cox & D'Antonio\b",
        "Cox & D'Antonio (2017)",
        corrects=(Work(doi="10.1201/9781315369211"),),
    ),
    _source(
        "directive-eu-2015-996",
        r"(?:Commission )?Directive \(EU\) 2015/996\b",
        "Directive (EU) 2015/996",
        "Directiva (UE) 2015/996",
        "la",
        corrects=(Work(designation="Directive (EU) 2015/996"),),
    ),
    _source(
        "ecac-doc-29",
        r"ECAC Doc 29\b",
        "ECAC Doc 29",
        # Every entry is on the fifth edition's Volume 2, one of two volumes
        # issued under the same report number in the same year.
        corrects=(
            Work(
                kind="report",
                who="European Civil Aviation Conference",
                year=2026,
                title=(
                    "Report on standard method of computing noise contours around "
                    "civil airports, Volume 2: Technical guide"
                ),
            ),
        ),
    ),
    _source(
        "harris",
        r"Harris\b",
        "Harris (1995)",
        corrects=(Work(kind="book", who="Harris", year=1995),),
    ),
    _source(
        "icao-annex-16",
        r"ICAO Annex 16\b",
        "ICAO Annex 16",
        "Anexo 16 de la OACI",
        "el",
        corrects=(
            Work(
                designation="ICAO Annex 16, Vol. I, 8th ed.",
                designation_es="ICAO Annex 16, Vol. I, 8.ª ed.",
            ),
        ),
    ),
    _source(
        "jarvis",
        r"Jarvis\b",
        "Jarvis (1996)",
        corrects=(Work(kind="report", who="Jarvis", year=1996),),
    ),
    _source(
        "jimenez",
        r"Jiménez\b",
        "Jiménez et al. (2017)",
        # The slit-radiation entry is on both papers of 2017, the second on the
        # Applied Sciences one alone.
        corrects=(
            Work(doi="10.3390/app7060618"),
            Work(doi="10.1038/s41598-017-05710-5"),
        ),
    ),
    _source(
        "long",
        r"Long, Architectural Acoustics\b",
        "Long (2014)",
        corrects=(Work(doi="10.1016/C2012-0-03257-5"),),
    ),
    _source("maa", r"Maa\b", "Maa (1998)", corrects=(Work(doi="10.1121/1.423870"),)),
    _source(
        "mechel",
        r"Mechel\b",
        "Mechel (2008)",
        corrects=(Work(doi="10.1007/978-3-540-76833-3"),),
    ),
    _source(
        "medwin-clay",
        r"Medwin & Clay\b",
        "Medwin & Clay (1998)",
        corrects=(Work(kind="book", who="Medwin", year=1998),),
    ),
    _source(
        "nmfs",
        r"NMFS\b",
        "NMFS (2024)",
        corrects=(
            Work(kind="report", who="National Marine Fisheries Service", year=2024),
        ),
    ),
    _source(
        "norah2",
        r"NORAH2\b",
        "NORAH2 rotorcraft guidance",
        "guía de rotorcraft NORAH2",
        "la",
        corrects=(Work(kind="report", who="Olsen", year=2024),),
    ),
    _source(
        "norton-karczub",
        r"Norton & Karczub\b",
        "Norton & Karczub (2003)",
        corrects=(Work(doi="10.1017/CBO9781139163927"),),
    ),
    _source(
        "osses-garcia-kohlrausch",
        r"Osses\b",
        "Osses, García & Kohlrausch (2016)",
        corrects=(Work(doi="10.1121/2.0000410"),),
    ),
    _source(
        "randi",
        r"RANDI\b",
        "RANDI 3.1 Physics Description",
        corrects=(Work(kind="report", who="Breeding", year=1996),),
    ),
    _source(
        "real-decreto-1367-2007",
        r"Real Decreto 1367/2007\b",
        "Real Decreto 1367/2007",
        article_es="el",
        corrects=(
            Work(
                designation="RD 1367/2007 (BOE-A-2007-18397), consolidated text",
                designation_es="RD 1367/2007 (BOE-A-2007-18397), texto consolidado",
            ),
        ),
    ),
    _source(
        "rossing",
        r"Rossing\b",
        "Rossing (2014)",
        corrects=(Work(kind="book", who="Rossing", year=2014),),
    ),
    _source(
        "southall",
        r"Southall\b",
        "Southall et al. (2019)",
        corrects=(Work(doi="10.1578/AM.45.2.2019.125"),),
    ),
    _source(
        "ver-beranek",
        r"Ver & Beranek\b",
        "Ver & Beranek (2006)",
        corrects=(Work(doi="10.1002/9780470172568"),),
    ),
    _source(
        "vigran",
        r"Vigran\b",
        "Vigran (2008)",
        corrects=(Work(doi="10.1201/9781482266016"),),
    ),
)

#: The registry's last ``##`` section, which is not an entry but a list of
#: properties of the sources that look like misprints and are not. It gets a
#: page of its own rather than a family.
NOT_ERRATA_HEADING = "Related source properties that are not errata"
NOT_ERRATA_SLUG = "not-errata"

Group = Literal["standards", "other", "not-errata"]


@dataclasses.dataclass(frozen=True)
class Family:
    """The page an entry belongs on."""

    slug: str
    group: Group
    #: For a standard, the issuer and number it is keyed on (``ISO 3743``),
    #: which sorts the index; empty for every other source.
    key: tuple[str, int, str] | None
    name_en: str
    name_es: str
    article_es: str = ""
    #: The works a family of books, papers and guidance corrects; a
    #: standards family's are its printed editions (:func:`corrected_works`).
    corrects: tuple[Work, ...] = ()


@dataclasses.dataclass(frozen=True)
class Designation:
    """A standard's designation found in a heading."""

    #: As printed, adoption prefix and edition included.
    text: str
    #: The family slug it belongs to.
    slug: str
    #: The issuer and number a reader knows the series by (``ISO/TS 12913``).
    series: str
    #: Canonical issuer and number, for sorting.
    key: tuple[str, int, str]


def _slug_part(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def designations(heading: str) -> list[Designation]:
    """Every standard's designation a heading names, in order.

    :param heading: An entry heading, without its ``##``.
    :type heading: str
    :return: The designations, each with the family it belongs to.
    :rtype: list[Designation]
    """
    found: list[Designation] = []
    for match in _DESIGNATION.finditer(heading):
        printed_issuer = match.group("issuer")
        issuer = _CANONICAL_ISSUER.get(printed_issuer, printed_issuer)
        number = match.group("number")
        slug = f"{_slug_part(issuer)}-{_slug_part(number)}"
        slug = ALIASES.get(slug, slug)
        shown_issuer = "ISO" if printed_issuer == "EN ISO" else printed_issuer
        series = f"{shown_issuer}{match.group('sep')}{number}"
        digits = re.search(r"\d+", number)
        order = (
            _ISSUER_ORDER.index(issuer)
            if issuer in _ISSUER_ORDER
            else len(_ISSUER_ORDER)
        )
        key = (f"{order:02d}", int(digits.group(0)) if digits else 0, number)
        text = match.group(0).strip().rstrip(".")
        found.append(Designation(text=text, slug=slug, series=series, key=key))
    return found


def family_of(heading: str) -> Family:
    """The family page an English entry heading belongs on.

    A heading that opens with a standard's designation belongs to that
    standard's series, named after every way the registry writes it (see
    :func:`series_names`); any other heading must open with the name of a
    :data:`SOURCES` row.

    :param heading: An English entry heading, without its ``##``.
    :type heading: str
    :return: The family.
    :rtype: Family
    :raises SystemExit: If the heading opens with neither.
    """
    if heading == NOT_ERRATA_HEADING:
        return Family(
            slug=NOT_ERRATA_SLUG,
            group="not-errata",
            key=None,
            name_en="Source properties that are not errata",
            name_es="Propiedades de las fuentes que no son erratas",
        )
    first = _DESIGNATION.match(heading)
    if first is not None:
        designation = designations(heading)[0]
        return Family(
            slug=designation.slug,
            group="standards",
            key=designation.key,
            name_en=designation.series,
            name_es=designation.series,
        )
    for source in SOURCES:
        if source.pattern.match(heading):
            return Family(
                slug=source.slug,
                group="other",
                key=None,
                name_en=source.name_en,
                name_es=source.name_es,
                article_es=source.article_es,
                corrects=source.corrects,
            )
    if _LOOKS_LIKE_A_DESIGNATION.match(heading):
        sys.exit(
            f"docs/ERRATA.md: the entry {heading!r} opens with what looks like a "
            "standard's designation that scripts/generate_site_reports.py does not "
            "read. Teach _DESIGNATION its prefix and _CANONICAL_ISSUER the series it "
            "belongs to; a row in SOURCES would file a standard under 'Guidance, "
            "regulations, books and papers'. If it is not a standard, add a row to "
            "SOURCES naming the page it belongs on."
        )
    sys.exit(
        f"docs/ERRATA.md: the entry {heading!r} opens with neither a standard's "
        "designation nor a source scripts/generate_site_reports.py knows. Add a "
        "row to SOURCES naming the page it belongs on."
    )


# ---------------------------------------------------------------------------
# The registry, read into entries.
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Registry:
    """One edition of the registry, cut at its ``##`` headings."""

    #: The registry's own introduction, everything before the first entry.
    preamble: str
    #: Each entry's heading (without ``## ``) and its full text.
    entries: tuple[tuple[str, str], ...]


#: A separator line the registry draws between runs of entries. It belongs to
#: the single document, not to the entry it happens to follow.
_RULE = re.compile(r"^-{3,}\s*$")


def _trim(lines: Sequence[str]) -> str:
    kept = list(lines)
    while kept and (not kept[-1].strip() or _RULE.match(kept[-1])):
        kept.pop()
    return "\n".join(kept)


def read_registry(edition: Edition) -> Registry:
    """Cut one edition of the registry into its introduction and entries.

    :param edition: The edition to read.
    :type edition: Edition
    :return: The registry, links already pointed at the GitHub blob.
    :rtype: Registry
    """
    lines = body_from(edition.source, start=edition.start).splitlines()
    starts = [index for index, line in enumerate(lines) if line.startswith("## ")]
    if not starts:
        sys.exit(f"{edition.source.relative_to(ROOT)}: no ``##`` entries found.")
    preamble = _trim(lines[: starts[0]])
    entries = []
    for position, begin in enumerate(starts):
        end = starts[position + 1] if position + 1 < len(starts) else len(lines)
        entries.append((lines[begin][3:].strip(), _trim(lines[begin:end])))
    return Registry(preamble=preamble, entries=tuple(entries))


# ---------------------------------------------------------------------------
# Page text.
# ---------------------------------------------------------------------------


def _yaml(text: str) -> str:
    """A double-quoted YAML scalar."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _join(items: Sequence[str], lang: Lang) -> str:
    """``a, b and c``, with the Spanish conjunction where Spanish needs it.

    Spanish writes ``e`` for ``y`` before a word that starts with the sound
    /i/, which every ``ISO`` and ``IEC`` here does: "ISO 3741 e ISO 3744".
    """
    if len(items) == 1:
        return items[0]
    head, last = ", ".join(items[:-1]), items[-1]
    if lang == "en":
        return f"{head} and {last}"
    word = "e" if last[:1] in {"I", "i", "Í"} else "y"
    return f"{head} {word} {last}"


def series_names(slug: str, found: Sequence[Designation]) -> list[str]:
    """Every series a standards family gathers, the one it is keyed on first.

    The caller joins them in its own language (:func:`_join`), which is what
    lets Spanish write "e" before a series that starts with the sound /i/.

    :param slug: The family's slug.
    :type slug: str
    :param found: Every designation of the family, in registry order.
    :type found: Sequence[Designation]
    :return: For example ``["ISO 12354", "EN 12354"]``.
    :rtype: list[str]
    """
    series = list(dict.fromkeys(d.series for d in found))
    keyed = [s for s in series if f"{_slug_part(s.split()[0])}-" in f"{slug}-"]
    return keyed[:1] + [s for s in series if s not in keyed[:1]]


def editions_of(found: Sequence[Designation]) -> list[str]:
    """The printed editions a family's entries are about, in registry order.

    A designation written without its edition is dropped when the same one is
    also written with it ("IEC 60268-1" beside "IEC 60268-1:1985").

    :param found: Every designation of the family, in registry order.
    :type found: Sequence[Designation]
    :return: The distinct designations as printed.
    :rtype: list[str]
    """
    texts = list(dict.fromkeys(d.text for d in found))
    return [
        text
        for text in texts
        if not any(other != text and other.startswith(text + ":") for other in texts)
    ]


@dataclasses.dataclass(frozen=True)
class FamilyPage:
    """Everything one family page and its index line need."""

    family: Family
    #: Positions of the family's entries in the registry, in order.
    positions: tuple[int, ...]
    #: Printed editions of a standards family (empty for any other source).
    editions: tuple[str, ...]
    name_en: str
    name_es: str
    #: Each of its entries whose defect other documents print too, by its
    #: position in the registry, with those documents (:data:`SHARED_PRINT`).
    shared: tuple[tuple[int, tuple[str, ...]], ...] = ()

    def name(self, lang: Lang) -> str:
        """The family's name as the index lists it."""
        return self.name_en if lang == "en" else self.name_es

    def of(self) -> str:
        """The Spanish "de" phrase for the family: "de ISO 3743", "del Anexo 16"."""
        article = self.family.article_es
        if article == "el":
            return f"del {self.name_es}"
        if article:
            return f"de {article} {self.name_es}"
        return f"de {self.name_es}"

    def about(self) -> str:
        """The Spanish "sobre" phrase for the family, with its article."""
        article = self.family.article_es
        return f"sobre {article} {self.name_es}" if article else f"sobre {self.name_es}"


def plan_families(headings: Sequence[str]) -> list[FamilyPage]:
    """Assign every English entry heading to its family, in index order.

    :param headings: The English entry headings, in registry order.
    :type headings: Sequence[str]
    :return: One page per family: standards by issuer and number, then every
        other source by slug, then the page of properties that are not errata.
    :rtype: list[FamilyPage]
    """
    families: dict[str, Family] = {}
    positions: dict[str, list[int]] = {}
    found: dict[str, list[Designation]] = {}
    for position, heading in enumerate(headings):
        family = family_of(heading)
        families.setdefault(family.slug, family)
        positions.setdefault(family.slug, []).append(position)
        if family.group == "standards":
            found.setdefault(family.slug, []).extend(
                d for d in designations(heading) if d.slug == family.slug
            )
    pages = []
    for slug, family in families.items():
        own = found.get(slug, [])
        if family.group == "standards":
            series = series_names(slug, own)
            name_en = _join(series, "en")
            name_es = _join(series, "es")
        else:
            name_en, name_es = family.name_en, family.name_es
        pages.append(
            FamilyPage(
                family=family,
                positions=tuple(positions[slug]),
                editions=tuple(editions_of(own)),
                name_en=name_en,
                name_es=name_es,
                shared=tuple(
                    (position, SHARED_PRINT[headings[position]])
                    for position in positions[slug]
                    if headings[position] in SHARED_PRINT
                ),
            )
        )
    rank = {"standards": 0, "other": 1, "not-errata": 2}
    return sorted(
        pages,
        key=lambda page: (
            rank[page.family.group],
            page.family.key or ("", 0, ""),
            page.family.slug,
        ),
    )


def _count(n: int, lang: Lang) -> str:
    if lang == "en":
        return f"{n} defect" if n == 1 else f"{n} defects"
    return f"{n} defecto" if n == 1 else f"{n} defectos"


def page_title(page: FamilyPage, lang: Lang) -> str:
    """The frontmatter title of a family page."""
    if page.family.group == "not-errata":
        return page.name(lang)
    return f"Errata in {page.name(lang)}" if lang == "en" else f"Erratas {page.of()}"


def search_title(page: FamilyPage) -> str | None:
    """The title the site search ranks a family page by, if not its own.

    A family page is titled after the document it is about ("Errata in VDI
    2081"), and the site search gives a title five times the weight of the
    text. Ranked by that title, a page whose title is a designation came above
    the guides written to the document on a search for it, which is the one
    search the site's ranking exists to win for those guides
    (``site/src/lib/search-ranking.mjs``); and ranked by the register's name,
    two of the 95 pages came above the registry's own index on a search for
    "errata". So the page is ranked by no title at all, an empty one: its text
    is indexed as any page's, which is what finds it for its document and the
    register's word together ("Allard Atalla errata"), and the search panel
    still shows its own title. The page of properties that are not errata
    names no document and keeps its title, at the weight :func:`search_weight`
    gives it.

    :param page: The family.
    :type page: FamilyPage
    :return: The ranking title, empty, or ``None`` to rank the page by its own.
    :rtype: str | None
    """
    if page.family.group == "not-errata":
        return None
    return ""


#: The weight the site search gives the page of properties that are not
#: errata, against 1 for every other page. It is the one page of the registry
#: ranked by its own title, and that title carries the register's word as the
#: index's does ("Propiedades de las fuentes que no son erratas"); at full
#: weight the shorter page came first for "erratas" and "registro de erratas".
#: At 0.8 the index is first for both, by 1 %, and the page still comes first
#: for its own name ("properties not errata", "no son erratas"), five times and
#: 1.4 times ahead of the index. Measured over the built index;
#: ``check:search`` holds the order of all of them.
SEARCH_WEIGHT = 0.8


def search_weight(page: FamilyPage) -> float | None:
    """The search weight a family page is indexed at, if not the usual one.

    :param page: The family.
    :type page: FamilyPage
    :return: :data:`SEARCH_WEIGHT` for the page of properties that are not
        errata, ``None`` for every other page.
    :rtype: float | None
    """
    return SEARCH_WEIGHT if page.family.group == "not-errata" else None


def page_description(page: FamilyPage, lang: Lang) -> str:
    """The frontmatter description of a family page, unique by its name."""
    n = len(page.positions)
    name = page.name(lang)
    if page.family.group == "not-errata":
        if lang == "en":
            return (
                "Properties of the published sources that look like misprints "
                "and are not, recorded so that nobody corrects the library to "
                "match them."
            )
        return (
            "Propiedades de las fuentes publicadas que parecen erratas y no lo "
            "son, registradas para que nadie corrija la biblioteca para "
            "ajustarse a ellas."
        )
    if lang == "en":
        each = "about it" if n == 1 else "about each"
        return (
            f"Errata in {name}: {_count(n, lang)} in the printed text, with the "
            f"evidence and what phonometry does {each}."
        )
    each = "al respecto" if n == 1 else "con cada uno"
    return (
        f"Erratas {page.of()}: {_count(n, lang)} del texto impreso, con la "
        f"evidencia y lo que hace phonometry {each}."
    )


def _index_url(lang: Lang) -> str:
    prefix = "" if lang == "en" else "/es"
    return f"{SITE_BASE}{prefix}/{ERRATA_DIR}/"


def page_intro(page: FamilyPage, lang: Lang) -> str:
    """The paragraph a family page opens with, above its entries."""
    index = _index_url(lang)
    n = len(page.positions)
    if page.family.group == "not-errata":
        if lang == "en":
            return (
                f"The [errata registry]({index}) also records properties of "
                "the published sources that look like defects and are not: "
                "a difference the source discloses itself, a rounding it "
                "shares with its family, a value that is right for a form of "
                "the material the other books do not describe. They are kept "
                'here so that a future reader does not "fix" the library to '
                "match them."
            )
        return (
            f"El [registro de erratas]({index}) recoge también propiedades de "
            "las fuentes publicadas que parecen defectos y no lo son: una "
            "diferencia que la propia fuente declara, un redondeo que comparte "
            "con su familia, un valor correcto para una forma del material que "
            "los otros libros no describen. Se guardan aquí para que nadie, en "
            "el futuro, «corrija» la biblioteca para ajustarse a ellas."
        )
    if lang == "en":
        about = _join(list(page.editions), lang) if page.editions else page.name(lang)
        lead = (
            f"This is the entry of the [errata registry]({index}) on {about}."
            if n == 1
            else (
                f"These are the {n} entries of the [errata registry]({index}) "
                f"on {about}, in the order the registry lists them."
            )
        )
        return (
            f"{lead} The registry's introduction says how each claim is "
            "checked against the printed page and what the status of an entry "
            "means."
        )
    about = (
        f"sobre {_join(list(page.editions), lang)}" if page.editions else page.about()
    )
    lead = (
        f"Esta es la entrada del [registro de erratas]({index}) {about}."
        if n == 1
        else (
            f"Estas son las {n} entradas del [registro de erratas]({index}) "
            f"{about}, en el orden en que las recoge el registro."
        )
    )
    return (
        f"{lead} La introducción del registro explica cómo se comprueba cada "
        "afirmación contra la página impresa y qué significa el estado de una "
        "entrada. La redacción autoritativa es la inglesa; las citas "
        "textuales, las matemáticas y los valores impresos se reproducen sin "
        "traducir."
    )


#: A TeX command that only sets a letter's face, dropped from an anchor.
_TEX_FACE = re.compile(r"\\(?:mathrm|mathbf|mathit|text)(?![A-Za-z])")


def entry_anchor(heading: str) -> str | None:
    r"""The ASCII fragment an entry is linked by, where its own id is not one.

    The site gives a heading an id that keeps its letters, accents and Greek
    included, and Markdown percent-encodes a link to one, which then names no
    id as it is written (docs/contributing, F13). Marks such as ``°`` and
    narrow spaces reach no id, so they ask for no anchor. The id of a heading
    with mathematics is made from the typeset formula, where a TeX command
    may be any letter (``\sigma`` is σ), so a formula with one counts as a
    letter outside ASCII. Every other heading is linked by its own id.

    :param heading: The entry's heading, without its ``##``.
    :type heading: str
    :return: The fragment, or ``None`` for a heading whose id is ASCII.
    :rtype: str | None
    """
    plain = _TEX_FACE.sub("", heading)
    formulas = "".join(plain.split("$")[1::2])
    letters = any(not char.isascii() and char.isalnum() for char in plain)
    if not letters and not re.search(r"\\[A-Za-z]", formulas):
        return None
    return _id_slug(plain)


def linked_anchor(heading: str) -> str:
    """The ASCII fragment of an entry another page links (:func:`shared_pointers`).

    It is :func:`entry_anchor` where the heading needs one, and otherwise the
    same rule applied to a heading that does not, so this script writes the
    fragment of every link it makes and never has to know the id the site
    gives a heading.

    :param heading: The entry's heading, without its ``##``.
    :type heading: str
    :return: The fragment.
    :rtype: str
    """
    return entry_anchor(heading) or _id_slug(_TEX_FACE.sub("", heading))


def anchored_entries(
    entries: Sequence[tuple[str, str]],
    *,
    where: str,
    linked: Collection[str] = (),
) -> str:
    """The entries of a family page, each under its ASCII anchor if it needs one.

    :param entries: Each entry's heading and its whole text.
    :type entries: Sequence[tuple[str, str]]
    :param where: The page they are written on, for the error.
    :type where: str
    :param linked: The headings of the entries another page links, which carry
        their anchor whether they need one or not (:func:`linked_anchor`).
    :type linked: Collection[str]
    :return: The entries, one blank line between them.
    :rtype: str
    :raises SystemExit: If two entries of the page would share an anchor.
    """
    seen: set[str] = set()
    blocks: list[str] = []
    for heading, text in entries:
        anchor = linked_anchor(heading) if heading in linked else entry_anchor(heading)
        if anchor is not None:
            if anchor in seen:
                sys.exit(
                    f"{where}: two entries would be linked by #{anchor}; "
                    "word one of their headings otherwise."
                )
            seen.add(anchor)
            blocks.append(f'<span id="{anchor}"></span>')
        blocks.append(text)
    return "\n\n".join(blocks)


def render_family(
    page: FamilyPage,
    edition: Edition,
    registry: Registry,
    corrects: Sequence[str] = (),
    corrects_also: Sequence[str] = (),
    pointers: Sequence[str] = (),
) -> str:
    """The whole text of one family page.

    :param page: The family.
    :type page: FamilyPage
    :param edition: The language to render.
    :type edition: Edition
    :param registry: That language's registry.
    :type registry: Registry
    :param corrects: The bibliography's fragment identifiers of the works the
        family corrects, in that language (:func:`corrected_fragments`). They
        become the page's ``corrects`` field, which the site's structured data
        reads to say what the page is about.
    :type corrects: Sequence[str]
    :param corrects_also: The fragments of the works that print the defect of
        one of its entries too (:func:`shared_fragments`), its
        ``correctsAlso`` field.
    :type corrects_also: Sequence[str]
    :param pointers: The paragraphs that lead from the page to entries filed on
        other pages whose defect its documents print (:func:`shared_pointers`).
    :type pointers: Sequence[str]
    :return: The page, newline-terminated.
    :rtype: str
    """
    lang = edition.lang
    body = anchored_entries(
        [registry.entries[position] for position in page.positions],
        where=f"{page.family.slug} ({lang})",
        linked={registry.entries[position][0] for position, _ in page.shared},
    )
    ranked_by = search_title(page)
    weight = search_weight(page)
    search = f"searchTitle: {_yaml(ranked_by)}\n" if ranked_by is not None else ""
    if weight is not None:
        search += f"searchWeight: {weight}\n"
    corrected = "".join(f"  - {_yaml(fragment)}\n" for fragment in corrects)
    if corrected:
        corrected = f"corrects:\n{corrected}"
    also = "".join(f"  - {_yaml(fragment)}\n" for fragment in corrects_also)
    if also:
        corrected += f"correctsAlso:\n{also}"
    leads = "".join(f"{pointer}\n\n" for pointer in pointers)
    return (
        "---\n"
        f"title: {_yaml(page_title(page, lang))}\n"
        f"description: {_yaml(page_description(page, lang))}\n"
        f"{search}"
        f"{corrected}"
        "---\n\n"
        f"{PAGE_MARKER.format(source=edition.source.name)}\n\n"
        f"{page_intro(page, lang)}\n\n"
        f"{leads}"
        f"{body}\n"
    )


_GROUP_HEADINGS: dict[Group, dict[Lang, str]] = {
    "standards": {"en": "Standards", "es": "Normas"},
    "other": {
        "en": "Guidance, regulations, books and papers",
        "es": "Guías, reglamentos, libros y artículos",
    },
    "not-errata": {
        "en": "Properties that are not errata",
        "es": "Propiedades que no son erratas",
    },
}

_GROUP_LEADS: dict[Group, dict[Lang, str]] = {
    "standards": {
        "en": (
            "One page per series, which gathers its parts, its editions and "
            "its national adoptions."
        ),
        "es": (
            "Una página por serie, que reúne sus partes, sus ediciones y sus "
            "adopciones nacionales."
        ),
    },
    "other": {
        "en": "One page per document, named after its authors or its issuer.",
        "es": "Una página por documento, con el nombre de sus autores o de quien lo emite.",
    },
    "not-errata": {
        "en": (
            "Properties of the sources that look like misprints and are not, "
            "recorded so that nobody corrects the library to match them."
        ),
        "es": (
            "Propiedades de las fuentes que parecen erratas y no lo son, "
            "registradas para que nadie corrija la biblioteca para ajustarse "
            "a ellas."
        ),
    },
}

#: What the MDX index may not carry outside inline code: a brace opens a
#: JavaScript expression and ``<`` an element, so a stray one in the
#: registry's introduction would either fail the build or, worse, render
#: something other than the text.
_MDX_HAZARD = re.compile(r"[{}<]")


def _mdx_safe(text: str, *, where: str) -> str:
    """*text*, or the run stopped at a brace or a ``<`` MDX would read as code.

    Inline code is stepped over as the site reads it
    (:mod:`markdown_spans`): a backtick behind a backslash is shown and opens
    no span, so a brace after it is refused.
    """
    lines = text.splitlines()
    shown = lines_read_whole(
        lines, lambda page: drop_inline_spans_by_block(page, kind="mdx")
    )
    for line_number, (line, prose) in enumerate(
        zip(lines, shown, strict=True), start=1
    ):
        if _MDX_HAZARD.search(prose):
            sys.exit(
                f"{where}, line {line_number}: {line.strip()!r} carries a brace "
                "or a '<' outside inline code, which MDX would read as code. "
                "The index page is MDX; keep the registry's introduction to "
                "plain markdown."
            )
    return text


def _attribute(text: str) -> str:
    """An MDX attribute value in double quotes."""
    if '"' in text:
        sys.exit(f"a family name with a double quote cannot be an attribute: {text!r}")
    return f'"{text}"'


def _words(text: str) -> str:
    """The text with every run of whitespace one space, as a reader sees it."""
    return " ".join(text.split())


def paragraph_digest(paragraph: str) -> str:
    """The SHA-256 of a paragraph as a reader sees it, in hexadecimal.

    Rewrapping the paragraph leaves it unchanged; any edit to its words, its
    punctuation or its links changes it.

    :param paragraph: One paragraph of the registry's introduction.
    :type paragraph: str
    :return: The 64 hexadecimal digits of the SHA-256 of :func:`_words`.
    :rtype: str
    """
    return hashlib.sha256(_words(paragraph).encode("utf-8")).hexdigest()


def index_preamble(edition: Edition, registry: Registry, introduction: str) -> str:
    """The registry's introduction as the index transplants it.

    The index opens with an introduction of its own, written for a reader of
    the site, and the registry's opens ``docs/ERRATA.md`` for a reader on
    GitHub. Transplanted whole below the index's, it said again what the
    index had just said: what the registry is, what it covers, and that a
    defect listed is not a defect of the method. So the paragraphs the index
    says itself (:attr:`Edition.said_on_index`) are left out, and what is
    transplanted is what only the registry says: the status of an entry, how
    each claim is checked against the printed page, which are what every
    family page sends its reader to, and anything added to it later.

    A paragraph left out reaches no page, so an edit to it would go nowhere
    and nothing would say so: the two introductions would disagree in
    silence. Each one is pinned by its digest, and an edit stops the run until
    the index's introduction has been read again against the new text.

    :param edition: The language.
    :type edition: Edition
    :param registry: That language's registry.
    :type registry: Registry
    :param introduction: The index's own introduction, above the marker.
    :type introduction: str
    :return: The paragraphs of the registry's introduction the index keeps.
    :rtype: str
    :raises SystemExit: If a paragraph left out is no longer in the registry
        under the words it is listed by, no longer reads as it is pinned, or
        the index no longer says it.
    """
    paragraphs = [part for part in re.split(r"\n[ \t]*\n", registry.preamble) if part]
    kept = []
    left_out = set()
    for paragraph in paragraphs:
        said = [
            item
            for item in edition.said_on_index
            if _words(paragraph).startswith(_words(item.opening))
        ]
        if not said:
            kept.append(paragraph)
        for item in said:
            left_out.add(item.opening)
            digest = paragraph_digest(paragraph)
            if digest != item.digest:
                sys.exit(
                    f"docs/{edition.source.name}: the paragraph of the registry's "
                    f"introduction opening {item.opening!r} changed. It is left out "
                    f"of the index because site/src/content/docs/{edition.index} "
                    "says it in its own words, so the change reaches no page. "
                    "Read that introduction above the marker again and carry the "
                    f"change there, then pin the paragraph as it now reads: "
                    f"{digest!r} in Edition.said_on_index of "
                    "scripts/generate_site_reports.py. Or drop the line, and the "
                    "paragraph is transplanted."
                )
    for item in edition.said_on_index:
        if item.opening not in left_out:
            sys.exit(
                f"docs/{edition.source.name}: no paragraph of the registry's "
                f"introduction opens with {item.opening!r}, which "
                "Edition.said_on_index in scripts/generate_site_reports.py leaves "
                "out of the index. Name the paragraph by its new opening words, "
                "or drop the line."
            )
        if _words(item.words) not in _words(introduction):
            sys.exit(
                f"site/src/content/docs/{edition.index}: the introduction above "
                f"the marker no longer says {item.words!r}, and the registry's "
                f"paragraph opening {item.opening!r} is left out of the index "
                "because it did. Say it again there, or drop the line from "
                "Edition.said_on_index so the paragraph is transplanted."
            )
    return "\n\n".join(kept)


def render_index_body(
    edition: Edition, preamble: str, pages: Sequence[FamilyPage]
) -> str:
    """The generated part of the index page: introduction, then every family.

    :param edition: The language to render.
    :type edition: Edition
    :param preamble: What the index transplants of the registry's
        introduction (:func:`index_preamble`).
    :type preamble: str
    :param pages: Every family, in index order.
    :type pages: Sequence[FamilyPage]
    :return: The body, without the markers.
    :rtype: str
    """
    lang = edition.lang
    # From site/src/content/docs/<folder>/ up to site/src/: one step per folder
    # level, then docs/ and content/.
    components = "../" * (len(edition.folder.split("/")) + 2) + "components"
    out = [
        f"import ErrataFamily from '{components}/ErrataFamily.astro';",
        f"import ErrataRouter from '{components}/ErrataRouter.astro';",
        "",
        _mdx_safe(preamble, where=f"docs/{edition.source.name}"),
    ]
    for group in ("standards", "other", "not-errata"):
        members = [page for page in pages if page.family.group == group]
        if not members:
            continue
        out += [
            "",
            f"## {_GROUP_HEADINGS[group][lang]}",
            "",
            _GROUP_LEADS[group][lang],
            "",
        ]
        out += [
            f"<ErrataFamily slug={_attribute(page.family.slug)} "
            f"name={_attribute(page.name(lang))} />"
            for page in members
        ]
    out += ["", "<ErrataRouter />"]
    return "\n".join(out)


def render_index(
    edition: Edition, registry: Registry, pages: Sequence[FamilyPage]
) -> str:
    """The whole index page: kept introduction, marker, generated body.

    :raises SystemExit: If the index page does not exist yet.
    """
    path = CONTENT / edition.index
    if not path.is_file():
        sys.exit(
            f"{path.relative_to(ROOT)}: missing. Create the page with its "
            "frontmatter and hand-written introduction first; this script only "
            "fills in the generated body below the marker."
        )
    kept = path.read_text(encoding="utf8")
    # Split on the marker's stable prefix so a reworded marker still matches.
    prefix = kept.split("{/* BEGIN GENERATED BODY", 1)[0].rstrip()
    marker = BEGIN.format(source=f"docs/{edition.source.name}")
    introduction = prefix.split("\n---\n", 1)[-1]
    preamble = index_preamble(edition, registry, introduction)
    body = render_index_body(edition, preamble, pages)
    return f"{prefix}\n\n{marker}\n\n{body}\n\n{END}\n"


# ---------------------------------------------------------------------------
# Edition parity.
# ---------------------------------------------------------------------------

#: First designation-like token of a heading: an optional alphabetic run glued
#: to its first digit, plus the digits and punctuation that follow. It reduces
#: "ISO 717-2:2020, Annex C, example C.1" and "ISO 717-2:2020, Anexo C,
#: ejemplo C.1" alike to ``717-2:2020``, and survives headings whose prose is
#: reordered in translation (``NORAH2``, ``S3.5-1997``, ``2015/996``).
#:
#: Deliberately excluded: the space-separated issuer word, because translation
#: moves and translates it ("Commission Directive (EU) 2015/996" is "Directiva
#: (UE) 2015/996 de la Comisión"), so requiring it would fail correct pairs.
#: The residual blind spot is a swap of two entries that share the numeric
#: token -- which, designations being what they are, means two entries about
#: the same document -- and such a swap cannot pair a heading with the wrong
#: source. ``tests/test_generate_site_reports.py`` pins both sides of this.
_DESIGNATION_RE = re.compile(r"[A-Za-z]*\d[\dA-Za-z.:/-]*")


def check_edition_parity(english: pathlib.Path, spanish: pathlib.Path) -> None:
    """Refuse to render while the Spanish edition drifts from the registry.

    ``docs/ERRATA.es.md`` is a hand-maintained, entry-for-entry translation of
    ``docs/ERRATA.md``. Three structural invariants survive translation and
    are enforced here: the two documents carry the same number of ``##``
    headings, in the same order, and each pair of headings names the same
    source document (its first designation token, :data:`_DESIGNATION_RE`).
    The wording of each entry is deliberately not compared: the English text
    is the authoritative one and the translation tracks it by hand.

    Because entry *i* of both editions lands on the same family page, these
    invariants are also what keeps every Spanish family page holding the same
    entries as its English twin.

    :param english: The English registry, ``docs/ERRATA.md``.
    :type english: pathlib.Path
    :param spanish: The Spanish edition, ``docs/ERRATA.es.md``.
    :type spanish: pathlib.Path
    :raises SystemExit: If the heading counts differ or any pair of headings
        disagrees on its designation token.
    """

    def headings(path: pathlib.Path) -> list[str]:
        lines = path.read_text(encoding="utf8").splitlines()
        return [line for line in lines if line.startswith("## ")]

    def shown(path: pathlib.Path) -> str:
        try:
            return str(path.relative_to(ROOT))
        except ValueError:
            return str(path)

    en, es = headings(english), headings(spanish)
    if len(en) != len(es):
        sys.exit(
            f"{shown(spanish)}: {len(es)} entries against "
            f"{len(en)} in {shown(english)}. Translate the "
            "missing entry (or delete the stale one) so the editions match."
        )
    pairs = zip(en, es, strict=True)
    for index, (heading_en, heading_es) in enumerate(pairs, start=1):
        match_en = _DESIGNATION_RE.search(heading_en)
        match_es = _DESIGNATION_RE.search(heading_es)
        token_en = match_en.group(0) if match_en else None
        token_es = match_es.group(0) if match_es else None
        if token_en != token_es:
            sys.exit(
                f"{shown(spanish)}: entry {index} names "
                f"{token_es!r} where {shown(english)} names "
                f"{token_en!r}:\n  {heading_en}\n  {heading_es}\n"
                "The editions are out of order or an entry was mistranslated."
            )


# ---------------------------------------------------------------------------
# The works each family corrects, in the site's bibliography.
# ---------------------------------------------------------------------------

#: The bibliography's designation of a document the registry writes another
#: way. A heading names the document it read the way the registry's own
#: conventions write it; the guides name the same text their own way, and
#: only the guides make bibliography entries. Each line says why the entry it
#: names carries the defects the heading records:
#:
#: * ``ISO/DIS 16032:2023`` is the draft the guide cites in the publication the
#:   copy was read in, ``E DIN EN ISO 16032:2023-05``;
#: * ``A1`` and ``AMD1`` are one amendment, and the 2010 base edition of
#:   IEC 62489-1 is the text the consolidated ``+AMD1:2014`` the guide cites
#:   carries unchanged, which is the copy its entries were read in;
#: * ``ISO 15186-1`` carries no edition because the copy read was its
#:   identical-text British adoption; the bibliography names the ISO text by
#:   its 2000 edition;
#: * ``ANSI S3.5-1997`` is cited reaffirmed: the speech intelligibility guide,
#:   which implements it, cites the 2017 reaffirmation;
#: * ``EN 61260:1995`` is the identical-text European adoption of IEC
#:   61260:1995, read in BS EN 61260:1996, as the guide's entry for the IEC
#:   text says, so a defect of its text is a defect of the IEC original;
#: * ``UNE-EN ISO 9295:2015`` is the Spanish adoption the guide's entry for
#:   ISO 9295:2015 says it was read in, and the defects its headings record
#:   are already in ISO/DIS 9295, as the registry entries show, so they are
#:   the ISO text's;
#: * any other adoption whose errata may be defects of the adoption alone (a
#:   translation such as ``UNE-EN 61043:1999``, or the only print read, such
#:   as ``UNE-EN 15657:2018``) has an entry of its own under its own
#:   designation, and no line here;
#: * the rest add what the guides print beside the designation (the edition of
#:   ECMA-418-1, the word "Recommendation", the month of a VDI guideline).
DESIGNATED_AS: dict[str, str] = {
    "ANSI S3.5-1997": "ANSI S3.5-1997 (R2017)",
    "ECMA-418-1:2024": "ECMA-418-1:2024 (3rd ed.)",
    "EN 61260:1995": "IEC 61260:1995",
    "IEC 60118-4:2014/A1:2017": "IEC 60118-4:2014/AMD1:2017",
    "IEC 62489-1:2010": "IEC 62489-1:2010+AMD1:2014",
    "IEC 62489-1:2010+A1:2014": "IEC 62489-1:2010+AMD1:2014",
    "ISO 15186-1": "ISO 15186-1:2000",
    "ISO/DIS 16032:2023": "E DIN EN ISO 16032:2023-05",
    "ITU-R BS.468-4": "Recommendation ITU-R BS.468-4",
    "UNE-EN ISO 9295:2015": "ISO 9295:2015",
    "VDI 2081 Blatt 1:2001": "VDI 2081 Blatt 1:2001-07",
}

#: How the Spanish pages write a designation of :data:`DESIGNATED_AS`, where
#: they translate part of it.
DESIGNATED_IN_SPANISH: dict[str, str] = {
    "ECMA-418-1:2024 (3rd ed.)": "ECMA-418-1:2024 (3.ª ed.)",
    "Recommendation ITU-R BS.468-4": "Recomendación UIT-R BS.468-4",
}


#: The entries whose defect other documents print too, word for word or
#: formula for formula, so that it is as much a defect of their text as of the
#: one the heading names. The registry files such an entry once, under the
#: document its heading opens with, and its Location says where else the print
#: is; this names those documents, keyed by the entry's English heading, by the
#: designation the guides cite them under. Each family page lists them as
#: ``correctsAlso``, which leads the guides to those documents to the entry
#: (``site/src/lib/errata-links.mjs``), and the page of each one that has a
#: family of its own points to the entry (:func:`shared_pointers`).
SHARED_PRINT: dict[str, tuple[str, ...]] = {
    "ISO 3744:2010, 8.3.4, Equation (21) (a time-integrated level compared "
    "with a time-averaged one)": (
        "ISO 3741:2010",
        "ISO 3747:2010",
        "ISO 3743-1:2010",
        "ISO 3746:2010",
    ),
    "ITU-R BS.468-4, Table 2, 5 ms upper limit (the dB cell should read −6.7)": (
        "IEC 60268-1:1985",
    ),
    "EN 61260:1995, 4.9 and 5.8.3, equation (19) (the summation difference "
    "taken both ways round)": ("ANSI S1.11-2004",),
}


def check_shared_print(headings: Sequence[str]) -> None:
    """Refuse a row of :data:`SHARED_PRINT` that names no entry of the registry.

    :param headings: The English entry headings.
    :type headings: Sequence[str]
    :raises SystemExit: If a key is not one of them, as after a heading was
        reworded: the documents it names would quietly lose the entry.
    """
    unknown = sorted(set(SHARED_PRINT) - set(headings))
    if unknown:
        sys.exit(
            "scripts/generate_site_reports.py: SHARED_PRINT names entries the "
            f"registry does not have: {unknown}. Write each key as the entry's "
            "English heading, without its ##."
        )


def shared_works(page: FamilyPage) -> tuple[Work, ...]:
    """The works that print the defect of one of a family page's entries.

    :param page: A family page.
    :type page: FamilyPage
    :return: The works of :data:`SHARED_PRINT` for its entries, in the order
        the registry and the table name them, each once.
    :rtype: tuple[Work, ...]
    """
    designations_ = dict.fromkeys(d for _, shared in page.shared for d in shared)
    return tuple(Work(designation=designation) for designation in designations_)


def corrected_works(page: FamilyPage) -> tuple[Work, ...]:
    """The works a family page's entries correct.

    A standards family corrects each edition its headings print
    (:attr:`FamilyPage.editions`), under the bibliography's spelling where
    :data:`DESIGNATED_AS` has one; any other family corrects the works its
    :data:`SOURCES` row lists; the page of properties that are not errata
    corrects nothing.

    :param page: A family page.
    :type page: FamilyPage
    :return: The works, in the order the registry names them.
    :rtype: tuple[Work, ...]
    """
    if page.family.group == "standards":
        works = []
        for edition in page.editions:
            designation = DESIGNATED_AS.get(edition, edition)
            spanish = DESIGNATED_IN_SPANISH.get(designation)
            works.append(Work(designation=designation, designation_es=spanish))
        return tuple(works)
    return page.family.corrects


#: One entry of a page's ``references``: the line that opens it and the lines
#: of its other keys. The site writes every entry this way, one key per line,
#: and a line under ``references:`` in no other shape stops the run.
_ITEM_LINE = re.compile(r"^  - (?P<key>[A-Za-z]+): (?P<value>.+)$")
#: A key of the frontmatter's top level, the only line at the margin that
#: may follow the entries of ``references``.
_TOP_LEVEL_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*:")
_KEY_LINE = re.compile(r"^    (?P<key>[A-Za-z]+): (?P<value>.+)$")


def _scalar(raw: str, where: str) -> object:
    """One frontmatter value: a quoted string or flow list, a word, a number, a boolean.

    A double-quoted YAML scalar on one line, and a flow list of them, read as
    JSON: the escapes the pages use, an escaped quotation mark and a Unicode
    code point, are JSON's too.

    :raises SystemExit: On a value of any other shape.
    """
    if raw.startswith(('"', "[")):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            sys.exit(f"{where}: {raw!r} is not a value this reader follows.")
    if raw in {"true", "false"}:
        return raw == "true"
    if re.fullmatch(r"\d+", raw):
        return int(raw)
    # A plain word YAML reads as a string, such as ``standard`` or ``7/8``;
    # nothing that YAML would read as a number of another kind, or as syntax.
    if re.fullmatch(r"[\w/-]+", raw) and not re.fullmatch(r"[\d.e+-]+", raw):
        return raw
    sys.exit(f"{where}: {raw!r} is not a value this reader follows.")


def read_references(path: pathlib.Path) -> list[dict[str, object]]:
    """Every entry of a page's frontmatter ``references``, as written.

    Stdlib only, like the rest of this script, so a narrow reader rather than a
    YAML parser: it follows the one way the pages write their bibliography and
    stops the run on any line under ``references:`` it does not, so it cannot
    read too little in silence. ``tests/test_generate_site_reports.py`` holds
    it to a YAML parser on every page of the site.

    :param path: A page under ``site/src/content/docs``.
    :type path: pathlib.Path
    :return: The entries, in page order; empty for a page that cites nothing.
    :rtype: list[dict[str, object]]
    :raises SystemExit: On a line of the bibliography this reader cannot follow.
    """
    text = path.read_text(encoding="utf8")
    if not text.startswith("---\n"):
        return []
    end = text.find("\n---", 3)
    entries: list[dict[str, object]] = []
    inside = False
    shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    for number, line in enumerate(text[4:end].splitlines(), start=2):
        if not line.strip():
            # A blank line ends nothing in YAML, so it ends nothing here.
            continue
        where = f"{shown}:{number}"
        if not line.startswith(" "):
            # Under ``references:`` the only line at the margin is the next
            # key: an item or a comment there is YAML this reader would
            # otherwise take for the end of the list.
            if inside and not _TOP_LEVEL_KEY.match(line):
                sys.exit(
                    f"{where}: a references line this reader cannot follow: {line!r}"
                )
            name, _, rest = line.partition(":")
            inside = name == "references" and not rest.strip()
            if name == "references" and rest.strip() not in {"", "[]"}:
                sys.exit(
                    f"{where}: references written on the line of its key, which "
                    f"this reader cannot follow: {line!r}"
                )
            continue
        if not inside:
            continue
        item = _ITEM_LINE.match(line)
        key = item or _KEY_LINE.match(line)
        if key is None or (item is None and not entries):
            sys.exit(f"{where}: a references line this reader cannot follow: {line!r}")
        if item is not None:
            entries.append({})
        entries[-1][key["key"]] = _scalar(key["value"], where)
    return entries


def read_bibliography(
    lang: Lang, content: pathlib.Path = CONTENT
) -> list[dict[str, object]]:
    """Every reference every page of one language cites, page by page.

    These are the works the bibliography describes: the site builds its nodes
    from the same frontmatter (``site/src/components/Head.astro``).

    :param lang: The language.
    :type lang: Lang
    :param content: The content root, ``site/src/content/docs``.
    :type content: pathlib.Path
    :return: The references, repeated as often as pages cite them.
    :rtype: list[dict[str, object]]
    """
    spanish = content / "es"
    references: list[dict[str, object]] = []
    for path in sorted([*content.rglob("*.md"), *content.rglob("*.mdx")]):
        if path.is_relative_to(spanish) != (lang == "es"):
            continue
        references.extend(read_references(path))
    return references


def read_bibliographies() -> dict[Lang, list[dict[str, object]]]:
    """:func:`read_bibliography` of each language, read off the site.

    :return: The references of each language.
    :rtype: dict[Lang, list[dict[str, object]]]
    """
    return {"en": read_bibliography("en"), "es": read_bibliography("es")}


def _work_key(ref: Mapping[str, object]) -> tuple[object, ...]:
    """What makes two references one work, as the site keys its bibliography.

    The same choice as ``referenceId`` in ``site/src/lib/citations.mjs``: a
    standard by its designation, a work with a DOI by the DOI, anything else
    by its type, first author or organization, year and title.
    """
    if ref.get("type") == "standard":
        return ("standard", ref.get("designation"))
    if ref.get("doi"):
        return ("doi", str(ref["doi"]).lower())
    authors = ref.get("authors")
    who = (
        authors[0] if isinstance(authors, list) and authors else ref.get("organization")
    )
    return (ref.get("type"), who, ref.get("year"), ref.get("title"))


def _id_slug(value: object) -> str:
    """A value as the site writes it into an ``@id`` (``slug`` in citations.mjs).

    Lower case, accents dropped, every run of anything but a letter or a digit
    one hyphen, none at either end.
    """
    text = unicodedata.normalize("NFD", str(value).lower())
    text = re.sub(r"[\u0300-\u036f]", "", text)
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def reference_fragment(ref: Mapping[str, object]) -> str:
    """The fragment of the bibliography's ``@id`` for one reference.

    The same as ``referenceId`` in ``site/src/lib/citations.mjs``: a standard
    by its designation (``std-iso-3743-1-2010``), a work with a DOI by the DOI
    (``doi-10-1121-1-423870``), anything else by its type, the surname of its
    first author or its organization, its year and its title. The site stops
    the build on a fragment its bibliography does not define, so the two
    cannot drift apart in silence.

    :param ref: One entry of a page's ``references``.
    :type ref: Mapping[str, object]
    :return: The fragment, without its ``#``.
    :rtype: str
    """
    if ref.get("type") == "standard":
        return f"std-{_id_slug(ref.get('designation'))}"
    if ref.get("doi"):
        return f"doi-{_id_slug(ref['doi'])}"
    authors = ref.get("authors")
    who = (
        authors[0] if isinstance(authors, list) and authors else ref.get("organization")
    )
    year = ref.get("year")
    parts = [
        ref.get("type"),
        *([str(who).split(",")[0]] if who else []),
        "nd" if year is None else year,
        ref.get("title"),
    ]
    return "-".join(_id_slug(part) for part in parts)


def corrected_fragments(
    page: FamilyPage, lang: Lang, bibliography: Sequence[Mapping[str, object]]
) -> tuple[str, ...]:
    """The bibliography's fragments of the works a family page corrects.

    :param page: A family page.
    :type page: FamilyPage
    :param lang: The language of the page.
    :type lang: Lang
    :param bibliography: :func:`read_bibliography` of that language.
    :type bibliography: Sequence[Mapping[str, object]]
    :return: One fragment per corrected work (:func:`corrected_works`), in the
        order the registry names them; none for the page of properties that
        are not errata.
    :rtype: tuple[str, ...]
    :raises SystemExit: If the bibliography does not name a corrected work
        exactly once (``--list-unmatched`` lists them all).
    """
    fragments = [
        work_fragment(work, page.family.slug, lang, bibliography)
        for work in corrected_works(page)
    ]
    return tuple(dict.fromkeys(fragments))


def work_fragment(
    work: Work, where: str, lang: Lang, bibliography: Sequence[Mapping[str, object]]
) -> str:
    """The bibliography's fragment of one work.

    :param work: The work.
    :type work: Work
    :param where: The family it is named for, for the error.
    :type where: str
    :param lang: The language of the bibliography.
    :type lang: Lang
    :param bibliography: :func:`read_bibliography` of that language.
    :type bibliography: Sequence[Mapping[str, object]]
    :return: The fragment of its ``@id`` (:func:`reference_fragment`).
    :rtype: str
    :raises SystemExit: If the bibliography does not name it exactly once.
    """
    found = {_work_key(ref): ref for ref in bibliography if work.matches(ref, lang)}
    if len(found) != 1:
        sys.exit(
            f"{Unmatched(where, lang, work, len(found))}; run "
            "`python scripts/generate_site_reports.py --list-unmatched`."
        )
    return reference_fragment(next(iter(found.values())))


def shared_fragments(
    page: FamilyPage, lang: Lang, bibliography: Sequence[Mapping[str, object]]
) -> tuple[str, ...]:
    """The bibliography's fragments of the works that print a page's defects too.

    :param page: A family page.
    :type page: FamilyPage
    :param lang: The language of the page.
    :type lang: Lang
    :param bibliography: :func:`read_bibliography` of that language.
    :type bibliography: Sequence[Mapping[str, object]]
    :return: One fragment per work of :func:`shared_works`, less those the
        page corrects as its own.
    :rtype: tuple[str, ...]
    """
    own = set(corrected_fragments(page, lang, bibliography))
    fragments = (
        work_fragment(work, page.family.slug, lang, bibliography)
        for work in shared_works(page)
    )
    return tuple(dict.fromkeys(f for f in fragments if f not in own))


@dataclasses.dataclass(frozen=True)
class Unmatched:
    """A work a family corrects that the bibliography of a language does not name once."""

    family: str
    lang: Lang
    work: Work
    #: How many distinct works of the bibliography it matched: none, or more
    #: than one.
    found: int

    def __str__(self) -> str:
        """The line ``--list-unmatched`` prints."""
        if self.found == 0:
            return f"{self.family} ({self.lang}): {self.work} has no bibliography entry"
        return (
            f"{self.family} ({self.lang}): {self.work} matches {self.found} "
            "bibliography entries; name it by more than that"
        )


def unmatched_works(
    pages: Iterable[FamilyPage],
    bibliographies: Mapping[Lang, Sequence[Mapping[str, object]]],
) -> list[Unmatched]:
    """Every corrected work a language's bibliography does not name exactly once.

    The errata pages are about the documents they correct, and the page that
    describes a document for the site and for the search engines that read
    it is the bibliography. A family whose document is cited by no page has
    nothing there to point at, so its errata could only name the document as
    a string. This is the list of those, to add where they belong: to the
    guide that implements the document, and only failing that to the
    bibliography page itself.

    :param pages: The family pages.
    :type pages: Iterable[FamilyPage]
    :param bibliographies: :func:`read_bibliography` of each language.
    :type bibliographies: Mapping[Lang, Sequence[Mapping[str, object]]]
    :return: One entry per family, language and work, in index order.
    :rtype: list[Unmatched]
    """
    out = []
    for page in pages:
        for work in dict.fromkeys(corrected_works(page) + shared_works(page)):
            for lang in ("en", "es"):
                found = {
                    _work_key(ref)
                    for ref in bibliographies[lang]
                    if work.matches(ref, lang)
                }
                if len(found) != 1:
                    out.append(Unmatched(page.family.slug, lang, work, len(found)))
    return out


def check_bibliography(
    pages: Sequence[FamilyPage],
    bibliographies: Mapping[Lang, Sequence[Mapping[str, object]]] | None = None,
) -> list[Unmatched]:
    """The corrected works the site's bibliography is missing, read off the pages.

    :param pages: The family pages.
    :type pages: Sequence[FamilyPage]
    :param bibliographies: :func:`read_bibliography` of each language, read
        off the site when not given.
    :type bibliographies: Mapping[Lang, Sequence[Mapping[str, object]]] | None
    :return: :func:`unmatched_works` on the site as it is.
    :rtype: list[Unmatched]
    """
    if bibliographies is None:
        bibliographies = read_bibliographies()
    return unmatched_works(pages, bibliographies)


# ---------------------------------------------------------------------------
# Writing.
# ---------------------------------------------------------------------------


def check_page_metadata(pages: Iterable[FamilyPage]) -> None:
    """Refuse a title or description the site would reject.

    :raises SystemExit: If a generated title or description is too long.
    """
    for page in pages:
        for lang in ("en", "es"):
            title = page_title(page, lang)
            description = page_description(page, lang)
            if len(title) > MAX_TITLE:
                sys.exit(
                    f"{page.family.slug} ({lang}): the title {title!r} is "
                    f"{len(title)} characters, over {MAX_TITLE}. Give the "
                    "source a shorter name in SOURCES."
                )
            if len(description) > MAX_DESCRIPTION:
                sys.exit(
                    f"{page.family.slug} ({lang}): the description is "
                    f"{len(description)} characters, over {MAX_DESCRIPTION}: "
                    f"{description!r}. Give the source a shorter name."
                )


def shared_pointers(
    pages: Sequence[FamilyPage],
    lang: Lang,
    registry: Registry,
    bibliography: Sequence[Mapping[str, object]],
) -> dict[str, list[str]]:
    """The paragraphs that lead a document's page to entries filed elsewhere.

    An entry of :data:`SHARED_PRINT` is on the page of the document its heading
    names, and the documents that print its defect too are named in that
    page's ``correctsAlso``. A guide to one of those documents reaches the
    entry by the line under its title when the document has no page of its
    own; when it has one, the line leads there (``site/src/lib/errata-links.mjs``),
    and this paragraph, under that page's introduction, leads on to the entry.

    :param pages: The family pages.
    :type pages: Sequence[FamilyPage]
    :param lang: The language of the pages.
    :type lang: Lang
    :param registry: That language's registry.
    :type registry: Registry
    :param bibliography: :func:`read_bibliography` of that language.
    :type bibliography: Sequence[Mapping[str, object]]
    :return: Each family's slug to its paragraphs, in registry order; a family
        with none is left out.
    :rtype: dict[str, list[str]]
    """
    own = {
        fragment: page.family.slug
        for page in pages
        for fragment in corrected_fragments(page, lang, bibliography)
    }
    out: dict[str, list[str]] = {}
    for page in pages:
        for position, shared in page.shared:
            heading = registry.entries[position][0]
            href = f"{_index_url(lang)}{page.family.slug}/#{linked_anchor(heading)}"
            for designation in shared:
                fragment = work_fragment(
                    Work(designation=designation), page.family.slug, lang, bibliography
                )
                target = own.get(fragment)
                if target is None or target == page.family.slug:
                    continue
                out.setdefault(target, []).append(
                    f"{designation} also prints the defect of an entry the "
                    f"registry files on the page of {page.name(lang)}: "
                    f"[{heading}]({href})."
                    if lang == "en"
                    else f"{designation} imprime también el defecto de una "
                    "entrada que el registro recoge en la página "
                    f"{page.of()}: [{heading}]({href})."
                )
    return out


def family_pages() -> list[FamilyPage]:
    """The family pages of the registry as it stands, in index order.

    :return: :func:`plan_families` of the English registry's headings.
    :rtype: list[FamilyPage]
    """
    registry = read_registry(EDITIONS[0])
    headings = [heading for heading, _ in registry.entries]
    check_shared_print(headings)
    return plan_families(headings)


def rendered_pages(
    bibliographies: Mapping[Lang, Sequence[Mapping[str, object]]] | None = None,
) -> dict[pathlib.Path, str]:
    """Every errata page this script owns, path to full text.

    :param bibliographies: :func:`read_bibliography` of each language, read
        off the site when not given.
    :type bibliographies: Mapping[Lang, Sequence[Mapping[str, object]]] | None
    :return: The index pages and every family page, both languages.
    :rtype: dict[pathlib.Path, str]
    """
    check_edition_parity(ERRATA, ERRATA_ES)
    registries = {edition.lang: read_registry(edition) for edition in EDITIONS}
    headings = [heading for heading, _ in registries["en"].entries]
    check_shared_print(headings)
    pages = plan_families(headings)
    check_page_metadata(pages)
    if bibliographies is None:
        bibliographies = read_bibliographies()
    out: dict[pathlib.Path, str] = {}
    for edition in EDITIONS:
        registry = registries[edition.lang]
        bibliography = bibliographies[edition.lang]
        out[CONTENT / edition.index] = render_index(edition, registry, pages)
        pointers = shared_pointers(pages, edition.lang, registry, bibliography)
        for page in pages:
            path = CONTENT / edition.folder / f"{page.family.slug}.md"
            out[path] = render_family(
                page,
                edition,
                registry,
                corrected_fragments(page, edition.lang, bibliography),
                shared_fragments(page, edition.lang, bibliography),
                pointers.get(page.family.slug, ()),
            )
    return out


def stale_pages(expected: Iterable[pathlib.Path]) -> list[pathlib.Path]:
    """Family pages this script wrote once and would not write now.

    Only a page carrying :data:`PAGE_MARKER` is this script's; anything else in
    the folder was written by hand and is never touched.
    """
    keep = set(expected)
    found = []
    for edition in EDITIONS:
        folder = CONTENT / edition.folder
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.md")):
            if path in keep:
                continue
            if "Generated from docs/ERRATA" in path.read_text(encoding="utf8"):
                found.append(path)
    return found


def main(argv: list[str] | None = None) -> int:
    """Write every errata page, reporting what changed.

    :param argv: Command-line arguments (defaults to :data:`sys.argv`).
    :type argv: list[str] | None
    :return: ``0`` on success; ``1`` when ``--check`` finds a stale page, and
        in every mode when a corrected work has no bibliography entry.
    :rtype: int
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="do not write; exit non-zero if any page is out of date",
    )
    mode.add_argument(
        "--list-unmatched",
        action="store_true",
        help=(
            "write nothing; print every work a family corrects that the site's "
            "bibliography does not name once, and exit non-zero if there is one"
        ),
    )
    args = parser.parse_args(argv)

    bibliographies = read_bibliographies()
    unmatched = check_bibliography(family_pages(), bibliographies)
    if args.list_unmatched:
        for line in unmatched:
            print(line)
        print(f"[site-reports] {len(unmatched)} corrected work(s) without an entry")
        return 1 if unmatched else 0
    if unmatched:
        print(
            "These errata families correct works no page of the site cites, so the "
            "bibliography has nothing to name them by. Add each to the references "
            "of the guide that implements it (its Spanish twin too, then run "
            "make llms), or, with no such guide, of "
            "/reference/bibliography/; or, where the registry spells a cited "
            "document differently, say so in DESIGNATED_AS:",
            file=sys.stderr,
        )
        for line in unmatched:
            print(f"  {line}", file=sys.stderr)
        return 1

    pages = rendered_pages(bibliographies)
    stale: list[str] = []
    for path, text in pages.items():
        if path.is_file() and path.read_text(encoding="utf8") == text:
            continue
        stale.append(str(path.relative_to(CONTENT)))
        if not args.check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf8", newline="\n")
    for path in stale_pages(pages):
        stale.append(f"{path.relative_to(CONTENT)} (no longer generated)")
        if not args.check:
            path.unlink()

    if args.check and stale:
        print(
            "Generated site pages are out of date; run `make site-reports`:",
            file=sys.stderr,
        )
        for target in stale:
            print(f"  site/src/content/docs/{target}", file=sys.stderr)
        return 1

    verb = "stale" if args.check else "written"
    print(f"[site-reports] {len(pages)} pages checked, {len(stale)} {verb}")
    for target in stale:
        print(f"  {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
