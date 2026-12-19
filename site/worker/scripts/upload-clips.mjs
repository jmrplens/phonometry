// Uploads every clip a deploy staged that the clip host lacks.
//
// The zone rule clips-to-range-host sends every `/media/*.webm` request to the
// clip host, the R2 bucket phonometry-media (README, "Where the clips are
// served from"). Each clip is staged under a content-addressed name,
// `<stem>.<16 hex>.webm` (site/src/lib/clip-name.mjs), so a key names one
// content for good: this writes the keys the bucket lacks, from the bytes the
// deploy staged, and never overwrites one. A render pushed to
// jmrplens/phonometry-assets for a pull request that has not merged writes
// nothing here, and cannot change what the live site plays.
//
// It runs in three passes. Every name is first held to the content-addressed
// form, with no request made. Every key is then read (a signed HeadObject, 8
// at a time, never the public domain, whose answers the edge caches): a key
// there with another size or another MD5 ETag than the staged bytes stops the
// run before anything is written. The missing keys are last PUT with
// `If-None-Match: *`, and each is read back; a 412 means another run wrote
// the key meanwhile, and that key is read back the same way.
//
// Usage:
//   node site/worker/scripts/upload-clips.mjs --stage <staged site> [--check]
//
// --stage is the folder that holds media/. --check reads and writes nothing.
// The credentials are CF_PHONOMETRY_CLIPS_KEY_ID and CF_PHONOMETRY_CLIPS_SECRET
// (lib/clip-store.mjs), never printed; a line names a key, a status and an S3
// error code, never a response body or header. Exit 0 when every clip is
// there with its bytes, 1 otherwise (with --check, a clip missing too), 2 on
// a usage error.
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

import { clipParts } from '../../src/lib/clip-name.mjs';
import { clipStore, credentialsFrom, md5 } from '../lib/clip-store.mjs';

/** How many keys are read or written at once. */
const PARALLEL = 8;

/**
 * The clips a staged site holds, by name.
 *
 * @param {string} site The folder that holds media/.
 * @returns {{name: string, path: string}[]} Sorted by name.
 */
export function stagedClipFiles(site) {
	const media = join(site, 'media');
	return readdirSync(media)
		.filter((name) => name.endsWith('.webm'))
		.sort()
		.map((name) => ({ name, path: join(media, name) }));
}

/** Runs `work` over `items`, `PARALLEL` at a time, in order of the batches. */
async function inBatches(items, work) {
	const results = [];
	for (let start = 0; start < items.length; start += PARALLEL) {
		results.push(...(await Promise.all(items.slice(start, start + PARALLEL).map(work))));
	}
	return results;
}

/** What is wrong with a key the bucket holds for these bytes, or undefined. */
function mismatch(name, held, bytes) {
	if (held.size !== bytes.length) return `${name}: ${held.size} bytes at the clip host, ${bytes.length} staged; a key is never overwritten`;
	const sum = md5(bytes);
	if (held.etag !== sum) return `${name}: ETag ${held.etag} at the clip host, MD5 ${sum} staged; a key is never overwritten`;
	return undefined;
}

/**
 * Uploads the clips the store lacks.
 *
 * @param {object} options
 * @param {{name: string, path: string}[]} options.clips The staged clips.
 * @param {ReturnType<typeof clipStore>} options.store
 * @param {boolean} [options.check] Read only.
 * @param {(bytes: string) => Uint8Array} [options.read] Reads a clip's bytes.
 * @param {(line: string) => void} [options.log]
 * @returns {Promise<{problems: string[], uploaded: string[], present: string[], missing: string[]}>}
 */
export async function uploadClips({ clips, store, check = false, read = (path) => readFileSync(path), log = console.log }) {
	const report = { problems: [], uploaded: [], present: [], missing: [] };
	if (clips.length === 0) {
		report.problems.push('the build staged no clip (.webm under media/)');
		return report;
	}
	for (const { name } of clips) {
		if (!clipParts(name)) report.problems.push(`${name} is not named <stem>.<16 hex>.webm: only content-addressed keys are written`);
	}
	if (report.problems.length > 0) return report;

	const heads = await inBatches(clips, async (clip) => {
		try {
			return { clip, held: await store.headClip(clip.name) };
		} catch (error) {
			report.problems.push(`${clip.name}: ${error.message}`);
			return { clip, held: undefined };
		}
	});
	for (const { clip, held } of heads) {
		if (held === null) report.missing.push(clip.name);
		else if (held) {
			const wrong = mismatch(clip.name, held, read(clip.path));
			if (wrong) report.problems.push(wrong);
			else report.present.push(clip.name);
		}
	}
	if (report.problems.length > 0 || check) return report;

	const missing = heads.filter(({ held }) => held === null).map(({ clip }) => clip);
	await inBatches(missing, async (clip) => {
		const bytes = read(clip.path);
		try {
			const outcome = await store.putClip(clip.name, bytes, clipParts(clip.name).stem);
			const held = await store.headClip(clip.name);
			if (!held) {
				report.problems.push(`${clip.name}: written, but not found when read back`);
				return;
			}
			const wrong = mismatch(clip.name, held, bytes);
			if (wrong) {
				report.problems.push(outcome === 'present' ? `${wrong} (written by another run meanwhile)` : wrong);
				return;
			}
			if (outcome === 'uploaded') {
				report.uploaded.push(clip.name);
				log(`uploaded ${clip.name}`);
			} else {
				report.present.push(clip.name);
				log(`${clip.name} was written by another run meanwhile, with the same bytes`);
			}
		} catch (error) {
			report.problems.push(`${clip.name}: ${error.message}`);
		}
	});
	report.missing = [];
	return report;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
	let args;
	try {
		args = parseArgs({ args: process.argv.slice(2), options: { stage: { type: 'string' }, check: { type: 'boolean', default: false } } }).values;
	} catch (error) {
		console.log(error.message);
		process.exit(2);
	}
	if (!args.stage) {
		console.log('usage: upload-clips.mjs --stage <staged site> [--check]');
		process.exit(2);
	}
	let credentials;
	try {
		credentials = credentialsFrom(process.env);
	} catch (error) {
		console.log(`::error::${error.message}`);
		process.exit(2);
	}
	const clips = stagedClipFiles(args.stage);
	const report = await uploadClips({ clips, store: clipStore({ credentials }), check: args.check });
	for (const problem of report.problems.sort()) console.log(`::error::${problem}`);
	const there = `${report.present.length} already there of ${clips.length}`;
	if (args.check) console.log(`${report.missing.length} missing, ${there}`);
	else console.log(`${report.uploaded.length} uploaded, ${there}`);
	// A check passes only when every clip is there with its bytes, as an upload leaves it.
	process.exit(report.problems.length === 0 && (!args.check || report.missing.length === 0) ? 0 : 1);
}
