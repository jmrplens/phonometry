// The date a page's content last changed, on git histories small enough to read.
//
// The real history only ever hands the dates a build that reads them right,
// so a rule that stopped passing over a description-only commit, or a git
// failure that went back to leaving the dates empty, would stay unnoticed
// there for good. Each test here writes a repository of its own with the
// commits a case needs, dated a day apart, and reads the dates
// src/lib/content-dates.mjs gives it under the rule src/lib/date-rules.mjs
// states; the last ones run
// scripts/add-sitemap-lastmod.mjs on such a repository the way the build
// does, and read its exit status and the sitemap it wrote.
//
// Usage: node --test 'scripts/**/*.test.mjs'
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import {
	chmodSync,
	mkdirSync,
	mkdtempSync,
	readdirSync,
	readFileSync,
	renameSync,
	rmSync,
	symlinkSync,
	utimesSync,
	writeFileSync,
} from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, dirname, join, relative, resolve, sep } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';

import ts from 'typescript';

import { basePath, siteUrl } from '../src/data/site.mjs';
import { domainIds } from '../src/data/topics.mjs';
import { catalogueSections } from '../src/lib/catalogue-datasets.mjs';
import { loadContentDates } from '../src/lib/content-dates.mjs';
import { installLine, pythonFloor as pythonFloorOf } from '../src/lib/pyproject.mjs';
import {
	CONTENT_DIR,
	DATE_SOURCES,
	DATELESS_KEYS,
	frontmatterOnly,
	isoDay,
	linksMovedOnly,
	isoInstant,
	readDateSources,
	readIgnoreRevs,
} from '../src/lib/date-rules.mjs';
import { readPageReferences } from '../src/lib/page-references.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const STAMP = join(HERE, 'add-sitemap-lastmod.mjs');
const PAGE_DATES = join(HERE, '..', 'src', 'lib', 'page-dates.mjs');
/** This site, for the tests that read the real tree. */
const SITE = resolve(HERE, '..');

/** Git as the tests run it: no user or system configuration, no signing. */
function gitEnv(home) {
	return {
		...process.env,
		GIT_CONFIG_NOSYSTEM: '1',
		GIT_CONFIG_GLOBAL: join(home, 'gitconfig'),
		GIT_AUTHOR_NAME: 'Test',
		GIT_AUTHOR_EMAIL: 'test@example.org',
		GIT_COMMITTER_NAME: 'Test',
		GIT_COMMITTER_EMAIL: 'test@example.org',
	};
}

/**
 * A repository with a site in `site/`, whose `commit(day)` dates each commit
 * at noon UTC on 2026-01-<day>, or at the moment a date string names.
 */
function repository(t) {
	const root = mkdtempSync(join(tmpdir(), 'content-dates-'));
	t.after(() => rmSync(root, { recursive: true, force: true }));
	const home = join(root, 'home');
	mkdirSync(home);
	writeFileSync(join(home, 'gitconfig'), '[commit]\n\tgpgsign = false\n[core]\n\thooksPath = /nonexistent\n');
	const work = join(root, 'repo');
	const site = join(work, 'site');
	const docs = join(site, 'src', 'content', 'docs');
	mkdirSync(docs, { recursive: true });
	const env = gitEnv(home);
	const git = (...args) => {
		const ran = spawnSync('git', args, { cwd: work, env, encoding: 'utf8' });
		assert.equal(ran.status, 0, `git ${args.join(' ')}: ${ran.stderr}`);
		return ran.stdout.trim();
	};
	git('init', '-q', '-b', 'main');
	const at = (day) => `2026-01-${String(day).padStart(2, '0')}T12:00:00Z`;
	return {
		root,
		work,
		site,
		env,
		git,
		/** Write a page, `path` relative to the content directory. */
		write(path, text) {
			mkdirSync(dirname(join(docs, path)), { recursive: true });
			writeFileSync(join(docs, path), text);
		},
		/** Write any file, `path` relative to the repository. */
		writeFile(path, text) {
			mkdirSync(dirname(join(work, path)), { recursive: true });
			writeFileSync(join(work, path), text);
		},
		/** Write `site/date-sources.json` with these entries. */
		sources(...entries) {
			writeFileSync(join(site, 'date-sources.json'), JSON.stringify({ entries }, null, 2));
		},
		move(from, to) {
			mkdirSync(dirname(join(docs, to)), { recursive: true });
			renameSync(join(docs, from), join(docs, to));
		},
		/** Commit everything, dated `day` (or at a date string); returns the commit's SHA. */
		commit(day, message = `day ${day}`) {
			git('add', '--all');
			const when = typeof day === 'string' ? day : at(day);
			const ran = spawnSync('git', ['commit', '-q', '-m', message], {
				cwd: work,
				env: { ...env, GIT_AUTHOR_DATE: when, GIT_COMMITTER_DATE: when },
				encoding: 'utf8',
			});
			assert.equal(ran.status, 0, ran.stderr);
			return git('rev-parse', 'HEAD');
		},
		/**
		 * Start merging `branch` into the branch checked out, with the merge
		 * left open, so that what is written next and `commit` make the merge
		 * commit: two parents, and whatever the merge wrote itself.
		 */
		merge(branch, ...options) {
			git('merge', '-q', '--no-ff', '--no-commit', ...options, branch);
		},
		/** Write `site/date-ignore-revs.txt`. */
		ignore(...lines) {
			writeFileSync(join(site, 'date-ignore-revs.txt'), `${lines.join('\n')}\n`);
		},
		async dates() {
			return loadContentDates({ siteRoot: site });
		},
	};
}

/** A page with the given frontmatter lines and body. */
const page = ({ title = 'A page', description = 'What it is.', extra = [], body = 'The text.\n' } = {}) =>
	['---', `title: ${title}`, `description: ${description}`, ...extra, '---', '', body].join('\n');

/** The day a page is dated, `path` relative to the content directory. */
const day = (dates, path) => isoDay(dates.dateOf(join('src', 'content', 'docs', path)));

// --- What counts as a change to the content ------------------------------

test('the dateless keys are the labels of a page and the keys only machines read', () => {
	assert.deepEqual([...DATELESS_KEYS].sort(), ['corrects', 'correctsAlso', 'description', 'head', 'pagefind', 'searchTitle', 'searchWeight', 'sidebar', 'title', 'topic']);
	for (const key of ['references', 'template', 'hero']) assert.ok(!DATELESS_KEYS.includes(key), key);
});

test('an edit to what the head writes for machines alone, its structured data or its title, is frontmatter-only', () => {
	// /es/start/guides/ was dated by a commit that took one "inLanguage" out
	// of the JSON-LD its head carries, which no reader sees.
	const head = (inLanguage) => [
		'head:',
		'  - tag: script',
		'    attrs:',
		'      type: application/ld+json',
		'    content: |',
		`      { "@type": "ItemList",${inLanguage ? ' "inLanguage": "es",' : ''} "name": "Guías" }`,
		'  - tag: meta',
		'    attrs:',
		'      property: og:type',
		'      content: website',
	];
	assert.equal(frontmatterOnly(page({ extra: head(true) }), page({ extra: head(false) })), true);
	assert.equal(frontmatterOnly(page({ extra: head(true) }), page({ extra: head(false), body: 'New text.\n' })), false);
});

test('a change inside the title, the description or the sidebar entry is frontmatter-only', () => {
	const before = page({ extra: ['sidebar:', '  order: 2', '  label: Short'] });
	assert.equal(frontmatterOnly(before, page({ description: 'Another line.', extra: ['sidebar:', '  order: 2', '  label: Short'] })), true);
	assert.equal(frontmatterOnly(before, page({ title: 'Renamed', extra: ['sidebar:', '  order: 2', '  label: Short'] })), true);
	assert.equal(frontmatterOnly(before, page({ extra: ['sidebar:', '  order: 7', '  badge: New'] })), true);
	assert.equal(frontmatterOnly(before, page()), true, 'dropping the sidebar entry');
	assert.equal(frontmatterOnly(before, before), true, 'no change at all');
});

test('a folded description and Windows line endings are read as one key', () => {
	const folded = (text) => page({ description: `>-\n  ${text}\n  over two lines.` });
	assert.equal(frontmatterOnly(folded('A long description'), folded('A longer description')), true);
	assert.equal(frontmatterOnly(page(), page({ description: 'New.' }).replace(/\n/g, '\r\n')), true);
});

test('the frontmatter ends at a fence line of its own, not at three hyphens ending a line', () => {
	const fenced = (text) => ['---', 'title: A page', `description: ${text} ---`, 'template: doc', '---', '', 'Body.', ''].join('\n');
	assert.equal(frontmatterOnly(fenced('One'), fenced('Two')), true);
	const changedKey = fenced('One').replace('template: doc', 'template: splash');
	assert.equal(frontmatterOnly(fenced('One'), changedKey), false, 'a key after the hyphens is still frontmatter');
	assert.equal(frontmatterOnly('---\n---\nBody.\n', '---\ndescription: New.\n---\nBody.\n'), true, 'an empty frontmatter');
});

test('a description added where there was none is frontmatter-only', () => {
	const bare = ['---', 'title: A page', '---', '', 'The text.', ''].join('\n');
	assert.equal(frontmatterOnly(bare, page()), true);
});

test('a change to the body counts', () => {
	assert.equal(frontmatterOnly(page(), page({ body: 'The text, corrected.\n' })), false);
	assert.equal(frontmatterOnly(page(), page({ description: 'New.', body: 'New text.\n' })), false);
});

test('a change to any other frontmatter key counts', () => {
	const references = (year) => page({ extra: ['references:', '  - type: standard', `    year: ${year}`] });
	assert.equal(frontmatterOnly(references(2010), references(2021)), false);
	assert.equal(frontmatterOnly(page(), page({ extra: ['template: splash'] })), false);
	assert.equal(frontmatterOnly(page(), page({ extra: ['# a note for editors'] })), false);
});

test('a key added for the structured data alone is frontmatter-only, as one for the site search is', () => {
	const corrects = ['corrects:', '  - std-iso-3382-1-2009', '  - std-iso-3382-2-2008'];
	assert.equal(frontmatterOnly(page(), page({ extra: corrects })), true, 'corrects added');
	assert.equal(frontmatterOnly(page({ extra: corrects }), page({ extra: [...corrects, '  - std-iso-3382-3-2012'] })), true, 'a work added to corrects');
	assert.equal(frontmatterOnly(page(), page({ extra: ['searchTitle: ""', 'searchWeight: 0.5'] })), true, 'the search keys');
	assert.equal(frontmatterOnly(page(), page({ extra: corrects, body: 'Corrected.\n' })), false, 'with a change to the body');
});

test('a frontmatter key in no class is refused, named, on either side and whatever the body did', () => {
	const unknown = page({ extra: ['sameAs: https://example.org/'] });
	for (const [before, after] of [[page(), unknown], [unknown, page()], [unknown, page({ body: 'New text.\n' })]]) {
		assert.throws(() => frontmatterOnly(before, after), /frontmatter key "sameAs" is in no class/);
	}
	assert.throws(
		() => frontmatterOnly(page(), page({ extra: ['sameAs: x', 'isPartOf: y'] })),
		/frontmatter keys "sameAs", "isPartOf" are in no class/,
	);
	assert.equal(frontmatterOnly(page({ extra: ['# a note'] }), page({ extra: ['# a note'] })), true, 'a comment is no key');
});

test('a key in quotes or with a dot is read as YAML reads it, so it is classed and refused like any other', () => {
	// The reader once took only a bare key at column 0, and folded any other
	// line into the key above it: a quoted key after `description` was read as
	// part of the description, so a change to it moved no date and an unclassed
	// one was never refused.
	for (const quoted of ['"sameAs": x', "'sameAs': x"]) {
		assert.throws(() => frontmatterOnly(page(), page({ extra: [quoted] })), /frontmatter key "sameAs" is in no class/, quoted);
	}
	assert.throws(() => frontmatterOnly(page(), page({ extra: ['og.image: a.png'] })), /frontmatter key "og\.image" is in no class/);
	assert.equal(frontmatterOnly(page({ extra: ['"template": doc'] }), page({ extra: ['"template": splash'] })), false, 'a content key in quotes');
	assert.equal(frontmatterOnly(page({ extra: ["'template': doc"] }), page({ extra: ["'template': splash"] })), false, 'in single quotes');
	assert.equal(frontmatterOnly(page({ extra: ['"searchTitle": a'] }), page({ extra: ['"searchTitle": b'] })), true, 'a metadata key in quotes');
	assert.throws(() => frontmatterOnly(page(), page({ extra: ['weird key here: x'] })), /frontmatter key "weird key here" is in no class/);
	assert.equal(
		frontmatterOnly(page({ extra: ['references:', '- a', '- b'] }), page({ extra: ['references:', '- a', '- c'] })),
		false,
		'a list at column 0 continues its key',
	);
});

test('a frontmatter added to a page or taken from it counts', () => {
	const bare = 'The text.\n';
	assert.equal(frontmatterOnly(bare, `---\ntitle: A page\n---\n${bare}`), false);
	assert.equal(frontmatterOnly(`---\ntitle: A page\n---\n${bare}`, bare), false);
});

test('a commit that took the old base path or host out of every link moves no date, and any other change counts', () => {
	const old = (link) => page({ extra: ['hero:', `  link: ${link}/start/`], body: `See [levels](${link}/signals/levels/) and <a href="${link}/es/">inicio</a>.\n` });
	assert.equal(linksMovedOnly(old('/phonometry'), old('')), true, 'the base path taken out');
	const host = (origin) => page({ body: `The [report](${origin}/reference/conformance/).\n` });
	assert.equal(linksMovedOnly(host('https://docs.jmrp.io/phonometry'), host('https://phonometry.dev')), true, 'the old host');
	assert.equal(linksMovedOnly(old('/phonometry'), page({ description: 'New.', extra: ['hero:', '  link: /start/'], body: 'See [levels](/signals/levels/) and <a href="/es/">inicio</a>.\n' })), true, 'with a label edit');
	assert.equal(linksMovedOnly(page(), page({ description: 'New.' })), true, 'a frontmatter-only commit stays one');
	assert.equal(linksMovedOnly(old('/phonometry'), page({ body: 'See [levels](/signals/levels/), corrected.\n' })), false, 'with a change to the text');
	assert.equal(linksMovedOnly(old('/phonometry'), old('/phonometry').replace('/signals/levels/', '/signals/spectra/')), false, 'a link sent elsewhere under the old base');
	assert.equal(linksMovedOnly(old(''), old('/phonometry')), false, 'a link given the base path it lacked fixed what a reader reached');
	for (const name of ['https://github.com/jmrplens/phonometry/', '`src/phonometry/levels.py`', '/phonometry-assets/']) {
		assert.equal(linksMovedOnly(page({ body: `${name}\n` }), page({ body: `${name.replace('phonometry', '')}\n` })), false, name);
	}
});

// --- Dates read from a history --------------------------------------------

test('a description-only commit does not move the date, and a body commit does', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.commit(1);
	repo.write('a.mdx', page({ body: 'The text, corrected.\n' }));
	repo.commit(2);
	repo.write('a.mdx', page({ description: 'Cut to fit a search result.', body: 'The text, corrected.\n' }));
	repo.commit(3);
	repo.write('a.mdx', page({ title: 'Retitled', description: 'Cut to fit a search result.', body: 'The text, corrected.\n', extra: ['sidebar:', '  order: 1'] }));
	repo.commit(4);
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-02');
});

test('a commit that only adds the works an errata page corrects does not move its date', async (t) => {
	const repo = repository(t);
	repo.write('reference/errata/iso-3382.md', page({ body: 'The entries.\n' }));
	repo.commit(1);
	repo.write('reference/errata/iso-3382.md', page({ body: 'The entries, one more.\n' }));
	repo.commit(2);
	repo.write('reference/errata/iso-3382.md', page({ extra: ['corrects:', '  - std-iso-3382-1-2009'], body: 'The entries, one more.\n' }));
	repo.commit(3, 'each errata page names the work it corrects');
	repo.write('reference/errata/iso-3382.md', page({ extra: ['searchTitle: ""', 'corrects:', '  - std-iso-3382-1-2009'], body: 'The entries, one more.\n' }));
	repo.commit(4, 'the search ranks it by no title');
	const dates = await repo.dates();
	assert.equal(day(dates, 'reference/errata/iso-3382.md'), '2026-01-02');
});

test('a frontmatter key in no class fails the build, naming the key, the page and the commit', async (t) => {
	const repo = repository(t);
	repo.write('a.md', page());
	repo.commit(1);
	repo.write('a.md', page({ extra: ['sameAs: https://example.org/'] }));
	const sha = repo.commit(2);
	await assert.rejects(repo.dates(), (error) => {
		assert.match(error.message, /frontmatter key "sameAs" is in no class/);
		assert.match(error.message, /site\/src\/content\/docs\/a\.md/);
		assert.ok(error.message.includes(sha), error.message);
		return true;
	});
});

test('a run of frontmatter-only commits longer than one request is walked to its end', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.write('b.md', page());
	repo.commit(1);
	repo.write('a.mdx', page({ body: 'Rewritten.\n' }));
	repo.commit(2);
	for (let n = 3; n <= 12; n += 1) {
		repo.write('a.mdx', page({ description: `Version ${n}.`, body: 'Rewritten.\n' }));
		repo.commit(n);
	}
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-02');
	assert.equal(day(dates, 'b.md'), '2026-01-01');
	assert.ok(dates.rounds >= 2, `${dates.rounds} round(s)`);
	assert.ok(dates.rounds <= 5, `${dates.rounds} rounds for a run of ten`);
});

test('a listed commit does not move the date, and a page it created is dated by it', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.commit(1);
	repo.write('a.mdx', page({ body: 'Every lead sentence rewritten by a script.\n' }));
	repo.write('b.mdx', page());
	const sweep = repo.commit(2, 'a sweep');
	repo.ignore('# the sweep', `${sweep}  # trailing comment`);
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-01');
	assert.equal(day(dates, 'b.mdx'), '2026-01-02');
});

test('the commit that moved the site to the root of its new host moves no page, and later edits do', async (t) => {
	const repo = repository(t);
	const linked = (base, origin, body = 'The text.') => page({ body: `${body} See [b](${base}/b/) and the [report](${origin}/reference/conformance/).\n` });
	repo.write('a.mdx', linked('/phonometry', 'https://docs.jmrp.io/phonometry'));
	repo.write('b.mdx', linked('/phonometry', 'https://docs.jmrp.io/phonometry'));
	repo.commit(1);
	repo.write('a.mdx', linked('/phonometry', 'https://docs.jmrp.io/phonometry', 'The text, corrected.'));
	repo.commit(2);
	repo.write('a.mdx', linked('', 'https://phonometry.dev', 'The text, corrected.'));
	repo.write('b.mdx', linked('', 'https://phonometry.dev'));
	repo.commit(3, 'the site is served at the root');
	repo.write('b.mdx', linked('', 'https://phonometry.dev', 'The text, extended.'));
	repo.commit(4);
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-02');
	assert.equal(day(dates, 'b.mdx'), '2026-01-04');
});

test('a page moved unchanged keeps its date, and one moved with an edit is dated by the move', async (t) => {
	const repo = repository(t);
	repo.write('old/a.mdx', page());
	repo.write('old/b.mdx', page({ title: 'B' }));
	repo.commit(1);
	repo.write('old/a.mdx', page({ body: 'Edited.\n' }));
	repo.commit(2);
	repo.move('old/a.mdx', 'new/a.mdx');
	repo.move('old/b.mdx', 'new/b.mdx');
	repo.write('new/b.mdx', page({ title: 'B', body: 'Moved and edited.\n' }));
	repo.commit(3);
	repo.write('new/a.mdx', page({ description: 'Moved, then described.', body: 'Edited.\n' }));
	repo.commit(4);
	const dates = await repo.dates();
	assert.equal(day(dates, 'new/a.mdx'), '2026-01-02');
	assert.equal(day(dates, 'new/b.mdx'), '2026-01-03');
});

