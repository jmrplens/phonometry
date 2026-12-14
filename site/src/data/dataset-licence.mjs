/**
 * The line that says, on every page that publishes a Dataset of this site's
 * own, under which licence its data is published and whose rights that
 * licence leaves alone.
 *
 * The structured data of those pages (src/lib/catalogue-datasets.mjs,
 * src/lib/conformance-dataset.mjs) gives each Dataset its `license`, the
 * library's MIT, and names the works it is read from in `isBasedOn`. Both are
 * fields a reader of the page never sees, so the page says the same in words:
 * the transcription, or the report, is MIT, and the works behind it keep the
 * rights they had.
 *
 * One source of words for the page and for its Markdown copy. The components
 * draw the line through DatasetLicence.astro and their writers
 * (`<Name>.md.mjs`) print {@link datasetLicenceMarkdown}; the line is written
 * once per page, however many Datasets the page publishes, and
 * scripts/check-structured-data.mjs reads the built pages for it.
 *
 * @module
 */
import { SPDX_PAGES } from '../lib/pyproject.mjs';

/** The licence the line links: the address the Datasets give as their `license`. */
export const DATASET_LICENCE_URL = SPDX_PAGES.MIT;

/**
 * What the line is about: one catalogue page, the overview that lists them
 * all, or the conformance report.
 *
 * @typedef {'catalogue' | 'overview' | 'report'} LicensedData
 */

/**
 * The line of each, per language, as what stands before the link, the text of
 * the link and what stands after it.
 *
 * @type {Readonly<Record<'en' | 'es', Readonly<Record<LicensedData, readonly [string, string, string]>>>>}
 */
const LINES = Object.freeze({
  en: Object.freeze({
    catalogue: Object.freeze([
      'The transcription on this page is published under the ',
      'MIT licence',
      '; the works it is read from keep their own rights.',
    ]),
    overview: Object.freeze([
      'The transcriptions in these catalogues are published under the ',
      'MIT licence',
      '; the works they are read from keep their own rights.',
    ]),
    report: Object.freeze([
      'This report is published under the ',
      'MIT licence',
      '; the standards and publications it quotes keep their own rights.',
    ]),
  }),
  es: Object.freeze({
    catalogue: Object.freeze([
      'La transcripción de esta página se publica con ',
      'licencia MIT',
      '; las obras de las que procede conservan sus propios derechos.',
    ]),
    overview: Object.freeze([
      'Las transcripciones de estos catálogos se publican con ',
      'licencia MIT',
      '; las obras de las que proceden conservan sus propios derechos.',
    ]),
    report: Object.freeze([
      'Este informe se publica con ',
      'licencia MIT',
      '; las normas y publicaciones que cita conservan sus propios derechos.',
    ]),
  }),
});

/**
 * The line as its parts, for a page that draws the link itself.
 *
 * @param {LicensedData} data
 * @param {'en' | 'es'} lang
 * @returns {{ before: string, label: string, after: string, href: string }}
 */
export function datasetLicence(data, lang) {
  const [before, label, after] = LINES[lang][data];
  return { before, label, after, href: DATASET_LICENCE_URL };
}

/**
 * The line as Markdown, for the page's copy.
 *
 * @param {LicensedData} data
 * @param {'en' | 'es'} lang
 * @returns {string}
 */
export function datasetLicenceMarkdown(data, lang) {
  const { before, label, after, href } = datasetLicence(data, lang);
  return `${before}[${label}](${href})${after}`;
}

/**
 * The line as the text a reader sees.
 *
 * @param {LicensedData} data
 * @param {'en' | 'es'} lang
 * @returns {string}
 */
export function datasetLicenceText(data, lang) {
  const { before, label, after } = datasetLicence(data, lang);
  return `${before}${label}${after}`;
}
