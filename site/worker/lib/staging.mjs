// The staging step: a site build becomes the asset directory of the Worker.
//
// The build is what GitHub Pages serves (docs.yml's artifact, or a local
// site/dist), with its files at the root and served under the base path. The
// Worker serves the asset directory from the root of phonometry.dev, so the
// build goes under `<out>/<prefix>/`, beside the three files Static Assets
// reads and never serves: `_headers`, `_redirects` and `.assetsignore`. Every
// check below runs before anything is written, and a problem stops the
// deploy: the limits of the Free plan, a file of the build that would
// shadow a generated one, the pages without a Markdown copy against the
// exclusions the headers and the zone rule are written from, the retired
// addresses against the pages they lead to, the clip hosts against the
// Content-Security-Policy of every page, and every clip's name against its
// bytes and the pages that link it. Beside the pages it writes
// `clip-keys.json`, the clips the build stages, which the prune of the clip
// host reads from the live version.
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

import { DEFAULT_SITE, LEGACY_ORIGINS, SITE_TARGETS, clipBase, mediaOrigins } from '../../src/data/site.mjs';
import { blobId, clipParts } from '../../src/lib/clip-name.mjs';
import { runsWorker } from './worker-paths.mjs';
import { beaconScript } from './beacon.mjs';
import { headersFile, parseHeaders, HEADER_LINE_LIMIT, HEADER_RULE_LIMIT } from './headers.mjs';
import { redirectProblems, redirectsFile } from './redirects.mjs';
import { NOT_FOUND_PAGE } from './rules.mjs';
import { scriptPolicyProblems, withHashedScripts } from './script-policy.mjs';
import { isExcluded } from './twins.mjs';

/** Workers Free: files per Worker version, and bytes per file. */
export const MAX_FILES = 20000;
export const MAX_FILE_BYTES = 25 * 1024 * 1024;

/**
 * Files of the build also served at the root of the host when the build sits
 * under a base path: crawlers read robots.txt only at the root, and agents
 * look for llms.txt there first. Both name absolute URLs, so a copy is right.
 */
export const ROOT_COPIES = Object.freeze(['robots.txt', 'llms.txt']);

/** The files Static Assets reads beside the assets and never serves. */
const CONTROL_FILES = new Set(['_headers', '_redirects', '.assetsignore']);

/**
 * The `.assetsignore` the stage writes: no file whose name starts with a dot is
 * uploaded, except the `.well-known/` folder at the root, which holds the
 * files a client looks for at a fixed address (security.txt, tdmrep.json,
 * gpc.json, traffic-advice). Gitignore syntax, read by wrangler with the
 * `ignore` package: the folder itself is what `.*` matches, so naming it again
 * with `!` brings it and everything under it back.
 */
export const ASSETS_IGNORE = '.*\n!/.well-known/\n';

/**
 * The files of `site/public/` the build lacks. Astro copies the folder into
 * the build as it is, so each of its files is a file of the build, and one
 * missing was dropped on the way: the pages artifact leaves out every name
 * that starts with a dot unless told to keep it, which took `/.well-known/`
 * off phonometry.dev.
 *
 * @param {{path: string}[]} files The files of the build.
 * @param {{path: string}[]} publicFiles The files of `site/public/`.
 * @returns {string[]} One problem per file of `site/public/` the build lacks.
 */
export function publicProblems(files, publicFiles) {
	const built = new Set(files.map(({ path }) => path));
	return publicFiles
		.filter(({ path }) => !built.has(path))
		.map(({ path }) => `${path} is in site/public but not in the build`);
}

/**
 * Every file under a directory.
 *
 * @param {string} root The directory.
 * @returns {{path: string, size: number}[]} Paths relative to it with `/`, sorted.
 */
export function listTree(root) {
	const files = [];
	(function walk(dir) {
		for (const entry of readdirSync(dir, { withFileTypes: true })) {
			const full = join(dir, entry.name);
			if (entry.isDirectory()) walk(full);
			else files.push({ path: relative(root, full).split(sep).join('/'), size: statSync(full).size });
		}
	})(root);
	return files.sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0));
}

/**
 * The limits of the plan and the files the build must not carry.
 *
 * @param {{path: string, size: number}[]} files The build's files.
 * @returns {string[]} One line per problem.
 */
