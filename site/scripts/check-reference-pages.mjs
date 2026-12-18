// Behaviour checks for the two largest reference pages, which were slimmed
// and split so that a search engine reads all of them.
//
// The conformance report lost every byte a row did not need: the scoped
// class on each element, the lowercased copy of the row's text the search
// used to read, the class on each numeric cell and the SVG of each verdict
// mark. What has to survive that is behaviour, and only a browser can show
// it: the search still finds a row by the citation as the source writes it,
// a citation of several documents pasted whole included, the domain and
// failing filters still narrow the tables, a link to one row still opens the
// section that holds it, as does a link to the section itself from a guide's
// "Verified by" line, and the marks are still drawn, each section heading
// keeping Starlight's disclosure chevron beside its own. That line, under the
// title of each guide whose standards the report checks, is read as a reader
// reads it: a sentence, with a space before each domain it links and counts
// that add up. So is the line that joins a page to the errata registry.
//
// The report itself became an index and one page per topic, so those cases
// are read on the topic page that holds the rows they are about, and the
// index is held to what the split must not lose: a link written against the
// single page, to a domain, a row or one of its three tables, lands where
// that is now, with the section open and clear of the bars held over the
// page, on a desktop and on a phone; every topic links its page and lists
// its domains with the standards they are judged against; and no page of the
// report is over half the size cap. A topic page's controls are read as a
// reader meets them: its search is the first thing of the report a keyboard
// reaches, its counter is a live region that says what is left, the failing
// filter is there only while something fails, and the verdict word of a row
// is the row's own link, out of the tab order, that copies its address. The
// finder of the index finds a domain by a standard its title does not name,
// by one its line leaves in "and N more", with or without its edition, and
// by the name of its topic, and hands its query to the topic page and back;
// and the topic page finds, by the same rule of each word on its own, rows of
// every domain the finder found by its topic, its title or a document its
// checks read, that document asked for with its edition first included. A
// link to a row the query hides opens the row, and the counter counts it,
// until the reader follows another link or none, which puts the query back;
// a fragment with a broken escape stops nothing, and a landing still pending
// while the page loads keeps to the link followed last. Each row's link is
// named by the documents and the quantity of its row, a copy the browser
// cannot make says so, and a second copy's notice stands its full time; with
// no section left the button that opens them all is not offered. A query the
// index finds a domain by through two documents that separate rows cite
// shows that domain on its topic page, and one it finds no domain by widens
// none there. A figure is never cut between two of its characters. And no
// paragraph of either runs past 80 words. Printed, a topic page opens every
// domain the filter leaves and its key, drops its controls and the page
// actions, draws its tables and fits them to a landscape sheet with their
// heading, at a reader's larger font too, and keeps the light theme's text
// colours when it is printed from the dark one; the index printed portrait
// at a larger font stays within its sheet.
//
// The errata registry became an index and one page per document family. A
// link written against the old single page, `/reference/errata/#<entry>`,
// has to land on the entry's new page, and a fragment the index holds itself
// has to stay where it is. The index lists every entry as its heading reads,
// mathematics typeset, not as the plain text a typeset formula leaves behind.
// And a family page is ranked in the site search by an empty title rather
// than its own, which the search panel must still show
// (src/lib/search-ui.mjs): the index check in check-search-designation.mjs
// reads Pagefind directly and never sees the panel.
//
// The published catalogues became an overview and one page per catalogue,
// with the markup of their rows cut to what a row's position does not say.
// The finder that was the one place to choose a catalogue, a material and a
// table now chooses among pages: it still lists every catalogue with its row
// count and opens the chosen one at its table, but only from the button
// beside the select, so a keyboard reader can walk the list by arrow or by
// letter without leaving the page; it filters the rows by name (on the
// Spanish page by the book's English name too) and by published table, and
// says so when nothing is left; every word its filter suggests, on every
// catalogue page and in both languages, finds a row of that catalogue
// through the finder itself; the marks still open their explanation on a
// click; and a phone still gets each row as a card, labelled by its column,
// with the cells the row does not have left out. A link to a section of the
// old single page has to land on that catalogue's page, and a link to the
// second table of a page on that table, not on the panel above the first.
//
// Usage: node scripts/check-reference-pages.mjs [--base http://localhost:4321]
import { readFileSync } from 'node:fs';

import { catalogueSlugs, conformanceTopicIds } from '../src/data/topics.mjs';
import { BASE_PATH, baseFrom, createExpect, launchBrowser } from './shared/audit.mjs';

const BASE = baseFrom();
const conformance = JSON.parse(readFileSync(new URL('../../docs/conformance.json', import.meta.url), 'utf8'));
const browser = await launchBrowser();
const { expect, failures } = createExpect();

/** Load a page with its scripts run, and hand back the tab. */
async function open(path) {
	const page = await browser.newPage();
	await page.setViewport({ width: 1280, height: 900 });
	await page.goto(`${BASE}${BASE_PATH}${path}`, { waitUntil: 'networkidle0', timeout: 90000 });
	return page;
}

// --- The conformance report ------------------------------------------------

// The report is an index and one page per topic. The search, the filters and
// the anchors are a topic page's, so they are read on the page that holds the
// rows each case is about: the room acoustics rows on buildings, the filter
// standards on signals, the sound power citations on devices.
const TOPIC_CASES = [
	{ topic: 'buildings', queries: ['ISO 3382-1'] },
	{ topic: 'signals', queries: ['ANSI S1.11-2004', 'ANSI S1.11:2004', 'IEC 61260-1'] },
	{ topic: 'devices', queries: [], cite: 'ISO 3747:2010 Eq. 11 vs ISO 3741:2010 Eq. 21' },
];

