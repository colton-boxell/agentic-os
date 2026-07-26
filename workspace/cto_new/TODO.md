# GOAL

Ship a deployable Agentic OS Starter Kit on cto.new at $79 CAD. The kit packages the OS's orchestration architecture (Vera scheduler, file bus, RFC lifecycle, guardrails) as a clean, documented, MIT-licensed repo a CTO team can clone and run without personal data or proprietary dependencies.

---

## AUTONOMY CHECKLIST

- [✓] project.yaml exists
- [✓] GOALS.md exists
- [✗] TODO.md exists (this file — missing — writing now)
- [✗] Agent `cto_new` registered with executable script
- [✗] Agent `cto_new` script executable
- [✗] Agent `cto_new` scheduled (or intentionally null)
- [✗] Agent `cto_new` output directory configured and fresh
- [✗] Agent `cto_new` recent log success
- [✗] Agent `cto_new` SOUL.md present
- [✓] Agent `cto_new` memory present

---

## NEXT ACTIONS (ordered path to end-to-end autonomy)

1. [x] Create `workspace/cto_new/kit/` scaffold with orchestrator, bus, guardrails, gen_org, sync_workspace, board_gateway, example agent
2. [x] Add `hermes_lite.py` (OpenRouter direct) to kit as inference layer for example agent
3. [x] Write `kit/README.md` (setup in 10 steps), `kit/ARCHITECTURE.md` (agent model), `kit/CONTRIBUTING.md` (SOUL.md + guardrails)
4. [x] Verify kit runs end-to-end on clean Python 3.10+ env (2026-07-26) — found and fixed a real bug: `sync_workspace.py` crashed with `NameError: Path` when `OS_ROOT` was unset (missing `from pathlib import Path`); same bug fixed in the production copy too. Also documented the 5-minute `bus_routing` throttle in README step 9 so buyers don't mistake a throttled no-op for a broken install. Full README walkthrough (steps 1–10) now passes clean, including the missing-`OPENROUTER_API_KEY` path failing gracefully as advertised.
5. [x] Create `copy/listing_draft.md` and `copy/linkedin_post.md`
6. [x] Package kit as `workspace/cto_new/dist/agentic-os-starter-kit.zip` (72K, zip-integrity verified) — ready to upload to Payhip
7. [ ] **Board/human approval to publish** — every prior approval request (cto-new-listing-001, cto-new-linkedin-001) timed out and was auto-denied by the reply-loop bug (fixed 2026-07-24, see `memory/reference_bus_reply_loop.md`); neither the listing nor the LinkedIn post has ever actually been reviewed and approved by a human. Needs a real yes/no before publishing.
8. [ ] Publish listing on cto.new/Payhip and LinkedIn post (human action — no Payhip credentials or browser tool available to this agent)
9. [ ] Log first sale to `data/finance/stream_ledger.csv` (stream: cto_new)

---

## BLOCKERS

- Publishing requires an actual human decision on the listing copy/price (§1 policy: no external publish without Board/human approval) — nothing has cleared this gate yet, all prior attempts were bugged auto-denials, not real reviews.
- No Payhip API/browser access available to this agent — the zip and copy are staged in `dist/` and `copy/` for the human to upload directly.
- First sale not yet logged (revenue gate)
