// The content-addressed name a clip is served under (src/lib/clip-name.mjs)
// and the address every writer gives it (src/lib/media.mjs). The blob id is
// held to the one git gives the same bytes, the fixture tests/test_clip_names.py
// hashes too, so the site and scripts/clip_names.py cannot name a clip apart.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import { blobId, clipName, clipParts, hashOf, isClipName } from '../src/lib/clip-name.mjs';
import { CLIPS_PREFIX, mediaUrl, servedClipName, setClipHashesForTests } from '../src/lib/media.mjs';

const FIXTURE = Buffer.from('phonometry clip fixture\n\x00\x01\x02', 'latin1');
const FIXTURE_BLOB = '1b7abcd0087443f60e45db7d54b493faa54a5803';
const record = JSON.parse(readFileSync(new URL('../src/data/clip-names.json', import.meta.url), 'utf8'));

test('a blob id is the one git hash-object gives the same bytes', () => {
	const dir = mkdtempSync(join(tmpdir(), 'clip-name-'));
	try {
		writeFileSync(join(dir, 'fixture.bin'), FIXTURE);
		assert.equal(execFileSync('git', ['hash-object', join(dir, 'fixture.bin')], { encoding: 'utf8' }).trim(), FIXTURE_BLOB);
	} finally {
		rmSync(dir, { recursive: true, force: true });
	}
	assert.equal(blobId(FIXTURE), FIXTURE_BLOB);
	assert.equal(blobId(Buffer.alloc(0)), 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391', 'the empty blob');
});

test('a name is the stem, 16 hex digits and .webm, and nothing else is one', () => {
	assert.equal(clipName('anim_x_es_dark', '0123abcd0123abcd'), 'anim_x_es_dark.0123abcd0123abcd.webm');
	assert.deepEqual(clipParts('anim_x.0123abcd0123abcd.webm'), { stem: 'anim_x', hash: '0123abcd0123abcd' });
	assert.equal(hashOf('anim_x.0123abcd0123abcd.webm'), '0123abcd0123abcd');
	for (const name of ['anim_x.webm', 'anim_x.0123ABCD0123ABCD.webm', 'anim_x.0123abcd.webm', 'a/b.0123abcd0123abcd.webm', 'anim_x.0123abcd0123abcd.webp']) {
		assert.equal(isClipName(name), false, name);
		assert.equal(hashOf(name), undefined, name);
	}
	assert.throws(() => clipName('anim x', '0123abcd0123abcd'), /make no clip name/);
	assert.throws(() => clipName('anim_x', 'nothex'), /make no clip name/);
});

test('every writer names a clip by the committed record, and a poster or a figure by its own name', () => {
	const [name, hash] = Object.entries(record.clips)[0];
	const stem = name.slice(0, -'.webm'.length);
	assert.equal(mediaUrl(`${CLIPS_PREFIX}${name}`, ''), `/media/${stem}.${hash}.webm`);
	assert.equal(mediaUrl(`${CLIPS_PREFIX}${name}`, 'https://phonometry.dev'), `https://phonometry.dev/media/${stem}.${hash}.webm`);
	assert.equal(mediaUrl(`${CLIPS_PREFIX}${stem}_poster.webp`, ''), `/media/${stem}_poster.webp`);
	assert.equal(mediaUrl('https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/x.svg', ''), '/media/x.svg');
	assert.equal(mediaUrl('https://example.org/a.webm', ''), 'https://example.org/a.webm', 'not ours, left alone');
	assert.equal(servedClipName(name), `${stem}.${hash}.webm`);
});

test('a media fragment or a query stays on a clip\'s URL, after the name its bytes give', async () => {
	const { rewriteMediaUrls } = await import('../src/lib/media.mjs');
	const [name, hash] = Object.entries(record.clips)[0];
	const served = `/media/${name.slice(0, -'.webm'.length)}.${hash}.webm`;
	assert.equal(mediaUrl(`${CLIPS_PREFIX}${name}#t=10`, ''), `${served}#t=10`);
	assert.equal(mediaUrl(`${CLIPS_PREFIX}${name}?v=1`, ''), `${served}?v=1`);
	assert.equal(mediaUrl(`${CLIPS_PREFIX}${name}?v=1#t=3`, '/base'), `/base${served}?v=1#t=3`);
	assert.equal(rewriteMediaUrls(`<video src="${CLIPS_PREFIX}${name}#t=3">`, ''), `<video src="${served}#t=3">`);
	assert.equal(rewriteMediaUrls(`<video src='${CLIPS_PREFIX}${name}?v=1'>`, '/base'), `<video src='/base${served}?v=1'>`);
});

test('a clip the record does not name stops the writer, which would link a clip no deploy uploads', () => {
	assert.throws(() => mediaUrl(`${CLIPS_PREFIX}anim_never_rendered.webm`, ''), /anim_never_rendered\.webm is not in src\/data\/clip-names\.json/);
	setClipHashesForTests({ 'anim_never_rendered.webm': '0123abcd0123abcd' });
	try {
		assert.equal(mediaUrl(`${CLIPS_PREFIX}anim_never_rendered.webm`, ''), '/media/anim_never_rendered.0123abcd0123abcd.webm');
		const [name] = Object.keys(record.clips);
		assert.ok(mediaUrl(`${CLIPS_PREFIX}${name}`, '').includes(record.clips[name]), 'a test adds names over the record');
	} finally {
		setClipHashesForTests();
	}
	assert.throws(() => mediaUrl(`${CLIPS_PREFIX}anim_never_rendered.webm`, ''), /is not in/);
});

test('the committed record is the lock\'s, and names every clip by a name of the form', () => {
	const lock = readFileSync(new URL('../../assets.lock', import.meta.url), 'utf8').trim();
	assert.equal(record.commit, lock, 'assets.lock moved without make clip-names');
	const names = Object.keys(record.clips);
	assert.ok(names.length > 0);
	assert.deepEqual(names, [...names].sort());
	for (const [name, hash] of Object.entries(record.clips)) assert.ok(isClipName(clipName(name.slice(0, -'.webm'.length), hash)), name);
});

test('naming a clip reads the committed record alone, so make llms, astro dev and the tests need no clips checkout', () => {
	const imports = (file) => [...readFileSync(new URL(file, import.meta.url), 'utf8').matchAll(/^import [^'\n]*'([^']+)'/gm)].map(([, specifier]) => specifier);
	assert.deepEqual(imports('../src/lib/media.mjs'), ['../data/clip-names.json', './clip-name.mjs']);
	assert.deepEqual(imports('../src/lib/clip-name.mjs'), ['node:crypto']);
	assert.doesNotMatch(readFileSync(new URL('../src/lib/media.mjs', import.meta.url), 'utf8'), /PHONOMETRY_ASSETS_DIR|readFileSync|phonometry-assets'\)/);
});

test('the HTML written inside Markdown has each URL of ours rewritten whole, a clip by its record', async () => {
	const { rewriteMediaUrls } = await import('../src/lib/media.mjs');
	const [name, hash] = Object.entries(record.clips)[0];
	const figures = 'https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/';
	const raw = `<img src="${figures}a_b.svg" class="light-only"><img src='${figures}a_b_dark.svg'>\n<video src="${CLIPS_PREFIX}${name}" poster="${CLIPS_PREFIX}x_poster.webp"></video> (${figures}c.svg) https://example.org/${name}`;
	assert.equal(
		rewriteMediaUrls(raw, '/base'),
		`<img src="/base/media/a_b.svg" class="light-only"><img src='/base/media/a_b_dark.svg'>\n<video src="/base/media/${name.slice(0, -5)}.${hash}.webm" poster="/base/media/x_poster.webp"></video> (/base/media/c.svg) https://example.org/${name}`,
	);
	assert.equal(rewriteMediaUrls('no media here', ''), 'no media here');
});
