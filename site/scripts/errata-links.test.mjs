/**
 * The join of the errata registry to the pages that use the documents it
 * corrects (src/lib/errata-links.mjs), on pages made here and on the site's
 * own content.
 *
 * The lines drawn from it say nothing when the join finds nothing, so a join
 * that stopped finding its documents would empty them all with the build
 * still green: the last tests read the real tree.
 */
import assert from 'node:assert/strict';
import { describe, test } from 'node:test';

import { readEntries } from '../src/lib/agent-md/content.mjs';
import { workFragment, errataLinks } from '../src/lib/errata-links.mjs';

/**
 * The guides that link the index of the registry because they speak of the
 * registry as a whole, each with what it says of it. A guide that speaks of
 * one document's defect links that document's page instead.
 */
const SPEAK_OF_THE_REGISTRY = new Map([
  ['materials/absorbers/porous-absorbers', 'the misprints of all the sources the page draws on are in the registry'],
  ['signals/metrology/compliance-verification', 'the report links every row that checks a corrected value to the registry'],
]);

/**
 * The pages that link the registry's source file on GitHub, each with why. Any
 * other page that speaks of a defect leads to its page on the site, in the
 * reader's language.
 */
const NAME_THE_SOURCE_FILE = new Map([
  ['start/about', 'it says where the registry is kept'],
  ['reference/errata', 'the index says which file its entries are generated from, and that a Spanish edition exists'],
]);

/** A link to the registry's source file, in either language. */
const SOURCE_FILE_LINK = /\]\(https:\/\/github\.com\/jmrplens\/phonometry\/blob\/[^/)]+\/docs\/ERRATA(?:\.es)?\.md[^)]*\)/;

/** A standard as a page's frontmatter cites it. */
const standard = (designation, more = {}) => ({
  type: 'standard',
  title: designation,
  designation,
  organization: 'ISO',
  publisher: 'ISO',
  year: Number(designation.slice(-4)),
  ...more,
});
const A1 = standard('ISO 717-1:2020');
const A1_OLD = standard('ISO 717-1:2013');
const A2 = standard('ISO 717-2:2020');
const B = standard('ISO 3744:2010');

const REGISTRY = [
  { id: 'reference/errata/iso-717', title: 'Errata in ISO 717', corrects: [workFragment(A1), workFragment(A2)] },
  { id: 'reference/errata/iso-3744', title: 'Errata in ISO 3744', corrects: [workFragment(B)] },
  { id: 'reference/errata/not-errata', title: 'Not errata' },
];
const join = (pages, lang) => errataLinks({ pages: [...REGISTRY, ...pages], lang });

describe('the line of a page that implements a document with recorded errata', () => {
  test("names each of them in the page's order, with the page of the registry that corrects it", () => {
    assert.deepEqual(join([]).errataOf([B, standard('ISO 9999:2000'), A2]), {
      works: [
        { name: 'ISO 3744:2010', id: 'reference/errata/iso-3744' },
        { name: 'ISO 717-2:2020', id: 'reference/errata/iso-717' },
      ],
    });
  });

  test('is none for another edition, for a document the page only cites, and for a page that cites nothing', () => {
    const { errataOf } = join([]);
    assert.equal(errataOf([A1_OLD]), undefined);
    assert.equal(errataOf([{ ...A1, implemented: false }]), undefined);
    assert.equal(errataOf([]), undefined);
    assert.equal(errataOf(undefined), undefined);
  });

  test('gives one link to two works that one name and one errata page stand for', () => {
    const paper = (doi) => ({ type: 'article', title: doi, authors: ['Jiménez, N.', 'Cox, T. J.', 'Romero-García, V.'], year: 2017, doi });
    const [one, two] = [paper('10.1/a'), paper('10.1/b')];
    const pages = [{ id: 'reference/errata/jimenez', title: 'Errata', corrects: [workFragment(one), workFragment(two)] }];
    assert.equal(join(pages).errataOf([one, two])?.works.length, 1);
  });
});

