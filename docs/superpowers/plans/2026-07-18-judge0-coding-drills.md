# Judge0 Coding Drills Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **⚠️ READ THIS FIRST — this plan is a hand-coding exercise, not an auto-build.**
> By explicit decision, **Colton hand-codes Tasks 2–7** (the dashboard bridge + React panel) to build manual coding skill. For those tasks, the **failing tests and interface contracts are given complete** (they are the spec of behaviour), but the implementation step is written as a **`YOUR EXERCISE`** block — a precise description of what the code must do plus hints, *not* a copy-paste solution. Tasks 0, 1, and 8 are **provided infra/data/skill work** and DO give complete code.
> If a subagent executes this instead of Colton, it should implement the `YOUR EXERCISE` blocks to make the given tests pass — the tests fully pin the behaviour.

**Goal:** Add a hands-on Python/Bash coding-drill panel to the dashboard study space, backed by a self-hosted Judge0 CE engine, scored with the existing spaced-repetition scheduler.

**Architecture:** Judge0 CE runs on the VPS *host* (real kernel/cgroups), published only on the internal bridge interface `172.16.1.1:2358`. The dashboard bridge (`agentic-bridge.mjs`, in-container) is the sole client of Judge0 and exposes `/api/education/coding/*` endpoints mirroring the existing `/api/education/*` MCQ pattern. A new `CodingDrillCard.tsx` in the study space consumes those endpoints.

**Tech Stack:** Node.js (bridge, ESM `.mjs`), React + TypeScript + framer-motion (dashboard), Judge0 CE (Docker Compose), Node built-in test runner (`node --test`).

## Global Constraints

- **Engine is host-side and private:** Judge0 runs on the VPS host, published as `172.16.1.1:2358:2358` only — never `2358:2358` (would bind `0.0.0.0` = public IP). Port 2358 must never answer on `2.24.123.127`.
- **Bridge is the sole Judge0 client.** React never calls Judge0 directly. Base URL via env `JUDGE0_URL`, default `http://172.16.1.1:2358`.
- **No paid APIs, no external model calls.** `enable_network=false` inside the sandbox.
- **Timezone** America/Edmonton for all date math (match existing `toLocaleDateString('en-CA', { timeZone: 'America/Edmonton' })`).
- **File paths** (absolute from OS root `/opt/data/agentic-os-root`):
  - `EDU_ROOT   = workspace/education`
  - `EDU_SR_DIR = workspace/education/results`
  - Coding bank: `workspace/education/<bank>/coding_bank.json`
  - Coding SR state: `workspace/education/results/<bank>_coding_sr_state.json`
- **Follow existing bridge idioms:** `send(res, code, obj)` helper, atomic writes via `tmp + rename`, tolerant JSON reads (skip on parse failure), POST routes require the `x-mercurial-token` header.
- **SR schema (unchanged):** `{ version: 1, cards: { <id>: { easiness, interval, reps, next_review } } }`; SM-2-lite update with `quality` 0–5.
- **Editor decision (v1, YAGNI):** the code editor is a styled monospace `<textarea>`, **no new frontend dependency**. (The spec mentioned CodeMirror; deferred as a later enhancement to avoid a build-dependency for v1. Flagged for Colton — override if you want CodeMirror now.)

**Dashboard dir** (all dashboard paths below are relative to): `workspace/mercurial_dashboard/`
**Run tests from** the dashboard dir.

---

## File structure

**Provided (complete code in this plan):**
- Create `workspace/mercurial_dashboard/infra/judge0/docker-compose.yml` — host compose (Task 0)
- Create `workspace/mercurial_dashboard/infra/judge0/judge0.conf` — sandbox caps (Task 0)
- Create `workspace/education/py_automation/coding_bank.json` — seed bank (Task 1)
- Modify `~/.claude/skills/exam-generator/SKILL.md` — coding mode (Task 8)

**Hand-coded by Colton (tests + contracts given, implementation is the exercise):**
- Modify `server/agentic-bridge.mjs` — constants + 6 functions + 4 routes (Tasks 2–5)
- Create `tests/education/coding.test.mjs` — backend tests (Tasks 2–5)
- Create `src/components/study/CodingDrillCard.tsx` — panel (Task 6)
- Modify `src/components/study/StudySpace.tsx` — bank-type integration (Task 7)

