/**
 * The conformance report by topic: which page each domain is published on,
 * what each topic holds, and the documents each domain is judged against.
 *
 * The report is an index and one page per topic of the site
 * (src/data/topics.mjs, `conformanceTopicIds`), and both the pages
 * (Conformance.astro) and their Markdown copies (Conformance.md.mjs) list the
 * topics and their domains. This is the one reading of the report they both
 * make, so the copy cannot group, count or name differently from the page.
 * It reads nothing itself: the report is handed in.
 */
import { conformanceTopicIds, topics } from '../data/topics.mjs';

/** How many documents a domain's line names before it says how many more. */
export const SHOWN_DESIGNATIONS = 4;

/**
 * The topics with a page, each with its domains in the registry's order and
 * its tally.
 *
 * @template {{ id: string, title: string, topic: string, checks: number, passing: number }} D
 * @param {{ domains: D[] }} report
 * @param {'en' | 'es'} lang
 * @returns {{ id: string, label: string, domains: D[], checks: number, passing: number }[]}
 * @throws {Error} When a topic with domains has no page, or a page no domain.
 */
export function topicGroups(report, lang) {
  const filed = new Set(report.domains.map((domain) => domain.topic));
  const pageless = [...filed].filter((id) => !conformanceTopicIds.includes(id));
  const empty = conformanceTopicIds.filter((id) => !filed.has(id));
  if (pageless.length > 0 || empty.length > 0) {
    const problems = [
      pageless.length > 0 && `domains are filed under ${pageless.join(', ')}, which has no page`,
      empty.length > 0 && `${empty.join(', ')} has a page and no domain`,
    ].filter(Boolean);
    throw new Error(
      `[conformance-topics] src/data/topics.mjs (conformanceTopicIds) and docs/conformance.json disagree: ${problems.join('; ')}.`,
    );
  }
  return conformanceTopicIds.map((id) => {
    const own = report.domains.filter((domain) => domain.topic === id);
    return {
      id,
      label: topics.find((entry) => entry.id === id)?.label[lang] ?? id,
      domains: own,
      checks: own.reduce((sum, domain) => sum + domain.checks, 0),
      passing: own.reduce((sum, domain) => sum + domain.passing, 0),
    };
  });
}

/**
 * The documents a domain's checks are judged against, the most used first.
 *
 * A reader who comes for one standard finds its domain by it, and the
 * browser's own search finds it with every section closed. A document a
 * citation only mentions holds none of the values, and one the domain's
 * title already spells says nothing twice.
 *
 * Beside them, every document the checks hold the values of, with each
 * edition they read (`all`), which the finder of the index searches:
 * a standard that falls in a domain's "and N more" is still found, and so is
 * one asked for with its edition ("IEC 61672-1:2013").
 *
 * @param {{ checks: { domain: string, reference: { documents: { designation: string, edition?: string, relation?: string }[] } }[] }} report
 * @param {{ id: string, title: string }} domain
 * @returns {{ shown: string[], more: number, all: string[] }}  The first few, how many more, and every one with its editions.
 */
export function designationsOf(report, domain) {
  /** @type {Map<string, number>} */
  const counts = new Map();
  /** @type {Set<string>} */
  const editions = new Set();
  for (const check of report.checks) {
    if (check.domain !== domain.id) continue;
    for (const document of check.reference.documents) {
      if (document.relation === 'mentions') continue;
      counts.set(document.designation, (counts.get(document.designation) ?? 0) + 1);
      editions.add(document.edition ? `${document.designation}:${document.edition}` : document.designation);
    }
  }
  const title = domain.title.toLowerCase();
  const named = [...counts]
    .filter(([designation]) => !title.includes(designation.toLowerCase()))
    .sort((a, b) => b[1] - a[1])
    .map(([designation]) => designation);
  return {
    shown: named.slice(0, SHOWN_DESIGNATIONS),
    more: Math.max(0, named.length - SHOWN_DESIGNATIONS),
    all: [...editions].sort(),
  };
}
