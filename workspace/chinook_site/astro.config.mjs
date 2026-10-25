// @ts-check
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

// https://astro.build/config
export default defineConfig({
  // Override at build time to rehost on another domain: SITE_URL=https://example.com npm run build
  site: process.env.SITE_URL || 'https://chinook.srv1698338.hstgr.cloud',
  integrations: [sitemap()],
  // 'never': always emit an external stylesheet, never an inline <style>
  // block — required so the CSP's `style-src 'self'` (no 'unsafe-inline')
  // actually applies without breaking the page.
  build: { inlineStylesheets: 'never' },
});
