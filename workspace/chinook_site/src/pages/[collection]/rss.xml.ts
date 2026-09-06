import rss from '@astrojs/rss';
import type { APIContext, GetStaticPaths } from 'astro';
import { COLLECTIONS, publishedIn, byDateDesc } from '../../lib/entries';
import { toRssItem } from '../../lib/feed';

export const getStaticPaths: GetStaticPaths = () => COLLECTIONS.map((collection) => ({ params: { collection } }));

export async function GET(context: APIContext) {
  const site = context.site!;
  const collection = context.params.collection as (typeof COLLECTIONS)[number];
  const items = (await publishedIn(collection)).sort(byDateDesc).map((entry) => toRssItem(entry, site));

  return rss({
    title: `The Chinook Brief — ${collection}`,
    description: "A warm front through the AI news cycle — what's real, daily.",
    site,
    items,
  });
}