for (const { path, queries, cite: fixedCite } of TOPIC_CASES.flatMap((entry) =>
	['', '/es'].map((prefix) => ({ ...entry, path: `${prefix}/reference/conformance/${entry.topic}/` })),
)) {
	const page = await open(path);

	const controls = await page.evaluate(() => {
		const box = document.querySelector('[data-controls]');
		return { present: !!box, shown: !!box && !box.hidden };
	});
	expect(`${path}: the controls are offered once the script runs`, controls, {
		present: true,
		shown: true,
	});

	/** Type a query into the search and report what the tables then show. */
	const search = async (query) => {
		await page.$eval('[data-search]', (input) => {
			input.value = '';
		});
		await page.type('[data-search]', query);
		return page.evaluate(() => {
			const rows = [...document.querySelectorAll('tr[data-verdict]')];
			const visible = rows.filter((row) => !row.hidden && !row.closest('details')?.hidden);
			return {
				total: rows.length,
				visible: visible.length,
				standards: visible.map((row) => row.cells[1].textContent.replace(/\s+/g, ' ').trim()),
				cites: visible.map((row) => row.dataset.cite ?? ''),
				// Everything the search reads: every cell but the verdict.
				texts: visible.map((row) =>
					[...row.cells]
						.slice(1)
						.map((cell) => cell.textContent)
						.join(' ')
						.replace(/\s+/g, ' '),
				),
			};
		});
	};

	// A designation finds its rows and only rows that name it.
	if (queries.includes('ISO 3382-1')) {
		const got = await search('ISO 3382-1');
		expect(
			`${path}: searching "ISO 3382-1" narrows the report to rows that name it`,
			{
				some: got.visible > 0,
				fewer: got.visible < got.total,
				allName: got.standards.every((text) => text.toLowerCase().includes('iso 3382-1')),
			},
			{ some: true, fewer: true, allName: true },
		);
	}

	// The citation as the source writes it. ANSI prints its edition after a
	// hyphen, and the row shows it after a colon; both find the row.
	for (const query of ['ANSI S1.11-2004', 'ANSI S1.11:2004'].filter((query) => queries.includes(query))) {
		const got = await search(query);
		expect(
			`${path}: searching "${query}" finds the rows that cite ANSI S1.11-2004`,
			{
				some: got.visible > 0,
				allName: got.standards.every((text) => text.includes('ANSI S1.11:2004')),
			},
			{ some: true, allName: true },
		);
	}

	// A part number is not a prefix of an edition: "IEC 61260-1" must not
	// find the rows of IEC 61260:1995. A row may name part 1 outside its
	// citation (a quantity "of IEC 61260-1"), and the search reads that too,
	// so the row is judged on all it shows.
	if (queries.includes('IEC 61260-1')) {
		const got = await search('IEC 61260-1');
		expect(
			`${path}: searching "IEC 61260-1" finds no row of IEC 61260:1995 alone`,
			{
				some: got.visible > 0,
				allPartOne: got.texts.every((text) => text.includes('IEC 61260-1')),
			},
			{ some: true, allPartOne: true },
		);
	}

	// A citation of several documents, pasted whole as the report prints it
	// in "Closest to the limit" and in docs/CONFORMANCE.md. The cells write
	// the connector between the documents as words, so only the citation the
	// row keeps in `data-cite` can match it. One literal, and the first
	// citation the page holds for each connector the report prints.
	{
		const samples = await page.evaluate(() => {
			const cites = [...document.querySelectorAll('tr[data-cite]')].map((row) => row.dataset.cite);
			return {
				count: cites.length,
				picked: [' vs ', ' / ', ' + ', ' via ', ' against '].map(
					(connector) => cites.find((cite) => cite.includes(connector)) ?? null,
				),
			};
		});
		expect(`${path}: rows of several documents carry their citation`, samples.count > 0, true);
		for (const cite of new Set([...(fixedCite ? [fixedCite] : []), ...samples.picked])) {
			if (!cite) continue;
			const got = await search(cite);
			expect(`${path}: searching the whole citation "${cite}" finds its row`, got.cites.includes(cite), true);
		}
	}

	// The counter is the page's live region, and says how many rows the
	// search leaves. A query that matches nothing says so in it, with a link
	// to the same query asked of every topic on the index.
	{
		const some = await search('ISO');
		const counted = await page.$eval('[data-count]', (count) => ({
			role: count.getAttribute('role'),
			text: count.textContent.trim(),
		}));
		expect(`${path}: the counter is a live region that says how many rows the search leaves`, {
			role: counted.role,
			says: counted.text.startsWith(`${some.visible} `),
		}, { role: 'status', says: true });
		const got = await search('zzzz-no-such-standard');
		const empty = await page.$eval('[data-count]', (count) => ({
			link: count.querySelector('a')?.getAttribute('href') ?? '',
		}));
		const target = new URL(empty.link, 'http://x');
		expect(`${path}: a search that matches nothing says so, and links the index with the query`, {
			visible: got.visible,
			index: target.pathname.endsWith('/reference/conformance/'),
			query: target.searchParams.get('q'),
		}, { visible: 0, index: true, query: 'zzzz-no-such-standard' });
		// With no section left, "Expand all" has nothing to open or close and
		// is not offered; it comes back with the sections.
		const toggle = () =>
			page.$eval('[data-toggle-all]', (button) => ({ hidden: button.hidden, drawn: button.getClientRects().length > 0 }));
		const gone = await toggle();
		await page.$eval('[data-search]', (input) => {
			input.value = '';
			input.dispatchEvent(new Event('input'));
		});
		expect(`${path}: with no section left the button that opens them all is not offered, and comes back with them`, {
			gone,
			back: await toggle(),
		}, { gone: { hidden: true, drawn: false }, back: { hidden: false, drawn: true } });
	}

	// The domain filter: one domain, and only that one.
	{
		await page.$eval('[data-search]', (input) => {
			input.value = '';
			input.dispatchEvent(new Event('input'));
		});
		const domain = await page.$eval('[data-domain] option:nth-child(3)', (option) => option.value);
		await page.select('[data-domain]', domain);
		const got = await page.evaluate((wanted) => {
			const sections = [...document.querySelectorAll('[data-domain-section]')];
			const shown = sections.filter((section) => !section.hidden);
			return {
				shown: shown.map((section) => section.dataset.domainSection),
				open: shown.every((section) => section.open),
				rows: shown.flatMap((section) => [...section.querySelectorAll('tr[data-verdict]')]).length > 0,
				wanted,
			};
		}, domain);
		expect(`${path}: the domain filter shows the chosen domain alone, opened`, {
			shown: got.shown,
			open: got.open,
			rows: got.rows,
		}, { shown: [domain], open: true, rows: true });
		await page.select('[data-domain]', '');
	}

	// "Failing rows only" is offered while something fails, and shows the
	// verdict `fail` and nothing else; with every row passing it would only
	// ever empty the page, so it is not offered.
	{
		const offered = !!(await page.$('[data-failing]'));
		const failing = await page.$$eval('tr[data-verdict="fail"]', (rows) => rows.length);
		expect(`${path}: the failing filter is offered exactly when a row fails`, offered, failing > 0);
		if (offered) {
			await page.click('[data-failing]');
			const got = await page.evaluate(() => {
				const rows = [...document.querySelectorAll('tr[data-verdict]')];
				const visible = rows.filter((row) => !row.hidden && !row.closest('details')?.hidden);
				return { visible: visible.length, onlyFailing: visible.every((row) => row.dataset.verdict === 'fail') };
			});
			expect(`${path}: "failing rows only" shows the failing rows and no other`, got, {
				visible: failing,
				onlyFailing: true,
			});
			await page.click('[data-failing]');
		}
	}

	// The report begins, for a keyboard, at its search: nothing of the
	// report before it takes the focus, and the verdict word of a row, its
	// link, stays out of the tab order.
	{
		const got = await page.evaluate(() => {
			const report = document.querySelector('[data-conformance-topic]');
			const focusable = [...report.querySelectorAll('a[href], input, select, button, summary, [tabindex]')].filter(
				(element) => element.tabIndex >= 0 && !element.closest('[hidden]') && element.getClientRects().length > 0,
			);
			const rowLinks = [...report.querySelectorAll('tr[data-verdict] > td:first-child > a')];
			return {
				first: focusable[0]?.matches('[data-search]') ?? false,
				rowLinks: rowLinks.length === report.querySelectorAll('tr[data-verdict]').length,
				outOfTabOrder: rowLinks.every((link) => link.tabIndex === -1 && link.getAttribute('href') === `#${link.closest('tr').id}`),
			};
		});
		expect(`${path}: the search is the first thing of the report a keyboard reaches, and each row links itself out of the tab order`, got, {
			first: true,
			rowLinks: true,
			outOfTabOrder: true,
		});
	}

	// A list of the page's links reads each row's link by its name, and a
	// verdict word alone ("Pass" six hundred times) tells no row from
	// another: the name goes on with the row's documents and quantity, each
	// in the language of its cell, while the word is all the row shows.
	{
		const got = await page.evaluate(() => {
			const flat = (text) => text.replace(/\s+/g, ' ').trim();
			const links = [...document.querySelectorAll('tr[data-verdict] > td:first-child > a')];
			const unnamed = links.filter((link) => {
				const [, documents, quantity] = link.closest('tr').cells;
				const name = flat(link.textContent);
				return !name.includes(`, ${flat(documents.textContent)}, `) || !name.endsWith(`, ${flat(quantity.textContent)}`);
			});
			const shown = links.filter((link) => {
				const word = link.firstChild?.textContent ?? '';
				const hidden = link.querySelector('.visually-hidden');
				return word.trim() !== '' && !!hidden && getComputedStyle(hidden).clipPath !== 'none';
			});
			const quantityLang = links.every((link) => {
				const cell = link.closest('tr').cells[2];
				const part = link.querySelector('.visually-hidden > span:last-child');
				return (part?.lang ?? '') === cell.lang;
			});
			return { unnamed: unnamed.slice(0, 3).map((link) => flat(link.textContent)), wordShown: shown.length === links.length, quantityLang };
		});
		expect(`${path}: each row's link is named by the row it opens, the verdict word all it shows`, got, {
			unnamed: [],
			wordShown: true,
			quantityLang: true,
		});
	}

	// A click on the verdict word copies the row's address and says so.
	{
		await browser.defaultBrowserContext().overridePermissions(BASE, ['clipboard-read', 'clipboard-write', 'clipboard-sanitized-write']);
		await page.$eval('[data-search]', (input) => {
			input.value = '';
			input.dispatchEvent(new Event('input'));
		});
		const id = await page.evaluate(() => {
			const row = document.querySelector('tr[data-verdict]');
			row.closest('details').open = true;
			return row.id;
		});
		await page.click(`[id="${id}"] > td:first-child > a`);
		await new Promise((resolve) => setTimeout(resolve, 300));
		const got = await page.evaluate(async () => ({
			copied: await navigator.clipboard.readText().catch(() => ''),
			said: document.querySelector('[data-count]').textContent.trim() === document.querySelector('[data-count]').dataset.copied,
		}));
		expect(`${path}: a click on a row's verdict copies the row's address and says so`, {
			copied: got.copied.endsWith(`#${id}`),
			said: got.said,
		}, { copied: true, said: true });

		// A second copy's notice stands its full time: the first copy's
		// timer, still running, does not cut it short.
		await new Promise((resolve) => setTimeout(resolve, 1700));
		await page.click(`[id="${id}"] > td:first-child > a`);
		await new Promise((resolve) => setTimeout(resolve, 1200));
		const still = await page.$eval('[data-count]', (count) => count.textContent.trim() === count.dataset.copied);
		await new Promise((resolve) => setTimeout(resolve, 1800));
		const after = await page.$eval('[data-count]', (count) => count.textContent.trim() !== count.dataset.copied);
		expect(`${path}: a second copy says so for as long as the first, and the count comes back after it`, { still, after }, {
			still: true,
			after: true,
		});

		// A copy the browser refuses, or a browser with no clipboard, says
		// the address was not copied and where it is.
		for (const refuse of ['reject', 'absent']) {
			await page.evaluate((refuse) => {
				if (refuse === 'absent') Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true });
				else navigator.clipboard.writeText = () => Promise.reject(new DOMException('denied', 'NotAllowedError'));
			}, refuse);
			await page.click(`[id="${id}"] > td:first-child > a`);
			await new Promise((resolve) => setTimeout(resolve, 300));
			const said = await page.$eval('[data-count]', (count) => count.textContent.trim() === count.dataset.copyFailed && !!count.dataset.copyFailed);
			expect(`${path}: a copy the browser cannot make (${refuse === 'absent' ? 'no clipboard' : 'refused'}) says so`, said, true);
		}
	}

	// Every verdict is still drawn: the row's mark, the legend's and each
	// section heading's. A heading's mark sits on a child of the <summary>,
	// never on the summary's own `::before`: Starlight draws the disclosure
	// chevron there with a mask, and a mark drawn on it is cut to the
	// chevron's shape and turns with it, so neither the chevron nor the mark
	// is left. Both are read off the computed style, which is all a reader
	// sees of them.
	{
		const got = await page.evaluate(() => {
			const before = (element) => (element ? getComputedStyle(element, '::before') : null);
			const image = (element) => before(element)?.backgroundImage ?? '';
			const mask = (element) => {
				const box = before(element);
				return box ? box.maskImage || box.getPropertyValue('-webkit-mask-image') || 'none' : '';
			};
			const row = document.querySelector('tr[data-verdict] > td:first-child');
			const legend = document.querySelector('.legend-entry[data-mark]');
			const summaries = [...document.querySelectorAll('details[data-domain-section] > summary')];
			const marks = summaries.map((summary) => summary.querySelector('[data-mark]'));
			const box = before(row);
			return {
				row: image(row).includes('data:image/svg+xml'),
				legend: image(legend).includes('data:image/svg+xml'),
				sized: !!box && parseFloat(box.width) > 8,
				sections: summaries.length > 0,
				chevrons: summaries.every((summary) => !summary.hasAttribute('data-mark') && mask(summary) !== 'none'),
				headingMarks: marks.every(
					(mark) => !!mark && mask(mark) === 'none' && image(mark).includes('data:image/svg+xml'),
				),
			};
		});
		expect(`${path}: the verdict marks are drawn beside the words, and each section keeps its chevron`, got, {
			row: true,
			legend: true,
			sized: true,
			sections: true,
			chevrons: true,
			headingMarks: true,
		});
	}

	await page.close();

	// A link to one row opens the section that holds it, even a section the
	// report starts closed because every check in it passes.
	{
		const target = await (async () => {
			const probe = await open(path);
			const id = await probe.evaluate(() => {
				const closed = [...document.querySelectorAll('details[data-domain-section]')].find(
					(section) => !section.open,
				);
				return closed?.querySelector('tr[data-verdict]')?.id ?? null;
			});
			await probe.close();
			return id;
		})();
		const page = await open(`${path}#${target}`);
		const got = await page.evaluate((id) => {
			const row = document.getElementById(id);
			const box = row?.getBoundingClientRect();
			return {
				found: !!row,
				open: !!row?.closest('details')?.open,
				onScreen: !!box && box.top >= 0 && box.bottom <= innerHeight,
			};
		}, target);
		expect(`${path}: a link to a row of a closed section opens it and shows the row`, got, {
			found: true,
			open: true,
			onScreen: true,
		});
		await page.close();
	}

	// A link to a whole domain, which is what a guide's "Verified by" line
	// gives (src/components/VerifiedBy.astro), opens that domain's section and
	// brings it into view: the section is the element the fragment names, and
	// it starts closed when all of its checks pass.
	{
		const probe = await open(path);
		const domain = await probe.evaluate(
			() =>
				[...document.querySelectorAll('details[data-domain-section]')].find((section) => !section.open)?.dataset
					.domainSection ?? null,
		);
		await probe.close();
		const page = await open(`${path}#${domain}`);
		const got = await page.evaluate((id) => {
			const section = document.getElementById(id);
			const box = section?.getBoundingClientRect();
			return {
				named: section?.matches('details[data-domain-section]') ?? false,
				open: !!section?.open,
				onScreen: !!box && box.top < innerHeight && box.bottom > 0,
			};
		}, domain);
		expect(`${path}: a link to a closed domain section opens it and shows it`, got, {
			named: true,
			open: true,
			onScreen: true,
		});
		await page.close();
	}
}

