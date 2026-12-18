import { defineCollection } from 'astro:content';
import { z } from 'astro/zod';
import { docsLoader, i18nLoader } from '@astrojs/starlight/loaders';
import { docsSchema, i18nSchema } from '@astrojs/starlight/schema';
import { topicSchema } from 'starlight-sidebar-topics/schema';

import { refuseUnclassifiedKeys } from './lib/frontmatter-keys.mjs';

// Typed bibliography declared in each page's frontmatter and rendered as a
// single APA-7 "References" section by src/components/References.astro (wired
// through the MarkdownContent override). Every entry type shares the base
// fields; the discriminated union adds the type-specific ones. `doi` is the
// bare identifier (e.g. `10.1121/1.1915637`), never a URL: the component
// builds the https://doi.org/ link from it.
const referenceBase = {
  /** Work title, sentence case. Rendered in italics except for articles. */
  title: z.string().min(1),
  /** Publication year. A string admits "n.d." and ranges such as "2016-2017". */
  year: z.union([z.number().int(), z.string().min(1)]).optional(),
  /** Canonical landing page (publisher catalogue, store record, project page). */
  url: z.url().optional(),
  /** Bare DOI, e.g. "10.1201/9781315372150". */
  doi: z
    .string()
    .regex(/^10\.\S+$/, 'doi must be the bare identifier, e.g. "10.1121/1.1915637"')
    .optional(),
  /** One or two sentences tying the work to this page (what it anchors here). */
  note: z.string().optional(),
  /**
   * Marks a load-bearing entry: the standard the page actually implements, or
   * the work its method is named after. The page header chips run
   * (src/components/PageChips.astro) shows a capped number of entries, and
   * marked ones are shown first, so a page with a long bibliography still
   * advertises the right sources. Everything else keeps frontmatter order.
   * Optional: a page that marks nothing simply falls back to that order.
   */
  primary: z.boolean().optional(),
  /**
   * `false` on a normative document the page cites but does not implement:
   * one its method requires (the calibrator a periodic test presupposes, the
   * instrument class a survey asks for), one it takes a definition or a value
   * from, or one it names to compare with. A page's standards field is what
   * the page implements and nothing else, so such an entry stays in the
   * References section and keeps its anchor, but makes no header chip
   * (src/lib/reference-chips.ts), adds no token to the weighted search field
   * (src/lib/standard-search.mjs) and is never one of the works the page is
   * said to be based on in its structured data (src/lib/citations.mjs). The
   * build is held to all of that by scripts/check-cited-standards.mjs (chips,
   * structured data, the entry still printed) and
   * scripts/check-search-designation.mjs (the search field). A catalogue's
   * dataset is not the page, and still names a standard whose table its rows
   * were read from among the works it is based on
   * (src/lib/catalogue-datasets.mjs).
   *
   * Absent means implemented, so only the exceptions carry it, and `false` is
   * the one value it takes. Allowed only where a designation exists to be
   * dropped: `type: standard`, and `type: report` with a `number`. Never
   * together with `primary: true`.
   */
  implemented: z.literal(false).optional(),
  /**
   * On a catalogue page, the published tables the page prints from this
   * work, by the key every one of their rows carries
   * (`arau-1999-table-4-1`, src/generated/catalogues.mjs). It is how a row
   * reaches the work it was read from, and the build holds it both ways: a
   * table no entry claims, a claim on a table the page does not print, and a
   * claim on a key of another work (a key starts with its work's first
   * author or organization and its year, or a standard's number) stop it
   * (src/lib/catalogue-sources.mjs). The dataset each catalogue is in the
   * page's structured data names, from it, the works its rows were read from
   * (src/lib/catalogue-datasets.mjs). Read on catalogue pages only, and
   * refused on any other page.
   */
  tables: z
    .array(z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, 'a table key is the lowercase key its rows carry'))
    .nonempty()
    .optional(),
};

