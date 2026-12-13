/**
 * The errata join of the build's pages in one language
 * (src/lib/errata-links.mjs), as the line under a page's title reads it
 * (src/components/ErrataLinks.astro).
 *
 * The join is made once per language and build, from the docs collection: 151
 * pages of each language read it, and every one of them would make the same.
 */
import { getCollection, type CollectionEntry } from 'astro:content';
import { errataLinks } from './errata-links.mjs';

type Lang = 'en' | 'es';

const joins = new Map<Lang, Promise<ReturnType<typeof errataLinks>>>();

async function join(lang: Lang) {
	// Typed here because `getCollection` infers `any` for the docs schema (see
	// src/routeData.ts).
	const docs: CollectionEntry<'docs'>[] = await getCollection('docs');
	return errataLinks({
		pages: docs
			.filter((page) => (page.id === 'es' || page.id.startsWith('es/')) === (lang === 'es'))
			.map((page) => ({
				id: page.id,
				title: page.data.title,
				references: page.data.references,
				corrects: page.data.corrects,
				correctsAlso: page.data.correctsAlso,
			})),
		lang,
	});
}

/** The join for the pages of `lang`, read once per build. */
export function pageErrata(lang: Lang) {
	const known = joins.get(lang);
	if (known) return known;
	const made = join(lang);
	joins.set(lang, made);
	return made;
}
