// What the prune by hand (scripts/prune-clip-host.mjs) deletes of the clip
// host: only a content-addressed key no lock in the window names and nobody
// wrote in the window; a flat key only once --flat-until has passed.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import { blobId, clipName } from '../../src/lib/clip-name.mjs';
import { keysAt, prunable } from '../scripts/prune-clip-host.mjs';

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
