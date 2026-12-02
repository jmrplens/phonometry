import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { afterEach, describe, test } from 'node:test';

import { mediaOrigins } from '../../src/data/site.mjs';
import { beaconScript } from '../lib/beacon.mjs';
import { allowsEveryInlineScript, inlineScriptHashes, scriptPolicyProblems, withHashedScripts } from '../lib/script-policy.mjs';
import { stage } from '../lib/staging.mjs';

const made = [];
afterEach(() => {
	while (made.length) rmSync(made.pop(), { recursive: true, force: true });
});
const sha = (text) => `'sha256-${createHash('sha256').update(text).digest('base64')}'`;
const policy = `default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; media-src 'self' ${mediaOrigins.join(' ')}`;
const meta = `<meta http-equiv="Content-Security-Policy" content="${policy}"/>`;
const page = (head, body = '') => `<!DOCTYPE html><html><head><meta charset="utf-8"/>${meta}${head}</head><body>${body}</body></html>`;

describe('the script policy of a staged page', () => {
	test('only the inline scripts a browser runs are hashed, as written', () => {
		const html = page('<script> a() </script><script type="module">b()</script><script src="/x.js"></script><script type="application/ld+json">{"c":1}</script><script data-type="x" title="a > b">e()</script>');
		assert.deepEqual(inlineScriptHashes(html), [sha(' a() '), sha('b()'), sha('e()')].sort((a, b) => a.localeCompare(b, 'en')));
	});

	test('the hashes take the place of unsafe-inline in script-src, and nothing else changes', () => {
		const html = page('<script>a()</script>');
		const out = withHashedScripts(html);
		assert.equal(out, html.replace("script-src 'self' 'unsafe-inline'", `script-src 'self' ${sha('a()')}`));
		assert.match(out, /style-src 'self' 'unsafe-inline'/);
		assert.equal(allowsEveryInlineScript(out), false);
		assert.equal(withHashedScripts(out), out, 'a second run changes nothing');
	});

	test('an escaped policy is read, a page with no inline script allows none, a stub is left alone', () => {
		const escaped = page('<script>a()</script>').replaceAll("'unsafe-inline'", '&#39;unsafe-inline&#39;');
		assert.ok(withHashedScripts(escaped).includes(sha('a()')));
		assert.match(withHashedScripts(page('')), /script-src 'self' 'wasm-unsafe-eval';/);
		assert.equal(withHashedScripts('<meta http-equiv="refresh">'), '<meta http-equiv="refresh">');
	});

	test('a policy that cannot be read, or that comes after a script, is refused', () => {
		const odd = '<meta content="x" http-equiv="Content-Security-Policy">';
		assert.throws(() => withHashedScripts(odd), /cannot be read/);
		assert.throws(() => withHashedScripts(`<script>a()</script>${page('')}`), /before the meta policy/);
		const pages = { 'a.html': page(''), 'b.html': odd, 'c.txt': odd };
		assert.deepEqual(scriptPolicyProblems((path) => pages[path], Object.keys(pages).map((path) => ({ path }))), ['b.html: a Content-Security-Policy meta tag that cannot be read']);
	});

	test('a staged page allows the beacon, which the staging itself puts in', () => {
		const root = mkdtempSync(join(tmpdir(), 'phdev-csp-'));
		const base = mkdtempSync(join(tmpdir(), 'phdev-csp-out-'));
		made.push(root, base);
		const home = page('<link rel="canonical" href="https://phonometry.dev/"/><script>a()</script>');
		for (const [path, body] of Object.entries({ 'index.html': home, 'index.md': '# home', '404.html': page(''), 'robots.txt': 'x' })) {
			mkdirSync(dirname(join(root, path)), { recursive: true });
			writeFileSync(join(root, path), body);
		}
		const out = join(base, 'stage');
		const report = stage({ from: root, out, prefix: '', origin: 'https://phonometry.dev', pairs: [], exclusions: { pages: [], subtrees: [] }, indexable: true, beacon: true });
		assert.deepEqual(report.problems, []);
		const staged = readFileSync(join(out, 'index.html'), 'utf8');
		for (const script of ['<script>a()</script>', beaconScript(false)]) {
			assert.ok(staged.includes(script));
			assert.ok(staged.includes(sha(script.slice('<script>'.length, -'</script>'.length))), script);
		}
		assert.equal(allowsEveryInlineScript(staged), false);
		assert.equal(readFileSync(join(root, 'index.html'), 'utf8'), home, 'the build was not touched');
	});
});