test('a page git has never seen is dated by its file, and a path that is no page fails', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.commit(1);
	repo.write('draft.mdx', page());
	const when = new Date('2026-03-04T05:06:07Z');
	utimesSync(join(repo.site, 'src', 'content', 'docs', 'draft.mdx'), when, when);
	const dates = await repo.dates();
	assert.equal(day(dates, 'draft.mdx'), '2026-03-04');
	assert.throws(() => dates.dateOf('src/content/docs/missing.mdx'), /missing\.mdx is not a file/);
});

test('the ignore list takes full SHAs only, and only of commits that changed a page', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	const first = repo.commit(1);
	writeFileSync(join(repo.site, 'notes.txt'), 'not content\n');
	const elsewhere = repo.commit(2);

	repo.ignore(first.slice(0, 9));
	assert.throws(() => readIgnoreRevs(join(repo.site, 'date-ignore-revs.txt')), /is not a full 40-character commit SHA/);

	repo.ignore(elsewhere);
	await assert.rejects(repo.dates(), new RegExp(`lists ${elsewhere}, which changed no page`));
});

test('a git failure fails instead of leaving the dates empty', async (t) => {
	const root = mkdtempSync(join(tmpdir(), 'content-dates-'));
	t.after(() => rmSync(root, { recursive: true, force: true }));
	const site = join(root, 'site');
	mkdirSync(join(site, 'src', 'content', 'docs'), { recursive: true });
	writeFileSync(join(site, 'src', 'content', 'docs', 'a.mdx'), page());
	// GIT_CEILING_DIRECTORIES keeps git from finding a repository above the
	// temporary directory, so this is a site with no history at all.
	process.env.GIT_CEILING_DIRECTORIES = root;
	t.after(() => delete process.env.GIT_CEILING_DIRECTORIES);
	await assert.rejects(
		loadContentDates({ siteRoot: site }),
		/is not in a git clone.*Build the site from a clone with its full history.*not from an archive.*git rev-parse --show-toplevel failed/s,
	);
});

test('a shallow clone fails instead of dating every page by its oldest fetched commit', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.commit(1);
	repo.write('a.mdx', page({ body: 'Later.\n' }));
	repo.commit(2);
	const clone = join(repo.root, 'shallow');
	const ran = spawnSync('git', ['clone', '-q', '--depth', '1', `file://${repo.work}`, clone], {
		env: repo.env,
		encoding: 'utf8',
	});
	assert.equal(ran.status, 0, ran.stderr);
	await assert.rejects(loadContentDates({ siteRoot: join(clone, 'site') }), /this clone is shallow/);
});

test('a blobless clone fetches the page versions it needs in batches, never one by one', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.write('b.mdx', page({ title: 'B' }));
	repo.commit(1);
	repo.write('a.mdx', page({ body: 'Edited.\n' }));
	repo.commit(2);
	repo.write('a.mdx', page({ description: 'Described.', body: 'Edited.\n' }));
	repo.write('b.mdx', page({ title: 'B', description: 'Described.' }));
	repo.commit(3);
	repo.git('config', 'uploadpack.allowFilter', 'true');
	repo.git('config', 'uploadpack.allowAnySHA1InWant', 'true');

	const clone = join(repo.root, 'blobless');
	const ran = spawnSync('git', ['clone', '-q', '--filter=blob:none', `file://${repo.work}`, clone], {
		env: repo.env,
		encoding: 'utf8',
	});
	assert.equal(ran.status, 0, ran.stderr);
	const missing = (oid) =>
		spawnSync('git', ['cat-file', '-e', oid], {
			cwd: clone,
			env: { ...repo.env, GIT_NO_LAZY_FETCH: '1' },
		}).status !== 0;
	const oldA = repo.git('rev-parse', 'HEAD~2:site/src/content/docs/a.mdx');
	assert.ok(missing(oldA), 'the clone starts without the first version of a.mdx');

	// Each fetch from the promisor remote, batched or lazy, leaves one pack
	// marked `.promisor`. The dates read the old versions with lazy fetching
	// switched off, so they come from one fetch per round or not at all; a
	// read that let git fetch each missing version on demand, or that fetched
	// them one per request, would leave a pack per version instead. Each round
	// of this history has a version to fetch: the first the two versions
	// before the description-only commit, the second the first a.mdx.
	const packs = () =>
		readdirSync(join(clone, '.git', 'objects', 'pack')).filter((name) => name.endsWith('.promisor')).length;
	const before = packs();
	const dates = await loadContentDates({ siteRoot: join(clone, 'site') });
	assert.equal(day(dates, 'a.mdx'), '2026-01-02');
	assert.equal(day(dates, 'b.mdx'), '2026-01-01');
	assert.ok(!missing(oldA), 'the version that decided the date was fetched');
	assert.equal(dates.rounds, 2);
	assert.equal(packs() - before, dates.rounds, 'one fetch per round, and no version fetched alone');
});

test('the dates are read once for a site, so a second load and every page\'s date start no process', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.write('b.mdx', page({ title: 'B' }));
	repo.commit(1);
	repo.write('a.mdx', page({ description: 'Described.' }));
	repo.commit(2);
	// A git first on the PATH that notes each run and hands it to the real one,
	// so what is counted is processes, whichever call of the module started them.
	const shims = join(repo.root, 'shims');
	mkdirSync(shims);
	const real = spawnSync('sh', ['-c', 'command -v git'], { encoding: 'utf8' }).stdout.trim();
	const log = join(shims, 'calls');
	writeFileSync(log, '');
	writeFileSync(join(shims, 'git'), `#!/bin/sh\nprintf '%s\\n' "$*" >> '${log}'\nexec '${real}' "$@"\n`);
	chmodSync(join(shims, 'git'), 0o755);
	const path = process.env.PATH;
	process.env.PATH = `${shims}${delimiter}${path}`;
	t.after(() => {
		process.env.PATH = path;
	});
	const calls = () => readFileSync(log, 'utf8').split('\n').filter(Boolean).length;

	const first = await loadContentDates({ siteRoot: repo.site });
	const reading = calls();
	assert.ok(reading > 0, 'the count sees the git the dates are read with');
	for (let i = 0; i < 50; i += 1) {
		const again = await loadContentDates({ siteRoot: repo.site });
		assert.equal(again, first, 'every page gets the one reading');
		assert.equal(day(again, i % 2 ? 'a.mdx' : 'b.mdx'), '2026-01-01');
	}
	assert.equal(calls(), reading, 'no page after the first starts a process');
});

// --- Pages built from other files ----------------------------------------

test('a page is dated by a source that its description-only commit also changed', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.write('b.mdx', page());
	repo.writeFile('site/src/data/table.json', '[1]\n');
	repo.commit(1);
	// The page's own change is to its description; what it shows changed in
	// the table it renders, in the same commit.
	repo.write('a.mdx', page({ description: 'Now with two rows.' }));
	repo.write('b.mdx', page({ description: 'Now with two rows.' }));
	repo.writeFile('site/src/data/table.json', '[1, 2]\n');
	repo.commit(2);
	repo.sources({ pages: ['site/src/content/docs/a.mdx'], sources: ['site/src/data/table.json'] });
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-02', 'the page that renders the table');
	assert.equal(day(dates, 'b.mdx'), '2026-01-01', 'a page that does not');
	assert.equal(dates.sourced, 1);
	assert.equal(dates.raised, 1);
});

test('a data source gives the commit that last changed it, and a path no entry names as a source fails', async (t) => {
	const repo = repository(t);
	repo.write('report.mdx', page());
	repo.writeFile('docs/report.json', '{"rows": 1}\n');
	const first = repo.commit(1);
	repo.writeFile('docs/report.json', '{"rows": 2}\n');
	const second = repo.commit(2);
	// A later commit to the page alone leaves the data's commit where it was.
	repo.write('report.mdx', page({ body: 'Rewritten.\n' }));
	repo.commit(3);
	repo.sources({ pages: ['site/src/content/docs/report.mdx'], sources: ['docs/report.json'] });
	const dates = await repo.dates();
	const commit = dates.sourceCommit('docs/report.json');
	assert.notEqual(second, first);
	assert.equal(commit.sha, second, 'the commit that last changed the data');
	assert.equal(isoDay(commit.date), '2026-01-02');
	assert.equal(day(dates, 'report.mdx'), '2026-01-03', 'the page is dated by its own change');
	// The report page names the commit of the data it renders; a file no entry
	// lists has no commit read for it, and asking for one is a mistake to say.
	assert.throws(() => dates.sourceCommit('docs/other.json'), /docs\/other\.json is no source date-sources\.json names/);
	assert.throws(() => dates.sourceCommit('site/src/content/docs/report.mdx'), /is no source/);
});

test('a later commit that changed only a source moves the page, and an earlier one does not', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.write('b.mdx', page());
	repo.writeFile('site/src/components/Table.astro', '<table />\n');
	repo.commit(1);
	repo.write('a.mdx', page({ body: 'Rewritten.\n' }));
	repo.write('b.mdx', page({ body: 'Rewritten.\n' }));
	repo.commit(2);
	repo.writeFile('site/src/components/Table.astro', '<table class="wide" />\n');
	repo.commit(3);
	repo.write('b.mdx', page({ body: 'Rewritten again.\n' }));
	repo.commit(4);
	repo.sources({
		pages: ['site/src/content/docs/a.mdx', 'site/src/content/docs/b.mdx'],
		sources: ['site/src/components/'],
	});
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-03', 'the component changed after the page');
	assert.equal(day(dates, 'b.mdx'), '2026-01-04', 'the page changed after the component');
});

test('a count moves the page only with a commit that changed how many files there are', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.writeFile('site/fiches/one.pdf', 'one\n');
	repo.writeFile('site/fiches/one.txt', 'not counted\n');
	repo.commit(1);
	repo.writeFile('site/fiches/two.pdf', 'two\n');
	repo.commit(2, 'a fiche more: the count changes');
	repo.writeFile('site/fiches/one.pdf', 'one, redrawn\n');
	repo.commit(3, 'a fiche redrawn: the count stays');
	repo.git('mv', 'site/fiches/two.pdf', 'site/fiches/deux.pdf');
	repo.commit(4, 'a fiche renamed: the count stays');
	repo.writeFile('site/fiches/three.txt', 'not counted either\n');
	repo.commit(5, 'a file that is not counted');
	repo.sources({ pages: ['site/src/content/docs/a.mdx'], counts: { fiches: [':(glob)site/fiches/*.pdf'] } });
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-02');
});

test('a count of lines moves the page only with a commit that changed how many lines match', async (t) => {
	const repo = repository(t);
	const registry = (...entries) => ['# Errata', '', ...entries.flatMap((entry) => [`## ${entry}`, '', 'What the source prints.', ''])].join('\n');
	repo.write('a.mdx', page());
	repo.write('b.mdx', page());
	repo.writeFile('docs/ERRATA.md', registry('One', 'Two'));
	repo.commit(1);
	repo.writeFile('docs/ERRATA.md', registry('One', 'Two', 'Three'));
	repo.commit(2, 'an entry more: the count changes');
	repo.writeFile('docs/ERRATA.md', registry('One', 'Two', 'Three').replace('What the source prints.', 'What the source\nprints.'));
	repo.commit(3, 'a line rewrapped inside an entry: the count stays');
	repo.writeFile('docs/ERRATA.md', registry('Uno', 'Two', 'Three'));
	repo.commit(4, 'an entry retitled: the count stays');
	repo.writeFile('docs/ERRATA.md', `${registry('Uno', 'Two', 'Three')}\n### A subsection\n\n##Not a heading\n`);
	repo.commit(5, 'lines the pattern does not match');
	repo.sources({ pages: ['site/src/content/docs/a.mdx'], counts: { errataEntries: { file: 'docs/ERRATA.md', lines: '^## .+$' } } });
	repo.commit(6, 'the list, for the clone below');
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-02', 'the commit that added an entry');
	assert.equal(day(dates, 'b.mdx'), '2026-01-01', 'a page that does not show the count');

	// The docs job's clone has no old version of the file: they are fetched
	// newest first, one request per round, each round asking for twice as many
	// commits as the last (here the newest, then the two before it, then the
	// one that added the entry), never one version at a time.
	repo.git('config', 'uploadpack.allowFilter', 'true');
	repo.git('config', 'uploadpack.allowAnySHA1InWant', 'true');
	const clone = join(repo.root, 'blobless');
	const ran = spawnSync('git', ['clone', '-q', '--filter=blob:none', `file://${repo.work}`, clone], { env: repo.env, encoding: 'utf8' });
	assert.equal(ran.status, 0, ran.stderr);
	const packs = () => readdirSync(join(clone, '.git', 'objects', 'pack')).filter((name) => name.endsWith('.promisor')).length;
	const before = packs();
	const fromClone = await loadContentDates({ siteRoot: join(clone, 'site') });
	assert.equal(day(fromClone, 'a.mdx'), '2026-01-02');
	assert.equal(packs() - before, 3, 'one fetch per round');
});

/** What the index of fiches reads off a guide: the declaration of each fiche it shows. */
const FICHE = '<ReportPreview\\b[^>]*?/>';
/** A guide that shows one fiche under `title`, with `more` after it. */
const guide = (title, more = '') =>
	page({ body: `The text.\n\n<ReportPreview\n\tname="one"\n\ttitle="${title}"\n\tdescription="One page."\n/>\n${more}` });
/** The English guides and nothing under es/, as the English index reads them. */
const ENGLISH_GUIDES = [':(glob)site/src/content/docs/**/*.mdx', ':(exclude,glob)site/src/content/docs/es/**'];

test('a text moves the page only with a commit that changed one of its matches', async (t) => {
	const repo = repository(t);
	repo.write('reports.mdx', page({ title: 'Fiches' }));
	repo.write('signals/guide.mdx', guide('First title'));
	repo.write('es/signals/guide.mdx', guide('Primer título'));
	repo.commit(1);
	repo.write('signals/guide.mdx', guide('Second title'));
	repo.commit(2, 'the title the index prints: the page moves');
	repo.write('signals/guide.mdx', guide('Second title', '\nA paragraph more.\n'));
	repo.commit(3, 'the guide changes outside its fiche: the page stays');
	repo.write('signals/guide.mdx', guide('Second title', '\nA paragraph more.\n').replace('\n\tdescription', ' description'));
	repo.commit(4, 'the declaration rewrapped: the page stays');
	repo.write('es/signals/guide.mdx', guide('Segundo título'));
	repo.commit(5, 'a guide the text leaves out');
	repo.sources({ pages: ['site/src/content/docs/reports.mdx'], texts: { reportsByArea: { files: ENGLISH_GUIDES, pattern: FICHE } } });
	repo.commit(6, 'the list, for the clone below');
	const dates = await repo.dates();
	assert.equal(day(dates, 'reports.mdx'), '2026-01-02', 'the commit that retitled the fiche');
	assert.equal(day(dates, 'signals/guide.mdx'), '2026-01-04', 'the guide keeps its own date');

	// The docs job's clone has no old version of a guide: they are fetched as
	// a count of lines fetches them, in rounds, and the date is the same.
	repo.git('config', 'uploadpack.allowFilter', 'true');
	repo.git('config', 'uploadpack.allowAnySHA1InWant', 'true');
	const clone = join(repo.root, 'blobless');
	const ran = spawnSync('git', ['clone', '-q', '--filter=blob:none', `file://${repo.work}`, clone], { env: repo.env, encoding: 'utf8' });
	assert.equal(ran.status, 0, ran.stderr);
	const fromClone = await loadContentDates({ siteRoot: join(clone, 'site') });
	assert.equal(day(fromClone, 'reports.mdx'), '2026-01-02');
});

test('a guide moved to another folder, or a fiche added or taken out, moves the page that shows its text', async (t) => {
	for (const [change, expected] of [
		[(repo) => repo.move('signals/guide.mdx', 'vibration/guide.mdx'), 'a guide moved'],
		[(repo) => repo.write('signals/other.mdx', guide('Another fiche')), 'a fiche added'],
		[(repo) => repo.write('signals/guide.mdx', page()), 'a fiche taken out'],
	]) {
		const repo = repository(t);
		repo.write('reports.mdx', page({ title: 'Fiches' }));
		repo.write('signals/guide.mdx', guide('A title'));
		repo.sources({ pages: ['site/src/content/docs/reports.mdx'], texts: { reportsByArea: { files: ENGLISH_GUIDES, pattern: FICHE } } });
		repo.commit(1);
		change(repo);
		repo.commit(2, expected);
		assert.equal(day(await repo.dates(), 'reports.mdx'), '2026-01-02', expected);
	}
});

test('a commit to the report moves a page only once the line is drawn, and only when it changed the line that page shows', async (t) => {
	const repo = repository(t);
	const standard = (designation, year) => ({
		type: 'standard',
		organization: 'International Organization for Standardization',
		year,
		title: `Acoustics, ${designation}`,
		designation,
	});
	// JSON is YAML, so the references are written as JSON.
	const cites = (...refs) => page({ extra: [`references: ${JSON.stringify(refs)}`] });
	const check = (id, domain, designation, edition, extra = {}) => ({
		id,
		domain,
		...extra,
		reference: { documents: [{ kind: 'standard', designation, edition }] },
	});
	const report = (checks, titles = { d: 'Domain D', e: 'Domain E' }, topics = {}) =>
		`${JSON.stringify({ domains: Object.entries(titles).map(([id, title]) => ({ id, title, ...(topics[id] ? { topic: topics[id] } : {}) })), checks }, null, 1)}\n`;
	const one = check('d/1', 'd', 'ISO 1', '2000');
	const two = check('e/1', 'e', 'ISO 2', '2010');
	repo.write('a.mdx', cites(standard('ISO 1:2000', 2000)));
	repo.write('b.mdx', cites(standard('ISO 2:2010', 2010)));
	repo.write('c.mdx', page());
	repo.writeFile('docs/report.json', report([one, two]));
	repo.commit(1);
	repo.writeFile('docs/report.json', report([one, check('d/2', 'd', 'ISO 1', '2000'), two]));
	repo.commit(2, "a check more for a's standard, before any page shows a line: no page moves");
	repo.writeFile('site/src/components/VerifiedBy.astro', '<p data-verified-by />\n');
	repo.commit(3, 'the line is drawn from here on');
	const three = check('e/2', 'e', 'ISO 2', '2010');
	repo.writeFile('docs/report.json', report([one, check('d/2', 'd', 'ISO 1', '2000'), two, three]));
	repo.commit(4, "a check more for b's standard: b's line changes");
	repo.writeFile('docs/report.json', report([one, check('d/2', 'd', 'ISO 1', '2000', { computed: 1 }), two, three]));
	repo.commit(5, 'a value changes: no line does');
	repo.writeFile('docs/report.json', report([one, check('d/2', 'd', 'ISO 1', '2000', { computed: 1 }), two, three], { d: 'Renamed D', e: 'Domain E' }));
	repo.commit(6, "a's domain is renamed: a's line names it");
	const renamed = [one, check('d/2', 'd', 'ISO 1', '2000', { computed: 1 }), two, three];
	repo.writeFile('docs/report.json', report(renamed, { d: 'Renamed D', e: 'Domain E' }, { d: 'signals' }));
	repo.commit(7, "a's domain is filed under a topic: a's line links the topic's page");
	repo.writeFile('docs/report.json', report(renamed, { d: 'Renamed D', e: 'Domain E' }, { d: 'filters' }));
	repo.commit(8, "a's domain moves to another topic, nothing else changes: a's line links that topic's page");
	repo.sources({
		pages: ['site/src/content/docs/'],
		counts: { verifiedBy: { report: 'docs/report.json', drawnBy: 'site/src/components/VerifiedBy.astro' } },
	});
	repo.commit(9, 'the list, for the clone below');
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-08', 'the commit that moved the domain its line links to another topic');
	assert.equal(day(dates, 'b.mdx'), '2026-01-04', 'the commit that added a check of its standard, and not the later ones');
	assert.equal(day(dates, 'c.mdx'), '2026-01-01', 'a page with no line');

	// The docs job's clone has no old version of the report: they are fetched
	// newest first, in doubling rounds, and only as far as a page is left.
	repo.git('config', 'uploadpack.allowFilter', 'true');
	repo.git('config', 'uploadpack.allowAnySHA1InWant', 'true');
	const clone = join(repo.root, 'blobless');
	const ran = spawnSync('git', ['clone', '-q', '--filter=blob:none', `file://${repo.work}`, clone], { env: repo.env, encoding: 'utf8' });
	assert.equal(ran.status, 0, ran.stderr);
	const fromClone = await loadContentDates({ siteRoot: join(clone, 'site') });
	assert.equal(day(fromClone, 'a.mdx'), '2026-01-08');
	assert.equal(day(fromClone, 'b.mdx'), '2026-01-04');
});