describe('the line of an errata page', () => {
  const GUIDES = [
    { id: 'reference/theory/rooms', title: 'Theory', references: [A1] },
    { id: 'signals/levels', title: 'Levels', references: [A2, A1] },
    { id: 'buildings/ratings', title: 'Ratings', references: [A1] },
    { id: 'buildings/old', title: 'Old', references: [A1_OLD] },
    { id: 'buildings/cited', title: 'Cited', references: [{ ...A1, implemented: false }] },
  ];

  test('names the pages that implement a document it corrects, once each, the reference section last', () => {
    assert.deepEqual(join(GUIDES).usesOf(REGISTRY[0].corrects), {
      works: ['ISO 717-1:2020', 'ISO 717-2:2020'],
      pages: [
        { id: 'buildings/ratings', title: 'Ratings' },
        { id: 'signals/levels', title: 'Levels' },
        { id: 'reference/theory/rooms', title: 'Theory' },
      ],
    });
  });

  test('names only the documents a page uses, and is none when no page uses one', () => {
    const { usesOf } = join([GUIDES[0]]);
    assert.deepEqual(usesOf(REGISTRY[0].corrects)?.works, ['ISO 717-1:2020']);
    assert.equal(usesOf(REGISTRY[1].corrects), undefined);
    assert.equal(usesOf(undefined), undefined);
  });
});

describe('a defect another document prints too', () => {
  // ISO 3744 files the entry; ISO 3747 has a page of its own, ISO 3741 none.
  const I3741 = standard('ISO 3741:2010');
  const I3747 = standard('ISO 3747:2010');
  const SHARED = [
    { id: 'reference/errata/iso-3744', title: 'Errata in ISO 3744', corrects: [workFragment(B)], correctsAlso: [workFragment(I3741), workFragment(I3747)] },
    { id: 'reference/errata/iso-3747', title: 'Errata in ISO 3747', corrects: [workFragment(I3747)] },
  ];
  const GUIDES = [
    { id: 'devices/reverberation', title: 'Reverberation', references: [I3741] },
    { id: 'devices/in-situ', title: 'In situ', references: [I3747] },
  ];
  const shared = errataLinks({ pages: [...SHARED, ...GUIDES] });

  test("leads a document with no page of its own to the entry's page", () => {
    assert.deepEqual(shared.errataOf([I3741]), { works: [{ name: 'ISO 3741:2010', id: 'reference/errata/iso-3744' }] });
  });

  test('leads a document with a page of its own there, once, and the entry\'s page does not name its guides', () => {
    assert.deepEqual(shared.errataOf([I3747, I3741]), {
      works: [
        { name: 'ISO 3747:2010', id: 'reference/errata/iso-3747' },
        { name: 'ISO 3741:2010', id: 'reference/errata/iso-3744' },
      ],
    });
    assert.deepEqual(shared.usesOf(SHARED[0].corrects, SHARED[0].correctsAlso), {
      works: ['ISO 3741:2010'],
      pages: [{ id: 'devices/reverberation', title: 'Reverberation' }],
    });
    assert.deepEqual(shared.usesOf(SHARED[1].corrects)?.pages, [{ id: 'devices/in-situ', title: 'In situ' }]);
  });

  test('stops the build when two pages correct one document also and none as its own', () => {
    const other = { id: 'reference/errata/iso-3743', title: 'Errata in ISO 3743', correctsAlso: [workFragment(I3741)] };
    assert.throws(() => errataLinks({ pages: [...SHARED, other] }), /iso-3744 and reference\/errata\/iso-3743 both correct std-iso-3741-2010 also/);
  });
});

test('two errata pages that correct one document stop the build, as does a page with no title to be named by', () => {
  assert.throws(
    () => join([{ id: 'reference/errata/other', title: 'Other', corrects: [workFragment(B)] }]),
    /reference\/errata\/iso-3744 and reference\/errata\/other both correct std-iso-3744-2010/,
  );
  assert.throws(() => join([{ id: 'a', references: [B] }]), /a implements std-iso-3744-2010 and has no title/);
});

