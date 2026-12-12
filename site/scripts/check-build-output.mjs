// Fails when the site build printed a warning.
//
// A build that passes says nothing about what it printed on the way, and
// nobody reads a log of a thousand route lines. Three warnings rode in every
// build that way: Astro saying that `markdown.remarkPlugins` and
// `markdown.rehypePlugins` were deprecated, KaTeX saying twice per language
// that it had no metrics for the µ of a formula, which the page then set from
// a fallback font, and Starlight's lookup of a 404 entry the site does not
// have. The first two were ours to fix and went unfixed until an audit read
// the log by hand; the third is printed glued to the end of a route line, so a
// search for lines that start with a warning misses it.
//
// So the docs workflow keeps the build's output, and this reads it for the
// shapes a warning takes there: Astro's logger at its warning level, which
// Vite and every integration log through; a notice that something is
// deprecated, whoever prints it; KaTeX's strict-mode report; and a process
// warning from Node. Each is read from where it starts to the end of its line,
// wherever on the line it starts, and a line two shapes read is one warning.
// A warning the site cannot silence is listed in KNOWN, word for word, with
// the reason; an entry the build no longer prints fails too, so the list
// empties as the fixes land upstream.
//
// Usage: pnpm build 2>&1 | tee build.log
//        node scripts/check-build-output.mjs build.log
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { reporter } from './shared/dist-pages.mjs';

/** The shapes a warning takes in the build's output, each read to the end of its line. */
const WARNINGS = [
	{ kind: "Astro's logger at its warning level", pattern: /\[WARN\][^\n]*/g },
	{ kind: 'a notice that something is deprecated', pattern: /[^\n]*\bdeprecated\b[^\n]*/gi },
	{ kind: 'a deprecation warning', pattern: /[^\n]*\bDeprecationWarning\b[^\n]*/g },
	{ kind: "KaTeX's strict-mode report", pattern: /LaTeX-incompatible input[^\n]*/g },
	{ kind: 'a process warning from Node', pattern: /\(node:\d+\)[^\n]*Warning\b[^\n]*/g },
];

/**
 * Warnings the site cannot silence, each `{ line, why }`: the line as the build
 * prints it from where its shape starts, and the reason. None today.
 */
const KNOWN = [];

/** Colour and style escapes, which a terminal-aware tool may write even into a pipe. */
const ESCAPES = /\x1b\[[0-9;]*m/g;

/**
 * The warnings of a build's output, held to the known ones.
 *
 * @param {string} output What `pnpm build` printed.
 * @param {{line: string, why: string}[]} [known] The warnings it may print, and must.
 * @returns {{unknown: string[], gone: string[]}} The warnings printed and not
 *   known, and the known ones not printed, each as the report lists it.
 */
export function buildWarnings(output, known = KNOWN) {
	const text = output.replace(ESCAPES, '').replace(/\r\n?/g, '\n');
	// One warning per line it is printed on, read from the latest place a shape
	// starts there: a [WARN] glued to the end of a route line is read from its
	// bracket, not from the route.
	const byLine = new Map();
	for (const { kind, pattern } of WARNINGS) {
		for (const match of text.matchAll(pattern)) {
			const lineStart = text.lastIndexOf('\n', match.index) + 1;
			const held = byLine.get(lineStart);
			if (held === undefined || match.index > held.at) {
				byLine.set(lineStart, { at: match.index, kind, line: match[0].trim() });
			}
		}
	}
	const printed = [...byLine.values()];
	return {
		unknown: printed
			.filter(({ line }) => !known.some((entry) => entry.line === line))
			.map(({ kind, line }) => `${kind}: ${line}`),
		gone: known
			.filter((entry) => !printed.some(({ line }) => line === entry.line))
			.map((entry) => `${entry.line} (remove it from KNOWN: ${entry.why})`),
	};
}

const isMain = process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
	const path = process.argv[2];
	if (!path) {
		console.error('usage: node scripts/check-build-output.mjs <build log>');
		process.exit(2);
	}
	if (!existsSync(path)) {
		throw new Error(`no build log at ${path}: tee the output of \`pnpm build\` there first`);
	}
	const output = readFileSync(path, 'utf8');
	const { unknown, gone } = buildWarnings(output);
	const { report, failures } = reporter();
	console.log(`read ${output.split('\n').length} lines of build output in ${path}`);
	report(unknown, 'warning(s) the build printed', 'the build printed no warning but the known ones');
	report(gone, 'known warning(s) the build no longer prints', 'every known warning is still printed');
	console.log(`\n${failures()} failing check(s).`);
	process.exit(failures() ? 1 : 0);
}
