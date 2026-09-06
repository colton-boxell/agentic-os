// src/lib/feed.ts — shared builder behind rss.xml, /<collection>/rss.xml,
// and feed.json, so all three feeds agree on link shape, absolute URLs,
// and full-content HTML instead of the old description-only RSS stub.
import type { RSSFeedItem } from '@astrojs/rss';
import type { BriefEntry } from './entries';

/** entry.rendered.html can contain root-relative hrefs/srcs (from markdown
 * links, images) — feed readers have no page context to resolve those
 * against, so rewrite them to absolute before they leave the site. */
export function absolutizeHtml(html: string, site: URL): string {
  return html.replace(/(href|src)="(\/[^"]*)"/g, (_match, attr, path) => `${attr}="${new URL(path, site)}"`);
}

export function entryLink(entry: BriefEntry, site: URL): string {
  return new URL(`/${entry.collection}/${entry.id}/`, site).toString();
}

export function toRssItem(entry: BriefEntry, site: URL): RSSFeedItem {
  return {
    title: entry.data.title,
    description: entry.data.description,
    pubDate: entry.data.date,
    link: entryLink(entry, site),
    content: entry.rendered?.html ? absolutizeHtml(entry.rendered.html, site) : undefined,
    categories: entry.data.layer ? [entry.data.layer] : undefined,
  };
}

export interface JsonFeedItem {
  id: string;
  url: string;
  title: string;
  content_html: string;
  summary: string;
  date_published: string;
  tags: string[];
}

export function toJsonFeedItem(entry: BriefEntry, site: URL): JsonFeedItem {
  return {
    id: entryLink(entry, site),
    url: entryLink(entry, site),
    title: entry.data.title,
    content_html: entry.rendered?.html ? absolutizeHtml(entry.rendered.html, site) : '',
    summary: entry.data.description,
    date_published: entry.data.date.toISOString(),
    tags: entry.data.layer ? [entry.data.layer] : [],
  };
}
