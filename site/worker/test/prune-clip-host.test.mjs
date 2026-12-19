// What the prune by hand (scripts/prune-clip-host.mjs) deletes of the clip
// host: only a content-addressed key no lock in the window names and nobody
// wrote in the window; a flat key only once --flat-until has passed.
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

import { blobId, clipName } from '../../src/lib/clip-name.mjs';
import { DEPLOY_WORKFLOWS, LIVE_CLIP_KEYS, MIN_DAYS, deploysUnderway, fetchMain, keysAt, liveKeys, mainLocks, openPullLocks, prunable } from '../scripts/prune-clip-host.mjs';

const SCRIPT = fileURLToPath(new URL('../scripts/prune-clip-host.mjs', import.meta.url));

const now = new Date('2026-12-19T00:00:00Z');
const old = new Date('2026-01-01T00:00:00Z');
const recent = new Date('2026-12-01T00:00:00Z');

test('a key a lock names, or written in the window, stays; an old one no lock names goes', () => {
	const listed = [
		{ key: 'anim_a.0000000000000001.webm', lastModified: old },
		{ key: 'anim_a.0000000000000002.webm', lastModified: old },
		{ key: 'anim_a.0000000000000003.webm', lastModified: recent },
		{ key: 'anim_a.webm', lastModified: old },
	];
	const kept = new Set(['anim_a.0000000000000001.webm']);
	assert.deepEqual(prunable(listed, kept, { now, days: 180 }), ['anim_a.0000000000000002.webm']);
	assert.deepEqual(prunable(listed, kept, { now, days: 180, flatUntil: new Date('2027-03-01T00:00:00Z') }), ['anim_a.0000000000000002.webm'], 'flat keys stay until the date');
	assert.deepEqual(prunable(listed, kept, { now, days: 180, flatUntil: new Date('2026-12-01T00:00:00Z') }), ['anim_a.0000000000000002.webm', 'anim_a.webm']);
});

test('the keys of an assets commit are the WebM directly under images/, named by their blob ids', () => {
	const repo = mkdtempSync(join(tmpdir(), 'phdev-prune-'));
	try {
		const git = (...args) => execFileSync('git', ['-C', repo, ...args], { encoding: 'utf8' }).trim();
		git('init', '-q');
		mkdirSync(join(repo, 'images', 'old'), { recursive: true });
		writeFileSync(join(repo, 'images', 'anim_a.webm'), 'one');
		writeFileSync(join(repo, 'images', 'anim_a_poster.webp'), 'p');
		writeFileSync(join(repo, 'images', 'old', 'anim_b.webm'), 'two');
		git('add', '-A');
		git('-c', 'user.name=t', '-c', 'user.email=t@example.invalid', 'commit', '-q', '-m', 'seed');
		assert.deepEqual(keysAt(repo, git('rev-parse', 'HEAD')), [clipName('anim_a', blobId(Buffer.from('one')).slice(0, 16))]);
	} finally {
		rmSync(repo, { recursive: true, force: true });
	}
});

/** A repository in a temporary directory, and git run in it at a given date. */
function repository(made) {
	const dir = mkdtempSync(join(tmpdir(), 'phdev-prune-locks-'));
	made.push(dir);
	const git = (date, ...args) =>
		execFileSync('git', ['-C', dir, '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', ...args], {
			encoding: 'utf8',
			env: { ...process.env, GIT_AUTHOR_DATE: date, GIT_COMMITTER_DATE: date },
		}).trim();
	const lock = (date, value, message) => {
		writeFileSync(join(dir, 'assets.lock'), `${value}\n`);
		git(date, 'add', 'assets.lock');
		git(date, 'commit', '-q', '-m', message);
	};
	return { dir, git, lock };
}

