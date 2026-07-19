# GOAL.md Propagation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Wire the approved GOAL.md into Vera's synthesis context, register it in the manifest, add a one-line contribution field to every agent SOUL.md, and document the per-project propagation pattern for future use.

**Architecture:** Three layers of change — (1) manifest gets a top-level `goal` key as a system reference, (2) `vera_workflows.py` gains a `_load_goal()` helper injected into `cross_agent_synthesis` and `agent_health_report` prompts so Vera evaluates findings against the north-star, (3) every SOUL.md gains a `## Contribution to GOAL.md` section with one line mapping the agent to its financial milestone.

**Tech Stack:** Python 3, JSON (manifest), Markdown (SOUL.md files), pytest (existing test suite at `system/scripts/tests/`)

## Global Constraints

- GOAL.md lives at `/opt/data/agentic-os-root/GOAL.md` — do not move it
- `vera_workflows.py` lives at `/opt/data/agentic-os-root/system/scripts/vera_workflows.py`
- Manifest lives at `/opt/data/agentic-os-root/system/manifest.json`
- Tests live at `/opt/data/agentic-os-root/system/scripts/tests/test_vera_workflows.py`
- Run tests from `/opt/data/agentic-os-root/system/scripts/` with `python3 -m pytest tests/ -v`
- Vera's hard constraints: never modify SOUL.md or scripts autonomously — GOAL.md injection is read-only context, not a write target
- `_load_goal()` must gracefully return `""` if GOAL.md is missing — never raise

---

## File Map

| File | Action | What changes |
|---|---|---|
| `system/manifest.json` | Modify | Add top-level `"goal"` key |
| `system/scripts/vera_workflows.py` | Modify | Add `_load_goal()`, inject into 2 prompts |
| `system/scripts/tests/test_vera_workflows.py` | Modify | Add tests for `_load_goal()` and goal-injected prompts |
| `projects/orchestrator/SOUL.md` | Modify | Add `## Contribution to GOAL.md` section |
| `projects/career/strategy/SOUL.md` | Modify | Add contribution section |
| `projects/career/market/SOUL.md` | Modify | Add contribution section |
| `projects/career/brand/SOUL.md` | Modify | Add contribution section |
| `projects/career/credentials/SOUL.md` | Modify | Add contribution section |
| `projects/career/compensation/SOUL.md` | Modify | Add contribution section |
| `projects/trading/SOUL.md` | Modify | Add contribution section |
| `projects/trading/quant/SOUL.md` | Modify | Add contribution section |
| `projects/trading/risk/SOUL.md` | Modify | Add contribution section |
| `projects/trading/intel/SOUL.md` | Modify | Add contribution section |
| `projects/trading/scanner/SOUL.md` | Modify | Add contribution section |
| `projects/trading/strategies/SOUL.md` | Modify | Add contribution section |
| `projects/accounting_and_forecast/SOUL.md` | Modify | Add contribution section |
| `projects/code_audit/SOUL.md` | Modify | Add contribution section |
| `projects/amazon_storefront/SOUL.md` | Modify | Add contribution section |
| `projects/system/health_report/SOUL.md` | Modify | Add contribution section |
| `projects/research_synthesis/SOUL.md` | Modify | Add contribution section |
| `projects/research_synthesis/strategy/SOUL.md` | Modify | Add contribution section |
| `projects/research_synthesis/finance/SOUL.md` | Modify | Add contribution section |
| `projects/research_synthesis/marketing/SOUL.md` | Modify | Add contribution section |
| `projects/research_synthesis/marketing/social_media/SOUL.md` | Modify | Add contribution section |
| `projects/research_synthesis/product/SOUL.md` | Modify | Add contribution section |
| `projects/research_synthesis/operations/SOUL.md` | Modify | Add contribution section |
| `projects/petty_cash/SOUL.md` | Modify | Add contribution section |
| `docs/superpowers/plans/per-project-goal-propagation-pattern.md` | Create | Design doc for future per-project GOAL.md files |

---

## Task 1: Register GOAL.md in manifest.json

**Files:**
- Modify: `system/manifest.json`