/** Pre-formatted APA names, one per author: "Surname, I. I.". */
const authorList = z.array(z.string().min(1)).nonempty();

const reference = z.discriminatedUnion('type', [
  z.object({
    type: z.literal('standard'),
    /** Issuing body, spelled out: "International Organization for Standardization". */
    organization: z.string().min(1),
    /** Designation with edition/amendment: "ISO 354:2003", "ICAO Doc 9501, 3rd ed.". */
    designation: z.string().min(1),
    /** Only when it differs from the issuing organization. */
    publisher: z.string().min(1).optional(),
    ...referenceBase,
  }),
  z.object({
    type: z.literal('book'),
    authors: authorList,
    /** Localized edition string: "3rd ed." / "3.ª ed.". */
    edition: z.string().min(1).optional(),
    publisher: z.string().min(1),
    ...referenceBase,
  }),
  z.object({
    type: z.literal('article'),
    authors: authorList,
    journal: z.string().min(1),
    volume: z.union([z.number().int(), z.string().min(1)]).optional(),
    issue: z.union([z.number().int(), z.string().min(1)]).optional(),
    /** Page range, e.g. "82-108", or an article number such as "050005". */
    pages: z.string().min(1).optional(),
    ...referenceBase,
  }),
  z.object({
    type: z.literal('web'),
    /** Personal authors, or use `organization` for corporate authorship. */
    authors: authorList.optional(),
    organization: z.string().min(1).optional(),
    /** Site name shown after the title: "GitHub", "ECAC". */
    siteName: z.string().min(1).optional(),
    ...referenceBase,
  }),
  z.object({
    type: z.literal('report'),
    authors: authorList.optional(),
    organization: z.string().min(1).optional(),
    /** Report designation: "ECAC.CEAC Doc 29, 4th ed., Vol. 2". */
    number: z.string().min(1).optional(),
    /** Publishing institution, when it differs from the authoring organization. */
    institution: z.string().min(1).optional(),
    ...referenceBase,
  }),
  z.object({
    type: z.literal('dataset'),
    /** The people who made the data, or use `organization` for a corporate creator. */
    authors: authorList.optional(),
    organization: z.string().min(1).optional(),
    /** The repository or portal that publishes it: "Zenodo", "data.gov.ie". */
    publisher: z.string().min(1),
    /**
     * The licence the data is published under, as the address of its text
     * (`https://creativecommons.org/licenses/by/4.0/`). A data set reused on
     * a page is reused under the licence of its own, which is what the page's
     * structured data says of it (src/lib/citations.mjs).
     */
    license: z.url(),
    ...referenceBase,
  }),
]);

const references = z
  .array(reference)
  .superRefine((refs, ctx) => {
    for (const [i, ref] of refs.entries()) {
      if (
        (ref.type === 'web' || ref.type === 'report' || ref.type === 'dataset') &&
        !ref.authors?.length &&
        !ref.organization
      ) {
        ctx.addIssue({
          code: 'custom',
          path: [i],
          message: `references[${i}] (${ref.type}) needs "authors" or "organization"`,
        });
      }
      if (ref.implemented !== undefined) {
        const designated = ref.type === 'standard' || (ref.type === 'report' && Boolean(ref.number));
        if (!designated) {
          ctx.addIssue({
            code: 'custom',
            path: [i, 'implemented'],
            message:
              `references[${i}] (${ref.type}) carries "implemented", which only a standard or a ` +
              'numbered report can: nothing else makes a standards chip or a search token to drop',
          });
        }
        if (ref.primary) {
          ctx.addIssue({
            code: 'custom',
            path: [i],
            message: `references[${i}] is marked both "primary: true" and "implemented: false"`,
          });
        }
      }
    }
  });

