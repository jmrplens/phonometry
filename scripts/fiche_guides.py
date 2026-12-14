#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Which guide shows each example fiche, read from the pages themselves.

A guide shows a fiche with ``<ReportPreview name="..." />``, and that
declaration is the one place the pairing is written down. The site builds its
index of the fiches from it (``site/src/data/reports.mjs``),
:mod:`scripts.check_reports` asks of it that every fiche is shown in both
languages, and :mod:`scripts.generate_reports` prints on each example the
address of the guide that shows it. All three follow a guide that moves.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import TYPE_CHECKING

import site_target
from markdown_spans import page_markup

if TYPE_CHECKING:
    from collections.abc import Mapping

#: Where the guides live.
DOCS_DIR = Path(__file__).resolve().parent.parent / "site" / "src" / "content" / "docs"

#: The shape of the component that embeds a fiche.
EMBEDDED = re.compile(r"<ReportPreview\s[^>]*name=\"([a-z0-9_]+)\"", re.DOTALL)


def shown_fiches(text: str) -> set[str]:
    """The fiche names a page embeds: the ``name`` of each ``ReportPreview`` it renders.

    The page is read as the site reads it (:func:`markdown_spans.page_markup`):
    a component quoted in a fence, a code span or a comment, or written in the
    frontmatter, shows no fiche, and a fiche named only there is one no reader
    sees. A page that never writes the tag is not read at all.

    :param text: The page as written.
    """
    if "<ReportPreview" not in text:
        return set()
    return set(EMBEDDED.findall(page_markup(text, kind="mdx")))


@functools.cache
def guides(language: str) -> Mapping[str, str]:
    """The guide of every fiche the pages of one language show.

    A fiche that several guides show belongs to the first of them in path
    order, the one the site's index of the fiches links.

    :param language: ``"en"`` or ``"es"``.
    :return: The route of the guide, ``signals/filters/filter-compliance`` or
        ``es/signals/filters/filter-compliance``, by fiche name.
    """
    found: dict[str, str] = {}
    for page in sorted(DOCS_DIR.rglob("*.mdx")):
        route = page.relative_to(DOCS_DIR).with_suffix("")
        if (route.parts[0] == "es") != (language == "es"):
            continue
        address = route.as_posix().removesuffix("/index")
        for name in shown_fiches(page.read_text(encoding="utf-8")):
            found.setdefault(name, address)
    return found


def guide_url(name: str, language: str) -> str:
    """The published address of the guide that shows a fiche.

    :param name: The fiche, without its extension: ``iso717_airborne_example``.
    :param language: The language the fiche is printed in, ``"en"`` or ``"es"``.
    :raises ValueError: When no guide of that language shows the fiche.
    """
    route = guides(language).get(name)
    if route is None:
        msg = (
            f"no {language!r} guide shows the fiche {name}: embed it with "
            f'<ReportPreview name="{name}"> in the guide that documents its '
            ".report()"
        )
        raise ValueError(msg)
    target = site_target.target(None)
    return f"{target.site_url}{target.base_path}/{route}/"
