# Global Policies — Agentic OS

**Version:** 0.4.0  
**Owner:** Colton Boxell (coltonboxell@gmail.com, github.com/colton-boxell) — name and
email are explicitly authorized to be associated with the business; not scrubbed,
not genericized.  
**Last updated:** 2026-08-15

---

## 1. Human Authority — Tiered External Action Scheme (v0.3.0)

The business runs on governed autonomy: agents act externally in pursuit of the
goal without per-action human approval, gated by an automated review layer, not
by Colton's personal sign-off on every action. This section replaces v0.2.1 §1
in full and activates the design previously staged at
`system/policies/drafts/global-v0.3.0-external-actions.md` (now merged in and
deleted), extended to cover outreach.

### Tier A — SecOps verdict sufficient (auto-executable after gate passes)

An action executes autonomously when:
1. It passes all deterministic checks in `secops_review.py` (§1.3), AND
2. All four LLM reviewers return `approve` (no `deny`, no `escalate`), AND
3. The action class, platform, and account appear on the Board-maintained
   allowlist (`system/policies/action_allowlist.yaml`).

**Tier A action classes:**
- Read-only research fetches (already Ren-gated; grandfathered — no verdict required)
- Bid or proposal submission on a Board-approved platform account, value ≤ the allowlist `max_value_usd`
- Posting a work deliverable to an already-accepted contract on an approved platform
- Contract lifecycle events on approved platforms (START_WORK, delivery submission, review)
- `content_publish` — a social post via an allowlisted, connected channel (e.g. Postiz)
- `email_send` — an email to a person, **requires `consent_basis`** (see below)
- `outreach_contact` — a DM or cold contact to a person, **requires `consent_basis`**

**Consent-basis gate (new in v0.3.0), for `email_send` and `outreach_contact` only:**
Every such action must declare `consent_basis` as one of:
- `opt_in_confirmed` — the recipient has a timestamped opt-in event on file (the
  primary, preferred lane: landing pages, lead magnets, double opt-in email)