test('the commits to the report read for the line are those made after the component in the history, whatever their dates', async (t) => {
	// A rebase writes a run of commits in one second, and a kept date can put
	// a commit before its parent: the place in the history says which commits
	// came after the line was drawn, and the date does not.
	const standard = (designation, year) => ({
		type: 'standard',
		organization: 'International Organization for Standardization',
		year,
		title: `Acoustics, ${designation}`,
		designation,
	});
	const cites = (...refs) => page({ extra: [`references: ${JSON.stringify(refs)}`] });
	const check = (id, designation, edition) => ({ id, domain: 'd', reference: { documents: [{ kind: 'standard', designation, edition }] } });
	const report = (checks) => `${JSON.stringify({ domains: [{ id: 'd', title: 'Domain D' }], checks }, null, 1)}\n`;
	const one = check('d/1', 'ISO 1', '2000');
	const counts = { verifiedBy: { report: 'docs/report.json', drawnBy: 'site/src/components/VerifiedBy.astro' } };
	const dated = {};
	for (const order of ['after', 'before']) {
		const repo = repository(t);
		repo.write('a.mdx', cites(standard('ISO 1:2000', 2000)));
		repo.writeFile('docs/report.json', report([one]));
		repo.sources({ pages: ['site/src/content/docs/'], counts });
		repo.commit(1);
		const line = () => repo.writeFile('site/src/components/VerifiedBy.astro', '<p data-verified-by />\n');
		const more = () => repo.writeFile('docs/report.json', report([one, check('d/2', 'ISO 1', '2000')]));
		if (order === 'after') {
			line();
			repo.commit(3, 'the line is drawn from here on');
			more();
			repo.commit(3, "a check more for a's standard in the same second: a's line changes");
		} else {
			more();
			repo.commit(5, "a check more for a's standard, before the line is drawn, dated later than the commit after it");
			line();
			repo.commit(3, 'the line is drawn from here on');
		}
		dated[order] = day(await repo.dates(), 'a.mdx');
	}
	assert.deepEqual(dated, { after: '2026-01-03', before: '2026-01-01' });
});

test('a report commit dated after the commits above it still dates the page whose line it changed', async (t) => {
	const standard = { type: 'standard', organization: 'International Organization for Standardization', year: 2000, title: 'Acoustics, ISO 1:2000', designation: 'ISO 1:2000' };
	const check = (id, extra = {}) => ({ id, domain: 'd', ...extra, reference: { documents: [{ kind: 'standard', designation: 'ISO 1', edition: '2000' }] } });
	const report = (checks) => `${JSON.stringify({ domains: [{ id: 'd', title: 'Domain D' }], checks }, null, 1)}\n`;
	const repo = repository(t);
	repo.write('a.mdx', page({ extra: [`references: ${JSON.stringify([standard])}`] }));
	repo.writeFile('docs/report.json', report([check('d/1')]));
	repo.sources({ pages: ['site/src/content/docs/'], counts: { verifiedBy: { report: 'docs/report.json', drawnBy: 'site/src/components/VerifiedBy.astro' } } });
	repo.commit(1);
	repo.writeFile('site/src/components/VerifiedBy.astro', '<p data-verified-by />\n');
	repo.commit(2, 'the line is drawn from here on');
	repo.writeFile('docs/report.json', report([check('d/1'), check('d/2')]));
	repo.commit(5, "a check more: a's line changes");
	repo.write('a.mdx', page({ extra: [`references: ${JSON.stringify([standard])}`], body: 'The text, edited.\n' }));
	repo.commit(4, 'a edited, dated before its parent');
	repo.writeFile('docs/report.json', report([check('d/1'), check('d/2', { computed: 1 })]));
	repo.commit(3, 'a value changes: no line does');
	assert.equal(day(await repo.dates(), 'a.mdx'), '2026-01-05');
});

/** A tree with an errata registry of two pages, two guides and a page that implements nothing, and what the tests below change in it. */
const REGISTRY = {
	standard: (designation) => ({
		type: 'standard',
		organization: 'International Organization for Standardization',
		year: Number(designation.slice(-4)),
		title: `Acoustics, ${designation}`,
		designation,
	}),
	guide: (title, ...designations) => page({ title, extra: [`references: ${JSON.stringify(designations.map(REGISTRY.standard))}`] }),
	errata: (title, ...works) => page({ title, extra: [`corrects: ${JSON.stringify(works)}`] }),
	counts: {
		errataLinks: {
			registry: ['site/src/content/docs/reference/errata/', 'site/src/content/docs/es/reference/errata/'],
			pages: ['site/src/content/docs/', ':(exclude)site/src/content/docs/reference/api/'],
			drawnBy: 'site/src/components/ErrataLinks.astro',
		},
	},
	component: (repo) => repo.writeFile('site/src/components/ErrataLinks.astro', '<p data-recorded-errata />\n'),
	write(repo) {
		const { guide, errata, counts } = REGISTRY;
		for (const prefix of ['', 'es/']) {
			repo.write(`${prefix}a.mdx`, guide('A', 'ISO 1:2000'));
			repo.write(`${prefix}b.mdx`, guide('B', 'ISO 2:2010'));
			repo.write(`${prefix}c.mdx`, page({ title: 'C' }));
			repo.write(`${prefix}reference/errata/iso-1.md`, errata('Errata in ISO 1', 'std-iso-1-2000'));
			repo.write(`${prefix}reference/errata/iso-2.md`, errata('Errata in ISO 2', 'std-iso-2-2000'));
		}
		repo.sources({ pages: ['site/src/content/docs/'], counts });
	},
	/** The dates as the history stands: a site root is read once, so each reading has a clone of its own. */
	async dates(repo, ...options) {
		const clone = mkdtempSync(join(repo.root, 'clone-'));
		const ran = spawnSync('git', ['clone', '-q', ...options, `file://${repo.work}`, clone], { env: repo.env, encoding: 'utf8' });
		assert.equal(ran.status, 0, ran.stderr);
		return loadContentDates({ siteRoot: join(clone, 'site') });
	},
};

test('a commit to an errata page moves the guides of a document it began to correct, and a commit to a guide the errata pages whose line it changed', async (t) => {
	const { guide, errata } = REGISTRY;
	const repo = repository(t);
	REGISTRY.write(repo);
	repo.commit(1);
	repo.write('reference/errata/iso-2.md', errata('Errata in ISO 2', 'std-iso-2-2000', 'std-iso-9-2000'));
	repo.commit(2, 'a document more, before any page shows a line: no page moves');
	REGISTRY.component(repo);
	repo.commit(3, 'the line is drawn from here on, and dates no page');
	const dated = async (...options) => {
		const dates = await REGISTRY.dates(repo, ...options);
		return Object.fromEntries(
			['a.mdx', 'b.mdx', 'c.mdx', 'reference/errata/iso-1.md', 'reference/errata/iso-2.md', 'es/a.mdx', 'es/b.mdx', 'es/reference/errata/iso-2.md'].map(
				(path) => [path, Number(day(dates, path).slice(-2))],
			),
		);
	};
	const start = { 'a.mdx': 1, 'b.mdx': 1, 'c.mdx': 1, 'reference/errata/iso-1.md': 1, 'reference/errata/iso-2.md': 1, 'es/a.mdx': 1, 'es/b.mdx': 1, 'es/reference/errata/iso-2.md': 1 };
	assert.deepEqual(await dated(), start, 'adding the component redates no page');

	// The guide implements the 2010 edition, and the registry corrected the 2000 one until now.
	repo.write('reference/errata/iso-2.md', errata('Errata in ISO 2', 'std-iso-2-2000', 'std-iso-9-2000', 'std-iso-2-2010'));
	repo.commit(4, "an erratum of b's edition: b's line begins, and the errata page's with it");
	// The errata page's own text did not change (`corrects` is read by machines), and neither did what b implements.
	assert.deepEqual(await dated(), { ...start, 'b.mdx': 4 });

	repo.write('c.mdx', guide('C', 'ISO 2:2010'));
	repo.commit(5, 'c implements ISO 2: the line of its errata page names one page more, and b keeps its own');
	assert.deepEqual(await dated(), { ...start, 'b.mdx': 4, 'c.mdx': 5, 'reference/errata/iso-2.md': 5 });

	repo.write('b.mdx', page({ title: 'B', extra: [`references: ${JSON.stringify([REGISTRY.standard('ISO 2:2010')])}`], body: 'The text, edited.\n' }));
	repo.commit(6, "b's text changes: no line does");
	assert.deepEqual(await dated(), { ...start, 'b.mdx': 6, 'c.mdx': 5, 'reference/errata/iso-2.md': 5 });

	repo.write('es/b.mdx', guide('Otro título', 'ISO 2:2010'));
	repo.commit(7, "a title, which names b in no line of the Spanish errata page: it does not correct the edition b implements");
	assert.deepEqual(await dated(), { ...start, 'b.mdx': 6, 'c.mdx': 5, 'reference/errata/iso-2.md': 5 });

	repo.write('a.mdx', guide('Another title', 'ISO 1:2000'));
	repo.commit(8, "a's title, which dates no page of its own and is what the line of ISO 1 names it by");
	assert.deepEqual(await dated(), { ...start, 'b.mdx': 6, 'c.mdx': 5, 'reference/errata/iso-1.md': 8, 'reference/errata/iso-2.md': 5 });

	repo.write('reference/errata/iso-1.md', errata('Errata in ISO 1', 'std-iso-1-2000').replace('The text.', 'The text, and another entry.'));
	repo.commit(9, "an entry more on a document it corrected already: the errata page's own text, and no guide's line");
	const last = { ...start, 'b.mdx': 6, 'c.mdx': 5, 'reference/errata/iso-1.md': 9, 'reference/errata/iso-2.md': 5 };
	assert.deepEqual(await dated(), last);

	// The docs job's clone has no old version of any page: they are fetched
	// newest first, and only as far as a page is left.
	repo.git('config', 'uploadpack.allowFilter', 'true');
	repo.git('config', 'uploadpack.allowAnySHA1InWant', 'true');
	assert.deepEqual(await dated('--filter=blob:none'), last);
});

test('a document an errata page corrects also moves its guides only where no page corrects it as its own', async (t) => {
	const { guide, errata } = REGISTRY;
	const repo = repository(t);
	REGISTRY.write(repo);
	repo.write('c.mdx', guide('C', 'ISO 2:2000'));
	REGISTRY.component(repo);
	repo.commit(1);
	const also = (...works) => errata('Errata in ISO 1', 'std-iso-1-2000').replace('corrects:', `correctsAlso: ${JSON.stringify(works)}\ncorrects:`);
	repo.write('reference/errata/iso-1.md', also('std-iso-2-2010'));
	repo.commit(2, "ISO 2:2010 prints a defect of ISO 1 too, and no page corrects it as its own: b's line begins");
	repo.write('reference/errata/iso-1.md', also('std-iso-2-2010', 'std-iso-2-2000'));
	repo.commit(3, "ISO 2:2000 prints it too, and the page of ISO 2 corrects it: c's line still leads there");
	const dates = await REGISTRY.dates(repo);
	assert.deepEqual(
		Object.fromEntries(['a.mdx', 'b.mdx', 'c.mdx', 'reference/errata/iso-1.md', 'reference/errata/iso-2.md', 'es/b.mdx'].map((path) => [path, Number(day(dates, path).slice(-2))])),
		{ 'a.mdx': 1, 'b.mdx': 2, 'c.mdx': 1, 'reference/errata/iso-1.md': 1, 'reference/errata/iso-2.md': 1, 'es/b.mdx': 1 },
	);
});

test("an errata page taken out, or a document only cited, moves the guide whose line ends, and a merge dates no page by the side it left behind", async (t) => {
	const { guide, errata } = REGISTRY;
	const repo = repository(t);
	REGISTRY.write(repo);
	REGISTRY.component(repo);
	repo.commit(1);
	repo.git('checkout', '-q', '-b', 'side');
	repo.write('reference/errata/iso-2.md', errata('Errata in ISO 2', 'std-iso-2-2010'));
	repo.commit(2, "an erratum of b's edition, on a branch");
	repo.git('checkout', '-q', 'main');
	repo.write('c.mdx', page({ title: 'C', body: 'Another text.\n' }));
	repo.commit(3);
	repo.git('merge', '-q', '--no-ff', '-s', 'ours', '--no-commit', 'side');
	repo.commit(4, 'a merge that keeps main as it was');
	let dates = await REGISTRY.dates(repo);
	assert.equal(day(dates, 'b.mdx'), '2026-01-01', 'the erratum the merge left behind is on no page');
	repo.git('rm', '-q', 'site/src/content/docs/reference/errata/iso-1.md');
	repo.commit(5, "the errata page of a's document goes, and a's line with it");
	dates = await REGISTRY.dates(repo);
	assert.equal(day(dates, 'a.mdx'), '2026-01-05');
	assert.equal(day(dates, 'es/a.mdx'), '2026-01-01', 'the Spanish line stands');
	repo.write('es/a.mdx', guide('A', 'ISO 1:2000').replace('"designation"', '"implemented":false,"designation"'));
	repo.commit(6, 'the Spanish guide only cites the document now: its own text, and the line of the errata page');
	dates = await REGISTRY.dates(repo);
	assert.equal(day(dates, 'es/reference/errata/iso-1.md'), '2026-01-06');
});

test('a directory of the content tree stands for its pages, each dated by the page rule', async (t) => {
	const repo = repository(t);
	repo.write('errata/index.mdx', page({ title: 'Errata' }));
	repo.write('errata/iso-1.md', page({ title: 'ISO 1' }));
	repo.write('errata/iso-2.md', page({ title: 'ISO 2' }));
	repo.commit(1);
	repo.write('errata/iso-2.md', page({ title: 'ISO 2', body: 'A new entry.\n' }));
	repo.commit(2);
	repo.write('errata/iso-1.md', page({ title: 'ISO 1', description: 'Cut to 160 characters.' }));
	repo.commit(3);
	repo.sources({
		pages: ['site/src/content/docs/errata/index.mdx'],
		sources: ['site/src/content/docs/errata/'],
	});
	const dates = await repo.dates();
	assert.equal(day(dates, 'errata/index.mdx'), '2026-01-02', 'the newest entry, not the newest description');
	assert.equal(day(dates, 'errata/iso-1.md'), '2026-01-01', 'a listed page is no source of the others');
});

test('a page, a source or a count that HEAD does not have fails the build', async (t) => {
	const cases = [
		[{ pages: ['site/src/content/docs/gone.mdx'], sources: ['site/src/data/table.json'] }, /the page\(s\) site\/src\/content\/docs\/gone\.mdx, which HEAD does not have/],
		[{ pages: ['site/src/content/docs/a.mdx'], sources: ['site/src/data/renamed.json'] }, /the source site\/src\/data\/renamed\.json, which HEAD does not have/],
		[{ pages: ['site/src/content/docs/a.mdx'], counts: { fiches: [':(glob)site/fiches/*.pdf'] } }, /the counted files :\(glob\)site\/fiches\/\*\.pdf, which HEAD does not have/],
		[{ pages: ['site/src/content/docs/a.mdx'], counts: { entries: { file: 'docs/GONE.md', lines: '^## ' } } }, /the counted file docs\/GONE\.md, which HEAD does not have/],
		[{ pages: ['site/src/content/docs/a.mdx'], texts: { shown: { files: [':(glob)site/guides/*.mdx'], pattern: 'x' } } }, /the files of the text :\(glob\)site\/guides\/\*\.mdx, which HEAD does not have/],
		[{ pages: ['site/src/data/table.json'], sources: ['site/src/data/table.json'] }, /as a page, and pages are under site\/src\/content\/docs\//],
	];
	for (const [entry, message] of cases) {
		const repo = repository(t);
		repo.write('a.mdx', page());
		repo.writeFile('site/src/data/table.json', '[1]\n');
		repo.commit(1);
		repo.sources(entry);
		await assert.rejects(repo.dates(), message);
	}
});

test('date-sources.json takes paths from the repository root, and an entry with pages and sources', (t) => {
	const root = mkdtempSync(join(tmpdir(), 'content-dates-'));
	t.after(() => rmSync(root, { recursive: true, force: true }));
	const file = join(root, DATE_SOURCES);
	const read = (data) => {
		writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data));
		return () => readDateSources(file);
	};
	const pages = ['site/src/content/docs/a.mdx'];
	assert.deepEqual(readDateSources(join(root, 'none.json')), [], 'no file, no sources');
	assert.deepEqual(read({ _comment: 'a note', entries: [{ _why: 'a note', pages, sources: ['docs/a.json'] }] })(), [
		{ pages, sources: ['docs/a.json'], counts: {}, texts: {} },
	]);
	assert.throws(read('{ not json'), /date-sources\.json: /);
	assert.throws(read({ pages }), /no "entries" list/);
	assert.throws(read({ entries: [{ pages, sources: ['a'], source: ['b'] }] }), /entry 1: unknown key\(s\) source/);
	assert.throws(read({ entries: [{ pages, sources: ['../outside.json'] }] }), /"sources" takes paths from the repository root, not "\.\.\/outside\.json"/);
	assert.throws(read({ entries: [{ pages, sources: [':(glob)*.json'] }] }), /"sources" takes paths/);
	assert.throws(read({ entries: [{ pages, counts: [['a/']] }] }), /"counts" maps the name of each number/);
	assert.throws(read({ entries: [{ pages, counts: { fiches: [] } }] }), /no pathspec for the count fiches/);
	const entries = { file: 'docs/ERRATA.md', lines: '^## .+$' };
	assert.deepEqual(read({ entries: [{ pages, counts: { entries } }] })(), [{ pages, sources: [], counts: { entries }, texts: {} }]);
	assert.throws(read({ entries: [{ pages, counts: { entries: { ...entries, file: 'docs/' } } }] }), /counts\.entries\.file names a file, not "docs\/"/);
	assert.throws(read({ entries: [{ pages, counts: { entries: { ...entries, file: '../ERRATA.md' } } }] }), /"counts\.entries\.file" takes paths from the repository root/);
	assert.throws(read({ entries: [{ pages, counts: { entries: { file: 'docs/ERRATA.md' } } }] }), /counts\.entries\.lines is the pattern of the lines it counts/);
	assert.throws(read({ entries: [{ pages, counts: { entries: { ...entries, lines: '(' } } }] }), /counts\.entries\.lines: Invalid regular expression/);
	assert.throws(read({ entries: [{ pages, counts: { entries: { ...entries, glob: '*' } } }] }), /unknown key\(s\) glob in counts\.entries/);
	const fiches = { files: [':(glob)site/src/content/docs/**/*.mdx'], pattern: '<ReportPreview\\b[^>]*?/>' };
	assert.deepEqual(read({ entries: [{ pages, texts: { fiches } }] })(), [{ pages, sources: [], counts: {}, texts: { fiches } }]);
	assert.throws(read({ entries: [{ pages, texts: [fiches] }] }), /"texts" maps the name of each text to its files and its pattern/);
	assert.throws(read({ entries: [{ pages, texts: { fiches: fiches.files } }] }), /texts\.fiches is \{ "files": pathspecs, "pattern": pattern \}/);
	assert.throws(read({ entries: [{ pages, texts: { fiches: { ...fiches, files: [] } } }] }), /no pathspec for the text fiches/);
	assert.throws(read({ entries: [{ pages, texts: { fiches: { ...fiches, files: ['../guides/'] } } }] }), /"texts\.fiches\.files" takes paths from the repository root or git pathspecs/);
	assert.throws(read({ entries: [{ pages, texts: { fiches: { files: fiches.files } } }] }), /texts\.fiches\.pattern is the pattern of the text it shows/);
	assert.throws(read({ entries: [{ pages, texts: { fiches: { ...fiches, pattern: '(' } } }] }), /texts\.fiches\.pattern: Invalid regular expression/);
	assert.throws(read({ entries: [{ pages, texts: { fiches: { ...fiches, lines: 'x' } } }] }), /unknown key\(s\) lines in texts\.fiches/);
	// The "Verified by" line: a report and the component that draws it, both files.
	const line = { report: 'docs/conformance.json', drawnBy: 'site/src/components/VerifiedBy.astro' };
	assert.deepEqual(read({ entries: [{ pages, counts: { line } }] })(), [{ pages, sources: [], counts: { line }, texts: {} }]);
	assert.throws(read({ entries: [{ pages, counts: { line: { report: line.report } } }] }), /counts\.line\.drawnBy is missing/);
	assert.throws(read({ entries: [{ pages, counts: { line: { ...line, report: 'docs/' } } }] }), /counts\.line\.report names a file, not "docs\/"/);
	assert.throws(read({ entries: [{ pages, counts: { line: { ...line, drawnBy: '../VerifiedBy.astro' } } }] }), /"counts\.line\.drawnBy" takes paths from the repository root/);
	assert.throws(read({ entries: [{ pages, counts: { line: { ...line, lines: '^x' } } }] }), /unknown key\(s\) lines in counts\.line/);
	// The line that joins a page to the errata registry: the registry's directories, the pages read against them and the component that draws it.
	const joined = { registry: ['site/src/content/docs/reference/errata/'], pages: ['site/src/content/docs/', ':(exclude)site/src/content/docs/api/'], drawnBy: 'site/src/components/ErrataLinks.astro' };
	assert.deepEqual(read({ entries: [{ pages, counts: { joined } }] })(), [{ pages, sources: [], counts: { joined }, texts: {} }]);
	assert.throws(read({ entries: [{ pages, counts: { joined: { ...joined, registry: ['docs/ERRATA.md'] } } }] }), /counts\.joined\.registry names directories, not "docs\/ERRATA\.md"/);
	assert.throws(read({ entries: [{ pages, counts: { joined: { ...joined, registry: [] } } }] }), /counts\.joined\.registry is missing/);
	assert.throws(read({ entries: [{ pages, counts: { joined: { registry: joined.registry, drawnBy: joined.drawnBy } } }] }), /counts\.joined\.pages is missing/);
	assert.throws(read({ entries: [{ pages, counts: { joined: { registry: joined.registry, pages: joined.pages } } }] }), /counts\.joined\.drawnBy is missing/);
	assert.throws(read({ entries: [{ pages, counts: { joined: { ...joined, lines: '^x' } } }] }), /unknown key\(s\) lines in counts\.joined/);
	assert.throws(read({ entries: [{ pages }] }), /entry 1 names no source/);
	assert.throws(read({ entries: [{ sources: ['a.json'] }] }), /entry 1 names no page/);
});

