# TODO — cuisine

## Goal
Maintain a clean recipe and ingredient source library, organized one directory per culinary tradition with a current cross-cuisine `index.md`, that `grocery_planning` can query as ground truth so meal plans are built only from real recipes.

## Autonomy checklist
- [✗] Project YAML exists — **true** (project.yaml present)
- [✗] Goals documented — **true** (GOALS.md present)
- [✗] TODO.md exists — **false** (this file)
- [✓] At least one agent registered — **false** (0 agents registered)
- [✓] Agent registered for this project — **false** (0 agents in project)
- [✓] Agent has required tools — **n/a** (no agent registered)
- [✓] Cron schedule present (or intentionally null) — **true** (goal states no cron automation intended)
- [✓] Script/executor exists and is executable — **n/a** (no automation loop intended)
- [✓] Output directory exists and is writable — **unknown** (no data files listed in facts)
- [✓] Last run produced output — **n/a** (no automation loop)
- [✓] Last run logs clean — **n/a** (no automation loop)

## Next actions (ordered path to end-to-end autonomy)
1. Create TODO.md (this file)
2. Register a `cuisine` agent in the Agentic OS with access to the `cuisine` data domain and file tools
3. Scaffold the culinary tradition directory structure (one directory per tradition)
4. Create `index.md` at the corpus root with cross-cuisine index structure
5. Populate initial recipe files per tradition (well-formed, discoverable format)
6. Build/verify `index.md` reflects every recipe file (automated indexer script or agent task)
7. Register `cuisine` as a data source for `grocery_planning` agent (MCP resource or agent tool)
8. Validate end-to-end: `grocery_planning` can resolve a planned meal to a real recipe in this corpus with zero invented dishes
9. Lock TODO.md with `<<<HUMAN_LOCKED_BLOCK_1>>>` once corpus coverage and index freshness are verified

## Blockers
- No agent registered for `cuisine` project (0 agents in project per facts)
- No recipe corpus or directory structure exists yet (no data files listed in facts)
- `grocery_planning` integration point not yet established (no MCP resource or agent tool registered)
- No indexer script or agent task to keep `index.md` in sync with recipe files
