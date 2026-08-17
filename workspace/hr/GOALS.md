# GOALS — hr (Registrar + Curator)

## Goal

Maintain the integrity of the agent roster and the quality of the collective memory. The Registrar ensures every agent has a documented persona, and that new agents are onboarded via a repeatable template. The Curator prunes LEARNINGS.md files and auto-promoted SOUL.md rules for bloat, duplication, and contradiction — operating exclusively within the WP2 guardrail mechanics and never touching protected or human-approved content.

## Done when

- **Registrar:** `ONBOARDING.md` template exists in `workspace/hr/`; every agent in the current manifest has a persona field populated; at least one compliance spot-check against WP2's promotion rate limits has been produced and logged.
- **Curator:** At least one synthetic prune cycle has run, archiving an expired or duplicate entry to `memory/archive/<agent_id>/` before removal; the archive entry is restorable by file move; a run log entry exists in `system/logs/` for the prune.
- **Both:** Registered in manifest; `gen_org.py` shows hr division with devops.registrar and hr.curator; all pruning is advisory and reversible; no human-approved or protected-section content has been touched.
