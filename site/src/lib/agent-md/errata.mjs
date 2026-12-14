/**
 * What the line that joins a page to the errata registry states, for the
 * `Errata:` and `Used-by:` lines of its Markdown copy: the same join that
 * src/components/ErrataLinks.astro draws (src/lib/page-errata.ts hands it the
 * docs collection; this hands it the pages read from disk).
 *
 * @module
 */
import { basePath, siteUrl } from '../../data/site.mjs';
import { errataLinks } from '../errata-links.mjs';
import { readEntries } from './content.mjs';
import { CONTENT_DIR } from './render.mjs';

/**
 * The `Errata:` and `Used-by:` provider for the copies of one content tree:
 * each route to the links its page's line gives, or nothing for a page that
 * shows no line.
 *
 * @param {string} [contentDir]
 * @returns {(route: string) => { errata?: import('./header.mjs').HeaderLink[], usedBy?: import('./header.mjs').HeaderLink[] } | undefined}
 */
export function errataProvider(contentDir = CONTENT_DIR) {
  const entries = readEntries('', contentDir);
  const byId = new Map(entries.map((entry) => [entry.id, entry]));
  const langOf = (/** @type {string} */ id) => (id === 'es' || id.startsWith('es/') ? 'es' : 'en');
  /** @type {Map<'en' | 'es', ReturnType<typeof errataLinks>>} */
  const joins = new Map();
  const joinOf = (/** @type {'en' | 'es'} */ lang) => {
    if (!joins.has(lang)) {
      const pages = entries
        .filter((page) => langOf(page.id) === lang)
        .map(({ id, data }) => ({ id, title: data.title, references: data.references, corrects: data.corrects, correctsAlso: data.correctsAlso }));
      joins.set(lang, errataLinks({ pages, lang }));
    }
    return joins.get(lang);
  };
  const address = (/** @type {string} */ id) => `${siteUrl}${basePath}/${id}/`;
  return (route) => {
    const entry = byId.get(route);
    if (entry === undefined) return undefined;
    const join = joinOf(langOf(route));
    const recorded = join.errataOf(entry.data.references);
    const uses = join.usesOf(entry.data.corrects, entry.data.correctsAlso);
    if (!recorded && !uses) return undefined;
    return {
      errata: recorded?.works.map((work) => ({ name: work.name, url: address(work.id) })),
      usedBy: uses?.pages.map((page) => ({ name: page.title, url: address(page.id) })),
    };
  };
}
