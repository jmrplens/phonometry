/**
 * Conformance: the report's rows, as the plain table of record, cut the way
 * the pages cut it.
 *
 * The report is an index and one page per topic of the site. Both kinds read
 * docs/CONFORMANCE.md, which scripts/conformance/render.py writes from the same
 * docs/conformance.json the component renders, so every copy reads one
 * document; the file itself stays whole and in its order, since it is also
 * the pull request comment and the destination of the badges.
 *
 * Kept, on an English topic page: the sections of the topic's domains, each
 * `<details>` (or `<details open>`, as the generator opens a section with a
 * failing check) turned into an `## <summary>` heading, because a reader without
 * a viewport reads every section whole and a heading is where a long copy can
 * be cut into parts. The small print loses its `<sub>`, `<b>` turns bold, and
 * the character references the generator writes (`&#916;`, `&ge;`, `&amp;`)
 * are written as the characters they stand for. A link the file writes
 * relative to docs/, as it links docs/conformance.json so that a copy read at
 * a commit links that commit's data, is written as its whole address on
 * GitHub. Any other HTML tag in the file is reported: the generator would have
 * grown a construct this writer does not know.
 *
 * Kept, on the English index, part by part as the page renders them: the line
 * that says under which licence the report is published and the file's
 * opening, with the headline and how to read a row (`summary`); every topic,
 * linked to its copy, with its tally and its domains, each with the documents
 * it is judged against (`topics`, the one list src/lib/conformance-topics.mjs
 * makes for the page as well); the table of the checks closest to their
 * limit (`closest`); the two showcase panels (`panels`); and the key to a
 * row (`key`), one definition per column and the bases, in the words of
 * src/lib/conformance-key.mjs, which the page draws its key from. A topic
 * page's copy opens with the same key, which the page shows folded above its
 * domains.
 *
 * Spanish: the licence line, the topic list with the Spanish labels, linked
 * to the Spanish copies, the key in Spanish, and, where the English copy holds
 * rows, one sentence pointing to it. The page translates the column headings and verdicts but
 * not the designations, clauses, quantities and units, and it says itself
 * that the plain-text rows are the English page's.
 *
 * Dropped: the verdict marks (`![Pass][cv-pass]`), together with the image
 * references they point to, because every mark travels beside its verdict in
 * words; and the generator's header comment, addressed to contributors.
 */
import { join, posix } from 'node:path';

import { inlineSpans } from '../../scripts/shared/markdown-spans.mjs';

import { datasetLicenceMarkdown } from '../data/dataset-licence.mjs';
import { report } from '../data/conformance-stats.mjs';
import { repositoryUrl } from '../data/site.mjs';
import { keyMarkdown } from '../lib/conformance-key.mjs';
import { designationsOf, topicGroups } from '../lib/conformance-topics.mjs';

import { line, literalText } from '../lib/agent-md/markdown-table.mjs';
import { REPO_DIR } from '../lib/agent-md/render.mjs';
import { readCommittedText } from '../lib/line-ends.mjs';
import { markdownFor } from '../lib/agent-md/types.mjs';

/** Character references the generator writes, and what they stand for. */
const ENTITIES = { amp: '&', ge: '≥', le: '≤', middot: '·', nbsp: ' ', times: '×', minus: '−', plusmn: '±' };

/** Tags the generator writes, which the transform below handles. */
const KNOWN_TAGS = new Set(['details', 'summary', 'b', 'sub']);

/**
 * `&#916;`, `&ge;` and their kin, as characters. `&lt;` and `&gt;` stay as
 * written: as characters they could open a tag the copy never had.
 *
 * @param {string} text
 * @returns {string}
 */
function decodeEntities(text) {
  return text.replaceAll(/&(#x[0-9a-f]+|#[0-9]+|[a-z]+);/giu, (match, ref) => {
    if (ref.startsWith('#x') || ref.startsWith('#X')) return String.fromCodePoint(Number.parseInt(ref.slice(2), 16));
    if (ref.startsWith('#')) return String.fromCodePoint(Number.parseInt(ref.slice(1), 10));
    return Object.hasOwn(ENTITIES, ref) ? ENTITIES[ref] : match;
  });
}