test('a lock a merge brought to main in the window is kept, though its branch wrote it before', () => {
	const made = [];
	try {
		const { dir, git, lock } = repository(made);
		git('2026-01-01T00:00:00Z', 'init', '-q', '-b', 'main');
		lock('2026-01-01T00:00:00Z', 'A', 'lock A');
		git('2026-05-01T00:00:00Z', 'switch', '-q', '-c', 'side');
		lock('2026-05-01T00:00:00Z', 'B', 'lock B');
		git('2026-05-15T00:00:00Z', 'switch', '-q', 'main');
		writeFileSync(join(dir, 'other'), 'x');
		git('2026-05-15T00:00:00Z', 'add', 'other');
		git('2026-05-15T00:00:00Z', 'commit', '-q', '-m', 'unrelated');
		git('2026-08-01T00:00:00Z', 'merge', '-q', '--no-ff', '-m', 'merge side', 'side');
		assert.deepEqual(mainLocks(dir, new Date('2026-06-01T00:00:00Z'), 'main'), ['B', 'A']);
	} finally {
		for (const dir of made) rmSync(dir, { recursive: true, force: true });
	}
});

test('a lock that landed in the window is kept though a commit after it carries an older date', () => {
	// --since walks main back and stops at the first commit dated before the
	// window: C, dated in May, hid B, which landed in July, and A, which main
	// held until B landed.
	const made = [];
	try {
		const { dir, git, lock } = repository(made);
		git('2026-01-15T00:00:00Z', 'init', '-q', '-b', 'main');
		lock('2026-01-15T00:00:00Z', 'A', 'lock A');
		lock('2026-07-15T00:00:00Z', 'B', 'lock B');
		lock('2026-05-15T00:00:00Z', 'C', 'lock C, its date skewed');
		lock('2026-12-15T00:00:00Z', 'D', 'lock D');
		assert.deepEqual(mainLocks(dir, new Date('2026-06-01T00:00:00Z'), 'main'), ['D', 'C', 'B', 'A']);
	} finally {
		for (const dir of made) rmSync(dir, { recursive: true, force: true });
	}
});

test('a window that opens before main held a lock reads the locks in it, and no commit without one', () => {
	const made = [];
	try {
		const { dir, git, lock } = repository(made);
		git('2026-01-01T00:00:00Z', 'init', '-q', '-b', 'main');
		writeFileSync(join(dir, 'other'), 'x');
		git('2026-01-01T00:00:00Z', 'add', 'other');
		git('2026-01-01T00:00:00Z', 'commit', '-q', '-m', 'before the lock');
		lock('2026-07-01T00:00:00Z', 'L1', 'lock L1');
		lock('2026-08-01T00:00:00Z', 'L2', 'lock L2');
		assert.deepEqual(mainLocks(dir, new Date('2026-06-01T00:00:00Z'), 'main'), ['L2', 'L1']);
		assert.deepEqual(mainLocks(dir, new Date('2025-06-01T00:00:00Z'), 'main'), ['L2', 'L1'], 'a window older than the root commit');
		assert.deepEqual(mainLocks(dir, new Date('2026-12-01T00:00:00Z'), 'main'), ['L2'], 'a window no commit is dated in');
	} finally {
		for (const dir of made) rmSync(dir, { recursive: true, force: true });
	}
});

test('the keys the live version links are read from the file its stage wrote, and refused when it names none', async () => {
	const key = clipName('anim_a', '0123abcd0123abcd');
	const asked = [];
	const answer = (status, body) => async (url, options) => {
		asked.push({ url, options });
		return { status, json: async () => body };
	};
	assert.deepEqual(await liveKeys(answer(200, { clips: [key] })), [key]);
	assert.equal(LIVE_CLIP_KEYS, 'https://phonometry.dev/clip-keys.json');
	assert.deepEqual(asked, [{ url: LIVE_CLIP_KEYS, options: { redirect: 'error', cache: 'no-store' } }]);
	await assert.rejects(liveKeys(answer(404, {})), /answered 404/, 'a version deployed before the file');
	await assert.rejects(liveKeys(answer(200, { clips: [] })), /names no list of clips/);
	await assert.rejects(liveKeys(answer(200, {})), /names no list of clips/);
	await assert.rejects(liveKeys(answer(200, { clips: ['anim_a.webm'] })), /names no list of clips/, 'a flat name is no key of a staged build');
});