---

## Task 0: Deployment gate — Judge0 on the host (GATE, must pass first)

**Provided infra.** Nothing downstream is worth building until code actually executes on the host. This task is a hard gate.

**Files:**
- Create: `workspace/mercurial_dashboard/infra/judge0/docker-compose.yml`
- Create: `workspace/mercurial_dashboard/infra/judge0/judge0.conf`

- [ ] **Step 1: Run the isolate spike on the host**

Over SSH on `root@2.24.123.127`:
```bash
docker run --rm --privileged judge0/compilers:latest isolate --init && echo "isolate init OK"
```
Expected: prints `isolate init OK`. If it errors on cgroups/permissions, **STOP** — resolve host cgroup delegation (enable a cgroup v1 hierarchy or delegate v2 controllers) before continuing. Do not proceed to Task 2.

- [ ] **Step 2: Write the compose file**

`infra/judge0/docker-compose.yml`:
```yaml
# Judge0 CE — runs on the VPS HOST only. Published on the internal bridge
# interface (172.16.1.1) so only the host + dashboard container can reach it.
name: judge0
services:
  server:
    image: judge0/judge0:1.13.1
    volumes:
      - ./judge0.conf:/judge0.conf:ro
    ports:
      - "172.16.1.1:2358:2358"   # NEVER "2358:2358" — that binds 0.0.0.0/public
    privileged: true
    restart: unless-stopped
    depends_on: [db, redis]
  workers:
    image: judge0/judge0:1.13.1
    command: ["./scripts/workers"]
    volumes:
      - ./judge0.conf:/judge0.conf:ro
    privileged: true
    restart: unless-stopped
    depends_on: [db, redis]
  db:
    image: postgres:16.2
    env_file: judge0.conf
    volumes:
      - pgdata:/var/lib/postgresql/data/
    restart: unless-stopped
  redis:
    image: redis:7.2.4
    command: ["redis-server", "--appendonly", "no"]
    restart: unless-stopped
volumes:
  pgdata:
```

- [ ] **Step 3: Write the sandbox config**

`infra/judge0/judge0.conf` (conservative caps; set real DB/Redis creds on the host, not in git):
```
# --- Postgres ---
POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=judge0
POSTGRES_USER=judge0
POSTGRES_PASSWORD=CHANGE_ME_ON_HOST
# --- Redis ---
REDIS_HOST=redis
REDIS_PORT=6379
# --- Sandbox limits ---
ENABLE_NETWORK=false
CPU_TIME_LIMIT=5
CPU_EXTRA_TIME=1
WALL_TIME_LIMIT=10
MEMORY_LIMIT=128000
MAX_PROCESSES_AND_OR_THREADS=60
ENABLE_PER_PROCESS_AND_THREAD_TIME_LIMIT=false
MAX_QUEUE_SIZE=100
```

- [ ] **Step 4: Bring it up and run DB migrations on the host**

```bash
cd /path/to/infra/judge0            # on host
docker compose up -d db redis
sleep 10
docker compose run --rm server rake db:migrate   # first boot only
docker compose up -d
```

- [ ] **Step 5: Verify from inside the dashboard container**

From this session's container:
```bash
curl -s http://172.16.1.1:2358/languages | head -c 300
```
Expected: JSON array of languages including a `Python (3.x)` entry and a `Bash` entry.

- [ ] **Step 6: Verify it is NOT public**

From your laptop (not tunnelled):
```bash
curl -m 5 http://2.24.123.127:2358/languages ; echo "exit=$?"
```
Expected: connection refused / timeout (non-zero exit). If this returns JSON, the port is public — fix the compose `ports` binding before continuing.

- [ ] **Step 7: Commit**

```bash
git add workspace/mercurial_dashboard/infra/judge0/
git commit -m "feat(judge0): host-side Judge0 CE compose + sandbox config"
```

---

## Task 1: Seed coding bank + test fixture

**Provided data.** Gives Tasks 2–5 something real to read and lets tests assert against known values.

**Files:**
- Create: `workspace/education/py_automation/coding_bank.json`

- [ ] **Step 1: Write the seed bank**

