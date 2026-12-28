// The build reads the author's identity from the host that publishes it. One
// 503 used to stop it; these hold what is asked again, what is not, and that a
// build without the document still fails.
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ATTEMPTS, canonicalPersonAt, FIRST_WAIT_MS } from '../src/lib/canonical-identity.mjs';

const PERSON = { '@context': 'https://schema.org', '@type': 'Person', '@id': 'https://example.org/#person' };
const answer = (status, body = '') => new Response(body, { status });
const document = (value) => answer(200, JSON.stringify(value));

/** Answers in turn, the last one again and again; counts the requests and keeps the waits. */
const host = (...answers) => {
  const seen = { requests: 0, waits: [] };
  const request = async () => {
    const next = answers[Math.min(seen.requests, answers.length - 1)];
    seen.requests += 1;
    return next();
  };
  const wait = async (ms) => void seen.waits.push(ms);
  return { seen, how: { request, wait } };
};
const refused = () => Promise.reject(new TypeError('fetch failed'));

test('the document is read with one request when the host answers', async () => {
  const { seen, how } = host(() => document(PERSON));
  assert.deepEqual(await canonicalPersonAt('https://example.org/p', how), PERSON);
  assert.deepEqual(seen, { requests: 1, waits: [] });
});

for (const [name, failure] of [
  ['a 503', () => answer(503)],
  ['a 429', () => answer(429)],
  ['a 408', () => answer(408)],
  ['a dropped connection', refused],
  ['a body cut off on the way', () => answer(200, '{"@type": "Per')],
]) {
  test(`${name} is asked again, and the build reads the document that follows`, async () => {
    const { seen, how } = host(failure, failure, () => document(PERSON));
    assert.deepEqual(await canonicalPersonAt('https://example.org/p', how), PERSON);
    assert.deepEqual(seen, { requests: 3, waits: [FIRST_WAIT_MS, 2 * FIRST_WAIT_MS] });
  });
}

test('a host that never answers stops the build, saying how often it was asked', async () => {
  const { seen, how } = host(() => answer(503));
  await assert.rejects(canonicalPersonAt('https://example.org/p', how), {
    message: new RegExp(`unusable after ${ATTEMPTS} requests: HTTP 503\\. The build stops here on purpose`),
  });
  assert.equal(seen.requests, ATTEMPTS);
  assert.equal(seen.waits.length, ATTEMPTS - 1);
});

for (const [name, final, said] of [
  ['an address with nothing at it', () => answer(404), /unusable: HTTP 404\./],
  ['a document that is no Person', () => document({ '@type': 'Organization', '@id': 'x' }), /unusable: the document is not a Person node \(@type="Organization"/],
  ['a Person with no id', () => document({ '@type': 'Person' }), /unusable: the document is not a Person node .*@id=undefined/],
  ['an empty object', () => document({}), /unusable: the document is not a Person node/],
]) {
  test(`${name} stops the build at once`, async () => {
    const { seen, how } = host(final);
    await assert.rejects(canonicalPersonAt('https://example.org/p', how), { message: said });
    assert.deepEqual(seen, { requests: 1, waits: [] });
  });
}
