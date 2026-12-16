/**
 * Where the conformance page draws a row's bar: the accepted window, its
 * centre, the computed value and, for the worst of N printed cells, the share
 * N exact cells are expected to spend.
 *
 * The bar is CSS alone (src/components/Conformance.astro): one element whose
 * layered backgrounds draw a band over the middle three fifths, a line at its
 * centre and a dot at `--v`. So the only number a row carries is where its
 * dot sits, and this module is where that number is computed, at build time,
 * from the range docs/conformance.json gives the row.
 */

/** Where the window starts on the bar, in percent; it ends as far from the other edge. */
export const WINDOW_START = 20;

/** The nearest a dot comes to an edge of the bar, in percent, before it is held there. */
export const EDGE = 2;

/**
 * The share of its allowance the worst of N printed cells is expected to
 * spend where the library is exact: each cell's rounding error is spread
 * evenly over its half unit, and the largest of N such shares has the mean
 * N/(N+1). The same figure as `expected_share` of
 * scripts/conformance/metrics.py.
 *
 * @param {number} cells  How many cells the worst is taken over.
 * @returns {number}
 */
export const expectedShare = (cells) => cells / (cells + 1);

/**
 * Where on the bar a value sits, in percent of its width, and whether it had
 * to be held at an edge.
 *
 * A window with two bounds always spans the middle three fifths, so its
 * centre is the middle of the bar. A mask open on one side puts its bound in
 * the middle, and the dot on the side the value falls, as far out as its
 * distance from the bound is against the larger of that distance and the
 * bound itself.
 *
 * @param {{ lower?: number, upper?: number }} range  The window.
 * @param {number} value  The point judged.
 * @returns {{ at: number, clamped: '' | 'lo' | 'hi' }}
 */
export function barPosition(range, value) {
  const { lower, upper } = range;
  let at;
  if (lower !== undefined && upper !== undefined) {
    at = WINDOW_START + ((100 - 2 * WINDOW_START) * (value - lower)) / (upper - lower);
  } else {
    const bound = /** @type {number} */ (lower ?? upper);
    const scale = Math.max(Math.abs(value - bound), Math.abs(bound)) || 1;
    at = 50 + (45 * (value - bound)) / scale;
  }
  const clamped = at < EDGE ? 'lo' : at > 100 - EDGE ? 'hi' : '';
  return { at: Math.min(100 - EDGE, Math.max(EDGE, at)), clamped };
}

/**
 * Where the expected share of the worst of N cells sits on the bar: that
 * share of the half width out from the centre, on the side of the centre the
 * row's own worst cell fell, so the line and the dot it is read against are
 * on one side.
 *
 * @param {number} cells
 * @param {number} [side]  1 where the worst cell lies at or above the centre, -1 below.
 * @returns {number}
 */
export const expectedSharePosition = (cells, side = 1) =>
  50 + Math.sign(side || 1) * (50 - WINDOW_START) * expectedShare(cells);

/**
 * Where the expected share of the worst of N cells sits on the bar of a row
 * that judges the worst cell's share of its own allowance: the window is 0 to
 * 1 in shares, so the line sits at that share of the window.
 *
 * @param {number} cells
 * @returns {number}
 */
export const expectedShareOfWindowPosition = (cells) =>
  WINDOW_START + (100 - 2 * WINDOW_START) * expectedShare(cells);