`workspace/education/py_automation/coding_bank.json`:
```json
{
  "course": "Python Automation for Instrumentation",
  "language": "python",
  "total_problems": 2,
  "problems": [
    {
      "id": "py-log-errcount-001",
      "section": "log parsing",
      "prompt": "Read lines from stdin. Print the number of lines that contain the substring 'ERROR'.",
      "starter_code": "import sys\n\n# TODO: count lines containing 'ERROR' and print the count\n",
      "stdin": "INFO boot\nERROR sensor timeout\nWARN drift\nERROR bus fault\n",
      "tests": [
        { "input": "INFO ok\nERROR bad\nERROR worse\n", "expected_stdout": "2" },
        { "input": "all clear\n", "expected_stdout": "0" }
      ],
      "time_limit_ms": 2000,
      "explanation": "Iterate sys.stdin, count substring matches with 'ERROR' in line, print the integer count."
    },
    {
      "id": "py-csv-sum-001",
      "section": "data transform",
      "prompt": "Each stdin line is 'name,value'. Print the integer sum of all values.",
      "starter_code": "import sys\n\n# TODO: sum the second CSV column across all lines\n",
      "stdin": "a,3\nb,7\nc,10\n",
      "tests": [
        { "input": "x,1\ny,2\n", "expected_stdout": "3" },
        { "input": "solo,42\n", "expected_stdout": "42" }
      ],
      "time_limit_ms": 2000,
      "explanation": "Split each line on ',', int() the second field, accumulate, print total."
    }
  ]
}
```

- [ ] **Step 2: Commit**

```bash
git add workspace/education/py_automation/coding_bank.json
git commit -m "feat(education): seed py_automation coding bank"
```

---

## Task 2: Bridge — Judge0 client (`runOnJudge0`) + language resolution

**Files:**
- Modify: `workspace/mercurial_dashboard/server/agentic-bridge.mjs`
- Test: `workspace/mercurial_dashboard/tests/education/coding.test.mjs`

**Interfaces:**
- Consumes: env `JUDGE0_URL` (default `http://172.16.1.1:2358`).
- Produces:
  - `async function resolveLanguageId(name)` → number. `name` ∈ `'python' | 'bash'`. Resolves once via `GET ${JUDGE0_URL}/languages`, caches the map, throws if not found.
  - `async function runOnJudge0({ language, source, stdin }, fetchImpl = fetch)` → `{ stdout, stderr, compile_output, status, time, memory }`. `status` is the Judge0 `status.description` string. `fetchImpl` is injectable for tests.

- [ ] **Step 1: Write the failing tests** (complete — these are the contract)

`tests/education/coding.test.mjs`:
```js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { runOnJudge0, resolveLanguageId } from '../../server/agentic-bridge.mjs';

// A fake fetch that scripts the Judge0 submit→poll handshake.
function fakeJudge0({ languages, submitToken, pollResults }) {
  let pollCount = 0;
  return async (url, opts) => {
    const u = String(url);
    if (u.endsWith('/languages')) {
      return { ok: true, json: async () => languages };
    }
    if (opts?.method === 'POST' && u.includes('/submissions')) {
      return { ok: true, json: async () => ({ token: submitToken }) };
    }
    if (u.includes(`/submissions/${submitToken}`)) {
      const r = pollResults[Math.min(pollCount, pollResults.length - 1)];
      pollCount += 1;
      return { ok: true, json: async () => r };
    }
    throw new Error('unexpected url ' + u);
  };
}

test('resolveLanguageId maps python to its Judge0 id', async () => {
  const f = fakeJudge0({
    languages: [{ id: 71, name: 'Python (3.8.1)' }, { id: 46, name: 'Bash (5.0.0)' }],
    submitToken: 't', pollResults: [],
  });
  assert.equal(await resolveLanguageId('python', f), 71);
  assert.equal(await resolveLanguageId('bash', f), 46);
});

test('runOnJudge0 polls until terminal and returns normalized result', async () => {
  const f = fakeJudge0({
    languages: [{ id: 71, name: 'Python (3.8.1)' }],
    submitToken: 'abc',
    pollResults: [
      { status: { id: 2, description: 'Processing' } },
      { status: { id: 3, description: 'Accepted' }, stdout: '2\n', stderr: null,
        compile_output: null, time: '0.01', memory: 3200 },
    ],
  });
  const out = await runOnJudge0(
    { language: 'python', source: "print(2)", stdin: '' }, f);
  assert.equal(out.stdout, '2\n');
  assert.equal(out.status, 'Accepted');
});
```

