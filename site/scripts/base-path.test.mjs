// The site links no page through the base path it had or the host it was
// published on before (scripts/base-path.mjs, docs/contributing F76).
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';

import { ALLOWED, OUTSIDE, SCANNED, SITE, basePathFindings, basePathReport, outsideReport } from './base-path.mjs';

/** A site folder with every path the check reads, the pages and astro.config.mjs empty. */
function emptySite() {
	const site = mkdtempSync(join(tmpdir(), 'base-path-'));
	mkdirSync(join(site, 'src/content/docs'), { recursive: true });
	writeFileSync(join(site, 'astro.config.mjs'), 'export default {};\n');
	return site;
}

/** Write `text` at `path` under `site`. */
function plant(site, path, text) {
	mkdirSync(dirname(join(site, path)), { recursive: true });
	writeFileSync(join(site, path), text);
}

test('no file of the site\'s source writes the old base path or host', () => {
	const { files, findings, stale } = basePathReport();
	assert.ok(files > 900, `only ${files} files read: the check would pass by finding nothing`);
	assert.deepEqual(findings.map(({ file, line, text }) => `${file}:${line}: ${text}`), []);
	assert.deepEqual(stale, []);
});

test('every shape a site link takes is caught', () => {
	const shapes = [
		'See [levels](/phonometry/signals/levels/).',
		'    link: /phonometry/start/getting-started/',
		"  { href: '/phonometry/signals/' },",
		'  { href: "/phonometry/signals/" },',
		'<a href="/phonometry/es/">inicio</a>',
		'<img src="/phonometry/media/figure.svg" alt="" />',
		'const home = `/phonometry/${lang}/`;',
		'[home](/phonometry)',
		'"basePath": "/phonometry"',
		'[report](https://docs.jmrp.io/phonometry/reference/conformance/)',
		'"url": "https://docs.jmrp.io/phonometry/signals/"',
	];
	for (const shape of shapes) assert.equal(basePathFindings(shape, 'src/content/docs/x.md').length, 1, shape);
});

test('a name that only contains the word is no site link', () => {
	const names = [
		'[source](https://github.com/jmrplens/phonometry/blob/main/src/phonometry/filters.py)',
		'pip install phonometry',
		'`src/phonometry/signals/levels.py`',
		'the phonometry-assets repository at /phonometry-assets/',
		'[home](/signals/)',
		'https://docs.jmrp.io/kleidos/',
	];
	for (const name of names) assert.deepEqual(basePathFindings(name, 'src/content/docs/x.md'), [], name);
});

test('the legacy origin is allowed, and only in its file', () => {
	const [entry] = ALLOWED;
	assert.deepEqual(basePathFindings(`    ${entry.line}\n`, entry.file), []);
	assert.equal(basePathFindings(`    ${entry.line}\n`, 'src/data/home-en.ts').length, 1);
	assert.ok(entry.why.length > 0);
});

test('an allowance that excuses no line is reported, so the list cannot outlive what it excuses', () => {
	const site = emptySite();
	plant(site, 'src/content/docs/a.md', 'See [b](/phonometry/b/).\n');
	const report = basePathReport(site, [{ file: 'src/data/site-targets.json', line: 'gone', why: 'test' }]);
	assert.equal(report.files, 2);
	assert.deepEqual(report.findings, [{ file: 'src/content/docs/a.md', line: 1, text: 'See [b](/phonometry/b/).' }]);
	assert.deepEqual(report.stale, ['src/data/site-targets.json: gone']);
});

test('every file of the site\'s source is read, the routes, utilities, styles and astro.config.mjs too', () => {
	assert.deepEqual([...SCANNED], ['src', 'astro.config.mjs']);
	const site = emptySite();
	const planted = {
		'src/pages/zz-plant.astro': "---\nconst a = 'https://docs.jmrp.io/phonometry/signals/';\n---\n",
		'src/utils/zz-plant.ts': "export const b = '/phonometry/signals/';\n",
		'src/styles/zz-plant.css': "a { background: url('/phonometry/media/x.svg'); }\n",
		'src/routeData.ts': "export const c = `/phonometry/${'es'}/`;\n",
		'astro.config.mjs': "export default { base: '/phonometry' };\n",
	};
	for (const [path, text] of Object.entries(planted)) plant(site, path, text);
	const report = basePathReport(site, []);
	assert.deepEqual(report.findings.map(({ file }) => file).sort(), Object.keys(planted).sort());
});