export function treeProblems(files) {
	const problems = [];
	if (files.length > MAX_FILES) problems.push(`${files.length} files, over the ${MAX_FILES} a Workers Free version takes`);
	for (const { path, size } of files) {
		if (size > MAX_FILE_BYTES) problems.push(`${path}: ${size} bytes, over the ${MAX_FILE_BYTES} a static asset takes`);
		if (CONTROL_FILES.has(path.split('/').at(-1))) problems.push(`${path}: the build carries its own, which the generated one would replace`);
	}
	return problems;
}

/** The slash page a build file serves, or null. */
const pageOf = (path, prefix) => {
	if (path === 'index.html') return `${prefix}/`;
	return path.endsWith('/index.html') ? `${prefix}/${path.slice(0, -'index.html'.length)}` : null;
};

/**
 * The slash pages the build serves: every index.html, the retired addresses
 * aside (their stubs are never served, `_redirects` answers first).
 *
 * @param {{path: string}[]} files The build's files.
 * @param {string} prefix The base path.
 * @param {{from: string}[]} pairs The retired addresses.
 * @returns {string[]} The pages, sorted.
 */
export function servedPages(files, prefix, pairs) {
	const retired = new Set(pairs.map(({ from }) => from));
	return files
		.map(({ path }) => pageOf(path, prefix))
		.filter((page) => page !== null && !retired.has(page))
		.sort();
}

/**
 * The served slash pages without a Markdown copy beside them.
 *
 * @param {{path: string}[]} files The build's files.
 * @param {string} prefix The base path.
 * @param {{from: string}[]} pairs The retired addresses.
 * @returns {string[]} The pages, sorted.
 */
export function noTwinPages(files, prefix, pairs) {
	const have = new Set(files.map(({ path }) => `${prefix}/${path}`));
	return servedPages(files, prefix, pairs).filter((page) => !have.has(`${page}index.md`));
}

/**
 * Whether the exclusions describe exactly the pages without a copy.
 *
 * @param {string[]} noTwin From noTwinPages.
 * @param {string[]} pages From servedPages.
 * @param {{pages: string[], subtrees: string[]}} exclusions lib/twins.mjs.
 * @returns {string[]} One line per disagreement.
 */
export function exclusionProblems(noTwin, pages, exclusions) {
	const problems = [];
	const without = new Set(noTwin);
	for (const page of noTwin) {
		if (!isExcluded(page, exclusions)) problems.push(`${page} has no Markdown copy and is not excluded (lib/twins.mjs)`);
	}
	for (const root of exclusions.subtrees) {
		const under = pages.filter((page) => page.startsWith(root));
		if (under.length === 0) problems.push(`no page under ${root}, which is excluded`);
		for (const page of under) if (!without.has(page)) problems.push(`${page} has a Markdown copy but is excluded (lib/twins.mjs)`);
	}
	for (const page of exclusions.pages) {
		if (!without.has(page)) problems.push(`${page} has a Markdown copy, or no page, but is excluded (lib/twins.mjs)`);
	}
	return problems;
}

/** The origin this Worker serves: the zone the routes of wrangler.jsonc name. */
export const SERVED_ORIGIN = 'https://phonometry.dev';

/**
 * The canonical site: the origin of the target a build with PHONOMETRY_SITE
 * unset is made for (src/data/site-targets.json).
 */
export const CANONICAL_ORIGIN = SITE_TARGETS[DEFAULT_SITE].siteUrl;

/**
 * Whether the staged build drops the noindex every response carries: exactly
 * when the build names the host it is served on as canonical and that host is
 * the canonical site. A build made for another host stays noindex wherever it
 * is served, so a copy never competes with its canonical; so does a build made
 * for this host while another host is the canonical site, since it is a second
 * copy of that site under another name. Once this host is the canonical site,
 * a build made for it is the site, and a forgotten flag cannot ship it telling
 * crawlers not to index it.
 *
 * @param {string | null} built The origin the build names as canonical (buildOrigin), null when it names none.
 * @param {boolean} asked Whether --indexable was passed, which now only states what is expected.
 * @param {string} canonical The canonical site's origin (CANONICAL_ORIGIN).
 * @returns {boolean} True when the noindex goes.
 * @throws {Error} When --indexable is passed for a build that would stay noindex.
 */
