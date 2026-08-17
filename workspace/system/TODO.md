# GOAL — system (health_report night watchman)

Be the night watchman of the OS infrastructure: each night verify disk space, vector-index freshness, trading-API connectivity, and API-key presence, confirm the Telegram delivery path works, deliver a concise status report to the operator, and route ESCALATE replies to Vera. Infrastructure only — not agent diagnosis (Vera owns that).

The automation loop is "done" when the 02:00 nightly check runs unattended, verifies infra/connectivity/keys/delivery, sends the operator a status report, and hands any escalation to Vera — with no manual checking.

---

## Autonomy checklist

### devops.sentinel (night watchman — primary)
- ✓ Script executable — `/opt/data/agentic-os-root/workspace/scripts/system_health_report.sh` exists and executable
- ✓ Agent registered — soul present, memory present
- ✓ Scheduled — cron entry present (02:00 nightly)
- ✗ Output fresh — `output_fresh: false` (no fresh output on cadence)
- ✗ Logs clean — `log_recent_success: false` (no recent clean run)

### executive.chief_of_staff (supporting infra)
- ✓ Script executable — `/opt/data/agentic-os-root/workspace/scripts/daily_brief.sh` exists and executable
- ✗ Agent registered — no soul, no memory (infra-only; Vera owns agent diagnosis)
- ✓ Scheduled — cron entry present
- ✗ Output fresh — `output_fresh: false`
- ✗ Logs clean — `log_recent_success: false`

### devops.registrar (supporting infra)
- ✓ Script executable — `/opt/data/agentic-os-root/system/scripts/sync_workspace.py` exists and executable
- ✗ Agent registered — no soul, no memory (infra-only)
- ✓ Scheduled — cron entry present
- ✗ Output fresh — `output_fresh: false`
- ✗ Logs clean — `log_recent_success: false`

### devops.archivist (supporting infra)
- ✓ Script executable — `/opt/data/agentic-os-root/system/scripts/ingest_vectors.py` exists and executable
- ✗ Agent registered — no soul, no memory (infra-only)
- ✓ Scheduled — cron entry present
- ✗ Output fresh — `output_fresh: false`
- ✗ Logs clean — `log_recent_success: false`

---

## Next actions (ordered path to end-to-end autonomy)

1. **Run health_report once manually** — execute `/opt/data/agentic-os-root/workspace/scripts/system_health_report.sh` to verify it produces output, exits cleanly, and emits a Telegram-ready report.
2. **Verify Telegram delivery** — confirm the script's Telegram send path reaches the operator and that an ESCALATE reply routes to Vera (check Vera's inbox/webhook).
3. **Confirm cron executes at 02:00** — watch the next scheduled run (or trigger `cronjob run devops.sentinel`) and verify log output shows success.
4. **Validate supporting infra freshness** — run `daily_brief.sh`, `sync_workspace.py`, `ingest_vectors.py` once each; confirm they emit fresh output and clean logs so the nightly pipeline has current vector index, synced workspace, and daily brief context.
5. **Lock in log hygiene** — ensure each script writes structured logs to the standard location (`/opt/data/logs/agentic-os/`) with timestamps and exit codes; add log rotation if missing.

---

## Blockers

- No fresh output from any system agent (`output_fresh: false` across all four) — the nightly pipeline has not produced a successful run on its cadence.
- No recent clean logs (`log_recent_success: false` across all four) — cannot confirm the 02:00 cron executes without error.
- Telegram delivery path and Vera escalation route untested — the core "deliver + escalate" loop is unverified.
