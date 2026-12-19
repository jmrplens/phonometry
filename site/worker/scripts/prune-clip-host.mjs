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
//     included, read along main's first parents after a fetch of main (a
//     shallow clone is refused), with `git ls-tree` on a checkout of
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
// nothing. --apply refuses while a run of docs.yml or site-deploy.yml on main
// is queued or in progress, since a deploy that finds a key there uploads
// nothing and links it; after an --apply, dispatch Site deploy with the latest
// successful docs.yml run of main, whose upload puts back any key a deploy
// linked meanwhile. The credentials are those of lib/clip-store.mjs. Exit 0,
// 1 on a failure, 2 on a usage error.
import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

import { clipName, isClipName } from '../../src/lib/clip-name.mjs';
import { clipStore, credentialsFrom } from '../lib/clip-store.mjs';

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
const DAY_MS = 86400000;

const git = (dir, ...args) => execFileSync('git', ['-C', dir, ...args], { encoding: 'utf8', maxBuffer: 64 << 20 }).trim();

/** The GitHub CLI, its output as text. */
const gh = (args) => execFileSync('gh', args, { encoding: 'utf8', maxBuffer: 64 << 20 });

/** The workflows whose runs on main deploy the site: docs.yml calls site-deploy.yml, which also runs by hand. */
export const DEPLOY_WORKFLOWS = Object.freeze(['docs.yml', 'site-deploy.yml']);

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
 * Brings origin/main of this repository up to date, since the locks are read
 * from it: a clone that was not fetched would keep only the keys of the lock
 * it last saw. A shallow clone is refused, as its history stops before the
 * window.
 *
 * @param {string} repo This repository.
 */
export function fetchMain(repo) {
	if (git(repo, 'rev-parse', '--is-shallow-repository') === 'true') throw new Error(`${repo} is a shallow clone: main's locks of the window are not all in it`);
	git(repo, 'fetch', '-q', 'origin', '+refs/heads/main:refs/remotes/origin/main');
}

/**
 * The assets commits main's lock named in the window, the one it held when
 * the window opened included. Read along the first parents, which are the
 * commits main itself held: a merge brings a lock that a commit dated before
 * the window wrote on its branch.
 *
 * @param {string} repo This repository.
 * @param {Date} since
 * @param {string} [ref]
 * @returns {string[]}
 */
export function mainLocks(repo, since, ref = 'origin/main') {
	const commits = git(repo, 'log', '--first-parent', `--since=${since.toISOString()}`, '--format=%H', ref, '--', 'assets.lock').split('\n').filter(Boolean);
	const before = git(repo, 'rev-list', '--first-parent', '-1', `--before=${since.toISOString()}`, ref);
	if (before) commits.push(before);
	return [...new Set(commits.map((commit) => git(repo, 'show', `${commit}:assets.lock`)))];
}

/**
 * The locks of the open pull requests, through gh. Every page of them is
 * read: `gh pr list --limit` stops at its limit and says nothing.
 *
 * @param {(args: string[]) => string} [run] The GitHub CLI.
 * @returns {string[]}
 */
export function openPullLocks(run = gh) {
	const heads = run(['api', '--paginate', 'repos/jmrplens/phonometry/pulls?state=open&per_page=100', '--jq', '.[].head.sha']).split('\n').filter(Boolean);
	return [...new Set(heads.map((sha) => Buffer.from(run(['api', `repos/jmrplens/phonometry/contents/assets.lock?ref=${sha}`, '--jq', '.content']), 'base64').toString('utf8').trim()))];
}

/**
 * The runs on main that deploy, or will, while the prune runs: such a deploy
 * finds a key it links still there, uploads nothing, and goes live linking a
 * key --apply may delete.
 *
 * @param {(args: string[]) => string} [run] The GitHub CLI.
 * @returns {string[]} One line per workflow and status with a run, empty when none.
 */
export function deploysUnderway(run = gh) {
	return DEPLOY_WORKFLOWS.flatMap((workflow) =>
		['queued', 'in_progress'].flatMap((status) => {
			const count = Number(run(['run', 'list', '--repo', 'jmrplens/phonometry', '--workflow', workflow, '--branch', 'main', '--status', status, '--json', 'databaseId', '--jq', 'length']).trim());
			if (!Number.isInteger(count)) throw new Error(`gh run list gave no count for ${workflow} ${status}`);
			return count === 0 ? [] : [`${count} ${status} run(s) of ${workflow} on main`];
		}),
	);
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
		fetchMain(REPO);
		if (args.apply) {
			const underway = deploysUnderway();
			if (underway.length > 0) throw new Error(`a deploy may link a key this would delete: ${underway.join(', ')}; run again once it ends`);
		}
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
		if (args.apply && doomed.length > 0) console.log('now dispatch Site deploy with the latest successful docs.yml run of main: its upload puts back any key a deploy linked meanwhile');
	} catch (error) {
		console.log(`::error::${error.message}`);
		process.exit(1);
	}
}