**Interfaces:**
- Produces: `manifest["goal"]` — absolute path string consumed by Task 2's `_load_goal()`

- [x] **Step 1: Add the `goal` key to manifest.json**

Open `system/manifest.json`. Add a new top-level key after `"description"`:

```json
"goal": "/opt/data/agentic-os-root/GOAL.md",
```

The resulting top of the file should look like:

```json
{
  "os_version": "0.1.0",
  "initialized": "2026-06-23",
  "owner": "coltonboxell@gmail.com",
  "description": "Agentic OS — ...",
  "goal": "/opt/data/agentic-os-root/GOAL.md",
  "agents": {
```

- [x] **Step 2: Validate JSON is still valid**

```bash
python3 -c "import json; json.load(open('system/manifest.json')); print('OK')"
```

Expected: `OK`

- [x] **Step 3: Commit**

```bash
git add system/manifest.json
git commit -m "feat: register GOAL.md as top-level manifest reference"
```

---

## Task 2: Add `_load_goal()` to vera_workflows.py and inject into synthesis prompts

**Files:**
- Modify: `system/scripts/vera_workflows.py`
- Modify: `system/scripts/tests/test_vera_workflows.py`

**Interfaces:**
- Consumes: `manifest["goal"]` path from Task 1 (but `_load_goal()` reads the path directly from `OS_ROOT`, not from manifest — simpler and consistent with `_load_soul()`)
- Produces: `_load_goal() -> str` — used in `cross_agent_synthesis` and `agent_health_report` prompts

- [x] **Step 1: Write the failing tests**

Add to `system/scripts/tests/test_vera_workflows.py` after the existing imports:

```python
def test_load_goal_returns_content_when_file_exists(tmp_path):
    goal_file = tmp_path / "GOAL.md"
    goal_file.write_text("# GOAL\nI want a penthouse and a sailboat.\n")
    with patch("vera_workflows.OS_ROOT", str(tmp_path)):
        result = wf._load_goal()
    assert "penthouse" in result
    assert "sailboat" in result


def test_load_goal_returns_empty_string_when_missing(tmp_path):
    with patch("vera_workflows.OS_ROOT", str(tmp_path)):
        result = wf._load_goal()
    assert result == ""


def test_cross_agent_synthesis_includes_goal_in_prompt(tmp_path):
    root = make_os_root(tmp_path)
    vera_data_dir = Path(root) / "data" / "vera"
    vera_data_dir.mkdir(parents=True, exist_ok=True)

    goal_file = Path(root) / "GOAL.md"
    goal_file.write_text("# GOAL\nThe OS exists to fund a penthouse in Edmonton.\n")

    trading_memory = tmp_path / "projects" / "trading" / "MEMORY.md"
    trading_memory.parent.mkdir(parents=True)
    trading_memory.write_text("# Memory\nNo trades yet.\n")

    memory_file = tmp_path / "MEMORY.md"
    memory_file.write_text("# Memory\n")

    captured_prompts = []

    def fake_hermes(prompt):
        captured_prompts.append(prompt)
        return json.dumps([{
            "finding": "test",
            "agents_implicated": ["trading.quant"],
            "recommended_action": "none"
        }])

    with patch("vera_workflows.call_hermes", side_effect=fake_hermes), \
         patch("vera_workflows.MEMORY_PATH", str(memory_file)), \
         patch("vera_workflows.OS_ROOT", str(root)), \
         patch("vera_workflows._get_all_agent_memories", return_value={"trading.quant": str(trading_memory)}):
        vera_state = dict(orch.DEFAULT_VERA_STATE)
        wf.cross_agent_synthesis(make_state(tmp_path), vera_state, root, {})

    assert len(captured_prompts) == 1
    assert "penthouse" in captured_prompts[0]
```

