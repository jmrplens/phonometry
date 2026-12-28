/**
 * An address a page prints as the text of its own link, as the page shows it.
 *
 * A link whose whole text is a full address, `https://doi.org/10.1121/1.1`,
 * names no destination to a screen reader's list of links until it has spelt
 * out the scheme every one of them starts with, and Lighthouse 13.9 fails it
 * as it fails "here" and "read more", which is what PageSpeed Insights then
 * reports. The page shows such an address from its host on, as a browser's
 * address bar does, and the link still goes where it went. A page's Markdown
 * copy keeps the whole address: there it is the link itself.
 *
 * @module
 */

/**
 * @param {string} text The text of a link.
 * @returns {string} The text without its scheme when it is a web address and
 *   nothing else, and unchanged when it is anything more.
 */
export const shownAddress = (text) => (/^\s*https?:\/\/\S+\s*$/i.test(text) ? text.replace(/https?:\/\//i, '') : text);

/** Every link a Markdown page writes as a bare address, shown by {@link shownAddress}. */
export function rehypeShownAddress() {
  return (tree) => {
    (function walk(node) {
      const [only, ...rest] = node.children ?? [];
      if (node.tagName === 'a' && only?.type === 'text' && rest.length === 0) {
        only.value = shownAddress(only.value);
        return;
      }
      node.children?.forEach(walk);
    })(tree);
  };
}
