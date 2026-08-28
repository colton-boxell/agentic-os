# Agentic OS

The Agentic OS exists to maximize profit through diversified digital income streams, minimize risk, and optimize lifestyle and productivity. Claude is the context, memory, and planning layer — the interactive counterpart to Vera's autonomous orchestration. Claude handles real-time work (code, planning, analysis, agent consultation); Vera handles scheduled background coordination.

**OS root:** `/opt/data/agentic-os-root/` (all relative paths below are from here)

## Container / VPS topology

This Claude Code session runs inside a Docker container (`containerd`/overlayfs, `/.dockerenv` present, hostname = container ID, internal IP on a `172.16.x.x` bridge) — not directly on the host. The container sits on a Hostinger VPS reachable at `$TRAEFIK_HOST` (`srv1698338.hstgr.cloud`), fronted by a Traefik reverse proxy running on the host (not visible from inside this container — no docker socket, no Traefik config file mounted here).

- Postiz (`/opt/postiz`) is the known-working precedent for exposing an HTTP endpoint from this box: its full stack (Postgres, Redis, Temporal, pm2 apps) runs *inside this same container* on `127.0.0.1` ports, not as separate sibling containers — `workspace/scripts/postiz_watchdog.sh` keeps it alive.
- The public-hostname→container routing itself is provisioned at the host/Hostinger-panel level and is **not inspectable or editable from inside this session** (confirmed 2026-08-21: no `/var/run/docker.sock`, no `*traefik*` files found anywhere under this container's filesystem, no trace of the account below inside the container).
- Postiz's Traefik route/port mapping was set up via a **host-level VPS user, `aos-deploy`** — this account lives on the underlying Hostinger host, not inside this container. Per the user (2026-08-21): `aos-deploy` has appropriate permissions for Claude to act as it, and **Claude should default to `aos-deploy` for any host-level hop** (e.g. wiring a new Traefik route/port mapping for a service running in this container) rather than asking a human to do it.
- **Practical implication — verified working 2026-08-21:** run the service on a local port inside this container (Postiz-style), then hop to the host as `aos-deploy` to wire the public Traefik route:
  ```
  ssh -i /opt/data/home/.ssh/aos_deploy_ed25519 aos-deploy@172.16.1.1
  ```
  Host is the **docker bridge gateway IP** (`172.16.1.1`, from `/proc/net/route`'s default route), not the public `$TRAEFIK_HOST` hostname — that's unreachable from inside this container. Full setup notes/gotchas: [[reference_aos_deploy_ssh]] memory.

| File | Purpose |
|---|---|
| `GOAL.md` | Top-level OS goal — vision, strategy, milestones, portfolio intent. Read by Iris (portfolio planning) and Vera (synthesis "north star" context) |
| `system/manifest.json` | Authoritative agent registry — agents, schedules, data domains |
| `system/policies/global.md` | Live authority on agent permissions and external action boundaries |
| `system/vera/state.json` | Vera's runtime state — last pass, triggers issued, synthesis timestamps |
| `system/vera/rules.yaml` | Vera's trigger rules — what she reacts to and how |
| `system/logs/` | All agent logs (structured: timestamp, agent id, action, outcome) |
| `workspace/<name>/` | Project working directories (real dirs; formerly `/opt/data/projects/`) |
| `memory/agents/<agent_id>.md` | Agent memory. Validated lessons live alongside in `<agent_id>.learnings.md` — ARCHITECTURE.md tenet 5 requires every registered agent to have one |
| `docs/PROJECT_TEMPLATE.yaml` | Template for registering new projects into the OS |
| `ARCHITECTURE.md` | Six architecture tenets — **required reading before creating a project**; mechanically checked by `architecture_audit.py` |
| `AGENTS.md` | Conventions for agents invoking Claude as an inference backend (not interactive coding) |
| `department/<division>/` | **Generated** agent registry — written by the sync from each `PROJECT.yaml`; never hand-edit |
| `products/<name>/PRODUCT.yaml` | Revenue-stream records feeding the CRM spine (`system/scripts/crm.py`) |

> **Layout note:** projects are real directories under `workspace/`. `/opt/data/projects/` is an inert pre-2026-07-05 rollback snapshot — never reference it. Since 2026-08-16 the generated agent registry lives under `department/<division>/`, not `agents/`.

**Useful commands:**
\`\`\`bash
python3 system/scripts/gen_org.py --check          # ORG.md drift check (it is generated)
python3 system/scripts/architecture_audit.py --all # tenet compliance → system/logs/architecture_gaps.jsonl
python3 system/scripts/sync_workspace.py            # register workspace/ → department/ + manifest (idempotent)
python3 system/scripts/crm.py report                # render data/crm/pipeline.md from the deal ledger
system/scripts/hermes_route.sh {omniroute|direct}   # inference routing toggle
\`\`\`

## Session start

At the start of every session:
1. Read `system/vera/state.json` — surface last pass time, triggers issued, pending flags
2. Tail `system/logs/vera.log` (last 20 lines) — catch recent failures or zero-action passes
3. Report a 2–3 line OS status: Vera last run, notable triggers, anything requiring attention

Be quiet if everything is clean. Surface issues without being asked.

## Project lifecycle

Every project follows the same flow. Do the steps in order; the OS automates the rest.

1. **Create** — real directory under `workspace/<name>/` containing `GOALS.md` (the goal plus a "done when" block that defines verifiable success) and `SOUL.md` (mission, operating principles, agent roster with human personas). Model them on an existing active project's `SOUL.md`/`GOALS.md` (e.g. `workspace/calendar_sync/`).
2. **Register** — copy `docs/PROJECT_TEMPLATE.yaml` to the project root as `PROJECT.yaml`, keep exactly one variant (single-agent / multi-agent / workspace_only), and fill in agent_id, capabilities, **boundaries**, tools, and schedule+script (both or neither). The nightly sync (`system/scripts/sync_workspace.py`, 21:30 MT, idempotent) writes each agent to `department/<division>/<agent>.yaml` and patches `system/manifest.json` (additive, never clobbers). A new agent must carry `category`, `division`, and `reports_to` — without them `consult_router`'s `__division_lead__` resolution finds no reviewer and the agent routes unreviewed.
3. **Orchestrate** — Vera picks up registered agents via `system/vera/rules.yaml`. Agents have human personas but are `authority: advisory` unless the manifest says otherwise: they produce outputs for human review, they do not execute externally.
4. **Plan** — Iris (`system.iris`) generates each project's `TODO.md` and the global `docs/TODO.md` from `GOAL.md` plus filesystem state; both are fully Iris-owned, don't hand-write their content. The `<!-- human-locked -->` sentinel Iris preserves verbatim exists for one live purpose only — the Kanban dashboard's proposal intake (`workspace/mercurial_dashboard/server/proposals.mjs`) — not a general human-authored carve-out.
5. **Network & inference** — agents reach the web only through Ren (`network_coordinator`); inference routes through Hermes, which fans out across free-tier providers via the loopback OmniRoute proxy (`127.0.0.1:20128`). Default combo `os-standard` (OpenRouter → NVIDIA NIM → fallbacks); structured-output agents use `os-precision`. Toggle with `system/scripts/hermes_route.sh {omniroute|direct}`. Never wire an agent to a paid model or a direct network call.

**Before coding in any project, read its `SOUL.md` and `GOALS.md`.** They are the project-specific instructions — this file deliberately does not duplicate them.

## Behavioral guidelines

### 1. Think before coding

- State assumptions explicitly. If multiple interpretations exist, present them — don't pick silently.
- Check `system/manifest.json` before assuming what an agent can do or which data domain it owns.
- Check `system/policies/global.md` before anything externally visible or agent-boundary-adjacent.

### 2. Simplicity first

- New automation scripts source `system/scripts/lib/common.sh` and follow its conventions and the existing patterns in `workspace/scripts/`; system timezone is America/Edmonton.
- Free-tier models only (`:free` on OpenRouter), except the monthly Chinook Brief research artifact, which is explicitly authorized to escalate to paid `claude -p` (the same 	`build:` worktree path as manual builds) to lift the free-tier quality ceiling on that paid artifact only _ daily and weekly stay on `:free`. No new paid API dependencies without human approval.

### 3. Surgical changes

- Autonomous self-modification is governed by the `self_modify` SecOps gate — see `ARCHITECTURE.md` §Self-modification for current scope. A human-directed edit in conversation is unaffected.
- Leave pre-existing dead code alone (mention it, don't remove it).

### 4. Goal-driven execution

**Success criteria come from GOALS.md. Loop until verified.**
- A project's "done when" block is the acceptance test — verify against it, not against "the code runs."
- Automation is verified through `system/logs/`: structured entries, errors surfaced. Silent failure is a policy violation.

## Hard invariants

- No agent output reaches an external platform or person without human approval (sole exception: `system.daily_brief` → Telegram).
- Never fabricate or infer data — read it from source files.
- Treat Vera's log as ground truth for what has run; don't re-trigger what she already handled.
- Hermes is the inference layer; it routes through the loopback OmniRoute proxy (Ren-exempt — loopback-only, not external egress). Ren gates all other agent network access. Don't bypass either.
- Trading operates on paper capital only; live capital requires explicit written approval.
