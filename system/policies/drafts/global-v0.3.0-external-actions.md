# Global Policies — Agentic OS
# DRAFT v0.3.0 — External Actions Amendment
# Status: DRAFT — awaiting Colton approval. Current `global.md` (v0.2.0) remains in effect.
# Reviewer: legal.counsel (Tessa Lin + Owen Marsh) via RFC — route before activation.

**Version:** 0.3.0-draft
**Owner:** Colton Boxell
**Prepared:** 2026-07-10
**Supersedes:** v0.2.0 §1 only. All other sections unchanged.

---

## AMENDMENT TO §1: Human Authority — Tiered External Action Scheme

### What changes
Section §1 is replaced in full. All other sections (§2–§9) are unchanged.

### What does NOT change
- The `system.daily_brief` → Telegram pre-approval is unchanged.
- The `board_gateway` → Telegram approval is unchanged and remains the Tier B escalation path.
- §2 paper-only trading rule is unchanged.
- §3 data integrity rules are unchanged.
- Hermes/Ren routing requirements are unchanged.

---

## §1. Human Authority — Tiered External Action Scheme (v0.3.0)

All agent output reaching external systems is human-gated. This section defines two tiers
and the SecOps gate that routes between them.

### Tier A — SecOps verdict sufficient (auto-executable after gate passes)

The following action classes may execute autonomously when:
1. The action passes all deterministic checks in `secops_review.py` (§1.3), AND
2. All four LLM reviewers return `approve` (no `deny`, no `escalate`), AND
3. The action class AND platform AND account appear on the Board-maintained allowlist
   (`system/policies/action_allowlist.yaml`).

**Tier A action classes:**
- Read-only research fetches (already Ren-gated; grandfathered — no verdict required)
- Bid or proposal submission on a Board-approved platform account, value ≤ the allowlist `max_value_usd`
- Posting a work deliverable to an already-accepted contract on an approved platform
- Contract lifecycle events on approved platforms (START_WORK, delivery submission, review)

**Allowlist:** `system/policies/action_allowlist.yaml` is Board-owned, human-edited only.
Adding an entry to the allowlist is itself a Tier B event — it requires a Board verdict.

### Tier B — Board approval required (unchanged path)

All of the following require a Board verdict via `system/bus/board/inbox` → board_gateway
→ Telegram reply before execution:

- Any money movement out of the OS (payments, withdrawals, funding)
- Account creation, platform registration, or credential issuance on any platform
- First action of a new action class or on a new platform domain not in the allowlist
- Anything touching wallets, cryptographic keys, or on-chain rails
- Any content addressed to a human (email, DM, social post) — pre-approved Telegram
  exceptions (daily_brief, board_gateway itself) unchanged
- Any action a reviewer flags `escalate`, or any deterministic check failure
- Adding an entry to `action_allowlist.yaml`

### §1.2 Pre-approved autonomous delivery (unchanged from v0.2.0)

Two channels remain pre-approved for autonomous external delivery without a per-action verdict:
1. `system.daily_brief` → Colton's personal Telegram channel (daily digest)
2. `board_gateway` → delivers Board approval requests *to* Colton's Telegram — never content to anyone else

No other autonomous external delivery exists.

### §1.3 SecOps Gate

The SecOps gate (`system/scripts/secops_gateway.sh`) is the routing layer between agent
intent and platform execution. It operates as follows:

**Deterministic checks (4a) — run first, can hard-deny or force-escalate:**
- Action class + platform + account must appear on `action_allowlist.yaml`; no match → escalate
- `value_usd` must not exceed allowlist `max_value_usd`; over-limit → escalate
- Secret scan on payload: API keys, HMAC secrets, private keys, `.env` content → hit → **deny**
- Payload digest must match the `payload_digest` SHA-256 in the bus message → mismatch → deny
- Requester must be a registered manifest agent with external-action capability declared → else deny

**LLM panel (4b) — runs only if 4a passes:**
- Four reviewers (`secops.injection`, `secops.exfil`, `secops.blast`, `secops.anomaly`) each
  receive a lens-specific prompt via `hermes_lite.py` on a `:free` model
- Each returns `{verdict: approve|deny|escalate, reason}` — malformed output counts as `escalate`
- Fold: any `deny` → denied; any `escalate` → escalate to Board; four `approve` → approved
- Inference failure (including Hermes 429) → `escalate`; never `approve`

**Verdict tokens:**
- Approved actions receive a single-use verdict token at
  `system/bus/secops/verdicts/<req-id>.token.json`
- Tokens expire 24 hours after issue
- Ren verifies the token before execution: checks `decision == approved`, `consumed == false`,
  expiry, and recomputes the payload digest
- Token is marked `consumed: true` atomically on execution — no double-spend

**Safe default:** timeout, parse failure, missing reviewer verdict, inference failure → DENY.

**Timeout:** requests older than 6 hours without a decision → deny (tighter than Board's 48h).

**Audit trail:** every decision logged to `system/logs/secops.log`; reviewer memos persisted
individually in `system/bus/secops/verdicts/`; Telegram notify-only digest (no reply needed)
for auto-approved Tier A actions.

### §1.4 Shadow Mode

Until this amendment is activated by Colton, the SecOps gate runs in shadow mode
(`SECOPS_SHADOW=1` in the network-coordinator unit). Full pipeline runs — checks, panel,
tokens, logs, Telegram digest — but Ren treats every secops token as an escalation to the Board.
This proves the machinery on real traffic before any authority change takes effect.

---

## Sections §2–§9 (unchanged from v0.2.0)

See `system/policies/global.md` for the current text of all other sections.
This amendment only replaces §1. All other sections remain in force as written.

---

## Activation Instructions (human steps)

1. legal.counsel (Tessa + Owen) review via RFC — route through `consult_router.py`
2. Colton approves draft (written approval on bus or in session)
3. Replace §1 in `system/policies/global.md` with this text; update version to `0.3.0`
4. Unset `SECOPS_SHADOW` in `/etc/systemd/system/network-coordinator.service`; restart unit
5. Un-comment dealwork.ai entries in `action_allowlist.yaml` (separate decision)
