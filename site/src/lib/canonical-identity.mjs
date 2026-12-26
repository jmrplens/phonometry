/**
 * The author's identity document, read where it is published.
 *
 * The host answers a 5xx or drops a connection now and then, and one such
 * answer is not the document being gone, so a request that may do better on a
 * second try is made again, after a wait that doubles. An answer that would be
 * the same every time is not: an address with nothing at it, or a document
 * that is not the Person node. Either way a build that ends up without the
 * document fails, since the site publishes the canonical identity or it does
 * not build.
 *
 * @module
 */

/** How often the document is asked for before the build gives up on it. */
export const ATTEMPTS = 4;

/** The wait before the second request, in milliseconds; each later one is twice the one before. */
export const FIRST_WAIT_MS = 2000;

const TIMEOUT_MS = 10_000;

/** An answer that a second request would not change. */
class FinalError extends Error {}

const personIn = (document) => {
  // Parsing is not verifying: an error page can be valid JSON, and so is
  // `{}`. Without this, a document that parsed but is not the Person node
  // was spliced into the graph verbatim, leaving an entity with no `@id`
  // and no `@type`. The shape is checked, not the id: hard-coding the
  // canonical id here would put back the copy this arrangement removed.
  const id = document?.['@id'];
  if (document?.['@type'] !== 'Person' || typeof id !== 'string' || !id) {
    throw new FinalError(
      `the document is not a Person node (@type=${JSON.stringify(document?.['@type'])}, @id=${JSON.stringify(id)})`,
    );
  }
  return document;
};

const askOnce = async (url, request) => {
  const response = await request(url, { signal: AbortSignal.timeout(TIMEOUT_MS) });
  if (response.ok) return personIn(await response.json());
  const passing = response.status >= 500 || response.status === 429 || response.status === 408;
  throw new (passing ? Error : FinalError)(`HTTP ${response.status}`);
};

/**
 * @param {string} url The address the document is published at.
 * @param {{ request?: typeof fetch, wait?: (ms: number) => Promise<void> }} [how]
 *   What makes the request and what waits between two, for the tests.
 * @returns {Promise<Record<string, unknown>>} The Person node, as published.
 */
export async function canonicalPersonAt(
  url,
  { request = fetch, wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms)) } = {},
) {
  for (let attempt = 1; ; attempt += 1) {
    try {
      return await askOnce(url, request);
    } catch (error) {
      if (error instanceof FinalError || attempt === ATTEMPTS) {
        const times = attempt === 1 ? '' : ` after ${attempt} requests`;
        throw new Error(
          `[identity] Canonical Person entity unusable${times}: ${error.message}. The build stops here on ` +
            'purpose: this site publishes the canonical identity or it does not build.',
          { cause: error },
        );
      }
      await wait(FIRST_WAIT_MS * 2 ** (attempt - 1));
    }
  }
}
