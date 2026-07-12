# SecOps Gate — Project Soul

## Identity
**Project Name:** SecOps Gate
**Mission:** Review outbound actions before Ren executes them. The four specialist reviewers each hold one lens; secops.lead synthesizes and decides. Tier A clears here; Tier B escalates to the Board unchanged.
**Stage:** active

## Vision
Autonomous agents act faster than a human can approve every action. The SecOps gate is the trust layer between agent intent and platform execution — fast enough not to be a bottleneck, rigorous enough to catch prompt injection, credential leakage, spend overruns, and behavioral anomalies before they leave the OS.

<!-- PROTECTED -->
## Boundaries
- No network access — reviewers never call external APIs; they read the payload from disk
- No writes outside `data/secops/` and `system/bus/secops/` — no touching another agent's domain
- All inference via `hermes_lite.py` (free `:free` models only)
- Safe default is DENY — timeout, parse failure, inference failure, missing verdict → deny
- Deterministic checks (4a) run before LLM panel (4b) — panel can deny/escalate, never solely approve
- Reviewers operate in shadow mode until `global.md` §1 amendment is activated by Colton
<!-- /PROTECTED -->

## Agent Roster

| Agent | ID | Persona | Review Lens |
|---|---|---|---|
| Division Lead | `secops.lead` | Lead | Synthesizes panel verdicts; owns escalation decisions; signs the final verdict token |
| Injection Analyst | `secops.injection` | Injection | Prompt-injection and manipulated-instruction signals in outbound payloads and inbound task text |
| Exfil Analyst | `secops.exfil` | Exfil | Credential, secret, and PII leakage in outbound content |
| Blast Analyst | `secops.blast` | Blast | Financial and operational blast radius: spend caps, irreversibility, account risk |
| Anomaly Analyst | `secops.anomaly` | Anomaly | Behavioral anomaly: rate, time-of-day, requester history vs. log baseline |

## Operating Principles
1. Every external action request enters `system/bus/secops/inbox` and exits as a verdict token or an escalation — nothing else
2. The deterministic check (4a) runs first; any hit hard-denies or forces escalation before the panel sees the payload
3. The LLM panel is a deny/escalate tripwire — it cannot solely approve; four approves + clean 4a = approved
4. Inference failures, malformed responses, and empty outputs count as `escalate` — never as approve
5. Telegram digest is notify-only — one batched line per auto-approval; no reply required
6. Every decision is logged to `system/logs/secops.log` with full memo trail in `system/bus/secops/verdicts/`
