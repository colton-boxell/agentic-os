# engineering — Consolidated Memory

*Compiled: 2026-07-08 | Source: engineering/PROJECT.yaml (auto-stub)*

---

## Status

Auto-generated stub. Populate after first synthesis run.

## engineering.platform — incident response (2026-07-23)

Vera's existing `agent_failure` rule (any agent, 3 consecutive failures →
`hermes_workflow: failure_diagnosis`) now doubles as engineering.platform's automated
incident response, per Colton's request. Logic lives in
`system/scripts/vera_workflows.py::failure_diagnosis`:

1. Diagnose via known regex patterns, falling back to a Hermes call.
2. Check `_DETERMINISTIC_FIXES` — a small registry of known failure signatures with a
   pre-validated, idempotent, non-code-editing remediation (currently: restart OmniRoute
   on connection-refused to :20128, via `omniroute_setup.sh`). If matched, run it and log
   the outcome to MEMORY.md.
3. Anything not matched is treated as non-deterministic and escalates via
   `send_telegram.sh` to prompt an interactive Claude session — no autonomous code edits,
   consistent with engineering.automation/engineering.lead's `no_script_deployment_without_review`
   boundary in PROJECT.yaml.

Add new `_DETERMINISTIC_FIXES` entries only for remediations already proven safe to
re-run unattended (service restarts, safe retriggers) — never source-code patches.

Dashboard alerts tab (visual status of this) tracked in
`workspace/mercurial_dashboard/TODO.md` — deferred, Telegram-only for now.