- [x] **Step 2: Run tests to verify they fail**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py::test_load_goal_returns_content_when_file_exists tests/test_vera_workflows.py::test_load_goal_returns_empty_string_when_missing tests/test_vera_workflows.py::test_cross_agent_synthesis_includes_goal_in_prompt -v
```

Expected: 3 FAILs — `AttributeError: module 'vera_workflows' has no attribute '_load_goal'`

- [x] **Step 3: Add `_load_goal()` to vera_workflows.py**

Add immediately after the `_load_soul()` function (around line 62):

```python
def _load_goal() -> str:
    p = Path(OS_ROOT) / "GOAL.md"
    return p.read_text() if p.exists() else ""
```

- [x] **Step 4: Inject goal into `cross_agent_synthesis` prompt**

Find the `cross_agent_synthesis` function. Replace the prompt construction:

```python
    # BEFORE:
    prompt = (
        f"{soul}\n\n---\n\n"
        "TASK: Read the MEMORY.md files from all active agents below. "
        "Identify cross-domain patterns, correlations, or compounding risks that "
        "no single agent can see. Return a JSON array of findings (max 3). "
        "Each finding: {finding, agents_implicated, recommended_action}. "
        "Only include genuinely cross-domain findings — skip single-agent issues.\n\n"
        f"AGENT MEMORIES:\n{memories_block}\n\n"
        "Return ONLY a valid JSON array."
    )
```

```python
    # AFTER:
    goal = _load_goal()
    goal_block = f"NORTH STAR (GOAL.md):\n{goal}\n\n" if goal else ""
    prompt = (
        f"{soul}\n\n---\n\n"
        f"{goal_block}"
        "TASK: Read the MEMORY.md files from all active agents below. "
        "Identify cross-domain patterns, correlations, or compounding risks that "
        "no single agent can see. Anchor findings to the north-star goals above "
        "where relevant — surface anything that accelerates or threatens Tier 1 "
        "($160k–$200k combined income). Return a JSON array of findings (max 3). "
        "Each finding: {finding, agents_implicated, recommended_action}. "
        "Only include genuinely cross-domain findings — skip single-agent issues.\n\n"
        f"AGENT MEMORIES:\n{memories_block}\n\n"
        "Return ONLY a valid JSON array."
    )
```

- [x] **Step 5: Inject goal into `agent_health_report` prompt**

Find the `agent_health_report` function. Replace the prompt construction:

```python
    # BEFORE:
    prompt = (
        f"{soul}\n\n---\n\n"
        "TASK: Produce a monthly health report for the agentic OS. "
        "Assess each agent (healthy / degrading / needs attention). "
        "Identify 2-3 systemic patterns. Recommend 1-3 structural improvements. "
        "Tone: executive summary, 400 words max.\n\n"
        f"AGENT LEARNINGS:\n{learnings_block}\n\n"
        f"VERA MEMORY (orchestration history):\n{vera_memory}\n\n"
        f"RECENT SYNTHESIS REPORTS:\n{synthesis_block}\n\n"
        "Format your response as markdown with these exact headers:\n"
        "## System Status: [Healthy/Needs Attention/Degraded]\n"
        "## Agent Assessments\n## Systemic Patterns\n## Recommendations (Next 30 Days)"
    )
```

```python
    # AFTER:
    goal = _load_goal()
    goal_block = f"NORTH STAR (GOAL.md):\n{goal}\n\n" if goal else ""
    prompt = (
        f"{soul}\n\n---\n\n"
        f"{goal_block}"
        "TASK: Produce a monthly health report for the agentic OS. "
        "Assess each agent (healthy / degrading / needs attention). "
        "Identify 2-3 systemic patterns. Recommend 1-3 structural improvements "
        "that move the system closer to the north-star goals above. "
        "Tone: executive summary, 400 words max.\n\n"
        f"AGENT LEARNINGS:\n{learnings_block}\n\n"
        f"VERA MEMORY (orchestration history):\n{vera_memory}\n\n"
        f"RECENT SYNTHESIS REPORTS:\n{synthesis_block}\n\n"
        "Format your response as markdown with these exact headers:\n"
        "## System Status: [Healthy/Needs Attention/Degraded]\n"
        "## Agent Assessments\n## Systemic Patterns\n## Recommendations (Next 30 Days)"
    )
