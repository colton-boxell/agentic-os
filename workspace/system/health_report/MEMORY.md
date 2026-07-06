# System Health Sentinel — MEMORY.md

## Current State (Updated Nightly)

**Last Run:** Not yet executed
**Status:** Pending first nightly run
**Health Baseline:** Not yet established

## Scope — What I Check (Only These 5 Things)

| Check | Target | Healthy Threshold |
|---|---|---|
| Disk space | /opt/data | >5 GB free |
| Vector index | memory/vectors/index.db | ≤7 days old |
| API keys | /opt/data/.env | All 5 keys present |
| Trading API | Alpaca paper endpoint | <5s, equity>0, ACTIVE |
| Telegram delivery | Bot API → chat 6642482228 | HTTP 200 |

## What I Do NOT Check (Vera Owns These)

- Agent heartbeats / log analysis
- Cron job success rates / error counts
- Agent scheduling / triggering
- Cross-agent synthesis / failure diagnosis
- Learning routing / SOUL.md governance

## Key Infrastructure Paths

- **OS_ROOT:** /opt/data/agentic-os-root
- **Logs (for preflight only):** /opt/data/agentic-os-root/system/logs/
- **Vector Index:** /opt/data/agentic-os-root/memory/vectors/index.db
- **Trading State:** /opt/data/agentic-os-root/data/trading/portfolio_state.json
- **API Keys:** /opt/data/.env
- **Hermes Config:** /opt/data/config.yaml

## Telegram Delivery Target

- **Chat ID:** 6642482228
- **Bot Token:** From /opt/data/home/.claude/channels/telegram/.env
- **Parse Mode:** HTML

## Nightly Output Locations

- **Raw Report:** /opt/data/agentic-os-root/data/system/health_report/nightly_YYYY-MM-DD.md
- **Vera Health Log:** /opt/data/agentic-os-root/data/vera/health_report.md (append)
- **Learnings:** /opt/data/agentic-os-root/workspace/system/health_report/LEARNINGS.md (proposed rules)

## Preflight Integration

The health report script calls preflight.sh with job_id="system_health_report" before running health checks.