// A link to a row the filter hides opens it against the filter, and only
// until the reader moves on: the next link, or none, puts the filter back, so
// the counter never counts a row the filter left behind. A click from there
// on a row the filter shows still says the address was copied. A fragment
// with a broken escape ("#%") names nothing and stops nothing. And a landing
// still pending while the page loads keeps to the link the reader followed
// last, not the one the page opened at.
for (const prefix of ['', '/es']) {
	const path = `${prefix}/reference/conformance/signals/`;
	const query = 'IEC 61260-1';
	const probe = await open(`${path}?q=${encodeURIComponent(query)}`);
	const ids = await probe.evaluate(() => {
		const visible = (row) => !row.hidden && !row.closest('details').hidden;
		const rows = [...document.querySelectorAll('tr[data-verdict]')];
		const shown = rows.filter(visible);
		const hidden = rows.filter((row) => !visible(row));
		// Two hidden rows of two domains the query leaves no row of, so each
		// adds a domain to the count.
		const empty = hidden.filter((row) => ![...row.closest('details').querySelectorAll('tr[data-verdict]')].some(visible));
		const other = empty.find((row) => row.closest('details') !== empty[0]?.closest('details'));
		return { shown: shown[0]?.id ?? null, first: empty[0]?.id ?? null, second: other?.id ?? null, total: shown.length };
	});
	await probe.close();
	const page = await open(`${path}?q=${encodeURIComponent(query)}#${ids.first}`);
	/** The rows the page shows, and the first number the counter says. */
	const state = () =>
		page.evaluate((ids) => {
			const visible = (id) => {
				const row = document.getElementById(id);
				return !!row && !row.hidden && !row.closest('details').hidden;
			};
			const count = document.querySelector('[data-count]');
			return {
				first: visible(ids.first),
				second: visible(ids.second),
				counted: Number(/^\d+/.exec(count.textContent.trim())?.[0] ?? Number.NaN),
			};
		}, ids);
	const opened = await state();
	await page.evaluate((id) => {
		location.hash = id;
	}, ids.second);
	await new Promise((resolve) => setTimeout(resolve, 300));
	const moved = await state();
	await page.evaluate(() => {
		location.hash = '';
	});
	await new Promise((resolve) => setTimeout(resolve, 300));
	const cleared = await state();
	expect(`${path}: a row a link opens against the query goes back under it when the reader moves on`, { opened, moved, cleared }, {
		opened: { first: true, second: false, counted: ids.total + 1 },
		moved: { first: false, second: true, counted: ids.total + 1 },
		cleared: { first: false, second: false, counted: ids.total },
	});

	// From a row opened against the query, a click on a shown row's verdict.
	await browser.defaultBrowserContext().overridePermissions(BASE, ['clipboard-read', 'clipboard-write', 'clipboard-sanitized-write']);
	await page.evaluate((id) => {
		location.hash = id;
	}, ids.first);
	await new Promise((resolve) => setTimeout(resolve, 300));
	await page.click(`[id="${ids.shown}"] > td:first-child > a`);
	await new Promise((resolve) => setTimeout(resolve, 400));
	const clicked = await page.evaluate((ids) => {
		const count = document.querySelector('[data-count]');
		const row = document.getElementById(ids.first);
		return { said: count.textContent.trim() === count.dataset.copied, restored: row.hidden || row.closest('details').hidden };
	}, ids);
	expect(`${path}: a click on a shown row after one opened against the query says the address was copied`, clicked, {
		said: true,
		restored: true,
	});
	await page.close();

	// A fragment with a broken escape.
	for (const fragment of ['%', 'filters-weightings%', '%E0%A4%A']) {
		const tab = await browser.newPage();
		const errors = [];
		tab.on('pageerror', (error) => errors.push(String(error.message ?? error)));
		await tab.goto(`${BASE}${BASE_PATH}${path}#${fragment}`, { waitUntil: 'networkidle0', timeout: 90000 });
		await tab.evaluate(() => {
			location.hash = '%';
		});
		await new Promise((resolve) => setTimeout(resolve, 200));
		await tab.close();
		expect(`${path}#${fragment}: a fragment with a broken escape raises no error`, errors, []);
	}

	// A landing still pending when the reader follows another link. The page
	// is held from loading by one slow request, as a slow font would hold it.
	{
		const tab = await browser.newPage();
		await tab.setViewport({ width: 1280, height: 900 });
		await tab.setRequestInterception(true);
		tab.on('request', (request) => {
			if (request.url().includes('/__slow-load__')) setTimeout(() => request.respond({ status: 204, body: '' }).catch(() => {}), 2500);
			else request.continue().catch(() => {});
		});
		await tab.evaluateOnNewDocument(() => {
			document.addEventListener('DOMContentLoaded', () => {
				const image = new Image();
				image.src = '/__slow-load__';
				document.body.append(image);
			});
		});
		const first = 'filters-weightings';
		await tab.goto(`${BASE}${BASE_PATH}${path}#${first}`, { waitUntil: 'domcontentloaded', timeout: 90000 });
		await new Promise((resolve) => setTimeout(resolve, 300));
		const followed = await tab.evaluate((first) => {
			const target = [...document.querySelectorAll('details[data-domain-section]')].filter((section) => section.id !== first).at(-1)?.id ?? '';
			location.hash = target;
			return { target, loading: document.readyState !== 'complete' };
		}, first);
		await tab.waitForFunction(() => document.readyState === 'complete', { timeout: 30000 });
		await new Promise((resolve) => setTimeout(resolve, 500));
		const got = await tab.evaluate((id) => {
			const box = document.getElementById(id).getBoundingClientRect();
			return box.top < innerHeight && box.bottom > 0;
		}, followed.target);
		await tab.close();
		expect(`${path}: a link followed while the page loads stays where it took the reader`, { loading: followed.loading, onScreen: got }, {
			loading: true,
			onScreen: true,
		});
	}
}

// A query the index finds a domain by, handed to its topic page, leaves rows
// of that domain there. The index reads a domain as one text: its topic, its
// line and every document its checks read, so two documents that separate
// rows cite ("ISO 7196 NASA CR-3406") find it. The topic page answers each
// row first, then each row under its heading, and only then the domain as
// the index reads it, whole; so a query the index finds no domain by widens
// none on the topic page either. For every domain, each pair of its
// documents that no row cites together, up to three; and two citations no
// row of a domain carries, whose words the domain's other rows hold apart.
{
	const pairs = new Map();
	for (const check of conformance.checks) {
		const named = check.reference.documents.filter((document) => document.relation !== 'mentions').map((document) => document.designation);
		const entry = pairs.get(check.domain) ?? { documents: new Set(), together: new Set() };
		for (const a of named) {
			entry.documents.add(a);
			for (const b of named) entry.together.add(`${a}\u0000${b}`);
		}
		pairs.set(check.domain, entry);
	}
	const apart = new Map();
	for (const [id, { documents, together }] of pairs) {
		const list = [...documents];
		const found = [];
		for (let i = 0; i < list.length && found.length < 3; i += 1) {
			for (let j = i + 1; j < list.length && found.length < 3; j += 1) {
				if (!together.has(`${list[i]}\u0000${list[j]}`)) found.push(`${list[i]} ${list[j]}`);
			}
		}
		if (found.length > 0) apart.set(id, found);
	}
	const topicOf = new Map(conformance.domains.map((domain) => [domain.id, domain.topic]));
	expect('some domain cites two documents in separate rows only', apart.size > 0, true);
	for (const prefix of ['', '/es']) {
		const lost = [];
		let asked = 0;
		for (const topic of conformanceTopicIds) {
			const cases = [...apart].filter(([id]) => topicOf.get(id) === topic).map(([id, queries]) => ({ id, queries }));
			if (cases.length === 0) continue;
			asked += cases.reduce((sum, entry) => sum + entry.queries.length, 0);
			const page = await open(`${prefix}/reference/conformance/${topic}/`);
			lost.push(
				...(await page.evaluate((cases) => {
					const input = document.querySelector('[data-search]');
					const out = [];
					for (const { id, queries } of cases) {
						for (const query of queries) {
							input.value = query;
							input.dispatchEvent(new Event('input'));
							const section = document.getElementById(id);
							if (section.hidden || ![...section.querySelectorAll('tr[data-verdict]')].some((row) => !row.hidden)) out.push(`${id}: "${query}"`);
						}
					}
					return out;
				}, cases)).map((entry) => `${topic}#${entry}`),
			);
			await page.close();
		}
		expect(`${prefix}/reference/conformance/: a topic page finds each domain by the ${asked} pairs of its documents no row cites together`, lost.slice(0, 5), []);
	}
	for (const { topic, query, handed, hidden } of [
		{ topic: 'signals', query: 'ISO 7196 NASA CR-3406', handed: 'filters-weightings', hidden: null },
		{ topic: 'devices', query: 'ISO 3741:2010 Eq. 21', handed: null, hidden: 'enclosure-and-cabin-insulation' },
		{ topic: 'buildings', query: 'Hopkins Eq. 4.73', handed: null, hidden: 'room-building-acoustics' },
	]) {
		const path = `/reference/conformance/${topic}/?q=${encodeURIComponent(query)}`;
		const page = await open(path);
		const got = await page.evaluate(
			(handed, hidden) => {
				const rows = (id) => {
					const section = id ? document.getElementById(id) : null;
					if (!section) return null;
					return section.hidden ? 0 : [...section.querySelectorAll('tr[data-verdict]')].filter((row) => !row.hidden).length;
				};
				return { handed: handed ? rows(handed) > 0 : null, hidden: hidden ? rows(hidden) : null };
			},
			handed,
			hidden,
		);
		await page.close();
		expect(`${path}: ${handed ? `shows ${handed}, which the index finds by it` : `leaves ${hidden} hidden, which no row of it answers and the index does not list`}`, got, {
			handed: handed ? true : null,
			hidden: hidden ? 0 : null,
		});
	}
}

// The index of the report. A link written against the single page it used to
// be has to land on the page that holds its domain or its row now, with the
// section open, in both languages: `#<domain>` (what every guide's "Verified
// by" line gave), `#<domain>--<row>` (what a review comment gave) and the ids
// the three tables above the domains had. The index lists every domain with
// the documents its checks are judged against, so the browser's own search
// finds a domain by a standard its title does not name. And no page of the
// report comes near the size at which a search engine stops reading: half of
// the cap check-page-size.mjs holds every page to, so a topic that grows is
// seen coming long before it is cut.
const REPORT_PAGE_CEILING = 900_000;