```

- [x] **Step 6: Run tests to verify they pass**

```bash
cd /opt/data/agentic-os-root/system/scripts
python3 -m pytest tests/test_vera_workflows.py -v
```

Expected: All tests PASS including the 3 new ones.

- [x] **Step 7: Commit**

```bash
git add system/scripts/vera_workflows.py system/scripts/tests/test_vera_workflows.py
git commit -m "feat: inject GOAL.md into Vera synthesis and health report prompts"
```

---

## Task 3: Add `## Contribution to GOAL.md` to all SOUL.md files

**Files:** All 24 SOUL.md files listed in the file map above.

**Interfaces:**
- No code interface — these are human/agent-readable markdown additions
- Convention: the section is appended at the end of each SOUL.md, after the last existing section

**Contribution lines per agent:**

| Agent | Contribution line |
|---|---|
| `system.vera` | Orchestrates all income streams toward Tier 1 ($160k–$200k combined); surfaces cross-domain risks and accelerators weekly |
| `system.health_report` | Monitors OS reliability — a system that doesn't run can't earn |
| `career.jordan` | Tier 1: career income track — $110k–$140k by 2029 via Red Seal → Instrumentation → premium market |
| `career.priya` | Tier 1: career income track — sources the roles Jordan selects from |
| `career.marcus` | Tier 1: career income track — resume and brand positioning for premium wage capture |
| `career.dana` | Tier 1: career income track — credential sequencing that unlocks higher wage tiers |
| `career.sam` | Tier 1: career income track — negotiation and offer evaluation to maximize wage at each step |
| `trading.counsel` | Tier 1: OS income gap — stat arb system compounding paper capital toward live deployment |
| `trading.quant` | Tier 1: OS income gap — signal generation and execution engine for the stat arb system |
| `trading.risk` | Tier 1: OS income gap — protects trading capital; a blown account is a setback to Tier 1 |
| `trading.intel` | Tier 1: OS income gap — sentiment veto reduces news-driven losses in the trading system |
| `trading.scanner` | Tier 1: OS income gap — discovers the pairs the Quant Engine trades |
| `trading.strategies` | Tier 1 and beyond: researches new income mechanisms to diversify beyond equity stat arb |
| `research.victoria` | Tier 1: OS income gap — business strategy for the research synthesis PDF business |
| `research.marcus` | Tier 1: OS income gap — financial modelling and pricing for PDF products |
| `research.sophia` | Tier 1: OS income gap — marketing and distribution for the LinkedIn → Payhip funnel |
| `research.alex` | Tier 1: OS income gap — LinkedIn content that drives traffic to the Payhip storefront |
| `research.james` | Tier 1: OS income gap — content integrity and PDF production quality |
| `research.dana` | Tier 1: OS income gap — pipeline automation keeping the research business running |
| `research.synthesis` | Tier 1: OS income gap — the research synthesis project as a whole |
| `finance.pipeline` | Tier 1 visibility: tracks net worth trajectory and cash flow so Tier 1 progress is measurable |
| `code_audit.cass` | Infrastructure: code quality across all income-generating systems — bugs cost money |
| `storefront.scout` | Tier 1: OS income gap — FBA product discovery toward first Amazon listing |
| `petty_cash.scout` | Tier 1: OS income gap — floor income stack while larger streams build |

- [x] **Step 1: Append contribution section to `system.vera` SOUL.md**

File: `/opt/data/projects/orchestrator/SOUL.md`

Append to end of file:

```markdown

---

## Contribution to GOAL.md

Orchestrates all income streams toward Tier 1 ($160k–$200k combined); surfaces cross-domain risks and accelerators weekly via synthesis so no opportunity or threat goes unnoticed.
```

- [x] **Step 2: Append contribution section to `system.health_report` SOUL.md**

File: `/opt/data/projects/system/health_report/SOUL.md`

Append to end of file:

```markdown

---

## Contribution to GOAL.md

Monitors OS reliability — a system that fails silently can't earn. Nightly health checks protect the uptime of every income-generating agent.
```

- [x] **Step 3: Append contribution sections to all 5 career agent SOUL.md files**

