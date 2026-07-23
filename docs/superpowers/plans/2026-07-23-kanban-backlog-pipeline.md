# Kanban Backlog Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let any registered agent propose a backlog task via the existing message bus; let Colton approve/reject it from the Mercurial dashboard kanban board; approved tasks are written into the target project's `TODO.md` and appear as normal backlog cards.

**Architecture:** A new `bus.py propose` subcommand builds and delivers a `type: "task_proposal"` bus message to `system/bus/board/inbox/`. A new `server/proposals.mjs` module (pure fs/logic, mirrors the existing `kanban.mjs` split) scans that inbox, and on approval writes a `- [ ] <task>` line into a `<!-- human-locked: agent-intake -->` block in the target project's `TODO.md` (a sentinel Iris already preserves verbatim), then moves the message to `system/bus/board/processed/`. Two new loopback-only routes on the existing `agentic-bridge.mjs` expose list/decide over HTTP. `KanbanBoard.tsx` renders pending proposals as distinct cards pinned atop each board's Backlog column with ✓/✗ buttons.

**Tech Stack:** Node.js (`node:test`, no framework) for the dashboard/bridge; Python 3 stdlib (`unittest`) for the bus CLI. No new dependencies anywhere.

## Global Constraints

- No new npm or pip dependencies (per spec: reuse existing `kanban.mjs`/`bus.py` plumbing).
- Bridge routes stay loopback-only, no-auth, matching the existing `/api/todos/state` trust model (`agentic-bridge.mjs` binds `127.0.0.1` only).
- `system/bus/schema.json` is the single validation source (ground rule 3) — the only two schema edits allowed are: add `"task_proposal"` to `type.enum`, add optional `project` string property. No `if/then` conditionals (the hand-rolled validator in `bus.py` doesn't support them).
- Global Portfolio board (`docs/TODO.md`, `project: "global"`) must be rejected for proposals — project boards only.
- Approved-task writes go inside a `<!-- human-locked: agent-intake -->` / `<!-- /human-locked: agent-intake -->` block — this exact sentinel is what Iris's `extract_locked`/`restore_locked` (`system/scripts/iris_plan.py`) preserve verbatim.
- Every new fs-touching function gets a `node:test` (JS side) or `unittest` (Python side) test using real tmpdir fixtures — no mocking, matching every existing test file in `tests/kanban/` and `system/scripts/tests/test_bus.py`.
- Spec docs (do not deviate without checking back): [`docs/superpowers/specs/2026-07-23-kanban-backlog-pipeline-design.md`](../specs/2026-07-23-kanban-backlog-pipeline-design.md) and [`docs/superpowers/specs/2026-07-23-kanban-proposal-emission-design.md`](../specs/2026-07-23-kanban-proposal-emission-design.md).

---

### Task 1: Bus schema + `bus.py propose` subcommand

**Files:**
- Modify: `system/bus/schema.json`
- Modify: `system/scripts/bus.py`
- Modify: `system/scripts/tests/test_bus.py`

**Interfaces:**
- Produces: `python3 system/scripts/bus.py propose --from <agent_id> --project <dir> --subject "<text>" [--body "<text>"]` — a new CLI subcommand. On success, exit code 0, delivers a `{ id, from, to: "board", subject, body, thread: null, type: "task_proposal", project, ts }` message to `system/bus/board/inbox/<ts>-<id>.json`, and prints `PROPOSED: <dest path>`.
- Consumes: nothing from other tasks (this task is fully independent — the bus is a standalone CLI).

- [ ] **Step 1: Add `task_proposal` type and `project` property to the schema**

Edit `system/bus/schema.json`. Change the `type.enum` line and add a new
top-level `project` property (insert it as a sibling of `ts`, before the
closing of `properties`, right after the `ts` block and before `action`):

```json
    "type": {
      "type": "string",
      "enum": ["request", "learning", "memo", "verdict", "rfc", "task_proposal"],
      "description": "Message type: request=approval request; learning=insight for LEARNINGS.md intake; memo=consultation reply; verdict=approval outcome; rfc=RFC posted to _open channel; task_proposal=agent-proposed backlog task for the kanban board"
    },
    "ts": {
      "type": "string",
      "description": "ISO-8601 timestamp in America/Edmonton timezone (e.g. 2026-07-07T14:30:00-06:00)",
      "pattern": "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(\\.\\d+)?[+-]\\d{2}:\\d{2}$"
    },
    "project": {
      "type": "string",
      "description": "Target kanban board id for type=task_proposal (a workspace/<project> dirname, or omitted/ignored on other message types)",
      "minLength": 1
    },
```

- [ ] **Step 2: Verify existing bus tests still pass after the schema edit**

Run: `/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_bus.py -v 2>&1 | tail -20`
(If that interpreter path doesn't exist in your environment, use
`python3 -m pytest system/scripts/tests/test_bus.py -v` — either way, use the
same interpreter for every step below.)
Expected: all existing tests still PASS (the enum extension and new optional
property are additive; `additionalProperties: false` still holds for anyone
who doesn't send `project`).

- [ ] **Step 3: Write the failing tests for `cmd_propose`**

Add a new test class to `system/scripts/tests/test_bus.py`, right after the
`TestBusSend` class (before the `# --- consult_router.py tests ---` divider
comment, i.e. after the line `self.assertIn("list-001", out)` that closes
`test_list_shows_sent_message`):

```python
class TestBusPropose(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = _setup_fake_root(self.tmp)
        os.environ["OS_ROOT"] = str(self.root)
        import importlib
        import bus
        bus._reload_paths()
        importlib.reload(bus)
        self.bus = bus

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.environ.pop("OS_ROOT", None)

    def _propose(self, **kwargs):
        class Args:
            pass
        a = Args()
        a.__dict__.update({
            "from_": kwargs.get("from_", "system.vera"),
            "project": kwargs.get("project", "contracting"),
            "subject": kwargs.get("subject", "Draft outreach email"),
            "body": kwargs.get("body", ""),
        })
        return self.bus.cmd_propose(a)

    def test_propose_delivers_task_proposal_to_board_inbox(self):
        rc = self._propose(from_="system.vera", project="contracting",
                            subject="Draft outreach email")
        self.assertEqual(rc, 0)
        inbox = self.root / "system" / "bus" / "board" / "inbox"
        files = list(inbox.glob("*.json"))
        self.assertEqual(len(files), 1)
        msg = json.loads(files[0].read_text())
        self.assertEqual(msg["type"], "task_proposal")
        self.assertEqual(msg["to"], "board")
        self.assertEqual(msg["from"], "system.vera")
        self.assertEqual(msg["project"], "contracting")
        self.assertEqual(msg["subject"], "Draft outreach email")
        self.assertEqual(msg["thread"], None)

    def test_propose_rejects_unknown_from_agent(self):
        rc = self._propose(from_="nonexistent.agent")
        self.assertNotEqual(rc, 0)
        inbox = self.root / "system" / "bus" / "board" / "inbox"
        self.assertEqual(list(inbox.glob("*.json")), [])

    def test_propose_rejects_empty_subject(self):
        rc = self._propose(subject="")
        self.assertNotEqual(rc, 0)

    def test_propose_two_calls_produce_two_distinct_files(self):
        rc1 = self._propose(project="contracting", subject="Task A")
        rc2 = self._propose(project="contracting", subject="Task B")
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        inbox = self.root / "system" / "bus" / "board" / "inbox"
        self.assertEqual(len(list(inbox.glob("*.json"))), 2)
```

- [ ] **Step 4: Run the new tests to verify they fail**

Run: `/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_bus.py::TestBusPropose -v 2>&1 | tail -30`
Expected: FAIL with `AttributeError: module 'bus' has no attribute 'cmd_propose'`
(all four tests fail this way).

- [ ] **Step 5: Refactor `cmd_send`'s delivery tail into a shared `_deliver` helper**

In `system/scripts/bus.py`, replace the body of `cmd_send` from the
`# Determine destination` comment through the `return 0` at the end of the
function with a call to a new shared helper, so `cmd_propose` can reuse the
exact same atomic-write-and-log logic. Replace this block (currently right
after the recipient-validation `if recipient not in known:` check inside
`cmd_send`):

```python
    # Determine destination
    _ensure_agent_dirs(recipient)
    dest_dir = _inbox_path(recipient)
    filename = _message_filename(msg)
    dest = dest_dir / filename

    # Atomic write: temp file in same dir, then rename
    fd, tmp = tempfile.mkstemp(dir=str(dest_dir), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(msg, f, indent=2)
            f.write("\n")
        os.rename(tmp, str(dest))
    except Exception as e:
        os.unlink(tmp)
        print(f"ERROR: write failed: {e}", file=sys.stderr)
        _log("send", "error", f"write_failed={e} id={msg.get('id', '?')}")
        return 1

    _log("send", "ok", f"id={msg['id']} from={msg['from']} to={recipient} type={msg['type']} dest={dest}")
    print(f"SENT: {dest}")

    # Learning messages also append pointer to memory
    if msg.get("type") == "learning" and recipient not in ("_open", "board"):
        _append_learning_pointer(recipient, msg)

    return 0
```

with:

```python
    return _deliver(msg, recipient, action="send", ok_prefix="SENT")


def _deliver(msg: dict, recipient: str, action: str, ok_prefix: str) -> int:
    """Shared atomic-write-and-log delivery, used by both cmd_send and cmd_propose."""
    _ensure_agent_dirs(recipient)
    dest_dir = _inbox_path(recipient)
    filename = _message_filename(msg)
    dest = dest_dir / filename

    # Atomic write: temp file in same dir, then rename
    fd, tmp = tempfile.mkstemp(dir=str(dest_dir), prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(msg, f, indent=2)
            f.write("\n")
        os.rename(tmp, str(dest))
    except Exception as e:
        os.unlink(tmp)
        print(f"ERROR: write failed: {e}", file=sys.stderr)
        _log(action, "error", f"write_failed={e} id={msg.get('id', '?')}")
        return 1

    _log(action, "ok", f"id={msg['id']} from={msg['from']} to={recipient} type={msg['type']} dest={dest}")
    print(f"{ok_prefix}: {dest}")

    # Learning messages also append pointer to memory
    if msg.get("type") == "learning" and recipient not in ("_open", "board"):
        _append_learning_pointer(recipient, msg)

    return 0
```

- [ ] **Step 6: Implement `cmd_propose`**

Add this function right after the `_deliver` helper you just added in Step 5
(before `cmd_list`) in `system/scripts/bus.py`:

```python
def cmd_propose(args) -> int:
    from_agent = getattr(args, "from_")
    project = args.project
    subject = args.subject
    body = getattr(args, "body", "") or ""

    msg = {
        "id": f"propose-{project}-{int(time.time())}",
        "from": from_agent,
        "to": "board",
        "subject": subject,
        "body": body,
        "thread": None,
        "type": "task_proposal",
        "project": project,
        "ts": datetime.now(_EDMONTON).isoformat(),
    }

    errors = _validate_message(msg)
    if errors:
        for err in errors:
            print(f"REJECTED: {err}", file=sys.stderr)
        _log("propose", "rejected", f"schema_errors={'; '.join(errors)} from={from_agent}")
        return 1

    known = _get_known_agent_ids()
    if from_agent not in known:
        err = f"unknown sender: {from_agent!r} (not in manifest)"
        print(f"REJECTED: {err}", file=sys.stderr)
        _log("propose", "rejected", f"unknown_sender={from_agent}")
        return 1

    return _deliver(msg, "board", action="propose", ok_prefix="PROPOSED")
```

This module needs `time` and `datetime`/`_EDMONTON` in scope — `datetime` and
`_EDMONTON` are already imported at the top of `bus.py`; add `time` to the
existing `import` block at the top of the file (change `import tempfile` to
also import `time` right below it):

```python
import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
```

- [ ] **Step 7: Wire the `propose` subcommand into argparse and `main()`**

In `system/scripts/bus.py`'s `main()`, add after the existing `p_list`
argument block (right before `args = parser.parse_args()`):

```python
    p_propose = sub.add_parser("propose", help="Propose a kanban backlog task")
    p_propose.add_argument("--from", dest="from_", required=True, help="Sender agent_id (must be a registered manifest agent)")
    p_propose.add_argument("--project", required=True, help="Target workspace/<project> dirname (kanban board id)")
    p_propose.add_argument("--subject", required=True, help="One-line task text")
    p_propose.add_argument("--body", default="", help="Optional rationale/context")
```

And add the dispatch branch (right after the existing `elif args.command ==
"list":` branch):

```python
    elif args.command == "propose":
        sys.exit(cmd_propose(args))
```

- [ ] **Step 8: Run the new tests to verify they pass**

Run: `/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_bus.py::TestBusPropose -v 2>&1 | tail -30`
Expected: all 4 tests PASS.

- [ ] **Step 9: Run the full bus test suite to verify no regressions**

Run: `/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_bus.py -v 2>&1 | tail -20`
Expected: all tests PASS (including the pre-existing `TestBusSend`,
`TestBusValidate`, `TestConsultRouter`, `TestBoardGateway`, `TestBusCLI`,
`TestActionField` classes — none of them call `cmd_send`'s internals in a
way `_deliver`'s extraction would change; `cmd_send`'s observable behavior
is unchanged, only its implementation was factored out).

- [ ] **Step 10: Commit**

```bash
git add system/bus/schema.json system/scripts/bus.py system/scripts/tests/test_bus.py
git commit -m "feat(bus): add task_proposal message type and propose subcommand"
```

---

### Task 2: `server/proposals.mjs` — proposal scan + decide logic

**Files:**
- Modify: `workspace/mercurial_dashboard/server/kanban.mjs` (export `atomicWrite`)
- Modify: `workspace/mercurial_dashboard/package.json` (fix broken `test` script glob)
- Create: `workspace/mercurial_dashboard/server/proposals.mjs`
- Create: `workspace/mercurial_dashboard/tests/kanban/proposals.test.mjs`

**Interfaces:**
- Consumes: `parseTodoMarkdown(markdown, boardId) -> Card[]` and
  `taskKey(boardId, text) -> string` (both already exported from
  `kanban.mjs`), plus the newly-exported `atomicWrite(filePath, content) ->
  Promise<void>`.
- Produces: `listProposals(boardInboxDir) -> Promise<Proposal[]>` where
  `Proposal = { id, from, project, subject, body, ts }`;
  `decideProposal(osRoot, boardInboxDir, boardProcessedDir, id, verdict) ->
  Promise<{ written: boolean, project: string, from: string }>` where
  `verdict` is `'approve' | 'reject'`, throwing an `Error` with `.status`
  set to `400` (bad verdict/project) or `404` (unknown id); and
  `insertAgentIntakeLine(markdown, line) -> string` (pure, exported for
  direct testing).

- [ ] **Step 1: Fix the broken `npm test` glob (pre-existing bug, blocks verifying this task's own tests)**

`node --test tests/kanban/` (the current `package.json` script) fails on
this Node version with `Cannot find module '.../tests/kanban'` — Node's
`--test` runner does not recursively resolve a bare directory path here. Open
`workspace/mercurial_dashboard/package.json` and change:

```json
    "test": "node --test tests/kanban/",
```

to:

```json
    "test": "node --test tests/kanban/*.test.mjs",
```

- [ ] **Step 2: Verify the fix — existing 38 kanban tests should now run via `npm test`**

Run (from `workspace/mercurial_dashboard/`): `npm test 2>&1 | tail -10`
Expected: `# tests 38`, `# pass 38`, `# fail 0`.

- [ ] **Step 3: Export `atomicWrite` from `kanban.mjs`**

In `workspace/mercurial_dashboard/server/kanban.mjs`, change:

```js
async function atomicWrite(filePath, content) {
```

to:

```js
export async function atomicWrite(filePath, content) {
```

Also update the file's header export list comment (top of file) to include
it — change:

```js
 *   saveOverlay(filePath, data)           → Promise<void>  (atomic temp+rename)
```

to add a line right after it:

```js
 *   saveOverlay(filePath, data)           → Promise<void>  (atomic temp+rename)
 *   atomicWrite(filePath, content)        → Promise<void>  (shared atomic file writer)
```

- [ ] **Step 4: Run existing kanban tests to confirm this export-only change is safe**

Run: `npm test 2>&1 | tail -10`
Expected: `# tests 38`, `# pass 38`, `# fail 0` (unchanged — `atomicWrite` was
already called internally by `saveOverlay`/`markTaskDone`; exporting it adds
a name, changes no behavior).

- [ ] **Step 5: Write the failing tests for `insertAgentIntakeLine`**

Create `workspace/mercurial_dashboard/tests/kanban/proposals.test.mjs`:

```js
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fsp from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {
  insertAgentIntakeLine,
  listProposals,
  decideProposal,
} from '../../server/proposals.mjs';
import { taskKey } from '../../server/kanban.mjs';

// ── insertAgentIntakeLine ───────────────────────────────────────────────────

test('insertAgentIntakeLine creates the block when absent', () => {
  const md = '## P1\n\n- [ ] existing task\n';
  const out = insertAgentIntakeLine(md, '- [ ] new proposed task');
  assert.match(out, /- \[ \] existing task/);
  assert.match(out, /<!-- human-locked: agent-intake -->\n- \[ \] new proposed task\n<!-- \/human-locked: agent-intake -->/);
});

test('insertAgentIntakeLine appends into an existing block, preserving other lines', () => {
  const md = [
    '## P1',
    '',
    '<!-- human-locked: agent-intake -->',
    '- [ ] first proposed task',
    '<!-- /human-locked: agent-intake -->',
    '',
  ].join('\n');
  const out = insertAgentIntakeLine(md, '- [ ] second proposed task');
  assert.match(out, /- \[ \] first proposed task/);
  assert.match(out, /- \[ \] second proposed task/);
  // second line lands before the closing sentinel
  const closeIdx = out.indexOf('<!-- /human-locked: agent-intake -->');
  const secondIdx = out.indexOf('- [ ] second proposed task');
  assert.ok(secondIdx < closeIdx);
});

test('insertAgentIntakeLine throws if the block is missing its closing sentinel', () => {
  const md = '<!-- human-locked: agent-intake -->\n- [ ] orphaned\n';
  assert.throws(() => insertAgentIntakeLine(md, '- [ ] x'));
});

// ── listProposals ────────────────────────────────────────────────────────────

async function writeInboxMsg(inboxDir, msg) {
  await fsp.mkdir(inboxDir, { recursive: true });
  await fsp.writeFile(path.join(inboxDir, `${msg.id}.json`), JSON.stringify(msg));
}

test('listProposals returns only task_proposal messages, ignores others', async () => {
  const tmp = await fsp.mkdtemp(path.join(os.tmpdir(), 'proposals_list_'));
  const inbox = path.join(tmp, 'inbox');
  await writeInboxMsg(inbox, {
    id: 'p1', from: 'system.vera', to: 'board', subject: 'Do X', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  await writeInboxMsg(inbox, {
    id: 'm1', from: 'system.vera', to: 'board', subject: 'Just a memo', body: '',
    thread: null, type: 'memo', ts: '2026-07-23T10:00:01-06:00',
  });
  const proposals = await listProposals(inbox);
  assert.equal(proposals.length, 1);
  assert.equal(proposals[0].id, 'p1');
  assert.equal(proposals[0].project, 'contracting');
});

test('listProposals ignores malformed JSON and non-.json files without throwing', async () => {
  const tmp = await fsp.mkdtemp(path.join(os.tmpdir(), 'proposals_bad_'));
  const inbox = path.join(tmp, 'inbox');
  await fsp.mkdir(inbox, { recursive: true });
  await fsp.writeFile(path.join(inbox, 'broken.json'), '{not json');
  await fsp.writeFile(path.join(inbox, 'readme.txt'), 'not a message');
  const proposals = await listProposals(inbox);
  assert.deepEqual(proposals, []);
});

test('listProposals returns empty array when inbox dir does not exist', async () => {
  const proposals = await listProposals('/nonexistent/path/inbox');
  assert.deepEqual(proposals, []);
});

// ── decideProposal ───────────────────────────────────────────────────────────

async function makeTmpBusAndProject() {
  const tmp = await fsp.mkdtemp(path.join(os.tmpdir(), 'proposals_decide_'));
  const inbox = path.join(tmp, 'bus', 'board', 'inbox');
  const processed = path.join(tmp, 'bus', 'board', 'processed');
  await fsp.mkdir(inbox, { recursive: true });
  await fsp.mkdir(path.join(tmp, 'workspace', 'contracting'), { recursive: true });
  await fsp.writeFile(
    path.join(tmp, 'workspace', 'contracting', 'TODO.md'),
    '## P1\n\n- [ ] existing task\n',
  );
  return { osRoot: tmp, inbox, processed };
}

test('decideProposal reject moves the file and writes nothing', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'rej1', from: 'system.vera', to: 'board', subject: 'Reject me', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  const result = await decideProposal(osRoot, inbox, processed, 'rej1', 'reject');
  assert.equal(result.written, false);
  assert.deepEqual(await fsp.readdir(inbox), []);
  assert.deepEqual(await fsp.readdir(processed), ['rej1.json']);
  const todo = await fsp.readFile(path.join(osRoot, 'workspace', 'contracting', 'TODO.md'), 'utf8');
  assert.doesNotMatch(todo, /Reject me/);
});

test('decideProposal approve writes the intake block and moves the file', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'app1', from: 'system.vera', to: 'board', subject: 'Approve me', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  const result = await decideProposal(osRoot, inbox, processed, 'app1', 'approve');
  assert.equal(result.written, true);
  assert.equal(result.project, 'contracting');
  assert.equal(result.from, 'system.vera');
  const todo = await fsp.readFile(path.join(osRoot, 'workspace', 'contracting', 'TODO.md'), 'utf8');
  assert.match(todo, /- \[ \] Approve me \*\(from system\.vera, 2026-07-23\)\*/);
  assert.match(todo, /<!-- human-locked: agent-intake -->/);
  assert.deepEqual(await fsp.readdir(processed), ['app1.json']);
});

test('decideProposal approve skips the write but still processes when the task already exists', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  const key = taskKey('contracting', 'existing task');
  await writeInboxMsg(inbox, {
    id: 'dup1', from: 'system.vera', to: 'board', subject: 'existing task', body: '',
    thread: null, type: 'task_proposal', project: 'contracting', ts: '2026-07-23T10:00:00-06:00',
  });
  const result = await decideProposal(osRoot, inbox, processed, 'dup1', 'approve');
  assert.equal(result.written, false);
  assert.ok(key, 'sanity: taskKey computed');
  const todo = await fsp.readFile(path.join(osRoot, 'workspace', 'contracting', 'TODO.md'), 'utf8');
  assert.doesNotMatch(todo, /agent-intake/);
  assert.deepEqual(await fsp.readdir(processed), ['dup1.json']);
});

test('decideProposal approve rejects project: "global" with status 400', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'glob1', from: 'system.vera', to: 'board', subject: 'Global task', body: '',
    thread: null, type: 'task_proposal', project: 'global', ts: '2026-07-23T10:00:00-06:00',
  });
  await assert.rejects(
    () => decideProposal(osRoot, inbox, processed, 'glob1', 'approve'),
    (err) => err.status === 400,
  );
});

test('decideProposal approve rejects a project with no TODO.md with status 400', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await writeInboxMsg(inbox, {
    id: 'nop1', from: 'system.vera', to: 'board', subject: 'No project', body: '',
    thread: null, type: 'task_proposal', project: 'no_such_project', ts: '2026-07-23T10:00:00-06:00',
  });
  await assert.rejects(
    () => decideProposal(osRoot, inbox, processed, 'nop1', 'approve'),
    (err) => err.status === 400,
  );
});

test('decideProposal on unknown id throws 404', async () => {
  const { osRoot, inbox, processed } = await makeTmpBusAndProject();
  await assert.rejects(
    () => decideProposal(osRoot, inbox, processed, 'nonexistent-id', 'approve'),
    (err) => err.status === 404,
  );
});
```

- [ ] **Step 6: Run the new test file to verify it fails**

Run: `node --test tests/kanban/proposals.test.mjs 2>&1 | tail -20`
Expected: FAIL — `Cannot find module '../../server/proposals.mjs'` (file
doesn't exist yet).

- [ ] **Step 7: Implement `server/proposals.mjs`**

Create `workspace/mercurial_dashboard/server/proposals.mjs`:

```js
/**
 * proposals.mjs — agent → kanban backlog proposal pipeline.
 * Scans system/bus/board/inbox/ for type=task_proposal messages and,
 * on approval, writes the task into the target project's TODO.md inside
 * a <!-- human-locked: agent-intake --> block (Iris-safe sentinel).
 *
 * Exports:
 *   listProposals(boardInboxDir)                                → Promise<Proposal[]>
 *   decideProposal(osRoot, boardInboxDir, boardProcessedDir,
 *                  id, verdict)                                 → Promise<{written, project, from}>
 *   insertAgentIntakeLine(markdown, line)                       → string  (pure)
 */

import fsp  from 'node:fs/promises';
import path from 'node:path';
import { parseTodoMarkdown, taskKey, atomicWrite } from './kanban.mjs';

const AGENT_INTAKE_OPEN  = '<!-- human-locked: agent-intake -->';
const AGENT_INTAKE_CLOSE = '<!-- /human-locked: agent-intake -->';

// ── insertAgentIntakeLine ─────────────────────────────────────────────────────

/**
 * Insert `line` into the agent-intake locked block, creating the block at
 * end-of-file if it doesn't exist yet. Pure string transform — no I/O.
 */
export function insertAgentIntakeLine(markdown, line) {
  const openIdx = markdown.indexOf(AGENT_INTAKE_OPEN);
  if (openIdx === -1) {
    const base = markdown.replace(/\n*$/, '');
    return `${base}\n\n${AGENT_INTAKE_OPEN}\n${line}\n${AGENT_INTAKE_CLOSE}\n`;
  }
  const closeIdx = markdown.indexOf(AGENT_INTAKE_CLOSE, openIdx);
  if (closeIdx === -1) {
    throw new Error('agent-intake block is missing its closing sentinel');
  }
  return markdown.slice(0, closeIdx) + `${line}\n` + markdown.slice(closeIdx);
}

// ── listProposals ─────────────────────────────────────────────────────────────

export async function listProposals(boardInboxDir) {
  let entries = [];
  try {
    entries = await fsp.readdir(boardInboxDir);
  } catch {
    return [];
  }

  const proposals = [];
  for (const name of entries) {
    if (!name.endsWith('.json')) continue;
    let msg;
    try {
      msg = JSON.parse(await fsp.readFile(path.join(boardInboxDir, name), 'utf8'));
    } catch {
      continue; // malformed JSON — skip, don't crash the scan
    }
    if (msg.type !== 'task_proposal') continue;
    if (typeof msg.id !== 'string' || typeof msg.subject !== 'string') continue;
    proposals.push({
      id:      msg.id,
      from:    msg.from,
      project: msg.project,
      subject: msg.subject,
      body:    msg.body ?? '',
      ts:      msg.ts,
    });
  }
  proposals.sort((a, b) => String(a.ts).localeCompare(String(b.ts)));
  return proposals;
}

// ── decideProposal ────────────────────────────────────────────────────────────

async function findProposalFile(boardInboxDir, id) {
  let entries = [];
  try {
    entries = await fsp.readdir(boardInboxDir);
  } catch {
    return null;
  }
  for (const name of entries) {
    if (!name.endsWith('.json')) continue;
    const filePath = path.join(boardInboxDir, name);
    let msg;
    try {
      msg = JSON.parse(await fsp.readFile(filePath, 'utf8'));
    } catch {
      continue;
    }
    if (msg.type === 'task_proposal' && msg.id === id) {
      return { msg, filePath, name };
    }
  }
  return null;
}

async function writeApprovedTask(osRoot, msg) {
  const project = msg.project;
  if (typeof project !== 'string' || project === 'global') {
    const err = new Error(`project must be a non-global project id, got ${JSON.stringify(project)}`);
    err.status = 400;
    throw err;
  }
  const todoPath = path.join(osRoot, 'workspace', project, 'TODO.md');
  let md;
  try {
    md = await fsp.readFile(todoPath, 'utf8');
  } catch (err) {
    if (err.code === 'ENOENT') {
      const e = new Error(`project ${project} has no TODO.md`);
      e.status = 400;
      throw e;
    }
    throw err;
  }

  const key = taskKey(project, msg.subject);
  const liveKeys = new Set(parseTodoMarkdown(md, project).map(c => c.key));
  if (liveKeys.has(key)) return false;

  const date = String(msg.ts ?? new Date().toISOString()).slice(0, 10);
  const line = `- [ ] ${msg.subject} *(from ${msg.from}, ${date})*`;
  await atomicWrite(todoPath, insertAgentIntakeLine(md, line));
  return true;
}

/**
 * @param {string} osRoot
 * @param {string} boardInboxDir
 * @param {string} boardProcessedDir
 * @param {string} id
 * @param {'approve'|'reject'} verdict
 * @returns {Promise<{written: boolean, project: string, from: string}>}
 */
export async function decideProposal(osRoot, boardInboxDir, boardProcessedDir, id, verdict) {
  if (verdict !== 'approve' && verdict !== 'reject') {
    const err = new Error(`verdict must be 'approve' or 'reject', got ${verdict}`);
    err.status = 400;
    throw err;
  }

  const match = await findProposalFile(boardInboxDir, id);
  if (!match) {
    const err = new Error(`no pending task_proposal with id ${id}`);
    err.status = 404;
    throw err;
  }
  const { msg, filePath, name } = match;

  let written = false;
  if (verdict === 'approve') {
    written = await writeApprovedTask(osRoot, msg);
  }

  await fsp.mkdir(boardProcessedDir, { recursive: true });
  await fsp.rename(filePath, path.join(boardProcessedDir, name));

  return { written, project: msg.project, from: msg.from };
}
```

- [ ] **Step 8: Run the new test file to verify it passes**

Run: `node --test tests/kanban/proposals.test.mjs 2>&1 | tail -20`
Expected: all tests PASS (12 tests: 3 `insertAgentIntakeLine` + 3
`listProposals` + 6 `decideProposal`).

- [ ] **Step 9: Run the full kanban suite to confirm no regressions**

Run: `npm test 2>&1 | tail -10`
Expected: `# tests 50` (38 existing + 12 new), `# pass 50`, `# fail 0`.

- [ ] **Step 10: Commit**

```bash
git add server/kanban.mjs server/proposals.mjs tests/kanban/proposals.test.mjs package.json
git commit -m "feat(kanban): add proposals.mjs — list/decide agent task proposals"
```

---

### Task 3: Wire the two new routes into `agentic-bridge.mjs`

**Files:**
- Modify: `workspace/mercurial_dashboard/server/agentic-bridge.mjs`

**Interfaces:**
- Consumes: `listProposals`, `decideProposal` from `./proposals.mjs` (Task 2).
- Produces: `GET /api/todos/proposals -> { proposals: Proposal[] }`;
  `POST /api/todos/proposals/decide` body `{ id, verdict }` ->
  `{ ok: true, written: boolean }`, matching the shape `KanbanBoard.tsx`
  (Task 4) will consume.

- [ ] **Step 1: Import `proposals.mjs` and add path constants**

In `workspace/mercurial_dashboard/server/agentic-bridge.mjs`, change the
existing kanban import block:

```js
import {
  buildBoards,
  loadOverlay,
  saveOverlay,
  markTaskDone,
} from './kanban.mjs';
```

to also import the new module right after it:

```js
import {
  buildBoards,
  loadOverlay,
  saveOverlay,
  markTaskDone,
} from './kanban.mjs';
import { listProposals, decideProposal } from './proposals.mjs';
```

Then add two path constants right after the existing `BRIDGE_LOG` constant:

```js
const OVERLAY_PATH = path.join(OS_ROOT, 'workspace/mercurial_dashboard/kanban_state.json');
const BRIDGE_LOG   = path.join(OS_ROOT, 'system/logs/mercurial_bridge.log');
const BOARD_INBOX_PATH     = path.join(OS_ROOT, 'system/bus/board/inbox');
const BOARD_PROCESSED_PATH = path.join(OS_ROOT, 'system/bus/board/processed');
```

- [ ] **Step 2: Add the two routes**

In the same file, find the `/api/todos/state` route block — it ends with
this closing brace right before the `// ── POST endpoints (all require
auth) ────` divider comment:

```js
      try {
        const overlay = await loadOverlay(OVERLAY_PATH);
        overlay.overlay[key] = { column, movedAt: new Date().toISOString() };
        await saveOverlay(OVERLAY_PATH, overlay);
        return send(res, 200, { ok: true });
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    // ── POST endpoints (all require auth) ────────────────────────────────────
```

Insert the two new routes between that closing `}` (of `/api/todos/state`)
and the `// ── POST endpoints` divider:

```js
      try {
        const overlay = await loadOverlay(OVERLAY_PATH);
        overlay.overlay[key] = { column, movedAt: new Date().toISOString() };
        await saveOverlay(OVERLAY_PATH, overlay);
        return send(res, 200, { ok: true });
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    // /api/todos/proposals — agent-proposed backlog tasks awaiting review
    if (req.method === 'GET' && url.pathname === '/api/todos/proposals') {
      try {
        const proposals = await listProposals(BOARD_INBOX_PATH);
        return send(res, 200, { proposals });
      } catch (err) {
        return send(res, 500, { error: String(err) });
      }
    }

    // /api/todos/proposals/decide — approve writes into the project's
    // TODO.md agent-intake block; reject just archives the bus message.
    if (req.method === 'POST' && url.pathname === '/api/todos/proposals/decide') {
      let raw = '';
      for await (const chunk of req) {
        raw += chunk;
        if (raw.length > 65_536) return send(res, 413, { error: 'payload too large' });
      }
      let body;
      try { body = JSON.parse(raw); } catch { return send(res, 400, { error: 'invalid JSON' }); }

      const { id, verdict } = body ?? {};
      if (typeof id !== 'string' || !id) {
        return send(res, 400, { error: 'id must be a non-empty string' });
      }
      if (verdict !== 'approve' && verdict !== 'reject') {
        return send(res, 400, { error: 'verdict must be approve or reject' });
      }

      try {
        const result = await decideProposal(OS_ROOT, BOARD_INBOX_PATH, BOARD_PROCESSED_PATH, id, verdict);
        await fsp.appendFile(
          BRIDGE_LOG,
          `${new Date().toISOString()} [mercurial_bridge] kanban_proposal id=${id} project=${result.project} verdict=${verdict} written=${result.written} from=${result.from}\n`,
        );
        return send(res, 200, { ok: true, written: result.written });
      } catch (err) {
        return send(res, err.status ?? 500, { error: err.message ?? String(err) });
      }
    }

    // ── POST endpoints (all require auth) ────────────────────────────────────
```

- [ ] **Step 3: Update the file's header doc comment**

Near the top of `agentic-bridge.mjs`, the endpoint list comment currently
ends its GET section with `/api/rules`. Add the two new endpoints to that
list (insert right after the existing `GET  /api/rules` line):

```js
 *   GET  /api/rules                 vera rules.yaml as JSON
 *   GET  /api/todos/proposals       pending agent task_proposal bus messages
 *   POST /api/todos/proposals/decide  approve/reject a proposal (writes TODO.md on approve)
```

- [ ] **Step 4: Manually verify the routes with the bridge running**

Restart the bridge so the new code loads:

```bash
cd /opt/data/agentic-os-root/workspace/mercurial_dashboard
ps aux | grep "node server/agentic-bridge" | grep -v grep
```

Note the PID from that output, then:

```bash
kill <PID> && sleep 1 && (nohup node server/agentic-bridge.mjs >> /opt/data/agentic-os-root/system/logs/mercurial_bridge.log 2>&1 &) && sleep 1 && curl -s localhost:8787/api/health
```

Expected: `{"ok":true,...}`.

Send a real proposal via the Task 1 CLI, then confirm it's listed:

```bash
python3 /opt/data/agentic-os-root/system/scripts/bus.py propose \
  --from system.vera --project contracting \
  --subject "Plan-verify: test proposal from Task 3" \
  --body "manual verification, safe to reject"
curl -s localhost:8787/api/todos/proposals | python3 -m json.tool
```

Expected: JSON with one proposal object, `subject: "Plan-verify: test
proposal from Task 3"`, `project: "contracting"`.

Reject it (so this manual check leaves no residue) and confirm it's gone:

```bash
PROP_ID=$(curl -s localhost:8787/api/todos/proposals | python3 -c "import json,sys; print(json.load(sys.stdin)['proposals'][0]['id'])")
curl -s -X POST localhost:8787/api/todos/proposals/decide \
  -H 'Content-Type: application/json' \
  -d "{\"id\":\"${PROP_ID}\",\"verdict\":\"reject\"}"
curl -s localhost:8787/api/todos/proposals
tail -1 /opt/data/agentic-os-root/system/logs/mercurial_bridge.log
```

Expected: decide call returns `{"ok":true,"written":false}`; the proposals
list is now `{"proposals":[]}`; the log line shows
`kanban_proposal id=... project=contracting verdict=reject written=false
from=system.vera`.

- [ ] **Step 5: Commit**

```bash
git add server/agentic-bridge.mjs
git commit -m "feat(bridge): wire GET/POST /api/todos/proposals routes"
```

---

### Task 4: Kanban UI — proposal cards on the Backlog column

**Files:**
- Modify: `workspace/mercurial_dashboard/src/components/kanban/KanbanBoard.tsx`

**Interfaces:**
- Consumes: `GET /api/todos/proposals -> { proposals: Proposal[] }`,
  `POST /api/todos/proposals/decide` from Task 3.
- Produces: nothing consumed by later tasks (UI leaf).

- [ ] **Step 1: Add the `Proposal` type and fetch helpers**

In `KanbanBoard.tsx`, right after the existing `Board` interface (before
`type Column = ...`), add:

```ts
interface Proposal {
  id:      string;
  from:    string;
  project: string;
  subject: string;
  body:    string;
  ts:      string;
}
```

Right after the existing `postState` function, add:

```ts
async function fetchProposals(): Promise<Proposal[]> {
  const res = await fetch('/api/todos/proposals');
  if (!res.ok) throw new Error(`/api/todos/proposals ${res.status}`);
  const { proposals } = await res.json();
  return proposals as Proposal[];
}

async function postDecision(id: string, verdict: 'approve' | 'reject'): Promise<void> {
  const res = await fetch('/api/todos/proposals/decide', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ id, verdict }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error ?? `HTTP ${res.status}`);
  }
}

function timeAgo(iso: string): string {
  const mins = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}
```

- [ ] **Step 2: Add the `ProposalCard` component**

Right after the existing `Card` component (`const Card = memo(...)`), add:

```tsx
// ── ProposalCard component ────────────────────────────────────────────────────

const ProposalCard = memo(function ProposalCard({
  proposal,
  onDecide,
}: {
  proposal: Proposal;
  onDecide: (id: string, verdict: 'approve' | 'reject') => void;
}) {
  return (
    <div className="rounded-xl border border-dashed border-volt-500/60 bg-volt-500/10 px-3 py-2 text-left">
      <p className="text-sm font-extralight leading-snug text-volt-300">{proposal.subject}</p>
      <div className="mt-1 flex items-center justify-between gap-2">
        <span className="truncate text-[10px] font-light tracking-mercurial text-mercury-500">
          {proposal.from} · {timeAgo(proposal.ts)}
        </span>
        <div className="flex shrink-0 gap-1">
          <button
            onClick={() => onDecide(proposal.id, 'approve')}
            title="approve"
            className="rounded bg-volt-500/20 px-2 py-0.5 text-[10px] font-light text-volt-300 hover:bg-volt-500/30"
          >
            ✓
          </button>
          <button
            onClick={() => onDecide(proposal.id, 'reject')}
            title="reject"
            className="rounded bg-white/[0.04] px-2 py-0.5 text-[10px] font-light text-mercury-500 hover:bg-white/[0.08]"
          >
            ✗
          </button>
        </div>
      </div>
    </div>
  );
});
```

- [ ] **Step 3: Thread `proposals`/`onDecide` through the `Column` component**

Change the `Column` component's props type and render body. Replace:

```tsx
const Column = memo(function Column({
  col,
  cards,
  onDragStart,
  onDrop,
}: {
  col:         Column;
  cards:       KanbanCard[];
  onDragStart: (key: string) => void;
  onDrop:      (col: Column) => void;
}) {
```

with:

```tsx
const Column = memo(function Column({
  col,
  cards,
  proposals,
  onDragStart,
  onDrop,
  onDecide,
}: {
  col:         Column;
  cards:       KanbanCard[];
  proposals?:  Proposal[];
  onDragStart: (key: string) => void;
  onDrop:      (col: Column) => void;
  onDecide?:   (id: string, verdict: 'approve' | 'reject') => void;
}) {
```

Then, inside the drop-zone `<div>`, replace:

```tsx
        {cards.map((card) => (
          <Card key={card.key} card={card} onDragStart={onDragStart} />
        ))}
```

with:

```tsx
        {proposals?.map((p) => (
          <ProposalCard key={p.id} proposal={p} onDecide={onDecide!} />
        ))}
        {cards.map((card) => (
          <Card key={card.key} card={card} onDragStart={onDragStart} />
        ))}
```

- [ ] **Step 4: Add `proposals` state, loading, and the decide handler in `KanbanBoard`**

In the `KanbanBoard` component, right after the existing `const [boards,
setBoards] = useState<Board[]>([]);` line, add:

```ts
  const [proposals, setProposals] = useState<Proposal[]>([]);
```

Right after the existing `load` callback (which ends with `}, [boardId,
showError]);`), add:

```ts
  const loadProposals = useCallback(async () => {
    try {
      const next = await fetchProposals();
      setProposals(next);
    } catch (err) {
      showError(`Failed to load proposals: ${String(err)}`);
    }
  }, [showError]);
```

Replace the existing polling effect:

```ts
  // Initial load + 60 s polling
  useEffect(() => {
    load();
    const id = setInterval(load, POLL_MS);
    return () => clearInterval(id);
  }, [load]);
```

with:

```ts
  // Initial load + 60 s polling
  useEffect(() => {
    load();
    loadProposals();
    const id = setInterval(() => { load(); loadProposals(); }, POLL_MS);
    return () => clearInterval(id);
  }, [load, loadProposals]);
```

Right after the existing `handleDrop` callback, add the decide handler:

```ts
  const handleDecide = useCallback(async (id: string, verdict: 'approve' | 'reject') => {
    const prevProposals = proposals;
    setProposals(prev => prev.filter(p => p.id !== id));
    try {
      await postDecision(id, verdict);
      if (verdict === 'approve') load();
    } catch (err) {
      setProposals(prevProposals);
      showError(`Decision failed: ${String(err)}`);
    }
  }, [proposals, load, showError]);
```

- [ ] **Step 5: Pass proposals into the Backlog column**

Replace the three-column render:

```tsx
        {(['backlog', 'in_progress', 'done'] as Column[]).map(col => (
          <Column
            key={col}
            col={col}
            cards={cardsByColumn(col)}
            onDragStart={handleDragStart}
            onDrop={handleDrop}
          />
        ))}
```

with:

```tsx
        {(['backlog', 'in_progress', 'done'] as Column[]).map(col => (
          <Column
            key={col}
            col={col}
            cards={cardsByColumn(col)}
            proposals={col === 'backlog' ? proposals.filter(p => p.project === boardId) : undefined}
            onDragStart={handleDragStart}
            onDrop={handleDrop}
            onDecide={col === 'backlog' ? handleDecide : undefined}
          />
        ))}
```

- [ ] **Step 6: Type-check and build**

Run (from `workspace/mercurial_dashboard/`): `npm run build 2>&1 | tail -20`
Expected: `✓ built in ...s`, no TypeScript errors.

- [ ] **Step 7: Manual browser verification**

Restart the frontend server so the new build is served (frontend server
serves from `dist/`, matching the existing rebuild convention documented for
this project):

```bash
ps aux | grep "node server/frontend-server" | grep -v grep
```

Note the PID, then:

```bash
kill <PID> && sleep 1 && (nohup node server/frontend-server.mjs >> /opt/data/agentic-os-root/system/logs/mercurial_frontend.log 2>&1 &)
```

Send a real test proposal, open the dashboard, switch the board picker to
"contracting", and confirm a dashed amber/volt card with "✓/✗" appears at
the top of Backlog:

```bash
python3 /opt/data/agentic-os-root/system/scripts/bus.py propose \
  --from system.vera --project contracting \
  --subject "Plan-verify: UI check for Task 4" \
  --body "manual verification"
```

Click ✓ (approve) in the browser. Confirm: the card disappears from the
proposal styling and a normal (non-dashed) backlog card with the same text
appears after the board reload. Then verify the source file:

```bash
grep -A3 "agent-intake" /opt/data/agentic-os-root/workspace/contracting/TODO.md
```

Expected: the `<!-- human-locked: agent-intake -->` block containing `- [ ]
Plan-verify: UI check for Task 4 *(from system.vera, <date>)*`.

- [ ] **Step 8: Clean up the manual test artifact**

This is real data in a real project TODO.md — remove the test line added in
Step 7 (leave the empty `agent-intake` block sentinels in place, they're
harmless and will be reused by the next real proposal):

```bash
cd /opt/data/agentic-os-root
sed -i '/Plan-verify: UI check for Task 4/d' workspace/contracting/TODO.md
git diff workspace/contracting/TODO.md
```

Confirm the diff only removes that one test line (the `agent-intake`
sentinel lines may remain — that's fine and expected for the next real
proposal to land in).

- [ ] **Step 9: Commit**

```bash
git add src/components/kanban/KanbanBoard.tsx
git commit -m "feat(kanban): render agent task proposals on the Backlog column"
```

---

### Task 5: End-to-end verification

**Files:** none (verification only — confirms Tasks 1–4 integrate correctly
end to end, from CLI to UI to TODO.md).

**Interfaces:** none (terminal task).

- [ ] **Step 1: Run the full automated test suite (Python + JS)**

```bash
cd /opt/data/agentic-os-root
/opt/hermes/venv/bin/python3 -m pytest system/scripts/tests/test_bus.py -v 2>&1 | tail -10
cd workspace/mercurial_dashboard && npm test 2>&1 | tail -10
```

Expected: bus tests all PASS; `npm test` reports `# tests 50`, `# pass 50`,
`# fail 0`.

- [ ] **Step 2: Full CLI → bridge → TODO.md → bridge round trip**

```bash
cd /opt/data/agentic-os-root
python3 system/scripts/bus.py propose \
  --from system.vera --project contracting \
  --subject "E2E verify: full pipeline round trip" \
  --body "final plan verification, will be rejected below"

curl -s localhost:8787/api/todos/proposals | python3 -m json.tool
```

Expected: the proposal is listed with `project: "contracting"`.

- [ ] **Step 3: Approve via the bridge and confirm the TODO.md write**

```bash
PROP_ID=$(curl -s localhost:8787/api/todos/proposals | python3 -c "
import json,sys
props = json.load(sys.stdin)['proposals']
print([p['id'] for p in props if p['subject'].startswith('E2E verify')][0])
")
curl -s -X POST localhost:8787/api/todos/proposals/decide \
  -H 'Content-Type: application/json' \
  -d "{\"id\":\"${PROP_ID}\",\"verdict\":\"approve\"}"
grep -A3 "agent-intake" workspace/contracting/TODO.md
curl -s localhost:8787/api/todos | python3 -c "
import json,sys
boards = json.load(sys.stdin)['boards']
b = [x for x in boards if x['id']=='contracting'][0]
matches = [c for c in b['cards'] if 'E2E verify' in c['text']]
print(matches)
"
```

Expected: decide returns `{"ok":true,"written":true}`; the grep shows the
new line inside the `agent-intake` block; the `/api/todos` scan shows one
card with `text` containing `"E2E verify: full pipeline round trip"` and
`column: "backlog"`.

- [ ] **Step 4: Confirm the bus message was archived, not left in inbox**

```bash
ls system/bus/board/inbox/ | grep -i "e2e\|propose-contracting" || echo "not in inbox (expected)"
ls system/bus/board/processed/ | grep -i "propose-contracting"
tail -3 system/logs/mercurial_bridge.log
```

Expected: nothing matching in `inbox/`; one matching file in `processed/`;
the last log line shows `kanban_proposal ... project=contracting
verdict=approve written=true from=system.vera`.

- [ ] **Step 5: Clean up this verification's TODO.md write**

```bash
sed -i '/E2E verify: full pipeline round trip/d' workspace/contracting/TODO.md
git diff workspace/contracting/TODO.md
```

Expected diff: only the one line removed. If this task's Task 4 Step 8
already cleaned up its own separate test line, this diff will be small and
isolated to this task's own test line.

- [ ] **Step 6: Confirm Iris safety — the locked block round-trips through `extract_locked`/`restore_locked`**

```bash
cd /opt/data/agentic-os-root
python3 -c "
import sys
sys.path.insert(0, 'system/scripts')
from iris_plan import extract_locked, restore_locked
md = open('workspace/contracting/TODO.md').read()
stripped, blocks = extract_locked(md)
restored = restore_locked(stripped, blocks)
assert restored == md, 'locked-block round trip changed the file!'
print('OK: agent-intake block round-trips through Iris untouched')
"
```

Expected: prints `OK: agent-intake block round-trips through Iris
untouched` with no assertion error.

- [ ] **Step 7: Final commit (only if any cleanup steps produced a diff)**

```bash
git status --short
```

If `workspace/contracting/TODO.md` shows no diff (cleanup steps above
already restored it exactly), there is nothing to commit for this task —
Tasks 1–4 are already committed individually. If any stray diff remains,
review it with `git diff` and commit only if it's expected (e.g. an
intentionally-kept empty `agent-intake` block sentinel pair):

```bash
git add workspace/contracting/TODO.md
git commit -m "chore: verify kanban backlog pipeline end to end (no functional change)"
```
