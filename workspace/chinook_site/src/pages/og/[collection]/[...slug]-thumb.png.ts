// /og/<collection>/<slug>-thumb.png — a smaller (480px-wide) render of the
// same card, used as the entry-list thumbnail on index/archive/layer pages.
// Rendered natively at this size (not a downscaled copy of the full card)
// so small text stays crisp and the file stays light — see src/lib/og.ts.
import type { APIRoute, GetStaticPaths } from 'astro';
import { getCollection, type CollectionEntry } from 'astro:content';
import sharp from 'sharp';
import { buildCardSvg, cardDataFor, THUMB_WIDTH } from '../../../lib/og';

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
  const svg = buildCardSvg(cardDataFor(entry, params.collection!), THUMB_WIDTH);
  const png = await sharp(Buffer.from(svg)).png().toBuffer();
  return new Response(new Uint8Array(png), {
    headers: { 'Content-Type': 'image/png' },
  });
};
