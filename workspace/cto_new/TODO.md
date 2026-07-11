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

1. Create `workspace/cto_new/kit/` scaffold with orchestrator, bus, guardrails, gen_org, sync_workspace, board_gateway, example agent
2. Add `hermes_lite.py` (≤60 lines, OpenRouter direct) to kit as inference layer for example agent
3. Write `kit/README.md` (setup <10 steps), `kit/ARCHITECTURE.md` (agent model), `kit/CONTRIBUTING.md` (SOUL.md + guardrails)
4. Verify kit runs end-to-end on clean Python 3.10 env
5. Create `workspace/cto_new/agent.py` as executable agent script; register agent `cto_new` in Agentic OS
6. Write `workspace/cto_new/cto_new.SOUL.md` (agent soul)
4. Configure agent output directory and schedule (or mark intentionally null)
5. Run agent once; verify clean log output and fresh output artifact
6. Create `copy/listing_draft.md` and `copy/linkedin_post.md`; route to Board for approval (human action)
7. Publish listing on cto.new and LinkedIn post (human action)
8. Log first sale to `data/finance/stream_ledger.csv` (stream: cto_new)

---

## BLOCKERS

- No agent script, no schedule, no output dir, no SOUL.md — agent cannot run autonomously
- Kit directory `workspace/cto_new/kit/` does not exist per audit (no output_dir, no output_fresh)
- `copy/` directory and listing assets not yet created (human-action items)
- First sale not yet logged (revenue gate)