export function indexableBuild(built, asked, canonical) {
	if (asked && built !== SERVED_ORIGIN) {
		throw new Error(
			`--indexable is refused: the build names ${built ?? 'no canonical origin'} as canonical, not ${SERVED_ORIGIN}, ` +
				'and served here without the noindex it would compete with the site it names',
		);
	}
	if (asked && canonical !== SERVED_ORIGIN) {
		throw new Error(
			`--indexable is refused: the canonical site is ${canonical}, not ${SERVED_ORIGIN} ` +
				'(the default target of site-targets.json), and served here without the noindex this build would compete with it',
		);
	}
	return built === SERVED_ORIGIN && canonical === SERVED_ORIGIN;
}

/**
 * The origin the build names as canonical on its home page.
 *
 * @param {string} root The build.
 * @param {string} prefix The base path.
 * @returns {string} `https://host`.
 */
export function buildOrigin(root, prefix) {
	const html = readFileSync(join(root, 'index.html'), 'utf8');
	const href = /<link rel="canonical" href="([^"]+)"/.exec(html)?.[1];
	if (!href) throw new Error('the home page names no canonical URL');
	const url = new URL(href);
	if (url.pathname !== `${prefix}/`) throw new Error(`the home page canonical ${href} is not under ${prefix}/`);
	return url.origin;
}

/**
 * The pages whose own Content-Security-Policy would block a clip host.
 *
 * Every page carries a meta policy, and a browser enforces it beside the
 * header, holding the address a clip is redirected to to both. A build made
 * before a clip host was added to `mediaOrigins` would play no clip on the
 * preview, so it is refused here. Pages with no meta policy (the stubs of
 * retired addresses) load no media and are skipped; the home must have one.
 *
 * @param {string} root The build.
 * @param {{path: string}[]} files The build's files.
 * @param {readonly string[]} origins The clip hosts (mediaOrigins).
 * @returns {string[]} One line per page that blocks one, at most ten and a count.
 */
export function mediaPolicyProblems(root, files, origins) {
	const blocked = [];
	let homeHasPolicy = false;
	for (const { path } of files) {
		if (!path.endsWith('.html')) continue;
		const html = readFileSync(join(root, path), 'utf8');
		const content = /<meta http-equiv="Content-Security-Policy" content="([^"]*)"/i.exec(html)?.[1];
		if (content === undefined) continue;
		if (path === 'index.html') homeHasPolicy = true;
		const directives = new Map(
			content
				.split(';')
				.map((part) => part.trim().split(/\s+/))
				.filter(([name]) => name)
				.map(([name, ...sources]) => [name.toLowerCase(), sources]),
		);
		const sources = directives.get('media-src') ?? directives.get('default-src') ?? [];
		const missing = origins.filter((origin) => !sources.includes(origin));
		if (missing.length > 0) blocked.push(`${path}: media-src does not allow ${missing.join(' ')}`);
	}
	const problems = blocked.slice(0, 10);
	if (blocked.length > 10) problems.push(`and ${blocked.length - 10} more pages whose media-src blocks a clip host`);
	if (!homeHasPolicy) problems.push('the home page carries no Content-Security-Policy meta tag');
	return problems;
}

/**
 * The file the stage writes beside the pages, at the base path, naming the
 * clips the build stages: the keys its deploy uploads to the clip host, and
 * every key its pages link. Static Assets serves it with the version, so it
 * is the one record of which keys the live version needs, however it went
 * live (a deploy, a dispatch that puts an earlier build back, `wrangler
 * rollback`), and scripts/prune-clip-host.mjs keeps every key it names.
 */
export const CLIP_KEYS_FILE = 'clip-keys.json';

/** A clip of the build: a `.webm` directly under `media/`. */
const isStagedClip = (path) => /^media\/[^/]+\.webm$/.test(path);

/**
 * The clips whose name is not the one their bytes give. The deploy uploads
 * each clip to the clip host under its staged name and never writes a name
 * twice (scripts/upload-clips.mjs), so a name has to be content-addressed,
 * `<stem>.<16 hex>.webm` with the hex the start of the clip's git blob id
 * (src/lib/clip-name.mjs), computed here again from the bytes staged: a flat
 * name would be the key a render for an unmerged pull request overwrites,
 * and a build staged from bytes that are not the ones published
 * (PHONOMETRY_UNPUBLISHED_CLIPS) would upload them under another clip's key.
 *
 * @param {string} root The build.
 * @param {{path: string}[]} files The build's files.
 * @returns {string[]} One line per clip.
 */
