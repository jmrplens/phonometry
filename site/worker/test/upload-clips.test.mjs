// The deploy's upload of the clips the clip host lacks
// (scripts/upload-clips.mjs), on a recorded bucket: a missing key is written
// with all four headers and read back, a key there with the staged bytes is
// left alone, one there with other bytes stops the run before anything is
// written, a 412 is a key another run wrote and is read back, and a name that
// is not content-addressed is refused before any request.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { afterEach, test } from 'node:test';

import { blobId, clipName } from '../../src/lib/clip-name.mjs';
import { KEY_ID_VARIABLE, SECRET_VARIABLE, clipStore, md5 } from '../lib/clip-store.mjs';
import { stagedClipFiles, uploadClips } from '../scripts/upload-clips.mjs';

const made = [];
afterEach(() => {
	while (made.length) rmSync(made.pop(), { recursive: true, force: true });
});

/** A staged site whose media/ holds these clips, each named after its bytes unless a name is given. */
function stage(clips) {
	const site = mkdtempSync(join(tmpdir(), 'phdev-upload-'));
	made.push(site);
	mkdirSync(join(site, 'media'));
	writeFileSync(join(site, 'media', 'anim_x_poster.webp'), 'poster');
	const names = {};
	for (const [stem, bytes] of Object.entries(clips)) {
		const name = stem.endsWith('.webm') ? stem : clipName(stem, blobId(Buffer.from(bytes)).slice(0, 16));
		writeFileSync(join(site, 'media', name), bytes);
		names[stem] = name;
	}
	return { clips: stagedClipFiles(site), names };
}

/** A bucket held in memory, R2's answers to each call, every request kept. */
function bucket(objects = {}, { conflict = {} } = {}) {
	const held = new Map(Object.entries(objects).map(([key, bytes]) => [key, Buffer.from(bytes)]));
	const asked = [];
	const fetchImpl = async (url, init) => {
		const key = new URL(url).pathname.split('/').at(-1);
		asked.push({ method: init.method, key, headers: init.headers });
		if (init.method === 'HEAD') {
			const bytes = held.get(key);
			return bytes ? new Response(null, { status: 200, headers: { 'content-length': String(bytes.length), etag: `"${md5(bytes)}"` } }) : new Response(null, { status: 404 });
		}
		if (init.method === 'PUT') {
			if (conflict[key] !== undefined) {
				held.set(key, Buffer.from(conflict[key]));
				return new Response('<Error><Code>PreconditionFailed</Code></Error>', { status: 412 });
			}
			if (held.has(key)) return new Response('<Error><Code>PreconditionFailed</Code></Error>', { status: 412 });
			held.set(key, Buffer.from(init.body));
			return new Response('', { status: 200 });
		}
		return new Response(null, { status: 400 });
	};
	return { asked, held, store: clipStore({ credentials: { keyId: 'id', secret: 's' }, fetchImpl }) };
}

const quiet = () => {};

test('a missing key is PUT with all four headers, read back, and counted', async () => {
	const { clips, names } = stage({ anim_x: 'one', anim_x_es: 'two' });
	const { asked, held, store } = bucket();
	const lines = [];
	const report = await uploadClips({ clips, store, log: (line) => lines.push(line) });
	assert.deepEqual(report.problems, []);
	assert.deepEqual(report.uploaded.sort(), [names.anim_x, names.anim_x_es].sort());
	assert.equal(held.get(names.anim_x).toString(), 'one');
	const put = asked.find(({ method, key }) => method === 'PUT' && key === names.anim_x_es);
	assert.equal(put.headers['if-none-match'], '*');
	assert.equal(put.headers['content-type'], 'video/webm');
	assert.equal(put.headers['cache-control'], 'public, max-age=31536000, immutable');
	assert.equal(put.headers['content-disposition'], 'inline; filename="anim_x_es.webm"');
	assert.equal(asked.filter(({ method }) => method === 'HEAD').length, 4, 'each key read before and after');
	assert.ok(lines.includes(`uploaded ${names.anim_x}`));
});

test('a key there with the staged bytes is left alone', async () => {
	const { clips, names } = stage({ anim_x: 'one' });
	const { asked, store } = bucket({ [clipName('anim_x', blobId(Buffer.from('one')).slice(0, 16))]: 'one' });
	const report = await uploadClips({ clips, store, log: quiet });
	assert.deepEqual(report, { problems: [], uploaded: [], present: [names.anim_x], missing: [] });
	assert.ok(asked.every(({ method }) => method === 'HEAD'));
});

