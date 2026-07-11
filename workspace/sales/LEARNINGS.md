# Sales Division — Learnings & Findings

*Created on project init. Populated by agent experience and Vera's learnings_routing workflow.*

## Status
Auto-generated stub. Populate after first synthesis run.

## 2026-07-10 — Post-build review (human-directed)
Swarm build reviewed before first production cycle. Six runtime defects found and fixed —
none were caught by `bash -n`, all would have failed or silently no-opped in production:
1. `hermes_lite.py` did not exist; all four agents called it. Created as a thin wrapper over the Hermes CLI (free-tier, fence-stripping).
2. Quoted heredocs (`<< 'X'`) blocked variable expansion in scout validation and campaigns grouping — scripts validated/opened literal strings like `$STRUCTURED`.
3. `handoff.sh` never exported the env vars its Python blocks read (`LEADS_DIR`, `QUALIFIED_LEADS`, …) — every pass was a silent zero-lead no-op.
4. Bus recipient `network_coordinator` rejected by manifest; correct id is `system.network_coordinator`.
5. Scout logged "request sent" after a failed send, then polled for an impossible reply. Now warns and exits.
6. Prospector/SEO/Campaigns wrote unvalidated Hermes output to data files. All writes now JSON-validate first.

**Lesson:** syntax checks are not verification. An agent script isn't "live" until one full pass writes real output to its data domain and the bus accepts its messages.

Known leftovers (deliberate, low-priority): Prospector and SEO build Ren request JSON they never send (`/tmp/*_req.json` dead code from the "simplified" build); SEO's human-readable summary is hardcoded rather than derived from `$CLUSTERED`.

Scope change (human-approved): Scout widened to capability-matched discovery — reads `capabilities.md` (new deployable-capability inventory), hunts new channels (content-audience traffic, freelance/automation marketplaces). `rank_opportunities.py` now rolls handoff opportunities into `data/sales/handoff/ranked_opportunities.md` after each handoff pass.
