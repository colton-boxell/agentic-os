# The Chinook Brief — RETIRED 2026-10-25

The daily brief, the Orion ingest and the social posting pipeline are shut down, and the live site
(chinook.srv1698338.hstgr.cloud) is offline. Code and history stay in this repo.

- Ran 2026-08-22 to 2026-10-20: 54 daily briefs, 2 weekly long-forms, ~26.7k words, 41 posts to LinkedIn + Bluesky.
- Full archive (site source + prebuilt dist, pipeline, data, logs, rehost script):
  `/opt/data/archives/chinook_brief_2026-10-25.tar.zst` on the VPS (sha256 alongside). Extract, then `./rehost.sh`.
- Cron lines are commented out with `# RETIRED 2026-10-25 #` (original: archive `docs/crontab.before-shutdown`).
  To revive: uncomment them and restore a working LinkedIn token in Postiz (expired 2026-10-21) and an LLM route.
- Rebuild for a new domain: `SITE_URL=https://example.com npm run build` (see `astro.config.mjs`).
- Shared infrastructure that stays: the Ren daemon (`workspace/network_coordinator`) and `daily_brief.sh`.
