# Judge0 Coding Drills — Design Spec

**Date:** 2026-07-18
**Status:** Approved for implementation planning
**Owner build split:** Colton hand-codes the dashboard bridge + panel (the manual-coding practice); this spec + the Docker Compose file + the `exam-generator` coding mode are provided.

## Purpose

Add a **hands-on coding practice** counterpart to the dashboard's existing spaced-repetition MCQ drill system (`src/components/study/`). Today study is multiple-choice only (Network+, Security+, Red Seal, etc.). Judge0 adds a *write code → execute → grade against hidden tests* loop, scoped to **automation/scripting** (Python + Bash) tied to the IT/instrumentation credential path.

The integration is intentionally structured so the meaningful build surface (dashboard bridge endpoints + React panel) is hand-coded by Colton as a manual-coding exercise, while the heavy infra (Judge0 CE) and problem authoring are provided.

## Non-goals

- No general DSA/interview problem set (scope is automation/scripting).
- No public exposure of the execution engine.
- No paid APIs or external model calls (free-tier / local-only invariant).
- No new SR algorithm — reuse the existing scheduler.

## Architecture

Three layers, each following an existing OS/dashboard convention.

### Layer 1 — Execution engine (infra; provided, deployed by Colton)

**Deployment target: the VPS *host* (`2.24.123.127`), NOT inside the dashboard container.** The dashboard runs in a container (`172.16.1.2`, cgroups v2 unified) with no local Docker daemon; nested privileged Docker there fails on cgroup delegation. The host is a KVM VM with a real kernel, so `isolate` gets genuine cgroup access. Judge0's privileged worker is a child of the host daemon, not nested in the session container.

Judge0 CE via Docker Compose on the host:

- Services: `server`, `workers`, `db` (Postgres), `redis`.
- **Publish the server on the internal bridge interface only: `172.16.1.1:2358:2358`** — never `2358:2358` (which Docker would bind to `0.0.0.0` = the public IP). Bound to `172.16.1.1`, only the host and the dashboard container can reach it; port 2358 never answers on `2.24.123.127`. Verify the host firewall does not open 2358 publicly. This satisfies the hard invariant that no agent surface reaches an external platform.
- Sandbox config (`judge0.conf`): `enable_network=false`, `max_cpu_time`, `max_memory`, `max_processes_and_or_threads` capped to conservative values. Each submission runs in the `isolate` sandbox (requires privileged Docker — available on the host).
- Network path: the in-container bridge reaches the host at gateway **`172.16.1.1`** (confirmed from the container route table). Base URL is a `JUDGE0_URL` env var, default `http://172.16.1.1:2358`.
- Health probe: bridge does `GET ${JUDGE0_URL}/languages` — a periodic check writes a structured line to `system/logs/` (health surfaced like every other agent; silent failure is a policy violation).

**Deployment gate (Step 0 of implementation):** before hand-coding Layers 2–3, confirm `isolate` runs on the host. Over SSH on `root@2.24.123.127`:
`docker run --rm --privileged judge0/compilers isolate --init && echo "isolate init OK"`.
`OK` = build the full CE with confidence. A cgroup/permission error = fix at host level (cgroup delegation / v1 hierarchy) before investing in the build. This gate must pass first.

### Layer 2 — Bridge endpoints (hand-coded by Colton, `server/agentic-bridge.mjs`)

Mirror the **existing education endpoint pattern** (`/api/education/banks`, `getEduDrill`, `getEduBanks`). The dashboard talks only to the bridge; the bridge is the **sole client of Judge0** (base URL `JUDGE0_URL`, default `http://172.16.1.1:2358` — the VPS host), keeping the engine private.

- `GET  /api/education/coding/banks`
  Scan `workspace/education/<bank>/coding_bank.json` (same idiom as the `test_bank.json` scan at `agentic-bridge.mjs:281`). Return `{ id, course, language, total_problems }[]`.
- `GET  /api/education/coding/drill?bank=…`
  Load `coding_bank.json` + `<bank>_coding_sr_state.json`, return SR-due problems (reuse the `isDue` / `todayEdmonton` logic already in `StudySpace.tsx`).
- `POST /api/education/coding/run`
  Body `{ language, source, stdin? }`. Proxy to Judge0: `POST /submissions?base64_encoded=false&wait=false`, then poll the returned `token` until status is terminal. Return `{ stdout, stderr, compile_output, status, time, memory }`. This is the **visible Run** (scratch execution, no grading).