test('a count written over {topic} takes one directory per topic the navigation teaches', (t) => {
	const root = mkdtempSync(join(tmpdir(), 'content-dates-'));
	t.after(() => rmSync(root, { recursive: true, force: true }));
	const file = join(root, DATE_SOURCES);
	const index = ':(exclude,glob)site/src/content/docs/**/index.*';
	writeFileSync(
		file,
		JSON.stringify({
			entries: [{ pages: ['site/src/content/docs/index.mdx'], counts: { guides: ['site/src/content/docs/{topic}/', index] } }],
		}),
	);
	const guides = (options) => readDateSources(file, options)[0].counts.guides;
	assert.deepEqual(guides({ topics: ['signals', 'io'] }), [
		'site/src/content/docs/signals/',
		'site/src/content/docs/io/',
		index,
	]);
	// A topic added to the navigation is counted the day it is added, here and
	// in src/data/repo-stats.mjs alike, with no list of folders to keep.
	assert.deepEqual(guides(), [...domainIds.map((id) => `site/src/content/docs/${id}/`), index]);
	assert.throws(() => guides({ topics: [] }), /\{topic\} in counts\.guides, and the navigation teaches no topic/);
});

test('the day a page was published is its first commit\'s day in UTC, as the day it changed is', async (t) => {
	const repo = repository(t);
	repo.write('late.mdx', page());
	// Half past midnight in Madrid in summer is still the evening before in UTC.
	repo.commit('2026-07-02T00:30:00+02:00');
	const ran = spawnSync(
		process.execPath,
		[
			'--input-type=module',
			'-e',
			`import { firstPublished } from ${JSON.stringify(pathToFileURL(PAGE_DATES).href)};` +
				`console.log(firstPublished('src/content/docs/late.mdx'));`,
		],
		{ cwd: repo.site, env: repo.env, encoding: 'utf8' },
	);
	assert.equal(ran.status, 0, ran.stderr);
	assert.equal(ran.stdout.trim(), '2026-07-01');
	assert.equal(day(await repo.dates(), 'late.mdx'), '2026-07-01');
});

// --- Histories with merges ------------------------------------------------
//
// `git log` writes no change for a merge commit unless it is asked to, so a
// history read without asking sees a merge as a commit that changed nothing.
// Each test here makes a branch, commits on it and on main, and merges it with
// the merge left open, so that the merge commit holds a version of a file that
// neither of its parents holds: one it wrote itself, or the two sides joined.

/** A page whose body has two paragraphs far enough apart for git to join an edit of each. */
const twoParagraphs = (first, second, options = {}) =>
	page({ ...options, body: `${first}\n\nA line between.\n\nAnother line between.\n\nAnd a third.\n\n${second}\n` });

test('a page a merge commit adds is dated by the merge, and one the merge moves unchanged keeps its date', async (t) => {
	const repo = repository(t);
	repo.write('a.mdx', page());
	repo.write('moved.mdx', page({ title: 'Moved' }));
	repo.commit(1);
	repo.git('checkout', '-q', '-b', 'side');
	repo.write('b.mdx', page({ title: 'B' }));
	repo.commit(2, 'a page added on the side branch');
	repo.git('checkout', '-q', 'main');
	repo.write('a.mdx', page({ body: 'Edited on main.\n' }));
	repo.commit(3);
	repo.merge('side');
	repo.write('merged.mdx', page({ title: 'Written in the merge' }));
	repo.move('moved.mdx', 'here/moved.mdx');
	repo.commit(4, 'the merge adds a page of its own and moves another');
	const dates = await repo.dates();
	assert.equal(day(dates, 'merged.mdx'), '2026-01-04', 'the page only the merge holds');
	assert.equal(day(dates, 'here/moved.mdx'), '2026-01-01', 'a page the merge moved unchanged');
	assert.equal(day(dates, 'b.mdx'), '2026-01-02', 'a page the side branch added, which the merge took as it was');
	assert.equal(day(dates, 'a.mdx'), '2026-01-03');
});

test('a page whose two sides a merge joined is dated by the merge, unless one side changed only its frontmatter', async (t) => {
	const repo = repository(t);
	repo.write('joined.mdx', twoParagraphs('First.', 'Second.'));
	repo.write('described.mdx', twoParagraphs('First.', 'Second.'));
	repo.commit(1);
	repo.git('checkout', '-q', '-b', 'side');
	repo.write('joined.mdx', twoParagraphs('First, edited on the side.', 'Second.'));
	repo.write('described.mdx', twoParagraphs('First.', 'Second.', { description: 'Described on the side.' }));
	repo.commit(2);
	repo.git('checkout', '-q', 'main');
	repo.write('joined.mdx', twoParagraphs('First.', 'Second, edited on main.'));
	repo.write('described.mdx', twoParagraphs('First.', 'Second, edited on main.'));
	repo.commit(3);
	repo.merge('side');
	repo.commit(4, 'the merge joins both sides of each page');
	const dates = await repo.dates();
	assert.equal(day(dates, 'joined.mdx'), '2026-01-04', 'a text neither side had until the merge');
	// The merge's version differs from main's in the description alone, so its
	// text is main's, and main's commit dates it.
	assert.equal(day(dates, 'described.mdx'), '2026-01-03', 'the text main wrote, under the side branch\'s description');

	// The docs job's clone has none of the old versions, and reads a merge's
	// the way it reads any commit's: fetched in a round, never one by one.
	repo.git('config', 'uploadpack.allowFilter', 'true');
	repo.git('config', 'uploadpack.allowAnySHA1InWant', 'true');
	const clone = join(repo.root, 'blobless');
	const ran = spawnSync('git', ['clone', '-q', '--filter=blob:none', `file://${repo.work}`, clone], { env: repo.env, encoding: 'utf8' });
	assert.equal(ran.status, 0, ran.stderr);
	const fromClone = await loadContentDates({ siteRoot: join(clone, 'site') });
	assert.equal(day(fromClone, 'joined.mdx'), '2026-01-04');
	assert.equal(day(fromClone, 'described.mdx'), '2026-01-03');
});

test('a data source gives the commit that made the version HEAD has, the merge that made it included', async (t) => {
	const report = (a, b) => `{\n "a": ${a},\n "between": 0,\n "and": 0,\n "more": 0,\n "b": ${b}\n}\n`;
	const cases = [
		{
			how: 'the merge joins the two sides',
			side: () => report(2, 1),
			main: () => report(1, 3),
			options: [],
			holds: 'merge',
		},
		{
			// The two sides change the same line, and the merge keeps the side
			// branch's: main's commit is the newer, and its report is not the one
			// HEAD renders. A component main changed as well keeps the merge from
			// being the same as either side, so git log reads both of them.
			how: 'the merge keeps the older side',
			side: () => report(2, 1),
			main: () => report(3, 1),
			options: ['-X', 'theirs'],
			holds: 'side',
		},
	];
	const named = {};
	const expected = {};
	for (const { how, side, main, options, holds } of cases) {
		const repo = repository(t);
		repo.write('report.mdx', page());
		repo.writeFile('docs/report.json', report(1, 1));
		repo.writeFile('site/src/components/Report.astro', '<table />\n');
		repo.sources({ pages: ['site/src/content/docs/report.mdx'], sources: ['docs/report.json', 'site/src/components/Report.astro'] });
		repo.commit(1);
		repo.git('checkout', '-q', '-b', 'side');
		repo.writeFile('docs/report.json', side());
		const shas = { side: repo.commit(2) };
		repo.git('checkout', '-q', 'main');
		repo.writeFile('docs/report.json', main());
		repo.writeFile('site/src/components/Report.astro', '<table class="wide" />\n');
		shas.main = repo.commit(3);
		repo.merge('side', ...options);
		shas.merge = repo.commit(4, how);
		const commit = (await repo.dates()).sourceCommit('docs/report.json');
		named[how] = Object.keys(shas).find((name) => shas[name] === commit.sha) ?? commit.sha;
		expected[how] = holds;
		assert.equal(repo.git('show', `${holds === 'merge' ? shas.merge : shas.side}:docs/report.json`), repo.git('show', 'HEAD:docs/report.json'), how);
	}
	assert.deepEqual(named, expected, 'the commit each case names holds the report HEAD renders');
});

test('a data source a merge keeps from one side dates its page by that side\'s commit, the commit its Dataset names', async (t) => {
	// The page's source is read in one history with another page's source,
	// which the merge takes from the side branch: the merge holds a version of
	// the two neither side held, and git reads both sides. The side changed
	// the page's source later (day 3) than main (day 2), and the merge kept
	// main's version (-X ours).
	const repo = repository(t);
	repo.write('r.mdx', page());
	repo.write('o.mdx', page());
	repo.writeFile('docs/report.json', '{"a": 1}\n');
	repo.writeFile('docs/other.json', '{"o": 1}\n');
	repo.sources(
		{ pages: ['site/src/content/docs/r.mdx'], sources: ['docs/report.json'] },
		{ pages: ['site/src/content/docs/o.mdx'], sources: ['docs/other.json'] },
	);
	repo.commit(1);
	repo.git('checkout', '-q', '-b', 'side');
	repo.writeFile('docs/report.json', '{"a": 3}\n');
	repo.writeFile('docs/other.json', '{"o": 3}\n');
	repo.commit(3, 'the side branch, later');
	repo.git('checkout', '-q', 'main');
	repo.writeFile('docs/report.json', '{"a": 2}\n');
	const main = repo.commit(2, 'main, earlier');
	repo.merge('side', '-X', 'ours');
	repo.commit(4, 'the merge keeps main\'s report and takes the side\'s other source');
	assert.equal(repo.git('show', 'HEAD:docs/report.json'), '{"a": 2}');
	const dates = await repo.dates();
	const commit = dates.sourceCommit('docs/report.json');
	assert.equal(commit.sha, main, 'the commit of the rows the page renders');
	assert.equal(day(dates, 'r.mdx'), '2026-01-02', 'the page is dated by that commit, not by the change the merge threw away');
	assert.equal(isoDay(commit.date), day(dates, 'r.mdx'));
	assert.equal(day(dates, 'o.mdx'), '2026-01-03', 'the source the merge took from the side');
});

test('a count, a text, the works the pages cite and a line move with a merge that made a version neither side had', async (t) => {
	const registry = (...entries) => ['# Errata', '', ...entries.flatMap((entry) => [`## ${entry}`, '', 'What the source prints.', ''])].join('\n');
	const fiches = (first, second) => page({ body: `<ReportPreview name="one" title="${first}" />\n\nBetween.\n\nMore.\n\nAnd more.\n\n<ReportPreview name="two" title="${second}" />\n` });
	const standard = { type: 'standard', organization: 'International Organization for Standardization', year: 2000, title: 'Acoustics, ISO 1:2000', designation: 'ISO 1:2000' };
	const check = (id) => ({ id, domain: 'd', reference: { documents: [{ kind: 'standard', designation: 'ISO 1', edition: '2000' }] } });
	const checks = (...ids) => `${JSON.stringify({ domains: [{ id: 'd', title: 'Domain D' }], checks: ids.map(check) }, null, 1)}\n`;
	// A page that cites works, as the bibliography reads it: its title, then
	// each work at the end of its frontmatter, far enough from the title for
	// the merge to join a retitling and a new work.
	const citing = (title, ...works) =>
		page({ title, extra: ['references:', ...works.flatMap((work) => ['  - type: book', `    title: "${work}"`, '    year: 2001'])] });
	const cases = [
		{
			what: 'a count of lines',
			entry: { pages: ['site/src/content/docs/a.mdx'], counts: { errataEntries: { file: 'docs/ERRATA.md', lines: '^## .+$' } } },
			base: (repo) => repo.writeFile('docs/ERRATA.md', registry('One', 'Two')),
			side: (repo) => repo.writeFile('docs/ERRATA.md', registry('Zero', 'One', 'Two')),
			main: (repo) => repo.writeFile('docs/ERRATA.md', registry('One', 'Two', 'Three')),
			merged: () => {},
		},
		{
			what: 'a text',
			entry: { pages: ['site/src/content/docs/a.mdx'], texts: { reportsByArea: { files: ENGLISH_GUIDES, pattern: FICHE } } },
			base: (repo) => repo.write('signals/guide.mdx', fiches('One', 'Two')),
			side: (repo) => repo.write('signals/guide.mdx', fiches('One, retitled', 'Two')),
			main: (repo) => repo.write('signals/guide.mdx', fiches('One', 'Two, retitled')),
			merged: () => {},
		},
		{
			what: 'the works the pages cite',
			entry: { pages: ['site/src/content/docs/a.mdx'], texts: { siteBibliography: { files: ENGLISH_GUIDES, frontmatter: 'references' } } },
			base: (repo) => repo.write('signals/guide.mdx', citing('A guide', 'A work')),
			side: (repo) => repo.write('signals/guide.mdx', citing('A guide, retitled', 'A work')),
			main: (repo) => repo.write('signals/guide.mdx', citing('A guide', 'A work', 'Another work')),
			merged: () => {},
		},
		{
			what: 'a count of files',
			entry: { pages: ['site/src/content/docs/a.mdx'], counts: { fiches: [':(glob)site/fiches/*.pdf'] } },
			base: (repo) => repo.writeFile('site/fiches/one.pdf', 'one\n'),
			side: (repo) => repo.writeFile('site/fiches/one.pdf', 'one, redrawn on the side\n'),
			main: (repo) => repo.writeFile('site/fiches/notes.txt', 'not counted\n'),
			merged: (repo) => repo.writeFile('site/fiches/two.pdf', 'a fiche the merge adds\n'),
		},
		{
			what: 'a line',
			entry: { pages: ['site/src/content/docs/'], counts: { verifiedBy: { report: 'docs/report.json', drawnBy: 'site/src/components/VerifiedBy.astro' } } },
			base: (repo) => {
				repo.writeFile('site/src/components/VerifiedBy.astro', '<p data-verified-by />\n');
				repo.writeFile('docs/report.json', checks('d/1', 'd/5'));
			},
			side: (repo) => repo.writeFile('docs/report.json', checks('d/0', 'd/1', 'd/5')),
			main: (repo) => repo.writeFile('docs/report.json', checks('d/1', 'd/5', 'd/9')),
			merged: () => {},
		},
	];
	const dated = {};
	for (const { what, entry, base, side, main, merged } of cases) {
		const repo = repository(t);
		repo.write('a.mdx', page({ extra: [`references: ${JSON.stringify([standard])}`] }));
		base(repo);
		repo.sources(entry);
		repo.commit(1);
		repo.git('checkout', '-q', '-b', 'side');
		side(repo);
		repo.commit(2);
		repo.git('checkout', '-q', 'main');
		main(repo);
		repo.commit(3);
		repo.merge('side');
		merged(repo);
		repo.commit(4, `the merge makes ${what} neither side had`);
		dated[what] = day(await repo.dates(), 'a.mdx');
	}
	assert.deepEqual(dated, Object.fromEntries(cases.map(({ what }) => [what, '2026-01-04'])));
});

test('the commits to the report read for the line are those made after the component in the history, not beside it on another branch', async (t) => {
	// The component is added on a branch while main adds a check: main's commit
	// changed no line, since main drew none, and the merge that brings the line
	// takes main's report unchanged.
	const standard = { type: 'standard', organization: 'International Organization for Standardization', year: 2000, title: 'Acoustics, ISO 1:2000', designation: 'ISO 1:2000' };
	const check = (id) => ({ id, domain: 'd', reference: { documents: [{ kind: 'standard', designation: 'ISO 1', edition: '2000' }] } });
	const checks = (...ids) => `${JSON.stringify({ domains: [{ id: 'd', title: 'Domain D' }], checks: ids.map(check) }, null, 1)}\n`;
	const repo = repository(t);
	repo.write('a.mdx', page({ extra: [`references: ${JSON.stringify([standard])}`] }));
	repo.writeFile('docs/report.json', checks('d/1'));
	repo.sources({ pages: ['site/src/content/docs/'], counts: { verifiedBy: { report: 'docs/report.json', drawnBy: 'site/src/components/VerifiedBy.astro' } } });
	repo.commit(1);
	repo.git('checkout', '-q', '-b', 'side');
	repo.writeFile('site/src/components/VerifiedBy.astro', '<p data-verified-by />\n');
	repo.commit(2, 'the line is drawn on the side branch');
	repo.git('checkout', '-q', 'main');
	repo.writeFile('docs/report.json', checks('d/1', 'd/2'));
	repo.commit(3, 'a check more on main, which draws no line');
	repo.merge('side');
	repo.commit(4, 'the line arrives with the merge');
	assert.equal(day(await repo.dates(), 'a.mdx'), '2026-01-01');

	// The mirror: main draws the line, and a branch forked before the
	// component adds the check. The merge takes the branch's report, so the
	// line main showed changes at the merge, which no commit that drew a line
	// made before it: the merge dates the page.
	const mirror = repository(t);
	mirror.write('a.mdx', page({ extra: [`references: ${JSON.stringify([standard])}`] }));
	mirror.writeFile('docs/report.json', checks('d/1'));
	mirror.sources({ pages: ['site/src/content/docs/'], counts: { verifiedBy: { report: 'docs/report.json', drawnBy: 'site/src/components/VerifiedBy.astro' } } });
	mirror.commit(1);
	mirror.git('checkout', '-q', '-b', 'side');
	mirror.writeFile('docs/report.json', checks('d/1', 'd/2'));
	mirror.commit(3, 'a check more on a branch forked before the component');
	mirror.git('checkout', '-q', 'main');
	mirror.writeFile('site/src/components/VerifiedBy.astro', '<p data-verified-by />\n');
	mirror.commit(2, 'the line is drawn on main');
	mirror.merge('side');
	mirror.commit(4, 'the check arrives under the line main draws');
	assert.equal(day(await mirror.dates(), 'a.mdx'), '2026-01-04');
});

