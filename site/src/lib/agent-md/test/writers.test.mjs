// Each writer on a fixture small enough to read, in each language and
// flavour it writes, through the same registry the pages use.
//
// Usage (from site/, after `pnpm install`): pnpm run test:agent-md
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { after, before, describe, test } from 'node:test';

import { bareAddressProblems } from '../../../../scripts/check-markdown-twins.mjs';
import { conformanceMarkdown, reportParts } from '../../../components/Conformance.md.mjs';
import { KEY } from '../../conformance-key.mjs';
import { entryHeadings } from '../../../components/ErrataFamily.md.mjs';
import { termItem } from '../../../components/Glossary.md.mjs';
import { datasetLicenceMarkdown } from '../../../data/dataset-licence.mjs';
import { glossary } from '../../../data/glossary.mjs';
import { en } from '../../../data/home-en.ts';
import { es } from '../../../data/home-es.ts';
import { reports, reportsByAreaEs } from '../../../data/reports.mjs';
import { catalogueSlugs, conformanceTopicIds } from '../../../data/topics.mjs';
import { catalogues } from '../../../generated/catalogues.mjs';
import { loadRegistry } from '../registry.mjs';
import { CONTENT_DIR, REPO_DIR, renderFile } from '../render.mjs';
import { render } from './helpers.mjs';
import { setClipHashesForTests } from '../../media.mjs';
import { basePath as SITE_BASE, siteUrl as SITE_ORIGIN } from '../../../data/site.mjs';

/** The site's address and base path as a regular expression matches them literally. */
const escapeRe = (text) => text.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&');
const SITE_RE = escapeRe(`${SITE_ORIGIN}${SITE_BASE}`);


const FIGURES = 'https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images';
const SITE = `${SITE_ORIGIN}${SITE_BASE}`;

/** The hashes the clips of these pages are served under: made up, as the names are. */
const TEST_CLIPS = { 'anim_decay.webm': '0123abcd0123abcd', 'anim_decay_es.webm': '4567ef014567ef01', 'n.webm': '89abcdef89abcdef', 'n_es.webm': 'fedcba98fedcba98' };
before(() => setClipHashesForTests(TEST_CLIPS));
after(() => setClipHashesForTests());

/** @type {Map<string, import('../types.mjs').ComponentMarkdown>} */
let registry;
before(async () => {
  registry = await loadRegistry();
});

/** Renders with the site's writers. */
const write = (source, options = {}) => render(source, { registry, ...options });

describe('Scope and ScopeClaim', () => {
  const panel = [
    '<Scope>',
    '<ScopeClaim status="covered" label="Covered">',
    'IEC 61260-1:2014 band edges, `nominal_frequencies` and $f_m$.',
    '</ScopeClaim>',
    '',
    '<ScopeClaim status="not-covered">',
    `The gallery is [another page](${SITE_BASE}/signals/filters/filter-gallery/).`,
    '',
    'A second paragraph:',
    '',
    '- with a list',
    '</ScopeClaim>',
    '</Scope>',
    '',
  ].join('\n');

  test('each claim is a list item led by its legend, the state named where the page omits it', () => {
    const { markdown, issues } = write(panel);
    assert.equal(
      markdown,
      [
        '- **Covered.** IEC 61260-1:2014 band edges, `nominal_frequencies` and $f_m$.',
        '',
        `- **Not covered.** The gallery is [another page](${SITE}/signals/filters/filter-gallery/).`,
        '',
        '  A second paragraph:',
        '',
        '  - with a list',
        '',
      ].join('\n'),
    );
    assert.deepEqual(issues, []);
  });

  test('the state is named in the page language', () => {
    const { markdown } = write('<Scope>\n<ScopeClaim status="not-covered">\nNada.\n</ScopeClaim>\n</Scope>\n', { lang: 'es' });
    assert.equal(markdown, '- **No cubierto.** Nada.\n');
  });

  test('a status outside the two is reported', () => {
    const { issues } = write('<ScopeClaim status="partial">\nx\n</ScopeClaim>\n');
    assert.equal(issues[0].kind, 'writer');
    assert.match(issues[0].message, /status="covered" or status="not-covered"/);
  });
});

