# research_synthesis — TODO

*Last updated: 2026-07-08 | Storefront LIVE*

---

## Goal

Generate, package, and sell AI-assisted deep-research synthesis PDFs to professional audiences via a LinkedIn-driven content funnel — becoming a trusted source of rigorous, accessible synthesis at the intersection of AI and society, under "The Chinook Brief" series brand.

**Automation loop is "done" when:** the pipeline turns a research question into a publishable brief plus funnel assets (with mandatory human review at every publication point and traceable citations), and the storefront funnel converts — the current binding constraint is conversion, not production (86 store views → 0 sales as of early July 2026).

---

## Autonomy Checklist

| Item | Status | Fact |
|------|--------|------|
| Project YAML exists | ✓ | `project_yaml: true` |
| GOALS.md present | ✓ | `goals_present: true` |
| TODO.md present | ✓ | `todo_present: true` |
| Agent `research.victoria` script exists | ✗ | `script_path: null` |
| Agent `research.victoria` script executable | ✗ | `script_executable: false` |
| Agent `research.victoria` scheduled | ✗ | `scheduled: false` |
| Agent `research.victoria` output dir configured | ✗ | `output_dir: null` |
| Agent `research.victoria` output fresh | ✗ | `output_fresh: false` |
| Agent `research.victoria` recent log success | ✗ | `log_recent_success: false` |
| Agent `research.victoria` soul present | ✓ | `soul_present: true` |
| Agent `research.victoria` memory present | ✓ | `memory_present: true` |
| Agent `research.marcus` script exists | ✗ | `script_path: null` |
| Agent `research.marcus` script executable | ✗ | `script_executable: false` |
| Agent `research.marcus` scheduled | ✗ | `scheduled: false` |
| Agent `research.marcus` output dir configured | ✗ | `output_dir: null` |
| Agent `research.marcus` output fresh | ✗ | `output_fresh: false` |
| Agent `research.marcus` recent log success | ✗ | `log_recent_success: false` |
| Agent `research.marcus` soul present | ✓ | `soul_present: true` |
| Agent `research.marcus` memory present | ✓ | `memory_present: true` |
| Agent `research.sophia` script exists | ✗ | `script_path: null` |
| Agent `research.sophia` script executable | ✗ | `script_executable: false` |
| Agent `research.sophia` scheduled | ✗ | `scheduled: false` |
| Agent `research.sophia` output dir configured | ✗ | `output_dir: null` |
| Agent `research.sophia` output fresh | ✗ | `output_fresh: false` |
| Agent `research.sophia` recent log success | ✗ | `log_recent_success: false` |
| Agent `research.sophia` soul present | ✓ | `soul_present: true` |
| Agent `research.sophia` memory present | ✓ | `memory_present: true` |
| Agent `sales.social` script exists | ✓ | `script_path: /opt/data/agentic-os-root/workspace/scripts/social_post_pipeline.sh` |
| Agent `sales.social` script executable | ✓ | `script_executable: true` |
| Agent `sales.social` scheduled | ✓ | `scheduled: true` |
| Agent `sales.social` output dir configured | ✗ | `output_dir: null` |
| Agent `sales.social` output fresh | ✗ | `output_fresh: false` |
| Agent `sales.social` recent log success | ✗ | `log_recent_success: false` |
| Agent `sales.social` soul present | ✓ | `soul_present: true` |
| Agent `sales.social` memory present | ✓ | `memory_present: true` |
| Agent `engineering.editor` script exists | ✗ | `script_path: null` |
| Agent `engineering.editor` script executable | ✗ | `script_executable: false` |
| Agent `engineering.editor` scheduled | ✗ | `scheduled: false` |
| Agent `engineering.editor` output dir configured | ✗ | `output_dir: null` |
| Agent `engineering.editor` output fresh | ✗ | `output_fresh: false` |
| Agent `engineering.editor` recent log success | ✗ | `log_recent_success: false` |
| Agent `engineering.editor` soul present | ✓ | `soul_present: true` |
| Agent `engineering.editor` memory present | ✓ | `memory_present: true` |
| Agent `research.dana` script exists | ✗ | `script_path: null` |
| Agent `research.dana` script executable | ✗ | `script_executable: false` |
| Agent `research.dana` scheduled | ✗ | `scheduled: false` |
| Agent `research.dana` output dir configured | ✗ | `output_dir: null` |
| Agent `research.dana` output fresh | ✗ | `output_fresh: false` |
| Agent `research.dana` recent log success | ✗ | `log_recent_success: false` |
| Agent `research.dana` soul present | ✓ | `soul_present: true` |
| Agent `research.dana` memory present | ✓ | `memory_present: true` |
| Agent `research.synthesis` script exists | ✗ | `script_path: null` |
| Agent `research.synthesis` script executable | ✗ | `script_executable: false` |
| Agent `research.synthesis` scheduled | ✗ | `scheduled: false` |
| Agent `research.synthesis` output dir configured | ✗ | `output_dir: null` |
| Agent `research.synthesis` output fresh | ✗ | `output_fresh: false` |
| Agent `research.synthesis` recent log success | ✗ | `log_recent_success: false` |
| Agent `research.synthesis` soul present | ✓ | `soul_present: true` |
| Agent `research.synthesis` memory present | ✗ | `memory_present: false` |

