// Stages the documentation media into the site's own asset tree, so the built
// pages serve every figure, animation and report preview from this origin
// instead of hotlinking raw.githubusercontent.com.
//
// Why not hotlink: raw.githubusercontent.com is not a CDN, it caches for five
// minutes against the Pages origin's ten, it is rate limited, GitHub asks
// people not to use it as an asset host, and the URLs were pinned to `main`,
// so renaming a figure silently broke every published page that showed it.
// Serving them here also means the figures finally belong to the pages they
// illustrate rather than to a third origin.
//
// What is staged, and what is not:
//   *.svg    copied verbatim. These are the figure pipeline's output and are
//            already minimal; re-encoding them is not wanted.
//   *.webp   copied, then recompressed in dist by optimize-images.mjs,
//            except the animation posters, which arrive at their quality.
//   *.webm   copied verbatim, under its content-addressed name (below).
//   *.gif    NOT staged. The GIFs exist only for the README GitHub
//            shows, which cannot play WebM; the site uses the WebM.
//
// The clips and their posters are not in this repository. They live in
// jmrplens/phonometry-assets (scripts/assets_dir.py says why), and are taken
// from a checkout of it: PHONOMETRY_ASSETS_DIR in the environment or in the
// repository .env, or the sibling ../phonometry-assets that `make assets`
// clones. The docs workflow fetches that checkout at the commit assets.lock
// records, so the published site carries the clips its code was rendered
// against and not whatever that repository's main holds by build time. A
// missing checkout stops the build: a site without its videos is broken, and
// a warning at the bottom of a prebuild log is how that would ship unseen.
//
// The markdown under docs/ keeps its absolute raw.githubusercontent URLs on
// purpose: GitHub renders those files directly and has no build step.
//
// The clips are staged under the name the committed record gives them,
// `<stem>.<hash>.webm` (src/data/clip-names.json, src/lib/clip-name.mjs): the
// zone rule sends every clip to a clip host whose keys are never overwritten,
// and the deploy uploads each name that host lacks. A clip whose bytes do not
// give the hash the record names, or one the record names and the checkout
// lacks, stops the build naming the file: the checkout is not at the commit
// assets.lock records, or the record was not written from it. To look at a
// render made with --no-publish, PHONOMETRY_UNPUBLISHED_CLIPS=1 stages the
// local bytes under the locked name with a warning; no such build can go
// live, because the deploy's staging check computes every hash again from
// the staged bytes. A clip the record does not name is left out, since no
// page can link it (src/lib/media.mjs refuses to).
//
// Figures, posters and fiches keep a stable path, with no hash: a hundred of
// these references are hand-written <img> tags inside markdown, which a
// rehype pass rewrites at build time, and they are served by Static Assets,
// which answers every file with the same max-age either way.
//
// Runs as a prebuild step. Output is generated, gitignored, and refreshed only
// when a source file actually changes so repeat builds stay fast.
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  rmSync,
  statSync,
} from 'node:fs';
import { basename, dirname, extname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { blobId, clipName } from '../src/lib/clip-name.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = join(here, '..', '..');
const target = join(here, '..', 'public', 'media');

/**
 * The repository .env, from a linked worktree as well, as scripts/repo_env.py
 * finds it.
 *
 * .env is untracked, so it exists only beside the main checkout. In a linked
 * worktree, .git is a file pointing at the common git dir (absolute, or
 * relative to the worktree), and the directory holding that git dir is the
 * main checkout, whose .env is the one meant.
 */
function dotEnvFile() {
  const local = join(repoRoot, '.env');
  if (existsSync(local)) return local;
  const pointerFile = join(repoRoot, '.git');
  if (!existsSync(pointerFile) || !statSync(pointerFile).isFile()) return local;
  const pointer = readFileSync(pointerFile, 'utf8').trim();
  if (!pointer.startsWith('gitdir:')) return local;
  const common = resolve(repoRoot, pointer.slice('gitdir:'.length).trim());
  for (let dir = dirname(common); dir !== dirname(dir); dir = dirname(dir)) {
    if (basename(dir) === '.git') return join(dirname(dir), '.env');
  }
  return local;
}

/**
 * The value of KEY in the repository .env, dotenv-style, or undefined.
 *
 * The same file and the same precedence as scripts/repo_env.py: a real
 * environment variable wins, the file fills in what is unset, quotes come off.
 */
function fromDotEnv(key) {
  const file = dotEnvFile();
  if (!existsSync(file)) return undefined;
  for (const raw of readFileSync(file, 'utf8').split('\n')) {
    const line = raw.trim();
    if (!line || line.startsWith('#') || !line.includes('=')) continue;
    const [name, ...rest] = line.split('=');
    if (name.trim() === key) return rest.join('=').trim().replace(/^['"]|['"]$/g, '');
  }
  return undefined;
}

/** The clips directory, resolved as scripts/assets_dir.py resolves it. */
function clipsDir() {
  const configured = process.env.PHONOMETRY_ASSETS_DIR || fromDotEnv('PHONOMETRY_ASSETS_DIR');
  return configured ? resolve(configured) : join(repoRoot, '..', 'phonometry-assets', 'images');
}

const clips = clipsDir();
if (!existsSync(clips)) {
  throw new Error(
    `[stage-media] the clips directory ${clips} does not exist. Run \`make assets\` in the ` +
      'repository root to clone jmrplens/phonometry-assets beside it, or set ' +
      'PHONOMETRY_ASSETS_DIR (environment or .env) to the images/ directory of a checkout.',
  );
}

/** The committed record of the clips' hashes, by file name. */
const clipHashes = JSON.parse(readFileSync(join(here, '..', 'src', 'data', 'clip-names.json'), 'utf8')).clips;

/** Set to 1 to preview clips rendered with --no-publish under their locked names. */
const unpublished = process.env.PHONOMETRY_UNPUBLISHED_CLIPS === '1';

const clipProblems = [];
const unpublishedClips = [];
const unnamedClips = [];

/**
 * Where a clip is staged, or undefined to leave it out.
 *
 * @param {string} name The clip's file name in the checkout.
 * @param {string} src Its path.
 * @returns {{name: string, blob: string, copy: boolean} | undefined} The name
 *   it is staged under, the blob id of its bytes, and whether to copy them: a
 *   clip refused is not, so a build stopped here leaves nothing of it staged.
 */
function stagedClip(name, src) {
  const hash = Object.hasOwn(clipHashes, name) ? clipHashes[name] : undefined;
  if (!hash) {
    unnamedClips.push(name);
    return undefined;
  }
  const blob = blobId(readFileSync(src));
  let copy = true;
  if (!blob.startsWith(hash)) {
    if (unpublished) unpublishedClips.push(name);
    else {
      clipProblems.push(`${name}: its bytes hash to ${blob.slice(0, hash.length)}, src/data/clip-names.json records ${hash}`);
      copy = false;
    }
  }
  return { name: clipName(name.slice(0, -'.webm'.length), hash), blob, copy };
}

/** Source directories, and the extensions taken from each. */
const SOURCES = [
  { dir: join(repoRoot, '.github', 'images'), exts: new Set(['.svg', '.webp']) },
  { dir: clips, exts: new Set(['.webp', '.webm']), clips: true },
  // The example fiches: the WebP preview each page shows, and the PDF it links
  // to. Together they are under 6 MB, which is worth paying to leave nothing
  // pointing off-origin.
  { dir: join(repoRoot, '.github', 'reports'), exts: new Set(['.webp', '.pdf']) },
];

mkdirSync(target, { recursive: true });

const staged = new Set();
const totals = new Map();
let copied = 0;
let skipped = 0;

for (const { dir, exts, clips: isClips } of SOURCES) {
  if (!existsSync(dir)) {
    console.warn(`[stage-media] ${dir} not found, skipping`);
    continue;
  }
  for (const name of readdirSync(dir)) {
    const ext = extname(name).toLowerCase();
    if (!exts.has(ext)) continue;

    const src = join(dir, name);
    const clip = isClips && ext === '.webm' ? stagedClip(name, src) : undefined;
    if (isClips && ext === '.webm' && !clip) continue;
    const servedName = clip?.name ?? name;
    const dest = join(target, servedName);
    if (staged.has(servedName)) {
      throw new Error(
        `[stage-media] two source files are both named "${servedName}"; the staged tree is flat, so the names have to be unique`,
      );
    }
    staged.add(servedName);

    const from = statSync(src);
    totals.set(ext, (totals.get(ext) ?? 0) + from.size);

    // Copy only when the destination is missing or out of date: this runs on
    // every build and the tree is around a thousand files. A clip is compared
    // by its bytes, since its name stays when the bytes change (a preview of
    // an unpublished render, then the published clip again).
    if (clip && !clip.copy) continue;
    if (existsSync(dest)) {
      const to = statSync(dest);
      const same = clip ? to.size === from.size && blobId(readFileSync(dest)) === clip.blob : to.size === from.size && to.mtimeMs >= from.mtimeMs;
      if (same) {
        skipped += 1;
        continue;
      }
    }
    copyFileSync(src, dest);
    copied += 1;
  }
}

const missingClips = Object.keys(clipHashes).filter((name) => !existsSync(join(clips, name)));
for (const name of missingClips) clipProblems.push(`${name}: named by src/data/clip-names.json, missing from ${clips}`);
if (clipProblems.length > 0) {
  throw new Error(
    `[stage-media] ${clipProblems.length} clip(s) are not the ones src/data/clip-names.json records:\n  ` +
      clipProblems.join('\n  ') +
      `\nCheck the clips out at the locked commit (git -C ${dirname(clips)} fetch origin $(cat assets.lock) && ` +
      `git -C ${dirname(clips)} checkout FETCH_HEAD), run \`make clip-names\` if assets.lock changed, or set ` +
      'PHONOMETRY_UNPUBLISHED_CLIPS=1 to preview a render that was not published.',
  );
}
if (unpublishedClips.length > 0) {
  console.warn(
    `[stage-media] PHONOMETRY_UNPUBLISHED_CLIPS: ${unpublishedClips.length} clip(s) staged with bytes that are not the ` +
      `published ones (${unpublishedClips.slice(0, 4).join(', ')}${unpublishedClips.length > 4 ? ', ...' : ''}); ` +
      'this build is for looking at and cannot be deployed',
  );
}
if (unnamedClips.length > 0) {
  console.log(
    `[stage-media] ${unnamedClips.length} clip(s) of the checkout are not in src/data/clip-names.json and were left out ` +
      `(${unnamedClips.slice(0, 4).join(', ')}${unnamedClips.length > 4 ? ', ...' : ''})`,
  );
}

// Drop anything a previous run staged that no longer has a source, so a
// renamed or deleted figure, or a clip's earlier name, does not linger in
// the published assets.
let removed = 0;
for (const name of readdirSync(target)) {
  if (!staged.has(name)) {
    rmSync(join(target, name), { recursive: true, force: true });
    removed += 1;
  }
}

const megabytes = (n) => (n / 1024 / 1024).toFixed(1);
const breakdown = [...totals.entries()]
  .sort((a, b) => b[1] - a[1])
  .map(([ext, size]) => `${ext.slice(1)} ${megabytes(size)} MB`)
  .join(', ');
const total = [...totals.values()].reduce((a, b) => a + b, 0);

console.log(
  `[stage-media] ${staged.size} files, ${megabytes(total)} MB (${breakdown})` +
    ` | ${copied} copied, ${skipped} unchanged, ${removed} removed`,
);
