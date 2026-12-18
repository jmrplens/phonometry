// The print palette of src/styles/theme.css restates the light theme's
// colours, because a media query cannot borrow the declarations of a
// selector. Nothing else holds the two copies equal: a colour changed in the
// light theme and not under @media print would print a page read in the dark
// theme in the old colour, and a colour the print block leaves out keeps its
// dark value on paper. This reads the three blocks and holds every custom
// property of the light theme, as a page read in the dark theme prints it
// (the dark root with the print block over it), to the value the light theme
// gives it, each `var()` followed to the value it names.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const CSS = readFileSync(new URL('../src/styles/theme.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');

/** The body of the rule a selector opens, from `start` on, to its closing brace. */
function block(selector, start = 0) {
  const at = CSS.indexOf(`${selector} {`, start);
  assert.notEqual(at, -1, `theme.css has no rule ${selector}`);
  const open = CSS.indexOf('{', at);
  let depth = 0;
  for (let i = open; i < CSS.length; i += 1) {
    if (CSS[i] === '{') depth += 1;
    if (CSS[i] === '}' && --depth === 0) return CSS.slice(open + 1, i);
  }
  throw new Error(`theme.css: the rule ${selector} is never closed`);
}

/** The custom properties a rule's body sets, by name. */
function properties(body) {
  return new Map([...body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map(([, name, value]) => [name, value.trim()]));
}

/** A value with every `var(--name)` replaced by what `scope` sets it to, then `fallback`. */
function resolve(value, scope, fallback, seen = new Set()) {
  return value.replace(/var\((--[\w-]+)\)/g, (whole, name) => {
    const named = scope.get(name) ?? fallback.get(name);
    if (named === undefined || seen.has(name)) return whole;
    return resolve(named, scope, fallback, new Set([...seen, name]));
  });
}

test('every colour of the light theme prints as the light theme gives it', () => {
  const dark = properties(block(':root'));
  const light = properties(block(":root[data-theme='light']"));
  const print = properties(block(":root:not([data-theme='light'])", CSS.indexOf('@media print')));
  assert.ok(light.size > 0, 'the light theme sets no custom property');
  assert.ok(print.size > 0, 'the print block sets no custom property');
  // What a page read in the dark theme holds on paper, and what the light
  // theme holds: each the dark root with its own block over it.
  const printed = new Map([...dark, ...print]);
  const lit = new Map([...dark, ...light]);
  const value = (scope, name) => (scope.has(name) ? resolve(scope.get(name), scope, scope).toLowerCase() : 'unset');
  const wrong = [...light.keys()]
    .filter((name) => value(printed, name) !== value(lit, name))
    .map((name) => `${name}: printed ${value(printed, name)}, light ${value(lit, name)}`);
  assert.deepEqual(wrong, []);
});