/** A destination that resolves anywhere: one with a scheme, a root or only a fragment. */
const WHOLE = /^(?:[a-z][a-z0-9+.-]*:|\/|#)/iu;

/**
 * A destination docs/CONFORMANCE.md writes relative to docs/, as its whole
 * address in the repository; any other destination as written.
 *
 * @param {string} destination
 * @param {(message: string) => void} report  Told about a link that leaves the repository.
 * @returns {string}
 */
function wholeAddress(destination, report) {
  if (WHOLE.test(destination)) return destination;
  const path = posix.normalize(posix.join('docs', destination));
  if (path.startsWith('../')) {
    report(`docs/CONFORMANCE.md links ${destination}, which resolves outside the repository`);
    return destination;
  }
  return `${repositoryUrl}/blob/main/${path}`;
}

/** An inline link's destination, after its label. */
const INLINE_DESTINATION = /\]\(([^)\s]+)\)/gu;

/** A reference definition's destination; a footnote's `[^1]:` is no definition. */
const DEFINITION = /^( {0,3}\[(?!\^)[^\]\n]+\]:[ \t]*)(\S+)/gmu;

/**
 * docs/CONFORMANCE.md as the body of the conformance page's Markdown copy.
 *
 * @param {string} text  The file.
 * @param {(message: string) => void} [report]  Told about a tag this does not know.
 * @returns {string}
 */
export function conformanceMarkdown(text, report = () => {}) {
  let body = text.replace(/^\s*<!--[\s\S]*?-->\s*/u, '');
  body = body
    .replaceAll(/^\[cv-[a-z-]+\]:.*$\n?/gmu, '')
    .replaceAll(/!\[[^\]]*\]\[cv-[a-z-]+\] ?/gu, '')
    .replaceAll(/^(?:<details(?: open)?>|<\/details>)[ \t]*$/gmu, '')
    .replaceAll(/^<summary>([\s\S]*?)<\/summary>[ \t]*$/gmu, (_match, inner) => {
      const title = line(inner.replaceAll(/<\/?b>/gu, ''));
      return `## ${title}`;
    })
    .replaceAll(/<\/?sub>/gu, '')
    .replaceAll(/<b>([\s\S]*?)<\/b>/gu, '**$1**')
    .replaceAll(DEFINITION, (_match, label, url) => `${label}${wholeAddress(url, report)}`);
  const leftover = new Set();
  // A tag outside code spans that this transform did not consume. The spans
  // are read as the page reads them (scripts/shared/markdown-spans.mjs, rule
  // F65), so a backtick a span holds or escapes ends no span here either.
  let at = 0;
  const outside = [];
  const pieces = [];
  for (const [start, end] of inlineSpans(body)) {
    outside.push(body.slice(at, start).replaceAll(INLINE_DESTINATION, (_match, url) => `](${wholeAddress(url, report)})`));
    pieces.push(outside.at(-1), body.slice(start, end));
    at = end;
  }
  outside.push(body.slice(at).replaceAll(INLINE_DESTINATION, (_match, url) => `](${wholeAddress(url, report)})`));
  pieces.push(outside.at(-1));
  body = pieces.join('');
  for (const segment of outside) {
    for (const [, name] of segment.matchAll(/<\/?([a-zA-Z][a-zA-Z0-9]*)\b/gu)) {
      if (!KNOWN_TAGS.has(name.toLowerCase())) leftover.add(name);
    }
  }
  for (const name of leftover) report(`docs/CONFORMANCE.md carries <${name}>, which Conformance.md.mjs has no rule for`);
  return decodeEntities(body)
    .replaceAll(/\n{3,}/gu, '\n\n')
    .trim();
}

/**
 * Where a section of the file opens: `<details>`, or `<details open>` when one
 * of its checks fails, and the bold title of its summary.
 */
const SECTION = /^<details(?: open)?>\n<summary><b>([\s\S]*?)<\/b>/gmu;

/** The paragraph that opens the table of the checks closest to their limit. */
const CLOSEST = /^\*\*The \d+ checks closest to their published limit\*\*$/mu;

/**
 * docs/CONFORMANCE.md cut where the pages cut the report: its opening, the
 * table of the checks closest to their limit, the showcase panels and one
 * section per domain, by the domain's title.
 *
 * @param {string} text  The file.
 * @returns {{ opening: string, closest: string, panels: string, domains: Map<string, string> }}
 * @throws {Error}  When the file has no table of the closest checks or no section.
 */
export function reportParts(text) {
  const closestAt = text.search(CLOSEST);
  const starts = [...text.matchAll(SECTION)].map((match) => ({ at: match.index, title: decodeEntities(match[1]) }));
  if (closestAt === -1 || starts.length === 0 || starts[0].at < closestAt) {
    throw new Error('docs/CONFORMANCE.md no longer opens with the closest checks before its sections');
  }
  const sections = starts.map((start, i) => ({
    title: start.title,
    text: text.slice(start.at, i + 1 < starts.length ? starts[i + 1].at : text.length).trim(),
  }));
  const [showcase, ...rest] = sections;
  return {
    opening: text.slice(0, closestAt).trim(),
    closest: text.slice(closestAt, starts[0].at).trim(),
    panels: showcase.text.replace(/^<details(?: open)?>\n<summary>[\s\S]*?<\/summary>\n/u, '').replace(/<\/details>\s*$/u, '').trim(),
    domains: new Map(rest.map((section) => [section.title, section.text])),
  };
}

