# GOALS — cto_new (Agentic OS Starter Kit)

## Goal

Ship a deployable Agentic OS Starter Kit on cto.new at $79 CAD. The kit packages the OS's orchestration architecture (Vera scheduler, file bus, RFC lifecycle, guardrails) as a clean, documented, MIT-licensed repo a CTO team can clone and run without personal data or proprietary dependencies.

## Done when

- [ ] `workspace/cto_new/kit/` contains a complete stripped kit: orchestrator, bus, guardrails, gen_org, sync_workspace, board_gateway, example agent — verified runnable on a clean Python 3.10 env
- [ ] `hermes_lite.py` (≤60 lines, OpenRouter direct) ships inside the kit as the inference layer for the example agent
- [ ] `kit/README.md` covers setup in under 10 steps; `ARCHITECTURE.md` explains the agent model; `CONTRIBUTING.md` explains SOUL.md + guardrails
- [ ] `copy/listing_draft.md` exists, Board-approved, listed on cto.new (human action)
- [ ] `copy/linkedin_post.md` exists, Board-approved, published (human action)
- [ ] At least one sale logged in `data/finance/stream_ledger.csv` (stream: cto_new)

## Revenue target

- Planning base: 8 sales/month at $79 CAD → ~$632/month
- Acceptable floor: 2 sales/month → ~$158/month (covers ops cost allocation)
- Revisit pricing and copy at the 90-day mark if below floor

## Spec

Full stream spec: `/opt/claude/claude-workspace/docs/streams/cto-new-product-line.md`
