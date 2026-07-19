# OmniRoute Inference Proxy — Design

**Date:** 2026-07-19
**Status:** Approved (design); implementation plan pending.
**Author:** Claude (brainstormed with Colton)
**Repo evaluated:** https://github.com/diegosouzapw/OmniRoute (MIT)

## Problem

The OS's inference layer (Hermes) routes every agent call through a single
provider — OpenRouter `:free` models. Documented failure modes:

- **Single-provider outage takes the whole OS down.** 2026-06-28: OpenRouter hit
  its monthly budget cap and returned `403 Budget limit exceeded` for 14+ hours.
  Every agent using Hermes silently failed; Vera re-triggered `career_priya_stale`
  hourly against an already-exhausted budget (240+ wasted calls). Sources:
  `memory/agents/system.network_coordinator.md`, `career.priya.learnings.md`,
  `career.jordan.learnings.md`.
- **Free-models-per-day quota ceiling** on the single account
  (`docs/AUTOMATIONS.md:13`).
- **Fragile structured extraction** from free models — the automated social-post
  reviewer is disabled for this reason (`docs/TODO.md:94`).

The `hermes -z` silent-swallow bug is already fixed in-OS via
`hermes_call_with_retry` (`system/scripts/lib/common.sh`) and is out of scope.

## Goal / Done-when

- Hermes serves two logical model tiers through OmniRoute.
- Killing the primary provider (OpenRouter) still returns a completion via the
  next provider in the chain — the 2026-06-28 outage class is survivable.
- A single env flip cleanly rolls back to the direct-OpenRouter path.

## Invariant amendment (approved)

The hard invariant *"inference routes through Hermes on OpenRouter `:free`
models"* is amended to:

> Inference routes through Hermes. Hermes may fan out across multiple free-tier
> providers via a loopback OmniRoute proxy. All providers remain free-tier
> (`:free` / documented free tiers only). No paid model without written approval.

The invariant *"network only through Ren (`network_coordinator`)"* is amended to:

> Inference egress runs through the Hermes/OmniRoute layer (loopback,
> Hermes-only client). All **other** (agent-initiated) network — web fetch,
> scraping — still routes through Ren.

OmniRoute is classified as **Ren-exempt inference infrastructure**, the same
category Hermes→OpenRouter already occupied.

## Architecture

```
agent scripts ──► hermes CLI ──► OmniRoute (127.0.0.1:PORT, OpenAI-compat)
                  (base_url swap  │
                   only)          ├─► [os-precision] OpenRouter strong :free → Cerebras → NVIDIA NIM
                                  └─► [os-standard]  OpenRouter :free → Cloudflare AI → Groq-free → …
```

- **OmniRoute** runs as a loopback `systemd` service on the Hermes host
  (`/opt/hermes`), bound to `127.0.0.1` only. Installed from the published,
  **version-pinned** package; telemetry off.
- **Locked-down config:** enable ONLY multi-provider routing + circuit-breaker /
  model-lockout / connection-cooldown. Disable geo-bypass, TLS-stealth, proxy
  marketplace, token compression, and vector memory.
- **Hermes is reconfigured, not rewritten.** Its OpenAI `base_url` points at
  OmniRoute instead of `openrouter.ai`. Existing call sites
  (`hermes chat -Q -q`, `system/scripts/hermes_lite.py`, and
  `hermes_call_with_retry` in `common.sh`) keep working unchanged.
- **Credentials:** OpenRouter key reused; each added free provider gets its own
  key in `/opt/data/.env` (existing `root:hermes 640` handling). No provider is
  mandatory — OmniRoute degrades to whatever keys are present.

## Tiers

OmniRoute exposes two logical model names, each backed by an ordered, free-only
fallback chain ("combo"):

| Logical model | Backing chain (ordered, free only) | Consumers |
|---|---|---|
| `os-standard` (default) | OpenRouter `:free` → Cloudflare AI → Groq-free → … | Narrative briefs: Jordan, Priya, daily brief, cross-agent synthesis |
| `os-precision` | strongest free instruct model (OpenRouter) → Cerebras → NVIDIA NIM | Structured/JSON call sites: contracting lead structuring, storefront scout, the (currently disabled) social reviewer |

**Provider shortlist (confirmed):** OpenRouter (primary), Cerebras, NVIDIA NIM,
Cloudflare Workers AI, Groq. The other ~260 OmniRoute providers stay
unconfigured.

**Signaling seam (surgical):** Hermes' default model becomes `os-standard`, so
the majority of call sites need zero change. Structured call sites opt into
precision via a model override:

- `system/scripts/hermes_lite.py` gains an optional `--tier precision` flag that
  appends `-m os-precision` to the underlying `hermes chat` invocation.
- Shell structuring calls add `-m os-precision` directly.

Estimated blast radius: ~4–5 changed lines across the structuring call sites,
each traceable to this change.

## Cutover & rollback

- Cutover is a one-line flip: an env var (`HERMES_OPENAI_BASE`) selects OmniRoute
  vs. direct OpenRouter.
- Rollback is the same flip in reverse — point Hermes back at OpenRouter, no code
  redeploy, old path restored.

## Failure behavior (preserved)

When every provider in a combo is exhausted/erroring, OmniRoute returns an error,
Hermes exits non-zero, and the existing reliability contract
(`docs/AUTOMATIONS.md` §Reliability: `hermes_call_with_retry` → one Telegram
alert → previous outputs left untouched) fires exactly as today. Net effect:
alerts become *rarer*, not different in shape.

## Testing

1. **Unit** — OmniRoute config validates; both logical models (`os-standard`,
   `os-precision`) resolve to a provider chain.
2. **Integration** — a smoke script calls both tiers through the loopback and
   asserts a non-empty completion.
3. **Failover drill** — null the OpenRouter key; confirm a call still succeeds
   via the next provider (proves the 2026-06-28 outage class is survivable).
4. **Rollback drill** — flip `HERMES_OPENAI_BASE` back; confirm the direct
   OpenRouter path still works.

## Out of scope

- The `hermes -z` silent-swallow bug (already fixed).
- Compression, geo-bypass, stealth, vector memory, MCP/A2A control surfaces.
- Any paid provider or paid tier.
- Per-agent model tuning beyond the two-tier split (revisit only if a concrete
  quality gap appears).

## Non-obvious dependencies / risks

- **Trust surface:** a large third-party Node service holds provider keys.
  Mitigated by loopback-only binding, version pinning, telemetry off, and no
  inbound exposure.
- **Provider model-name drift:** free model IDs change; the combo config is the
  single place to update them.
- **Node runtime** (v22+) must be present/maintained on the Hermes host.
