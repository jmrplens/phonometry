/**
 * When a commit moves the date a page's content last changed, and the two
 * files that tell the rule what it cannot see for itself. The history is
 * read in src/lib/content-dates.mjs, once per build; nothing here starts a
 * process, so a page, the sitemap stamp and the first-publication dates can
 * all import the rule and the day they publish without reaching for git.
 *
 * The rule: a commit moves a page's date unless
 *
 * - every change it made to the file is inside the frontmatter keys that
 *   src/lib/frontmatter-keys.mjs classes as `label` (`title`, `description`,
 *   `sidebar`: search snippets and navigation, not the text of the page) or
 *   `metadata` (`corrects`, `searchTitle`: read by the structured data or the
 *   site search, never shown), or a mode change that left the content as it
 *   was; a frontmatter key in no class stops the build, named, so that a key
 *   added for machines is classed before it can move a date;
 * - every change it made took the base path or the host the site was
 *   published under before out of a link and put the site's own in its
 *   place (`linksMovedOnly`): the move of the site to the root of
 *   phonometry.dev rewrote 12 144 links in 952 files, and no reader of a
 *   page saw a word of it change;
 * - it moved the file without changing it: the page reached its new address
 *   with the same blob, and its history carries on at the old one;
 * - or it is listed in `site/date-ignore-revs.txt`, which names the
 *   mechanical sweeps the first rule cannot see (one that rewrote the lead
 *   sentence of every API page along with its description).
 *
 * The commit that created a page always counts, listed or not: no page is
 * older than its first version.
 *
 * Some pages are built from data outside their own file: the landing page
 * states the conformance counts and the release, the conformance report
 * renders `docs/conformance.json`, a catalogue page renders its table.
 * Their file can stand still while what a reader sees changes, so
 * `site/date-sources.json` lists them with the files they are built from,
 * and such a page is dated by the newest of its own date and theirs. Every
 * commit to a source counts, since a source is data rather than a page with
 * frontmatter; a source inside the content tree stands for the pages there,
 * each dated by the rule above; and a count, which is all some pages show
 * of a directory or a registry, moves only with a commit that changed it: a
 * count of files with one that changed how many there are, a count of the
 * lines of a file that match a pattern with one that changed how many do.
 * One count is a page's own: the "Verified by" line under a guide's title
 * (src/components/VerifiedBy.astro) is drawn from the conformance report and
 * the page's references, so a commit to the report moves a page only when it
 * changed the line that page shows, and leaves every other page where it is.
 * A commit to the report from before the component that draws the line was
 * added changed no line anyone saw, and moves no page.
 * The line that joins a page to the errata registry
 * (src/components/ErrataLinks.astro) is a page's own too: a commit to an errata
 * page moves the pages that implement a document it began or ceased to
 * correct, and a commit to any other page moves the errata pages of the
 * documents it began or ceased to implement or whose line names it by a title
 * the commit changed.
 * A text, the matches of a pattern in some files, which is all the index of
 * fiches shows of the guides, moves with a commit that changed one of them,
 * and not with one that changed the rest of a guide.
 * The build fails on a page or a source that HEAD does not have, and
 * site/scripts/content-dates.test.mjs fails on a page that reaches data
 * without being listed, and on an entry that leaves out a module its pages
 * reach.
 */
import { existsSync, readFileSync } from 'node:fs';

import { LEGACY_ORIGINS, basePath, siteUrl } from '../data/site.mjs';
import { domainIds } from '../data/topics.mjs';
import { keysOfClass, refuseUnclassifiedKeys, topLevelKey } from './frontmatter-keys.mjs';

/** The content collection, relative to the site root. */
export const CONTENT_DIR = 'src/content/docs';

/** The commits that move no date, relative to the site root. */
export const IGNORE_REVS = 'date-ignore-revs.txt';

/** The pages built from data outside their file, and that data; relative to the site root. */
export const DATE_SOURCES = 'date-sources.json';

/**
 * The frontmatter keys whose changes move no date: the labels of the page and
 * the keys only machines read, as src/lib/frontmatter-keys.mjs classes them.
 */
export const DATELESS_KEYS = Object.freeze([...keysOfClass('label'), ...keysOfClass('metadata')]);

/** A commit as git names it in full, and as the ignore list has to. */
export const FULL_SHA = /^[0-9a-f]{40}$/;

/** What a pathspec of a count writes for each topic of the navigation. */
const TOPIC = '{topic}';

const DATELESS = new Set(DATELESS_KEYS);

