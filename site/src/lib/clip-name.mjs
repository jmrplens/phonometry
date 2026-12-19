/**
 * The content-addressed name a clip is served under: `<stem>.<hash>.webm`.
 *
 * The hash is the first 16 hex digits of the clip's git blob id, the one
 * `git hash-object` gives and `git ls-tree` lists, so the name follows from
 * the bytes alone. scripts/clip_names.py records it for every clip at the
 * commit assets.lock pins (src/data/clip-names.json); stage-media.mjs stages
 * each clip under it and refuses bytes that do not give it; the staging check
 * of a deploy computes it again from what it stages; and the deploy uploads
 * each name the clip host lacks and never writes one twice.
 *
 * node:crypto only, so the Worker's staging can load it with nothing installed.
 */
import { createHash } from 'node:crypto';

/** How many hex digits of the blob id a name carries. */
export const HASH_DIGITS = 16;

/** A clip's name as staged and uploaded: the stem, a dot, 16 hex digits, `.webm`. */
const CLIP_NAME = /^([A-Za-z0-9_-]+)\.([0-9a-f]{16})\.webm$/;

/**
 * The git blob id of some bytes: SHA-1 over `blob <size>\0` and the bytes.
 *
 * @param {Uint8Array} bytes
 * @returns {string} 40 hex digits.
 */
export function blobId(bytes) {
  return createHash('sha1').update(`blob ${bytes.length}\0`).update(bytes).digest('hex');
}

/**
 * The name a clip is served under.
 *
 * @param {string} stem The clip's name without `.webm` (`anim_x_es_dark`).
 * @param {string} hash Its hash, 16 hex digits.
 * @returns {string}
 * @throws {Error} When the stem or the hash could not make a name of the form.
 */
export function clipName(stem, hash) {
  const name = `${stem}.${hash}.webm`;
  if (!CLIP_NAME.test(name)) throw new Error(`"${stem}" and "${hash}" make no clip name (<stem>.<16 hex>.webm)`);
  return name;
}

/** True when `name` is a content-addressed clip name. */
export function isClipName(name) {
  return CLIP_NAME.test(name);
}

/**
 * The parts of a content-addressed clip name.
 *
 * @param {string} name
 * @returns {{stem: string, hash: string} | undefined} Undefined for any other name.
 */
export function clipParts(name) {
  const match = CLIP_NAME.exec(name);
  return match ? { stem: match[1], hash: match[2] } : undefined;
}

/** The hash a content-addressed name carries, or undefined. */
export function hashOf(name) {
  return clipParts(name)?.hash;
}
