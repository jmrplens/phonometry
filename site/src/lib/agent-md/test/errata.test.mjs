/** A copy states `Errata:` and `Used-by:` exactly where its page shows the line that joins it to the errata registry, with the same links. */
import assert from 'node:assert/strict';
import { join } from 'node:path';
import { test } from 'node:test';

import { siteUrl } from '../../../data/site.mjs';
import { errataProvider } from '../errata.mjs';
import { pageMarkdown } from '../page.mjs';
import { loadRegistry } from '../registry.mjs';
import { CONTENT_DIR } from '../render.mjs';

const registry = await loadRegistry();
const errata = errataProvider();
const copy = async (/** @type {string[]} */ ...path) => (await pageMarkdown(join(CONTENT_DIR, ...path), { registry, errata })).markdown;
/** The addresses of one header line of a copy. */
const addresses = (/** @type {string} */ markdown, /** @type {string} */ key) =>
  [...(new RegExp(`^${key}: (.*)$`, 'mu').exec(markdown)?.[1] ?? '').matchAll(/<([^>]+)>/gu)].map((match) => match[1]);

test('the copy of a guide links the registry page of each document it implements that has recorded errata, in its own language', async () => {
  for (const prefix of ['', 'es/']) {
    const guide = errata(`${prefix}buildings/insulation/insulation-ratings`);
    assert.ok(guide?.errata?.some((work) => work.url === `${siteUrl}/${prefix}reference/errata/iso-717/`), `${prefix || 'en'}: ISO 717`);
    assert.equal(guide.usedBy, undefined, 'a guide is no page of the registry');
    const markdown = await copy(...prefix.split('/').filter(Boolean), 'buildings', 'insulation', 'insulation-ratings.mdx');
    assert.deepEqual(addresses(markdown, 'Errata'), guide.errata.map((work) => work.url));
    assert.deepEqual(addresses(markdown, 'Used-by'), []);
  }
});

test('the copy of an errata page links the pages that use its document, and each of them links it back', async () => {
  for (const prefix of ['', 'es/']) {
    const page = errata(`${prefix}reference/errata/iso-717`);
    assert.ok(page?.usedBy?.length, `${prefix || 'en'}: ISO 717 is used`);
    assert.equal(page.errata, undefined, 'an errata page implements nothing');
    const markdown = await copy(...prefix.split('/').filter(Boolean), 'reference', 'errata', 'iso-717.md');
    assert.deepEqual(addresses(markdown, 'Used-by'), page.usedBy.map((one) => one.url));
    for (const { url } of page.usedBy) {
      const back = errata(new URL(url).pathname.replace(/^\/|\/$/gu, ''));
      assert.ok(back?.errata?.some((work) => work.url === `${siteUrl}/${prefix}reference/errata/iso-717/`), `${url} links ISO 717 back`);
    }
  }
});

test('a page with nothing to join says nothing', async () => {
  assert.equal(errata('start/about'), undefined);
  assert.equal(errata('reference/errata/not-errata'), undefined);
  assert.doesNotMatch(await copy('start', 'about.md'), /^(?:Errata|Used-by):/mu);
});
