# GOALS — platform.accounting

## Goal
Track what the Agentic OS platform earns and what it costs to run, per income stream
(contracting, products, services, research_synthesis, trading, amazon, petty_cash, platform
overhead) — turning ad hoc revenue claims into a real, auditable ledger the portfolio allocator
can rank streams against.

## The automation loop is "done" when
Every real sale and real cost is recorded in the ledger within a day of occurring, the weekly
cron emits an up-to-date per-stream P&L with no manual step, the dashboard's finance panel
reads it live, and `docs/TODO.md`'s monthly portfolio re-derive can cite it directly instead of
narrative.