export function clipNameProblems(root, files) {
	const problems = [];
	for (const { path } of files) {
		if (!isStagedClip(path)) continue;
		const parts = clipParts(path.slice('media/'.length));
		if (!parts) {
			problems.push(`${path} is not named <stem>.<16 hex>.webm: the clip host keeps one key per content, never a name written twice`);
			continue;
		}
		const actual = blobId(readFileSync(join(root, path))).slice(0, parts.hash.length);
		if (actual !== parts.hash) problems.push(`${path}: its bytes hash to ${actual}, not the ${parts.hash} its name carries`);
	}
	return problems;
}

/** A URL, or a path from the root, to a WebM in a page, a Markdown copy or an llms file. */
const WEBM_LINK = /(?:https?:\/\/[^\s"'()<>/?#]+)?\/[^\s"'()<>?#]*\.webm/g;

/**
 * A run of the characters a link is made of, from its start to its last
 * `.webm`. No link crosses the characters it stops at, so WEBM_LINK finds in
 * the runs what it finds in the whole text, and the lookbehind lets a run
 * start only where one can: WEBM_LINK on its own goes back over every slash
 * of a long run, and a data URI of `/` runs to tens of kilobytes.
 */
const WEBM_RUN = /(?<![^\s"'()<>?#])[^\s"'()<>?#]*\.webm/g;

/**
 * The hosts whose `/media/` addresses the zone rule sends to the clip host,
 * the legacy ones through their redirect. The rule reads the host and the
 * path, never the scheme, so an `http:` address of these hosts is ours too.
 */
const OUR_HOSTS = new Set([SERVED_ORIGIN, ...Object.values(SITE_TARGETS).map(({ siteUrl }) => siteUrl), ...LEGACY_ORIGINS.map(({ siteUrl }) => siteUrl)].map((origin) => new URL(origin).host));

/** The clip host, whose keys are the clips' names, under either scheme. */
const CLIP_HOST = new URL(clipBase);

/**
 * The staged clip a link asks for: a `/media/` address of this site or of a
 * legacy origin, under any base path, or the clip host's own address, which
 * is the zone rule's target; `http:`, `https:` in any case, or no scheme. Undefined for a WebM of another site, which the
 * build need not hold, and for text that only looks like a URL.
 *
 * @param {string} link As WEBM_LINK finds it.
 * @returns {string | undefined} The clip's name.
 */
function linkedClip(link) {
	let url;
	try {
		url = new URL(link, SERVED_ORIGIN);
	} catch {
		return undefined;
	}
	if (url.host === CLIP_HOST.host) return url.pathname.startsWith(CLIP_HOST.pathname) ? url.pathname.slice(CLIP_HOST.pathname.length) : undefined;
	return OUR_HOSTS.has(url.host) ? /\/media\/([^/]+\.webm)$/.exec(url.pathname)?.[1] : undefined;
}

/**
 * The clips a page, a Markdown copy or an llms file links that the build does
 * not hold: the zone rule would send them to a key the deploy never uploaded.
 *
 * @param {string} root The build.
 * @param {{path: string}[]} files The build's files.
 * @returns {string[]} One line per clip, with the first file that links it.
 */
export function clipLinkProblems(root, files) {
	const staged = new Set(files.filter(({ path }) => isStagedClip(path)).map(({ path }) => path.slice('media/'.length)));
	const missing = new Map();
	for (const { path } of files) {
		if (!/\.(?:html|md|txt)$/.test(path)) continue;
		const text = readFileSync(join(root, path), 'utf8');
		if (!text.includes('.webm')) continue;
		for (const [run] of text.matchAll(WEBM_RUN)) {
			for (const [link] of run.matchAll(WEBM_LINK)) {
				const name = linkedClip(link);
				if (name && !staged.has(name) && !missing.has(name)) missing.set(name, path);
			}
		}
	}
	return [...missing].sort(([a], [b]) => a.localeCompare(b)).map(([name, path]) => `${path} links /media/${name}, which the build does not hold`);
}

/**
 * The staged files a run_worker_first pattern would catch: the Worker would
 * answer there instead of the file, and once the quota is spent the answer
 * would be a 429. Only the beacon runs code (lib/worker-paths.mjs), so no
 * file may stand at its path. Root copies are checked at their root address
 * too.
 *
 * @param {{path: string}[]} files The build's files.
 * @param {string} prefix The base path.
 * @param {string[]} rootCopies The files also served at the root.
 * @returns {string[]} One line per file.
 */
export function workerPathProblems(files, prefix, rootCopies = []) {
	const served = [...files.map(({ path }) => `${prefix}/${path}`), ...rootCopies.map((name) => `/${name}`)];
	return served.filter((path) => runsWorker(path)).map((path) => `${path} would run the Worker instead of being served as a file (lib/worker-paths.mjs)`);
}

/**
 * What the trailing-slash rule (lib/rules.mjs) takes for granted of the
 * build. It sends every GET of an address with no slash at its end and no dot
 * anywhere to the same address with a slash, so it reads each file the way
 * the rule does, by its whole served address: a file whose address holds no
 * dot would be sent away from itself to an address that answers 404 (one
 * without an extension under a folder with a dot, as `.well-known/` holds,
 * is no address the rule reads), and a page whose address without its slash
 * holds a dot would be left out of the rule and keep the asset server's 307.
 * The files Static Assets reads and never serves (`_headers`, `_redirects`)
 * are no addresses and pass. A page served flat, an `.html` file not named
 * `index.html`, is answered by the asset server at its address without a
 * slash, where the rule would send it on to the address with one, which the
 * asset server sends back: a loop. The not-found page is the one the rule
 * leaves alone, and the only one a build may hold.
 *
 * @param {{path: string}[]} files The build's files.
 * @param {string} prefix The base path.
 * @returns {string[]} One line per file.
 */
export function slashRuleProblems(files, prefix) {
	const problems = [];
	for (const { path } of files) {
		const served = `${prefix}/${path}`;
		if (!served.includes('.') && !CONTROL_FILES.has(path.split('/').at(-1))) {
			problems.push(`${served} has no dot in its address: the trailing-slash rule (lib/rules.mjs) would send it to ${served}/, which answers 404`);
		}
		const name = path.split('/').at(-1);
		if (name.endsWith('.html') && name !== 'index.html' && path !== `${NOT_FOUND_PAGE}.html`) {
			const flat = served.slice(0, -'.html'.length);
			problems.push(`${served} is a page served flat, at ${flat}: the trailing-slash rule (lib/rules.mjs) would send ${flat} to ${flat}/, which the asset server sends back, a loop`);
		}
		const page = pageOf(path, prefix);
		if (page !== null && page.slice(0, -1).includes('.')) {
			problems.push(`${page} is a page under a folder whose name holds a dot: the trailing-slash rule (lib/rules.mjs) leaves ${page.slice(0, -1)} to the asset server's 307`);
		}
	}
	return problems;
}

/** A closing body tag, in any case. */
const BODY_END = /<\/body>/gi;

/**
 * A page with the beacon script put right before its one closing body tag.
 *
 * @param {string} html The page.
 * @param {boolean} notFound Whether it is a 404 page (the beacon reports status 404).
 * @returns {string} The page with the script.
 * @throws {Error} When the page has no closing body tag, or more than one.
 */
export function withBeacon(html, notFound) {
	const ends = html.match(BODY_END)?.length ?? 0;
	if (ends !== 1) throw new Error(`${ends} closing body tags, the beacon needs exactly one`);
	return html.replace(BODY_END, (tag) => `${beaconScript(notFound)}${tag}`);
}

/**
 * The HTML files the beacon cannot go into: every page of the build must have
 * exactly one closing body tag, or the staging stops before writing.
 *
 * @param {string} root The build.
 * @param {{path: string}[]} files The build's files.
 * @returns {string[]} One line per file.
 */
export function beaconProblems(root, files) {
	const problems = [];
	for (const { path } of files) {
		if (!path.endsWith('.html')) continue;
		const ends = readFileSync(join(root, path), 'utf8').match(BODY_END)?.length ?? 0;
		if (ends !== 1) problems.push(`${path}: ${ends} closing body tags, the beacon needs exactly one`);
	}
	return problems;
}

/**
 * Checks a build and, unless checkOnly, writes the asset directory.
 *
 * @param {object} options
 * @param {string} options.from The build.
 * @param {string} options.out The asset directory to create; it must not exist.
 * @param {string} options.prefix The base path the build was made for.
 * @param {string} options.origin The origin the build was made for (its site URL).
 * @param {{from: string, to: string}[]} options.pairs The retired addresses (redirectPairs()).
 * @param {{pages: string[], subtrees: string[]}} options.exclusions Pages without a copy.
 * @param {boolean} options.indexable Whether the noindex goes.
 * @param {boolean} [options.beacon] Put the beacon script into every staged page (the
 *   staged copy only: the build is read, never written).
 * @param {boolean} [options.checkOnly] Check, and write nothing.
 * @param {{path: string}[]} [options.publicFiles] The files of `site/public/`, each of
 *   which the build must hold.
 * @returns {{problems: string[], files: number, redirects: number, headerRules: number, beaconPages: number}} What was found.
 */
export function stage({
	from,
	out,
	prefix,
	origin,
	pairs,
	exclusions,
	indexable,
	beacon = false,
	checkOnly = false,
	publicFiles = [],
}) {
	if (!checkOnly && existsSync(out)) throw new Error(`${out} already exists; staging writes a fresh directory`);
	const files = listTree(from);
	const problems = treeProblems(files);
	problems.push(...publicProblems(files, publicFiles));
	let built = null;
	try {
		built = buildOrigin(from, prefix);
	} catch (error) {
		problems.push(error.message);
	}
	if (built !== null && built !== origin) problems.push(`the build was built for ${built}, not ${origin}`);
	problems.push(...exclusionProblems(noTwinPages(files, prefix, pairs), servedPages(files, prefix, pairs), exclusions));
	problems.push(...mediaPolicyProblems(from, files, mediaOrigins));
	problems.push(...clipNameProblems(from, files), ...clipLinkProblems(from, files));
	// Anything at that name, a directory with or without files under it included.
	if (existsSync(join(from, CLIP_KEYS_FILE))) problems.push(`the build holds ${CLIP_KEYS_FILE}, the name the stage writes its clips under`);
	const have = new Set(files.map(({ path }) => `${prefix}/${path}`));
	problems.push(...redirectProblems(pairs, { exists: (to) => have.has(to.endsWith('/') ? `${to}index.html` : to) }));
	const headers = headersFile({ prefix, origin, exclusions, indexable });
	const rules = parseHeaders(headers).length;
	if (rules > HEADER_RULE_LIMIT) problems.push(`_headers has ${rules} rules, over the ${HEADER_RULE_LIMIT}`);
	for (const line of headers.split('\n')) {
		if (line.length > HEADER_LINE_LIMIT) problems.push(`_headers line over ${HEADER_LINE_LIMIT} characters: ${line.slice(0, 40)}`);
	}
	if (beacon) problems.push(...beaconProblems(from, files));
	problems.push(...scriptPolicyProblems((path) => readFileSync(join(from, path), 'utf8'), files));
	const rootCopies = prefix === '' ? [] : ['404.html', ...ROOT_COPIES].filter((name) => have.has(`${prefix}/${name}`));
	// The root copies, and the record of the clips the stage writes under the base path.
	const extra = rootCopies.length + 1;
	problems.push(...workerPathProblems(files, prefix, rootCopies));
	problems.push(...slashRuleProblems(files, prefix));
	if (files.length + extra > MAX_FILES) problems.push(`${files.length + extra} files once staged, over the ${MAX_FILES}`);
	const pages = files.filter(({ path }) => path.endsWith('.html'));
	const report = { problems, files: files.length + extra, redirects: pairs.length, headerRules: rules, beaconPages: beacon ? pages.length : 0 };
	if (checkOnly || problems.length > 0) return report;

	const site = join(out, ...prefix.split('/').filter(Boolean));
	mkdirSync(site, { recursive: true });
	cpSync(from, site, { recursive: true });
	// The beacon goes into the copies, after they are made, so the build
	// (the artifact docs.yml uploaded) is never written; the root copies
	// below are taken from the staged pages. The script hashes come last: the
	// beacon is one of the scripts they allow.
	for (const { path } of pages) {
		const file = join(site, path);
		const html = readFileSync(file, 'utf8');
		writeFileSync(file, withHashedScripts(beacon ? withBeacon(html, path.split('/').at(-1) === '404.html') : html));
	}
	// Outside the base path the nearest 404.html is the root's, so the site's
	// own page answers there too (not_found_handling: "404-page"); robots.txt
	// and llms.txt answer at the root as well.
	for (const name of rootCopies) cpSync(join(site, name), join(out, name));
	writeFileSync(join(out, '_headers'), headers);
	writeFileSync(join(out, '_redirects'), redirectsFile(pairs));
	writeFileSync(join(out, '.assetsignore'), ASSETS_IGNORE);
	const clips = files.filter(({ path }) => isStagedClip(path)).map(({ path }) => path.slice('media/'.length)).sort();
	writeFileSync(join(site, CLIP_KEYS_FILE), `${JSON.stringify({ clips })}\n`);
	return report;
}