- `casl_business_context` — a B2B message to a publicly-published business
  contact, about a matter directly relevant to that recipient's business role
  (CASL's implied-consent carve-out; a narrower, parallel lane, not the default)

A missing or unrecognized `consent_basis` is a **hard deny** in `secops_review.py`
4a — same severity as a secret-scan hit, checked before the LLM panel runs. No
agent may reach a person by omitting this field; there is no silent default.

**Allowlist:** `system/policies/action_allowlist.yaml` is Board-owned, human-edited
only. Adding an entry to the allowlist is itself a Tier B event.

### Tier B — Board approval required (unchanged path)

All of the following require a Board verdict via `system/bus/board/inbox` →
`board_gateway` → Telegram reply before execution:

- Any money movement out of the OS (payments, withdrawals, funding)
- Account creation, platform registration, credential issuance, or new paid
  vendor signup on any platform (ESP, ad platforms, marketplace seller accounts)
- Migration of any trading capital from paper to live (§2, unchanged)
- First action of a new action class or on a new platform domain not in the allowlist
- Anything touching wallets, cryptographic keys, or on-chain rails
- Any action a reviewer flags `escalate`, or any deterministic check failure
  (including a missing/invalid `consent_basis`)
- Adding an entry to `action_allowlist.yaml`
- Establishing an actual estate/trust legal vehicle — a professional/legal
  matter for Colton, not an agent action; the OS only tracks ledger
  allocations earmarked for it

### §1.2 Pre-approved autonomous delivery (unchanged from v0.2.0)

Two channels remain pre-approved for autonomous external delivery without a
per-action verdict, both to Colton's personal Telegram only:
1. `executive.chief_of_staff` — daily digest
2. `board_gateway` — delivers Board approval requests *to* Colton — never
   content to anyone else

Plus the four narrow, previously-approved exceptions (unchanged):
`contracting.dispatcher` approval digests (2026-07-16), `calendar_sync` writing
to Colton's own calendar only (2026-07-22), `code_audit.cass`'s audit PDF
(2026-08-07), and `telegram_daemon.py`'s `BuildManager` local-merge-only flow
(2026-08-07, requires Colton's second explicit reply).

### §1.3 SecOps Gate

`system/scripts/secops_gateway.sh` is the routing layer between agent intent
and platform execution.

**Deterministic checks (4a) — run first, can hard-deny or force-escalate:**
- Action class + platform + account must appear on `action_allowlist.yaml`; no match → escalate
- `value_usd` must not exceed allowlist `max_value_usd`; over-limit → escalate
- **`consent_basis` must be `opt_in_confirmed` or `casl_business_context` for
  `email_send`/`outreach_contact`; missing or unrecognized → deny**
- Secret scan on payload: API keys, HMAC secrets, private keys, `.env` content → hit → deny
- Payload digest must match the `payload_digest` SHA-256 in the bus message → mismatch → deny
- Requester must be a registered manifest agent with `external_action` capability declared → else deny

**LLM panel (4b) — runs only if 4a passes:**
- Four reviewers (`secops.injection`, `secops.exfil`, `secops.blast`, `secops.anomaly`) each
  receive a lens-specific prompt via `hermes_lite.py` on a `:free` model
- Each returns `{verdict: approve|deny|escalate, reason}` — malformed output counts as `escalate`
- Fold: any `deny` → denied; any `escalate` → escalate to Board; four `approve` → approved
- Inference failure (including Hermes 429) → `escalate`; never `approve`

**Verdict tokens:**
- Approved actions receive a single-use verdict token at
  `system/bus/secops/verdicts/<req-id>.token.json`; tokens expire 24 hours after issue
- Ren verifies the token before execution: `decision == approved`, `consumed == false`,
  not expired, payload digest recomputed and matched
- Token marked `consumed: true` atomically on execution — no double-spend

**Safe default:** timeout, parse failure, missing reviewer verdict, inference
failure, or missing consent-basis → DENY. **Timeout:** requests older than 6
hours without a decision → deny.

**Audit trail:** every decision logged to `system/logs/secops.log`; reviewer
memos persisted individually in `system/bus/secops/verdicts/`; Telegram
notify-only digest (no reply needed) for auto-approved Tier A actions.

### §1.4 Shadow mode retired

`SECOPS_SHADOW` is unset as of this version's activation — the gate now
executes real Tier A actions, not just logs them.

## 2. Capital Protection

- `trading.counsel` operates on paper capital only.
- Migration to live capital requires: 6+ months positive Sharpe, drawdown within tolerance, explicit written approval from Colton.
- No agent may modify trading risk parameters without human review.

## 3. Data Integrity

- Agents must not fabricate, hallucinate, or infer data they have not retrieved from a verifiable source.
- Any agent doing web search (research agents, e.g. `engineering.orion`) must apply URL integrity rules: only include URLs actually retrieved during search. Search page fallback over hallucinated direct links.
- `finance.pipeline` must validate pipeline outputs against source documents before writing to processed/.

## 4. Agent Boundaries

- Each agent operates within its declared `capabilities` in manifest.json.
- No agent may write to another agent's `data_writes` domain without explicit orchestration approval.
- `authority: advisory` agents produce outputs for human review. They do not execute.

## 5. Credential & Cost Constraints

- Inference must route through Hermes, which fans out across free-tier providers via the loopback OmniRoute proxy (`127.0.0.1:20128`). OmniRoute is Ren-exempt infrastructure — it is loopback-only and holds free-tier provider keys (OpenRouter, NVIDIA NIM, Cerebras). Ren still gates all other agent-initiated external network. No agent may call a provider directly or bypass the Hermes/OmniRoute layer.
- No agent may add new paid API dependencies without human approval.
- **Paid-model access (v0.2.0):** Ren (`devops.network_coordinator`) may request paid-model access via a cost/benefit memo to `finance.cfo`. Approval requires CFO sign-off AND fit within the Board-set monthly inference budget line of **$25 CAD/month** (all paid inference combined). Rulings are logged as bus `verdict` messages. Exceeding the line requires a new Board decision, not a memo.

## 6. Observability

- All automated scripts must write structured logs to `system/logs/`.
- Log entries must include: timestamp, agent id, action, outcome.
- Errors must be surfaced — silent failures are a policy violation.

## 7. Self-Improvement (v0.2.0 — two-tier scheme)

- **Tier 1 — autonomous, self-scoped changes only**, inside deterministic guardrails (`system/scripts/guardrails/`): protected SOUL.md sections may never be auto-edited (regex-enforced, `protected_sections.py`); auto-promoted rules carry a 30-day TTL and expire to `memory/archive/` unless re-earned by log evidence (`ttl_sweep.py`); max 1 promotion per agent per 7 days, ≤15 changed lines (`promotion_gate.py`); everything appears in the weekly digest with per-rule kill switch.
- **Tier 2 — human gate survives** for anything touching money, external actions, another agent's domain, or policy. No such rule becomes active without Colton's approval.
- The 3-instance threshold applies universally; critical bypass categories are defined per-agent in their SOUL.md.
- `devops.registrar` (merged with the former `hr.curator`, 2026-08-16) may prune auto-promoted/expired/duplicate LEARNINGS entries only — never protected sections, never human-approved rules; every prune is archived and reversible.

## 8. Whale Desk Charter (v0.2.0)

- The Polymarket whale desk (`workspace/whale_desk/`, division quant) operates on **paper capital only**.
- A paper position requires unanimous yes from all five stakeholders; any missing verdict (including inference failure) means no trade.
- Promotion to a live-capital *discussion* requires all of: ≥25 resolved paper trades, positive ROI after simulated slippage, a Legal (Alberta) compliance note, and explicit written Board approval. Nothing in this charter itself authorizes live capital.

## 9. Unchanged in v0.3.0

Section 2's paper-only trading rule, Section 3 data integrity, Section 6
observability, and Hermes/Ren routing are unchanged. Section 1 is fully
replaced (see above) — this is the substantive change in this version. The
$25 CAD/month paid-inference cap in §5 is also unchanged for now; it exists
for cost reasons and should be revisited via the same CFO/Board process once
business income exists to justify raising it, not silently.

## §10 — Architecture Tenet Compliance (v0.4.0)

The six OS architecture tenets (autonomous, scalable, idempotent,
self-improving, self-healing, extensible) are defined and mechanically
checked per `ARCHITECTURE.md`. Registration-time and on-demand audits
(`system/scripts/architecture_audit.py`) flag gaps without blocking
registration; the `devops.medic` agent repairs flagged gaps through a
dedicated `self_modify` SecOps gate action class (internal-facing
counterpart to the external-action gate in §1), capped at 3 attempts before
escalating to the human digest. See
`docs/superpowers/specs/2026-08-14-architecture-tenets-design.md`.
