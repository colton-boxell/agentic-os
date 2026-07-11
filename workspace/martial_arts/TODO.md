# GOAL
Synthesize a BJJ/MMA technique wiki as authoritative source material, then use it to auto-generate a "BJJ for MMA" online course. Automation loop is "done" when the wiki is complete/structured enough to drive generation and a pipeline turns it into course modules under `Online Courses/` without manual lesson authoring. Current stage: source-material (wiki coverage is near-term goal; automation pipeline is eventual goal).

## Autonomy checklist
- [✓] project.yaml exists
- [✓] GOALS.md exists
- [✗] TODO.md exists (this file — creating now)
- [✗] Agent registered in Agentic OS (agents: {})
- [✗] Pipeline script exists and is executable
- [✗] Agent registered in Agentic OS (schedule present or intentionally null)
- [✗] Pipeline runs end-to-end on schedule (or manually) with clean logs
- [✗] Output produced under `Online Courses/` without manual lesson authoring

## Next actions (ordered path to end-to-end autonomy)
1. Create this TODO.md and commit project structure
2. Register a `martial_arts` agent in Agentic OS (project: `martial_arts`)
3. Scaffold the technique wiki structure (directory layout, schema, indexing)
4. Populate the wiki with authoritative BJJ/MMA technique entries (source-material stage)
3. Design the wiki→course pipeline: schema → module generator → lesson renderer → `Online Courses/` output
4. Implement pipeline as an executable script + Agentic OS agent registration
5. Register agent with schedule (cron or manual trigger) in Agentic OS
6. Run pipeline end-to-end once; verify clean logs and `Online Courses/` output
7. Mark autonomy checklist items ✓ as each lands

## Blockers
- No agent registered in Agentic OS (agents: {})
- No pipeline script or agent registration exists yet
- Wiki source material not yet created (current phase)