test('a window shorter than the artifacts a dispatch can put back is a usage error, before anything is read', () => {
	assert.equal(MIN_DAYS, 120);
	for (const days of ['30', '90', '119']) {
		const run = spawnSync(process.execPath, [SCRIPT, '--assets', tmpdir(), '--days', days], { encoding: 'utf8' });
		assert.equal(run.status, 2, `--days ${days}`);
		assert.match(run.stdout, /--days N, 120 or more/);
	}
});

test('main is fetched before its locks are read, and a shallow clone is refused', () => {
	const made = [];
	try {
		const origin = repository(made);
		origin.git('2026-01-01T00:00:00Z', 'init', '-q', '-b', 'main');
		origin.lock('2026-01-01T00:00:00Z', 'OLD', 'lock OLD');
		origin.lock('2026-02-01T00:00:00Z', 'MID', 'lock between');
		const clone = mkdtempSync(join(tmpdir(), 'phdev-prune-clone-'));
		made.push(clone);
		execFileSync('git', ['clone', '-q', origin.dir, clone]);
		origin.lock('2026-12-01T00:00:00Z', 'NEW', 'lock NEW');
		const since = new Date('2026-06-01T00:00:00Z');
		assert.deepEqual(mainLocks(clone, since), ['MID'], 'a clone not fetched sees only the lock it last saw');
		fetchMain(clone);
		assert.deepEqual(mainLocks(clone, since), ['NEW', 'MID']);
		const shallow = mkdtempSync(join(tmpdir(), 'phdev-prune-shallow-'));
		made.push(shallow);
		execFileSync('git', ['clone', '-q', '--depth', '1', `file://${origin.dir}`, shallow]);
		assert.throws(() => fetchMain(shallow), /is a shallow clone/);
	} finally {
		for (const dir of made) rmSync(dir, { recursive: true, force: true });
	}
});

test('the open pull requests are read on every page, and each head\'s lock once', () => {
	const asked = [];
	const locks = { aaa: 'L1', bbb: 'L2', ccc: 'L1' };
	const run = (args) => {
		asked.push(args.join(' '));
		if (args.includes('--paginate')) return 'aaa\nbbb\nccc\n';
		const sha = /ref=(\w+)/.exec(args[1])[1];
		return Buffer.from(`${locks[sha]}\n`).toString('base64');
	};
	assert.deepEqual(openPullLocks(run), ['L1', 'L2']);
	assert.equal(asked[0], 'api --paginate repos/jmrplens/phonometry/pulls?state=open&per_page=100 --jq .[].head.sha');
	assert.equal(asked.length, 4);
});

test('--apply waits for every queued or running deploy of main, the called site-deploy.yml under docs.yml included', () => {
	const asked = [];
	const counts = (running) => (args) => {
		const workflow = args[args.indexOf('--workflow') + 1];
		const status = args[args.indexOf('--status') + 1];
		asked.push(`${workflow} ${status} ${args[args.indexOf('--branch') + 1]}`);
		return `${running[`${workflow} ${status}`] ?? 0}\n`;
	};
	assert.deepEqual(deploysUnderway(counts({})), []);
	assert.deepEqual(asked, ['docs.yml queued main', 'docs.yml in_progress main', 'site-deploy.yml queued main', 'site-deploy.yml in_progress main']);
	assert.deepEqual(DEPLOY_WORKFLOWS, ['docs.yml', 'site-deploy.yml']);
	assert.deepEqual(deploysUnderway(counts({ 'docs.yml in_progress': 1 })), ['1 in_progress run(s) of docs.yml on main']);
	assert.throws(() => deploysUnderway(() => 'no count'), /gave no count/);
});
