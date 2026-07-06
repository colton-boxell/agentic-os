# OpenAlice as an Execution Layer — Integration Assessment

Date: 2026-06-14
Repo cloned to: `/opt/data/agentic-os-root/workspace/trading/OpenAlice/` (version `0.50.0-beta.1`, AGPL-3.0)

## TL;DR / Verdict

**For a single-broker Alpaca paper account, OpenAlice is overkill. Keep the
direct Alpaca REST call that `strategy.py` already does.**

OpenAlice *can* technically sit in front of Alpaca — its Alpaca connector works,
its local HTTP API accepts orders, and our paper credentials connect
successfully (verified live, see below). But it is not a thin execution proxy.
It is a full **AI trading agent** (Claude/Codex-driven, Web UI, MCP server,
news collector, multi-asset research, cron, Electron desktop app) with a
git-style order workflow bolted underneath. You would be running ~5 long-lived
processes and a 270k-line monorepo to replace a single `requests.post`.

The only reason to adopt it would be a near-term plan to (a) trade multiple
brokers through one unified account abstraction, or (b) hand discretion to an
AI agent. Neither is implied by the current statarb system.

## What OpenAlice is, architecturally

"Your one-person Wall Street" — an AI agent for research → entry → management →
exit across equities/crypto/forex/commodities. Two long-lived processes under a
supervisor (`pnpm dev` = `scripts/guardian/dev.ts`):

- **Alice process** — agent runtime, ToolCenter (72 tools), market data, news,
  credential vault, Web UI, MCP server.
  - Web UI: `http://127.0.0.1:47331`
  - MCP server: `http://127.0.0.1:47332/mcp`
- **UTA service** ("Unified Trading Account" — the broker carrier):
  `http://127.0.0.1:47333`, Hono HTTP server, trading routes under
  `/api/trading`. **This is the execution layer.**

Core model is **"Trading-as-Git"**: orders are *staged* → *committed* (with a
message) → *pushed* (executed). Full history with commit hashes. A guard
pipeline runs pre-execution safety checks (max position, cooldown, whitelist).

## Environment / install

| Tool | Required | Found | OK? |
|------|----------|-------|-----|
| Node | engines say `>=20.0.0` (task said 22+) | **v20.19.2** | Yes — satisfies the repo's own engine constraint |
| pnpm | `pnpm@10.29.2` (packageManager field) | not installed; **got 10.29.2 via `corepack prepare pnpm@10.29.2 --activate`** | Yes |
| npm  | — | 9.2.0 | (not used; this is a pnpm workspace) |

- `corepack enable` + `corepack prepare pnpm@10.29.2 --activate` provisioned the
  exact pinned pnpm. **Do not use `npm install`** — it is a pnpm workspace
  (`pnpm-workspace.yaml`, turbo) and npm will not resolve `workspace:*` deps.
- `pnpm install` completed in ~21s. Postinstall (`fix-pty-perms`) ran clean.
  Build scripts for `ccxt`, `esbuild`, `electron-winstaller`, `msw`,
  `protobufjs` are not auto-approved (`pnpm approve-builds` to enable) — not
  needed for the UTA/Alpaca path.
- `pnpm dev` starts successfully. Boot prints a **first-run admin token** for
  the Web UI (saved to `data/config/auth.json`). The Web UI dev server (`vite`)
  runs from source; `ui/dist` is absent in dev (harmless warning).
- Default seeded UTAs include read-only Binance/Bybit/OKX crypto data feeds;
  these fail here with HTTP 403/451 (geo-blocked) and go "offline". **Irrelevant
  to Alpaca** — they're just default data sources.

## Alpaca paper support — confirmed working

Alpaca is a first-class native broker engine (`@alpacahq/alpaca-trade-api`,
`registry.ts` → `alpaca`). Preset `ALPACA_PRESET`
(`packages/uta-protocol/src/brokers/preset-catalog.ts`):

```
presetId: "alpaca"
presetConfig: { mode: "paper" | "live", apiKey, apiSecret }
```

`mode: "paper"` routes to `https://paper-api.alpaca.markets`.

### Live verification (our paper creds)

`POST http://127.0.0.1:47333/api/trading/test-connection` with our paper
key/secret returned **`success: true`** and the real paper account state:

- netLiquidation **$100,021.77**, buyingPower **$399,840.85**,
  dayTradesRemaining 3
- existing position: 1 NVDA @ avgCost 183.42, +$21.77 unrealized

So credentials reach Alpaca paper end-to-end through OpenAlice's UTA layer.

### How credentials are configured (important caveat)