for (const prefix of ['', '/es']) {
	const index = `${prefix}/reference/conformance/`;
	const buildings = `${index}buildings/`;
	const probe = await open(buildings);
	const sample = await probe.evaluate(() => {
		const section = [...document.querySelectorAll('details[data-domain-section]')].find((details) => !details.open);
		return { domain: section?.id ?? null, row: section?.querySelector('tr[data-verdict]')?.id ?? null };
	});
	await probe.close();

	/**
	 * Where the browser ends up from `from`, at a width, whether what it names
	 * is open on screen, and whether it is clear of the bars held over the
	 * page: the point just inside its top left corner is the target's own,
	 * not the site's bar, the controls or the heading of a table.
	 */
	const follow = async (from, width = 1280) => {
		const page = await browser.newPage();
		await page.setViewport(width < 600 ? { width, height: 844, isMobile: true, hasTouch: true } : { width, height: 900 });
		await page.goto(`${BASE}${BASE_PATH}${from}`, { waitUntil: 'networkidle0', timeout: 90000 });
		await page.waitForFunction((start) => location.pathname !== start, { timeout: 5000 }, `${BASE_PATH}${index}`).catch(() => {});
		await new Promise((resolve) => setTimeout(resolve, 600));
		const got = await page.evaluate(() => {
			const id = decodeURIComponent(location.hash.slice(1));
			const element = id ? document.getElementById(id) : null;
			const box = element?.getBoundingClientRect();
			const hit = box ? document.elementFromPoint(box.left + 10, box.top + 10) : null;
			return {
				path: location.pathname,
				hash: id,
				open: !!element && (element.matches('details') ? element.open : !!element.closest('details')?.open),
				onScreen: !!box && box.top < innerHeight && box.bottom > 0,
				clear: !!hit && element.contains(hit),
			};
		});
		await page.close();
		return got;
	};

	for (const width of [1440, 390]) {
		{
			const got = await follow(`${index}#${sample.domain}`, width);
			expect(`${index}#${sample.domain} at ${width} px: an old link to a domain lands on its topic page, the section open and clear of the bars over it`, got, {
				path: `${BASE_PATH}${buildings}`,
				hash: sample.domain,
				open: true,
				onScreen: true,
				clear: true,
			});
		}
		{
			const got = await follow(`${index}#${sample.domain}--${sample.row}`, width);
			expect(`${index}#${sample.domain}--<row> at ${width} px: an old link to a row lands on that row of its topic page, open and clear of the bars over it`, got, {
				path: `${BASE_PATH}${buildings}`,
				hash: sample.row,
				open: true,
				onScreen: true,
				clear: true,
			});
		}
	}
	{
		const page = await open(`${index}#closest-to-limit`);
		await new Promise((resolve) => setTimeout(resolve, 300));
		const got = await page.evaluate(() => {
			const heading = document.getElementById(decodeURIComponent(location.hash.slice(1)));
			return { path: location.pathname, heading: heading?.tagName ?? null, table: !!heading?.parentElement?.nextElementSibling?.querySelector?.('table') || !!document.querySelector('.conformance-closest table') };
		});
		await page.close();
		expect(`${index}#closest-to-limit: the old id of the closest table lands on the heading that holds it now`, got, {
			path: `${BASE_PATH}${index}`,
			heading: 'H2',
			table: true,
		});
	}
	{
		const page = await open(index);
		const got = await page.evaluate(() => {
			const groups = [...document.querySelectorAll('details[data-topic-group]')];
			const items = groups.flatMap((group) => [...group.querySelectorAll('.topic-domains li')]);
			const unnamed = items.filter((item) => {
				const title = item.querySelector('a')?.textContent?.toLowerCase() ?? '';
				const line = item.querySelector('small')?.textContent ?? '';
				return line.split(/ · | (?:and|y) \d+ (?:more|más)$/).some((name) => name && !title.includes(name.toLowerCase()));
			});
			return {
				topics: groups.length,
				eachLinksItsPage: groups.every((group) => group.querySelector('.topic-page a')?.getAttribute('href')?.endsWith(`/${group.dataset.topicGroup}/`)),
				domains: items.length,
				findsByDesignation: unnamed.length > 0,
			};
		});
		await page.close();
		expect(`${index}: every topic links its page, and a domain is listed by a standard its title does not name`, {
			...got,
			domains: got.domains > 0,
		}, { topics: got.topics > 0 ? got.topics : -1, eachLinksItsPage: true, domains: true, findsByDesignation: true });
	}
	// The finder of the index finds a domain by a standard its title does not
	// name, opens the topic that holds it and hands the query on: the link to
	// the domain carries `?q=`, the topic page opens with its search filled in
	// and its rows narrowed, and its empty answer links back to the index with
	// the same query, which the finder takes up again.
	{
		const page = await open(index);
		const query = await page.evaluate(() => {
			for (const item of document.querySelectorAll('[data-topic-group] .topic-domains li')) {
				const title = item.querySelector('a')?.textContent?.toLowerCase() ?? '';
				const named = (item.querySelector('small')?.textContent ?? '').split(' · ')[0].replace(/ (?:and|y) \d+ (?:more|más)$/, '');
				if (named && !title.includes(named.toLowerCase())) return named;
			}
			return null;
		});
		await page.type('[data-find]', query);
		await new Promise((resolve) => setTimeout(resolve, 200));
		const got = await page.evaluate((query) => {
			const shown = [...document.querySelectorAll('[data-topic-group] .topic-domains li')].filter(
				(item) => !item.hidden && !item.closest('details').hidden,
			);
			const link = shown[0]?.querySelector('a');
			return {
				found: shown.length > 0,
				eachNames: shown.every((item) => `${item.textContent} ${item.dataset.find ?? ''}`.includes(query)),
				open: shown.every((item) => item.closest('details').open),
				status: document.querySelector('[data-find-count]')?.getAttribute('role') ?? null,
				href: link?.href ?? '',
			};
		}, query);
		await page.close();
		expect(`${index}: the finder finds a domain by "${query}", which its title does not name, and opens its topic`, {
			found: got.found,
			eachNames: got.eachNames,
			open: got.open,
			status: got.status,
			handsOn: new URL(got.href || 'http://x/').searchParams.get('q'),
		}, { found: true, eachNames: true, open: true, status: 'status', handsOn: query });

		const local = (href) => {
			const url = new URL(href);
			return `${url.pathname.slice(BASE_PATH.length)}${url.search}${url.hash}`;
		};
		const topicPage = await open(local(got.href));
		const arrived = await topicPage.evaluate(() => ({
			value: document.querySelector('[data-search]')?.value ?? '',
			narrowed: [...document.querySelectorAll('tr[data-verdict]')].some((row) => row.hidden),
		}));
		await topicPage.$eval('[data-search]', (input) => {
			input.value = 'zzzz-no-such-standard';
			input.dispatchEvent(new Event('input'));
		});
		const back = await topicPage.$eval('[data-count] a', (link) => link.href);
		await topicPage.close();
		expect(`${index}: the topic page opens with the query the index handed on, narrowed by it`, arrived, {
			value: query,
			narrowed: true,
		});
		const home = await open(local(back));
		const returned = await home.$eval('[data-find]', (input) => input.value);
		await home.close();
		expect(`${index}: the empty answer of a topic page leads back to the index with its query in the finder`, returned, 'zzzz-no-such-standard');
	}

	// The finder reads more than a line shows. A document that falls in a
	// domain's "and N more" is found, asked for alone and with its edition
	// (which a designation in the line never carries); and the name of a
	// topic, in the page's language, shows every domain of that topic.
	{
		const page = await open(index);
		const asked = await page.evaluate(() => {
			const items = [...document.querySelectorAll('[data-topic-group] .topic-domains li')];
			const lines = items.map((item) => item.textContent.toLowerCase()).join(' ');
			const tail = items
				.flatMap((item) => (item.dataset.find ?? '').split(' '))
				.find((entry) => entry.includes(':') && !lines.includes(entry.split(':')[0].toLowerCase()));
			const group = document.querySelector('details[data-topic-group="buildings"]');
			return {
				designation: tail?.split(':')[0] ?? null,
				edition: tail ?? null,
				topic: group?.querySelector('summary h3')?.textContent ?? null,
				topicId: group?.dataset.topicGroup ?? null,
				topicDomains: group?.querySelectorAll('.topic-domains li').length ?? 0,
			};
		});
		/** What the finder leaves after `query`: the domains shown, and the topics that hold them. */
		const ask = async (query) => {
			await page.$eval('[data-find]', (input) => {
				input.value = '';
			});
			await page.type('[data-find]', query);
			await new Promise((resolve) => setTimeout(resolve, 200));
			return page.evaluate(() => {
				const shown = [...document.querySelectorAll('[data-topic-group] .topic-domains li')].filter(
					(item) => !item.hidden && !item.closest('details').hidden,
				);
				return { domains: shown.length, topics: [...new Set(shown.map((item) => item.closest('details').dataset.topicGroup))] };
			});
		};
		expect(`${index}: some document is named only past a domain's "and N more"`, !!asked.edition, true);
		if (asked.edition) {
			expect(`${index}: the finder finds "${asked.designation}", named in no line`, (await ask(asked.designation)).domains > 0, true);
			expect(`${index}: the finder finds "${asked.edition}", asked for with its edition`, (await ask(asked.edition)).domains > 0, true);
		}
		const byTopic = await ask(asked.topic ?? '');
		expect(`${index}: the finder shows every domain of "${asked.topic}" asked for by its name`, byTopic, {
			domains: asked.topicDomains,
			topics: [asked.topicId],
		});
		await page.close();
	}

	// What the finder finds, the topic page it hands the query to finds too:
	// the index and a topic page match each word of a query on its own, and a
	// topic page reads a domain's title and its topic's name as well as its
	// rows. So the name of a topic, the title of a domain and each document
	// its checks read, alone, with its edition, and with the edition first,
	// each leave a row of that domain on the topic page. Every domain, in
	// both languages.
	{
		const page = await open(index);
		const listed = await page.evaluate(() =>
			[...document.querySelectorAll('[data-topic-group] .topic-domains li')].map((item) => {
				const link = item.querySelector('a');
				return {
					path: link.pathname,
					id: decodeURIComponent(link.hash.slice(1)),
					topic: item.closest('details').querySelector('summary h3').textContent,
					title: link.textContent,
				};
			}),
		);
		await page.close();
		/** Each document a domain's checks read: alone, with its edition, and with the edition first. */
		const documentsOf = (id) => {
			const queries = new Set();
			for (const check of conformance.checks) {
				if (check.domain !== id) continue;
				for (const { designation, edition, relation } of check.reference.documents) {
					if (relation === 'mentions') continue;
					queries.add(designation);
					if (edition) queries.add(`${designation}:${edition}`).add(`${edition} ${designation}`);
				}
			}
			return [...queries];
		};
		const missed = [];
		let asked = 0;
		for (const path of [...new Set(listed.map((entry) => entry.path))]) {
			const cases = listed
				.filter((entry) => entry.path === path)
				.map((entry) => ({ id: entry.id, queries: [entry.topic, entry.title, ...documentsOf(entry.id)] }));
			asked += cases.reduce((sum, entry) => sum + entry.queries.length, 0);
			const topicPage = await open(path.slice(BASE_PATH.length));
			missed.push(
				...(await topicPage.evaluate((cases) => {
					const input = document.querySelector('[data-search]');
					const lost = [];
					for (const { id, queries } of cases) {
						for (const query of queries) {
							input.value = query;
							input.dispatchEvent(new Event('input'));
							const section = document.getElementById(id);
							const rows = [...section.querySelectorAll('tr[data-verdict]')].filter((row) => !row.hidden);
							if (section.hidden || rows.length === 0) lost.push(`${id}: "${query}"`);
						}
					}
					return lost;
				}, cases)).map((lost) => `${path}#${lost}`),
			);
			await topicPage.close();
		}
		expect(`${index}: a topic page finds each of its domains by the ${asked} queries the finder finds it by`, missed, []);
	}

	// A link to a row the query hides opens the row, and the counter counts
	// the row it opened rather than saying nothing matches.
	if (sample.row) {
		const page = await open(`${buildings}?q=zzzz-no-such-standard#${sample.row}`);
		const got = await page.evaluate((id) => {
			const row = document.getElementById(id);
			const count = document.querySelector('[data-count]');
			return {
				shown: !row.hidden && !row.closest('details').hidden,
				counted: count.textContent.trim().startsWith('1 ') && !count.querySelector('a'),
			};
		}, sample.row);
		await page.close();
		expect(`${buildings}: a link to a row the query hides opens it, and the counter counts it`, got, {
			shown: true,
			counted: true,
		});
	}

	// No paragraph of the report runs past 80 words: the explanation that
	// was one paragraph of 314 words is a key of short definitions now.
	{
		const long = [];
		for (const path of [index, buildings]) {
			const page = await open(path);
			long.push(
				...(await page.$$eval('.sl-markdown-content p', (paragraphs) =>
					paragraphs
						.map((paragraph) => paragraph.textContent.trim().split(/\s+/).filter(Boolean).length)
						.filter((words) => words > 80),
				)).map((words) => `${path}: ${words} words`),
			);
			await page.close();
		}
		expect(`${index}: no paragraph of the index or a topic page is over 80 words`, long, []);
	}

	{
		const pages = [index, ...(await (async () => {
			const page = await open(index);
			const hrefs = await page.$$eval('[data-topic-group] .topic-page a', (links) => links.map((link) => link.pathname));
			await page.close();
			return hrefs.map((href) => href.slice(BASE_PATH.length));
		})())];
		const heavy = [];
		for (const path of pages) {
			const bytes = (await (await fetch(`${BASE}${BASE_PATH}${path}`)).arrayBuffer()).byteLength;
			if (bytes > REPORT_PAGE_CEILING) heavy.push(`${path} ${bytes} B`);
		}
		expect(`${index}: no page of the report is over ${REPORT_PAGE_CEILING} bytes (${pages.length} pages)`, heavy, []);
	}
}