- [ ] **Step 2: Run tests, verify they fail**

Run (from dashboard dir): `node --test tests/education/`
Expected: FAIL — `runOnJudge0`/`resolveLanguageId` not exported.

- [ ] **Step 3: YOUR EXERCISE — implement the client**

In `server/agentic-bridge.mjs`, near the other `EDU_*` constants, add and **export** two functions. Requirements (the tests above pin exact behaviour):

  - `JUDGE0_URL` constant from `process.env.JUDGE0_URL ?? 'http://172.16.1.1:2358'`.
  - `resolveLanguageId(name, fetchImpl = fetch)`:
    - GET `${JUDGE0_URL}/languages`, parse JSON array of `{ id, name }`.
    - Match `'python'` → first language whose `name` starts with `'Python (3'`; `'bash'` → name starts with `'Bash'`.
    - Cache the resolved id per name in a module-level `Map` so repeated calls don't re-fetch. Throw `Error('unknown language: '+name)` if absent.
  - `runOnJudge0({ language, source, stdin }, fetchImpl = fetch)`:
    - Resolve the language id.
    - POST `${JUDGE0_URL}/submissions?base64_encoded=false&wait=false` with JSON body `{ source_code: source, language_id, stdin: stdin ?? '' }`.
    - Read `token` from the response.
    - Poll GET `${JUDGE0_URL}/submissions/${token}?base64_encoded=false` in a loop; a result is terminal when `status.id > 2` (1=queued, 2=processing). Between polls, `await` a short delay (e.g. 150 ms) — but keep the loop bounded (e.g. max ~40 iterations) and throw on timeout.
    - Return `{ stdout, stderr, compile_output, status: result.status.description, time, memory }`.

  Hints: `export` both functions (the test imports them). Use `new URL`/template strings, not a fetch library. For the delay use `await new Promise(r => setTimeout(r, 150))`. `fetchImpl` defaulting to global `fetch` keeps it testable — never call bare `fetch` inside.

- [ ] **Step 4: Run tests, verify pass**

Run: `node --test tests/education/`
Expected: PASS (2 tests).

- [ ] **Step 5: Smoke-test against the live engine** (Task 0 must be up)

Run: `JUDGE0_URL=http://172.16.1.1:2358 node -e "import('./server/agentic-bridge.mjs').then(m=>m.runOnJudge0({language:'python',source:'print(6*7)',stdin:''})).then(r=>console.log(r.status, JSON.stringify(r.stdout)))"`
Expected: `Accepted "42\n"`.

- [ ] **Step 6: Commit**

```bash
git add server/agentic-bridge.mjs tests/education/coding.test.mjs
git commit -m "feat(bridge): Judge0 client + language resolution"
```

---

## Task 3: Bridge — coding bank scan + drill queue

**Files:**
- Modify: `server/agentic-bridge.mjs`
- Test: `tests/education/coding.test.mjs` (append)

**Interfaces:**
- Consumes: `EDU_ROOT`, `EDU_SR_DIR` (existing constants).
- Produces:
  - `async function getEduCodingBanks()` → `Array<{ id, course, language, total_problems }>` — scans `EDU_ROOT/<dir>/coding_bank.json`, skips dirs without one or with invalid JSON.
  - `async function getEduCodingDrill(bank)` → `{ bank, language, problems: Problem[] }` where each `Problem` is `{ id, section, prompt, starter_code, stdin, time_limit_ms, explanation }` **with `tests` stripped out**, filtered to SR-due (reuse existing `isDue` logic against `EDU_SR_DIR/<bank>_coding_sr_state.json`; a problem with no SR card is due).

- [ ] **Step 1: Write the failing tests** (append to `coding.test.mjs`)

