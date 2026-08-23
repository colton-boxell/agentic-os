import rss from '@astrojs/rss';
import { getCollection } from 'astro:content';

export async function GET(context) {
  const collections = ['daily', 'weekly', 'monthly'];
  const items = [];
  for (const name of collections) {
    const entries = await getCollection(name, ({ data }) => !data.draft);
    for (const entry of entries) {
      items.push({
        title: entry.data.title,
        description: entry.data.description,
        pubDate: entry.data.date,
        link: `/${name}/${entry.id}/`,
      });
    }
  }
  items.sort((a, b) => b.pubDate.valueOf() - a.pubDate.valueOf());

  return rss({
    title: 'The Chinook Brief',
    description: "A warm front through the AI news cycle — what's real, daily.",
    site: context.site,
    items,
  });
}
