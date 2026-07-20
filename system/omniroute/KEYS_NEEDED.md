# OmniRoute — provider keys to obtain

Companion to `docs/superpowers/plans/2026-07-19-omniroute-inference-proxy.md` (Task 2).
All free tier. Minimum viable = #1 + #2 (survives the single-provider outage class).

| # | Provider | Status | Notes | Combo |
|---|---|---|---|---|
| 1 | OpenRouter | ✅ existing (`OPENROUTER_API_KEY`) | reuse existing | both (primary) |
| 2 | Cerebras | ✅ obtained (`CEREBRAS_API_KEY`) | ~1M tokens/day | both |
| 3 | NVIDIA NIM | ✅ obtained (`NVIDIA_API_KEY`) | ~40 rpm | os-precision |
| 4 | Cloudflare Workers AI | ⚠️ token only (`CLOUDFLARE_API_TOKEN`) — **Account ID still needed** | Workers AI REST needs Account ID + token; get Account ID at dash.cloudflare.com (right sidebar) → add as `CLOUDFLARE_ACCOUNT_ID` | os-standard |
| 5 | Groq | ✅ obtained (`GROQ_API_KEY`) | generous free rpm | os-standard |

Keys staged in `/opt/data/.env` (2026-07-19, mode 640 root:hermes). When OmniRoute
is installed (plan Task 2), enter them into its dashboard/config from there — real
provider keys live inside OmniRoute; Hermes only talks to the loopback proxy.
