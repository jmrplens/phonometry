import { execFileSync } from 'node:child_process';
import { readFileSync, realpathSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import sitemap from '@astrojs/sitemap';
import { unified } from '@astrojs/markdown-remark';
import starlightLinksValidator from 'starlight-links-validator';
import starlightImageZoom from 'starlight-image-zoom';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import starlightSidebarTopics from 'starlight-sidebar-topics';

import { topics } from './src/data/topics.mjs';
import { doi, doiUrl } from './src/data/citation.mjs';
import { redirects } from './src/data/redirects.mjs';
import { packagesNotListedIn } from './src/lib/bundled-packages.mjs';
import { author, basePath, mediaOrigins, repositoryUrl, siteTitle, siteUrl } from './src/data/site.mjs';
import { isoDay } from './src/lib/date-rules.mjs';
import { isFallbackRoute } from './src/lib/fallback-routes.mjs';
import { isOurMedia, mediaUrl, rewriteMediaUrls } from './src/lib/media.mjs';
import { PAGEFIND_RANKING } from './src/lib/search-ranking.mjs';
import { remarkBibliography } from './src/lib/remark-bibliography.mjs';
import { rehypeShownAddress } from './src/lib/shown-address.mjs';
import { rehypeWrappableMath } from './src/lib/wrappable-math.mjs';
import { licenses, pythonFloor, softwareRequirements, version } from './src/data/repo-stats.mjs';
import {
  featureList,
  inBothLanguages,
  keywords,
  siteDescription,
  siteDescriptions,
  socialImageAlt,
  softwareDescriptions,
} from './src/data/scope.mjs';

// Rewrites documentation media to this site's own copy.
//
// The components (ThemeImage, Video, ReportPreview) call mediaUrl themselves,
// and every figure on the site now comes from one of them. This is the net
// under anything authored another way: an <img>, <video src> or <a href>
// written straight into the markdown, so nothing can be left hotlinking
// raw.githubusercontent.com however it got there.
//
// The markdown mirror under docs/ is deliberately untouched: GitHub renders it
// with no build step, so its URLs have to stay absolute.
function rehypeLocalMedia() {
  const attrs = { img: 'src', video: 'src', source: 'src', a: 'href' };
  // Literal HTML written inside markdown (the theory pages author their
  // light/dark <img> pairs by hand) never becomes hast elements: remark keeps
  // it as an unparsed `raw` node. Those are rewritten as text, each URL of
  // ours whole, through mediaUrl (rewriteMediaUrls): a clip's name carries
  // the hash of its bytes, which mediaUrl reads from the committed record
  // (src/data/clip-names.json), so the text pass names it as the components do.
  const rewriteRaw = (value) => rewriteMediaUrls(value, basePath);
  return (tree) => {
    (function visit(node) {
      if ((node.type === 'raw' || node.type === 'html') && typeof node.value === 'string') {
        node.value = rewriteRaw(node.value);
      }
      if (node.type === 'element') {
        const attr = attrs[node.tagName];
        const value = attr && node.properties?.[attr];
        if (typeof value === 'string' && isOurMedia(value)) {
          node.properties[attr] = mediaUrl(value, basePath);
        }
        // Poster stills sit on their own attribute.
        const poster = node.properties?.poster;
        if (typeof poster === 'string' && isOurMedia(poster)) {
          node.properties.poster = mediaUrl(poster, basePath);
        }
      }
      node.children?.forEach(visit);
    })(tree);
  };
}

// KaTeX renders each formula three ways in one element: the styled HTML a
// reader sees, a MathML tree for assistive technology, and, inside that MathML,
// an <annotation encoding="application/x-tex"> holding the original TeX. Only
// the styled HTML is aria-hidden, so a text extractor that walks the DOM used
// to emit the formula two or three times over, concatenated: "L_eq" came out
// as "LeqL_{eq}Leq". On these pages the affected passages are the standards
// formulas, which are exactly the ones worth quoting. An earlier pass dropped
// just the annotation, but that still left MathML text plus visual text, and
// the doubled serialization is what AI crawlers actually quoted.
//
// So each formula is reduced to ONE textual representation: the MathML block
// is removed and the TeX it carried becomes an aria-label on the .katex root
// (with role="math"), the same pattern GitHub uses for rendered math. Text
// extractors now see the visual layer once; screen readers announce the TeX
// source, which trades MathML navigation for an unambiguous single reading.
function rehypeSingleTextMath() {
  const hasClass = (node, name) =>
    node.type === 'element' &&
    Array.isArray(node.properties?.className) &&
    node.properties.className.includes(name);

  const findTex = (node) => {
    if (node.type === 'element' && node.tagName === 'annotation') {
      return node.children?.map((c) => c.value ?? '').join('') || undefined;
    }
    for (const child of node.children ?? []) {
      const found = findTex(child);
      if (found) return found;
    }
    return undefined;
  };

  return (tree) => {
    (function visit(node) {
      if (hasClass(node, 'katex')) {
        const mathml = node.children?.find((c) => hasClass(c, 'katex-mathml'));
        if (mathml) {
          const tex = findTex(mathml);
          node.children = node.children.filter((c) => c !== mathml);
          node.properties.role = 'math';
          if (tex) node.properties.ariaLabel = tex.trim();
        }
        return; // Nothing below a formula root needs visiting.
      }
      node.children?.forEach(visit);
    })(tree);
  };
}

// Converts deprecated HTML align attributes (emitted by markdown table
// alignment) to CSS text-align, for WCAG2AA compliance (pa11y), and makes
// wide tables keyboard-scrollable: Starlight renders markdown tables as
// scrollable blocks (display:block + overflow:auto) and theme-tables.css
// gives 4+ column tables readable minimum cell widths on phones, so they
// scroll horizontally there. Chrome (127+) and Firefox focus scrollable
// regions without focusable children by default, but Safari/WebKit does
// not, so the scroll container needs an explicit tabindex for WCAG 2.1.1
// (theme-tables.css adds the matching :focus-visible outline).
function rehypeTableAlign() {
  const firstRow = (node) => {
    if (node.type === 'element' && node.tagName === 'tr') return node;
    for (const child of node.children ?? []) {
      const found = firstRow(child);
      if (found) return found;
    }
    return null;
  };
  return (tree) => {
    (function visit(node) {
      if (node.type === 'element' && node.tagName === 'table') {
        const row = firstRow(node);
        const cells = (row?.children ?? []).filter(
          (c) => c.type === 'element' && (c.tagName === 'th' || c.tagName === 'td'),
        ).length;
        if (cells >= 4) {
          node.properties = { ...node.properties, tabIndex: 0 };
        }
      }
      if (
        node.type === 'element' &&
        (node.tagName === 'td' || node.tagName === 'th') &&
        node.properties?.align
      ) {
        const val = node.properties.align;
        const existing = node.properties.style ? `${node.properties.style};` : '';
        node.properties.style = `${existing}text-align:${val}`;
        delete node.properties.align;
      }
      if (node.children) node.children.forEach(visit);
    })(tree);
  };
}

const fullUrl = `${siteUrl}${basePath}`;

// The two languages, read by Starlight and by the sitemap's hreflang pairing,
// which have to agree.
const locales = {
  root: { label: 'English', lang: 'en' },
  es: { label: 'Español', lang: 'es' },
};
const authorUrl = 'https://jmrp.io';
const socialImageUrl = `${fullUrl}/og-image.png`;
const authorId = `${authorUrl}/#person`;
const websiteId = `${fullUrl}/#website`;
const softwareId = `${repositoryUrl}#software`;
const sourceCodeId = `${repositoryUrl}#source-code`;
// The licences pyproject.toml declares (`license` and `license-files`), read
// by src/data/repo-stats.mjs as softwareRequirements is: MIT for the code, and
// the EASA ANP tables the package bundles under EASA's terms, linked to the
// LicenseRef file that holds them.
const softwareLicenses = licenses.map((license) => license.url);
const socialImage = {
  '@type': 'ImageObject',
  url: socialImageUrl,
  width: 1200,
  height: 630,
};

// The software's history, for the SoftwareApplication node. `dateCreated` is
// the repository's first commit, in June 2020, when the code was published as
// PyOctave, a name that became PyOctaveBand that July. `datePublished` is the
// first release, v1.0.0 on GitHub on 2026-01-06, the day PyOctaveBand 1.0.1
// reached PyPI, and is fixed. `dateModified` is the last commit that changed
// the library itself, under src/. It used to be the commit at HEAD, so a
// dependency bump of this site announced a new library.
//
// A commit's date is the UTC day of its timestamp, the day every page of this
// site is dated by, not the day the committer's clock wrote: the first commit
// was made at one in the morning two hours ahead of UTC, on the 29th by that
// clock and the 28th in UTC. The src/ path is absolute because git reads a
// pathspec from the directory it runs in, and the build runs in site/, whose
// own src/ is this site's source. There is no fallback date: a build with no
// git history at all stops here rather than publish one it made up. A shallow
// clone still names commits, the oldest one it fetched among them, and would
// date the software from them; that build is caught by
// check-structured-data.mjs, which refuses a shallow clone, reads the same
// commits to hold the built pages to them, and runs before the site deploys.
const commitDay = (args, what) => {
  const printed = execFileSync('git', ['log', '--format=%ct', ...args], { encoding: 'utf8' })
    .trim()
    .split('\n')
    .at(-1);
  if (!/^\d+$/.test(printed ?? '')) {
    throw new Error(
      `[dates] git names no commit for ${what}, so the software's history is unknown. ` +
        'The build needs the repository history (a checkout with fetch-depth 0).',
    );
  }
  return isoDay(new Date(Number(printed) * 1000));
};
const dateCreated = commitDay(['--max-parents=0', 'HEAD'], 'the first commit');
const datePublished = '2026-01-06';
const dateModified = commitDay(
  ['-1', '--', fileURLToPath(new URL('../src/', import.meta.url))],
  'the last change under src/',
);

// --- Canonical identity --------------------------------------------------
// The `#person` entity is no longer restated here; it is fetched from its
// single source of truth on jmrp.io and spliced into the graph verbatim. Every
// property this site used to hand-copy (jobTitle, description, image, sameAs,
// alternateName) had to be kept in sync by hand across five project sites, and
// it drifted: two ended up publishing values that contradicted the canonical
// node, one an avatar URL that had started returning 404.
//
// Fetched from raw.githubusercontent.com rather than https://jmrp.io on
// purpose: this build runs on a CI runner, and jmrp.io sits behind Cloudflare,
// CrowdSec and a MikroTik bouncer, where a blocked runner IP would silently
// degrade this site to a stale snapshot. GitHub serves the same bytes and is
// already a hard dependency of the build — the checkout comes from it.
const CANONICAL_IDENTITY_URL =
  'https://raw.githubusercontent.com/jmrplens/jmrp.io/main/public/identity/person.jsonld';

// There is NO committed fallback, and that is the point (2026-09-15). The
// snapshot that used to sit here was a second copy of the canonical document,
// refreshed by a commit into this repository every time the original changed,
// which is the very hand-sync this arrangement exists to remove. Fetching was
// always the primary path; the copy only added history noise and something
// that could drift.
//
// A build that cannot read the canonical document now FAILS instead of
// publishing an identity it could not verify. That costs little: the document
// is served by the same host the checkout came from, so unreachable means
// there is no build to ship either way.

// `@context` is stripped: the document is standalone, but here it becomes one
// node of a graph that already declares the context once.
const { '@context': _identityContext, ...canonicalPerson } = await fetch(
  CANONICAL_IDENTITY_URL,
  { signal: AbortSignal.timeout(10_000) },
)
  .then((response) =>
    response.ok
      ? response.json()
      : Promise.reject(new Error(`HTTP ${response.status}`)),
  )
  .then((document) => {
    // Parsing is not verifying: an error page can be valid JSON, and so is
    // `{}`. Without this, a document that parsed but is not the Person node
    // was spliced into the graph verbatim, leaving an entity with no `@id`
    // and no `@type`. The shape is checked, not the id: hard-coding the
    // canonical id here would put back the copy this arrangement removed.
    const id = document?.["@id"];
    if (document?.["@type"] !== "Person" || typeof id !== "string" || !id) {
      throw new Error(
        `the document is not a Person node ` +
          `(@type=${JSON.stringify(document?.["@type"])}, ` +
          `@id=${JSON.stringify(id)})`,
      );
    }
    return document;
  })
  .catch((error) => {
    throw new Error(
      `[identity] Canonical Person entity unusable: ` +
        `${error.message}. The build stops here on purpose: this ` +
        `site publishes the canonical identity or it does not build.`,
      { cause: error },
    );
  });

/**
 * Topics specific to this project, kept alongside the canonical expertise list
 * rather than replacing it. `knowsAbout` is multi-valued, so the two sets merge
 * instead of conflicting — which is why these may stay local while the
 * single-valued properties above may not. The full original set is listed, not
 * just the entries the canonical lacks, so this site keeps asserting its own
 * topics even if the canonical list changes.
 */
const projectTopics = [
  {
    '@type': 'Thing',
    name: 'Acoustics',
    '@id': 'http://www.wikidata.org/entity/Q82811',
  },
  {
    '@type': 'Thing',
    name: 'Signal processing',
    '@id': 'http://www.wikidata.org/entity/Q208163',
  },
  {
    '@type': 'Thing',
    name: 'Psychoacoustics',
    '@id': 'http://www.wikidata.org/entity/Q557399',
  },
  {
    '@type': 'Thing',
    name: 'Architectural acoustics',
    '@id': 'http://www.wikidata.org/entity/Q2305951',
  },
  {
    '@type': 'Thing',
    name: 'Noise control',
    '@id': 'http://www.wikidata.org/entity/Q1879301',
  },
  {
    '@type': 'Thing',
    name: 'Vibration',
    '@id': 'http://www.wikidata.org/entity/Q3695508',
  },
  {
    '@type': 'Thing',
    name: 'Underwater acoustics',
    '@id': 'http://www.wikidata.org/entity/Q1292425',
  },
  {
    '@type': 'Thing',
    name: 'Python',
    '@id': 'http://www.wikidata.org/entity/Q28865',
  },
  {
    '@type': 'Thing',
    name: 'Embedded system',
    '@id': 'http://www.wikidata.org/entity/Q193040',
  },
];

/** Reads a `knowsAbout` entry's label, which may be a string or a Thing. */
const topicName = (topic) =>
  typeof topic === 'string' ? topic : (topic.name ?? '');

/**
 * Canonical topics first, then this project's own, de-duplicated by label
 * (case-insensitively). Canonical entries win a collision because they carry a
 * verified Wikidata `@id`.
 */
const personNode = (() => {
  const canonical = canonicalPerson.knowsAbout ?? [];
  const seenNames = new Set(canonical.map((t) => topicName(t).toLowerCase()));
  // De-duplicating on the label alone is not enough. This project lists
  // "Embedded system" where the canonical says "Embedded Systems", and both
  // carry Wikidata Q193040 — so a name comparison let both through and emitted
  // two Thing nodes under one @id with conflicting names. That is the exact
  // contradiction this change exists to remove, reintroduced one level down.
  // The @id is the identity; the label is only how a document spells it.
  const seenIds = new Set(
    canonical
      .map((t) => (typeof t === 'object' ? t['@id'] : undefined))
      .filter(Boolean),
  );
  return {
    ...canonicalPerson,
    knowsAbout: [
      ...canonical,
      ...projectTopics.filter(
        (t) => !seenNames.has(topicName(t).toLowerCase()) && !seenIds.has(t['@id']),
      ),
    ],
  };
})();

const jsonLd = JSON.stringify({
  '@context': 'https://schema.org',
  '@graph': [
    // The canonical Person entity, fetched at build time — see the
    // "Canonical identity" block above. Spliced verbatim so this document
    // and jmrp.io describe the same node with the same values, instead of
    // two hand-maintained copies that drift.
    personNode,
    {
      '@type': 'WebSite',
      '@id': websiteId,
      name: 'phonometry',
      url: `${fullUrl}/`,
      // The block is the same on every page of both languages, so the
      // description is given in both, each tagged with its own.
      description: inBothLanguages(siteDescriptions),
      inLanguage: ['en', 'es'],
      image: socialImage,
      publisher: { '@id': authorId },
      about: { '@id': softwareId },
    },
    {
      '@type': 'SoftwareApplication',
      '@id': softwareId,
      name: 'phonometry',
      // The version, the Python floor and the requirements come from
      // src/data/repo-stats.mjs, the one reader of VERSION and pyproject.toml
      // in the site, so the node and the package cannot disagree.
      softwareVersion: version,
      applicationCategory: 'DeveloperApplication',
      applicationSubCategory: 'Scientific/Engineering',
      // One platform per entry, in the order jmrp.io/projects/ lists them for
      // this @id, so the merged node names three platforms rather than four
      // values, one of them the three again joined into a single string.
      operatingSystem: ['Linux', 'macOS', 'Windows'],
      programmingLanguage: 'Python',
      url: repositoryUrl,
      downloadUrl: 'https://pypi.org/project/phonometry/',
      codeRepository: repositoryUrl,
      image: socialImage,
      screenshot: socialImage,
      license: softwareLicenses,
      isAccessibleForFree: true,
      identifier: {
        '@type': 'PropertyValue',
        propertyID: 'DOI',
        value: doi,
      },
      dateCreated,
      datePublished,
      dateModified,
      // What changed in each version, and where to read how to use it.
      releaseNotes: `${repositoryUrl}/releases`,
      softwareHelp: { '@id': websiteId },
      softwareRequirements,
      // Derived from the documented areas of the landing page, in English and
      // in Spanish, by src/data/scope.mjs. The hand-written versions of these
      // three fields described the filter bank this used to be, while the
      // visible meta description on the same page described the toolkit it is
      // now; and until each text came in both languages, every Spanish page
      // described the software in English.
      featureList,
      keywords,
      description: inBothLanguages(softwareDescriptions),
      // The project shipped as PyOctaveBand until 3.0.0 and most of the
      // third-party references still say so, so the old name is declared
      // rather than left for a model to reconcile on its own.
      alternateName: 'PyOctaveBand',
      offers: {
        '@type': 'Offer',
        price: '0',
        priceCurrency: 'USD',
      },
      author: { '@id': authorId },
      // Same three agents jmrp.io/projects/ emits for this @id, so the merged
      // node states one consistent set instead of a partial one per document.
      creator: { '@id': authorId },
      maintainer: { '@id': authorId },
      // The package of the former name is listed too: it is where the
      // project's first releases are, and it installs phonometry today. The
      // conda-forge package is built from the PyPI source distribution.
      sameAs: [
        'https://pypi.org/project/phonometry/',
        'https://anaconda.org/conda-forge/phonometry',
        'https://pypi.org/project/PyOctaveBand/',
        doiUrl,
        `${fullUrl}/`,
      ],
    },
    {
      '@type': 'SoftwareSourceCode',
      '@id': sourceCodeId,
      name: 'phonometry source code',
      codeRepository: repositoryUrl,
      programmingLanguage: 'Python',
      // The interpreter the code runs on, which is what schema.org means by
      // runtimePlatform; the operating systems are the application's
      // operatingSystem above. Read from pyproject.toml like the rest.
      runtimePlatform: `Python >= ${pythonFloor}`,
      license: softwareLicenses,
      dateCreated,
      // Software Heritage keeps every visit of the repository under this one
      // address, so the code stays readable whatever becomes of GitHub.
      archivedAt: `https://archive.softwareheritage.org/browse/origin/?origin_url=${repositoryUrl}`,
      isPartOf: { '@id': softwareId },
      // The application this code builds, which schema.org names from the
      // code's side with its own property.
      targetProduct: { '@id': softwareId },
      author: { '@id': authorId },
      // Same three agents jmrp.io/projects/ emits for this @id, so the merged
      // node states one consistent set instead of a partial one per document.
      creator: { '@id': authorId },
      maintainer: { '@id': authorId },
    },
  ],
});

// Starlight's search UI, with this site's query normalizer in front of it.
//
// Starlight's Search component imports '@pagefind/default-ui' by its bare name,
// so aliasing that name is enough to put src/lib/search-ui.mjs in its place;
// the subclass there reaches the real component through the second alias. The
// package publishes no `exports` map, so its entry point has to be read out of
// its own package.json rather than guessed. The regular expression is anchored
// on both ends so the `@import url('@pagefind/default-ui/css/ui.css')` inside
// Starlight's Search component, which is a subpath, is left alone.
//
// The script is resolved from Starlight's own dependency, not from this site's.
// That stylesheet import is resolved from where Starlight is installed, and the
// script and the stylesheet share the scoping classes the compiled component
// generates, so they have to be the same copy of the package. Resolving from
// Starlight's directory makes them the same copy by construction, whatever
// version its range settles on, and leaves this site nothing to pin by hand.
//
// Only the built site is affected: `astro dev` returns from the search script
// before the UI is ever instantiated.
const pagefindUiEntry = (() => {
  const starlightManifest = realpathSync(
    fileURLToPath(new URL('./node_modules/@astrojs/starlight/package.json', import.meta.url)),
  );
  const require = createRequire(starlightManifest);
  const manifestPath = require.resolve('@pagefind/default-ui/package.json');
  const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'));
  return fileURLToPath(new URL(manifest.module, pathToFileURL(manifestPath)));
})();

// The site's own package.json, whose dependencies are the only packages the
// prerender bundle may import rather than carry (src/lib/bundled-packages.mjs).
const siteManifest = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8'));

export default defineConfig({
  site: siteUrl,
  base: basePath,
  // The scoped-style selectors every component of the site was written and
  // audited against. Starlight forced `:where(.astro-HASH)` up to 0.42 and
  // leaves the choice to Astro from 0.43, whose own default, attribute
  // selectors, outranks the `:where()` form and stops a class handed to a
  // child component from carrying its parent's scope. Named here so the
  // cascade the contrast, layout and visual checks measured stays the one the
  // pages ship with.
  scopedStyleStrategy: 'where',
  vite: {
    // Every package site/package.json does not list goes into the prerender
    // bundle, as it does in a checkout with no node_modules above it, so that a
    // node_modules in a parent directory cannot hand the pages a different
    // copy (src/lib/bundled-packages.mjs). Astro renders the pages in an
    // environment of its own, `prerender`, which `ssr.noExternal` does not reach.
    environments: {
      prerender: { resolve: { noExternal: [packagesNotListedIn(siteManifest)] } },
    },
    resolve: {
      alias: [
        {
          find: /^@pagefind\/default-ui$/,
          replacement: fileURLToPath(new URL('./src/lib/search-ui.mjs', import.meta.url)),
        },
        { find: 'pagefind-default-ui-upstream', replacement: pagefindUiEntry },
      ],
    },
  },
  // Every address this site has published and no longer serves. The eight
  // entries that used to be written out here covered the four guides that were
  // split, and nothing else: the reorganisations that followed moved 220 pages
  // in each language and left every one of their old addresses answering 404,
  // to search results, bookmarks and citations alike. The map is derived from
  // the rename history of the content tree and committed, so it is reviewable
  // in a diff; src/data/redirects.mjs says how it is kept honest.
  redirects,
  build: {
    // Render prerendered pages in parallel batches (default is 1 at a time).
    // At ~340 pages the static-generation phase is a small slice of the
    // build today; the win grows with the page count and it never hurts.
    // The dominant phase (content sync, ~18 s) cannot be cached while
    // starlight-links-validator is enabled: the plugin clears the content
    // layer cache on every build so its remark pass sees every page and the
    // link map stays complete. That is the validation gate working as
    // designed, not a regression.
    concurrency: 4,
  },
  // The plugins go to the processor itself. Astro 7 deprecates
  // `markdown.remarkPlugins` and `markdown.rehypePlugins`: given those, it
  // built this same `unified()` on its own and said so in every build and
  // every type check. The plugins an integration adds still run after these.
  markdown: {
    processor: unified({
      // remarkBibliography writes the bibliography page's lists from every
      // page's references (src/lib/remark-bibliography.mjs); after remarkMath,
      // so the maths of a note is read as maths.
      remarkPlugins: [remarkMath, remarkBibliography],
      // rehypeSingleTextMath must run after rehypeKatex: it rewrites the
      // elements KaTeX has just produced.
      rehypePlugins: [
        rehypeKatex,
        rehypeSingleTextMath,
        rehypeWrappableMath,
        rehypeLocalMedia,
        rehypeTableAlign,
        // Also what the bibliography page prints; the References section of a
        // page is a component and calls the same rule itself.
        rehypeShownAddress,
      ],
    }),
  },
  integrations: [
    starlight({
      title: siteTitle,
      routeMiddleware: './src/routeData.ts',
      plugins: [
        starlightLinksValidator({
          errorOnRelativeLinks: false,
          errorOnFallbackPages: false,
        }),
        // Full-viewport zoom for every figure. The technical plots carry ten
        // curves and axis labels at the width of the reading column, which is
        // 720 px at most, and the source SVGs are 1200 px and wider: the
        // detail is in the file and the page was the only thing hiding it.
        // Captions are off because this site's alt texts are deliberately
        // long, sentence-length descriptions of what a plot shows, written
        // for a reader who cannot see it; painted over the zoomed figure they
        // would cover the very thing the reader zoomed in to look at.
        starlightImageZoom({ showCaptions: false }),
        // One sidebar per topic. The tree a reader sees is the domain they
        // are in, with its own API branch, instead of every page in the
        // library folded three deep: on a guide the sidebar drops from 222
        // links to about a hundred, and an API page finally shows its own
        // entry on screen. The plugin forbids Starlight's `sidebar` key and
        // owns the `Sidebar` component, which is why there is no override of
        // it here: its own renders the topic list and then defers to the
        // default tree.
        starlightSidebarTopics(topics, {
          // The two splash pages are the site's front doors, not a topic.
          exclude: ['/', '/es/'],
          // The errata registry has one page per document family, close to a
          // hundred of them, generated by scripts/generate_site_reports.py.
          // The sidebar lists the registry's index, which lists every family;
          // the family pages belong to the Reference topic without a row of
          // their own, which would put a hundred links on every page.
          topics: {
            reference: ['/reference/errata/**', '/es/reference/errata/**'],
          },
        }),
      ],
      description: siteDescription,
      // Weight for the per-page `standards` metadata field written in
      // src/components/Head.astro, so a search for a designation ranks the
      // guides written to that standard above the pages that merely mention
      // the number. Naming one ranking field keeps Starlight's defaults for the
      // rest; src/lib/search-ranking.mjs says why the weight is what it is, and
      // scripts/check-search-designation.mjs measures the index against it.
      pagefind: { ranking: PAGEFIND_RANKING },
      lastUpdated: true,
      // "Edit page" link in each page's footer. The docs live under site/ in
      // the repository, so the base includes that segment; Starlight appends
      // the page's own path (src/content/docs/...). The generated API tree
      // opts out in src/routeData.ts: those files are docstring-derived and a
      // web edit would be overwritten on the next regeneration.
      editLink: {
        baseUrl: `${repositoryUrl}/edit/main/site/`,
      },
      components: {
        // Per-page structured data (TechArticle / BreadcrumbList) and
        // per-page Twitter card tags, layered on the default head.
        Head: './src/components/Head.astro',
        // Human-visible maintainer block corroborating the Person node.
        Footer: './src/components/Footer.astro',
        // Default frame plus the first-visit language bar, mounted outside
        // the panes so the sidebar cannot paint over it.
        PageFrame: './src/components/PageFrame.astro',
        // Default header plus a mobile-visible language selector.
        Header: './src/components/Header.astro',
        // Default right column plus the page actions, which hand this page's
        // published markdown copy to a clipboard, a tab or a chat.
        PageSidebar: './src/components/PageSidebar.astro',
        // Default left column with the topic switcher above it. The topics
        // plugin overrides `Sidebar` too, and its own hook spreads our
        // components last, so this wins and its override never runs: the
        // switcher renders the topic list itself, from the route data the
        // plugin publishes for exactly that.
        Sidebar: './src/components/Sidebar.astro',
        // Default article body plus the unified APA-7 references section
        // rendered from the typed frontmatter bibliography.
        MarkdownContent: './src/components/MarkdownContent.astro',
        // Default H1 plus the page header chips run derived from the page's
        // own `references` frontmatter (see TOC-REDESIGN-NOTES.md).
        PageTitle: './src/components/PageTitle.astro',
        LastUpdated: './src/components/LastUpdated.astro',
        // The generated brand lockup (mark plus wordmark) in place of the
        // plain text site title.
        SiteTitle: './src/components/SiteTitle.astro',
        // Previous/next links that name the section each neighbour belongs to.
        Pagination: './src/components/Pagination.astro',
        // Default splash hero plus the mark in its image slot.
        Hero: './src/components/Hero.astro',
      },
      customCss: [
        // The site palette. Unlayered, so its `:root` blocks win over
        // Starlight's `@layer starlight.base` defaults; loaded first so the
        // later sheets can still reference the tokens it defines.
        './src/styles/theme.css',
        './src/styles/typography.css',
        './src/styles/brand.css',
        './src/styles/see-also.css',
        './src/styles/scope.css',
        './src/styles/katex.css',
        './src/styles/containment.css',
        './src/styles/theme-images.css',
        './src/styles/image-zoom.css',
        './src/styles/theme-tables.css',
        './src/styles/splash-menu.css',
        './src/styles/home.css',
        './src/styles/sidebar.css',
        './src/styles/page-chips.css',
        './src/styles/search.css',
      ],
      social: [
        { icon: 'github', label: 'GitHub', href: 'https://github.com/jmrplens/phonometry' },
        { icon: 'mastodon', label: 'Mastodon', href: 'https://mstdn.jmrp.io/@jmrplens' },
        { icon: 'linkedin', label: 'LinkedIn', href: 'https://linkedin.com/in/jmrplens' },
      ],
      defaultLocale: 'root',
      locales,
      head: [
        // The headers phonometry.dev sends (site/worker/lib/headers.mjs, the
        // same set as the response header rule of docs.jmrp.io) carry a whole
        // Content-Security-Policy on every response, frame-ancestors 'none'
        // and its report-uri included (meta delivery cannot carry either; the
        // spec ignores them there), with X-Frame-Options: DENY,
        // Referrer-Policy and Permissions-Policy. This meta policy stays
        // beside it: a browser enforces both, and this one is the stricter on
        // images, img-src 'self' data: where the edge's lets in four other
        // origins, img.shields.io among them. Everything the site loads is
        // first-party, and this pins that fact. It also holds wherever the
        // build is served without that rule, a local preview included.
        // Inline styles stay allowed. Inline scripts are allowed here and not
        // on phonometry.dev: Starlight's theme bootstrap and Astro's island
        // hydration are inline by design, and the staging step replaces
        // 'unsafe-inline' in script-src with the hashes of each page's own
        // scripts (site/worker/lib/script-policy.mjs). 'wasm-unsafe-eval' is
        // for Pagefind, whose search index is compiled WebAssembly fetched from
        // this origin. media-src also names the clip hosts of mediaOrigins:
        // phonometry.dev redirects every clip to one of them for
        // byte ranges, and a browser holds the redirect target to this policy.
        // So does connect-src, which Safari on iOS held a clip to.
        {
          tag: 'meta',
          attrs: {
            'http-equiv': 'Content-Security-Policy',
            content: [
              "default-src 'self'",
              "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'",
              "style-src 'self' 'unsafe-inline'",
              "img-src 'self' data:",
              "font-src 'self' data:",
              ["connect-src 'self'", ...mediaOrigins].join(' '),
              ["media-src 'self'", ...mediaOrigins].join(' '),
              "object-src 'none'",
              "base-uri 'self'",
              "form-action 'self'",
            ].join('; '),
          },
        },
        // No preconnect to raw.githubusercontent.com: every figure, animation
        // and fiche is served from this origin now (scripts/stage-media.mjs),
        // so there is no third-party handshake left to warm.
        // The Cloudflare response header rule sends Referrer-Policy on every
        // response, with this same value; the tag gives the build that policy
        // wherever it is served without the rule, a local preview included.
        { tag: 'meta', attrs: { name: 'referrer', content: 'strict-origin-when-cross-origin' } },
        // Machine-readable pointer to the LLM-oriented summary. It was only
        // mentioned in a robots.txt comment, which nothing parses.
        {
          tag: 'link',
          attrs: {
            rel: 'alternate',
            type: 'text/plain',
            href: `${basePath}/llms.txt`,
            title: 'llms.txt',
          },
        },
        // Open Graph image. Only the invariant parts are set here: the image
        // itself is per page and comes from src/components/Head.astro, which
        // has the route. Emitting a site-wide og:image here too would leave two
        // in the document, and an Open Graph parser takes the first, so the
        // per-page card would silently lose to this one. No og:image:type
        // either: the per-page cards are JPEG and the fallback is PNG, and one
        // site-wide tag cannot describe both.
        { tag: 'meta', attrs: { property: 'og:image:alt', content: socialImageAlt } },
        { tag: 'meta', attrs: { property: 'og:image:width', content: '1200' } },
        { tag: 'meta', attrs: { property: 'og:image:height', content: '630' } },
        // Twitter card
        { tag: 'meta', attrs: { name: 'twitter:card', content: 'summary_large_image' } },
        { tag: 'meta', attrs: { name: 'twitter:image:alt', content: socialImageAlt } },
        // Author
        { tag: 'meta', attrs: { name: 'author', content: author.name } },
        // Theme color
        { tag: 'meta', attrs: { name: 'theme-color', content: '#0a6f8c' } },
        // rel="me" identity links (canonical list from jmrp.io)
        { tag: 'link', attrs: { rel: 'me', href: 'https://github.com/jmrplens' } },
        { tag: 'link', attrs: { rel: 'me', href: 'https://www.linkedin.com/in/jmrplens' } },
        { tag: 'link', attrs: { rel: 'me', href: 'https://mstdn.jmrp.io/@jmrplens' } },
        { tag: 'link', attrs: { rel: 'me', href: 'https://scholar.google.com/citations?user=9b0kPaUAAAAJ' } },
        { tag: 'link', attrs: { rel: 'me', href: author.orcid } },
        { tag: 'link', attrs: { rel: 'me', href: 'https://matrix.to/#/@jmrplens:matrix.jmrp.io' } },
        { tag: 'link', attrs: { rel: 'me', href: 'https://keyoxide.org/0A993B268654DBBA52B7E8D3FCF653391E2C91FC' } },
        { tag: 'link', attrs: { rel: 'me', href: 'https://jmrp.io' } },
        // PGP public key
        {
          tag: 'link',
          attrs: {
            rel: 'pgpkey',
            type: 'application/pgp-keys',
            href: 'https://keys.openpgp.org/vks/v1/by-fingerprint/0A993B268654DBBA52B7E8D3FCF653391E2C91FC',
          },
        },
        // Web app manifest
        { tag: 'link', attrs: { rel: 'manifest', href: `${basePath}/manifest.json` } },
        // Icons. The SVG favicon is Starlight's own default (`favicon:
        // '/favicon.svg'`), which emits its link tag itself; repeating it here
        // put two links to the same file in the head. These are the variants
        // the option cannot express, added exactly as the configuration
        // reference recommends: the .ico for clients that still request
        // /favicon.ico by name, and the touch icon for an iOS home screen,
        // which ignores both. The SVG carries its own prefers-color-scheme
        // rule, so the mark lightens itself against a dark browser chrome.
        { tag: 'link', attrs: { rel: 'icon', sizes: '48x48', href: `${basePath}/favicon.ico` } },
        {
          tag: 'link',
          attrs: { rel: 'apple-touch-icon', href: `${basePath}/apple-touch-icon.png` },
        },
        // Ownership proofs for Google Search Console and Bing Webmaster Tools.
        // They were issued for the https://jmrplens.github.io/phonometry/
        // property, which redirects to docs.jmrp.io and from there, as every
        // address of the site published there, to phonometry.dev;
        // a property for the new address that is given a different proof
        // takes it as one more tag here. Both services read them from the
        // property's home page and re-check them later, so they stay. Public
        // by design: neither is a credential.
        {
          tag: 'meta',
          attrs: { name: 'google-site-verification', content: '4Hx_PJ1seU_BgKfWpo_FA7_Hkh7GeYVNrvnvzqCjF0Q' },
        },
        { tag: 'meta', attrs: { name: 'msvalidate.01', content: '7574EB3B44624C239F14920DBC34EE25' } },
        // JSON-LD structured data
        { tag: 'script', attrs: { type: 'application/ld+json' }, content: jsonLd },
      ],
    }),
    // Starlight adds this integration itself unless the site configures it,
    // and its own copy lists every route, the Spanish API pages included,
    // each with an hreflang pair. Those pages are the English reference served
    // as fallback content and name the English page canonical
    // (src/lib/fallback-routes.mjs), and a sitemap should list canonical URLs
    // only, so they are filtered out here. The filter runs before the language
    // alternates are paired, so the English API entries lose their Spanish
    // alternate with it. The i18n option is the one Starlight would pass.
    sitemap({
      i18n: {
        defaultLocale: 'root',
        locales: Object.fromEntries(Object.entries(locales).map(([key, { lang }]) => [key, lang])),
      },
      filter: (page) => !isFallbackRoute(new URL(page).pathname, basePath),
    }),
  ],
});
