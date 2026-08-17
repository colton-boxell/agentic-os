# TODO.md — hr (Registrar + Curator)

## Goal

Maintain the integrity of the agent roster and the quality of the collective memory. The Registrar ensures every agent has a documented persona, and that new agents are onboarded via a repeatable template. The Curator prunes LEARNINGS.md files and auto-promoted SOUL.md rules for bloat, duplication, and contradiction — operating exclusively within the WP2 guardrail mechanics and never touching protected or human-approved content.

## Autonomy Checklist

- [✗] Project YAML exists (`project_yaml: true`)
- [✓] GOALS.md present (`goals_present: true`)
- [✗] TODO.md present (`todo_present: false`)
- [✗] devops.registrar script exists (`script_path: null`)
- [✗] devops.registrar script executable (`script_executable: false`)
- [✗] devops.registrar scheduled (`scheduled: false`)
- [✗] hr.devops.registrar output dir configured (`output_dir: null`)
- [✗] devops.registrar fresh output produced (`output_fresh: false`)
- [✗] devops.registrar recent log success (`log_recent_success: false`)
- [✓] devops.registrar SOUL.md present (`soul_present: true`)
- [✗] devops.registrar memory present (`memory_present: false`)
- [✗] hr.curator script exists (`script_path: null`)
- [✗] hr.curator script executable (`script_executable: false`)
- [✗] hr.curator scheduled (`scheduled: false`)
- [✗] hr.curator output dir configured (`output_dir: null`)
- [✗] hr.curator fresh output produced (`output_fresh: false`)
- [✗] hr.curator recent log success (`log_recent_success: false`)
- [✓] hr.curator SOUL.md present (`soul_present: true`)
- [✗] hr.curator memory present (`memory_present: false`)

## Next Actions

1. Create `workspace/hr/ONBOARDING.md` template per Registrar goal
2. Write `hr/registrar.py` script implementing persona validation & onboarding flow
3. Write `hr/curator.py` script implementing LEARNINGS/SOUL prune cycle with archive & log
4. Make both scripts executable (`chmod +x`)
5. Add `output_dir` config for each agent (e.g., `workspace/hr/output/`)
6. Register both agents in manifest under `hr` division via `gen_org.py`
7. Schedule Registrar (daily spot-check) and Curator (weekly prune) in cron/systemd
8. Run both scripts once to produce first outputs & logs
9. Verify `gen_org.py` shows `hr` division with `devops.registrar` and `hr.curator`
10. Confirm archive/restore mechanic works for Curator prunes
11. Confirm no human-approved or protected content touched in prune

## Blockers

- No executable scripts for either agent
- No scheduling configured
- No output directories defined
- No memory/LEARNINGS files initialized for either agent
- Manifest registration pending script creation