File: `/opt/data/projects/career/strategy/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — career income track: ensures every role pursued, credential earned, and employer engaged advances toward $110k–$140k by 2029. The career path is the largest single contribution to the $160k–$200k combined threshold.
```

File: `/opt/data/projects/career/market/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — career income track: sources and scores the roles Jordan selects from. Role quality upstream determines wage ceiling downstream.
```

File: `/opt/data/projects/career/brand/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — career income track: resume and brand positioning that converts applications to offers at premium wage rates.
```

File: `/opt/data/projects/career/credentials/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — career income track: credential sequencing (Red Seal → Instrumentation → Network+) that unlocks each successive wage tier on the path to $110k–$140k.
```

File: `/opt/data/projects/career/compensation/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — career income track: negotiation strategy and offer evaluation to capture maximum wage at every step. Closing the gap between offered and achievable is direct income.
```

- [x] **Step 4: Append contribution sections to all 6 trading agent SOUL.md files**

File: `/opt/data/projects/trading/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: the stat arb system compounds paper capital toward a live deployment that contributes $20k–$60k/year to the combined threshold.
```

File: `/opt/data/projects/trading/quant/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: signal generation and execution engine. The Quant Engine is the mechanism by which the trading system turns statistical edge into actual income.
```

File: `/opt/data/projects/trading/risk/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: protects trading capital from catastrophic drawdown. A blown paper account delays live deployment; a blown live account is a direct setback to Tier 1.
```

File: `/opt/data/projects/trading/intel/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: sentiment veto reduces news-driven losses. Every loss prevented is capital preserved toward the income target.
```

File: `/opt/data/projects/trading/scanner/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: discovers the pairs the Quant Engine trades. Pair quality upstream determines alpha downstream.
```

File: `/opt/data/projects/trading/strategies/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 and beyond: researches and evaluates new income mechanisms (crypto, forex, options, futures, prediction markets) to diversify the OS income gap beyond equity stat arb and accelerate the path to $160k–$200k combined.
```

- [x] **Step 5: Append contribution sections to all research agent SOUL.md files**

File: `/opt/data/projects/research_synthesis/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: the research synthesis PDF business (AI + Society Series) contributes passive income via the LinkedIn → Payhip funnel. First product live at $27 USD since 2026-06-14.
```

File: `/opt/data/projects/research_synthesis/strategy/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: business strategy for the research synthesis PDF business, ensuring products are positioned and priced to generate meaningful recurring revenue.
```

File: `/opt/data/projects/research_synthesis/finance/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: financial modelling and pricing strategy for PDF products. Correct pricing is the difference between a hobby and an income stream.
```

File: `/opt/data/projects/research_synthesis/marketing/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: marketing and distribution strategy for the LinkedIn → Payhip funnel. Conversion is the gap between 86 store views and first sale.
```

File: `/opt/data/projects/research_synthesis/marketing/social_media/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: LinkedIn content that drives traffic to the Payhip storefront. Impressions and engagement are healthy (172/post); CTA-to-store conversion is the active gap.
```

File: `/opt/data/projects/research_synthesis/product/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: content integrity and PDF production quality. A poor product kills a funnel; a high-quality product earns reviews and repeat buyers.
```

File: `/opt/data/projects/research_synthesis/operations/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: pipeline automation keeping the research synthesis business running without manual intervention. Automation is leverage.
```

- [x] **Step 6: Append contribution sections to remaining SOUL.md files**

File: `/opt/data/projects/accounting_and_forecast/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 visibility: tracks net worth trajectory, cash flow, and debt payoff progress so the distance to the $160k–$200k threshold and the $300k–$500k condo upgrade is always measurable.
```

File: `/opt/data/projects/code_audit/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Infrastructure: code quality across all income-generating systems. Bugs in the trading pipeline, broken ingestion, or silent failures in the storefront all cost money — prevention is contribution.
```

File: `/opt/data/projects/amazon_storefront/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: FBA product discovery and listing pipeline contributing to the $20k–$60k/year gap between career income and the $160k–$200k threshold.
```

