/**
 * The errata registry joined to the pages that use the documents it corrects.
 *
 * Each page of the registry names the works its entries correct in its
 * `corrects` frontmatter, by the fragment of each work's `@id`
 * (`std-iso-3744-2010`), and every other page names the works it implements in
 * its `references`. An entry whose defect other documents print too, as ISO
 * 3741, 3743-1, 3746 and 3747 print Equation (21) of ISO 3744, is filed once,
 * under the document its heading names, and its page names the others in
 * `correctsAlso` (SHARED_PRINT in scripts/generate_site_reports.py). A reader of the sound power guide has to be told that the
 * text of ISO 3744 has recorded defects, and a reader of those defects needs
 * the way to the method.
 *
 * This module is the join, read from both ends:
 *
 * - `errataOf(references)` is the line under a page's title: the works the
 *   page implements whose printed text has recorded defects, each with the
 *   page of the registry that holds them;
 * - `usesOf(corrects, correctsAlso)` is the line under an errata page's title:
 *   the pages that implement a work the page corrects, and which of its works
 *   they are.
 *
 * A work is led to one page. That is the page that corrects it as its own
 * where there is one, which then points to the entry filed elsewhere; and the
 * page that corrects it also where there is none, as for ISO 3741, whose only
 * recorded defect is the one it shares with ISO 3744. So a name stands once in
 * a line, and a page links an errata page exactly when the errata page links
 * it.
 *
 * A fragment carries the edition, as the designation it is made from does, so
 * a guide to ISO 717-1:2020 is not sent to a defect of the 2013 edition. A
 * work a page cites and does not implement (`implemented: false`) joins
 * nothing, as it gets no header chip and no conformance check.
 *
 * The works are never copied into the errata page's `references`: those also
 * make the References section, the header chips and the search tokens of the
 * standards a page implements, and the page would rank with the guides
 * (src/content.config.ts, `corrects`).
 *
 * Nothing here starts a process or reads a file: the pages are handed in, by
 * the build from the docs collection (src/lib/page-errata.ts), by the
 * Markdown copies from disk (src/lib/agent-md/errata.mjs) and by a test from
 * its own.
 */
import { referenceId } from './citations.mjs';
import { workName } from './conformance-evidence.mjs';

/**
 * A page as the join reads it.
 *
 * @typedef {object} Page
 * @property {string} id  The content entry's id, `es/reference/errata/iso-3744`.
 * @property {string} [title]
 * @property {readonly object[]} [references]  The works it cites.
 * @property {readonly string[]} [corrects]  On an errata page, the works it corrects.
 * @property {readonly string[]} [correctsAlso]  On an errata page, the works
 *   that print the defect of one of its entries too.
 */

/** @typedef {{ works: { name: string, id: string }[] }} RecordedErrata  Each work by its name in a line, with the id of the errata page that corrects it. */

/** @typedef {{ works: string[], pages: { id: string, title: string }[] }} ErrataUses  The works used, by name, and the pages that use one of them. */

/** The fragment of a work's `@id`, the form an errata page's `corrects` names it in. */
export const workFragment = (ref) => referenceId(ref, '').slice(1);

/**
 * The works a page implements, each reference under its fragment, in the
 * page's order.
 *
 * @param {readonly object[] | undefined} references
 * @returns {Map<string, object>}
 */
export function implementedWorks(references) {
  const works = new Map();
  for (const ref of references ?? []) {
    if (ref.implemented === false) continue;
    const fragment = workFragment(ref);
    if (!works.has(fragment)) works.set(fragment, ref);
  }
  return works;
}

/** Whether a page is one of the reference section rather than a guide. */
const isReference = (id) => /^(?:es\/)?reference\//.test(id);

/**
 * The join of the pages of one language.
 *
 * @param {{ pages: Iterable<Page>, lang?: 'en' | 'es' }} options  `lang` names
 *   an article's two authors with "&" or "y".
 * @returns {{
 *   errataOf: (references: readonly object[] | undefined) => RecordedErrata | undefined,
 *   usesOf: (corrects: readonly string[] | undefined, correctsAlso?: readonly string[] | undefined) => ErrataUses | undefined,
 * }} Each gives nothing for a page with no line. The pages of `usesOf` come
 *   guides first and the pages of the reference section after, each in the
 *   order of their ids, which is the same in both languages.
 * @throws {Error} When two errata pages correct one work, when two correct it
 *   also and none as its own, or when a page that uses a corrected work has no
 *   title to be named by.
 */
export function errataLinks({ pages, lang = 'en' }) {
  const all = [...pages];
  /** Fragment of a corrected work -> the errata page that corrects it as its own. */
  const ownOn = new Map();
  for (const { id, corrects } of all) {
    for (const fragment of corrects ?? []) {
      const other = ownOn.get(fragment);
      if (other !== undefined) throw new Error(`errata: ${other} and ${id} both correct ${fragment}`);
      ownOn.set(fragment, id);
    }
  }
  /** Fragment of a corrected work -> the errata page a line leads it to. */
  const correctedOn = new Map(ownOn);
  for (const { id, correctsAlso } of all) {
    for (const fragment of correctsAlso ?? []) {
      if (ownOn.has(fragment)) continue;
      const other = correctedOn.get(fragment);
      if (other !== undefined) {
        throw new Error(`errata: ${other} and ${id} both correct ${fragment} also, and no page corrects it as its own`);
      }
      correctedOn.set(fragment, id);
    }
  }

  /** Fragment of a corrected work -> the name it has in a line, and the pages that implement it. */
  const uses = new Map();
  const ordered = all.toSorted((a, b) => Number(isReference(a.id)) - Number(isReference(b.id)) || (a.id < b.id ? -1 : 1));
  for (const { id, title, references } of ordered) {
    for (const [fragment, ref] of implementedWorks(references)) {
      if (!correctedOn.has(fragment)) continue;
      if (!title) throw new Error(`errata: ${id} implements ${fragment} and has no title`);
      if (!uses.has(fragment)) uses.set(fragment, { name: workName(ref, lang), pages: new Map() });
      uses.get(fragment).pages.set(id, title);
    }
  }
  const position = new Map(ordered.map(({ id }, index) => [id, index]));

  return {
    errataOf(references) {
      const works = [...implementedWorks(references)]
        .filter(([fragment]) => correctedOn.has(fragment))
        .map(([fragment, ref]) => ({ name: workName(ref, lang), id: correctedOn.get(fragment) }));
      // Two papers of the same authors and year are one name in a line, and
      // their defects are on one page: one link says it.
      const links = [...new Map(works.map((work) => [`${work.name}\n${work.id}`, work])).values()];
      return links.length > 0 ? { works: links } : undefined;
    },
    usesOf(corrects, correctsAlso) {
      // A work this page corrects also is led here only when no page corrects
      // it as its own; otherwise it is led there, and that page points here.
      const led = [...(corrects ?? []), ...(correctsAlso ?? []).filter((fragment) => !ownOn.has(fragment))];
      const used = led.filter((fragment) => uses.has(fragment)).map((fragment) => uses.get(fragment));
      if (used.length === 0) return undefined;
      const titles = new Map(used.flatMap((work) => [...work.pages]));
      return {
        works: [...new Set(used.map((work) => work.name))],
        pages: [...titles].map(([id, title]) => ({ id, title })).sort((a, b) => position.get(a.id) - position.get(b.id)),
      };
    },
  };
}
