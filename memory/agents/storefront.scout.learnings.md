# storefront.scout — LEARNINGS

*Proposed rule updates. Human review required before integration into SOUL.md.*

### LEARN-001 | 2026-06-28 | FLAGGING
**What happened:** `amazon_storefront.sh` used `hermes_query()` with no `-m` model flag. When `ANTHROPIC_API_KEY` is present and Hermes has no configured default, it resolves to a paid Claude tier at runtime — silently billing against the monthly cap with no record of which model was used.
**Root cause:** Model intent was implicit (inherited from environment) rather than explicit in the script.
**Fix applied:** `-m google/gemma-4-31b-it:free` pinned in both branches of `hermes_query()` (web and plain modes). Gemma chosen over GPT-OSS 20B:online to avoid double-web-sourcing conflict with Hermes `-t web` toolset.
**Proposed rule:** Every `hermes_query()` call must include an explicit `-m` flag. "No model specified" is never acceptable in a cron script.
**Status:** Integrated

### LEARN-002 | 2026-06-29 | FLAGGING
**What happened:** `hermes_query()` still uses `-z` flag in both branches. This means API errors (403, timeout, rate limit) exit 0 with no stdout — script variables silently receive empty strings and pipeline continues with bad data.
**Root cause:** `-z` flag not replaced when model pin was added (scope of that change was model-only).
**Proposed rule:** Replace `hermes -z` with `hermes chat -Q -q` in both `hermes_query()` branches. Add explicit empty-output check after each call.
**Status:** Under Human Review
2026-07-05 — run completed successfully
2026-07-12 — run completed successfully
2026-07-19 — run completed successfully
2026-07-26 — run completed successfully
2026-08-02 — run completed successfully
2026-08-09 — run completed successfully
