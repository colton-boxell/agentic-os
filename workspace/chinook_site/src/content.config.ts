import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const briefSchema = z.object({
  title: z.string(),
  date: z.coerce.date(),
  description: z.string(),
  layer: z.string().optional(),
  sources: z.array(z.string()).optional(),
  draft: z.boolean().default(false),
});

// astro:content loader `base` can't reference the collection name at config
// time, so each collection gets its own literal loader below — same schema.
export const collections = {
  daily: defineCollection({
    loader: glob({ pattern: '**/*.md', base: './src/content/daily' }),
    schema: briefSchema,
  }),
  weekly: defineCollection({
    loader: glob({ pattern: '**/*.md', base: './src/content/weekly' }),
    schema: briefSchema,
  }),
  monthly: defineCollection({
    loader: glob({ pattern: '**/*.md', base: './src/content/monthly' }),
    schema: briefSchema,
  }),
};