// A figure breaks only where it has a space. A column too narrow for its
// figures, with the cells free to break anywhere, cut "-0.000000000971" into
// "-0.0000000009" over "71", which reads as two numbers. Every figure cell of
// every topic page and of the closest table, every section open, at the two
// desktop widths, in both languages: a line that starts between two
// characters of which neither is a space, next to a digit, is a figure cut.
const figureBreaks = () => {
	const cut = [];
	const cells = document.querySelectorAll(
		'.conformance-domain td:nth-child(4), .conformance-domain td:nth-child(5), .conformance-closest td:first-child, .conformance-closest td:nth-child(4)',
	);
	const range = document.createRange();
	for (const cell of cells) {
		const walker = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT);
		for (let node = walker.nextNode(); node; node = walker.nextNode()) {
			const text = node.textContent ?? '';
			range.selectNodeContents(node);
			// A text on one line has nothing to look at.
			if (new Set([...range.getClientRects()].map((box) => Math.round(box.top))).size < 2) continue;
			let top = null;
			for (let i = 0; i < text.length; i += 1) {
				range.setStart(node, i);
				range.setEnd(node, i + 1);
				const box = range.getClientRects()[0];
				if (!box) continue;
				if (top !== null && box.top > top + 3 && !/\s/.test(text[i - 1] + text[i]) && /\d/.test(text[i - 1] + text[i])) {
					cut.push(`${text.trim().slice(0, 40)} | before "${text.slice(i, i + 8)}"`);
				}
				top = box.top;
			}
		}
	}
	return cut;
};

for (const prefix of ['', '/es']) {
	for (const path of [`${prefix}/reference/conformance/`, ...conformanceTopicIds.map((topic) => `${prefix}/reference/conformance/${topic}/`)]) {
		const page = await open(path);
		await page.evaluate(() => {
			for (const details of document.querySelectorAll('details')) details.open = true;
		});
		for (const width of [1440, 1280]) {
			await page.setViewport({ width, height: 900 });
			const cut = await page.evaluate(figureBreaks);
			expect(`${path} at ${width} px: no figure breaks between two of its characters`, cut.slice(0, 5), []);
		}
		await page.close();
	}
}

// A computed value a check wrote as words is printed as written and said to
// be English, on the Spanish page too: an exact row's label was once taken
// for a number, so "mean 33.333333 dB, threshold 35 dB" was read in Spanish
// and "IACF -1" had its hyphen set as a minus. Every row of every Spanish
// topic page and of the closest table whose check carries a computed label
// prints it in a block of its own, in English, letter for letter.
const computedLabels = new Map();
for (const check of conformance.checks) {
	if (check.computed.label === undefined) continue;
	const anchor = check.id.slice(check.domain.length + 1).replaceAll('/', '--');
	computedLabels.set(anchor, computedLabels.has(anchor) ? null : check.computed.label);
}
const labels = Object.fromEntries([...computedLabels].filter(([, label]) => label !== null));

let labelsRead = 0;
for (const path of ['/es/reference/conformance/', ...conformanceTopicIds.map((topic) => `/es/reference/conformance/${topic}/`)]) {
	const page = await open(path);
	const got = await page.evaluate((labels) => {
		const wrong = [];
		let read = 0;
		const rows = [
			...[...document.querySelectorAll('.conformance-domain tr[id]')].map((row) => [row.id, row]),
			...[...document.querySelectorAll('.conformance-closest tbody tr')].map((row) => [
				decodeURIComponent(new URL(row.cells[1].querySelector('a').href).hash.slice(1)),
				row,
			]),
		];
		for (const [anchor, row] of rows) {
			const label = labels[anchor];
			const computed = row.cells[3].querySelector(':scope > div');
			if (label === undefined || !computed) continue;
			read += 1;
			if (computed.lang !== 'en' || computed.textContent !== label) {
				wrong.push(`${anchor}: lang ${computed.lang || '(none)'}, "${computed.textContent}"`);
			}
		}
		return { read, wrong: wrong.slice(0, 5) };
	}, labels);
	labelsRead += got.read;
	expect(`${path}: a computed label is printed as the check wrote it, in English`, got.wrong, []);
	await page.close();
}
// A guard that found no labelled row would pass on any page.
expect('the Spanish conformance pages print computed labels to check', labelsRead > 0, true);

// On a phone a row of the closest table is a card, each cell under the name
// of its column, floated into a gutter the cell keeps at its start. The first
// cell lost its gutter to the rule that trims every table's first cell, and
// its name ("Used, deviation") sat outside the card. Every name of every card
// starts inside its row, in both languages.
for (const prefix of ['', '/es']) {
	const path = `${prefix}/reference/conformance/`;
	const page = await open(path);
	await page.setViewport({ width: 390, height: 844 });
	const outside = await page.evaluate(() => {
		const out = [];
		for (const row of document.querySelectorAll('.conformance-closest tbody tr')) {
			const start = row.getBoundingClientRect().left;
			for (const cell of row.cells) {
				const style = getComputedStyle(cell);
				const name = getComputedStyle(cell, '::before');
				if (name.content === 'none') continue;
				// The name floats to the start of the cell's content box, pulled
				// back by its own negative margin.
				const left = cell.getBoundingClientRect().left + parseFloat(style.borderLeftWidth) + parseFloat(style.paddingLeft) + parseFloat(name.marginLeft);
				if (left < start - 0.5) out.push(`${name.content} starts ${Math.round(start - left)} px before its card`);
			}
		}
		return { cards: document.querySelectorAll('.conformance-closest tbody tr').length > 0, outside: [...new Set(out)] };
	});
	expect(`${path} at 390 px: every name of a closest card starts inside the card`, outside, { cards: true, outside: [] });
	await page.close();
}

// Printed, a topic page is the rows the reader chose, whole: every domain the
// filter leaves opens before the print and closes after it, and so does the
// key that explains their bars, the controls and the page actions are left
// off the paper, no table is wider than the sheet, and a page printed
// from the dark theme is printed in the light theme's text colours, since
// paper is white whatever the screen was.
{
	const path = '/reference/conformance/buildings/';
	const colours = {};
	for (const theme of ['light', 'dark']) {
		const page = await browser.newPage();
		await page.setViewport({ width: 1047, height: 740 });
		await page.evaluateOnNewDocument((value) => localStorage.setItem('starlight-theme', value), theme);
		await page.goto(`${BASE}${BASE_PATH}${path}`, { waitUntil: 'networkidle0', timeout: 90000 });
		await page.evaluate(() => window.dispatchEvent(new Event('beforeprint')));
		await page.emulateMediaType('print');
		const got = await page.evaluate(() => {
			const sections = [...document.querySelectorAll('details[data-domain-section]')];
			const tables = [...document.querySelectorAll('details[data-domain-section] table')];
			const rows = [...document.querySelectorAll('details[data-domain-section] tbody tr:not([hidden])')];
			const sheet = document.querySelector('[data-conformance-topic]').getBoundingClientRect().right;
			// Drawn, and not only as wide as the sheet: a table a print rule
			// hid has no width to overflow it with.
			const drawn = (element) =>
				element.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && element.getBoundingClientRect().height > 0;
			return {
				open: sections.every((section) => section.open),
				tables: tables.length > 0 && tables.every(drawn),
				rows: rows.length > 0 && rows.every(drawn),
				key: [...document.querySelectorAll('details.conformance-key, details.key-bases')].map((details) => details.open && getComputedStyle(details).display !== 'none'),
				controls: getComputedStyle(document.querySelector('[data-controls]')).display,
				actions: [...document.querySelectorAll('.page-actions')].map((actions) => getComputedStyle(actions).display),
				clipped: tables.filter((table) => table.scrollWidth > table.clientWidth + 1 || table.getBoundingClientRect().right > sheet + 1).length,
				text: getComputedStyle(document.querySelector('tr[data-verdict] > td:nth-child(3)')).color,
				page: getComputedStyle(document.documentElement).page,
			};
		});
		await page.emulateMediaType('screen');
		await page.evaluate(() => window.dispatchEvent(new Event('afterprint')));
		const closedAgain = await page.evaluate(() =>
			[...document.querySelectorAll('details[data-domain-section], details.conformance-key, details.key-bases')].every((section) => !section.open),
		);
		await page.close();
		colours[theme] = got.text;
		const { text, ...rest } = got;
		expect(`${path} printed from the ${theme} theme: every domain and the key open, no control or page action, no table past the sheet, landscape, and closed again after`, {
			...rest,
			actions: [...new Set(rest.actions)],
			closedAgain,
		}, { open: true, tables: true, rows: true, key: [true, true], controls: 'none', actions: ['none'], clipped: 0, page: 'conformance-topic', closedAgain: true });
	}
	expect(`${path}: printed from the dark theme, the text is the colour it is printed in from the light one`, colours.dark, colours.light);
}