test('a page a branch moves unchanged while main edits it keeps the date of the edit the merge carries', async (t) => {
	// git's merge writes the moved page with main's text: the merge holds a
	// version main held at the old path, so main's edit dates it, as a move
	// with no merge would.
	const repo = repository(t);
	repo.write('a.mdx', page({ body: 'l1\nl2\nl3\nl4\nl5\nl6\nl7\nl8\n' }));
	repo.commit(1);
	repo.git('checkout', '-q', '-b', 'side');
	repo.move('a.mdx', 'b.mdx');
	repo.commit(2, 'the side branch moves the page unchanged');
	repo.git('checkout', '-q', 'main');
	repo.write('a.mdx', page({ body: 'l1\nl2\nl3\nl4\nl5\nl6\nl7\nl8, edited on main\n' }));
	const edit = repo.commit(3, 'main edits it');
	repo.merge('side');
	repo.commit(5, 'the merge writes nothing of its own');
	assert.equal(repo.git('rev-parse', `${edit}:site/src/content/docs/a.mdx`), repo.git('rev-parse', 'HEAD:site/src/content/docs/b.mdx'));
	assert.equal(day(await repo.dates(), 'b.mdx'), '2026-01-03');
});

test('a merge that keeps one side\'s version dates the page and the text by that side\'s history, not by a change it threw away', async (t) => {
	// The side branch changes later (day 3) than main (day 2), and the merge
	// keeps main's version (-X ours) while it takes the side's other files, so
	// the merge holds a tree neither side held and git reads both sides.
	const fiches = (title) => page({ body: `<ReportPreview name="one" title="${title}" />\n` });
	const registry = (...entries) => ['# Errata', '', ...entries.flatMap((entry) => [`## ${entry}`, '', 'What the source prints.', ''])].join('\n');
	const repo = repository(t);
	repo.write('p.mdx', page({ body: 'Base text.\n' }));
	repo.write('q.mdx', page({ body: 'Other.\n' }));
	repo.write('a.mdx', page());
	repo.write('e.mdx', page());
	repo.write('signals/guide.mdx', fiches('One'));
	repo.write('signals/other.mdx', page({ body: 'Other guide.\n' }));
	repo.writeFile('docs/ERRATA.md', registry('One'));
	repo.writeFile('docs/notes.md', 'Notes.\n');
	repo.sources(
		{ pages: ['site/src/content/docs/a.mdx'], texts: { reportsByArea: { files: ENGLISH_GUIDES, pattern: FICHE } } },
		{ pages: ['site/src/content/docs/e.mdx'], counts: { errataEntries: { file: 'docs/ERRATA.md', lines: '^## .+$' } } },
	);
	repo.commit(1);
	repo.git('checkout', '-q', '-b', 'side');
	repo.write('p.mdx', page({ body: 'Side text.\n' }));
	repo.write('q.mdx', page({ body: 'Other, from the side.\n' }));
	repo.write('signals/guide.mdx', fiches('One, retitled on the side'));
	repo.write('signals/other.mdx', page({ body: 'Other guide, from the side.\n' }));
	repo.writeFile('docs/ERRATA.md', registry('One', 'Two', 'Three'));
	repo.writeFile('docs/notes.md', 'Notes, from the side.\n');
	repo.commit(3, 'the side branch, later');
	repo.git('checkout', '-q', 'main');
	repo.write('p.mdx', page({ body: 'Main text.\n' }));
	repo.write('signals/guide.mdx', fiches('One, retitled on main'));
	repo.writeFile('docs/ERRATA.md', registry('One', 'Two'));
	repo.commit(2, 'main, earlier');
	repo.merge('side', '-X', 'ours');
	repo.commit(4, 'the merge keeps main\'s version of what both changed');
	const dates = await repo.dates();
	assert.equal(day(dates, 'p.mdx'), '2026-01-02', 'a page whose text the merge took from main');
	assert.equal(day(dates, 'q.mdx'), '2026-01-03', 'a page the merge took from the side');
	assert.equal(day(dates, 'a.mdx'), '2026-01-02', 'a text whose match the merge took from main');
	assert.equal(day(dates, 'e.mdx'), '2026-01-02', 'a count of lines the merge took from main');
});

// --- The site's own list of pages built from other files -----------------

/**
 * Modules that hold no text a page shows: the site's address, the icon
 * shapes, and the hash each clip is served under (src/lib/media.mjs puts it
 * in the clip's address, as site.mjs puts the host there; a clip rendered
 * again changes no word of a page).
 */
const NOT_CONTENT = new Set(['src/data/site.mjs', 'src/data/icons.mjs', 'src/data/clip-names.json']);
/**
 * A call that reads the pages of the content collection: Astro's, in the
 * build, and src/lib/page-references.mjs's, which reads their frontmatter
 * from disk for what runs outside it.
 */
const COLLECTION_READ = /\b(getCollection|getEntry|readPageReferences)\s*\(/;
/** An import that brings a value, with what it binds: `import type` brings none. */
const IMPORT = /^\s*import\s+(?!type\s)([^;]*?)\s*from\s+['"]([^'"]+)['"]/gm;

/** The banner that make conformance draws from the report, with the counts every page states. */
const BANNER = '.github/badges/conformance-summary.svg';

/**
 * The modules that read the repository when the site builds, and what each
 * of their exports is read from: the files whose commits change it, any one
 * of which the entry of a page that shows it has to name as a source;
 * `count`, a number of files or lines the entry has to carry under the
 * export's own name; or `text`, the matches of a pattern in some files,
 * which the entry has to carry under the export's own name too. A page that
 * shows an export is dated by what it is read from, which the imports alone
 * do not show.
 */
const READS = {
	'site/src/data/repo-stats.mjs': {
		version: ['VERSION'],
		preRelease: ['VERSION'],
		guides: 'count',
		apiPages: 'count',
		figures: 'count',
		fiches: 'count',
		catalogueRows: ['site/src/generated/catalogues.mjs'],
		catalogueCount: ['site/src/generated/catalogues.mjs'],
		requiresPython: ['pyproject.toml'],
		pythonFloor: 'text',
		targetPlatform: ['pyproject.toml'],
		installCommand: 'text',
		dependencies: ['pyproject.toml'],
		extras: ['pyproject.toml'],
		softwareRequirements: ['pyproject.toml'],
		licenseExpression: ['pyproject.toml'],
		// A LicenseRef's text is linked in the repository site.mjs names.
		licenses: ['pyproject.toml', 'site/src/data/site.mjs'],
	},
	'site/src/data/conformance-stats.mjs': {
		passingChecks: [BANNER, 'docs/conformance.json'],
		totalChecks: [BANNER, 'docs/conformance.json'],
		domains: [BANNER, 'docs/conformance.json'],
		designations: [BANNER, 'docs/conformance.json'],
		sources: [BANNER, 'docs/conformance.json'],
		checksRatio: [BANNER, 'docs/conformance.json'],
		report: ['docs/conformance.json'],
		errataEntries: 'count',
	},
	// The title and the sentence each guide gives a fiche in its
	// <ReportPreview>, read off the guides, English and Spanish.
	'site/src/data/reports.mjs': {
		reports: 'text',
		reportsEs: 'text',
		reportsByArea: 'text',
		reportsByAreaEs: 'text',
		reportCount: 'count',
	},
	// Every catalogue page, read off the pages: the tables each one renders
	// (its <Catalogues catalogue=...> tags), and so the rows the finder and
	// the overview count for it; and the overview's title.
	'site/src/lib/catalogue-pages.ts': {
		cataloguePages: 'text',
		catalogueOverview: 'text',
	},
};

/**
 * The names a module exports: imported where node can import it, and read
 * from its source where it cannot, as a TypeScript module that imports
 * Astro's own modules is.
 */
async function exportNames(module) {
	const file = join(REPO, module);
	if (!file.endsWith('.ts')) return Object.keys(await import(pathToFileURL(file).href)).filter((name) => name !== 'default');
	return typeScriptExports(readFileSync(file, 'utf8'), file);
}

/** The identifiers a binding pattern of a declaration binds, `{ a, b: [c] }` giving a and c. */
function boundIdentifiers(name) {
	if (ts.isIdentifier(name)) return [name.text];
	return name.elements.flatMap((element) => (ts.isOmittedExpression(element) ? [] : boundIdentifiers(element.name)));
}

/**
 * The values a TypeScript module exports, read from its syntax tree by
 * TypeScript's own parser, so that every form of export is read: a
 * declaration (`export const`, a destructuring one included, `export
 * function`, `export class`, `export enum`), an export list (`export { a,
 * b as c }`) and a re-export (`export { a } from`, `export * from`, whose
 * names are those of the module it names, read the same way). A type, an
 * interface and a default export carry no value a page takes by name, and
 * are left out, as `exportNames` leaves `default` out of a module node
 * imports. Any other export (`export =`, an `export import`) is refused
 * by name instead of passed over.
 *
 * @param {string} source
 * @param {string} file The module's path, for the modules it re-exports.
 * @returns {Promise<string[]>}
 */
async function typeScriptExports(source, file) {
	const tree = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS);
	const names = [];
	const exported = (node) => ts.canHaveModifiers(node) && (ts.getModifiers(node) ?? []).some((m) => m.kind === ts.SyntaxKind.ExportKeyword);
	const isDefault = (node) => (ts.getModifiers(node) ?? []).some((m) => m.kind === ts.SyntaxKind.DefaultKeyword);
	const where = (node) => `${relative(REPO, file)}:${tree.getLineAndCharacterOfPosition(node.getStart()).line + 1}`;
	for (const statement of tree.statements) {
		if (ts.isExportDeclaration(statement)) {
			if (statement.isTypeOnly) continue;
			const { exportClause, moduleSpecifier } = statement;
			if (exportClause === undefined) {
				// export * from '...': the names of the module it names.
				const target = resolve(dirname(file), moduleSpecifier.text);
				const module = relative(REPO, target).split(sep).join('/');
				names.push(...(await exportNames(module)));
			} else if (ts.isNamespaceExport(exportClause)) {
				names.push(exportClause.name.text);
			} else {
				for (const element of exportClause.elements) if (!element.isTypeOnly) names.push(element.name.text);
			}
			continue;
		}
		if (ts.isExportAssignment(statement)) {
			if (!statement.isExportEquals) continue; // export default: no name a page imports.
			throw new Error(`${where(statement)}: an export = this reader does not read`);
		}
		if (!exported(statement)) continue;
		if (ts.isInterfaceDeclaration(statement) || ts.isTypeAliasDeclaration(statement)) continue;
		if (isDefault(statement)) continue;
		if (ts.isVariableStatement(statement)) {
			names.push(...statement.declarationList.declarations.flatMap((declaration) => boundIdentifiers(declaration.name)));
		} else if (ts.isFunctionDeclaration(statement) || ts.isClassDeclaration(statement) || ts.isEnumDeclaration(statement)) {
			names.push(statement.name.text);
		} else {
			throw new Error(`${where(statement)}: an export this reader does not read (${ts.SyntaxKind[statement.kind]})`);
		}
	}
	return names;
}

test('the exports of a TypeScript module are read whatever form they take', async () => {
	const file = join(REPO, 'site', 'src', 'lib', 'planted.ts');
	const read = (source) => typeScriptExports(source, file);
	assert.deepEqual(await read('export const a = 1;\nexport async function b() {}\nexport function* g() {}\nexport class C {}\nexport let d = 2, e = 3;'), ['a', 'b', 'g', 'C', 'd', 'e']);
	assert.deepEqual(await read('const total = 1;\nexport { total };'), ['total']);
	assert.deepEqual(await read('const pages = 1;\nexport { pages as alias };'), ['alias']);
	assert.deepEqual(await read("export { reports } from '../data/reports.mjs';"), ['reports']);
	assert.deepEqual(await read('export const { length: rows, x: [first] } = make();'), ['rows', 'first']);
	assert.deepEqual(await read('export enum Kind { A }'), ['Kind']);
	assert.deepEqual(await read("export * as all from '../data/reports.mjs';"), ['all']);
	// A re-export of everything gives the names of the module it names.
	const reports = await exportNames('site/src/data/reports.mjs');
	assert.ok(reports.length > 0);
	assert.deepEqual(await read("export * from '../data/reports.mjs';"), reports);
	// Types, interfaces and a default carry no value a page takes by name.
	assert.deepEqual(await read('export interface I { a: number }\nexport type T = string;\nexport type { I as J };\nexport default 1;\nexport default function f() {}'), []);
	await assert.rejects(typeScriptExports('export = 1;', file), /export = this reader does not read/);
});

/** The catalogue a <Catalogues> tag renders, as the text of the catalogue pages matches it: the key in its quotes. */
const catalogueKey = (match) => match.slice(1, -1);

/** The names an import clause binds from its module; `*` for all of them. */
function boundNames(clause) {
	const names = [];
	const braces = /\{([^}]*)\}/.exec(clause);
	if (braces) {
		for (const part of braces[1].split(',').map((text) => text.trim())) {
			if (part === '' || part.startsWith('type ')) continue;
			const name = part.split(/\s+as\s+/)[0];
			names.push(name === 'default' ? '*' : name);
		}
	}
	// A default or a namespace binding takes the whole module.
	if (/^\s*[\w$]+\s*(,|$)/.test(clause) || /\*\s+as\s/.test(clause)) names.push('*');
	return names;
}

/**
 * What a module brings into a page from outside the page's own file, as
 * repository paths, each under its kind: every data module it reaches
 * (`src/data`, `src/generated`), through any chain of imports and the data
 * modules' own, as `data`, and every module that reads the content
 * collection as `collection`. With `carriers`, also every component
 * (`src/components`) on the way to one of those, which writes what it
 * reaches into the page in words of its own, as `carrier`. `bound` gathers,
 * for each module that reads the repository at build time, the names
 * imported from it on the way.
 *
 * @param {string} file
 * @param {string} [site]
 * @param {Map<string, 'data' | 'collection' | 'carrier'>} [out]
 * @param {Set<string>} [seen]
 * @param {Map<string, Set<string>>} [bound]
 * @param {boolean} [carriers]
 * @param {Map<string, boolean>} [carrying] whether each module read so far reaches data
 * @returns {Map<string, 'data' | 'collection' | 'carrier'>}
 */
function reach(file, site = SITE, out = new Map(), seen = new Set(), bound = new Map(), carriers = false, carrying = new Map()) {
	if (seen.has(file)) return out;
	seen.add(file);
	const rel = relative(site, file).split(sep).join('/');
	if (NOT_CONTENT.has(rel)) return out;
	const path = relative(resolve(site, '..'), file).split(sep).join('/');
	let carries = /^src\/(data|generated)\//.test(rel);
	if (carries) out.set(path, 'data');
	carrying.set(file, carries);
	if (!/\.(astro|mjs|ts|mdx?)$/.test(file)) return out;
	let text = '';
	try {
		text = readFileSync(file, 'utf8');
	} catch {
		return out; // A package or a virtual module: not this site's data.
	}
	if (COLLECTION_READ.test(text)) {
		out.set(path, 'collection');
		carries = true;
	}
	for (const [, clause, spec] of text.matchAll(IMPORT)) {
		if (!spec.startsWith('.')) continue;
		const target = resolveImport(file, spec);
		const module = relative(resolve(site, '..'), target).split(sep).join('/');
		if (!bound.has(module)) bound.set(module, new Set());
		for (const name of boundNames(clause)) bound.get(module).add(name);
		reach(target, site, out, seen, bound, carriers, carrying);
		if (carrying.get(target)) carries = true;
	}
	carrying.set(file, carries);
	if (carriers && carries && !out.has(path) && /^src\/components\/.+\.astro$/.test(rel)) out.set(path, 'carrier');
	return out;
}

/** An import specifier as the file it names, extension supplied as Vite would. */
function resolveImport(from, spec) {
	const target = resolve(dirname(from), spec);
	for (const candidate of [target, `${target}.ts`, `${target}.mjs`]) {
		try {
			readFileSync(candidate);
			return candidate;
		} catch {
			// Try the next spelling.
		}
	}
	return target;
}

/**
 * The components the layout mounts on every page in Starlight's place, as
 * astro.config.mjs names them (`components`): what they show of other files
 * is on every page, so a page's own imports are not all it reaches.
 *
 * @param {string} [site]
 * @returns {string[]} Their file paths.
 */
function layoutComponents(site = SITE) {
	let config = '';
	try {
		config = readFileSync(join(site, 'astro.config.mjs'), 'utf8');
	} catch {
		return [];
	}
	const block = /\bcomponents:\s*\{([\s\S]*?)\n\s*\},/.exec(config)?.[1] ?? '';
	return [...block.matchAll(/^\s*\w+:\s*['"](\.\/src\/[^'"]+)['"]/gm)].map(([, path]) => resolve(site, path));
}

/**
 * The Markdown plugins of this site that astro.config.mjs runs over every
 * page (`markdown`), each with the pages it writes into, which the module
 * names in `REWRITES` (paths below the content tree), or `null` when it names
 * none and so may write into any. A page such a plugin writes into shows what
 * the plugin reaches, though the page's own file imports none of it.
 *
 * @param {string} [site]
 * @returns {Promise<{ file: string, rewrites: string[] | null }[]>}
 */
async function markdownPlugins(site = SITE) {
	let config = '';
	try {
		config = readFileSync(join(site, 'astro.config.mjs'), 'utf8');
	} catch {
		return [];
	}
	const block = /\bmarkdown:\s*\{([\s\S]*?)\n {2}\},/.exec(config)?.[1] ?? '';
	const used = new Set(block.match(/[\w$]+/g) ?? []);
	const plugins = [];
	for (const [, clause, spec] of config.matchAll(IMPORT)) {
		if (!spec.startsWith('./src/') || !boundNames(clause).some((name) => used.has(name))) continue;
		const file = resolveImport(join(site, 'astro.config.mjs'), spec);
		const module = await import(pathToFileURL(file).href);
		plugins.push({ file, rewrites: Array.isArray(module.REWRITES) ? [...module.REWRITES] : null });
	}
	return plugins;
}

/** Every page of the site, as file paths. */
function sitePages(dir = join(SITE, CONTENT_DIR), out = []) {
	for (const entry of readdirSync(dir, { withFileTypes: true })) {
		const path = join(dir, entry.name);
		if (entry.isDirectory()) sitePages(path, out);
		else if (/\.mdx?$/.test(entry.name)) out.push(path);
	}
	return out;
}

const REPO = resolve(SITE, '..');

/**
 * What a site's date-sources.json leaves out of what its pages show: a page
 * that reaches data and has no entry, a listed page that reaches none, and
 * for each entry a data module or a reader of the content collection that
 * its pages reach, or a component that carries one of them into the page,
 * and that neither "sources" nor "_via" names. "_via" maps
 * such a module to the source the entry dates it by (a path, which the
 * entry has to name in "sources" or as a count) or to the reason it moves
 * no page (a sentence). A reader of the content collection always needs
 * one, since naming the reader as a source dates the page by the reader's
 * code, not by the pages it reads. A "_via" key that none of the entry's
 * pages reaches, or that "sources" already names, is wrong too. And an
 * export of a module that reads the repository at build time (`reads`)
 * that the pages import has to be dated by what it is read from, unless
 * the reason "_via" gives that module names it in backticks: a reason stands
 * for the exports it names, each read where the pages take it and found to
 * move no page, and for no other, and one that names an export the pages do
 * not take is wrong too.
 *
 * Every page is also drawn in the layout (`layoutComponents`), so what the
 * layout reaches is on every page: the entry that lists the whole content
 * tree answers for it, with the same rules, and a layout that reaches data
 * with no such entry fails. That entry is not a page's own: a page it alone
 * lists, and that reaches nothing through its own file, is not "listed for
 * nothing", and a page that reaches data through its own file still needs an
 * entry of its own.
 *
 * @param {string} [site]
 * @param {Record<string, Record<string, string[] | 'count' | 'text'>>} [reads]
 * @param {Awaited<ReturnType<typeof markdownPlugins>>} [plugins] The Markdown plugins
 *   of the config: a page one writes into reaches what the plugin reaches.
 * @returns {{ problems: string[], built: number }}
 */
