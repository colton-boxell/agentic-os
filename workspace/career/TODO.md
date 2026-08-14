# Career Advisory Board — Active TODO

*Updated: 2026-06-14*

---

## Goal

Operate as a precision career-targeting system (a sniper rifle, not a shotgun): get Colton from 3rd-period electrical apprentice to $110k–$140k+ by 2029 via stacked credentials (Red Seal Jan 2027 → Instrumentation Technician → Network+/Security+), premium positioning, and deliberate, researched applications.

**Automation loop done when:** daily market-intelligence → strategist-selection → tailored-application chain runs end-to-end (Priya finds/scores roles, Jordan selects top targets, Marcus/Dana/Sam produce ATS-ready resume, credential, and compensation guidance) with human only approving sends — and credential milestones tracked against Red Seal date automatically.

---

## Autonomy Checklist

| Agent | Script exists | Executable | Scheduled | Output dir set | Fresh output | Clean logs | Soul present | Memory present | Status |
|-------|--------------|------------|-----------|----------------|--------------|------------|--------------|----------------|--------|
| career.jordan | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| career.priya | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| career.marcus | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| career.dana | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| career.sam | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |

**Legend:** ✓ = fact true, ✗ = fact false/missing per autonomy audit.

---

<<<HUMAN_LOCKED_BLOCK_1>>>

---

## Active Applications

| Role | Company | Date | Status | Notes |
|---|---|---|---|---|
| SCADA Technician (FIFO) | Crimson Group | 2026-06-15 | Applied | Cover letter + tailored resume submitted via Indeed. LinkedIn connection note sent. Resume: `resume/resume_scada_crimsongroup_20260615.pdf` |

---

<<<HUMAN_LOCKED_BLOCK_2>>>

---

## Immediate (This Week — Post-NAIT)

- [x] Confirm remaining 4th-year hours required with Alberta AIT
- [x] Inquire about electrical-to-instrumentation hour transfer at AIT
- [ ] Download CompTIA Network+ objectives and begin Domain 1.0
- [x] Update LinkedIn headline: *"3rd Period Electrician Apprentice | Red Seal Jan 2027 | Solar PV + 23 kV | Studying Network+"*
- [ ] Confirm contact info and substitute placeholder in all resume files before submission

---

## Near-Term (Q3 2026)

- [ ] Book Network+ exam (target: Q3 2026, ~$350 CAD)
- [ ] Run active job search session on Indeed + Alberta Job Bank; update `market/MEMORY.md`
- [ ] Identify 3–5 employers for direct outreach using Sniper Sequence
- [ ] Evaluate Edmonton relocation feasibility (Jordan + Sam analysis)
- [ ] Research ISA CCST Level 1 self-study materials

---

## Ongoing

- [ ] Log all apprenticeship hours weekly (flag any involving control circuits, VFDs, troubleshooting — instrumentation-eligible)
- [ ] Update `market/MEMORY.md` after each job search session
- [ ] Review agent `LEARNINGS.md` files at monthly check-ins

---

## Next Actions (Ordered Path to End-to-End Autonomy)

1. **Create missing agent scripts** — write executable scripts for `career.marcus`, `career.dana`, `career.sam` at `/opt/data/agentic-os-root/workspace/scripts/` with proper shebangs and execute bits
2. **Register output directories** — configure `output_dir` for all 5 agents in their registrations (currently all `null`)
3. **Wire scheduler** — ensure cron/systemd timers fire for marcus, dana, sam (currently `scheduled: false`)
4. **Verify log hygiene** — run each agent once, confirm clean logs (`log_recent_success: true`)
5. **Wire end-to-end pipeline** — connect Priya output → Jordan selection → Marcus/Dana/Sam generation → human approval gate
6. **Wire credential tracker** — automate Red Seal Jan 2027 milestone tracking against apprenticeship hours log
7. **Verify fresh output on schedule** — confirm `output_fresh: true` on next scheduled run for all agents

---

## Blockers

- **3/5 agents missing executable scripts** (marcus, dana, sam) — blocks pipeline completion
- **0/5 agents have output_dir configured** — no persistent artifact store for pipeline artifacts
- **0/5 agents show fresh output** — no verified successful scheduled run yet
- **0/5 agents show clean recent logs** — no verified log hygiene
- **Pipeline not wired** — Priya → Jordan → Marcus/Dana/Sam → human approval chain not connected
- **Credential tracker not automated** — Red Seal Jan 2027 milestone not linked to hours log