```js
import { getEduCodingBanks, getEduCodingDrill } from '../../server/agentic-bridge.mjs';

test('getEduCodingBanks lists the seed bank without hidden tests', async () => {
  const banks = await getEduCodingBanks();
  const b = banks.find((x) => x.id === 'py_automation');
  assert.ok(b, 'py_automation bank present');
  assert.equal(b.language, 'python');
  assert.equal(b.total_problems, 2);
});

test('getEduCodingDrill returns problems with tests stripped', async () => {
  const drill = await getEduCodingDrill('py_automation');
  assert.equal(drill.bank, 'py_automation');
  assert.ok(drill.problems.length >= 1);
  for (const p of drill.problems) {
    assert.ok(p.prompt && p.starter_code);
    assert.equal(p.tests, undefined, 'hidden tests must not leak to client');
  }
});
```

- [ ] **Step 2: Run tests, verify they fail**

Run: `node --test tests/education/`
Expected: FAIL — functions not exported.

- [ ] **Step 3: YOUR EXERCISE — implement scan + drill**

Model both on the existing `getEduBanks` (`agentic-bridge.mjs:282`) and `getEduDrill` (`:304`). Requirements:
  - `getEduCodingBanks`: `readdir(EDU_ROOT, {withFileTypes:true})`, for each directory read `coding_bank.json`; on success push `{ id: dir, course, language, total_problems }`; on missing/invalid JSON, skip (wrap in try/catch like the MCQ scan). Export it.
  - `getEduCodingDrill(bank)`: read `EDU_ROOT/${bank}/coding_bank.json`; read `EDU_SR_DIR/${bank}_coding_sr_state.json` (tolerate missing → `{cards:{}}`); build `problems` = each problem with `tests` removed (destructure `const { tests, ...rest } = p`), keep only SR-due ones. Reuse the same due-check the MCQ path uses: a card is due when it has no `next_review` or `next_review <= todayEdmonton()`. Return `{ bank, language, problems }`. Export it.

  Hints: reuse `todayEdmonton()` if it exists server-side; if it's only in the frontend, inline the same `toLocaleDateString('en-CA',{timeZone:'America/Edmonton'})`. Strip `tests` **before** returning — a leaked answer key defeats grading.

- [ ] **Step 4: Run tests, verify pass**

Run: `node --test tests/education/`
Expected: PASS (all coding tests).

- [ ] **Step 5: Commit**

```bash
git add server/agentic-bridge.mjs tests/education/coding.test.mjs
git commit -m "feat(bridge): coding bank scan + SR-filtered drill queue"
```

---

## Task 4: Bridge — shared SM-2 helper + coding SR review

**Files:**
- Modify: `server/agentic-bridge.mjs`
- Test: `tests/education/coding.test.mjs` (append)

**Interfaces:**
- Produces:
  - `function sm2Step(card, quality, today)` → new card `{ easiness, interval, reps, next_review }` (pure; extracted from existing `postEduReview` math, no behaviour change).
  - `async function postEduCodingReview(bank, problemId, quality)` → persisted card; writes `EDU_SR_DIR/<bank>_coding_sr_state.json` atomically.
- Refactor note: `postEduReview` (`:349`) is updated to call `sm2Step` so the MCQ path and coding path share one implementation (DRY). Behaviour of the MCQ path must not change.

- [ ] **Step 1: Write the failing tests** (append)

```js
import { sm2Step, postEduCodingReview } from '../../server/agentic-bridge.mjs';
import { readFile, rm } from 'node:fs/promises';

test('sm2Step: quality<3 resets reps and schedules tomorrow', () => {
  const c = sm2Step({ easiness: 2.5, interval: 6, reps: 3 }, 2, '2026-07-18');
  assert.equal(c.reps, 0);
  assert.equal(c.interval, 1);
  assert.equal(c.next_review, '2026-07-19');
});

test('sm2Step: first good rep schedules +1 day', () => {
  const c = sm2Step({ easiness: 2.5, interval: 0, reps: 0 }, 5, '2026-07-18');
  assert.equal(c.reps, 1);
  assert.equal(c.interval, 1);
  assert.equal(c.next_review, '2026-07-19');
});

test('postEduCodingReview persists to the coding SR file', async () => {
  const p = 'workspace/education/results/py_automation_coding_sr_state.json';
  const abs = new URL('../../../../' + p, import.meta.url); // adjust depth as needed
  await postEduCodingReview('py_automation', 'py-log-errcount-001', 5);
  const state = JSON.parse(await readFile(
    '/opt/data/agentic-os-root/' + p, 'utf8'));
  assert.ok(state.cards['py-log-errcount-001'].next_review);
});
```