/**
 * The frontmatter and the body of a page, line endings normalised.
 *
 * @param {string} text
 * @returns {{ head: string | null, body: string }}
 */
function splitPage(text) {
  const normal = text.replace(/\r\n?/g, '\n');
  // The closing fence is a line of its own, so a `---` at the end of a
  // description line does not close the frontmatter early.
  const match = /^---[ \t]*\n(?:([\s\S]*?)\n)?---[ \t]*(?:\n|$)/.exec(normal);
  if (!match) return { head: null, body: normal };
  return { head: match[1] ?? '', body: normal.slice(match[0].length) };
}

/**
 * The frontmatter with the dateless keys taken out: each top-level key with
 * the lines that continue it (a folded description, the fields of `sidebar`),
 * trailing blank lines dropped, so the same text before and after a commit
 * means the commit changed nothing else up there. A key is read as YAML
 * reads it, bare, dotted or in quotes (`topLevelKey`), so a quoted key is
 * classed like a bare one and is never taken for part of the key above it. A
 * comment at column 0 is a block of its own and counts like any other key. A
 * key in no class is refused, named.
 *
 * @param {string} head
 * @returns {string}
 */
function datedFrontmatter(head) {
  const blocks = [];
  for (const line of head.split('\n')) {
    const key = topLevelKey(line);
    if (key !== null || line.startsWith('#') || blocks.length === 0) {
      blocks.push({ key, lines: [line] });
    } else {
      blocks.at(-1).lines.push(line);
    }
  }
  refuseUnclassifiedKeys(
    blocks.flatMap((block) => (block.key === null ? [] : [block.key])),
    'the date rule',
  );
  return blocks
    .filter((block) => !DATELESS.has(block.key))
    .map((block) => block.lines.join('\n').replace(/\s+$/, ''))
    .join('\n');
}

/**
 * Whether going from `before` to `after` changed only the dateless keys of
 * the frontmatter (or nothing at all). Throws on a frontmatter key in no
 * class of src/lib/frontmatter-keys.mjs, on either side.
 *
 * @param {string} before The page as it was.
 * @param {string} after The page as the commit left it.
 * @returns {boolean}
 */
export function frontmatterOnly(before, after) {
  const a = splitPage(before);
  const b = splitPage(after);
  // Both sides are read whatever the body did, so a key in no class is
  // refused the first time the rule meets it, not the first time it matters.
  const [datedA, datedB] = [a, b].map(({ head }) => (head === null ? null : datedFrontmatter(head)));
  if (a.body !== b.body) return false;
  // A frontmatter added or taken away counts: null is no string.
  return datedA === datedB;
}

/** A string as a regular expression matches it, character for character. */
const literal = (text) => text.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&');

/**
 * What follows a base path that ends where a link's path starts: a path, a
 * quote, a closing bracket, a fragment, a query, a space or the end.
 */
const BASE_END = String.raw`(?=[/'"\x60)\s#?]|$)`;

/**
 * One rewrite of a page's links: what it finds, and what it puts in place of
 * each match, given the match, where it starts and the whole text.
 *
 * @typedef {[RegExp, (match: string, offset: number, text: string) => string]} LinkMove
 */

/**
 * The rewrites that take each origin the site was published under before
 * (site-targets.json `legacy`) out of a page's links and put the site's own
 * in its place: an absolute link on the old host and base names the site's
 * host and base, and a root-relative link loses the old base path, which is
 * read where a link's path starts (after a bracket, a quote, a space or the
 * line's start, never inside another path such as `src/phonometry` or a
 * longer name such as `/phonometry-assets`), as site/scripts/base-path.mjs
 * reads it.
 *
 * @param {readonly {siteUrl: string, basePath: string}[]} legacy
 * @param {{siteUrl: string, basePath: string}} target
 * @returns {LinkMove[]}
 */
function linkMoves(legacy, target) {
  return legacy.flatMap(({ siteUrl: oldOrigin, basePath: oldBase }) => {
    const absolute = [new RegExp(`${literal(`${oldOrigin}${oldBase}`)}${BASE_END}`, 'gm'), () => `${target.siteUrl}${target.basePath}`];
    if (oldBase === '') return [absolute];
    const relative = [
      new RegExp(`(?<![\\w.\\-/])${literal(oldBase)}${BASE_END}`, 'gm'),
      (match, offset, text) => (text[offset + match.length] === '/' ? target.basePath : target.basePath || '/'),
    ];
    return [absolute, relative];
  });
}

/** The rewrites of every link through a legacy origin of site-targets.json, for the current target. */
export const MOVES = linkMoves(LEGACY_ORIGINS, { siteUrl, basePath });

