# Iris — Planning & Decomposition Agent (`system.iris`)

**Status:** Design approved 2026-07-05 · pending spec review
**Author:** Claude (brainstormed with Colton)
**Project:** `orchestrator` (shares Vera's workspace)

---

## 1. Purpose

Iris is a triggered planning agent that turns *intent* into a concrete
*implementation path*. Each run it reads the layer's `GOALS.md`, the current
`TODO.md`, and the **actual filesystem state**, computes the gap between them,
and writes a TODO that describes the path to a completed automation loop.

Iris works at two altitudes ("both, layered"):

- **Global** (`/opt/data/agentic-os-root/docs/TODO.md`) — portfolio / business
  milestones per income stream.
- **Project** (`workspace/<project>/TODO.md`) — per-project wiring-to-autonomy:
  what remains before the project runs end-to-end on its own.

Iris is **subordinate to Vera**. She does not run on a clock; Vera triggers her
(via a `rules.yaml` entry) when TODOs go stale, and Colton can run her by hand.

Iris does not build, research, or trade. She reads goals, audits reality, and
writes the path between them.

---

## 2. Definition of "done" (the automation loop)

The end-state Iris plans toward, per altitude:

- **Project autonomy:** the project's pipeline runs end-to-end with no human
  step left — script wired and executable, agent registered in the manifest,
  schedule present (or intentionally `null`), output produced on a fresh
  cadence, logs show successful runs.
- **Portfolio loop:** each income stream both *produces* and *measures* revenue
  autonomously (ties to the P1 revenue-ledger goal in the current `docs/TODO.md`).

---

## 3. Persona & registration

- **Name:** Iris. Sharp systems analyst — reads the whole tree, names what's
  missing, writes the path to done. Terse, fact-driven, no padding (matches
  Vera's house voice).
- **`agent_id`:** `system.iris`
- **`project`:** `orchestrator`
- **`schedule`:** `null` (triggered, not scheduled)
- **`script`:** `/opt/data/agentic-os-root/workspace/scripts/iris_plan.sh`
- **`soul`:** `workspace/orchestrator/iris/SOUL.md`
- **`memory`:** `memory/agents/system.iris.md` (+ `.learnings.md`)
- **`log`:** `system/logs/system.iris.log`
- **`output_dir`:** `data/iris` (run manifests / audit snapshots)
- **`tools`:** `hermes_plain` (`:free` OpenRouter model only)

**Registration route:** `orchestrator/PROJECT.yaml` is currently single-agent
(`system.vera`). At build time, prefer the canonical route — extend it to the
multi-agent PROJECT.yaml variant (add Iris as a second agent) and run
`system/scripts/sync_workspace.py` (idempotent) to emit `agents/system.iris.yaml`
and patch `system/manifest.json`. If `sync_workspace.py` does not support two
agents in one PROJECT.yaml, fall back to **direct registration** mirroring the
existing `system.vera` / `system.network_coordinator` pattern (hand-write
`agents/system.iris.yaml` + patch the manifest). Verify which the sync supports
before choosing.

---

## 4. The script — `workspace/scripts/iris_plan.sh`

Bash entrypoint (mirrors `orchestrator.sh`): sets `OS_ROOT`/`HERMES_HOME`, runs
`preflight.sh`, then execs a Python worker (`system/scripts/iris_plan.py`) that
holds the real logic.

### Invocation

| Command | Effect |
|---|---|
| `iris_plan.sh` (no args) | **Default = `--all`.** Required: Vera calls it with no args via `Popen([script])`. |
| `iris_plan.sh --global` | Rewrite `docs/TODO.md` only |
| `iris_plan.sh <project>` | Write `workspace/<project>/TODO.md` only |
| `iris_plan.sh --all` | Every registered project + global |
| `--dry-run` | Print proposed TODO(s) to stdout / log; write nothing |

**Zero-arg default is a hard requirement** — Vera's `act()` runs
`subprocess.Popen([script])` with no arguments and stdout/stderr to `DEVNULL`,
so all human-facing output must go to `system/logs/system.iris.log`.

---

## 5. Core idea — deterministic gap audit feeds the LLM

Before any inference, the Python worker gathers **verified facts** into an
"autonomy checklist" per project. The LLM reasons over facts, not guesses — this
is what makes "compare to filesystem" real.

| Signal | How it's checked |
|---|---|
| `PROJECT.yaml` present & registered in manifest | file exists + key in `manifest.json` |
| `script` exists & is executable | `os.access(path, X_OK)` |
| `schedule` present (or intentionally `null`) | manifest field |
| `output_dir` producing output | dir non-empty + recent mtime |
| logs show recent successful runs | tail `system/logs/<agent>.log` |
| `SOUL.md` / `GOALS.md` / memory present | file exists |

Inputs assembled per layer, passed to Hermes:
1. `GOALS.md` for the layer. **If missing or empty → Iris flags "goal
   undefined" in the TODO and does not invent one.**
2. The current `TODO.md` (for continuity / to preserve locked blocks).
3. The autonomy-checklist facts (project mode) or the per-stream status roll-up
   (global mode).

---

## 6. Output contract

### Project `TODO.md`
Sections, in order:
1. **Goal** — restated from `GOALS.md` (or a "⚠ goal undefined" flag).
2. **Autonomy checklist** — the §5 signals as ✓ / ✗ with the observed fact.
3. **Next actions** — ordered implementation path from current state to
   end-to-end autonomy.
4. **Blockers** — anything preventing the next action (missing dependency,
   external gate, decision needed).

### Global `docs/TODO.md`
Portfolio milestones per income stream. **Safeguards (Iris has full write
authority — safeguards make that safe, not gated):**
- **Git commit before every rewrite.** Iris commits the pre-write state of the
  target file to the OS repo so no version is ever lost.
- **Human-locked blocks honored.** Any content between
  `<!-- human-locked -->` and `<!-- /human-locked -->` is copied through
  verbatim, never regenerated. Colton's hand-ranked P1/P2/P3 judgment lives in
  such a block.

---

## 7. Vera subordination (the trigger)

Vera is a rules engine: `load_rules()` reads `system/vera/rules.yaml`,
`evaluate_trigger()` tests each against system state, `act()` executes. The
`trigger_script` action already runs an agent's `script` via
`subprocess.Popen([script])`.

Three coordinated changes make Iris Vera-invokable **without human approval**
(explicitly authorized by Colton, including the SOUL edit):

1. **`system/vera/rules.yaml`** — add a rule whose trigger is a staleness
   condition (a `GOALS.md` newer than its sibling `TODO.md`, or a project dir
   with no `TODO.md`), with `action.type: trigger_script`,
   `action.params.script: .../iris_plan.sh`, `action.params.agent: system.iris`,
   and a throttle (e.g. `throttle_minutes: 720`) so re-planning can't thrash.
   Use the existing dependency-staleness trigger type
   (`depends_on` / `target_path` / `target_stale_hours`); verify exact field
   names against `orchestrator.py` at build.
2. **Vera's `SOUL.md`** — add one line under Operating Principles documenting
   that Vera owns the planning trigger and delegates goal→TODO decomposition to
   Iris. Documents policy; the rule is the functional part.
3. **Manifest** — Iris registered (from §3) so `act()` and the drift checker
   recognize her.

No edit to `orchestrator.py` is required — the generic `trigger_script` path
already handles a new agent script.

---

## 8. Boundaries

- `no_soul_modification` (Iris never edits any SOUL — including her own).
- **Writes only `TODO.md` files + her own memory/output.** No code, no
  `PROJECT.yaml`, no manifest edits, no other agents' files.
- Advisory on anything spending money or publishing externally.
- Free-tier (`:free`) Hermes models only.
- Preserves `human-locked` blocks; commits before overwriting.

---

## 9. Testing

`--dry-run` first, then a real run, verifying against ground truth:

1. **Project mode** on a real project (`amazon_storefront`): autonomy checklist
   matches the actual filesystem (script executable?, output_dir populated?,
   registered?); next-actions are the true remaining wiring.
2. **Missing goal:** point at a project with no `GOALS.md` → confirm the TODO
   flags "goal undefined" and invents nothing.
3. **Global mode:** run `--global`; confirm a `human-locked` block survives
   byte-for-byte and a pre-write git commit was created.
4. **Zero-arg:** run `iris_plan.sh` with no args → confirm it behaves as
   `--all` and writes nothing to stdout that a `DEVNULL` background run needs.
5. **Vera path:** hand-add the rule, force the staleness condition, run one
   `orchestrator.py` pass, confirm Iris launches and the log records it.

---

## 10. Build order (for the plan)

1. Iris SOUL + memory stubs + `GOALS.md` convention note.
2. `iris_plan.py` worker: fact audit → Hermes → TODO writer (with safeguards).
3. `iris_plan.sh` entrypoint + zero-arg default.
4. Registration (PROJECT.yaml multi-agent + sync, or direct) + manifest.
5. Vera integration: `rules.yaml` rule + SOUL line.
6. Test pass (§9); commit.