describe('SeeAlso', () => {
  test('is its authored heading and links', () => {
    const { markdown, issues } = write(`<SeeAlso>\n\n## See also\n\n- [A guide](${SITE_BASE}/a/): why.\n\n</SeeAlso>\n`);
    assert.equal(markdown, `## See also\n\n- [A guide](${SITE}/a/): why.\n`);
    assert.deepEqual(issues, []);
    const spanish = write(`<SeeAlso>\n\n## Véase también\n\n- [Una guía](${SITE_BASE}/es/a/).\n\n</SeeAlso>\n`, { lang: 'es' });
    assert.deepEqual(spanish.issues, []);
  });

  test('a panel headed otherwise is reported at its heading, the landmark it names being left without one', () => {
    // Three Spanish guides headed theirs "Ver también": the page looked the
    // same, and the landmark pointed at an id no element carried.
    const { markdown, issues } = write(`<SeeAlso>\n\n## Ver también\n\n- [Una guía](${SITE_BASE}/es/a/).\n\n</SeeAlso>\n`, { lang: 'es' });
    assert.ok(markdown.startsWith('## Ver también\n'), 'the panel is still written whole');
    assert.equal(issues.length, 1);
    assert.equal(issues[0].kind, 'writer');
    assert.equal(issues[0].line, 3);
    assert.match(issues[0].message, /opens with "## Ver también", not "## Véase también": SeeAlso\.astro names its landmark/u);
    assert.match(write('<SeeAlso>\n\n## See also\n\n- x\n\n</SeeAlso>\n', { lang: 'es' }).issues[0].message, /"## See also", not "## Véase también"/u);
    assert.match(write('<SeeAlso>\n\n### See also\n\n- x\n\n</SeeAlso>\n').issues[0].message, /"### See also", not "## See also"/u);
    assert.match(write(`<SeeAlso>\n\n- [A guide](${SITE_BASE}/a/).\n\n</SeeAlso>\n`).issues[0].message, /opens with no heading, not "## See also"/u);
  });
});

describe('ThemeImage', () => {
  const figure = `<ThemeImage src="${FIGURES}/levels.svg" alt="Band levels | in [dB]" width="80%" loading="eager" />\n`;

  test('the copy shows the figure this site serves, in the page language', () => {
    assert.equal(write(figure).markdown, String.raw`![Band levels \| in \[dB\]](${SITE}/media/levels.svg)` + '\n');
    assert.equal(write(figure, { lang: 'es' }).markdown, String.raw`![Band levels \| in \[dB\]](${SITE}/media/levels_es.svg)` + '\n');
  });

  test('the GitHub edition draws the picture GitHub renders, both palettes and the width', () => {
    assert.equal(
      write(figure, { flavour: 'github', lang: 'es' }).markdown,
      `<picture><source media="(prefers-color-scheme: dark)" srcset="${FIGURES}/levels_es_dark.svg">` +
        `<img src="${FIGURES}/levels_es.svg" alt="Band levels | in [dB]" width="80%"></picture>\n`,
    );
  });

  test('inside a table cell the figure stays on one line', () => {
    const source = `| a | b |\n| --- | --- |\n| x | <ThemeImage src="${FIGURES}/f.svg" alt="f" /> |\n`;
    assert.equal(write(source).markdown, `| a | b |\n| --- | --- |\n| x | ![f](${SITE}/media/f.svg) |\n`);
  });

  test('a figure without alt is reported', () => {
    assert.equal(write(`<ThemeImage src="${FIGURES}/f.svg" alt="" />\n`).issues[0].kind, 'writer');
  });
});