function auditDateSources(site = SITE, reads = READS, plugins = []) {
	const file = join(site, DATE_SOURCES);
	const raw = JSON.parse(readFileSync(file, 'utf8')).entries;
	const entries = readDateSources(file);
	const repo = resolve(site, '..');
	const matches = (spec, path) => (spec.endsWith('/') ? path.startsWith(spec) : path === spec);
	const problems = [];
	const reached = entries.map(() => new Map());
	const imported = entries.map(() => new Map());
	let built = 0;
	// The layout's own reach, answered for by the entry of the whole tree.
	const tree = `${relative(repo, join(site, CONTENT_DIR)).split(sep).join('/')}/`;
	const layoutEntries = entries.flatMap((entry, index) => (entry.pages.includes(tree) ? [index] : []));
	const layoutBound = new Map();
	const layoutBehind = new Map();
	for (const component of layoutComponents(site)) reach(component, site, layoutBehind, new Set(), layoutBound);
	if (layoutBehind.size > 0 && layoutEntries.length === 0) {
		problems.push(
			`the layout every page is drawn in shows what ${[...layoutBehind.keys()].join(', ')} hold(s), and no entry lists ${tree}`,
		);
	}
	for (const index of layoutEntries) {
		for (const [module, kind] of layoutBehind) reached[index].set(module, kind);
		for (const [module, names] of layoutBound) imported[index].set(module, new Set(names));
	}
	for (const page of sitePages(join(site, CONTENT_DIR))) {
		const path = relative(repo, page).split(sep).join('/');
		const bound = new Map();
		const behind = reach(page, site, new Map(), new Set(), bound, true);
		const below = relative(join(site, CONTENT_DIR), page).split(sep).join('/');
		for (const plugin of plugins) {
			if (plugin.rewrites === null || plugin.rewrites.includes(below)) reach(plugin.file, site, behind, new Set(), bound, true);
		}
		const owners = entries.flatMap((entry, index) =>
			!layoutEntries.includes(index) && entry.pages.some((spec) => matches(spec, path)) ? [index] : [],
		);
		if (behind.size > 0) built += 1;
		if (behind.size > 0 && owners.length === 0) {
			problems.push(`${path} shows what ${[...behind.keys()].join(', ')} hold(s), and no entry lists it`);
		}
		if (behind.size === 0 && owners.length > 0) problems.push(`${path} is listed, and renders nothing from outside its file`);
		for (const index of owners) {
			for (const [module, kind] of behind) reached[index].set(module, kind);
			for (const [module, names] of bound) {
				if (!imported[index].has(module)) imported[index].set(module, new Set());
				for (const name of names) imported[index].get(module).add(name);
			}
		}
	}
	entries.forEach((entry, index) => {
		const where = `entry ${index + 1} (${entry.pages[0]})`;
		const via = raw[index]._via ?? {};
		// A report a count of lines is drawn from dates what it shows, as a source would.
		const named = (path) =>
			entry.sources.some((spec) => matches(spec, path)) ||
			Object.values(entry.counts).some((set) => set?.report === path);
		for (const [module, kind] of reached[index]) {
			if (kind !== 'collection' && named(module)) {
				if (Object.hasOwn(via, module)) problems.push(`${where}: "_via" explains ${module}, which "sources" already names`);
			} else if (!Object.hasOwn(via, module)) {
				const what = {
					data: 'the data of',
					carrier: 'what is written from data by',
					collection: 'the pages of the content collection that are read by',
				}[kind];
				problems.push(`${where}: its pages show ${what} ${module}, and neither "sources" nor "_via" names it`);
			}
		}
		for (const [module, why] of Object.entries(via)) {
			if (!reached[index].has(module)) problems.push(`${where}: "_via" names ${module}, which none of its pages reaches`);
			if (typeof why !== 'string' || why.trim() === '') {
				problems.push(`${where}: "_via" gives ${module} neither a source nor a reason`);
			} else if (!/\s/.test(why) && !named(why) && !Object.hasOwn(entry.counts, why) && !Object.hasOwn(entry.texts, why)) {
				problems.push(`${where}: "_via" dates ${module} by ${why}, which is neither a source, a count nor a text of the entry`);
			}
		}
		// A reason (a sentence) stands for the exports it names in backticks, and
		// for no other: an export the pages take later is dated by what it is read
		// from until a reason names it too, and a name no page takes is stale.
		for (const [module, exports] of Object.entries(reads)) {
			const names = imported[index].get(module) ?? new Set();
			const taken = names.has('*') ? Object.keys(exports) : [...names];
			const reason = typeof via[module] === 'string' && /\s/.test(via[module]) ? via[module] : '';
			const reasoned = (name) => reason.includes(`\`${name}\``);
			for (const name of Object.keys(exports)) {
				if (reasoned(name) && !taken.includes(name)) {
					problems.push(`${where}: "_via" gives ${module} a reason for ${name}, which its pages do not take`);
				}
			}
			for (const name of taken) {
				const from = exports[name];
				if (from === undefined) problems.push(`${where}: its pages show ${name} of ${module}, and the test does not say what that is read from`);
				else if (reasoned(name)) continue;
				else if (from === 'count' && !Object.hasOwn(entry.counts, name)) {
					problems.push(`${where}: its pages show ${name} of ${module}, a count the entry does not carry`);
				} else if (from === 'text' && !Object.hasOwn(entry.texts, name)) {
					problems.push(`${where}: its pages show ${name} of ${module}, a text the entry does not carry`);
				} else if (Array.isArray(from) && !from.some((file) => named(file))) {
					problems.push(`${where}: its pages show ${name} of ${module}, read from ${from.join(' or ')}, which "sources" does not name`);
				}
			}
		}
	});
	return { problems, built };
}

/**
 * The files of HEAD some pathspecs match, matched the way src/lib/content-dates.mjs
 * matches a count: as `git log` matches them, by a diff from the empty tree.
 */
function filesAtHead(repo, pathspecs) {
	const git = (args, input) => spawnSync('git', args, { cwd: repo, input, encoding: 'utf8' });
	const empty = git(['hash-object', '-t', 'tree', '--stdin'], '').stdout.trim();
	const listed = git(['diff-tree', '-r', '-z', '--name-only', '--no-renames', empty, 'HEAD', '--', ...pathspecs]);
	assert.equal(listed.status, 0, listed.stderr);
	return listed.stdout.split('\0').filter(Boolean);
}

test('a listed page has to name every module it reaches, in "sources" or in "_via"', (t) => {
	const root = mkdtempSync(join(tmpdir(), 'content-dates-'));
	t.after(() => rmSync(root, { recursive: true, force: true }));
	const site = join(root, 'repo', 'site');
	const write = (path, text) => {
		mkdirSync(dirname(join(site, path)), { recursive: true });
		writeFileSync(join(site, path), text);
	};
	write('src/content/docs/a.mdx', "import { count } from '../../data/numbers.mjs';\n\n{count} rows.\n");
	write('src/content/docs/b.mdx', "import Index from '../../components/Index.astro';\n\n<Index />\n");
	write('src/content/docs/c.mdx', 'Plain text.\n');
	write('src/data/numbers.mjs', "import { rows } from './rows.mjs';\nimport { siteUrl } from './site.mjs';\nexport const count = rows.length;\n");
	write('src/data/rows.mjs', 'export const rows = [1, 2];\n');
	write('src/data/site.mjs', "export const siteUrl = 'https://example.org';\n");
	write('src/components/Index.astro', "---\nimport type { Shape } from '../data/shape.mjs';\nimport { getCollection } from 'astro:content';\nconst docs = await getCollection('docs');\n---\n");
	write('src/data/shape.mjs', 'export const shape = 1;\n');
	const page = (name) => `site/src/content/docs/${name}`;
	const audit = (...entries) => {
		write(DATE_SOURCES, JSON.stringify({ entries }));
		return auditDateSources(site, {}).problems;
	};
	const a = { pages: [page('a.mdx')], sources: ['site/src/data/numbers.mjs'], _via: { 'site/src/data/rows.mjs': 'the rows that numbers.mjs counts, as the page shows them' } };
	const b = { pages: [page('b.mdx')], sources: [page('c.mdx')], _via: { 'site/src/components/Index.astro': page('c.mdx') } };

	assert.deepEqual(audit(a, b), [], 'every module named; the site address and a type import are not data');
	assert.deepEqual(audit({ ...a, _via: {} }, b), [
		'entry 1 (site/src/content/docs/a.mdx): its pages show the data of site/src/data/rows.mjs, and neither "sources" nor "_via" names it',
	]);
	assert.deepEqual(audit(a, { ...b, sources: [page('c.mdx'), 'site/src/components/Index.astro'], _via: {} }), [
		'entry 2 (site/src/content/docs/b.mdx): its pages show the pages of the content collection that are read by site/src/components/Index.astro, and neither "sources" nor "_via" names it',
	]);
	assert.deepEqual(audit(a, { ...b, _via: { 'site/src/components/Index.astro': page('a.mdx') } }), [
		'entry 2 (site/src/content/docs/b.mdx): "_via" dates site/src/components/Index.astro by site/src/content/docs/a.mdx, which is neither a source, a count nor a text of the entry',
	]);
	assert.deepEqual(audit({ ...a, _via: { ...a._via, 'site/src/data/numbers.mjs': 'the number of rows', 'site/src/data/gone.mjs': 'a module no page imports' } }, b), [
		'entry 1 (site/src/content/docs/a.mdx): "_via" explains site/src/data/numbers.mjs, which "sources" already names',
		'entry 1 (site/src/content/docs/a.mdx): "_via" names site/src/data/gone.mjs, which none of its pages reaches',
	]);
	assert.deepEqual(audit(a, b, { pages: [page('c.mdx')], sources: ['site/src/data/rows.mjs'] }), [
		'site/src/content/docs/c.mdx is listed, and renders nothing from outside its file',
	]);
	assert.deepEqual(audit(a), [
		'site/src/content/docs/b.mdx shows what site/src/components/Index.astro hold(s), and no entry lists it',
	]);

	// A module that reads the repository as the site builds: what the page
	// shows of it is dated by the files each export is read from.
	const readsOf = (count) => auditDateSources(site, { 'site/src/data/numbers.mjs': { count } }).problems;
	write(DATE_SOURCES, JSON.stringify({ entries: [a, b] }));
	assert.deepEqual(readsOf(['site/src/data/rows.mjs']), [
		'entry 1 (site/src/content/docs/a.mdx): its pages show count of site/src/data/numbers.mjs, read from site/src/data/rows.mjs, which "sources" does not name',
	]);
	assert.deepEqual(readsOf('count'), [
		'entry 1 (site/src/content/docs/a.mdx): its pages show count of site/src/data/numbers.mjs, a count the entry does not carry',
	]);
	// What a page shows of the guides, as the index of fiches shows the title
	// and the sentence of each fiche, is a text the entry has to carry: the
	// module that reads it is a source of the entry, which dates the page by
	// its code and not by the guides.
	assert.deepEqual(readsOf('text'), [
		'entry 1 (site/src/content/docs/a.mdx): its pages show count of site/src/data/numbers.mjs, a text the entry does not carry',
	]);
	write(DATE_SOURCES, JSON.stringify({ entries: [{ ...a, texts: { count: { files: [page('c.mdx')], pattern: 'Plain' } } }, b] }));
	assert.deepEqual(readsOf('text'), []);
	assert.deepEqual(auditDateSources(site, { 'site/src/data/numbers.mjs': {} }).problems, [
		'entry 1 (site/src/content/docs/a.mdx): its pages show count of site/src/data/numbers.mjs, and the test does not say what that is read from',
	]);
	write(DATE_SOURCES, JSON.stringify({ entries: [{ ...a, sources: ['site/src/data/numbers.mjs', 'site/src/data/rows.mjs'], _via: {} }, b] }));
	assert.deepEqual(readsOf(['site/src/data/rows.mjs']), []);

	// A component that writes what a data module holds into the page carries
	// it: the page shows the component's words around the data, so the entry
	// names the component as well, or says why it moves no page.
	write('src/content/docs/d.mdx', "import Rows from '../../components/Rows.astro';\n\n<Rows />\n");
	write('src/components/Rows.astro', "---\nimport { rows } from '../data/rows.mjs';\n---\n<p>{rows.length} rows</p>\n");
	const d = { pages: [page('d.mdx')], sources: ['site/src/data/rows.mjs'] };
	assert.deepEqual(audit(a, b, d), [
		'entry 3 (site/src/content/docs/d.mdx): its pages show what is written from data by site/src/components/Rows.astro, and neither "sources" nor "_via" names it',
	]);
	assert.deepEqual(audit(a, b, { ...d, sources: [...d.sources, 'site/src/components/Rows.astro'] }), []);
	assert.deepEqual(audit(a, b, { ...d, _via: { 'site/src/components/Rows.astro': 'what it writes around the rows moves no page' } }), []);
	assert.deepEqual(audit(a, b, { ...d, sources: [...d.sources, 'site/src/components/Rows.astro'], _via: { 'site/src/components/Rows.astro': 'site/src/data/rows.mjs' } }), [
		'entry 3 (site/src/content/docs/d.mdx): "_via" explains site/src/components/Rows.astro, which "sources" already names',
	]);
});

test('what the layout shows of other files is on every page, and the entry of the whole tree has to say what dates it', (t) => {
	const root = mkdtempSync(join(tmpdir(), 'content-dates-'));
	t.after(() => rmSync(root, { recursive: true, force: true }));
	const site = join(root, 'repo', 'site');
	const write = (path, text) => {
		mkdirSync(dirname(join(site, path)), { recursive: true });
		writeFileSync(join(site, path), text);
	};
	// A title override that mounts a line drawn from a report, as
	// PageTitle.astro mounts VerifiedBy.astro, and a page that imports nothing.
	write('astro.config.mjs', "export default { integrations: [starlight({ components: {\n  PageTitle: './src/components/Title.astro',\n}, }), ], };\n");
	write('src/components/Title.astro', "---\nimport Line from './Line.astro';\n---\n<Line />\n");
	write('src/components/Line.astro', "---\nimport { report } from '../data/stats.mjs';\n---\n<p>{report.checks.length}</p>\n");
	write('src/data/stats.mjs', 'export const report = { checks: [] };\n');
	write('src/content/docs/a.mdx', 'Plain text.\n');
	const audit = (reads, ...entries) => {
		write(DATE_SOURCES, JSON.stringify({ entries }));
		return auditDateSources(site, reads).problems;
	};
	const reads = { 'site/src/data/stats.mjs': { report: ['docs/report.json'] } };
	assert.deepEqual(audit(reads), [
		'the layout every page is drawn in shows what site/src/data/stats.mjs hold(s), and no entry lists site/src/content/docs/',
	]);
	const tree = { pages: ['site/src/content/docs/'], counts: { line: { report: 'docs/report.json', drawnBy: 'site/src/components/Line.astro' } } };
	assert.deepEqual(audit(reads, tree), [
		'entry 1 (site/src/content/docs/): its pages show the data of site/src/data/stats.mjs, and neither "sources" nor "_via" names it',
	]);
	// The count of the line dates what the report holds, as a source would.
	assert.deepEqual(audit(reads, { ...tree, _via: { 'site/src/data/stats.mjs': 'line' } }), []);
	assert.deepEqual(audit({ 'site/src/data/stats.mjs': { report: ['docs/other.json'] } }, { ...tree, _via: { 'site/src/data/stats.mjs': 'line' } }), [
		'entry 1 (site/src/content/docs/): its pages show report of site/src/data/stats.mjs, read from docs/other.json, which "sources" does not name',
	]);
	// A reason stands for the exports it names, each read where the pages take
	// it: the head of every page may name a release no reader sees. An export it
	// does not name is dated by what it is read from, and one it names that no
	// page takes is a reason left behind.
	const other = { 'site/src/data/stats.mjs': { report: ['docs/other.json'], total: ['docs/other.json'] } };
	const reasoned = (reason) => audit(other, { ...tree, _via: { 'site/src/data/stats.mjs': reason } });
	assert.deepEqual(reasoned('`report`, data for machines, which no reader of a page reads'), []);
	assert.deepEqual(reasoned('data for machines, which no reader of a page reads'), [
		'entry 1 (site/src/content/docs/): its pages show report of site/src/data/stats.mjs, read from docs/other.json, which "sources" does not name',
	]);
	assert.deepEqual(reasoned('`report` and `total`, data for machines, which no reader of a page reads'), [
		'entry 1 (site/src/content/docs/): "_via" gives site/src/data/stats.mjs a reason for total, which its pages do not take',
	]);
	// The whole tree's entry is the layout's, and no page's own: the page that
	// reaches nothing through its own file is not listed for nothing.
	assert.doesNotMatch(audit(reads, { ...tree, _via: { 'site/src/data/stats.mjs': 'line' } }).join('\n'), /is listed, and renders nothing/);
});

test('every page that renders data from outside its file is listed in date-sources.json with all of it, and no other', async () => {
	const { problems, built } = auditDateSources(SITE, READS, await markdownPlugins());
	assert.ok(built > 0, 'the scan found no page built from data, so it is not looking');
	assert.deepEqual(problems, [], `${DATE_SOURCES} has to say what these pages are built from`);
	// The table of what each export is read from covers every export, so a
	// number added to one of these modules has to say where it comes from.
	for (const [module, exports] of Object.entries(READS)) {
		const names = await exportNames(module);
		assert.deepEqual(names.sort(), Object.keys(exports).sort(), `what each export of ${module} is read from`);
	}
});