- `POST /api/education/coding/grade`
  Body `{ bank, problem_id, source }`. Run each hidden test (submit with the test's `input` as stdin), compare trimmed stdout to `expected_stdout`, aggregate to pass/fail, update `<bank>_coding_sr_state.json` through the **existing SR scheduler** (same grade → next_review transition used for MCQ). Return per-test results + overall verdict + `explanation`.

Judge0 language IDs (Python 3, Bash) are resolved once at bridge startup via `GET /languages` and cached.

### Layer 3 — Study panel (hand-coded by Colton, `src/components/study/`)

- `CodingDrillCard.tsx` — sibling to `DrillCard.tsx`, reusing its motion/theme tokens and volt/ember result styling:
  - Problem prompt + `explanation` reveal.
  - Code editor (CodeMirror) seeded with `starter_code`.
  - **Run** button → `/coding/run`, shows stdout/stderr in a console strip.
  - **Submit** button → `/coding/grade`, shows per-test pass/fail with volt (pass) / ember (fail) styling matching the MCQ card.
- `StudySpace.tsx` — add a bank-type discriminator so coding banks appear alongside MCQ banks in the existing bank selector and interleave in the drill queue. Coding banks are identified by presence of `coding_bank.json`.

## Data model

**Coding bank** — `workspace/education/<bank>/coding_bank.json`:

```json
{
  "course": "Python Automation for Instrumentation",
  "language": "python",
  "total_problems": 20,
  "problems": [
    {
      "id": "py-log-parse-001",
      "section": "log parsing",
      "prompt": "Read lines from stdin; print the count of lines containing 'ERROR'.",
      "starter_code": "import sys\n\n# read stdin, count ERROR lines\n",
      "stdin": null,
      "tests": [
        { "input": "INFO ok\nERROR bad\nERROR worse\n", "expected_stdout": "2" }
      ],
      "time_limit_ms": 2000,
      "explanation": "Iterate sys.stdin, count substring matches."
    }
  ]
}
```

- `language` ∈ `"python" | "bash"`.
- `tests` are **hidden** (never sent to the client until after grading, surfaced only as pass/fail + counts).
- `stdin` at problem level is optional scratch input for the visible Run; grading always uses `tests[].input`.

**SR state** — `workspace/education/results/<bank>_coding_sr_state.json` (the shared `results/` dir, i.e. `EDU_SR_DIR`, alongside the MCQ `<bank>_sr_state.json`). New `_coding_sr_state` suffix so it never collides with the MCQ state. Same `{ version, cards: { <id>: { easiness, interval, reps, next_review } } }` schema the existing `postEduReview` scheduler reads/writes.

## Problem authoring — `exam-generator` extension

Extend the `exam-generator` skill with a **coding-problem mode** that emits `coding_bank.json` in the schema above (prompt, starter code, hidden tests, expected stdout, explanation). Same authoring ergonomics as the MCQ banks so coding drills are generated/updated the same way as everything else. Authoring runs through the existing skill; no new paid dependency.

## Error handling

- Judge0 unreachable → bridge returns a structured error; panel shows an "engine offline" state (not a crash); health check logs it.
- Submission timeout / memory exceeded → surfaced as the Judge0 status verbatim (e.g. `Time Limit Exceeded`), no partial credit.
- Compile/runtime error on Run → stderr/compile_output shown; on Grade → counts as failing all tests.
- Malformed `coding_bank.json` → bank skipped in the scan (same tolerant behavior as the existing `test_bank.json` scan).

## Testing / done-when

- Judge0 compose comes up; `GET /languages` returns Python 3 + Bash IDs; health line lands in `system/logs/`.
- `/coding/run` executes a trivial Python snippet and returns correct stdout.
- `/coding/grade` marks a known-correct solution pass and a known-wrong solution fail, and writes `<bank>_coding_sr_state.json`.
- A coding bank appears in `StudySpace` beside MCQ banks; a full solve→submit→SR-update cycle works end to end in the browser.
- Engine is not reachable from any non-loopback interface.

## Build split (explicit)

- **Provided:** this spec; host-side `docker-compose.yml` (published on `172.16.1.1:2358`) + `judge0.conf`; `exam-generator` coding mode; one seed `coding_bank.json`.
- **Colton hand-codes:** Layer 2 (bridge endpoints) and Layer 3 (React panel + `StudySpace` wiring) — the manual-coding practice this whole effort exists to create.