/** The topic list of the index, each topic linked to its copy, with its domains under it. */
function topicList(lang, url) {
  const words =
    lang === 'es'
      ? { pass: 'superadas', domains: (n) => `${n} ${n === 1 ? 'dominio' : 'dominios'}`, more: (n) => `y ${n} más` }
      : { pass: 'pass', domains: (n) => `${n} ${n === 1 ? 'domain' : 'domains'}`, more: (n) => `and ${n} more` };
  return topicGroups(report, lang)
    .map((group) => {
      const page = url(`/${lang === 'es' ? 'es/' : ''}reference/conformance/${group.id}/index.md`);
      const head = `- [${literalText(group.label)}](${page}): ${group.passing}/${group.checks} ${words.pass}, ${words.domains(group.domains.length)}`;
      const items = group.domains.map((domain) => {
        const named = designationsOf(report, domain);
        const documents = named.shown.length > 0 ? `; ${named.shown.join(', ')}${named.more > 0 ? ` ${words.more(named.more)}` : ''}` : '';
        return `  - ${literalText(domain.title)}: ${domain.passing}/${domain.checks}${documents}`;
      });
      return [head, ...items].join('\n');
    })
    .join('\n');
}

/**
 * What a Spanish copy says where the English one holds rows: a sentence that
 * links the English copy by its words, so that its full stop is no part of an
 * address.
 */
const POINTER = (url) =>
  'Las filas del informe, con sus designaciones de norma, apartados, magnitudes y unidades tal como las ' +
  `ejecuta el registro de comprobaciones, están en texto plano en la [copia en Markdown de la página en ` +
  `inglés](${url}).`;

const PARTS = new Set(['summary', 'topics', 'closest', 'panels', 'key']);

export default markdownFor({
  tag: 'Conformance',
  props: ['lang', 'part', 'topic'],
  toMarkdown(node, ctx) {
    const lang = ctx.attr(node, 'lang') === 'es' ? 'es' : 'en';
    if (lang !== ctx.lang) ctx.issue(node, `Conformance lang="${lang}" on a page in ${ctx.lang}`);
    const part = ctx.attr(node, 'part');
    const topic = ctx.attr(node, 'topic');
    if ((part === undefined) === (topic === undefined) || (part !== undefined && !PARTS.has(part))) {
      ctx.issue(node, 'Conformance renders one part of the index (part="...") or one topic page (topic="...")');
      return '';
    }
    const url = (path) => ctx.site.url(path);
    const english = (path) => url(`/reference/conformance/${path}index.md`);
    const report_ = (message) => ctx.issue(node, message);
    let parts;
    try {
      parts = reportParts(readCommittedText(join(REPO_DIR, 'docs', 'CONFORMANCE.md')));
    } catch (error) {
      ctx.issue(node, error.message);
      return '';
    }
    if (topic !== undefined) {
      if (lang === 'es') return `${keyMarkdown('es')}\n\n${POINTER(english(`${topic}/`))}`;
      const group = topicGroups(report, lang).find((entry) => entry.id === topic);
      if (!group) {
        ctx.issue(node, `Conformance topic="${topic}" is no topic the report has a page for`);
        return '';
      }
      const sections = group.domains.map((domain) => {
        const section = parts.domains.get(domain.title);
        if (section === undefined) ctx.issue(node, `docs/CONFORMANCE.md has no section for the domain ${domain.title}`);
        return section ?? '';
      });
      return `${keyMarkdown('en')}\n\n${conformanceMarkdown(sections.join('\n\n'), report_)}`;
    }
    switch (part) {
      case 'summary': {
        const licence = datasetLicenceMarkdown('report', lang);
        return lang === 'es' ? `${licence}\n\n${POINTER(english(''))}` : `${licence}\n\n${conformanceMarkdown(parts.opening, report_)}`;
      }
      case 'topics':
        return topicList(lang, url);
      case 'closest':
        return lang === 'es' ? POINTER(english('')) : conformanceMarkdown(parts.closest, report_);
      case 'panels':
        return lang === 'es' ? POINTER(english('')) : conformanceMarkdown(parts.panels, report_);
      default:
        return keyMarkdown(lang);
    }
  },
});