/**
 * Whether going from `before` to `after` changed nothing a reader sees but
 * the address the links are written with: `after` is `before` with every
 * link through a base path or host the site was published under before
 * rewritten for the site's own (`linkMoves`), give or take the dateless keys
 * of the frontmatter. The rewrite runs on the old side alone, so a commit
 * that gave a link the base path it lacked, a link that had sent its reader
 * nowhere, still counts, as does one that sent a link to another page under
 * the old base. A commit `frontmatterOnly` passes over passes here too.
 * Throws as `frontmatterOnly` does.
 *
 * @param {string} before The page as it was.
 * @param {string} after The page as the commit left it.
 * @param {LinkMove[]} [moves] The rewrites; the site's own unless a test says otherwise.
 * @returns {boolean}
 */
export function linksMovedOnly(before, after, moves = MOVES) {
  if (frontmatterOnly(before, after)) return true;
  const moved = moves.reduce((text, [pattern, replace]) => text.replace(pattern, replace), before);
  return moved !== before && frontmatterOnly(moved, after);
}

/**
 * The commits `site/date-ignore-revs.txt` lists: one full 40-character SHA
 * per line, `#` starting a comment, blank lines ignored.
 *
 * @param {string} file
 * @returns {Set<string>}
 */
export function readIgnoreRevs(file) {
  const revs = new Set();
  if (!existsSync(file)) return revs;
  readFileSync(file, 'utf8')
    .split('\n')
    .forEach((raw, index) => {
      const line = raw.replace(/#.*/, '').trim();
      if (line === '') return;
      if (!FULL_SHA.test(line)) {
        throw new Error(
          `${file}:${index + 1}: "${line}" is not a full 40-character commit SHA ` +
            '(abbreviated ones can grow ambiguous as the history does).',
        );
      }
      revs.add(line);
    });
  return revs;
}

/**
 * A count of the lines of one file that match a pattern: how many entries
 * a registry holds, say, where each entry opens with a heading.
 *
 * @typedef {{ file: string, lines: string }} LineCount
 */

/**
 * The text a page shows of other files: every match of a pattern in the
 * files some pathspecs name, as the title and the sentence each guide gives
 * a fiche in its `<ReportPreview>`, which the index of fiches prints; or the
 * works the frontmatter of those pages cites, with the title of each page
 * that cites any (`frontmatter: 'references'`), which the bibliography lists,
 * or without the titles (`frontmatter: 'works'`), for pages a bibliography
 * reads only for the works they cite.
 *
 * @typedef {{ files: string[], pattern?: string, frontmatter?: 'references' | 'works' }} MatchedText
 */

/**
 * The "Verified by" line each page draws from a conformance report: how many
 * of its checks are based on the works the page cites, and in which domains
 * (src/lib/conformance-evidence.mjs), drawn by the component `drawnBy`. A
 * count of each page on its own.
 *
 * @typedef {{ report: string, drawnBy: string }} VerifiedCount
 */

/**
 * The line that joins each page to the errata registry: the documents it
 * implements that an errata page corrects or, on an errata page, the pages
 * that implement a document it corrects (src/lib/errata-links.mjs), drawn by
 * the component `drawnBy`. `registry` is the directories of the errata pages,
 * and `pages` the pathspecs of the pages read against them. A count of each
 * page on its own.
 *
 * @typedef {{ registry: string[], pages: string[], drawnBy: string }} ErrataCount
 */

/**
 * The entries of `site/date-sources.json`: each names pages (`pages`), the
 * files they are built from (`sources`), the numbers they show of other
 * files (`counts`, under the name of each number) and the text they show of
 * other files (`texts`, under the name of each text). A count is either a
 * list of git pathspecs, whose number is how many files they match,
 * `{ "file": path, "lines": pattern }`, whose number is how many lines of
 * that file the regular expression matches, read with the `m` flag,
 * `{ "report": path, "drawnBy": path }`, the "Verified by" line each page
 * draws from that conformance report, or `{ "registry": directories,
 * "pages": pathspecs, "drawnBy": path }`, the line that joins each page to
 * the errata pages of those directories; these two are each page's own, since
 * the component `drawnBy` was added. A text is `{ "files": pathspecs,
 * "pattern": pattern }`: every match of the regular expression, read with
 * the `m` flag, in each file the pathspecs match; or `{ "files": pathspecs,
 * "frontmatter": "references" }`: the works the frontmatter of each of those
 * pages cites and, of a page that cites any, its title, read with the parser
 * the content collection reads them with (src/lib/page-references.mjs), or
 * `"frontmatter": "works"`, the same without the titles. Paths
 * are from the repository root, as git names them, and one ending in `/` is
 * a directory. A pathspec of a count that holds `{topic}` stands for one
 * per topic, so a count over the topic directories follows the navigation
 * the way `src/data/repo-stats.mjs` does and needs no list of folders kept
 * beside it. Keys that begin with an underscore are notes. No file means no
 * page has sources.
 *
 * @param {string} file
 * @param {{ topics?: readonly string[] }} [options] What `{topic}` stands
 *   for: the topics the navigation teaches unless a caller says otherwise.
 * @returns {Array<{ pages: string[], sources: string[], counts: Record<string, string[] | LineCount | VerifiedCount | ErrataCount>, texts: Record<string, MatchedText> }>}
 */
export function readDateSources(file, { topics = domainIds } = {}) {
  if (!existsSync(file)) return [];
  let data;
  try {
    data = JSON.parse(readFileSync(file, 'utf8'));
  } catch (error) {
    throw new Error(`${file}: ${error.message}`);
  }
  if (!Array.isArray(data?.entries)) throw new Error(`${file}: no "entries" list.`);
  return data.entries.map((entry, index) => {
    const where = `${file}, entry ${index + 1}`;
    const unknown = Object.keys(entry ?? {}).filter(
      (key) => !key.startsWith('_') && !['pages', 'sources', 'counts', 'texts'].includes(key),
    );
    if (unknown.length > 0) throw new Error(`${where}: unknown key(s) ${unknown.join(', ')}.`);
    const paths = (value, key, { magic = false } = {}) => {
      const list = value ?? [];
      const bad = Array.isArray(list)
        ? list.filter(
            (path) =>
              typeof path !== 'string' ||
              path === '' ||
              path.startsWith('/') ||
              path.split('/').includes('..') ||
              (!magic && path.startsWith(':')),
          )
        : [list];
      if (bad.length > 0) {
        throw new Error(
          `${where}: "${key}" takes paths from the repository root` +
            `${magic ? ' or git pathspecs' : ''}, not ${JSON.stringify(bad[0])}.`,
        );
      }
      return list;
    };
    const pages = paths(entry.pages, 'pages');
    const sources = paths(entry.sources, 'sources');
    const counted = entry.counts ?? {};
    if (typeof counted !== 'object' || Array.isArray(counted) || counted === null) {
      throw new Error(`${where}: "counts" maps the name of each number to its pathspecs.`);
    }
    /** A pattern read with the `m` flag, refused with what is wrong with it. */
    const pattern = (value, key, what) => {
      if (typeof value !== 'string' || value === '') throw new Error(`${where}: ${key} is the pattern of ${what}.`);
      let invalid = null;
      try {
        RegExp(value, 'm');
      } catch (error) {
        invalid = error.message;
      }
      if (invalid !== null) throw new Error(`${where}: ${key}: ${invalid}`);
      return value;
    };
    const lineCount = (name, set) => {
      const unknownKeys = Object.keys(set).filter((key) => !['file', 'lines'].includes(key));
      if (unknownKeys.length > 0) {
        throw new Error(`${where}: unknown key(s) ${unknownKeys.join(', ')} in counts.${name}.`);
      }
      const [path] = paths([set.file], `counts.${name}.file`);
      if (path.endsWith('/')) throw new Error(`${where}: counts.${name}.file names a file, not ${JSON.stringify(path)}.`);
      return { file: path, lines: pattern(set.lines, `counts.${name}.lines`, 'the lines it counts') };
    };
    /** The one file a key of a count names. */
    const namedFile = (name, set, key) => {
      if (set[key] === undefined) throw new Error(`${where}: counts.${name}.${key} is missing.`);
      const [path] = paths([set[key]], `counts.${name}.${key}`);
      if (path.endsWith('/')) throw new Error(`${where}: counts.${name}.${key} names a file, not ${JSON.stringify(path)}.`);
      return path;
    };
    const verifiedCount = (name, set) => {
      const unknownKeys = Object.keys(set).filter((key) => !['report', 'drawnBy'].includes(key));
      if (unknownKeys.length > 0) {
        throw new Error(`${where}: unknown key(s) ${unknownKeys.join(', ')} in counts.${name}.`);
      }
      return { report: namedFile(name, set, 'report'), drawnBy: namedFile(name, set, 'drawnBy') };
    };
    const errataCount = (name, set) => {
      const unknownKeys = Object.keys(set).filter((key) => !['registry', 'pages', 'drawnBy'].includes(key));
      if (unknownKeys.length > 0) {
        throw new Error(`${where}: unknown key(s) ${unknownKeys.join(', ')} in counts.${name}.`);
      }
      const registry = paths(set.registry, `counts.${name}.registry`);
      const file = registry.find((path) => !path.endsWith('/'));
      if (file !== undefined) throw new Error(`${where}: counts.${name}.registry names directories, not ${JSON.stringify(file)}.`);
      const read = paths(set.pages, `counts.${name}.pages`, { magic: true });
      for (const [key, list] of Object.entries({ registry, pages: read })) {
        if (list.length === 0) throw new Error(`${where}: counts.${name}.${key} is missing.`);
      }
      return { registry, pages: read, drawnBy: namedFile(name, set, 'drawnBy') };
    };
    /** The count a name maps to, of the kind its keys say. */
    const objectCount = (name, set) => {
      if (Object.hasOwn(set, 'report')) return verifiedCount(name, set);
      if (Object.hasOwn(set, 'registry')) return errataCount(name, set);
      return lineCount(name, set);
    };
    const counts = Object.fromEntries(
      Object.entries(counted).map(([name, set]) => {
        if (typeof set === 'object' && set !== null && !Array.isArray(set)) {
          return [name, objectCount(name, set)];
        }
        const specs = paths(set, `counts.${name}`, { magic: true }).flatMap((spec) => {
          if (!spec.includes(TOPIC)) return [spec];
          if (topics.length === 0) {
            throw new Error(`${where}: ${TOPIC} in counts.${name}, and the navigation teaches no topic.`);
          }
          return topics.map((topic) => spec.replaceAll(TOPIC, topic));
        });
        if (specs.length === 0) throw new Error(`${where}: no pathspec for the count ${name}.`);
        return [name, specs];
      }),
    );
    const shown = entry.texts ?? {};
    if (typeof shown !== 'object' || Array.isArray(shown) || shown === null) {
      throw new Error(`${where}: "texts" maps the name of each text to its files and its pattern.`);
    }
    const texts = Object.fromEntries(
      Object.entries(shown).map(([name, set]) => {
        if (typeof set !== 'object' || Array.isArray(set) || set === null) {
          throw new Error(`${where}: texts.${name} is { "files": pathspecs, "pattern": pattern }.`);
        }
        const unknownKeys = Object.keys(set).filter((key) => !['files', 'pattern', 'frontmatter'].includes(key));
        if (unknownKeys.length > 0) {
          throw new Error(`${where}: unknown key(s) ${unknownKeys.join(', ')} in texts.${name}.`);
        }
        const files = paths(set.files, `texts.${name}.files`, { magic: true });
        if (files.length === 0) throw new Error(`${where}: no pathspec for the text ${name}.`);
        if (Object.hasOwn(set, 'frontmatter')) {
          if (Object.hasOwn(set, 'pattern') || !['references', 'works'].includes(set.frontmatter)) {
            throw new Error(
              `${where}: texts.${name} reads either a pattern or "frontmatter": "references" (the works its pages cite and their titles) or "works" (the works alone).`,
            );
          }
          return [name, { files, frontmatter: set.frontmatter }];
        }
        return [name, { files, pattern: pattern(set.pattern, `texts.${name}.pattern`, 'the text it shows') }];
      }),
    );
    if (pages.length === 0) throw new Error(`${where} names no page.`);
    if (sources.length === 0 && Object.keys(counts).length === 0 && Object.keys(texts).length === 0) {
      throw new Error(`${where} names no source.`);
    }
    return { pages, sources, counts, texts };
  });
}

/**
 * The day a date falls on in UTC, as `YYYY-MM-DD`: the form the sitemap and
 * the structured data publish, and the day the footer shows.
 *
 * @param {Date} date
 * @returns {string}
 */
export function isoDay(date) {
  return date.toISOString().slice(0, 10);
}

/**
 * The moment a date names in UTC, to the second, as `YYYY-MM-DDTHH:MM:SSZ`:
 * the form the footer's `<time datetime>` and a Markdown copy's `Updated:`
 * line carry. The edge serves a page's Last-Modified from it (the last
 * `<time datetime>` of the footer, the `Updated:` line of a copy), and a day
 * alone reads there as midnight, so a second change on the same day would
 * answer a revalidation with 304. A commit's time is whole seconds, as an
 * HTTP date is; the part of a second any other date carries is dropped, never
 * rounded up past the moment.
 *
 * @param {Date} date
 * @returns {string}
 */
export function isoInstant(date) {
  return `${date.toISOString().slice(0, 19)}Z`;
}
