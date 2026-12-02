// The inline scripts of phonometry.dev, allowed by hash instead of all of them.
//
// Every page carries two policies, the header of `_headers` and the meta tag
// of site/astro.config.mjs, and a browser enforces both. Both are written
// before the scripts of a page are known, so both say 'unsafe-inline': a
// static site cannot mint a nonce per response, and the theme bootstrap and
// the islands are inline by design. The staging is where a page is final (the
// beacon goes in there), so there the meta policy trades 'unsafe-inline' in
// its script-src for the hashes of the page's own inline scripts, and a script
// injected later does not run. The header keeps 'unsafe-inline': per page it
// cannot differ, and the stricter of the two decides.
//
// An inline event handler or a javascript: link would be blocked, so the
// staging refuses a page with one. JSON-LD is a data block, never run and never
// governed. A blocked script fails in the console and nowhere else: after a
// Starlight or Pagefind update, look at a page, search, the theme and language
// selects and a copy button in a real browser.
import { createHash } from 'node:crypto';

// A <script> of any other type is a data block: never run, never governed.
const EXECUTABLE_TYPES = new Set([
	'',
	'module',
	'importmap',
	'speculationrules',
	'text/javascript',
	'application/javascript',
	'application/ecmascript',
	'text/ecmascript',
]);

// "</script foo>" closes the element too.
const SCRIPT = /<script\b([^>]*)>([\s\S]*?)<\/script\b[^>]*>/gi;
// A comment, a whole script element or one start tag, whichever comes first:
// quoted values may hold a ">", and neither a comment nor a script holds tags.
const MARKUP =
	/<!--[\s\S]*?--!?>|<script\b[^>]*>[\s\S]*?<\/script\b[^>]*>|<[a-z][a-z0-9-]*(?:\s+(?:"[^"]*"|'[^']*'|[^"'>])*)?>/gi;
const HANDLER = /\son[a-z]+\s*=/i;
const JS_URL = /\s(?:href|src|action|formaction)\s*=\s*["']?\s*javascript:/i;

/**
 * The hash source of every inline script the browser would run, hashed as it
 * sits between the tags: a script element is raw text.
 * @param {string} html
 * @returns {string[]} sorted, without repeats
 */
export function inlineScriptHashes(html) {
	const hashes = new Set();
	for (const [, attrs, body] of html.matchAll(SCRIPT)) {
		if (/\ssrc\s*=/i.test(attrs)) continue;
		const type = (/\btype\s*=\s*["']?([^"'\s>]*)/i.exec(attrs)?.[1] ?? '')
			.split(';')[0]
			.trim()
			.toLowerCase();
		if (!EXECUTABLE_TYPES.has(type)) continue;
		const digest = createHash('sha256').update(body, 'utf8').digest('base64');
		hashes.add(`'sha256-${digest}'`);
	}
	return [...hashes].sort();
}

/**
 * The start tags that run code a hash cannot allow.
 * @param {string} html
 * @returns {string[]}
 */
export function inlineHandlers(html) {
	return (html.match(MARKUP) ?? []).filter((tag) => {
		if (/^<(?:!--|script\b)/i.test(tag)) return false;
		if (JS_URL.test(tag)) return true;
		// Outside quoted values: an alt text may say anything.
		return HANDLER.test(tag.replace(/"[^"]*"|'[^']*'/g, '""'));
	});
}

const META_CSP = /(<meta\s+http-equiv=["']?content-security-policy["']?\s+content=")([^"]*)(")/i;
const SCRIPT_SRC = /\bscript-src\s[^;]*/i;
const UNSAFE_INLINE = "'unsafe-inline'";

/** A policy as written in an attribute, its quotes unescaped. */
const unescaped = (policy) => policy.replaceAll('&#39;', "'");

/**
 * Whether a page's meta policy allows every inline script.
 *
 * @param {string} html The page.
 * @returns {boolean} False too for a page with no meta policy (a redirect stub).
 */
export function allowsEveryInlineScript(html) {
	const scriptSrc = SCRIPT_SRC.exec(unescaped(META_CSP.exec(html)?.[2] ?? ''))?.[0] ?? '';
	return scriptSrc.includes(UNSAFE_INLINE);
}

/**
 * The page with its own inline scripts allowed by hash, or as it came when its
 * policy does not allow every inline script.
 *
 * @param {string} html The page, with everything that will be served in it.
 * @returns {string} The page.
 * @throws {Error} When the policy would block something of the page, or comes after a script.
 */
export function withHashedScripts(html) {
	if (!allowsEveryInlineScript(html)) return html;
	const [handler] = inlineHandlers(html);
	if (handler) throw new Error(`the script policy would block ${handler.slice(0, 120)}`);
	const meta = META_CSP.exec(html);
	if (/<script\b/i.test(html.slice(0, meta.index))) throw new Error('a script comes before the meta policy, which cannot reach it');
	const hashes = inlineScriptHashes(html).join(' ');
	// With no inline script of its own the page allows none.
	const policy = unescaped(meta[2]).replace(SCRIPT_SRC, (directive) => directive.replace(UNSAFE_INLINE, hashes).replace(/\s+/g, ' ').trim());
	return html.slice(0, meta.index) + meta[1] + policy + meta[3] + html.slice(meta.index + meta[0].length);
}

/**
 * The pages whose scripts cannot be allowed by hash.
 *
 * @param {(path: string) => string} read Reads a page of the build.
 * @param {{path: string}[]} files The build's files.
 * @returns {string[]} One line per page, at most ten and a count.
 */
export function scriptPolicyProblems(read, files) {
	const problems = [];
	for (const { path } of files) {
		if (!path.endsWith('.html')) continue;
		try {
			withHashedScripts(read(path));
		} catch (error) {
			problems.push(`${path}: ${error.message}`);
		}
	}
	return problems.length > 10 ? [...problems.slice(0, 10), `and ${problems.length - 10} more pages`] : problems;
}