test('a path the check is meant to read and cannot find fails it, rather than passing by reading nothing', () => {
	const site = mkdtempSync(join(tmpdir(), 'base-path-'));
	mkdirSync(join(site, 'src'));
	assert.throws(() => basePathReport(site, []), /astro\.config\.mjs/);
});

test('a clip host on the old host is a finding: the clips fall back on the stage, never on docs.jmrp.io', () => {
	// The frozen copy there holds only the flat names the clips had before
	// they were content-addressed, so no page could play from it now; switching
	// the zone rule off is the fallback (site/worker/README.md).
	assert.equal(basePathFindings('  "clipBase": "https://docs.jmrp.io/phonometry/media/"\n', 'src/data/site-targets.json').length, 1);
	assert.deepEqual(ALLOWED.filter((entry) => entry.file === 'src/data/site-targets.json').map(({ line }) => line), ['{ "siteUrl": "https://docs.jmrp.io", "basePath": "/phonometry" }']);
});

test('About names the old address in plain text on the two lines allowed, and a link to it or any other mention still fails', () => {
	const about = ALLOWED.filter((entry) => entry.file.endsWith('start/about.md'));
	assert.deepEqual(about.map((entry) => entry.file), ['src/content/docs/start/about.md', 'src/content/docs/es/start/about.md']);
	for (const { file, line } of about) {
		assert.ok(!/\]\(|https?:/.test(line), `${file}: the old address in plain text, never a link`);
		assert.deepEqual(basePathFindings(`${line}\n`, file), [], file);
		assert.equal(basePathFindings(`${line}\n`, 'src/content/docs/start/support.mdx').length, 1, 'only in its own file');
		assert.equal(basePathFindings('See [the old site](https://docs.jmrp.io/phonometry/).\n', file).length, 1, 'a link to the old host, even on About');
	}
});

test('no repository file outside the site that names it writes the old host', () => {
	const { files, findings } = outsideReport();
	assert.ok(files >= OUTSIDE.length, `${files} files read`);
	assert.deepEqual(findings, []);
});

test('outside the site the old host is found, and a bare /phonometry is not taken for a site link', () => {
	const root = mkdtempSync(join(tmpdir(), 'base-path-outside-'));
	const site = join(root, 'site');
	mkdirSync(site);
	plant(root, 'README.md', 'pip install phonometry\nSee https://docs.jmrp.io/phonometry/signals/ for more.\nsrc/phonometry/signals and /phonometry are paths.\n');
	plant(root, 'pyproject.toml', '"Homepage" = "https://docs.jmrp.io/phonometry/"\n');
	plant(root, '.github/ISSUE_TEMPLATE/config.yml', 'url: https://phonometry.dev/\n');
	const report = outsideReport(site, ['../README.md', '../pyproject.toml', '../.github/ISSUE_TEMPLATE']);
	assert.equal(report.files, 3);
	assert.deepEqual(report.findings, [
		{ file: 'README.md', line: 2, text: 'See https://docs.jmrp.io/phonometry/signals/ for more.' },
		{ file: 'pyproject.toml', line: 1, text: '"Homepage" = "https://docs.jmrp.io/phonometry/"' },
	]);
});

test('a file outside the site the check is meant to read and cannot find fails it', () => {
	const root = mkdtempSync(join(tmpdir(), 'base-path-outside-'));
	mkdirSync(join(root, 'site'));
	assert.throws(() => outsideReport(join(root, 'site'), ['../SECURITY.md']), /SECURITY\.md/);
});