test('each count in date-sources.json is the number the page shows: files as repo-stats.mjs counts them, lines as conformance-stats.mjs does, a line as the layout draws it', async (t) => {
	const stats = await import(pathToFileURL(join(SITE, 'src', 'data', 'repo-stats.mjs')).href);
	const conformance = await import(pathToFileURL(join(SITE, 'src', 'data', 'conformance-stats.mjs')).href);
	const counts = readDateSources(join(SITE, DATE_SOURCES)).flatMap((entry) => Object.entries(entry.counts));
	assert.ok(counts.some(([, set]) => Array.isArray(set)), 'the landing page counts guides, API pages and fiches');
	assert.ok(counts.some(([, set]) => !Array.isArray(set) && set.lines !== undefined), 'the guide on why phonometry counts the errata entries');
	assert.ok(counts.some(([, set]) => set.report !== undefined), 'every guide is dated by its "Verified by" line');
	assert.ok(counts.some(([, set]) => set.registry !== undefined), 'every page is dated by the line that joins it to the errata registry');
	for (const [name, set] of counts) {
		if (set.drawnBy !== undefined) {
			// The line of each page: the component that draws it is one the
			// layout mounts (through any chain of components), so the count
			// dates the line a reader sees, and the report is the one it reads.
			const drawnBy = resolve(REPO, set.drawnBy);
			const mounted = new Set();
			const walk = (file) => {
				if (mounted.has(file)) return;
				mounted.add(file);
				let text = '';
				try {
					text = readFileSync(file, 'utf8');
				} catch {
					return;
				}
				for (const [, , spec] of text.matchAll(IMPORT)) if (spec.startsWith('.')) walk(resolveImport(file, spec));
			};
			for (const component of layoutComponents()) walk(component);
			assert.ok(mounted.has(drawnBy), `${name}: ${set.drawnBy} is no component the layout mounts`);
			if (set.registry !== undefined) {
				// The line is drawn from the pages the count reads, the corrected
				// works all from the directories it names.
				assert.ok(reach(drawnBy).has('site/src/lib/page-errata.ts'), `${name}: ${set.drawnBy} does not join the pages`);
				const content = `${relative(REPO, join(SITE, 'src', 'content', 'docs')).split(sep).join('/')}/`;
				const read = new Set(filesAtHead(REPO, set.pages));
				const committed = new Set(filesAtHead(REPO, [content]));
				for (const { path, references, corrects } of await readPageReferences(join(SITE, 'src', 'content', 'docs'))) {
					const file = `${content}${path}`;
					const registry = set.registry.some((directory) => file.startsWith(directory));
					if (corrects.length > 0) assert.ok(registry, `${name}: ${file} corrects a work outside the directories it names`);
					if (references.length > 0) assert.ok(!registry, `${name}: ${file} cites works, and is taken for an errata page`);
					if (committed.has(file) && (corrects.length > 0 || references.length > 0)) assert.ok(read.has(file), `${name}: ${file} is not read`);
				}
				continue;
			}
			assert.ok(reach(drawnBy).has('site/src/data/conformance-stats.mjs'), `${name}: ${set.drawnBy} does not read the report`);
			assert.equal(set.report, 'docs/conformance.json', `${name}: the report conformance-stats.mjs reads`);
			continue;
		}
		if (!Array.isArray(set)) {
			assert.equal(typeof conformance[name], 'number', `${name} is no number src/data/conformance-stats.mjs exports`);
			const head = spawnSync('git', ['show', `HEAD:${set.file}`], { cwd: REPO, encoding: 'utf8', maxBuffer: 1 << 28 });
			assert.equal(head.status, 0, head.stderr);
			const dirty = spawnSync('git', ['status', '--porcelain', '--', set.file], { cwd: REPO, encoding: 'utf8' });
			if (dirty.stdout.trim() !== '') {
				t.diagnostic(`${name}: uncommitted changes to ${set.file}, not compared`);
				continue;
			}
			assert.equal(head.stdout.match(new RegExp(set.lines, 'gm'))?.length ?? 0, conformance[name], `${name}: ${set.file} ${set.lines}`);
			continue;
		}
		assert.equal(typeof stats[name], 'number', `${name} is no number src/data/repo-stats.mjs exports`);
		// The comparison is at HEAD, which is what the dates read; a file added
		// or deleted and not committed yet would make it meaningless.
		const dirty = spawnSync('git', ['status', '--porcelain', '--', ...set], { cwd: REPO, encoding: 'utf8' });
		if (dirty.stdout.trim() !== '') {
			t.diagnostic(`${name}: uncommitted changes under its files, not compared`);
			continue;
		}
		assert.equal(filesAtHead(REPO, set).length, stats[name], `${name}: ${set.join(' ')}`);
	}
});

test('each text in date-sources.json is the one the page shows: the fiches reports.mjs reads off the guides, the tables catalogue-pages.ts reads off the catalogue pages, the works the bibliography lists, the lines of pyproject.toml the landing pages show', async (t) => {
	const reports = await import(pathToFileURL(join(SITE, 'src', 'data', 'reports.mjs')).href);
	const repoStats = await import(pathToFileURL(join(SITE, 'src', 'data', 'repo-stats.mjs')).href);
	const entries = readDateSources(join(SITE, DATE_SOURCES));
	const texts = entries.flatMap((entry) => Object.entries(entry.texts)).filter(([, set]) => set.pattern !== undefined);
	assert.ok(texts.some(([name]) => Object.hasOwn(READS['site/src/data/reports.mjs'], name)), 'the index of fiches shows what the guides say of each fiche');
	assert.ok(texts.some(([name]) => name === 'cataloguePages'), 'the finder and the overview count the rows of the tables each catalogue page renders');
	/** Each file a text reads, as HEAD holds it. */
	const atHead = (set) =>
		filesAtHead(REPO, set.files).map((file) => {
			const head = spawnSync('git', ['show', `HEAD:${file}`], { cwd: REPO, encoding: 'utf8', maxBuffer: 1 << 28 });
			assert.equal(head.status, 0, head.stderr);
			return { file, text: head.stdout };
		});
	// A text of the works the pages cite is read off the pages the bibliography
	// of its language is written from, with their titles: the English pages for
	// the English one, the Spanish pages for the Spanish one. The Spanish one
	// also reads each work by the English one it is, so it reads the English
	// pages for their works alone ("frontmatter": "works"), no title of theirs
	// showing on it.
	const bibliography = await import(pathToFileURL(join(SITE, 'src', 'lib', 'bibliography-entries.mjs')).href);
	const content = sitePages().map((file) => relative(REPO, file).split(sep).join('/'));
	const cited = entries.flatMap((entry) =>
		Object.entries(entry.texts).flatMap(([name, set]) => (set.frontmatter === undefined ? [] : [[entry, name, set]])),
	);
	assert.ok(cited.length > 0, 'the bibliography lists what the pages cite');
	for (const [entry, name, set] of cited) {
		assert.equal(typeof bibliography[name], 'function', `${name} is no export of src/lib/bibliography-entries.mjs`);
		const spanish = entry.pages.every((spec) => spec.startsWith('site/src/content/docs/es/')) && set.frontmatter === 'references';
		const dirty = spawnSync('git', ['status', '--porcelain', '--', ...set.files], { cwd: REPO, encoding: 'utf8' });
		if (dirty.stdout.trim() !== '') {
			t.diagnostic(`${name}: uncommitted changes under its files, not compared`);
			continue;
		}
		assert.deepEqual(
			filesAtHead(REPO, set.files).sort(),
			content.filter((path) => spanish === path.startsWith('site/src/content/docs/es/')).sort(),
			`${name} of ${entry.pages[0]}: the pages its bibliography is written from`,
		);
	}
	for (const entry of new Set(cited.map(([entry]) => entry))) {
		const kinds = Object.values(entry.texts).map((set) => set.frontmatter);
		const spanish = entry.pages.every((spec) => spec.startsWith('site/src/content/docs/es/'));
		assert.deepEqual(kinds.sort(), spanish ? ['references', 'works'] : ['references'], `${entry.pages[0]}: what it reads of each language`);
	}
	for (const [name, set] of texts) {
		const module = Object.keys(READS).find((path) => READS[path][name] === 'text');
		assert.ok(module, `${name} is no text an export the test knows reads`);
		// The comparison is at HEAD, which is what the dates read.
		const dirty = spawnSync('git', ['status', '--porcelain', '--', ...set.files], { cwd: REPO, encoding: 'utf8' });
		if (dirty.stdout.trim() !== '') {
			t.diagnostic(`${name}: uncommitted changes under its files, not compared`);
			continue;
		}
		const pattern = new RegExp(set.pattern, 'gm');
		if (module === 'site/src/lib/catalogue-pages.ts') {
			// The tables each catalogue page renders, in its order, as the
			// reader catalogue-pages.ts calls finds them in the page's body.
			assert.equal(name, 'cataloguePages', `${name}: the text of the catalogue pages is the one cataloguePages reads`);
			let pages = 0;
			for (const { file, text } of atHead(set)) {
				const body = text.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, '');
				const read = catalogueSections(body).map(({ key }) => key);
				if (read.length > 0) pages += 1;
				assert.deepEqual([...text.matchAll(pattern)].map(([match]) => catalogueKey(match)), read, `${name}: the tables ${file} renders`);
			}
			assert.ok(pages > 0, `${name}: ${set.files.join(' ')} holds no catalogue page`);
			continue;
		}
		if (module === 'site/src/data/repo-stats.mjs') {
			// What a page shows of pyproject.toml, written again from the lines
			// the pattern matches alone: they hold every key the export reads.
			const lines = atHead(set).flatMap(({ text }) => text.match(pattern) ?? []);
			const project = { name: undefined, requiresPython: undefined, extras: [] };
			for (const line of lines) {
				const at = line.indexOf('=');
				const [key, value] = [line.slice(0, at).trim(), line.slice(at + 1).trim()];
				if (key === 'name') project.name = JSON.parse(value);
				else if (key === 'requires-python') project.requiresPython = JSON.parse(value);
				else project.extras.push({ name: key });
			}
			const shown = { pythonFloor: () => pythonFloorOf(project.requiresPython), installCommand: () => installLine(project) }[name];
			assert.ok(shown, `${name}: the test does not say how repo-stats.mjs reads it`);
			assert.equal(shown(), repoStats[name], `${name}: what ${set.pattern} finds in ${set.files.join(' ')}`);
			continue;
		}
		assert.equal(module, 'site/src/data/reports.mjs', `${name}: the test does not say how ${module} reads it`);
		const matched = new Set();
		for (const { file, text } of atHead(set)) {
			for (const [match] of text.matchAll(pattern)) {
				const fiche = /\bname="([^"]*)"/.exec(match);
				assert.ok(fiche, `${name}: ${file} matches ${set.pattern} with no fiche named in it`);
				matched.add(fiche[1]);
			}
		}
		const shown = reports[name];
		const fiches = (Array.isArray(shown) ? shown : Object.values(shown).flat()).map((report) => report.name);
		assert.ok(fiches.length > 0, `${name} lists no fiche`);
		assert.deepEqual([...matched].sort(), [...new Set(fiches)].sort(), `${name}: the fiches ${set.pattern} finds in ${set.files.join(' ')}`);
	}
});

test('the index of fiches moves with a commit that changes only what a guide says of a fiche, and the errata index with one that changes only how it lists the entries', async (t) => {
	// The site's own entries, on a history where nothing but the declaration
	// in one guide changes, and then nothing but the component that writes
	// each line of the errata index.
	const raw = JSON.parse(readFileSync(join(SITE, DATE_SOURCES), 'utf8'));
	const entryOf = (path) => raw.entries.find((entry) => entry.pages.includes(path));
	const cases = [
		{
			entry: entryOf('site/src/content/docs/reference/reports.mdx'),
			before: (repo) => {
				repo.writeFile('.github/reports/one.pdf', 'one\n');
				repo.write('signals/guide.mdx', guide('A title'));
				repo.write('es/signals/guide.mdx', guide('Un título'));
			},
			change: (repo) => repo.write('signals/guide.mdx', guide('A better title')),
			pages: ['reference/reports.mdx', 'es/reference/reports.mdx'],
		},
		{
			entry: entryOf('site/src/content/docs/reference/errata/index.mdx'),
			before: (repo) => repo.write('reference/errata/iso-1.md', page({ title: 'ISO 1' })),
			change: (repo) => repo.writeFile('site/src/components/ErrataFamily.astro', 'each entry linked by its typeset heading\n'),
			pages: ['reference/errata/index.mdx'],
		},
		{
			entry: entryOf('site/src/content/docs/es/reference/errata/index.mdx'),
			before: (repo) => repo.write('es/reference/errata/iso-1.md', page({ title: 'ISO 1' })),
			change: (repo) => repo.writeFile('site/src/components/ErrataFamily.astro', 'each entry linked by its typeset heading\n'),
			pages: ['es/reference/errata/index.mdx'],
		},
	];
	for (const { entry, before, change, pages } of cases) {
		assert.ok(entry, `an entry for ${pages[0]}`);
		const repo = repository(t);
		for (const spec of entry.pages) repo.writeFile(spec, page());
		for (const spec of entry.sources.filter((spec) => !spec.endsWith('/'))) repo.writeFile(spec, 'one\n');
		before(repo);
		writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [entry] }));
		repo.commit(1);
		change(repo);
		repo.commit(2, 'the index changes for its readers, and no page file does');
		const dates = await repo.dates();
		for (const path of pages) assert.equal(day(dates, path), '2026-01-02', path);
	}
});

test('the catalogue pages move with a commit that changes only the words of the overview list or of the finder', async (t) => {
	// The site's own entries for the catalogue pages, on a history where no
	// page and no catalogue changes, and only the component that writes the
	// overview's list, or the one that writes the finder, does.
	const raw = JSON.parse(readFileSync(join(SITE, DATE_SOURCES), 'utf8'));
	for (const lang of ['', 'es/']) {
		const dir = `${lang}reference/catalogues/`;
		const entry = raw.entries.find((candidate) => candidate.pages.includes(`site/src/content/docs/${dir}`));
		assert.ok(entry, `an entry for site/src/content/docs/${dir}`);
		const cases = [
			['site/src/components/CatalogueIndex.astro', [`${dir}index.mdx`]],
			['site/src/components/CatalogueFinder.astro', [`${dir}index.mdx`, `${dir}carpets.mdx`]],
		];
		for (const [component, pages] of cases) {
			const repo = repository(t);
			for (const path of [`${dir}index.mdx`, `${dir}carpets.mdx`]) repo.write(path, page());
			for (const spec of entry.sources) repo.writeFile(spec, 'one\n');
			repo.writeFile(component, 'one\n');
			writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [entry] }));
			repo.commit(1);
			repo.writeFile(component, 'two\n');
			repo.commit(2, 'the component changes what the pages say, and no page file does');
			const dates = await repo.dates();
			for (const path of pages) assert.equal(day(dates, path), '2026-01-02', `${path} after a commit to ${component} alone`);
		}
	}
});

test('the bibliography moves with a commit that changes the works a page cites, the title of a page of its language that cites or the bibliography data, and with none that changes only the rest of a page', async (t) => {
	// The site's own entries for the two bibliographies. Their lists are written
	// at build time from every page's references (src/lib/remark-bibliography.mjs),
	// each entry closed by the pages that cite its work, named by their titles,
	// so neither page's own file changes when a list does.
	const raw = JSON.parse(readFileSync(join(SITE, DATE_SOURCES), 'utf8'));
	const cited = (title, work, body = 'The text.\n', ...fields) =>
		page({ title, body, extra: ['references:', '  - type: book', `    title: "${work}"`, '    year: 2001', ...fields] });
	// A work src/data/bibliography.mjs holds a note for: the bibliography
	// shows that note, never the page's.
	const described = (note) =>
		page({
			title: 'A guide',
			body: 'The text.\n',
			extra: ['references:', '  - type: book', '    authors: ["Kinsler, L. E."]', '    title: "Fundamentals of Acoustics"', '    year: 2000', '    publisher: Wiley', `    note: "${note}"`],
		});
	for (const path of ['reference/bibliography.md', 'es/reference/bibliography.md']) {
		const entry = raw.entries.find((candidate) => candidate.pages.includes(`site/src/content/docs/${path}`));
		assert.ok(entry, `an entry of ${DATE_SOURCES} lists ${path}`);
		const citing = path.startsWith('es/') ? 'es/signals/guide.mdx' : 'signals/guide.mdx';
		const cases = [
			['a page cites another work', (repo) => repo.write(citing, cited('A guide', 'Another work')), '2026-01-02'],
			['a page that cites is retitled', (repo) => repo.write(citing, cited('A better guide', 'A work')), '2026-01-02'],
			[
				'the notes and sections of the bibliography change',
				(repo) => repo.writeFile('site/src/data/bibliography.mjs', 'two\n'),
				'2026-01-02',
			],
			['a page that cites changes its text alone', (repo) => repo.write(citing, cited('A guide', 'A work', 'Other text.\n')), '2026-01-01'],
			// What a page marks on a work reaches no entry: its chips, its
			// structured data and its catalogue tables are the page's.
			[
				'a page marks the work it cites primary, not implemented, or the source of a table',
				(repo) => repo.write(citing, cited('A guide', 'A work', 'The text.\n', '    primary: true', '    tables: ["a-2001-table-1"]')),
				'2026-01-01',
			],
			['a page changes its note on a work the data has no note for', (repo) => repo.write(citing, cited('A guide', 'A work', 'The text.\n', '    note: "Why."')), '2026-01-02'],
			['a page that cites nothing is retitled', (repo) => repo.write('signals/other.mdx', page({ title: 'Other, retitled' })), '2026-01-01'],
			// The Spanish lists name Spanish pages only, and read an English page
			// for the works it cites alone, so an English title moves only the
			// English bibliography.
			[
				'an English page that cites is retitled',
				(repo) => repo.write('signals/english.mdx', cited('A better English guide', 'A work')),
				path.startsWith('es/') ? '2026-01-01' : '2026-01-02',
			],
			['an English page cites another work', (repo) => repo.write('signals/english.mdx', cited('An English guide', 'Another work')), '2026-01-02'],
		];
		for (const [what, change, expected] of cases) {
			const repo = repository(t);
			repo.write(path, page({ title: 'Bibliography' }));
			for (const spec of entry.sources.filter((spec) => !spec.endsWith('/'))) repo.writeFile(spec, 'one\n');
			repo.write(citing, cited('A guide', 'A work'));
			repo.write('signals/english.mdx', cited('An English guide', 'A work'));
			repo.write('signals/other.mdx', page({ title: 'Other' }));
			writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [entry] }));
			repo.commit(1);
			change(repo);
			repo.commit(2, what);
			assert.equal(day(await repo.dates(), path), expected, `${path}: ${what}`);
		}
		const repo = repository(t);
		repo.write(path, page({ title: 'Bibliography' }));
		for (const spec of entry.sources.filter((spec) => !spec.endsWith('/'))) repo.writeFile(spec, 'one\n');
		repo.write(citing, described('Why the guide cites it.'));
		repo.write('signals/english.mdx', cited('An English guide', 'A work'));
		writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [entry] }));
		repo.commit(1);
		repo.write(citing, described('Why the guide cites it, reworded.'));
		repo.commit(2, 'a page rewords its note on a work the bibliography describes itself');
		assert.equal(day(await repo.dates(), path), '2026-01-01', `${path}: a note the bibliography replaces`);
	}
	// A Spanish page that translates the title cites the work under an id of
	// its own; the Spanish bibliography files it under the English work's, by
	// the reference at its place on the English twin, and shows that work's
	// note: rewording the page's moves nothing.
	const entry = raw.entries.find((candidate) => candidate.pages.includes('site/src/content/docs/es/reference/bibliography.md'));
	const translated = (note) =>
		page({
			title: 'Una guía',
			body: 'El texto.\n',
			extra: ['references:', '  - type: book', '    authors: ["Kinsler, L. E."]', '    title: "Fundamentos de Acústica"', '    year: 2000', '    publisher: Wiley', `    note: "${note}"`],
		});
	const repo = repository(t);
	repo.write('es/reference/bibliography.md', page({ title: 'Bibliografía' }));
	for (const spec of entry.sources.filter((spec) => !spec.endsWith('/'))) repo.writeFile(spec, 'one\n');
	repo.write('signals/guide.mdx', described('Why the guide cites it.'));
	repo.write('es/signals/guide.mdx', translated('Por qué la guía la cita.'));
	writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [entry] }));
	repo.commit(1);
	repo.write('es/signals/guide.mdx', translated('Por qué la guía la cita, con otras palabras.'));
	repo.commit(2, 'a Spanish page rewords its note on a work whose title it translates');
	assert.equal(day(await repo.dates(), 'es/reference/bibliography.md'), '2026-01-01', 'a note on a translated work the bibliography replaces');
});

test('every catalogue page moves with a commit that moves a table from one catalogue page to another', async (t) => {
	// The site's own entries for the catalogue pages, on a history where no
	// catalogue data and no component changes: a table leaves one page for
	// another, so the rows the finder on every page and the overview's list
	// count for those two pages change, on the pages that did not change too.
	const raw = JSON.parse(readFileSync(join(SITE, DATE_SOURCES), 'utf8'));
	const tag = (key, lang) => `<Catalogues catalogue="${key}" lang="${lang}" />`;
	const catalogue = (lang, ...keys) => page({ body: `${keys.map((key) => `## ${key}\n\nWhat ${key} holds.\n\n${tag(key, lang)}\n`).join('\n')}` });
	const dated = {};
	for (const [prefix, lang] of [['', 'en'], ['es/', 'es']]) {
		const dir = `${prefix}reference/catalogues/`;
		const entry = raw.entries.find((candidate) => candidate.pages.includes(`site/src/content/docs/${dir}`));
		assert.ok(entry, `an entry for site/src/content/docs/${dir}`);
		const repo = repository(t);
		repo.write(`${dir}index.mdx`, page({ title: 'Catalogues' }));
		repo.write(`${dir}carpets.mdx`, catalogue(lang, 'carpets', 'underlays'));
		repo.write(`${dir}floors.mdx`, catalogue(lang, 'floors'));
		repo.write(`${dir}solids.mdx`, catalogue(lang, 'solids'));
		for (const spec of entry.sources) repo.writeFile(spec, 'one\n');
		writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [entry] }));
		repo.commit(1);
		repo.write(`${dir}carpets.mdx`, catalogue(lang, 'carpets'));
		repo.write(`${dir}floors.mdx`, catalogue(lang, 'floors', 'underlays'));
		repo.commit(2, 'the underlays table moves from the carpets page to the floors page');
		const dates = await repo.dates();
		for (const name of ['index.mdx', 'solids.mdx']) dated[`${dir}${name}`] = day(dates, `${dir}${name}`);
	}
	assert.deepEqual(dated, Object.fromEntries(Object.keys(dated).map((path) => [path, '2026-01-02'])));
});