// The conformance artefact, `docs/conformance.json`, validated on its way into
// the build. It is generated and committed by `make conformance`, and the site
// only ever reads it -- generating it here would couple every documentation
// build to a 45-second run of the full scientific stack, and would let the site
// publish numbers no reviewer had seen. Declaring it as a collection is what
// turns a malformed field into a build error that names the field's path
// instead of a stack trace inside a component.
const conformanceSide = z.object({
  /** One number. Never set together with `record`. */
  value: z.number().optional(),
  /** Prose shown instead of the formatted number, when a figure is not the answer. */
  label: z.string().optional(),
  /** Named values compared exactly, e.g. `{ Rw: 52, C: -1, Ctr: -5 }`. */
  record: z.record(z.string(), z.number()).optional(),
  /**
   * The source's spelling of the value, trailing zeros kept ("26.0"), or of a
   * cell at the last digit its table prints: what a printed-digit limit is
   * half a unit of.
   */
  printed: z.string().min(1).optional(),
});

const conformanceCited = z.object({
  // The vocabulary of the page bibliographies above but `dataset`, which no
  // row cites (the guides compare the measured data sets, and the conformance
  // page says why they are not rows), plus `derivation` for a check whose
  // reference is a closed form and not a document.
  kind: z.enum(['standard', 'book', 'article', 'report', 'web', 'derivation']),
  /** Written out in full: "ISO 16283-2", never the "-2" the citation writes. */
  designation: z.string().min(1),
  /** A string, so it can hold "2014", "2e", "2020 + AMD1:2023", "(2010)". */
  edition: z.string().min(1).optional(),
  clause: z.string().min(1).optional(),
  /** The literal text that introduces it; absent on the first document. */
  lead: z.string().min(1).optional(),
  /** What that text says, read off the connector and never inferred. */
  relation: z
    .enum(['corroborates', 'compares', 'via', 'supplies', 'mentions'])
    .optional(),
  /** What the citation writes, where it differs from the designation. */
  written: z.string().min(1).optional(),
});