Credentials live in `<dataDir>/config/accounts.json`, which is **AES-256-GCM
sealed** at rest (`src/core/sealing.ts`; key materialized at first boot). **You
cannot hand-edit a flat config file.** The intended path is the **Web UI setup
wizard** (or programmatic registration through Alice's
`/api/trading/config/...` endpoints), which validates via `test-connection`
then writes the sealed `accounts.json`. This is a real operational cost: there
is no "drop creds in a `.env`/JSON and go" path for a registered account.

## Can `strategy.py` submit orders to it programmatically?

**Yes, via local HTTP** — no SDK needed, just `requests`. Once an Alpaca-paper
UTA is registered (say id `alpaca-paper`), the relevant routes on
`http://127.0.0.1:47333/api/trading` are:

- `POST /uta/{id}/wallet/place-order` — **one-shot stage→commit→push (executes)**
- `POST /uta/{id}/wallet/close-position`
- `POST /uta/{id}/wallet/cancel-order`
- `GET  /uta/{id}/positions`, `/account`, `/orders`, `/market-clock`
- `GET  /uta` (list accounts), `GET /equity`

`place-order` body (Zod-validated; **all numerics are strings** for Decimal
precision):

```json
{
  "aliceId": "<broker-native symbol/contract key>",
  "action": "BUY" | "SELL",
  "orderType": "MKT" | "LMT" | ...,
  "totalQuantity": "10",          // or "cashQty"
  "tif": "DAY",
  "message": "statarb entry AAPL/MSFT z=2.1"   // required commit message
}
```

Mapping from the current payload: `side`→`action` (upper), `qty`→`totalQuantity`
(string), `type: market`→`orderType: "MKT"`, `time_in_force: day`→`tif: "DAY"`,
plus a required `message`. Note `symbol` is `aliceId` here — OpenAlice keys
contracts by a broker-native id, not a bare ticker, so you'd resolve the
symbol→aliceId once (via `/contracts/search` or the positions feed).

**Execution semantics:** the one-shot `place-order` route *does* push (executes)
immediately — `executeOneShotOrder` runs stage→commit→push and the design note
states "submitting a full order spec via a form IS the manual approval." The
human-approval gating only applies to the *AI agent's* `tradingPush` tool, not
to this HTTP route. So an automated Python caller is not blocked.

The UTA HTTP server binds `127.0.0.1` and (on this build) the trading routes
required **no auth token** locally — fine for a localhost-only setup, but it is
an unauthenticated order endpoint on the loopback interface; firewall/网络
exposure must stay closed.

## Cost/benefit vs. status quo

Current `strategy.py` execution (`execute_signals`, ~line 321) is a direct
`requests.post(f"{BASE_URL}/v2/orders", ...)` — 12 lines, zero extra processes,
zero extra dependencies, native Alpaca order schema.

Adopting OpenAlice would add:
- a Node 20 + pnpm 10 toolchain and a beta TS monorepo to maintain;
- ~5 background processes to supervise (Alice, UTA, MCP, web/vite, news/cron);
- a sealed-config + Web-UI-wizard onboarding step for credentials;
- a symbol→aliceId resolution layer;
- a payload rewrite to the UTA schema (string decimals, commit messages).

In exchange you'd gain: multi-broker abstraction, a guard pipeline (position
caps/cooldown/whitelist), order/trade git history, equity-curve snapshots, and
an AI-agent surface. **None of these are required by a single-broker paper
statarb loop.** The guard pipeline and audit history are the only pieces with
standalone value, and both are cheaper to replicate as ~30 lines of Python than
to inherit this stack.

## Concrete next steps (only if pursuing integration)

1. Run `pnpm dev`; open `http://127.0.0.1:47331`, enter the printed admin token.
2. Setup wizard → add broker → **Alpaca**, mode **Paper**, paste key/secret →
   Test Connection → save. Note the assigned account id (default
   `alpaca-paper`).
3. Confirm registration: `GET http://127.0.0.1:47333/api/trading/uta`.
4. In `strategy.py`, behind a flag, swap `execute_signals` to POST to
   `/api/trading/uta/alpaca-paper/wallet/place-order` with the schema above
   (string qty, `MKT`/`DAY`, a `message`). Resolve symbol→aliceId first.
5. Decide ops: keeping the Node stack alive 24/7, restart/supervision, and the
   unauthenticated-loopback exposure.

## Blockers / risks

- **Beta software**, explicit "not for live funds" caution; breaking changes
  expected.
- Credential config requires the **Web UI wizard** (sealed `accounts.json`) —
  no headless flat-file path verified.
- Symbol model mismatch (aliceId vs ticker) needs a resolution shim.
- Heavy operational footprint for a single-broker use case.

## Recommendation

**Stay on the direct Alpaca paper REST call.** Revisit OpenAlice only if/when
the system needs genuine multi-broker routing or an AI-agent execution surface.
If the appeal is the guard pipeline or audit trail, implement those directly in
Python — far less surface area than adopting this monorepo.