// A reader whose browser sets a larger font prints the same table. At 20 px
// the report on a landscape sheet is narrower than 52rem, the width under
// which a screen turns each row into a card, and the cards' heading, clipped
// to one pixel, was printed so: on paper the six columns stay a table, its
// heading drawn and repeated, at any font. The index, printed on a portrait
// sheet at that font, keeps its closest checks as cards, so nothing on it is
// wider than the sheet and the browser has no page to shrink to fit.
for (const px of [20, 24]) {
	for (const path of ['/reference/conformance/buildings/', '/es/reference/conformance/buildings/']) {
		const page = await browser.newPage();
		await page.setViewport({ width: 1047, height: 740 });
		await page.goto(`${BASE}${BASE_PATH}${path}`, { waitUntil: 'networkidle0', timeout: 90000 });
		await page.addStyleTag({ content: `html { font-size: ${px}px !important; }` });
		await page.evaluate(() => window.dispatchEvent(new Event('beforeprint')));
		await page.emulateMediaType('print');
		const got = await page.evaluate(() => {
			const tables = [...document.querySelectorAll('details[data-domain-section] table')];
			const heads = tables.map((table) => table.tHead);
			return {
				display: [...new Set(tables.map((table) => getComputedStyle(table).display))],
				head: [...new Set(heads.map((head) => getComputedStyle(head).display))],
				headDrawn: heads.every((head) => head.getBoundingClientRect().height > 1 && getComputedStyle(head).clipPath === 'none'),
				clipped: tables.filter((table) => table.scrollWidth > table.clientWidth + 1).length,
				wide: document.documentElement.scrollWidth <= innerWidth,
			};
		});
		await page.close();
		expect(`${path} printed at a ${px} px font: the domains print as tables with their heading drawn, none past the sheet`, got, {
			display: ['table'],
			head: ['table-header-group'],
			headDrawn: true,
			clipped: 0,
			wide: true,
		});
	}
	{
		const path = '/reference/conformance/';
		const page = await browser.newPage();
		await page.setViewport({ width: 718, height: 1047 });
		await page.goto(`${BASE}${BASE_PATH}${path}`, { waitUntil: 'networkidle0', timeout: 90000 });
		await page.addStyleTag({ content: `html { font-size: ${px}px !important; }` });
		await page.emulateMediaType('print');
		const got = await page.evaluate(() => ({
			closest: !!document.querySelector('.conformance-closest table'),
			wide: document.documentElement.scrollWidth <= innerWidth,
		}));
		await page.close();
		expect(`${path} printed portrait at a ${px} px font: nothing is wider than the sheet`, got, { closest: true, wide: true });
	}
}

// --- The line under a guide's title ------------------------------------------

// The "Verified by" line (src/components/VerifiedBy.astro) is a sentence with
// its domains as links in it. A template that leaves no text between an
// expression and the element after it glues the two ("6 inHearing
// threshold"), which no check of the markup sees, so the line is read here as
// a reader reads it: a space before each link, the count of each domain in
// front of it, and the counts adding up to the total the line opens with. The
// pages are one guide in one domain and one in several, in both languages.
// The line stands above the Markdown content, out of reach of the styles that
// colour its links, and for a while its own were the browser's default blue: they
// have to be the colour of a link in the text.
for (const path of [
	'/perception/hearing/hearing-threshold/',
	'/es/perception/hearing/hearing-threshold/',
	'/signals/metrology/compliance-verification/',
	'/es/signals/metrology/compliance-verification/',
]) {
	const page = await open(path);
	const got = await page.evaluate(() => {
		const line = document.querySelector('[data-verified-by]');
		if (!line) return { line: false };
		const links = [...line.querySelectorAll('a')];
		const before = links.map((link) => link.previousSibling?.textContent ?? '');
		const counts = before.map((text) => Number(/(\d+) \S+\s$/.exec(text)?.[1] ?? Number.NaN));
		return {
			line: true,
			glued: links.filter((_, i) => !/\s$/.test(before[i])).map((link) => link.textContent),
			counted: counts.every(Number.isInteger),
			adds: counts.reduce((sum, n) => sum + n, 0) === Number(line.getAttribute('data-verified-by')),
			coloured: getComputedStyle(links[0]).color === getComputedStyle(document.querySelector('.sl-markdown-content p a')).color,
		};
	});
	expect(`${path}: the "Verified by" line keeps a space before each domain, counts it, and adds up`, got, {
		line: true,
		glued: [],
		counted: true,
		adds: true,
		coloured: true,
	});
	await page.close();
}

// The line that joins a page to the errata registry
// (src/components/ErrataLinks.astro), read the same way on a page at each end
// of it: a space before each link, one link per item it counts, the closing
// full stop, the links in the colour of a link in the text, and one of them
// leading back to the page at the other end.
for (const prefix of ['', '/es']) {
	const guide = `${prefix}/buildings/insulation/insulation-ratings/`;
	const errata = `${prefix}/reference/errata/iso-717/`;
	for (const [path, attribute, other] of [
		[guide, 'data-recorded-errata', errata],
		[errata, 'data-errata-uses', guide],
	]) {
		const page = await open(path);
		const got = await page.evaluate((name) => {
			const line = document.querySelector(`[${name}]`);
			if (!line) return { line: false };
			const links = [...line.querySelectorAll('a')];
			return {
				line: true,
				glued: links.filter((link) => !/\s$/.test(link.previousSibling?.textContent ?? '')).map((link) => link.textContent),
				counted: links.length === Number(line.getAttribute(name)),
				stop: line.textContent.trim().endsWith('.'),
				coloured: getComputedStyle(links[0]).color === getComputedStyle(document.querySelector('.sl-markdown-content p a')).color,
				paths: links.map((link) => link.pathname),
			};
		}, attribute);
		const { paths = [], ...rest } = got;
		expect(`${path}: the line that joins it to the errata registry reads as a sentence and links ${other}`, { ...rest, other: paths.includes(`${BASE_PATH}${other}`) }, {
			line: true,
			glued: [],
			counted: true,
			stop: true,
			coloured: true,
			other: true,
		});
		await page.close();
	}
}

// --- The errata registry -----------------------------------------------------

/** Where the browser ends up after opening `path`, once the router has run. */
async function landing(path) {
	const page = await open(path);
	await new Promise((resolve) => setTimeout(resolve, 300));
	const got = await page.evaluate(() => {
		const id = decodeURIComponent(location.hash.slice(1));
		return {
			path: location.pathname,
			hash: id,
			target: !!id && !!document.getElementById(id),
		};
	});
	await page.close();
	return got;
}

const MOVED = [
	// An entry of a standards family, by the anchor it had on the single page.
	{
		from: '/reference/errata/#iso-717-22020-annex-c-example-c1-ci-of-the-bare-floor',
		page: '/reference/errata/iso-717/',
		id: 'iso-717-22020-annex-c-example-c1-ci-of-the-bare-floor',
	},
	// An anchor computed from typeset mathematics, which only the build knows.
	{
		from: '/reference/errata/#iso-51362003-annex-d-annex-h-and-annex-i-c34-according-to-equation-3',
		page: '/reference/errata/iso-5136/',
		id: 'iso-51362003-annex-d-annex-h-and-annex-i-c34-according-to-equation-3',
	},
	// A book, and the properties that are not errata.
	{
		from: '/reference/errata/#related-source-properties-that-are-not-errata',
		page: '/reference/errata/not-errata/',
		id: 'related-source-properties-that-are-not-errata',
	},
	// A Spanish anchor with accents, percent-encoded as a browser sends it.
	{
		from: `/es/reference/errata/#${encodeURIComponent('osses-garcía--kohlrausch-2016-modelo-de-intensidad-de-fluctuación-ec-3')}`,
		page: '/es/reference/errata/osses-garcia-kohlrausch/',
		id: 'osses-garcía--kohlrausch-2016-modelo-de-intensidad-de-fluctuación-ec-3',
	},
];

for (const moved of MOVED) {
	expect(`errata: ${decodeURIComponent(moved.from)} lands on the entry's page`, await landing(moved.from), {
		path: `${BASE_PATH}${moved.page}`,
		hash: moved.id,
		target: true,
	});
}

for (const path of ['/reference/errata/', '/es/reference/errata/']) {
	// A section of the index itself stays on the index.
	const section = await (async () => {
		const page = await open(path);
		const id = await page.evaluate(() => document.querySelector('.sl-markdown-content h2[id]')?.id);
		await page.close();
		return id;
	})();
	expect(`errata: ${path}#${section} stays on the index`, await landing(`${path}#${section}`), {
		path: `${BASE_PATH}${path}`,
		hash: section,
		target: true,
	});
	// A fragment no entry has is left alone.
	expect(`errata: ${path}#no-such-entry stays on the index`, await landing(`${path}#no-such-entry`), {
		path: `${BASE_PATH}${path}`,
		hash: 'no-such-entry',
		target: false,
	});
}

// Every entry link on the index reads as the entry's heading, mathematics
// typeset. The heading's plain text is what is left of a formula once it is
// typeset: a radical, an exponent and every subscript drop out, and KaTeX's
// zero-width spaces (U+200B) stay behind. The hydraulic diameter of ISO 5136,
// D_h = √(S_f2/π), was listed as "Dh=Sf2/π" with three of them. So outside
// a formula a link carries no zero-width space, and it carries the same
// formulas, by their TeX, as the heading it points at on the family page.
for (const path of ['/reference/errata/', '/es/reference/errata/']) {
	const page = await open(path);
	const got = await page.evaluate(async () => {
		const ZWSP = '\u200b';
		const flat = (element) => {
			const copy = element.cloneNode(true);
			for (const formula of copy.querySelectorAll('.katex')) formula.remove();
			return copy.textContent ?? '';
		};
		const tex = (element) =>
			[...element.querySelectorAll('.katex')].map((formula) => formula.getAttribute('aria-label') ?? '');
		const links = [...document.querySelectorAll('[data-errata-family] ul a')];
		const pages = new Map();
		const problems = [];
		let formulas = 0;
		for (const link of links) {
			const url = new URL(link.href);
			const id = decodeURIComponent(url.hash.slice(1));
			if (flat(link).includes(ZWSP)) problems.push(`#${id}: zero-width space in "${flat(link)}"`);
			if (!pages.has(url.pathname)) {
				const html = await (await fetch(url.pathname)).text();
				pages.set(url.pathname, new DOMParser().parseFromString(html, 'text/html'));
			}
			const heading = pages.get(url.pathname).getElementById(id);
			if (!heading) {
				problems.push(`#${id}: no heading with that id on ${url.pathname}`);
				continue;
			}
			const want = tex(heading);
			formulas += want.length;
			if (JSON.stringify(tex(link)) !== JSON.stringify(want)) {
				problems.push(`#${id}: the link carries ${JSON.stringify(tex(link))}, the heading ${JSON.stringify(want)}`);
			}
		}
		return { links: links.length, formulas, problems };
	});
	await page.close();
	expect(
		`errata: ${path} lists every entry as its heading reads, mathematics typeset ` +
			`(${got.links} links, ${got.formulas} formulas)` +
			(got.problems.length ? `\n    ${got.problems.slice(0, 5).join('\n    ')}` : ''),
		{ some: got.links > 0, withMath: got.formulas > 0, problems: got.problems.length },
		{ some: true, withMath: true, problems: 0 },
	);
}

// --- The search panel ----------------------------------------------------------

/** A result's own title link, not the links of the sections listed under it. */
const TITLE_LINK = '.pagefind-ui__result-inner > .pagefind-ui__result-title > .pagefind-ui__result-link';

/**
 * Search from the panel, as a reader does, and read back every result as the
 * panel draws it: its link, its title and the metadata tags under it.
 */
async function searchPanel(path, query, wanted) {
	const page = await open(path);
	await page.click('site-search button[data-open-modal]');
	await page.waitForSelector('#starlight__search input', { visible: true });
	await page.type('#starlight__search input', query);
	// The panel lays out every result at once and fills each one in as its
	// data arrives, so the order can be read only once every page the check
	// compares has arrived. A page that never does is reported by the
	// expectation below rather than by a timeout here.
	await page
		.waitForFunction(
			(hrefs, titleLink) =>
				hrefs.every((href) =>
					[...document.querySelectorAll(`.pagefind-ui__result ${titleLink}`)].some(
						(link) => link.getAttribute('href')?.includes(href) && link.textContent.trim(),
					),
				),
			{ timeout: 60000 },
			wanted,
			TITLE_LINK,
		)
		.catch(() => {});
	const results = await page.evaluate((titleLink) =>
		[...document.querySelectorAll('.pagefind-ui__result')].map((result) => {
			const link = result.querySelector(titleLink);
			return {
				href: link?.getAttribute('href') ?? '',
				title: link?.textContent.trim() ?? '',
				tags: [...result.querySelectorAll('[data-pagefind-ui-meta]')].map((tag) =>
					tag.getAttribute('data-pagefind-ui-meta'),
				),
			};
		}),
		TITLE_LINK,
	);
	await page.close();
	return results;
}