test('a key there with other bytes stops the run before anything is written', async () => {
	const { clips, names } = stage({ anim_x: 'one', anim_y: 'new' });
	const { asked, store } = bucket({ [names.anim_x]: 'two' });
	const report = await uploadClips({ clips, store, log: quiet });
	assert.deepEqual(report.problems, [`${names.anim_x}: ETag ${md5(Buffer.from('two'))} at the clip host, MD5 ${md5(Buffer.from('one'))} staged; a key is never overwritten`]);
	assert.ok(!asked.some(({ method }) => method === 'PUT'), 'nothing written, not even the missing clip');
});

test('a 412 is a key another run wrote meanwhile: read back, and the same bytes pass', async () => {
	const { clips, names } = stage({ anim_x: 'one' });
	const same = bucket({}, { conflict: { [clipName('anim_x', blobId(Buffer.from('one')).slice(0, 16))]: 'one' } });
	const report = await uploadClips({ clips, store: same.store, log: quiet });
	assert.deepEqual(report, { problems: [], uploaded: [], present: [names.anim_x], missing: [] });
	const other = bucket({}, { conflict: { [names.anim_x]: 'six bytes' } });
	const refused = await uploadClips({ clips, store: other.store, log: quiet });
	assert.match(refused.problems.join('\n'), /9 bytes at the clip host, 3 staged; a key is never overwritten \(written by another run meanwhile\)/);
});

test('a flat name is refused before any request', async () => {
	const { clips } = stage({ anim_x: 'one', 'anim_y.webm': 'flat' });
	const { asked, store } = bucket();
	const report = await uploadClips({ clips, store, log: quiet });
	assert.deepEqual(report.problems, ['anim_y.webm is not named <stem>.<16 hex>.webm: only content-addressed keys are written']);
	assert.equal(asked.length, 0);
});

test('--check reads every key and writes none', async () => {
	const { clips, names } = stage({ anim_x: 'one', anim_y: 'two' });
	const { asked, store } = bucket({ [clipName('anim_y', blobId(Buffer.from('two')).slice(0, 16))]: 'two' });
	const report = await uploadClips({ clips, store, check: true, log: quiet });
	assert.deepEqual(report, { problems: [], uploaded: [], present: [names.anim_y], missing: [names.anim_x] });
	assert.ok(asked.every(({ method }) => method === 'HEAD'));
});

test('a build with no clip is refused', async () => {
	const { clips } = stage({});
	assert.deepEqual((await uploadClips({ clips, store: bucket().store, log: quiet })).problems, ['the build staged no clip (.webm under media/)']);
});

/**
 * The script run as the deploy runs it, with fetch replaced before it loads:
 * a HEAD answers for the keys given, a 404 for any other, and any other
 * method fails the run. No request leaves the process.
 */
function runCheck(site, present) {
	const stub = join(site, 'stub-fetch.mjs');
	writeFileSync(
		stub,
		`const held = ${JSON.stringify(present)};
globalThis.fetch = async (url, init = {}) => {
	if (init.method !== 'HEAD') throw new Error('the stub answers HEAD only, not ' + init.method);
	const bytes = held[new URL(url).pathname.split('/').at(-1)];
	return bytes === undefined ? new Response(null, { status: 404 }) : new Response(null, { status: 200, headers: { 'content-length': String(bytes.length), etag: bytes.etag } });
};
`,
	);
	const script = join(dirname(fileURLToPath(import.meta.url)), '..', 'scripts', 'upload-clips.mjs');
	return spawnSync(process.execPath, ['--import', stub, script, '--stage', site, '--check'], {
		encoding: 'utf8',
		env: { PATH: process.env.PATH, [KEY_ID_VARIABLE]: 'test-id', [SECRET_VARIABLE]: 'test-secret' },
	});
}

test('--check exits 1 while a clip is missing, and 0 once every clip is there with its bytes', () => {
	const { clips, names } = stage({ anim_x: 'one' });
	const site = dirname(dirname(clips[0].path));
	const missing = runCheck(site, {});
	assert.equal(missing.status, 1, missing.stdout + missing.stderr);
	assert.match(missing.stdout, /1 missing, 0 already there of 1/);
	const there = runCheck(site, { [names.anim_x]: { length: 3, etag: `"${md5(Buffer.from('one'))}"` } });
	assert.equal(there.status, 0, there.stdout + there.stderr);
	assert.match(there.stdout, /0 missing, 1 already there of 1/);
});
