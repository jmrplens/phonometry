/**
 * Maps a documentation media reference to the copy this site serves.
 *
 * The figures, animations and report fiches are authored with the absolute
 * raw.githubusercontent.com URL, because the same markdown is mirrored under
 * docs/ and rendered by GitHub, which has no build step and needs a URL that
 * resolves on its own. The site does have a build step, so it serves its own
 * copy instead of hotlinking a third origin that is not a CDN, caches for five
 * minutes, is rate limited, and breaks silently when a file is renamed on
 * `main`.
 *
 * scripts/stage-media.mjs copies the media into public/media before the build.
 * A figure, a poster or a fiche keeps its own name there. A clip does not:
 * the zone rule sends every clip to a clip host whose keys are never
 * overwritten, so each is served as `<stem>.<hash>.webm`, the hash taken from
 * its bytes (src/lib/clip-name.mjs). assets.lock and src/data/clip-names.json,
 * committed together, pin what a page plays: the lock names the commit of
 * jmrplens/phonometry-assets the clips come from, and the record names the
 * hash of each clip at that commit. Reading the record, and not the clips,
 * lets every writer of a clip's address (the components, the rehype pass
 * over hand-written HTML, the Markdown copies, `make llms`, `astro dev`, the
 * tests) name it with no checkout of that repository.
 */
import clipRecord from '../data/clip-names.json' with { type: 'json' };
import { clipName } from './clip-name.mjs';

/**
 * Absolute prefixes that identify a reference to media this site serves.
 *
 * The third is the clips: they live in jmrplens/phonometry-assets rather than
 * here, for the reason scripts/assets_dir.py gives, and stage-media.mjs
 * copies them from a checkout of that repository at the commit assets.lock
 * records. So a page on main shows the clips main was built against, whatever
 * has since been pushed to that repository's own main.
 */
export const REMOTE_PREFIXES = [
  'https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/',
  'https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/',
  'https://raw.githubusercontent.com/jmrplens/phonometry-assets/main/images/',
];

/** Where stage-media.mjs puts them, relative to the site root. */
export const MEDIA_PATH = 'media';

/** The prefix of the clips, the one entry of REMOTE_PREFIXES whose WebM are renamed. */
export const CLIPS_PREFIX = REMOTE_PREFIXES[2];

/** The committed record: each clip's file name and the hash it is served under. */
let clipHashes = clipRecord.clips;

/**
 * Add names for a test over the committed record, or put the record back
 * alone with no argument. The pages of a test name clips that were never
 * rendered, and need a hash to be served under.
 *
 * @param {Record<string, string>} [hashes] File name to hash.
 */
export function setClipHashesForTests(hashes) {
  clipHashes = { ...clipRecord.clips, ...hashes };
}

/**
 * The name this site serves a file of the clips repository under.
 *
 * @param {string} name The file name as authored (`anim_x_es.webm`).
 * @returns {string} The content-addressed name for a WebM, `name` for a poster.
 * @throws {Error} For a WebM the record does not name: a page would link a
 *   clip the build does not stage and the clip host was never sent.
 */
export function servedClipName(name) {
  if (!name.endsWith('.webm')) return name;
  const hash = Object.hasOwn(clipHashes, name) ? clipHashes[name] : undefined;
  if (!hash) {
    throw new Error(
      `${name} is not in src/data/clip-names.json: render and publish it (make animations), ` +
        'or run `make clip-names` after changing assets.lock',
    );
  }
  return clipName(name.slice(0, -'.webm'.length), hash);
}

/**
 * The URL this site should serve for a media reference.
 *
 * @param {string} src  Reference as authored, remote or already local.
 * @param {string} [base]  Site base path. Defaults to the build's BASE_URL,
 *   which is what the components want; the rehype pass passes it explicitly.
 * @returns {string} This site's URL for that file, or `src` unchanged when the
 *   reference is not one of ours. Leaving an unknown URL alone keeps an
 *   external illustration working instead of rewriting it into a 404.
 */
export function mediaUrl(src, base) {
  if (!src) return src;
  const prefix = REMOTE_PREFIXES.find((p) => src.startsWith(p));
  if (!prefix) return src;
  const root = (base ?? import.meta.env?.BASE_URL ?? '/').replace(/\/$/, '');
  // A media fragment (`#t=10`) or a query stays on the URL; the file's name is what comes before it.
  const rest = src.slice(prefix.length);
  const cut = rest.search(/[?#]/);
  const name = cut === -1 ? rest : rest.slice(0, cut);
  const suffix = cut === -1 ? '' : rest.slice(cut);
  return `${root}/${MEDIA_PATH}/${prefix === CLIPS_PREFIX ? servedClipName(name) : name}${suffix}`;
}

/** True when `src` points at media this site is expected to serve itself. */
export function isOurMedia(src) {
  return Boolean(src) && REMOTE_PREFIXES.some((p) => src.startsWith(p));
}

/** What ends a URL written in HTML or Markdown text. */
const URL_END = /[\s"'<>()]/;

/**
 * Every URL of ours in a text, rewritten to the copy this site serves.
 *
 * For the HTML written inside Markdown, which remark keeps as raw text: each
 * URL is taken whole, from one of REMOTE_PREFIXES to the first character that
 * ends a URL, and passed to mediaUrl, so a clip gets the name its bytes give
 * as it does in a component. Found by plain string search, not a regular
 * expression built from the prefixes.
 *
 * @param {string} text
 * @param {string} base The site's base path.
 * @returns {string}
 */
export function rewriteMediaUrls(text, base) {
  let out = '';
  let at = 0;
  for (;;) {
    let start = -1;
    let prefix = '';
    for (const candidate of REMOTE_PREFIXES) {
      const found = text.indexOf(candidate, at);
      if (found !== -1 && (start === -1 || found < start)) {
        start = found;
        prefix = candidate;
      }
    }
    if (start === -1) return out + text.slice(at);
    let end = start + prefix.length;
    while (end < text.length && !URL_END.test(text[end])) end += 1;
    out += text.slice(at, start) + mediaUrl(text.slice(start, end), base);
    at = end;
  }
}

