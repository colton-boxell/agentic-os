// /og/<collection>/<slug>.png — a static 1200×630 social preview card per
// entry, rendered at build time (no runtime cost, no CDN dependency).
// Consumed by Base.astro's og:image/twitter:image tags.
import type { APIRoute, GetStaticPaths } from 'astro';
import { getCollection, type CollectionEntry } from 'astro:content';
import sharp from 'sharp';
import { buildCardSvg, cardDataFor } from '../../../lib/og';

type Collection = 'daily' | 'weekly' | 'monthly';

export const getStaticPaths: GetStaticPaths = async () => {
  const paths: { params: { collection: Collection; slug: string }; props: { entry: CollectionEntry<Collection> } }[] = [];
  for (const collection of ['daily', 'weekly', 'monthly'] as const) {
    const entries = await getCollection(collection, ({ data }) => !data.draft);
    for (const entry of entries) {
      paths.push({ params: { collection, slug: entry.id }, props: { entry } });
    }
  }
  return paths;
};

export const GET: APIRoute = async ({ props, params }) => {
  const entry = props.entry as CollectionEntry<Collection>;
  const svg = buildCardSvg(cardDataFor(entry, params.collection!));
  const png = await sharp(Buffer.from(svg)).png().toBuffer();
  return new Response(new Uint8Array(png), {
    headers: { 'Content-Type': 'image/png' },
  });
};