- [ ] **Step 2: Run tests, verify they fail**

Run: `node --test tests/education/`
Expected: FAIL — `sm2Step`/`postEduCodingReview` not exported.

- [ ] **Step 3: YOUR EXERCISE — extract + implement**

  1. Extract the SM-2 math currently inside `postEduReview` (`agentic-bridge.mjs:349-370`) into a pure `sm2Step(card, quality, today)` that takes a card `{easiness, interval, reps}`, returns a **new** card including `next_review` (`today` + interval days, formatted `YYYY-MM-DD`). Export it. Do **not** change the numbers — copy the exact formula (easiness clamp at 1.3, reps/interval branching, `1 / 6 / round(interval*easiness)`).
  2. Refactor `postEduReview` to call `sm2Step` instead of inlining the math. Keep its file path (`_sr_state.json`) and atomic write exactly as-is.
  3. Add `postEduCodingReview(bank, problemId, quality)`: identical to `postEduReview` but reads/writes `EDU_SR_DIR/${bank}_coding_sr_state.json`. Reuse `sm2Step` and the same `tmp + rename` atomic write. Export it.

  Hints: keep `sm2Step` pure (no I/O) so it's trivially testable. The MCQ regression is covered by the existing behaviour — after refactor, re-run the full suite to confirm nothing moved.

- [ ] **Step 4: Run tests, verify pass**

Run: `node --test tests/`
Expected: PASS — coding tests AND the existing kanban/career suites still green (regression check).

- [ ] **Step 5: Commit**

```bash
git add server/agentic-bridge.mjs tests/education/coding.test.mjs
git commit -m "feat(bridge): shared sm2Step helper + coding SR review"
```

---

## Task 5: Bridge — grading + wire the 4 routes

**Files:**
- Modify: `server/agentic-bridge.mjs`
- Test: `tests/education/coding.test.mjs` (append)

**Interfaces:**
- Produces:
  - `async function gradeCoding({ bank, problemId, source }, runner = runOnJudge0)` → `{ passed: boolean, results: Array<{ input, expected, got, ok }>, explanation }`. Runs every hidden test via `runner`, compares **trimmed** stdout to trimmed `expected_stdout`, `passed` = all ok. Maps to SR quality (all pass → 5, any fail → 2) and calls `postEduCodingReview`.
  - Routes (mirroring the existing education router block at `:697`):
    - `GET  /api/education/coding/banks`
    - `GET  /api/education/coding/drill?bank=…`
    - `POST /api/education/coding/run`  body `{ language, source, stdin? }`
    - `POST /api/education/coding/grade` body `{ bank, problem_id, source }`

- [ ] **Step 1: Write the failing test** (append — grading logic with an injected runner)

```js
import { gradeCoding } from '../../server/agentic-bridge.mjs';

test('gradeCoding passes when trimmed stdout matches all tests', async () => {
  const runner = async ({ stdin }) =>
    ({ stdout: stdin.includes('ERROR')
        ? String((stdin.match(/ERROR/g) || []).length) + '\n'
        : '0\n',
       status: 'Accepted' });
  const r = await gradeCoding(
    { bank: 'py_automation', problemId: 'py-log-errcount-001', source: 'x' }, runner);
  assert.equal(r.passed, true);
  assert.equal(r.results.length, 2);
});

test('gradeCoding fails and reports the mismatching test', async () => {
  const runner = async () => ({ stdout: '999\n', status: 'Accepted' });
  const r = await gradeCoding(
    { bank: 'py_automation', problemId: 'py-csv-sum-001', source: 'x' }, runner);
  assert.equal(r.passed, false);
  assert.ok(r.results.some((t) => t.ok === false));
});
```

- [ ] **Step 2: Run test, verify it fails**

Run: `node --test tests/education/`
Expected: FAIL — `gradeCoding` not exported.

