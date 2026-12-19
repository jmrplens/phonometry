// Checks that every clip a deploy staged answers at the clip host.
//
// The zone rule clips-to-range-host sends every `/media/*.webm` request to
// `clipBase` (src/data/site-targets.json), because Static Assets answers a
// byte range with the whole file and browsers then cannot seek. The clip host
// is filled by the upload step just before this one (scripts/upload-clips.mjs),
// which writes every staged clip the bucket lacks under its content-addressed
// name and reads each key back through the S3 API. This asks the public
// address the pages are sent to for the first byte of each staged clip and
// holds the answer to a 206 whose Content-Range names the staged size, so a
// clip the bucket holds and the address does not serve still stops the
// deploy.
//
// The one way the two can disagree is the edge: media.phonometry.dev keeps a
// 404 for max-age 14400 (four hours), so a clip's address requested before
// its deploy uploaded it keeps answering 404 after. With --after-upload, a
// 404 or another size says so; the README asks that no clip's address be
// requested before its deploy.
//
// Usage:
//   node site/worker/scripts/check-clip-host.mjs --stage <staged site> --clip-base <url ending in /> [--after-upload]
//
// --stage is the directory the pages are staged in under the base path (the
// folder that holds media/). Exit 0 when every clip answers, 1 otherwise, 2
// on a usage error.
import { readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

/** How many clips are asked for at once. */
const PARALLEL = 8;

/** What a 404 or another size means once the upload step has read every key back. */
export const CACHED_ANSWER =
	'the upload step found this key in the bucket with the staged bytes, so this is an earlier answer the edge cached (it keeps a 404 for max-age 14400): purge the address or wait, and never request a clip before its deploy';

/**
 * The clips a staged site holds: the `.webm` files of its `media/`, by name.
 *
 * @param {string} site The staged site, the folder that holds media/.
 * @returns {{name: string, size: number}[]} Sorted by name.
 */
export function stagedClips(site) {
	const media = join(site, 'media');
	return readdirSync(media)
		.filter((name) => name.endsWith('.webm'))
		.sort()
		.map((name) => ({ name, size: statSync(join(media, name)).size }));
}

/**
 * What is wrong with the clip host for these clips, one line each.
 *
 * @param {{name: string, size: number}[]} clips The staged clips.
 * @param {string} clipBase Where a clip is redirected to, its name appended.
 * @param {typeof fetch} [fetchImpl]
 * @param {{afterUpload?: boolean}} [options] Whether the upload step read every key back.
 * @returns {Promise<string[]>} Empty when every clip answers a 206 with its staged size.
 */
export async function clipHostProblems(clips, clipBase, fetchImpl = fetch, { afterUpload = false } = {}) {
	if (clips.length === 0) return ['the build staged no clip (.webm under media/)'];
	const problems = [];
	const cached = afterUpload ? `: ${CACHED_ANSWER}` : '';
	const check = async ({ name, size }) => {
		try {
			const response = await fetchImpl(`${clipBase}${name}`, { headers: { Range: 'bytes=0-0' }, redirect: 'manual' });
			await response.body?.cancel();
			if (response.status !== 206) {
				problems.push(`${name}: the clip host answered ${response.status}${response.status === 200 ? ', not 206' : ''}${response.status === 404 ? cached : ''}`);
				return;
			}
			const total = /\/(\d+)$/.exec(response.headers.get('content-range') ?? '')?.[1];
			if (Number(total) !== size) problems.push(`${name}: ${total ?? 'no'} bytes at the clip host, ${size} staged${total === undefined ? '' : cached}`);
		} catch (error) {
			problems.push(`${name}: ${error.message}`);
		}
	};
	for (let start = 0; start < clips.length; start += PARALLEL) {
		await Promise.all(clips.slice(start, start + PARALLEL).map(check));
	}
	return problems.sort();
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
	let args;
	try {
		args = parseArgs({ args: process.argv.slice(2), options: { stage: { type: 'string' }, 'clip-base': { type: 'string' }, 'after-upload': { type: 'boolean', default: false } } }).values;
	} catch (error) {
		console.log(error.message);
		process.exit(2);
	}
	if (!args.stage || !args['clip-base']?.endsWith('/')) {
		console.log('usage: check-clip-host.mjs --stage <staged site> --clip-base <url ending in /> [--after-upload]');
		process.exit(2);
	}
	const clips = stagedClips(args.stage);
	const problems = await clipHostProblems(clips, args['clip-base'], fetch, { afterUpload: args['after-upload'] });
	for (const problem of problems) console.log(`::error::${problem}`);
	console.log(`${clips.length - problems.length} of ${clips.length} clips answer at ${args['clip-base']} with their staged size`);
	process.exit(problems.length === 0 ? 0 : 1);
}