const conformanceCheck = z
  .object({
    /** `domain/citation/quantity`, slugged. The join key and the row anchor. */
    id: z.string().min(1),
    domain: z.string().min(1),
    reference: z.object({
      /** The citation exactly as the check registered it. */
      cite: z.string().min(1),
      /** What the citation writes after the last document, usually a bracket. */
      tail: z.string().min(1).optional(),
      /**
       * Every document the citation names, in the order it writes them. A
       * citation naming two or three has no headline document: it is about
       * all of them, and a consumer reading only the first is the defect this
       * list replaced.
       */
      documents: z.array(conformanceCited).min(1),
    }),
    quantity: z.string().min(1),
    /** Dotted path to the symbol under test. Not populated yet. */
    implements: z.string().min(1).optional(),
    kind: z.enum(['scalar', 'mask', 'record', 'count']),
    expected: conformanceSide,
    computed: conformanceSide,
    unit: z.string().min(1).optional(),
    tolerance: z
      .object({
        mode: z.enum(['absolute', 'relative', 'mask']),
        value: z.number().optional(),
      })
      .optional(),
    deviation: z.object({
      value: z.number().optional(),
      label: z.string().optional(),
    }),
    binding: z
      .object({
        frequency_hz: z.number().optional(),
        lower: z.number().optional(),
        upper: z.number().optional(),
      })
      .optional(),
    precision: z.number().int().min(0),
    verdict: z.enum(['pass', 'fail', 'by-design', 'not-applicable']),
    /**
     * Where the limit comes from, in the closed vocabulary of
     * scripts/conformance/registry.py (Basis); every row declares one, and
     * scripts/check_conformance_basis.py holds it to the row's tolerance.
     */
    basis: z.object({
      name: z.enum([
        'printed-digit',
        'clause',
        'closed-form',
        'propagated',
        'worst-of-cells',
        'simulation',
        'mask',
        'record',
        'reference-implementation',
      ]),
      /** The clause a clause tolerance or a mask is stated in, or the implementation a reference implementation row runs. */
      clause: z.string().min(1).optional(),
      /** How many rounded printed terms a propagated limit comes from. */
      terms: z.number().int().min(1).optional(),
      /**
       * The bound of a closed form's error of method: its size in the row's
       * unit, to which machine rounding is added to make the tolerance, and
       * where it comes from in English and in Spanish. A closed form without
       * one is exact to machine rounding and states none.
       */
      bound: z
        .object({
          value: z.number().positive(),
          source: z.string().min(1),
          source_es: z.string().min(1),
        })
        .optional(),
    }),
    /**
     * The magnitude of the operands a closed form at machine rounding
     * subtracts or compares, where it exceeds the expected value.
     */
    scale: z.number().positive().optional(),
    /** How many printed cells the deviation is the worst of. */
    cells: z.number().int().min(1).optional(),
    /** The deviation is the worst cell's share of its own allowance, judged against 1. */
    share: z.literal(true).optional(),
    /**
     * The window the value has to fall in: the expected value plus and minus
     * its limit, or a mask's band at its binding point, one edge open where
     * the band has none. Absent on a record, a count, an exact match and a row
     * that declares no tolerance.
     */
    range: z
      .object({
        lower: z.number().optional(),
        upper: z.number().optional(),
        centre: z.number().optional(),
        /** The point judged: the computed value, or a mask's deviation. */
        value: z.number().optional(),
        /** Decimals the bounds are printed at: those of the limit. */
        places: z.number().int().min(0),
        /** The bounds as the report prints them, with the unit. */
        text: z.string().min(1),
        /**
         * A closed form exact to machine rounding: the text is its value
         * alone, and the bounds are machine rounding either side of it.
         */
        exact: z.literal(true).optional(),
      })
      .optional(),
  })
  .superRefine((check, ctx) => {
    for (const side of ['expected', 'computed'] as const) {
      if (check[side].value !== undefined && check[side].record !== undefined) {
        ctx.addIssue({
          code: 'custom',
          path: [side],
          message: `${check.id}: a side is one number or a set of named ones, not both`,
        });
      }
    }
  });

/**
 * One domain of the report: its anchor, its title, its tally and the topic of
 * the site its rows are published under, one page per topic. The topics are
 * the ids of src/data/topics.mjs, and scripts/check_conformance_vocabulary.py
 * holds this list equal to the Python vocabulary and to that file.
 */
const conformanceDomain = z.object({
  id: z.string().min(1),
  title: z.string().min(1),
  topic: z.enum([
    'signals',
    'fluids',
    'solids',
    'io',
    'perception',
    'buildings',
    'materials',
    'vibration',
    'environment',
    'aircraft',
    'underwater',
    'devices',
    'simulation',
  ]),
  checks: z.number().int(),
  passing: z.number().int(),
});

export const conformanceSchema = z.object({
  /** Bumped only on a shape change a reader cannot ignore. */
  schema: z.literal(6),
  library: z.string().min(1),
  generator: z.string().min(1),
  counts: z.object({
    checks: z.number().int(),
    passing: z.number().int(),
    failing: z.number().int(),
    domains: z.number().int(),
    /*
     * No `citation_groups`, on purpose. The artefact keeps the citation
     * strings cut at their first colon or " Annex" for the record, and that
     * figure was once published as a count of standards: it counts a book
     * cited at seven clauses seven times. conformance-stats.mjs drops it
     * before the loader sees the report, and z.object strips a key the schema
     * does not name, so `counts.citation_groups` is a type error on any page
     * and undefined at run time.
     */
    citations: z.number().int(),
    /** Distinct normative documents named anywhere in a citation; the claim states it. */
    designations: z.number().int(),
    /** Distinct further cited works, named anywhere in a citation; the claim states it. */
    sources: z.number().int(),
  }),
  /** The closed unit vocabulary every row's `unit` must come from. */
  units: z.array(z.string().min(1)),
  domains: z.array(conformanceDomain),
  panels: z.array(
    z.object({
      id: z.string().min(1),
      title: z.string().min(1),
      unit: z.string().min(1).optional(),
      rows: z.array(z.record(z.string(), z.unknown())),
    }),
  ),
  checks: z.array(conformanceCheck),
});