- [ ] **Step 3: YOUR EXERCISE — implement grading**

  `gradeCoding({ bank, problemId, source }, runner = runOnJudge0)`:
  - Read `coding_bank.json`, find the problem by `id` (404-style error if missing).
  - For each `t` in `problem.tests`: call `runner({ language: bankDoc.language, source, stdin: t.input })`; compute `ok = (result.stdout ?? '').trim() === t.expected_stdout.trim()`; collect `{ input: t.input, expected: t.expected_stdout, got: result.stdout, ok }`.
  - `passed = results.every(r => r.ok)`.
  - `await postEduCodingReview(bank, problemId, passed ? 5 : 2)`.
  - Return `{ passed, results, explanation: problem.explanation }`. Export it.

  Hints: inject `runner` (defaulting to `runOnJudge0`) so tests don't need a live engine — same testability pattern as `fetchImpl` in Task 2.

- [ ] **Step 4: YOUR EXERCISE — wire the routes**

  In the GET section next to `/api/education/drill` (`:706`), add `/api/education/coding/banks` (returns `{ banks: await getEduCodingBanks() }`) and `/api/education/coding/drill` (validate `bank` against `getEduCodingBanks()`, then `getEduCodingDrill`). In the POST section (after the auth gate, near `/api/education/review` at `:791`), add:
  - `/api/education/coding/run`: validate `language ∈ {python,bash}` and `typeof source==='string'`; return `await runOnJudge0({language, source, stdin})`.
  - `/api/education/coding/grade`: validate `bank` (against `getEduCodingBanks`) and `problem_id`; return `await gradeCoding({bank, problemId: problem_id, source})`.
  Use the existing `send()` helper and the same try/catch→500 shape as neighbours.

- [ ] **Step 5: Run tests + live end-to-end**

Run: `node --test tests/`  → all green.
Live check (engine up, bridge running):
```bash
curl -s -XPOST localhost:8787/api/education/coding/run -H "x-mercurial-token: $MERCURIAL_TOKEN" \
  -H 'content-type: application/json' \
  -d '{"language":"python","source":"print(2+2)","stdin":""}'
```
Expected: JSON with `"stdout":"4\n"`, `"status":"Accepted"`.

- [ ] **Step 6: Commit**

```bash
git add server/agentic-bridge.mjs tests/education/coding.test.mjs
git commit -m "feat(bridge): coding grade + run/drill/banks/grade routes"
```

---

## Task 6: Frontend — CodingDrillCard

**Files:**
- Create: `src/components/study/CodingDrillCard.tsx`

No unit-test harness exists for components; verification is manual in the browser (the backend contract is already tested). Keep any pure helper (e.g. status→style) tiny.

**Interfaces:**
- Consumes bridge endpoints from Task 5.
- Produces the component:
```tsx
export interface CodingProblem {
  id: string; section: string; prompt: string;
  starter_code: string; stdin: string | null;
  time_limit_ms: number; explanation: string;
}
export interface CodingDrillCardProps {
  problem: CodingProblem;
  language: 'python' | 'bash';
  token: string;                 // x-mercurial-token for POSTs
  onGraded: (passed: boolean) => void;
}
export function CodingDrillCard(props: CodingDrillCardProps): JSX.Element;
```

- [ ] **Step 1: YOUR EXERCISE — build the card**

Model structure/animation/tokens on `src/components/study/DrillCard.tsx` (reuse `springs`, `fades`, and the volt/ember colour language). The card must:
  - Show `problem.prompt` and `section`.
  - Render a monospace `<textarea>` seeded with `problem.starter_code` (controlled React state). **No new dependency** — plain textarea (see Global Constraints editor decision).
  - **Run** button → `POST /api/education/coding/run` with `{ language, source, stdin: problem.stdin ?? '' }` and header `x-mercurial-token: token`; show `stdout`/`stderr`/`status` in a console strip below.
  - **Submit** button → `POST /api/education/coding/grade` with `{ bank?, problem_id: problem.id, source }`; render each returned test result pass/fail using volt (ok) / ember (fail) styling; reveal `explanation`; call `onGraded(passed)`.
  - Handle the engine-offline case: if a fetch fails or returns `{error}`, show an "engine offline" strip instead of crashing.

  Hints: bank id is needed for grade — pass it down as a prop or include it in `problem` when you wire Task 7; simplest is to add `bank: string` to props. Keep fetch logic in small `async` handlers; don't block the editor while running (disable buttons + spinner).

