/** The rule for an address that is the whole text of its own link (src/lib/shown-address.mjs). */
import assert from 'node:assert/strict';
import test from 'node:test';

import { rehypeShownAddress, shownAddress } from '../src/lib/shown-address.mjs';

test('an address is shown from its host on', () => {
  assert.equal(shownAddress('https://doi.org/10.1121/1.396840'), 'doi.org/10.1121/1.396840');
  assert.equal(shownAddress('http://www.w3.org/TR/audio-eq-cookbook/'), 'www.w3.org/TR/audio-eq-cookbook/');
  assert.equal(shownAddress('HTTPS://doi.org/10.1016/0022-460X(84)90595-9'), 'doi.org/10.1016/0022-460X(84)90595-9');
});

test('a text that says more than an address, or is none, stays as it is written', () => {
  for (const text of ['ISO 5348:2021', 'at https://www.iso.org/', 'https:doi.org', 'ftp://example.org/a', '']) {
    assert.equal(shownAddress(text), text);
  }
});

test('a link keeps where it goes, and only a link is touched', () => {
  const text = (value) => ({ type: 'text', value });
  const element = (tagName, properties, ...children) => ({ type: 'element', tagName, properties, children });
  const href = 'https://doi.org/10.1000/book';
  const link = element('a', { href }, text(href));
  const titled = element('a', { href }, element('em', {}, text('A book')), text(' '));
  const code = element('code', {}, text(href));
  rehypeShownAddress()({ type: 'root', children: [element('p', {}, text(href), link, titled, code)] });
  assert.deepEqual(link, element('a', { href }, text('doi.org/10.1000/book')));
  assert.deepEqual(titled.children[0], element('em', {}, text('A book')));
  assert.deepEqual(code.children, [text(href)]);
});