---

## Next Actions (Ordered Path to End-to-End Autonomy)

### Launch Day (Immediate)
- [x] Update LinkedIn About section — paste from `marketing/social_media/drafts/linkedin_about_me.md`
- [x] Update LinkedIn headline:
  ```
  BSc Engineering Physics | Electrician → Red Seal Jan 2027 | I synthesize peer-reviewed AI research for professionals | AI + Society Series
  ```
- [x] Enable LinkedIn Creator Mode (free — no Premium required)
- [x] Set LinkedIn Featured section to Payhip product page (free)
- [x] Publish `post_01_launch.md` — link goes in first comment
- [ ] Record baseline follower and connection counts at first post

### Near-Term (Week 1–2)
- [ ] Set up Buffer account and connect LinkedIn profile
- [ ] Configure posting schedule: 1×/week, Tuesday–Thursday 7–9am MT
- [ ] Build LinkedIn banner in Canva (1584×396px) — Tarrytown Green bg, Swiss Coffee text, Oak accent
- [ ] Configure LinkedIn topic tags: Artificial Intelligence, Technology, Business Strategy

### Payhip Automation — Explore & Prioritize (Owner: Dana Kowalski, Operations)
**Trigger:** Revisit at Month 3 check-in (2026-09-08) or at first sale — whichever comes first.

**Questions to Answer**
1. Does Payhip have a public API or webhook system? What events? (sale, refund, new subscriber) Token-based or OAuth? Rate limits? Free vs paid tier restrictions?
2. Can a sale event trigger a Telegram notification to owner? Path: Payhip webhook → lightweight listener → Telegram bot. Worth maintenance at low volume?
3. Can Marcus Reid's financial snapshot auto-update on each sale? Append sale date, gross, net (after 5% fee) to running ledger. Threshold: only worth building after ~10 sales/month.
4. What buyer emails does Payhip expose? Owner policy: contact buyers directly or let Payhip handle delivery only? Constraint: no PII in project files (SOUL.md).
5. Can discount codes be generated programmatically for LinkedIn follower campaigns? Manual via dashboard vs API?
6. As catalogue grows (Report 2, 3), can Payhip bundle products automatically? When does a "series bundle" make sense?

**Recommended First Step**
Dana audits Payhip developer documentation and reports:
- Free tier capabilities
- Paid tier ($29/mo) requirements
- Top 2 automation candidates ranked by ROI vs build cost

### Month 3 Check-In (2026-09-08)
- [ ] Review sales data — any traction?
- [ ] Assess posting cadence — sustainable at 1×/week?
- [ ] Payhip automation decision — build or defer?
- [ ] Upgrade Buffer if scheduling needs have grown
- [ ] Colton confirms 4th-year hour accumulation pace (Red Seal Jan 2027 on track?)

### Pipeline Autonomy (Parallel Track)
- [ ] Write executable script for `research.victoria` (research agent) with output dir + schedule
- [ ] Write executable script for `research.marcus` (finance/ops agent) with output dir + schedule
- [ ] Write executable script for `research.sophia` (synthesis agent) with output dir + schedule
- [ ] Write executable script for `engineering.editor` (editor/publisher agent) with output dir + schedule
- [ ] Write executable script for `research.dana` (operations agent) with output dir + schedule
- [ ] Write executable script for `research.synthesis` (pipeline orchestrator) with output dir + schedule + memory file
- [ ] Register all scripts in Agentic OS registry with schedules
- [ ] Verify each agent produces fresh output on schedule with clean logs

---

## Blockers

1. **Conversion blocker (primary):** 86 store views → 0 sales (early July 2026). Funnel leaks at purchase decision — no automation can fix product-market fit.
2. **No executable research pipeline:** Only `sales.social` (social posting) has an executable script + schedule. Six of seven agents lack scripts, schedules, output dirs, and fresh logs.
3. **`research.synthesis` has no memory file:** `memory_present: false` — orchestrator cannot persist cross-run context.
4. **LinkedIn launch assets pending:** About section, headline, Creator Mode, Featured section, first post, baseline metrics — all manual steps blocking funnel activation.
4. **Payhip API unknown:** Automation scope undefined until Dana audits developer docs (free vs paid tier capabilities).
5. **No financial log automation:** Marcus Reid's snapshot cannot auto-update until Payhip webhook/API confirmed and sales volume justifies build.
6. **Red Seal timeline dependency:** Colton's 4th-year hour accumulation (target Jan 2027) gates founder bandwidth — Month 3 check-in must confirm pace.