describe('on the content of the site', () => {
  const entries = readEntries();
  const pagesOf = (lang) =>
    entries
      .filter(({ id }) => (id === 'es' || id.startsWith('es/')) === (lang === 'es'))
      .map(({ id, data }) => ({ id, title: data.title, references: data.references, corrects: data.corrects, correctsAlso: data.correctsAlso }));
  const pages = { en: pagesOf('en'), es: pagesOf('es') };
  const joins = { en: errataLinks({ pages: pages.en, lang: 'en' }), es: errataLinks({ pages: pages.es, lang: 'es' }) };

  /** What the pages of one language link, by route without the language. */
  const linksOf = (lang) => {
    const bare = (id) => id.replace(/^es\//, '');
    const out = new Map();
    for (const { id, references, corrects, correctsAlso } of pages[lang]) {
      const links = [...(joins[lang].errataOf(references)?.works ?? []), ...(joins[lang].usesOf(corrects, correctsAlso)?.pages ?? [])].map((link) => bare(link.id));
      if (links.length > 0) out.set(bare(id), links);
    }
    return out;
  };

  test('both languages link the same pages in the same order', () => {
    assert.deepEqual([...linksOf('es')].sort(), [...linksOf('en')].sort());
  });

  test('the two directions agree: a page links an errata page exactly when the errata page links it', () => {
    for (const lang of ['en', 'es']) {
      const forward = new Set();
      const backward = new Set();
      for (const { id, references, corrects, correctsAlso } of pages[lang]) {
        for (const work of joins[lang].errataOf(references)?.works ?? []) forward.add(`${id} ${work.id}`);
        for (const page of joins[lang].usesOf(corrects, correctsAlso)?.pages ?? []) backward.add(`${page.id} ${id}`);
      }
      assert.ok(forward.size > 0, `${lang}: the join finds something`);
      assert.deepEqual([...backward].sort(), [...forward].sort());
    }
  });

  test('every errata page but one leads back to a page, and the one is named here', () => {
    // Its defect is of the Spanish translation, UNE-EN 61043:1999, which
    // dropped a clause of the text the pages implement, IEC 61043:1993, so no
    // page shares it. A page added to the registry whose document no page
    // implements lands here too: either a guide cites another edition than the
    // registry corrects, or nothing implements it, and then it is named here
    // with its reason.
    const alone = pages.en.filter(({ corrects, correctsAlso }) => corrects && !joins.en.usesOf(corrects, correctsAlso)).map(({ id }) => id);
    assert.deepEqual(alone, ['reference/errata/en-61043']);
  });

  test('a guide that speaks of a defect links the page of its document, and the index only where it means the registry', () => {
    const linking = entries
      .filter(({ id }) => !/^(?:es\/)?(?:reference|start)(?:\/|$)/.test(id))
      .filter(({ body }) => /\]\((?:\/es)?\/reference\/errata\/\)/.test(body))
      .map(({ id }) => id);
    assert.deepEqual(linking.sort(), [...SPEAK_OF_THE_REGISTRY.keys()].flatMap((id) => [`es/${id}`, id]).sort());
  });

  test("no page but those named here sends a reader to the registry's source file on GitHub", () => {
    const linking = entries.filter(({ body }) => SOURCE_FILE_LINK.test(body)).map(({ id }) => id);
    assert.deepEqual(linking.sort(), [...NAME_THE_SOURCE_FILE.keys()].flatMap((id) => [`es/${id}`, id]).sort());
  });

  test("no guide names the registry's source file, in its text or in a note of its references", () => {
    // The pages of the reference section are left out: the API reference is
    // written from the docstrings, which name the file for a reader of the code.
    const naming = entries
      .filter(({ id }) => !/^(?:es\/)?(?:reference|start)(?:\/|$)/.test(id))
      .filter(({ body, data }) => /docs\/ERRATA(?:\.es)?\.md/.test(body + JSON.stringify(data)))
      .map(({ id }) => id);
    assert.deepEqual(naming, []);
  });

  test('a guide to a document that prints the defect of an entry filed under another is led to it', () => {
    // ISO 3746:2010 prints Equation (21) of ISO 3744:2010, and ANSI S1.11-2004
    // the summation difference of EN 61260:1995; neither has a page of its own
    // (SHARED_PRINT in scripts/generate_site_reports.py). ISO 3741:2010 prints
    // the same equation but has a page of its own, for a defect of its own, and
    // that page names the entry of ISO 3744 it shares.
    const led = [
      ['devices/emission/sound-power-reverberation', 'ISO 3741:2010', 'reference/errata/iso-3741'],
      ['devices/emission/sound-power-pressure', 'ISO 3746:2010', 'reference/errata/iso-3744'],
      ['devices/emission/sound-power-turbines', 'ISO 3746:2010', 'reference/errata/iso-3744'],
      ['signals/filters/filter-compliance', 'ANSI S1.11-2004', 'reference/errata/iec-61260'],
    ];
    for (const lang of ['en', 'es']) {
      const prefix = lang === 'es' ? 'es/' : '';
      for (const [guide, name, errata] of led) {
        const { references } = pages[lang].find(({ id }) => id === `${prefix}${guide}`);
        assert.ok(
          joins[lang].errataOf(references)?.works.some((work) => work.name === name && work.id === `${prefix}${errata}`),
          `${lang} ${guide}: ${name}`,
        );
      }
    }
  });

  test('no name of a line holds a comma, which is what separates the names', () => {
    for (const lang of ['en', 'es']) {
      for (const { id, references, corrects, correctsAlso } of pages[lang]) {
        const names = [...(joins[lang].errataOf(references)?.works.map((work) => work.name) ?? []), ...(joins[lang].usesOf(corrects, correctsAlso)?.works ?? [])];
        for (const name of names) assert.doesNotMatch(name, /[,;]/, id);
      }
    }
  });
});
