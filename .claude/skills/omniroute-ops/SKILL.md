---
name: omniroute-ops
description: Diagnose and fix the OmniRoute inference proxy (127.0.0.1:20128) that Hermes routes every free-tier model call through. Use whenever a Hermes-routed step silently fails or produces no output — chinook_daily writing no queue file, daily_brief sending an alert instead of the real brief, "hermes returned empty response", a model 404/context-length error in system/logs/*.log, or any agent log showing short/empty model responses. Also use when asked to add a new inference provider for resiliency, refresh which free models a combo uses, or explain why a Telegram post/brief didn't go out. Covers the DEAD_MODELS/GOOD_MODEL fallback rules, the optimize-models live-discovery command, and OmniRoute's own quirks (SSE-by-default responses, short per-provider cooldowns, a locally cached context window that goes stale).
---

# OmniRoute Ops

Deterministic operations for `/opt/data/.omniroute` (the loopback inference
proxy every Hermes-routed call — `hermes_lite.py`, `daily_brief.sh`,
`chinook_daily.py`, agent `consult_router` calls — passes through). Root:
`/opt/data/agentic-os-root` (OS_ROOT). See `system/scripts/lib/omniroute_db.js`
for the actual implementation of everything below.

## Why this exists

2026-08-28: `chinook_daily.py`'s 06:20 cron run failed silently — a dead
model (`groq/llama-3.3-70b-versatile`, 404 on Groq) sat first in the
`os-standard` combo's priority chain, so every call through it failed and no
Telegram approval message ever went out. The failure mode is always the
same shape: **a Hermes-routed script's `call_hermes()`/`hermes_lite.py`
raises, or an agent log shows a suspiciously short/empty response — and the
root cause is almost never the calling script, it's a dead model or a stale
cache inside OmniRoute.** Check here first before debugging the caller.

## Step 1: find out what actually failed

```bash
# The calling script's own log usually has the real hermes/proxy error:
tail -60 system/logs/<caller>.log        # e.g. chinook_daily.log, daily_brief.log

# Or reproduce directly, bypassing the caller:
HERMES_HOME=system/hermes_lite_home /opt/hermes/.venv/bin/hermes chat -Q -q "say hi in one word"
```

Common error shapes and what they mean:

| Error | Meaning | Fix |
|---|---|---|
| `[404]: The model \`X\` does not exist` | Dead model in the combo's priority list | Run `optimize-models` (Step 2) |
| `maximum context length is 32,768` / `context window of 32,768 ... below the minimum 64,000` | Either a genuinely small-context model is first in line, or (more likely) Hermes CLI's local cache is stale | Check `context_length_cache.yaml` (Step 3) before touching the combo |
| `hermes returned empty response` | Every model in the combo failed silently | Run `providers test-all` (below) to see which connections are actually down |
| `[404]: No allowed providers are available for the selected model` | OpenRouter-specific: this account's OpenRouter key only allows models actually backed by `nvidia`, `openai`, or `google-ai-studio` — most of OpenRouter's huge `:free` catalog 404s for this reason regardless of liveness | Not a bug — just don't add OpenRouter `:free` models blindly; let `optimize-models` test them |
| `(reset after Xm Ys)` anywhere in an error | OmniRoute's own short per-provider cooldown, tripped by one recent failure on that connection — **not proof the model you just called is dead** | Wait it out or retry after the stated time |

## Step 2: rebuild the combo from what's actually live

```bash
DATA_DIR=/opt/data/.omniroute node system/scripts/lib/omniroute_db.js optimize-models
```

This fetches each active provider's live model catalog (OpenRouter, NVIDIA,
Groq, Cerebras, Mistral, Google AI Studio), ranks free/large-context
candidates, test-calls up to 10 per provider (stopping at 3 confirmed live),
and rewrites `os-standard`/`os-precision` from whichever ones actually
respond. It never wipes a provider down to zero — an inconclusive result
(catalog fetch failed, or every candidate came back dead/cooled-down) leaves
that provider's existing entries untouched rather than deleting them.

This is what `omniroute_setup.sh` step 3 runs on every setup call — you
rarely need to invoke it directly, but do so when you want a fix *now*
instead of waiting for the next setup/boot:

```bash
bash system/scripts/omniroute_setup.sh --skip-cron --skip-smoke
```

**Known constraint:** one failed test candidate trips OmniRoute's cooldown,
so in practice a provider often gets only one real shot per run before
`optimize-models` gives up on it for that invocation (capped wait: 90s).
Re-running the command (or waiting for the next boot) picks up where it left
off — results only ever accumulate, never regress, so it's safe to run
repeatedly. If you need a provider fixed immediately, run it a few times in
a row a couple minutes apart rather than assuming one run is exhaustive.

Static fallback for when discovery genuinely can't run (offline, no
providers configured): `DEAD_MODELS` (hand-maintained blocklist of confirmed-
dead models) and `GOOD_MODEL` (a known-good large-context OpenRouter model)
in `omniroute_db.js` — applied via `node omniroute_db.js set-priority`
instead, if you specifically want the deterministic no-network version.

## Step 3: check the local context-length cache before blaming the combo

Hermes CLI caches each combo's advertised context window **locally** and
never re-checks it:

```bash
cat system/hermes_lite_home/context_length_cache.yaml
```

If a combo previously bottomed out at a small-context model, that number
sticks here even after the combo is fixed, and Hermes CLI will refuse to
even start ("context window of 32,768 ... below the minimum 64,000")
regardless of what's actually in the combo now. Clear it and Hermes
re-queries the live value on next call:

```bash
rm -f system/hermes_lite_home/context_length_cache.yaml
```

`omniroute_setup.sh` does this automatically after step 3 — but if you fixed
the combo by hand (direct DB edit) without running setup, do this manually
or the fix won't take effect.

## Adding a new provider

1. Get a free-tier API key (Google AI Studio: aistudio.google.com;
   Mistral: console.mistral.ai — both have genuine free tiers OmniRoute can
   use directly, bypassing OpenRouter's allowed-providers restriction).
2. Add `<PROVIDER>_API_KEY=...` to `/opt/data/.env`.
3. Run `bash system/scripts/omniroute_setup.sh` — `sync-keys` auto-creates
   the DB connection the first time the key appears (no dashboard needed),
   then `optimize-models` discovers what's live for it.
4. To wire in a provider `optimize-models` doesn't know about yet, add it to
   `PROVIDER_KEY_MAP` (env var name) and `fetchCatalog()` (its `/v1/models`
   response shape — most are OpenAI-compatible; Google AI Studio uses
   `models.list` and is handled separately) in `omniroute_db.js`. **Use
   OmniRoute's own internal provider id, not the display name** — check
   `grep -n "id: \"<name>\"" /usr/lib/node_modules/omniroute/src/shared/constants/providers/apikey/*.ts`
   first. Google AI Studio's id is `gemini`, not `google` — a connection
   created under the wrong id silently misroutes every call to a fallback
   aggregator instead of your key, and reports a bogus "expired" status with
   every model reading as dead. If a freshly-added provider's key tests
   fine directly against the vendor's API but every model comes back dead
   through the proxy, suspect this before suspecting the key.
5. If a new key still fails after the id is right, check the vendor's own
   account state, not just the key — 2026-08-28's Google key was completely
   valid but blocked by a **$0 monthly spend cap** (a Google Cloud billing
   setting, ai.studio/spend for AI Studio), unrelated to free-tier quota.
   Test directly against the vendor's API first (bypassing the proxy
   entirely) to isolate "is this OmniRoute or the account" — see the curl
   recipe below.

## Direct DB access (when the CLI won't do it)

```bash
DATA_DIR=/opt/data/.omniroute omniroute providers list          # connection status
DATA_DIR=/opt/data/.omniroute omniroute providers test-all       # live test every provider
```

For anything the CLI doesn't expose (inspecting/editing a combo's raw model
list, checking `call_logs`/`domain_circuit_breakers` for what actually
happened on a specific request), go straight to the SQLite DB — this is a
documented, normal way to operate this system, not a workaround:

```js
node -e "
const Database = require('/usr/lib/node_modules/omniroute/node_modules/better-sqlite3');
const db = new Database('/opt/data/.omniroute/storage.sqlite');
console.log(db.prepare(\"SELECT data FROM combos WHERE name='os-standard'\").get());
"
```

Encryption for `provider_connections.api_key`: AES-256-GCM, key derived via
`scryptSync(STORAGE_ENCRYPTION_KEY, 'omniroute-field-encryption-v1', 32)`
(`STORAGE_ENCRYPTION_KEY` lives in `/opt/data/.omniroute/.env`). See the
`encrypt`/`decrypt` functions in `omniroute_db.js` rather than reimplementing
this.

## Testing a specific model call directly (bypassing Hermes CLI)

Useful for isolating "is this OmniRoute's fault or the model's fault":

```bash
curl -s -X POST http://127.0.0.1:20128/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"openrouter/nvidia/nemotron-3-super-120b-a12b:free","messages":[{"role":"user","content":"ping"}],"max_tokens":5,"stream":false}'
```

**Always pass `"stream": false`** — the proxy defaults to Server-Sent-Events
chunks (`data: {...}` lines) otherwise, which breaks naive `res.json()`
parsing and looks like a malformed response if you're not expecting it.
