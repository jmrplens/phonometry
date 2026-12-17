#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Every conformance domain names the topic its rows are published under.

The site publishes the report as an index and one page per topic of its
navigation, and which page a domain lands on is declared in
``scripts/conformance/topics.py``: it cannot be read off anything else the
registry holds. These tests hold the three places that have to agree on it,
the table, the committed artefact and the site's own list of topics, and the
two ways the table can go stale: a domain it does not name, and a title it
names that no check registers any more.
"""

from __future__ import annotations

import copy
import json
import pathlib
import sys
from types import SimpleNamespace

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SCRIPTS = str(_ROOT / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import check_conformance_artifact as artifact_gate
import check_conformance_vocabulary as vocabulary_gate
from conformance import artifact
from conformance.topics import DOMAIN_TOPICS, Topic, topic_of, unused_titles


@pytest.fixture(scope="module")
def committed() -> dict:
    """The committed artefact, as the site reads it."""
    return json.loads((_ROOT / "docs" / "conformance.json").read_text("utf8"))


def _results(*titles: str) -> list[tuple[SimpleNamespace, SimpleNamespace]]:
    """One passing check per domain title, shaped as ``build_document`` reads it."""
    return [
        (SimpleNamespace(domain=title), SimpleNamespace(passed=True))
        for title in titles
    ]


def test_every_committed_domain_carries_the_topic_the_table_gives_it(
    committed: dict,
) -> None:
    """The artefact is the table, domain by domain."""
    for domain in committed["domains"]:
        assert domain["topic"] == DOMAIN_TOPICS[domain["title"]], domain["id"]


def test_the_table_names_no_domain_the_registry_lacks(committed: dict) -> None:
    """A renamed or retired domain leaves no line behind."""
    assert unused_titles(domain["title"] for domain in committed["domains"]) == []


def test_a_domain_without_a_topic_stops_the_build() -> None:
    """A new domain is placed the day it is added, or the artefact is not written."""
    results = _results("A domain nobody filed")
    with pytest.raises(KeyError, match="has no topic"):
        artifact._domain_documents(results)  # type: ignore[arg-type]


def test_a_title_no_check_registers_stops_the_build() -> None:
    """Every line of the table but one is unused here, and each is named."""
    results = _results(next(iter(DOMAIN_TOPICS)))
    with pytest.raises(ValueError, match="names domain"):
        artifact._domain_documents(results)  # type: ignore[arg-type]


def test_topic_of_reads_the_table() -> None:
    """The lookup is the table and nothing else."""
    title, topic = next(iter(DOMAIN_TOPICS.items()))
    assert topic_of(title) is topic


def test_the_artefact_gate_refuses_a_domain_with_no_topic(committed: dict) -> None:
    """A hand-edited artefact that drops a topic has no page for that domain."""
    document = copy.deepcopy(committed)
    del document["domains"][0]["topic"]
    problems = artifact_gate.validate(document)
    assert any("names no topic" in problem for problem in problems)


def test_the_artefact_gate_refuses_a_word_that_is_no_topic(committed: dict) -> None:
    """A topic outside the vocabulary has no page either."""
    document = copy.deepcopy(committed)
    document["domains"][0]["topic"] = "acoustics"
    problems = artifact_gate.validate(document)
    assert any("'acoustics'" in problem for problem in problems)


def test_the_artefact_gate_refuses_a_topic_the_table_does_not_give(
    committed: dict,
) -> None:
    """A topic moved in the artefact and not in the table is a hand-edit."""
    document = copy.deepcopy(committed)
    domain = document["domains"][0]
    other = next(topic for topic in Topic if topic != domain["topic"])
    domain["topic"] = str(other)
    problems = artifact_gate.validate(document)
    assert any("topics.py gives it" in problem for problem in problems)


NAVIGATION = """\
export const topics = [
  {
    id: 'start',
    label: { en: 'Start here', es: 'Inicio' },
  },
  {
    id: 'signals',
    label: { en: 'Signal analysis', es: 'Análisis de señal' },
  },
  {
    id: 'reference',
    label: { en: 'Reference', es: 'Referencia' },
  },
];

const NOT_A_DOMAIN = new Set(['start', 'reference', 'api']);
"""


def test_the_navigation_is_read_without_the_topics_that_teach_nothing() -> None:
    """``start`` and ``reference`` are topics of the sidebar and of no domain."""
    assert vocabulary_gate.site_topics(NAVIGATION) == frozenset({"signals"})


def test_a_navigation_this_cannot_read_is_a_defect_of_the_gate() -> None:
    """A rewrite that hides the ids fails loudly rather than as an empty set."""
    with pytest.raises(LookupError, match="no longer writes its topics"):
        vocabulary_gate.site_topics("export const topics = [];\n")


def test_a_topic_missing_from_either_side_is_reported() -> None:
    """Both directions: a topic Python files under, and one the site adds."""
    problems = vocabulary_gate._topic_problems(frozenset({"signals", "optics"}))
    assert any(
        "'optics'" in problem and "does not define" in problem for problem in problems
    )
    assert any(
        "'devices'" in problem and "has no content topic" in problem
        for problem in problems
    )


def test_the_site_navigation_and_the_topic_vocabulary_agree() -> None:
    """The real files: every topic is a content topic of the site, and back."""
    source = vocabulary_gate.TOPICS_FILE.read_text(encoding="utf8")
    assert vocabulary_gate._topic_problems(vocabulary_gate.site_topics(source)) == []
