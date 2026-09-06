import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { allPublished } from '../lib/entries';
import { toRssItem } from '../lib/feed';

export async function GET(context: APIContext) {
  const site = context.site!;
  const items = (await allPublished()).map((entry) => toRssItem(entry, site));

  return rss({
    title: 'The Chinook Brief',
    description: "A warm front through the AI news cycle — what's real, daily.",
    site,
    items,
  });
}