for (const { path, query, guide, errata, title } of [
	{
		path: '/reference/errata/',
		query: 'VDI 2081 Blatt 2',
		guide: '/devices/noise-control/vdi2081-air-systems/',
		errata: '/reference/errata/vdi-2081/',
		title: 'Errata in VDI 2081',
	},
	{
		path: '/es/reference/errata/',
		query: 'VDI 2081 Blatt 2',
		guide: '/es/devices/noise-control/vdi2081-air-systems/',
		errata: '/es/reference/errata/vdi-2081/',
		title: 'Erratas de VDI 2081',
	},
]) {
	const results = await searchPanel(path, query, [errata, guide]);
	const at = (route) => results.findIndex((result) => result.href.includes(route));
	const page = results[at(errata)];
	expect(
		`search "${query}" (${path}): the errata page is listed under its own title, after the guide`,
		{
			title: page?.title,
			noTag: !page?.tags.includes('display_title'),
			guideFirst: at(guide) !== -1 && at(guide) < at(errata),
		},
		{ title, noTag: true, guideFirst: true },
	);
}

// --- The published catalogues ---------------------------------------------

/** Every catalogue page the sidebar lists; the build holds the list to the pages. */
const CATALOGUE_PAGES = catalogueSlugs.length;

/** What the finder offers and where it sits, read off a loaded page. */
const finderState = (page) =>
	page.evaluate(() => {
		const finder = document.querySelector('[data-finder]');
		const jump = document.querySelector('[data-finder-jump]');
		const select = finder?.querySelector('[data-category]');
		const options = [...(select?.options ?? [])];
		return {
			shown: !!finder && !finder.hidden && !!jump && !jump.hidden,
			pages: options.filter((option) => option.value).length,
			selected: select?.selectedOptions[0]?.textContent.trim() ?? '',
			// The button that opens the chosen page waits for a choice.
			open: finder?.querySelector('[data-open]')?.disabled === false ? 'offered' : 'waiting',
			aboveTable: finder?.nextElementSibling?.classList.contains('table-scroll') ?? false,
			aboveIndex: finder?.nextElementSibling?.hasAttribute('data-catalogue-index') ?? false,
			filters: !!finder?.querySelector('[data-search]'),
			jump: jump?.querySelector('button')?.textContent.trim() ?? '',
		};
	});

/**
 * Run `act` on the finder and report whether the tab stayed where it was:
 * the address after it (a navigation it started has had time to commit),
 * whether the choice moved off the option the page was built with, whether
 * the select kept the focus and whether the button now offers to open.
 * A tab that left is brought back, so the checks after it run on the page
 * they name, and unless `keep` is set the select goes back to the page's
 * own choice.
 */
async function stays(page, act, { keep = false } = {}) {
	const start = page.url();
	await act();
	await new Promise((resolve) => setTimeout(resolve, 1000));
	const url = page.url();
	if (url !== start) {
		await page.goto(start, { waitUntil: 'networkidle0', timeout: 90000 });
		return { url, moved: true, focused: false, open: 'left the page' };
	}
	const state = await page.evaluate(() => {
		const select = document.querySelector('[data-category]');
		return {
			moved: !select.selectedOptions[0]?.defaultSelected,
			focused: document.activeElement === select,
		};
	});
	const { open } = await finderState(page);
	if (!keep) {
		await page.evaluate(() => {
			const select = document.querySelector('[data-category]');
			select.value = [...select.options].find((option) => option.defaultSelected)?.value ?? '';
			select.dispatchEvent(new Event('change'));
		});
	}
	return { url, ...state, open };
}

/** Type `query` into the finder and report the rows left and what it says. */
async function filterRows(page, query) {
	await page.$eval('[data-search]', (input) => {
		input.value = '';
	});
	await page.type('[data-search]', query);
	return page.evaluate(() => {
		const rows = [...document.querySelectorAll('[data-catalogue] tbody tr')];
		const visible = rows.filter((row) => !row.hidden);
		return {
			total: rows.length,
			visible: visible.length,
			names: visible.map((row) => row.cells[0].textContent.trim()),
			count: document.querySelector('[data-count]')?.textContent.trim() ?? '',
			empty: document.querySelector('[data-empty-message]')?.textContent.trim() ?? '',
		};
	});
}

for (const { path, lang, label, steel, english, table, jump } of [
	{
		path: '/reference/catalogues/solids/',
		lang: 'en',
		label: 'Solids (260 rows)',
		steel: 'steel',
		english: null,
		table: 'Published table',
		jump: 'Go to the table',
	},
	{
		path: '/es/reference/catalogues/solids/',
		lang: 'es',
		label: 'Sólidos (260 filas)',
		steel: 'acero',
		english: 'aluminium',
		table: 'Tabla publicada',
		jump: 'Ir a la tabla',
	},
]) {
	const page = await open(path);

	expect(`${path}: the finder lists every catalogue, this one chosen, above the table`, await finderState(page), {
		shown: true,
		pages: CATALOGUE_PAGES,
		selected: label,
		open: 'waiting',
		aboveTable: true,
		aboveIndex: false,
		filters: true,
		jump,
	});

	// The controls speak the page's language.
	{
		const labels = await page.evaluate(() =>
			[...document.querySelectorAll('[data-finder] label > span')].map((span) => span.textContent.trim()),
		);
		expect(`${path}: the table filter is labelled in ${lang}`, labels.includes(table), true);
	}

	// A material finds its rows and only rows that name it.
	{
		const got = await filterRows(page, steel);
		expect(
			`${path}: "${steel}" narrows the table to rows that name it, and the count says how many`,
			{
				some: got.visible > 0,
				fewer: got.visible < got.total,
				count: got.count.startsWith(`${got.visible} `),
			},
			{ some: true, fewer: true, count: true },
		);
	}

	// The Spanish page still finds a row by the book's own English.
	if (english) {
		const got = await filterRows(page, english);
		expect(`${path}: "${english}", the book's word, still finds the row that reads in Spanish`, got.visible > 0, true);
	}

	// A filter that empties the table says so, in the page's language.
	{
		const got = await filterRows(page, 'zzzz-no-such-material');
		expect(`${path}: a filter that matches nothing says so`, {
			visible: got.visible,
			says: got.empty.length > 0,
			spanish: lang === 'es' ? got.empty.startsWith('Ninguna') : got.empty.startsWith('No row'),
		}, { visible: 0, says: true, spanish: true });
		await page.$eval('[data-search]', (input) => {
			input.value = '';
			input.dispatchEvent(new Event('input'));
		});
	}

	// The published table: one book's table, and only its rows.
	{
		const wanted = await page.$eval('[data-table] option:nth-child(2)', (option) => option.value);
		await page.select('[data-table]', wanted);
		const got = await page.evaluate(() => {
			const rows = [...document.querySelectorAll('[data-catalogue] tbody tr')].filter((row) => !row.hidden);
			return { some: rows.length > 0, tables: [...new Set(rows.map((row) => row.dataset.table))] };
		});
		expect(`${path}: choosing a published table shows its rows alone`, got, { some: true, tables: [wanted] });
		await page.select('[data-table]', '');
	}

	// A mark opens its explanation on a click, and a second click closes it.
	{
		// One handle for both clicks: an open mark lends its `title` to the
		// tooltip, so a selector on `[title]` would find the next mark instead.
		const mark = await page.$('[data-catalogue] td > [class^="cell-"][title]');
		const title = await mark.evaluate((element) => element.getAttribute('title'));
		await mark.evaluate((element) => element.scrollIntoView({ block: 'center' }));
		await mark.click();
		const open = await page.$eval('.catalogue-tip', (tip) => ({ shown: !tip.hidden, text: tip.textContent }));
		await mark.click();
		const closed = await page.$eval('.catalogue-tip', (tip) => tip.hidden);
		expect(`${path}: a mark opens its explanation on a click and closes on the next`, { ...open, closed }, {
			shown: true,
			text: title,
			closed: true,
		});
	}

	// The button at the top lands on the panel.
	{
		await page.evaluate(() => window.scrollTo(0, 0));
		await page.click('[data-jump]');
		await new Promise((resolve) => setTimeout(resolve, 1200));
		const top = await page.$eval('[data-finder]', (finder) => finder.getBoundingClientRect().top);
		expect(`${path}: the button at the top brings the panel into view`, top >= 0 && top < 400, true);
	}

	// On a phone each row is a card: a quantity reads its column's heading and
	// unit, and a cell the row does not have is left out.
	{
		await page.setViewport({ width: 390, height: 844 });
		const got = await page.evaluate(() => {
			const section = document.querySelector('[data-catalogue]');
			const headings = [...section.querySelectorAll('thead th')].map((th) => th.firstChild?.textContent.trim());
			const units = [...section.querySelectorAll('thead th')].map((th) => th.querySelector('.unit')?.textContent.trim() ?? '');
			const row = [...section.querySelectorAll('tbody tr')].find((tr) =>
				[...tr.cells].some((cell, at) => at > 0 && units[at] && cell.textContent.trim()),
			);
			const at = [...row.cells].findIndex((cell, index) => index > 0 && units[index] && cell.textContent.trim());
			const cell = row.cells[at];
			const unquote = (text) => text.replace(/^"|"$/g, '');
			const blank = [...row.cells].find((candidate) => candidate.tagName === 'TD' && candidate.childNodes.length === 0);
			return {
				label: unquote(getComputedStyle(cell, '::before').content) === headings[at],
				unit: unquote(getComputedStyle(cell, '::after').content) === ` ${units[at]}`,
				blankHidden: !blank || getComputedStyle(blank).display === 'none',
				card: getComputedStyle(row).display === 'block',
			};
		});
		expect(`${path}: on a phone a row is a card whose cells carry their column's heading and unit`, got, {
			label: true,
			unit: true,
			blankHidden: true,
			card: true,
		});
		await page.setViewport({ width: 1280, height: 900 });
	}

	// Walking the list from the keyboard stays on the page: an arrow or a
	// letter on the closed select changes the choice, and most browsers call
	// each step a change.
	for (const [key, how] of [['ArrowDown', 'an arrow'], [lang === 'es' ? 'm' : 'p', 'a letter']]) {
		const got = await stays(page, async () => {
			await page.focus('[data-category]');
			await page.keyboard.press(key);
		});
		expect(`${path}: ${how} on the catalogue select moves the choice and stays on the page, focus kept`, got, {
			url: page.url(),
			moved: true,
			focused: true,
			open: 'offered',
		});
	}

	// Choosing another catalogue opens its page at its table, once the button
	// beside the select is pressed and not before.
	{
		const target = await page.$eval('[data-category]', (select) =>
			[...select.options].find((option) => option.value.includes('/porous-materials/'))?.value,
		);
		const chosen = await stays(page, () => page.select('[data-category]', target), { keep: true });
		expect(`${path}: choosing the porous materials alone leaves the page where it is`, {
			url: chosen.url,
			moved: chosen.moved,
			open: chosen.open,
		}, { url: page.url(), moved: true, open: 'offered' });
		// Without a button to press there is nothing more to see here, and the
		// line above has already said so.
		if (chosen.open === 'offered') {
			await Promise.all([page.waitForNavigation({ waitUntil: 'networkidle0' }), page.click('[data-open]')]);
			await new Promise((resolve) => setTimeout(resolve, 300));
			const got = await page.evaluate(() => {
				const finder = document.querySelector('[data-finder]');
				const top = finder.getBoundingClientRect().top;
				return { path: location.pathname, hash: location.hash, panelInView: top >= 0 && top < innerHeight / 2 };
			});
			expect(`${path}: the button opens the porous materials' page at the table`, got, {
				path: `${BASE_PATH}${lang === 'es' ? '/es' : ''}/reference/catalogues/porous-materials/`,
				hash: '#catalogue-porous',
				panelInView: true,
			});
			// Back on the page the choice was made on, the select names that
			// page and the button waits again.
			await Promise.all([page.waitForNavigation({ waitUntil: 'networkidle0' }), page.goBack()]);
			const back = await finderState(page);
			expect(`${path}: back from that page, the finder names this catalogue again`, {
				selected: back.selected,
				open: back.open,
			}, { selected: label, open: 'waiting' });
		}
	}

	await page.close();
}

