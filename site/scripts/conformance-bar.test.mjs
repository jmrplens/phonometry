// Where the conformance page draws the dot, the window and the expected share
// of each row's bar (src/lib/conformance-bar.mjs).
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  EDGE,
  WINDOW_START,
  barPosition,
  expectedShare,
  expectedShareOfWindowPosition,
  expectedSharePosition,
} from '../src/lib/conformance-bar.mjs';

test('a value at the centre of its window sits in the middle of the bar', () => {
  const { at, clamped } = barPosition({ lower: 0.195, upper: 0.205 }, 0.2);
  assert.ok(Math.abs(at - 50) < 1e-9);
  assert.equal(clamped, '');
});

test('the bounds of the window sit where the band starts and ends', () => {
  assert.equal(barPosition({ lower: -1, upper: 1 }, -1).at, WINDOW_START);
  assert.equal(barPosition({ lower: -1, upper: 1 }, 1).at, 100 - WINDOW_START);
});

test('a value far outside the window is held at the edge, with the side it fell', () => {
  assert.deepEqual(barPosition({ lower: 0, upper: 1 }, 10), { at: 100 - EDGE, clamped: 'hi' });
  assert.deepEqual(barPosition({ lower: 0, upper: 1 }, -10), { at: EDGE, clamped: 'lo' });
});

test('a mask open on one side puts its bound in the middle and the dot on its side', () => {
  const above = barPosition({ lower: 42 }, 52.97);
  assert.equal(above.clamped, '');
  assert.ok(above.at > 50 && above.at < 100 - EDGE);
  const below = barPosition({ upper: 0.05 }, 0.0094);
  assert.ok(below.at < 50 && below.at > EDGE);
  assert.equal(barPosition({ lower: 0 }, 3).at, 95);
});

test('the worst of N exact cells is expected to spend N/(N+1) of its allowance', () => {
  assert.equal(expectedShare(1), 0.5);
  assert.ok(Math.abs(expectedShare(384) - 0.9974) < 1e-4);
  assert.ok(Math.abs(expectedSharePosition(384) - 79.92) < 0.01);
});

test('the expected share sits on the side of the centre the worst cell fell', () => {
  assert.ok(Math.abs(expectedSharePosition(384, -1) - 20.08) < 0.01);
  assert.equal(expectedSharePosition(3, -5e-5), 50 - (50 - WINDOW_START) * 0.75);
  assert.equal(expectedSharePosition(3, 0), expectedSharePosition(3));
});

test('a share of the allowance draws its expected share inside the 0 to 1 window', () => {
  assert.equal(expectedShareOfWindowPosition(1), 50);
  assert.ok(Math.abs(expectedShareOfWindowPosition(384) - 79.84) < 0.01);
  assert.equal(barPosition({ lower: 0, upper: 1 }, 1).at, 100 - WINDOW_START);
});