/**
 * The page schema, refused while it declares a key that
 * src/lib/frontmatter-keys.mjs does not class: the class says whether a
 * change to the key moves the date the page last changed
 * (src/lib/date-rules.mjs), and a key added here, for the structured data
 * say, is classed the day it is added rather than the day a commit to its
 * pages would move their dates without anyone deciding it should.
 */
function classified<S extends { shape: Record<string, unknown> }, C>(schema: (context: C) => S) {
  return (context: C): S => {
    const built = schema(context);
    refuseUnclassifiedKeys(Object.keys(built.shape), 'src/content.config.ts, the docs collection');
    return built;
  };
}

export const collections = {
  conformance: defineCollection({
    loader: async () => {
      const { report } = await import('./data/conformance-stats.mjs');
      return [{ id: 'report', ...report }];
    },
    schema: conformanceSchema,
  }),
  docs: defineCollection({
    loader: docsLoader(),
    schema: classified(docsSchema({
      // `topic` is the topics plugin's escape hatch: a page that no topic
      // lists names its own. Nothing uses it today, because every page is
      // listed and the plugin fails the build on one that is not, but the
      // frontmatter has to accept it or the escape hatch would be a silent
      // no-op the day it is reached for.
      extend: z.object({
        references: references.optional(),
        // The title the site search ranks the page by, when it should not be
        // the page's own; an empty one ranks the page by no title at all.
        // scripts/generate_site_reports.py sets it, empty, on the errata
        // pages, which are titled after a document they do not implement;
        // src/components/Head.astro and src/lib/search-ranking.mjs say what it
        // does.
        searchTitle: z.string().optional(),
        // The weight the site search gives the page's title and text, against
        // 1 for every other page; Pagefind takes 0 to 10. The same generator
        // sets it on the one errata page that keeps its title, so that the
        // registry's index outranks it on a search for the registry
        // (src/components/SearchWeight.astro).
        searchWeight: z.number().min(0).max(10).optional(),
        // The works an errata page corrects, each by the fragment of its
        // `@id` on the bibliography of the page's language
        // (`std-iso-3743-1-2010`, src/lib/citations.mjs, referenceId). The
        // same generator writes it on every page of a document family, and
        // src/components/Head.astro names each work in the page's `about`,
        // beside the software. It also joins the page to the guides that
        // implement those works (src/lib/errata-links.mjs): each guide's
        // title has a line under it that links this page, and this page's a
        // line that links them. It is not `references`: those also make the
        // References section, the header chips and the search tokens of the
        // standards a page implements, and an errata page would then rank
        // with the guides written to the document it corrects. A fragment the
        // bibliography does not define stops the build.
        corrects: z.array(z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/)).optional(),
        // The works that print the defect of one of the page's entries too,
        // which the registry files under the document the entry's heading
        // names (SHARED_PRINT in scripts/generate_site_reports.py), by the
        // same fragments. They join the page to the guides of those works
        // only, where no other errata page corrects them as its own; they are
        // not in the page's `about`, which names what its headings print.
        correctsAlso: z.array(z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/)).optional(),
      }).extend(topicSchema.shape),
    })),
  }),
  i18n: defineCollection({
    loader: i18nLoader(),
    schema: i18nSchema({
      extend: z.object({
        'phonometry.references.title': z.string().optional(),
        'phonometry.report.download': z.string().optional(),
        'phonometry.video.download': z.string().optional(),
        'phonometry.video.fallback': z.string().optional(),
      }),
    }),
  }),
};