// A page with two tables filters both: the absorption coefficients carry the
// few rows the same books price in equivalent absorption area.
{
	const page = await open('/reference/catalogues/absorption-coefficients/');
	const got = await page.evaluate(() => ({
		sections: document.querySelectorAll('[data-catalogue]').length,
		aboveFirst: document.querySelector('[data-finder]')?.closest('[data-catalogue]')?.dataset.catalogue,
	}));
	const filtered = await filterRows(page, 'audience');
	const byTable = await page.evaluate(() =>
		[...document.querySelectorAll('[data-catalogue]')].map((section) => [...section.querySelectorAll('tbody tr')].filter((row) => !row.hidden).length),
	);
	expect('/reference/catalogues/absorption-coefficients/: one panel filters both tables', {
		sections: got.sections,
		aboveFirst: got.aboveFirst,
		some: filtered.visible > 0,
		areasKept: byTable[1] > 0,
	}, { sections: 2, aboveFirst: 'absorption', some: true, areasKept: true });
	await page.close();
}

// A link to the second table of a page lands on that table. The panel sits
// above the first one, and the script puts it in view when the address names
// the first table, which is what the Open button and the router send; a link
// to the absorption areas names the second, and a script that put the panel
// in view for any table pulled the reader back above every row of the first.
// Chrome scrolls to the address's target again once the page has loaded,
// which hides that pull there (Firefox keeps it), so the page is read twice:
// when its scripts have run, the panel must not be on screen (Chrome has not
// yet scrolled to the target then, so the table need not be either), and
// once it has settled, the heading of the areas table must be and the panel
// still not.
for (const path of [
	'/reference/catalogues/absorption-coefficients/#catalogue-absorptionAreas',
	'/es/reference/catalogues/absorption-coefficients/#catalogue-absorptionAreas',
]) {
	const page = await browser.newPage();
	await page.setViewport({ width: 1280, height: 900 });
	await page.evaluateOnNewDocument(() => {
		/** Whether the heading of the areas table and the panel are on screen. */
		window.__catalogueView = () => {
			const heading = document.querySelector('#catalogue-absorptionAreas thead')?.getBoundingClientRect();
			const finder = document.querySelector('[data-finder]')?.getBoundingClientRect();
			return {
				areasHeading: !!heading && heading.top >= 0 && heading.bottom <= innerHeight,
				finder: !!finder && finder.bottom > 0 && finder.top < innerHeight,
			};
		};
		// Module scripts, the finder's among them, run before this fires.
		document.addEventListener('DOMContentLoaded', () => {
			window.__cataloguePanelAtScripts = window.__catalogueView().finder;
		});
	});
	await page.goto(`${BASE}${BASE_PATH}${path}`, { waitUntil: 'networkidle0', timeout: 90000 });
	await new Promise((resolve) => setTimeout(resolve, 300));
	const got = await page.evaluate(() => ({
		panelAtScripts: window.__cataloguePanelAtScripts,
		settled: window.__catalogueView(),
	}));
	expect(`catalogues: ${path} lands on the areas table, not on the panel above the first`, got, {
		panelAtScripts: false,
		settled: { areasHeading: true, finder: false },
	});
	await page.close();
}

// Every word a filter suggests finds a row of its own catalogue, on every
// catalogue page and in both languages. A suggestion that finds nothing tells
// the reader the filter is broken. Each word is typed into the finder and the
// rows it leaves are counted, so what is searched is what the browser
// searches: the cells a row shows, the key of its table and the words it
// carries in `data-also`, and not a list of the fields the generator writes.
// A page with two tables suggests the words of its first one; the second
// keeps its own, and they have to find its rows too. A row is also found by
// what its first cell shows typed as one phrase: the first row of each table
// with a variant by its name and variant, and the first with a group by its
// group and name, though the cell writes a space at the edge of each and
// joins its words with another.
for (const slug of catalogueSlugs) {
	for (const path of [`/${slug}/`, `/es/${slug}/`]) {
		const page = await open(path);
		const got = await page.evaluate(() => {
			const search = document.querySelector('[data-search]');
			const sections = [...document.querySelectorAll('[data-catalogue]')];
			if (!search || sections.length === 0) return { shown: false, lost: [] };
			const lost = [];
			const typed = [];
			let words = 0;
			const find = (section, row, query) => {
				search.value = query;
				search.dispatchEvent(new Event('input'));
				if (row.hidden) typed.push(`${section.dataset.catalogue}: "${query}"`);
			};
			for (const section of sections) {
				const rows = [...section.querySelectorAll('tbody tr')].map((row) => {
					const shown = row.cells[0].querySelector(':scope > span');
					const piece = (selector) => shown?.querySelector(selector)?.textContent.trim() ?? '';
					const name = shown?.cloneNode(true);
					name?.querySelectorAll('.group, .variant').forEach((element) => element.remove());
					return { row, group: piece('.group'), variant: piece('.variant'), name: name?.textContent.trim() ?? '' };
				});
				const withVariant = rows.find(({ name, variant }) => name && variant);
				if (withVariant) find(section, withVariant.row, `${withVariant.name} ${withVariant.variant}`);
				const withGroup = rows.find(({ name, group }) => name && group);
				if (withGroup) find(section, withGroup.row, `${withGroup.group} ${withGroup.name}`);
				for (const word of (section.dataset.placeholder ?? '').split(', ').filter(Boolean)) {
					words += 1;
					search.value = word;
					search.dispatchEvent(new Event('input'));
					if (![...section.querySelectorAll('tbody tr')].some((row) => !row.hidden)) {
						lost.push(`${section.dataset.catalogue}: "${word}"`);
					}
				}
			}
			search.value = '';
			search.dispatchEvent(new Event('input'));
			return {
				shown: words > 0 && search.placeholder === sections[0].dataset.placeholder,
				lost,
				typed,
			};
		});
		expect(`${path}: every word the filter suggests finds a row of its catalogue`, { shown: got.shown, lost: got.lost }, { shown: true, lost: [] });
		expect(`${path}: a name typed with its variant, and a group with its name, finds its row`, got.typed, []);
		await page.close();
	}
}

// The overview: the finder chooses a catalogue and sits above the list that
// a reader without the script follows.
for (const { path, choose, jump } of [
	{ path: '/reference/catalogues/', choose: 'Choose a catalogue', jump: 'Go to the catalogues' },
	{ path: '/es/reference/catalogues/', choose: 'Elige un catálogo', jump: 'Ir a los catálogos' },
]) {
	const page = await open(path);
	const got = await finderState(page);
	const links = await page.$$eval('[data-catalogue-index] a', (anchors) => anchors.length);
	expect(`${path}: the finder offers every catalogue above the list of them`, { ...got, links }, {
		shown: true,
		pages: CATALOGUE_PAGES,
		selected: choose,
		open: 'waiting',
		aboveTable: false,
		aboveIndex: true,
		filters: false,
		jump,
		links: CATALOGUE_PAGES,
	});
	// An arrow off the line that asks for a choice picks the first catalogue
	// and stays here; the button then opens it.
	const arrow = await stays(
		page,
		async () => {
			await page.focus('[data-category]');
			await page.keyboard.press('ArrowDown');
		},
		{ keep: true },
	);
	expect(`${path}: an arrow on the catalogue select stays on the overview, focus kept`, arrow, {
		url: page.url(),
		moved: true,
		focused: true,
		open: 'offered',
	});
	if (arrow.open === 'offered') {
		await Promise.all([page.waitForNavigation({ waitUntil: 'networkidle0' }), page.click('[data-open]')]);
		expect(`${path}: the button then opens the first catalogue at its table`, new URL(page.url()).pathname.endsWith('/reference/catalogues/solids/') && new URL(page.url()).hash, '#catalogue-solids');
	}
	await page.close();
}

// A link written against the old single page lands on the catalogue's page.
const CATALOGUE_MOVES = [
	// An English heading.
	{ from: '/reference/catalogues/#porous-materials', page: '/reference/catalogues/porous-materials/', hash: '' },
	// A Spanish heading with an accent, percent-encoded as a browser sends it.
	{
		from: `/es/reference/catalogues/#${encodeURIComponent('coeficientes-de-absorción')}`,
		page: '/es/reference/catalogues/absorption-coefficients/',
		hash: '',
	},
	// The plain-ASCII anchor the Spanish guides linked.
	{ from: '/es/reference/catalogues/#solidos', page: '/es/reference/catalogues/solids/', hash: '' },
	// A table's own id, which the table keeps on its page.
	{
		from: '/reference/catalogues/#catalogue-gases',
		page: '/reference/catalogues/gases/',
		hash: 'catalogue-gases',
	},
	// A table that shares its page with another.
	{
		from: '/reference/catalogues/#catalogue-absorptionAreas',
		page: '/reference/catalogues/absorption-coefficients/',
		hash: 'catalogue-absorptionAreas',
	},
];

for (const moved of CATALOGUE_MOVES) {
	const got = await landing(moved.from);
	expect(`catalogues: ${decodeURIComponent(moved.from)} lands on the catalogue's page`, {
		path: got.path,
		hash: got.hash,
	}, { path: `${BASE_PATH}${moved.page}`, hash: moved.hash });
}

for (const path of ['/reference/catalogues/', '/es/reference/catalogues/']) {
	// A section of the overview itself stays on the overview.
	const section = await (async () => {
		const page = await open(path);
		const id = await page.evaluate(() => [...document.querySelectorAll('.sl-markdown-content h2[id]')].at(-1)?.id);
		await page.close();
		return id;
	})();
	expect(`catalogues: ${path}#${section} stays on the overview`, await landing(`${path}#${section}`), {
		path: `${BASE_PATH}${path}`,
		hash: section,
		target: true,
	});
}

await browser.close();
console.log(`\n${failures()} failing check(s).`);
process.exit(failures() ? 1 : 0);