describe('Video', () => {
  const clip =
    '<Video name="anim_decay" title="A decay" description="The level falls." width={1600} height={900} displayWidth="88%" caption="Caption line." id="decay" />\n';

  test('the copy links the clip this site serves, by the name its bytes give, then the caption', () => {
    assert.equal(write(clip).markdown, `**Video:** [A decay](${SITE}/media/anim_decay.0123abcd0123abcd.webm): The level falls.\n\nCaption line.\n`);
    assert.equal(write(clip, { lang: 'es' }).markdown, `**Vídeo:** [A decay](${SITE}/media/anim_decay_es.4567ef014567ef01.webm): The level falls.\n\nCaption line.\n`);
  });

  test('a clip the committed record does not name is an issue of the page, not a link to nothing', () => {
    const { markdown, issues } = write(clip.replace('anim_decay', 'anim_never_rendered'));
    assert.doesNotMatch(markdown, /\/media\//);
    assert.match(issues[0].message, /anim_never_rendered\.webm is not in src\/data\/clip-names\.json/);
  });

  test('the GitHub edition links the clip at the commit assets.lock pins', () => {
    const lock = readFileSync(join(REPO_DIR, 'assets.lock'), 'utf8').trim();
    assert.match(lock, /^[0-9a-f]{40}$/u);
    assert.equal(
      write(clip, { flavour: 'github' }).markdown,
      `**Video:** [A decay](https://raw.githubusercontent.com/jmrplens/phonometry-assets/${lock}/images/anim_decay.webm): The level falls.\n\nCaption line.\n`,
    );
  });
});

describe('ReportPreview', () => {
  const fiche = '<ReportPreview name="iso717_airborne_example" title="Airborne report (PDF)" description="One page." caption="Rw (C; Ctr)." />\n';

  test('the copy links the PDF this site serves with what it shows', () => {
    assert.equal(
      write(fiche, { lang: 'es' }).markdown,
      `**Informe:** [Airborne report (PDF)](${SITE}/media/iso717_airborne_example.pdf): One page.\n\nRw (C; Ctr).\n`,
    );
  });

  test('the GitHub edition shows the preview linked to the PDF', () => {
    const raw = 'https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iso717_airborne_example';
    assert.equal(
      write(fiche, { flavour: 'github' }).markdown,
      `[![Airborne report (PDF): One page.](${raw}.webp)](${raw}.pdf)\n\nRw (C; Ctr).\n`,
    );
  });
});

test('the pickers and the routers write nothing, on purpose', () => {
  const { markdown, issues } = write('Before.\n\n<CatalogueFinder lang="en" />\n\n<CatalogueRouter lang="en" />\n\n<ErrataRouter />\n\nAfter.\n');
  assert.equal(markdown, 'Before.\n\nAfter.\n');
  assert.deepEqual(issues, []);
});

describe('Conformance', () => {
  const fixture = [
    '<!--',
    '  AUTO-GENERATED FILE - DO NOT EDIT BY HAND.',
    '-->',
    '',
    '## Numerical conformance report',
    '',
    '<sub><b>&#916;</b> is the difference; &ge; 0 &amp; more.</sub>',
    '',
    '<details>',
    '<summary><b>Levels</b>: IEC 61672-1 &amp; ISO 1996</summary>',
    '',
    '| Standard | Status |',
    '|:---|:---|',
    '| IEC 61672-1 Table 3 | ![Pass][cv-pass] Pass |',
    '',
    '</details>',
    '',
    '[cv-pass]: https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/badges/verdict-pass.svg',
    '',
  ].join('\n');

  test('each collapsible section becomes a section, the marks go and the verdict stays', () => {
    const reported = [];
    assert.equal(
      conformanceMarkdown(fixture, (message) => reported.push(message)),
      [
        '## Numerical conformance report',
        '',
        '**Δ** is the difference; ≥ 0 & more.',
        '',
        '## Levels: IEC 61672-1 & ISO 1996',
        '',
        '| Standard | Status |',
        '|:---|:---|',
        '| IEC 61672-1 Table 3 | Pass |',
      ].join('\n'),
    );
    assert.deepEqual(reported, []);
  });

  test('a tag the generator did not write before is reported', () => {
    const reported = [];
    conformanceMarkdown('<table><tr><td>x</td></tr></table>\n\n`<code in a span>`\n', (message) => reported.push(message));
    assert.deepEqual(reported, [
      'docs/CONFORMANCE.md carries <table>, which Conformance.md.mjs has no rule for',
      'docs/CONFORMANCE.md carries <tr>, which Conformance.md.mjs has no rule for',
      'docs/CONFORMANCE.md carries <td>, which Conformance.md.mjs has no rule for',
    ]);
  });

  test('a link the report writes relative to docs/ is written as its whole address on GitHub', () => {
    const reported = [];
    const text = [
      '> The data is [`docs/conformance.json`](conformance.json), read with [the guide](../README.md),',
      `> as [the site](${SITE_ORIGIN}${SITE_BASE}/) prints it and [below](#levels); \`[x](conformance.json)\` is code.`,
      '',
      '[data]: conformance.json',
      '[^1]: a note, conformance.json',
      '',
    ].join('\n');
    const written = conformanceMarkdown(text, (message) => reported.push(message));
    assert.equal(
      written,
      [
        '> The data is [`docs/conformance.json`](https://github.com/jmrplens/phonometry/blob/main/docs/conformance.json), read with [the guide](https://github.com/jmrplens/phonometry/blob/main/README.md),',
        `> as [the site](${SITE_ORIGIN}${SITE_BASE}/) prints it and [below](#levels); \`[x](conformance.json)\` is code.`,
        '',
        '[data]: https://github.com/jmrplens/phonometry/blob/main/docs/conformance.json',
        '[^1]: a note, conformance.json',
      ].join('\n'),
    );
    assert.deepEqual(reported, []);
    conformanceMarkdown('[out](../../elsewhere.md)\n', (message) => reported.push(message));
    assert.deepEqual(reported, ['docs/CONFORMANCE.md links ../../elsewhere.md, which resolves outside the repository']);
  });

  test('a section the generator opens for a failing check is cut and written as a closed one is', () => {
    const text = readFileSync(join(REPO_DIR, 'docs', 'CONFORMANCE.md'), 'utf8');
    const closed = reportParts(text);
    // The showcase and the first two domains, opened as render.py opens a section with a failing row.
    let opened = 0;
    const failing = text.replaceAll(/^<details>$/gmu, (tag) => (opened++ < 3 ? '<details open>' : tag));
    assert.equal(opened > 3, true);
    const parts = reportParts(failing);
    assert.deepEqual([...parts.domains.keys()], [...closed.domains.keys()]);
    assert.equal(parts.panels, closed.panels);
    const [first] = parts.domains.values();
    assert.match(first, /^<details open>\n/u);
    assert.equal(conformanceMarkdown(first), conformanceMarkdown(closed.domains.values().next().value));
  });

  test('the topic pages together hold every domain section of the real report once, with no HTML left', () => {
    const text = readFileSync(join(REPO_DIR, 'docs', 'CONFORMANCE.md'), 'utf8');
    const domains = text.match(/^<details(?: open)?>$/gmu).length - 1;
    let sections = 0;
    for (const topic of conformanceTopicIds) {
      const { markdown, issues } = write(`<Conformance lang="en" topic="${topic}" />\n`);
      assert.deepEqual(issues, [], topic);
      sections += markdown.match(/^## /gmu)?.length ?? 0;
      assert.doesNotMatch(markdown, /<\/?(details|summary|sub|b)\b[^>]*>|\]\[cv-|&#\d+;/u, topic);
    }
    assert.equal(sections, domains);
  });

  test('the index copy carries the opening, every topic linked to its copy, the closest checks and the panels', () => {
    const page = ['summary', 'topics', 'closest', 'panels', 'key'].map((part) => `<Conformance lang="en" part="${part}" />`).join('\n\n');
    const { markdown, issues } = write(`${page}\n`);
    assert.deepEqual(issues, []);
    for (const topic of conformanceTopicIds) {
      assert.match(markdown, new RegExp(String.raw`\]\(${SITE_RE}\/reference\/conformance\/${topic}\/index\.md\)`, 'u'), topic);
    }
    assert.match(markdown, /checks closest to their published limit/u);
    assert.match(markdown, /class per filter architecture/u);
    assert.doesNotMatch(markdown, /<\/?(details|summary|sub|b)\b[^>]*>|\]\[cv-|&#\d+;/u);
    assert.doesNotMatch(markdown, /\]\(conformance\.json\)/u);
  });

  test('a Spanish topic copy points to the English copy of the same topic, by a link whose full stop is no part of its address', () => {
    const { markdown } = write('<Conformance lang="es" topic="buildings" />\n', { lang: 'es' });
    assert.match(markdown, new RegExp(String.raw`en texto plano en la \[copia en Markdown de la página en inglés\]\(${SITE_RE}\/reference\/conformance\/buildings\/index\.md\)\.\n$`, 'u'));
    assert.deepEqual(bareAddressProblems(markdown), []);
  });

  test('the Spanish index lists its topics by their Spanish names, linked to the Spanish copies', () => {
    const { markdown } = write('<Conformance lang="es" part="topics" />\n', { lang: 'es' });
    assert.match(markdown, new RegExp(String.raw`^- \[Salas y edificación\]\(${SITE_RE}\/es\/reference\/conformance\/buildings\/index\.md\)`, 'mu'));
  });

  test('the key names every basis as the rows of the page name it, in both languages', () => {
    const page = readFileSync(join(REPO_DIR, 'site', 'src', 'components', 'Conformance.astro'), 'utf8');
    const maps = [...page.matchAll(/bases: \{([^{}]*)\} as Record<string, string>/gu)].map(([, body]) =>
      Object.fromEntries([...body.matchAll(/^\s*'?([a-z-]+)'?: '([^']*)',$/gmu)].map(([, key, word]) => [key, word])),
    );
    assert.equal(maps.length, 2);
    const [es, en] = maps;
    assert.deepEqual(KEY.en.names, en);
    assert.deepEqual(KEY.es.names, es);
    assert.deepEqual(Object.keys(KEY.en.bases).sort(), Object.keys(en).sort());
    assert.deepEqual(Object.keys(KEY.es.bases).sort(), Object.keys(es).sort());
  });

  test('a topic copy opens with the key the page shows folded above its domains', () => {
    const { markdown } = write('<Conformance lang="en" topic="fluids" />\n');
    assert.match(markdown, /^\*\*How to read a row\*\*\n/u);
    const { markdown: es } = write('<Conformance lang="es" topic="fluids" />\n', { lang: 'es' });
    assert.match(es, /^\*\*Cómo leer una fila\*\*\n/u);
  });

  test('the key of a copy defines the columns of the table under it, in its order, and names a basis as its rows do', () => {
    const { markdown } = write('<Conformance lang="en" topic="signals" />\n');
    const head = markdown.match(/^\| Standard \|.*\|$/mu)[0].split('|').map((cell) => cell.trim()).filter(Boolean);
    const defined = [...markdown.matchAll(/^- \*\*([^*]+)\*\*: /gmu)].map(([, term]) => term);
    assert.deepEqual(defined, head);
    // The page's columns and its bar are no part of a copy, which has neither.
    assert.doesNotMatch(markdown, /Accepted range, computed|Deviation, used|hairline|in bold/u);
    assert.match(markdown, /^- \*closed form, machine rounding\*: /mu);
    assert.match(markdown, /\| closed form, machine rounding \|/u);
    const { markdown: es } = write('<Conformance lang="es" topic="signals" />\n', { lang: 'es' });
    assert.deepEqual([...es.matchAll(/^- \*\*([^*]+)\*\*: /gmu)].map(([, term]) => term), head);
    assert.match(es, /^- \*closed form, machine rounding\*: /mu);
  });

  test('the key writes a value of the English table as the table writes it, and a basis names a column both tables have', () => {
    // The copy's table is the English one in either language, so a word it
    // prints is quoted as it prints it, never left bare in Spanish prose.
    for (const { term, text } of KEY.es.copyColumns) {
      assert.doesNotMatch(text.replaceAll('*exact*', ''), /\bexact\b/u, term);
    }
    // The bases are read under the page's table and under the copy's, which
    // name their columns apart: a column a basis names has to be in both.
    for (const lang of ['en', 'es']) {
      const pieces = (entries) => new Set(entries.flatMap(({ term }) => term.toLowerCase().split(', ')));
      const page = pieces(KEY[lang].columns);
      const copy = pieces(KEY[lang].copyColumns);
      for (const [name, text] of Object.entries(KEY[lang].bases)) {
        for (const [, column] of text.matchAll(/\b(?:under|bajo) ([A-ZÁÉÍÓÚ]\w+)/gu)) {
          assert.ok(page.has(column.toLowerCase()) && copy.has(column.toLowerCase()), `${lang} ${name}: no column ${column} in both tables`);
        }
      }
    }
  });

  test('a tag that names both a part and a topic, or neither, is reported', () => {
    assert.ok(write('<Conformance lang="en" />\n').issues.length > 0);
    assert.ok(write('<Conformance lang="en" part="topics" topic="buildings" />\n').issues.length > 0);
  });
});

describe('ReportIndex', () => {
  test('every fiche, once, under its area', () => {
    const { markdown, issues } = write('<ReportIndex lang="en" />\n');
    assert.deepEqual(issues, []);
    assert.equal(markdown.match(/^- \[/gmu).length, reports.length);
    for (const report of reports) assert.ok(markdown.includes(`/.github/reports/${report.name}.pdf)`), report.name);
    assert.match(markdown, /^## Aircraft noise \(1 fiche\)$/mu);
  });

  test('the Spanish index uses the Spanish areas and guides', () => {
    const { markdown } = write('<ReportIndex lang="es" />\n', { lang: 'es' });
    assert.equal(markdown.match(/^## /gmu).length, Object.keys(reportsByAreaEs).length);
    assert.match(markdown, /^## Ruido de aeronaves \(1 ficha\)$/mu);
    assert.match(markdown, new RegExp(String.raw`Se muestra en \[[^\]]+\]\(${SITE_RE}\/es\/`, 'u'));
  });
});

describe('Home', () => {
  const page = (name) =>
    [
      '---',
      'hero:',
      '  tagline: Acoustic measurement in Python.',
      '  actions:',
      '    - text: Start here',
      `      link: ${SITE_BASE}/start/getting-started/`,
      '---',
      '',
      `<Home content={${name}} />`,
      '',
    ].join('\n');

  test('the landing, block by block, from the content the page passes', () => {
    const { markdown, issues } = write(page('en'), { scope: new Map([['en', en]]) });
    assert.deepEqual(issues, []);
    assert.ok(markdown.startsWith(`Acoustic measurement in Python.\n\n- [Start here](${SITE}/start/getting-started/)\n\n**${en.statsLabel}**`));
    for (const stat of en.stats) assert.ok(markdown.includes(`- **${stat.value}** `), stat.label);
    for (const heading of [en.what.title, en.proof.title, en.coverage.title, en.start.title]) {
      assert.match(markdown, new RegExp(`^## ${heading}$`, 'mu'));
    }
    assert.ok(markdown.includes('```bash\n   pip install "phonometry[full]"\n   ```'));
    assert.ok(markdown.includes('`.plot()`'), 'inline HTML of a data string written as Markdown');
    assert.equal(markdown.match(/^\| \[/gmu).length, en.coverage.areas.length);
    assert.match(markdown, new RegExp(String.raw`For language models: \[llms\.txt\]\(${SITE_RE}\/llms\.txt\)`, 'u'));
    assert.doesNotMatch(markdown, /<[a-z]+[ >]/u);
  });

  test('an area no standard governs says so in its row, in each language, as the landing does', () => {
    for (const [content, lang] of [[en, 'en'], [es, 'es']]) {
      const { markdown } = write(page(lang), { scope: new Map([[lang, content]]), lang });
      const empty = content.coverage.areas.filter((area) => area.standards.length === 0);
      assert.ok(empty.length > 0, `${lang}: an area with no standard`);
      for (const area of empty) {
        const row = markdown.split('\n').find((one) => one.startsWith(`| [${area.name}](`));
        assert.ok(row?.endsWith(`| ${content.coverage.noStandard} |`), `${lang}: ${row}`);
      }
    }
  });

  test('the Spanish landing reads the Spanish content', () => {
    const { markdown, issues } = write(page('es'), { scope: new Map([['es', es]]), lang: 'es' });
    assert.deepEqual(issues, []);
    assert.match(markdown, new RegExp(`^## ${es.what.title}$`, 'mu'));
    assert.match(markdown, /Para modelos de lenguaje: \[llms\.txt\]/u);
  });

  test('without the content the writer says so', () => {
    const { markdown, issues } = write(page('en'));
    assert.equal(markdown, '\n');
    assert.deepEqual(
      issues.map((issue) => issue.kind),
      ['expression', 'writer'],
    );
  });
});

describe('Catalogues', () => {
  test('every row and column of the catalogue, its unit in the heading and the source last', () => {
    const { markdown, issues } = write('<Catalogues catalogue="solids" lang="en" />\n');
    assert.deepEqual(issues, []);
    const rows = markdown.split('\n').filter((one) => one.startsWith('| ') && !one.startsWith('| --- '));
    assert.equal(rows.length, catalogues.solids.rows.length + 1, 'a header and one line per row');
    assert.match(rows[0], /^\| Material \| Density \(kg\/m³\) \| Young's modulus \(GPa\) \|.* \| Source \|$/u);
    const cells = (one) => one.slice(2, -2).split(' | ');
    assert.equal(cells(rows[0]).length, catalogues.solids.columns.length + 2);
    for (const one of rows) assert.equal(cells(one).length, cells(rows[0]).length, one.slice(0, 60));
  });

  test('a cell that is not a plain printed number says what it is, and the legend says what each word means', () => {
    const { markdown } = write('<Catalogues catalogue="solids" lang="en" />\n');
    assert.match(markdown, /^Each value is the number its page prints, unless a word in brackets after it says what else it is:$/mu);
    assert.match(markdown, /^- \*\*derived\*\*: worked out by this library$/mu);
    assert.match(markdown, /\| 400 to 800 \(range\)\[\^solids-\d+\] \|/u);
    // Only the kinds the table holds: the solids carry no converted cell.
    assert.doesNotMatch(markdown, /\*\*converted\*\*/u);
    const damping = write('<Catalogues catalogue="damping" lang="en" />\n').markdown;
    assert.match(damping, /\| -3\.889 \(converted from 25 °F\) \|/u);
    // The Spanish page writes the same number with its decimal comma.
    const dampingEs = write('<Catalogues catalogue="damping" lang="es" />\n').markdown;
    assert.match(dampingEs, /\| -3,889 /u);
    assert.match(damping, /^- \*\*converted\*\*: converted from the page's figure$/mu);
  });

  test('every note is a footnote written once and referenced where the page shows it', () => {
    const { markdown } = write('<Catalogues catalogue="solids" lang="en" />\n');
    const defined = [...markdown.matchAll(/^\[\^(solids-\d+)\]: \S/gmu)].map((match) => match[1]);
    const referenced = new Set([...markdown.matchAll(/\[\^(solids-\d+)\](?!:)/gu)].map((match) => match[1]));
    assert.ok(defined.length > 0);
    assert.equal(new Set(defined).size, defined.length, 'each note once');
    assert.deepEqual([...referenced].sort(), [...defined].sort());
    const notes = new Set(
      catalogues.solids.rows.flatMap((row) => [row.note, ...row.cells.map((one) => one.note)]).filter(Boolean),
    );
    assert.equal(defined.length, notes.size);
  });

  test('the Spanish table reads the Spanish words, a fluid its conditions and what fixes it', () => {
    const { markdown, issues } = write('<Catalogues catalogue="fluids" lang="es" />\n', { lang: 'es' });
    assert.deepEqual(issues, []);
    assert.match(markdown, /^\| Estado \| Condiciones \| Velocidad del sonido \(m\/s\) \|.* \| Qué lo fija \|$/mu);
    // The page groups the digits with a narrow no-break space, and so does the copy.
    assert.match(markdown, /^\| Aire \| 20 °C, 101\u202F325 Pa \| 343 \|/mu);
    const solids = write('<Catalogues catalogue="solids" lang="es" />\n', { lang: 'es' }).markdown;
    assert.match(solids, /\| 400 a 800 \(intervalo\)\[\^solids-\d+\] \|/u);
    assert.match(solids, /^- \*\*calculado\*\*: calculado por esta biblioteca$/mu);
  });

  test('transcribed text cannot turn into markup', () => {
    const { markdown } = write('<Catalogues catalogue="transmissionLoss" lang="en" />\n');
    assert.ok(markdown.includes(String.raw`200 mm CMU\*`));
    assert.doesNotMatch(markdown.replaceAll(String.raw`\*`, ''), /(?<![*\\])\*(?!\*)[^*\n|]+\*/u);
  });

  test('a catalogue the generator does not write is reported', () => {
    const { markdown, issues } = write('<Catalogues catalogue="gasses" lang="en" />\n');
    assert.equal(markdown, '\n');
    assert.match(issues[0].message, /catalogue="gasses" is not a catalogue/u);
  });
});

describe('the licence line of a page of data', () => {
  const LICENCE = '](https://opensource.org/license/MIT)';

  test('says MIT, links the licence the Datasets give, and leaves the works their rights, in both languages', () => {
    for (const data of ['catalogue', 'overview', 'report']) {
      const en = datasetLicenceMarkdown(data, 'en');
      const es = datasetLicenceMarkdown(data, 'es');
      assert.ok(en.includes(`[MIT licence${LICENCE}`) && es.includes(`[licencia MIT${LICENCE}`), data);
      assert.match(en, /keep their own rights\.$/u);
      assert.match(es, /conservan sus propios derechos\.$/u);
    }
  });

  test('every catalogue page, the overview and the report write it once in each language, however many catalogues they hold', async () => {
    const pages = [
      ...catalogueSlugs.map((slug) => [slug, 'catalogue']),
      ['reference/catalogues/index', 'overview'],
      ['reference/conformance', 'report'],
    ];
    let several = 0;
    for (const lang of /** @type {const} */ (['en', 'es'])) {
      for (const [slug, data] of pages) {
        const file = join(CONTENT_DIR, lang === 'es' ? 'es' : '', `${slug}.mdx`);
        const { markdown } = await renderFile(file, { registry, lang });
        const line = datasetLicenceMarkdown(data, lang);
        assert.equal(markdown.split('\n').filter((one) => one === line).length, 1, `${lang} ${slug}`);
        assert.equal(markdown.split(LICENCE).length - 1, 1, `${lang} ${slug}: one link to the licence`);
        if ((readFileSync(file, 'utf8').match(/^<Catalogues /gmu) ?? []).length > 1) several += 1;
      }
    }
    assert.ok(several > 0, 'a page of two catalogues is among them');
  });

  test('a page of two catalogues says it above the first', () => {
    const { markdown, issues } = write('<Catalogues catalogue="gases" lang="en" />\n\nBetween.\n\n<Catalogues catalogue="fluids" lang="en" />\n');
    assert.deepEqual(issues, []);
    assert.ok(markdown.startsWith(`${datasetLicenceMarkdown('catalogue', 'en')}\n\n`));
    assert.ok(!markdown.split('Between.')[1].includes(LICENCE));
  });
});

describe('CatalogueIndex', () => {
  test('every catalogue page, in the sidebar order, with its row count and description', () => {
    const { markdown, issues } = write('<CatalogueIndex lang="en" />\n');
    assert.deepEqual(issues, []);
    const items = markdown.trim().split('\n').filter((one) => one.startsWith('- '));
    assert.equal(items.length, catalogueSlugs.length);
    assert.match(items[0], new RegExp(String.raw`^- \[Solids\]\(${SITE_RE}\/reference\/catalogues\/solids\/\) \(\d+ rows\): \S`, 'u'));
    assert.ok(items[0].includes(`(${catalogues.solids.rows.length} rows)`));
  });

  test('the Spanish list links the Spanish pages and counts in filas', () => {
    const { markdown } = write('<CatalogueIndex lang="es" />\n', { lang: 'es' });
    assert.match(markdown, new RegExp(String.raw`^- \[Sólidos\]\(${SITE_RE}\/es\/reference\/catalogues\/solids\/\) \(\d+ filas\): \S`, 'mu'));
  });
});

describe('Glossary', () => {
  const terms = glossary.flatMap((group) => group.terms);

  test('every group under its heading and every term once, with its guide linked by title', () => {
    const { markdown, issues } = write('<Glossary lang="en" />\n');
    assert.deepEqual(issues, []);
    assert.equal(markdown.match(/^## /gmu).length, glossary.length);
    assert.equal(markdown.match(/^- \*\*/gmu).length, terms.length);
    assert.match(markdown, new RegExp(String.raw`^- \*\*\$L_p\$\*\*: Sound pressure level: .* Unit: dB re 20 µPa\. Defined in: IEC 61672-1:2013\. Guide: \[[^\]]+\]\(${SITE_RE}\/signals\/metrology\/calibration\/\)\.$`, 'mu'));
  });

  test('the TeX of a definition reaches the copy as written, bars included', () => {
    const { markdown } = write('<Glossary lang="en" />\n');
    assert.ok(markdown.includes('$|G_{xy}|^2/(G_{xx}G_{yy})$'));
    assert.doesNotMatch(markdown, /\\\|/u);
  });

  test('the Spanish glossary uses the Spanish words and guides', () => {
    const { markdown } = write('<Glossary lang="es" />\n', { lang: 'es' });
    assert.match(markdown, new RegExp(String.raw`Unidad: dB re 20 µPa\. Definida en: IEC 61672-1:2013\. Guía: \[[^\]]+\]\(${SITE_RE}\/es\/`, 'u'));
  });

  test('a term is written with what its card shows, never with a field kept for the structured data alone', () => {
    // A term that also carries the name and aliases its structured data reads,
    // which the card on the page does not show.
    const term = {
      id: 'pml',
      symbol: 'PML',
      qualifier: { en: 'absorbing boundary', es: 'contorno absorbente' },
      quantity: { en: 'Perfectly matched layer', es: 'Capa perfectamente adaptada' },
      alias: { en: 'Absorbing layer', es: 'Capa absorbente' },
      unit: { en: 'dimensionless', es: 'adimensional' },
      standard: 'no governing standard',
      clause: { en: 'section 3', es: 'apartado 3' },
      definition: { en: 'A layer that absorbs outgoing waves', es: 'Una capa que absorbe las ondas salientes' },
    };
    const guide = { title: 'FDTD [solver]', url: `${SITE}/simulation/fdtd/` };
    assert.equal(
      termItem(term, 'en', guide),
      `- **PML** (absorbing boundary): A layer that absorbs outgoing waves. Unit: dimensionless. Defined in: no governing standard, section 3. Guide: [FDTD \\[solver\\]](${SITE}/simulation/fdtd/).`,
    );
    for (const lang of /** @type {const} */ (['en', 'es'])) {
      const item = termItem(term, lang);
      assert.doesNotMatch(item, /Perfectly matched|perfectamente adaptada|Absorbing layer|Capa absorbente/u, item);
    }
  });
});

describe('ErrataFamily', () => {
  test('the family linked to its page with every entry heading as the family page writes it', () => {
    const { markdown, issues } = write('<ErrataFamily slug="iso-8041" name="ISO 8041" />\n');
    assert.deepEqual(issues, []);
    const page = readFileSync(join(CONTENT_DIR, 'reference', 'errata', 'iso-8041.md'), 'utf8');
    const headings = [...page.matchAll(/^## (.+)$/gmu)].map((match) => match[1]);
    assert.ok(markdown.startsWith(`### [ISO 8041](${SITE_ORIGIN}${SITE_BASE}/reference/errata/iso-8041/) (${headings.length} entries)\n\n`));
    for (const heading of headings) assert.ok(markdown.includes(`\n- ${heading}`), heading);
    assert.ok(markdown.includes('for `Wf`'), 'code in a heading stays code');
  });

  test('every heading of every family page, in both languages, reaches the index as the page writes it', () => {
    // Fourteen family pages group a heading's digits with a narrow no-break
    // space, which the index once wrote as a plain one.
    let families = 0;
    for (const [lang, dir] of [
      ['en', join(CONTENT_DIR, 'reference', 'errata')],
      ['es', join(CONTENT_DIR, 'es', 'reference', 'errata')],
    ]) {
      for (const file of readdirSync(dir).filter((name) => name.endsWith('.md'))) {
        const page = readFileSync(join(dir, file), 'utf8');
        const headings = [...page.matchAll(/^## (.+)$/gmu)].map((match) => match[1]);
        assert.deepEqual(entryHeadings(page), headings, `${lang} ${file}`);
        families += 1;
      }
    }
    assert.ok(families > 100, `expected the family pages, read ${families}`);
  });

  test('the Spanish index lists the Spanish family page', () => {
    const { markdown } = write('<ErrataFamily slug="iso-717" name="ISO 717" />\n', { lang: 'es' });
    assert.match(markdown, new RegExp(String.raw`^### \[ISO 717\]\(${SITE_RE}\/es\/reference\/errata\/iso-717\/\) \(\d+ entradas?\)$`, 'mu'));
  });

  test('a family without a page is reported', () => {
    const { markdown, issues } = write('<ErrataFamily slug="iso-0" name="ISO 0" />\n');
    assert.equal(markdown, '\n');
    assert.match(issues[0].message, /lists "iso-0", but there is no page reference\/errata\/iso-0\.md/u);
  });
});