- [ ] **Step 2: Manual verification**

Tunnel to the dashboard, open the study space, and confirm: starter code loads, Run shows stdout, a correct solution Submits green, a wrong one shows the failing test red, engine-offline shows the offline strip (stop Judge0 briefly to test).

- [ ] **Step 3: Commit**

```bash
git add src/components/study/CodingDrillCard.tsx
git commit -m "feat(study): CodingDrillCard panel"
```

---

## Task 7: Frontend — StudySpace bank-type integration

**Files:**
- Modify: `src/components/study/StudySpace.tsx`

**Interfaces:**
- Consumes `CodingDrillCard` (Task 6) and the coding endpoints.

- [ ] **Step 1: YOUR EXERCISE — integrate coding banks**

In `StudySpace.tsx`:
  - Fetch `/api/education/coding/banks` alongside the existing `/api/education/banks`, and merge into the bank selector with a visible marker (e.g. a "code" tag) distinguishing coding banks from MCQ banks.
  - When a coding bank is selected, fetch `/api/education/coding/drill?bank=…` and render `CodingDrillCard` (passing `language`, `bank`, `token`, `onGraded`) instead of `DrillCard`. MCQ banks keep using `DrillCard` unchanged.
  - On `onGraded`, advance to the next problem in the queue (reuse the existing next/advance flow used for MCQ).

  Hints: discriminate bank type by which endpoint returned it (tag the merged list with `type: 'mcq' | 'coding'`). Don't fork `StudySpace` — branch only at the card-render line and the fetch source. Keep the existing MCQ path byte-for-byte where possible.

- [ ] **Step 2: Manual verification**

Confirm coding banks appear beside MCQ banks; selecting one shows the code panel; solving+submitting advances to the next due problem; MCQ banks still behave exactly as before.

- [ ] **Step 3: Commit**

```bash
git add src/components/study/StudySpace.tsx
git commit -m "feat(study): interleave coding banks with MCQ drills"
```

---

## Task 8: exam-generator coding mode (authoring)

**Provided skill work.** So future coding banks are authored the same way as MCQ banks.

**Files:**
- Modify: `~/.claude/skills/exam-generator/SKILL.md`

- [ ] **Step 1: Read the current skill**

Read `~/.claude/skills/exam-generator/SKILL.md` to match its structure/voice.

- [ ] **Step 2: Add a coding-problem mode**

Add a section documenting a coding-bank output mode that emits `workspace/education/<bank>/coding_bank.json` in the exact schema from Task 1 (`course, language, total_problems, problems[]` with `id, section, prompt, starter_code, stdin, tests[{input,expected_stdout}], time_limit_ms, explanation`). Specify: `language ∈ python|bash`; `tests` are hidden; each problem needs ≥2 tests including an edge case; `expected_stdout` must be the exact trimmed program output. Trigger phrasing: "generate a coding drill / coding bank for <topic>".

- [ ] **Step 3: Verify + commit**

Generate one problem via the skill against the schema; confirm it validates (loads as JSON, `getEduCodingBanks` lists it). Commit the skill change in its own repo/location per how skills are tracked.

---

## Self-review notes

- **Spec coverage:** Layer 1 → Task 0; bridge endpoints (banks/drill/run/grade) → Tasks 2,3,5; SR reuse → Task 4; panel + StudySpace → Tasks 6,7; coding bank schema + authoring → Tasks 1,8. Error handling (engine offline, timeout, malformed bank) → Tasks 2 (bounded poll/throw), 3 (skip invalid), 5 (status passthrough), 6 (offline strip). Done-when items map to Task 0 Steps 5–6, Task 2 Step 5, Task 5 Step 5, Tasks 6–7 manual checks.
- **Deviation flagged:** editor is a `<textarea>` (not CodeMirror) for v1 — see Global Constraints.
- **Type consistency:** `runOnJudge0` returns `status` (string) everywhere; `gradeCoding` returns `{passed, results, explanation}`; SR card shape `{easiness, interval, reps, next_review}` consistent across `sm2Step`/`postEduReview`/`postEduCodingReview`.
```
