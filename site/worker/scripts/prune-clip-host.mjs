// Deletes the clip host's keys no deploy can link any more. Run by hand.
//
// Every deploy uploads the clips its build stages under content-addressed
// keys (scripts/upload-clips.mjs) and never deletes one, so a clip
// re-rendered leaves its earlier key behind. That key is still what a Worker
// version deployed before the render links, and `wrangler rollback` can put
// such a version back, so nothing is deleted on a deploy. This lists the
// bucket and keeps:
//
//   - every key named by an assets.lock that main of this repository carried
//     in the last --days (180) days, the lock main held when the window opened
//     included, read with `git ls-tree` on a checkout of
//     jmrplens/phonometry-assets (a blobless fetch of the commits is enough,
//     and is made here when one is missing);
//   - every key named by the lock of an open pull request (gh api);
//   - every key written in the last --days days;
//   - every key that is not content-addressed (the flat names the clips had
//     before), until --flat-until, a date, and for good without it.
//
// The window covers far more Worker versions than `wrangler rollback` can
// reach, since each deploy adds two.
//
// Usage:
//   node site/worker/scripts/prune-clip-host.mjs --assets <phonometry-assets checkout> [--days 180] [--flat-until YYYY-MM-DD] [--no-open-prs] [--apply]
//
// A dry run unless --apply: it prints what it would delete and deletes
// nothing. The credentials are those of lib/clip-store.mjs. Exit 0, 1 on a
// failure, 2 on a usage error.
import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

import { clipName, isClipName } from '../../src/lib/clip-name.mjs';
import { clipStore, credentialsFrom } from '../lib/clip-store.mjs';

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
const DAY_MS = 86400000;

const git = (dir, ...args) => execFileSync('git', ['-C', dir, ...args], { encoding: 'utf8', maxBuffer: 64 << 20 }).trim();

/**
 * The content-addressed keys of the clips at one assets commit.
 *
 * @param {string} assets A checkout of jmrplens/phonometry-assets.
 * @param {string} commit
 * @returns {string[]}
 */
export function keysAt(assets, commit) {
	try {
		git(assets, 'cat-file', '-e', `${commit}^{tree}`);
	} catch {
		git(assets, 'fetch', '-q', '--filter=blob:none', 'origin', commit);
	}
	return git(assets, 'ls-tree', commit, '--', 'images/')
		.split('\n')
		.filter(Boolean)
		.map((line) => line.split('\t'))
		.map(([meta, path]) => ({ blob: meta.split(' ')[2], name: path.slice('images/'.length) }))
		.filter(({ name }) => name.endsWith('.webm') && !name.includes('/'))
		.map(({ blob, name }) => clipName(name.slice(0, -'.webm'.length), blob.slice(0, 16)));
}

/**
 * The assets commits main's lock named in the window, the one it held when the window opened first.
 *
 * @param {string} repo This repository.
 * @param {Date} since
 * @param {string} [ref]
 * @returns {string[]}
 */
export function mainLocks(repo, since, ref = 'origin/main') {
	const commits = git(repo, 'log', `--since=${since.toISOString()}`, '--format=%H', ref, '--', 'assets.lock').split('\n').filter(Boolean);
	const before = git(repo, 'rev-list', '-1', `--before=${since.toISOString()}`, ref);
	if (before) commits.push(before);
	return [...new Set(commits.map((commit) => git(repo, 'show', `${commit}:assets.lock`)))];
}

/** The locks of the open pull requests, through gh. */
export function openPullLocks() {
	const heads = JSON.parse(execFileSync('gh', ['pr', 'list', '--repo', 'jmrplens/phonometry', '--state', 'open', '--limit', '500', '--json', 'headRefOid'], { encoding: 'utf8' }));
	return [
		...new Set(
			heads.map(({ headRefOid }) =>
				Buffer.from(execFileSync('gh', ['api', `repos/jmrplens/phonometry/contents/assets.lock?ref=${headRefOid}`, '--jq', '.content'], { encoding: 'utf8' }), 'base64').toString('utf8').trim(),
			),
		),
	];
}

/**
 * Which keys go.
 *
 * @param {{key: string, lastModified: Date}[]} listed The bucket.
 * @param {Set<string>} kept The keys a lock in the window names.
 * @param {{now: Date, days: number, flatUntil?: Date}} options
 * @returns {string[]} The keys to delete, sorted.
 */
export function prunable(listed, kept, { now, days, flatUntil }) {
	const since = now.getTime() - days * DAY_MS;
	return listed
		.filter(({ key, lastModified }) => {
			if (kept.has(key) || lastModified.getTime() >= since) return false;
			if (!isClipName(key)) return flatUntil !== undefined && now >= flatUntil;
			return true;
		})
		.map(({ key }) => key)
		.sort();
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
	let args;
	try {
		args = parseArgs({
			args: process.argv.slice(2),
			options: {
				assets: { type: 'string' },
				days: { type: 'string', default: '180' },
				'flat-until': { type: 'string' },
				'no-open-prs': { type: 'boolean', default: false },
				apply: { type: 'boolean', default: false },
			},
		}).values;
	} catch (error) {
		console.log(error.message);
		process.exit(2);
	}
	const days = Number(args.days);
	const flatUntil = args['flat-until'] ? new Date(`${args['flat-until']}T00:00:00Z`) : undefined;
	if (!args.assets || !Number.isInteger(days) || days < 30 || (flatUntil && Number.isNaN(flatUntil.getTime()))) {
		console.log('usage: prune-clip-host.mjs --assets <phonometry-assets checkout> [--days N, 30 or more] [--flat-until YYYY-MM-DD] [--no-open-prs] [--apply]');
		process.exit(2);
	}
	try {
		const now = new Date();
		const locks = mainLocks(REPO, new Date(now.getTime() - days * DAY_MS));
		if (!args['no-open-prs']) locks.push(...openPullLocks());
		const kept = new Set([...new Set(locks)].flatMap((commit) => keysAt(args.assets, commit)));
		const store = clipStore({ credentials: credentialsFrom(process.env) });
		const listed = await store.listClips();
		const doomed = prunable(listed, kept, { now, days, flatUntil });
		console.log(`${listed.length} keys, ${new Set(locks).size} locks naming ${kept.size} keys; ${doomed.length} to delete`);
		for (const key of doomed) {
			if (args.apply) await store.deleteClip(key);
			console.log(`${args.apply ? 'deleted' : 'would delete'} ${key}`);
		}
		if (!args.apply && doomed.length > 0) console.log('a dry run: nothing was deleted; --apply deletes these');
	} catch (error) {
		console.log(`::error::${error.message}`);
		process.exit(1);
	}
}