File: `/opt/data/projects/petty_cash/SOUL.md`
```markdown

---

## Contribution to GOAL.md

Tier 1 — OS income gap: verified micro-income stack that builds floor income while larger streams (trading, research, FBA) reach meaningful scale. Every dollar counts while the gap closes.
```

- [x] **Step 7: Verify all 24 files have the section**

```bash
grep -rl "Contribution to GOAL" /opt/data/projects/ | wc -l
```

Expected: `24`

- [x] **Step 8: Commit**

```bash
git add /opt/data/projects/
git commit -m "feat: add Contribution to GOAL.md section to all 24 agent SOUL.md files"
```

---

## Task 4: Write the per-project GOAL.md propagation pattern doc

**Files:**
- Create: `docs/superpowers/plans/per-project-goal-propagation-pattern.md`

**Interfaces:**
- No code interface — design reference for future implementation

- [x] **Step 1: Create the pattern document**

Create `/opt/data/agentic-os-root/docs/superpowers/plans/per-project-goal-propagation-pattern.md`:

```markdown
# Per-Project GOAL.md Propagation Pattern

*Design reference — not yet implemented. Implement after OS-level GOAL.md is stable.*

---

## Intent

The OS-level `GOAL.md` defines Colton's north star and the financial milestones
the OS works toward. Per-project `GOAL.md` files narrow that down: what does
*this project specifically* need to achieve to fulfil its contribution to Tier 1?

---

## File Location

Each project that has agents gets a `GOAL.md` at its root, alongside `SOUL.md`:

```
/opt/data/projects/trading/GOAL.md
/opt/data/projects/career/GOAL.md
/opt/data/projects/research_synthesis/GOAL.md
/opt/data/projects/amazon_storefront/GOAL.md
/opt/data/projects/petty_cash/GOAL.md
```

---

## Structure (per project)

```markdown
# GOAL.md — [Project Name]

*Contributes to: [which OS GOAL.md tier and milestone]*

## Target

[One sentence: what this project needs to achieve in measurable terms]
e.g. "Generate $10k–$20k/year net from live stat arb trading by end of 2027."

## Current Gap

[What stands between current state and the target]

## Milestones

1. [First concrete milestone with date]
2. [Second milestone]
3. [Target achieved]

## How This Feeds GOAL.md

[One paragraph: how hitting this project's target moves the needle on
the OS-level financial milestone it contributes to]
```

---

## Propagation Rule

The OS-level GOAL.md is the single source of truth. Per-project GOAL.md files
must not contradict it — they only narrow it. If the OS-level target changes,
per-project files are updated to match.

Vera reads the OS-level GOAL.md in synthesis. Per-project GOAL.md files are
read by the project's own agents as operational targets. Neither replaces the
other.

---

## When to Implement

Implement per-project GOAL.md files when:
1. The OS-level GOAL.md has been stable for at least one Vera synthesis cycle
2. A project's target is concrete enough to express in measurable terms
3. The project has at least one agent actively working toward the target

Priority order: trading → career → research_synthesis → amazon_storefront → petty_cash
```

- [x] **Step 2: Commit**

```bash
git add docs/superpowers/plans/per-project-goal-propagation-pattern.md
git commit -m "docs: add per-project GOAL.md propagation pattern for future implementation"
```

---

## Self-Review

**Spec coverage:**
- ✅ GOAL.md wired into Vera's `cross_agent_synthesis` (Task 2)
- ✅ GOAL.md wired into `agent_health_report` (Task 2)
- ✅ GOAL.md registered in manifest (Task 1)
- ✅ All 24 agent SOUL.md files get contribution section (Task 3)
- ✅ Per-project propagation pattern documented (Task 4)

**Placeholder scan:** No TBDs, no "implement later". Contribution lines are specific per agent.

**Type consistency:** `_load_goal() -> str` defined in Task 2 Step 3, used as `goal = _load_goal()` in Steps 4 and 5 — consistent throughout.

**Test coverage:** `_load_goal()` covered for file-exists and file-missing cases. Prompt injection verified via captured prompt assertion in `test_cross_agent_synthesis_includes_goal_in_prompt`.
