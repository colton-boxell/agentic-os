# Agentic OS Starter Kit

A self-hosted, multi-agent orchestration system for technical teams who want an AI agent infrastructure they own completely — no vendor lock-in, no SaaS dependencies, no per-seat pricing.

**What it is:** Vera (a stateless scheduler) reads a manifest of agents, evaluates trigger rules, and routes work via a file bus. Agents are plain Python or bash scripts with a structured SOUL.md defining their persona, boundaries, and capabilities. The whole system runs on cron.

**What it is not:** a hosted platform, a framework with mandatory abstractions, or a product that requires a paid account to operate.

---

## Requirements

- Python 3.10+
- `pyyaml` (`pip install pyyaml`)
- `bash` 4+
- An [OpenRouter](https://openrouter.ai) account (free tier works — set `OPENROUTER_API_KEY`)
- Linux/macOS with `cron`

---

## Setup (10 steps)

**1. Clone and set OS_ROOT**

```bash
git clone <repo-url> agentic-os
cd agentic-os
export OS_ROOT="$(pwd)"
```

**2. Install Python dependencies**

```bash
pip install pyyaml
```

**3. Set your OpenRouter API key**

```bash
echo "OPENROUTER_API_KEY=sk-or-..." > .env
```

Or export it directly: `export OPENROUTER_API_KEY=sk-or-...`

**4. (Optional) Set Telegram credentials for the board gateway**

```bash
echo "TELEGRAM_BOT_TOKEN=..." >> .env
echo "TELEGRAM_CHAT_ID=..." >> .env
```

Without these, `board_gateway.sh` runs in dry-run mode — approval cards print to stdout instead of sending.

**5. Make scripts executable**

```bash
chmod +x system/scripts/*.py system/scripts/*.sh system/scripts/guardrails/*.sh
chmod +x workspace/example_agent/scripts/invoke.sh
```

**6. Register the example agent**

```bash
python3 system/scripts/sync_workspace.py
```

You should see: `agents registered: 1 (example.agent)`

**7. Run Vera once manually**

```bash
python3 system/scripts/orchestrator.py
```

Expected output includes `=== vera start ===`, `Loaded 3 rule(s)`, and `=== vera end ===`. Check `system/logs/vera.log`.

**8. Send a test bus message**

```bash
python3 - <<'EOF'
import json
msg = {
  "id": "hello-001",
  "from": "system.vera",
  "to": "example.agent",
  "subject": "Hello from Vera",
  "body": "This is a test message.",
  "thread": None,
  "type": "request",
  "ts": "2026-01-01T12:00:00-07:00"
}
with open("/tmp/test_msg.json", "w") as f:
    json.dump(msg, f)
EOF
python3 system/scripts/bus.py send /tmp/test_msg.json
```

**9. Run Vera again to route the message**

`bus_routing` throttles to once every 5 minutes (see `system/vera/rules.yaml`), so if you ran step 7 less than 5 minutes ago, wait for the throttle window to clear before rerunning — otherwise this pass is a silent no-op.

```bash
python3 system/scripts/orchestrator.py
```

Check `system/bus/example.agent/processed/` for the routed message and `system/bus/system.vera/inbox/` for the reply memo.

**10. Install cron**

```bash
# Add to crontab (crontab -e):
OS_ROOT=/absolute/path/to/agentic-os

# Active hours: every 10 minutes
*/10 8-18 * * * python3 $OS_ROOT/system/scripts/orchestrator.py >> $OS_ROOT/system/logs/vera.log 2>&1

# Overnight: hourly
0 0-7,19-23 * * * python3 $OS_ROOT/system/scripts/orchestrator.py >> $OS_ROOT/system/logs/vera.log 2>&1

# Guardrail sweep: daily
47 20 * * * python3 $OS_ROOT/system/scripts/guardrails/ttl_sweep.py >> $OS_ROOT/system/logs/guardrails.log 2>&1
```

---

## Adding your first real agent

1. Copy `workspace/example_agent/` to `workspace/your_agent/`
2. Edit `SOUL.md` — define mission, vision, and protected boundaries
3. Edit `GOALS.md` — write a "done when" block with measurable criteria
4. Edit `PROJECT.yaml` — set `agent_id`, `capabilities`, `invoke`, and `data_domain`
5. Run `sync_workspace.py` to register it
6. Add a rule to `system/vera/rules.yaml` if you want Vera to schedule it
7. Run `orchestrator.py` and watch `system/logs/vera.log`

See `CONTRIBUTING.md` for the full SOUL.md specification and guardrail conventions.

---

## Key paths

| Path | Purpose |
|---|---|
| `system/scripts/orchestrator.py` | Vera — the scheduler |
| `system/scripts/vera_workflows.py` | Hermes workflow handlers |
| `system/scripts/bus.py` | File bus CLI |
| `system/scripts/hermes_lite.py` | OpenRouter inference wrapper |
| `system/scripts/guardrails/` | Self-improvement guardrail stack |
| `system/bus/` | Message store (`<agent>/inbox/`, `<agent>/processed/`, `_open/`) |
| `system/vera/rules.yaml` | Trigger rules (edit to add schedules) |
| `system/manifest.json` | Agent registry (managed by `sync_workspace.py`) |
| `workspace/<name>/` | Project directories |
| `memory/agents/<id>.md` | Per-agent persistent memory |

---

## Architecture

See `ARCHITECTURE.md` for a full explanation of how Vera, the bus, guardrails, and agents relate.

## License

MIT — see `LICENSE`.