test('the landing page moves with a commit that changes only how its numbers are computed', async (t) => {
	// The site's own entry for the landing page, on a history where nothing it
	// counts changes and only the module that computes the numbers does: the
	// guides went from 163 to 168 that way, by a change to the topics
	// repo-stats.mjs counts, with no guide added or removed.
	const raw = JSON.parse(readFileSync(join(SITE, DATE_SOURCES), 'utf8'));
	const landing = raw.entries.find((entry) => entry.pages.includes('site/src/content/docs/index.mdx'));
	/** A file each pathspec matches: a topic's guide, an API page, a fiche. */
	const instance = (spec) =>
		spec
			.replace(/^:\([^)]*\)/, '')
			.replaceAll('{topic}', domainIds[0])
			.replaceAll('**/', '')
			.replaceAll('*', 'one')
			.replace(/\/$/, '/one.mdx');
	for (const module of ['site/src/data/repo-stats.mjs', 'site/src/data/conformance-stats.mjs']) {
		const repo = repository(t);
		for (const spec of landing.pages) repo.writeFile(spec, page());
		for (const spec of landing.sources) repo.writeFile(spec.endsWith('/') ? `${spec}One.astro` : spec, 'one\n');
		for (const set of Object.values(landing.counts)) {
			for (const spec of set.filter((spec) => !spec.startsWith(':(exclude'))) repo.writeFile(instance(spec), 'one\n');
		}
		for (const set of Object.values(landing.texts ?? {})) for (const spec of set.files) repo.writeFile(spec, 'requires-python = ">=3.12"\n');
		repo.writeFile(module, 'export const counted = 1;\n');
		writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [landing] }));
		repo.commit(1);
		repo.writeFile(module, 'export const counted = 2;\n');
		repo.commit(2, `${module} counts another way`);
		assert.equal(day(await repo.dates(), 'index.mdx'), '2026-01-02', `a commit to ${module} alone`);
	}
});

test('a source moves its page only with a commit that changes what it renders, not a comment, the layout of its code or the old base path of its links', async (t) => {
	// The landing pages were dated by a commit that changed one JSDoc line of
	// home.ts, and the bibliography by one that took the old base path out of
	// a note's link in bibliography.mjs and changed a doc comment of
	// bibliography-entries.mjs: none of them changed a word either page shows.
	const repo = repository(t);
	for (const name of ['a', 'b', 'c', 'd', 'e']) repo.write(`${name}.mdx`, page());
	repo.writeFile('site/src/data/shared.ts', "/** The DOI. */\nconst DOI = '10.1/a';\nexport { DOI };\n");
	repo.writeFile('site/src/data/notes.mjs', "export const notes = { a: 'See [b](/phonometry/b/).' };\n");
	repo.writeFile('site/src/data/shown.mjs', "// The words.\nexport const words = 'one';\n");
	repo.writeFile('site/src/data/moved.mjs', "export const notes = { a: 'See [b](/b/).' };\n");
	repo.writeFile('site/src/data/held.mjs', "// The note.\nexport const note = 'See [b](/phonometry/b/).';\n");
	repo.commit(1);
	repo.writeFile('site/src/data/shared.ts', "/**\n * The DOI, which both pages show.\n */\nconst DOI =  '10.1/a';\n\nexport { DOI };\n");
	repo.writeFile('site/src/data/notes.mjs', "export const notes = { a: 'See [b](/b/).' };\n");
	repo.writeFile('site/src/data/shown.mjs', "// The words.\nexport const words = 'two';\n");
	repo.writeFile('site/src/data/moved.mjs', "export const notes = { a: 'See [b](/phonometry/b/).' };\n");
	repo.writeFile('site/src/data/held.mjs', "// The note, which keeps its link.\nexport const note = 'See [b](/phonometry/b/).';\n");
	repo.commit(2, 'a comment and the layout; a link through the old base path; a word; a link given the old base');
	repo.sources(
		{ pages: ['site/src/content/docs/a.mdx'], sources: ['site/src/data/shared.ts'] },
		{ pages: ['site/src/content/docs/b.mdx'], sources: ['site/src/data/notes.mjs'] },
		{ pages: ['site/src/content/docs/c.mdx'], sources: ['site/src/data/shown.mjs'] },
		{ pages: ['site/src/content/docs/d.mdx'], sources: ['site/src/data/moved.mjs'] },
		{ pages: ['site/src/content/docs/e.mdx'], sources: ['site/src/data/held.mjs'] },
	);
	repo.commit(3, 'the list');
	const dates = await repo.dates();
	assert.equal(day(dates, 'a.mdx'), '2026-01-01', 'a comment and the layout of the code');
	assert.equal(day(dates, 'b.mdx'), '2026-01-01', 'the old base path taken out of a link');
	assert.equal(day(dates, 'c.mdx'), '2026-01-02', 'a word the page shows');
	assert.equal(day(dates, 'd.mdx'), '2026-01-02', 'a link sent through the old base path, which the rule does not pass over');
	assert.equal(day(dates, 'e.mdx'), '2026-01-01', 'a comment of a module that still holds a link through the old base path');
});

test('the landing page moves with the Python floor and the install line, and not with another key of pyproject.toml', async (t) => {
	const raw = JSON.parse(readFileSync(join(SITE, DATE_SOURCES), 'utf8'));
	const landing = raw.entries.find((entry) => entry.pages.includes('site/src/content/docs/index.mdx'));
	const pyproject = ({ python = '>=3.12', license = 'MIT', homepage = 'https://docs.jmrp.io/phonometry/' } = {}) =>
		[
			'[project]',
			'name = "phonometry"',
			`requires-python = "${python}"`,
			`license = "${license}"`,
			'',
			'[project.urls]',
			`Homepage = "${homepage}"`,
			'',
			'[project.optional-dependencies]',
			'plot = ["matplotlib"]',
			'full = ["phonometry[plot]"]',
			'',
		].join('\n');
	const story = async (last) => {
		const repo = repository(t);
		repo.write('index.mdx', page());
		for (const spec of landing.sources) repo.writeFile(spec.endsWith('/') ? `${spec}One.astro` : spec, 'one\n');
		for (const set of Object.values(landing.counts)) {
			for (const spec of set.filter((spec) => !spec.startsWith(':(exclude'))) {
				repo.writeFile(spec.replace(/^:\([^)]*\)/, '').replaceAll('{topic}', domainIds[0]).replaceAll('**/', '').replaceAll('*', 'one').replace(/\/$/, '/one.mdx'), 'one\n');
			}
		}
		repo.writeFile('pyproject.toml', pyproject());
		writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [landing] }));
		repo.commit(1);
		repo.writeFile('pyproject.toml', pyproject({ license: 'MIT AND LicenseRef-EASA-ANP', homepage: 'https://phonometry.dev/' }));
		repo.commit(2, 'the licence expression and the project links, which the page does not show');
		if (last) {
			repo.writeFile('pyproject.toml', last);
			repo.commit(3, 'what the page shows');
		}
		return day(await repo.dates(), 'index.mdx');
	};
	assert.equal(await story(), '2026-01-01', 'metadata the landing page does not show');
	const shown = pyproject({ license: 'MIT AND LicenseRef-EASA-ANP', homepage: 'https://phonometry.dev/' });
	assert.equal(await story(shown.replace('>=3.12', '>=3.13')), '2026-01-03', 'the Python floor');
	assert.equal(await story(shown.replace('full = ["phonometry[plot]"]\n', '')), '2026-01-03', 'the extra the install line installs');
});

test('the index of fiches does not move with a commit to the module that reads it, only with one to what it reads', async (t) => {
	// 031ad9088 wrote the base path of reports.mjs through basePath while it
	// was still /phonometry: the code changed, and no line the index shows did.
	const raw = JSON.parse(readFileSync(join(SITE, DATE_SOURCES), 'utf8'));
	const reports = raw.entries.find((entry) => entry.pages.includes('site/src/content/docs/reference/reports.mdx'));
	const repo = repository(t);
	for (const spec of reports.pages) repo.writeFile(spec, page());
	for (const spec of reports.sources) repo.writeFile(spec, 'one\n');
	repo.writeFile('site/src/data/reports.mjs', "export const base = '/phonometry';\n");
	repo.write('signals/guide.mdx', guide('First title'));
	repo.writeFile('.github/reports/one.pdf', 'pdf\n');
	writeFileSync(join(repo.site, DATE_SOURCES), JSON.stringify({ entries: [reports] }));
	repo.commit(1);
	repo.writeFile('site/src/data/reports.mjs', "import { basePath } from './site.mjs';\nexport const base = basePath;\n");
	repo.commit(2, 'the base path read from site.mjs');
	const dates = await repo.dates();
	assert.equal(day(dates, 'reference/reports.mdx'), '2026-01-01');
	assert.equal(day(dates, 'es/reference/reports.mdx'), '2026-01-01');
});

// --- The sitemap, stamped the way the build does it ----------------------

/**
 * Write a sitemap listing `routes` into the site's build and run the stamp,
 * handing it the site as `siteRoot` spells it.
 */
function stamp(repo, routes, siteRoot = repo.site) {
	const dist = join(repo.site, 'dist');
	mkdirSync(dist, { recursive: true });
	const urls = routes.map((route) => `<url><loc>${siteUrl}${basePath}/${route}</loc></url>`).join('');
	writeFileSync(
		join(dist, 'sitemap-index.xml'),
		`<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">` +
			`<sitemap><loc>${siteUrl}${basePath}/sitemap-0.xml</loc></sitemap></sitemapindex>`,
	);
	writeFileSync(
		join(dist, 'sitemap-0.xml'),
		`<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls}</urlset>`,
	);
	const ran = spawnSync(process.execPath, [STAMP, siteRoot], { env: repo.env, encoding: 'utf8' });
	const xml = readFileSync(join(dist, 'sitemap-0.xml'), 'utf8');
	const lastmod = (route) =>
		new RegExp(`<loc>${RegExp.escape(`${siteUrl}${basePath}/${route}`)}</loc><lastmod>([^<]+)</lastmod>`).exec(xml)?.[1];
	return { status: ran.status, out: ran.stdout, err: ran.stderr, lastmod };
}

/** The `[address, date]` of every entry of one of the build's sitemap indexes. */
function indexEntries(repo, name = 'sitemap-index.xml') {
	const xml = readFileSync(join(repo.site, 'dist', name), 'utf8');
	return [...xml.matchAll(/<sitemap>([\s\S]*?)<\/sitemap>/g)].map(([, block]) => [
		/<loc>([^<]+)<\/loc>/.exec(block)?.[1],
		...Array.from(block.matchAll(/<lastmod>([^<]*)<\/lastmod>/g), ([, date]) => date),
	]);
}

test('the sitemap gives a page the date of its last content change, and a section the date of its index', async (t) => {
	const repo = repository(t);
	repo.write('index.mdx', page());
	repo.write('guide.mdx', page());
	repo.write('section/index.mdx', page());
	repo.write('es/index.mdx', page());
	repo.commit(1);
	repo.write('guide.mdx', page({ body: 'Edited.\n' }));
	repo.commit(2);
	repo.write('guide.mdx', page({ description: 'Cut to 160 characters.', body: 'Edited.\n' }));
	repo.write('section/index.mdx', page({ description: 'Cut to 160 characters.' }));
	repo.commit(3);
	const ran = stamp(repo, ['', 'guide/', 'section/', 'es/']);
	assert.equal(ran.status, 0, ran.err);
	assert.equal(ran.lastmod(''), '2026-01-01');
	assert.equal(ran.lastmod('guide/'), '2026-01-02');
	assert.equal(ran.lastmod('section/'), '2026-01-01');
	assert.equal(ran.lastmod('es/'), '2026-01-01');
	assert.match(ran.out, /stamped 4 URLs/);
});

test('an index names each sitemap with the date of its newest page', async (t) => {
	const repo = repository(t);
	repo.write('index.mdx', page());
	repo.write('guide.mdx', page());
	repo.write('es/index.mdx', page());
	repo.commit(1);
	repo.write('guide.mdx', page({ body: 'Edited.\n' }));
	repo.commit(2);
	repo.write('es/index.mdx', page({ body: 'Editada.\n' }));
	repo.commit(3);
	const dist = join(repo.site, 'dist');
	const shard = (n) => `${siteUrl}${basePath}/sitemap-${n}.xml`;
	const urlset = (...routes) =>
		`<urlset>${routes.map((route) => `<url><loc>${siteUrl}${basePath}/${route}</loc></url>`).join('')}</urlset>`;
	const entries = [0, 1].map((n) => `<sitemap>\n    <loc>${shard(n)}</loc>\n  </sitemap>`);
	mkdirSync(dist, { recursive: true });
	writeFileSync(join(dist, 'sitemap-0.xml'), urlset('guide/', ''));
	writeFileSync(join(dist, 'sitemap-1.xml'), urlset('es/'));
	writeFileSync(join(dist, 'sitemap-index.xml'), `<sitemapindex>${entries.join('')}</sitemapindex>`);
	// The index kept by hand, as public/sitemap.xml is, a comment before it.
	writeFileSync(join(dist, 'sitemap.xml'), `<!-- Its <url> blocks: none. -->\n<sitemapindex>${entries[0]}</sitemapindex>`);
	const run = () => spawnSync(process.execPath, [STAMP, repo.site], { env: repo.env, encoding: 'utf8' });

	let ran = run();
	assert.equal(ran.status, 0, ran.stderr);
	const dated = [
		[shard(0), '2026-01-02'],
		[shard(1), '2026-01-03'],
	];
	assert.deepEqual(indexEntries(repo), dated);
	assert.deepEqual(indexEntries(repo, 'sitemap.xml'), dated.slice(0, 1));

	// A second run changes nothing, and a date that fell behind is replaced.
	const index = join(dist, 'sitemap-index.xml');
	const stamped = readFileSync(index, 'utf8');
	ran = run();
	assert.equal(ran.status, 0, ran.stderr);
	assert.equal(readFileSync(index, 'utf8'), stamped);
	writeFileSync(index, stamped.replace('2026-01-02', '2025-12-31'));
	ran = run();
	assert.equal(ran.status, 0, ran.stderr);
	assert.deepEqual(indexEntries(repo), dated);

	// An entry of the hand-kept index that the build's own does not list, and a
	// sitemap with no page to date it by.
	writeFileSync(join(dist, 'sitemap.xml'), `<sitemapindex><sitemap><loc>${shard(7)}</loc></sitemap></sitemapindex>`);
	ran = run();
	assert.equal(ran.status, 1);
	assert.match(ran.stderr, /FAIL dist\/sitemap\.xml lists .*sitemap-7\.xml, which sitemap-index\.xml does not/);
	writeFileSync(join(dist, 'sitemap-1.xml'), urlset());
	ran = run();
	assert.equal(ran.status, 1);
	assert.match(ran.stderr, /FAIL the sitemap index lists .*sitemap-1\.xml, which lists no page/);
});

test('a site reached through a symbolic link is dated as the directory the link names', async (t) => {
	const repo = repository(t);
	repo.write('index.mdx', page());
	repo.write('guide.mdx', page());
	repo.commit(1);
	repo.write('guide.mdx', page({ body: 'Edited.\n' }));
	repo.commit(2);
	// macOS hands out its temporary directory through such a link, and git
	// names the work tree by the directory it points to.
	const link = join(repo.root, 'link');
	symlinkSync(repo.work, link, 'dir');
	const site = join(link, 'site');
	const dates = await loadContentDates({ siteRoot: site });
	assert.equal(isoDay(dates.dateOf(join(site, 'src', 'content', 'docs', 'guide.mdx'))), '2026-01-02');
	assert.equal(isoDay(dates.dateOf('src/content/docs/index.mdx')), '2026-01-01');
	assert.equal(day(dates, 'guide.mdx'), '2026-01-02', 'the real path and the linked one are one page');
	const ran = stamp(repo, ['', 'guide/'], site);
	assert.equal(ran.status, 0, ran.err);
	assert.equal(ran.lastmod(''), '2026-01-01');
	assert.equal(ran.lastmod('guide/'), '2026-01-02');
});

test('a sitemap URL with no source fails the build, listed with every other one', async (t) => {
	const repo = repository(t);
	repo.write('guide.mdx', page());
	repo.commit(1);
	const ran = stamp(repo, ['guide/', 'gone/', 'also-gone/']);
	assert.equal(ran.status, 1);
	assert.match(ran.err, /FAIL 2 sitemap URL\(s\) map to no file/);
	assert.match(ran.err, /\/gone\/\n.*\/also-gone\//);
	assert.equal(ran.lastmod('guide/'), undefined, 'nothing is written when a URL has no source');
});

test('a sitemap that cannot be dated fails the build instead of taking guessed dates', async (t) => {
	const repo = repository(t);
	repo.write('guide.mdx', page());
	repo.commit(1);
	rmSync(join(repo.work, '.git'), { recursive: true, force: true });
	const ran = stamp(repo, ['guide/']);
	assert.equal(ran.status, 1);
	assert.match(ran.err, /FAIL the page dates cannot be read/);
	assert.equal(ran.lastmod('guide/'), undefined);
});

test('a build with no sitemap to stamp fails instead of publishing one without dates', async (t) => {
	const repo = repository(t);
	repo.write('guide.mdx', page());
	repo.commit(1);
	const dist = join(repo.site, 'dist');
	mkdirSync(dist, { recursive: true });
	const run = () => spawnSync(process.execPath, [STAMP, repo.site], { env: repo.env, encoding: 'utf8' });

	let ran = run();
	assert.equal(ran.status, 1);
	assert.match(ran.stderr, /FAIL .*sitemap-index\.xml does not exist/);

	writeFileSync(join(dist, 'sitemap-index.xml'), '<sitemapindex></sitemapindex>');
	ran = run();
	assert.equal(ran.status, 1);
	assert.match(ran.stderr, /FAIL .*lists no sitemap/);

	writeFileSync(
		join(dist, 'sitemap-index.xml'),
		`<sitemapindex><sitemap><loc>${siteUrl}${basePath}/sitemap-renamed.xml</loc></sitemap></sitemapindex>`,
	);
	ran = run();
	assert.equal(ran.status, 1);
	assert.match(ran.stderr, /FAIL the sitemap index lists .*sitemap-renamed\.xml, which the build did not write/);
});

test('a content date is stated to the second, so two changes on one day give two dates', () => {
	// The footer and the Markdown copy state it, and the edge serves it as the
	// Last-Modified of both: by the day alone, the second change of a day would
	// look no newer than the first to a client that asks with If-Modified-Since.
	const morning = new Date('2026-11-14T09:19:00Z');
	const evening = new Date('2026-11-14T20:17:00Z');
	assert.equal(isoDay(morning), isoDay(evening));
	assert.equal(isoInstant(morning), '2026-11-14T09:19:00Z');
	assert.equal(isoInstant(evening), '2026-11-14T20:17:00Z');
	assert.equal(isoInstant(new Date('2026-11-14T20:17:00.999Z')), '2026-11-14T20:17:00Z', 'cut to the second, as HTTP dates are');
	assert.equal(isoDay(new Date(isoInstant(evening))), isoDay(evening), 'on the day the sitemap gives');
});
