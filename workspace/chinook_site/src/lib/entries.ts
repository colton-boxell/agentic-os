// src/lib/entries.ts — shared data-loading helpers for the brief's content
// collections. Extracted from what index.astro and archive.astro each
// duplicated (their own `published()` helper + inline sort) so every page
// that lists or looks up entries (index, archive, layer pages, article
// prev/next) goes through one place.
import { getCollection, type CollectionEntry } from 'astro:content';

export const COLLECTIONS = ['daily', 'weekly', 'monthly'] as const;
export type BriefCollection = (typeof COLLECTIONS)[number];
export type BriefEntry = CollectionEntry<BriefCollection> & { collection: BriefCollection };

export async function publishedIn(name: BriefCollection): Promise<BriefEntry[]> {
  const entries = await getCollection(name, ({ data }) => !data.draft);
  return entries.map((e) => ({ ...e, collection: name }));
}

export function byDateDesc(a: BriefEntry, b: BriefEntry): number {
  return b.data.date.valueOf() - a.data.date.valueOf();
}

export function byDateAsc(a: BriefEntry, b: BriefEntry): number {
  return a.data.date.valueOf() - b.data.date.valueOf();
}

/** All published entries across every collection, newest first. */
export async function allPublished(): Promise<BriefEntry[]> {
  const perCollection = await Promise.all(COLLECTIONS.map(publishedIn));
  return perCollection.flat().sort(byDateDesc);
}

/** Distinct `layer` values present across the corpus, alphabetical. */
export async function allLayers(): Promise<string[]> {
  const all = await allPublished();
  const layers = new Set<string>();
  for (const entry of all) {
    if (entry.data.layer) layers.add(entry.data.layer);
  }
  return [...layers].sort();
}

export async function entriesForLayer(layer: string): Promise<BriefEntry[]> {
  const all = await allPublished();
  return all.filter((entry) => entry.data.layer === layer);
}

/** ~220 wpm, floored at 1 minute — matches the brief's dense, non-skimmable prose. */
export function readingTimeMinutes(body: string): number {
  const words = body.trim().split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.round(words / 220));
}

const MONTH_FMT = new Intl.DateTimeFormat('en-CA', { year: 'numeric', month: 'long', timeZone: 'UTC' });

/** "September 2026" grouping key for the archive. */
export function monthLabel(date: Date): string {
  return MONTH_FMT.format(date);
}
