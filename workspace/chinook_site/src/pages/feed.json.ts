import type { APIContext } from 'astro';
import { allPublished } from '../lib/entries';
import { toJsonFeedItem } from '../lib/feed';

export async function GET(context: APIContext) {
  const site = context.site!;
  const items = (await allPublished()).map((entry) => toJsonFeedItem(entry, site));

  const feed = {
    version: 'https://jsonfeed.org/version/1.1',
    title: 'The Chinook Brief',
    home_page_url: site.toString(),
    feed_url: new URL('/feed.json', site).toString(),
    description: "A warm front through the AI news cycle — what's real, daily.",
    items,
  };

  return new Response(JSON.stringify(feed, null, 2), {
    headers: { 'Content-Type': 'application/feed+json' },
  });
}
