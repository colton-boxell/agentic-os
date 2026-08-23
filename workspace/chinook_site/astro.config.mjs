// @ts-check
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

// https://astro.build/config
export default defineConfig({
  site: 'https://chinook.srv1698338.hstgr.cloud',
  integrations: [sitemap()],
});
