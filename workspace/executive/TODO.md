# GOAL

Provide financial governance and growth leadership across all Agentic OS cash streams. The CFO keeps the revenue ledger current, enforces treasury caps, and signs every cost/benefit ruling before Board review. The CMO diagnoses and closes the conversion gap (86 store views / 0 sales is the founding problem statement) and owns distribution strategy for all active products.

Done when:
- CFO: Revenue ledger exists and is updated each time a new income row or spend event occurs; treasury cap policy is documented; at least one cost/benefit ruling has been produced for a real operational decision and logged.
- CMO: Funnel diagnosis report exists identifying the specific drop-off between views and purchase; at least one A/B copy or CTA hypothesis documented and Board-ready.
- Both: All agents registered in manifest; `gen_org.py` shows executive division with finance.cfo and growth.cmo reporting to board; every output advisory and Board-gated.

---

# AUTONOMY CHECKLIST

| Item | Status | Fact |
|------|--------|------|
| Project YAML exists | ✓ | project_yaml: true |
| GOALS.md present | ✓ | goals_present: true |
| TODO.md present | ✗ | todo_present: false |
| finance.cfo script exists | ✗ | script_path: null |
| finance.cfo script executable | ✗ | script_executable: false |
| finance.cfo scheduled | ✗ | scheduled: false |
| finance.cfo output dir configured | ✗ | output_dir: null |
| finance.cfo output fresh on cadence | ✗ | output_fresh: false |
| finance.cfo recent log success | ✗ | log_recent_success: false |
| finance.cfo soul present | ✓ | soul_present: true |
| finance.cfo memory present | ✗ | memory_present: false |
| growth.cmo script exists | ✗ | script_path: null |
| growth.cmo script executable | ✗ | script_executable: false |
| growth.cmo scheduled | ✗ | scheduled: false |
| growth.cmo output dir configured | ✗ | output_dir: null |
| growth.cmo output fresh on cadence | ✗ | output_fresh: false |
| growth.cmo recent log success | ✗ | log_recent_success: false |
| growth.cmo soul present | ✓ | soul_present: true |
| growth.cmo memory present | ✗ | memory_present: false |
| gen_org.py shows executive division | ? | not verified in facts |
| Agents registered in manifest | ? | not verified in facts |

---

# NEXT ACTIONS

1. **Create executable scripts for both agents**
   - Write `finance/cfo.py` with revenue-ledger append, treasury-cap check, cost/benefit memo emitter
   - Write `growth/cmo.py` with funnel ingestion (Payhip/Chinook CSV/API), drop-off analysis, A/B hypothesis generator
   - Make both scripts executable (`chmod +x`)

2. **Register agents in manifest**
   - Add `finance.cfo` and `growth.cmo` to agent manifest with correct `script_path`, `schedule`, `output_dir`
   - Verify `gen_org.py` renders executive division reporting to board

3. **Define output directories and schedules**
   - CFO: daily ledger append, weekly treasury review, on-demand cost/benefit
   - CMO: weekly funnel report, per-campaign A/B hypothesis

4. **Produce first deliverables (Board-gated)**
   - CFO: Initialize revenue ledger with existing income rows; write treasury cap policy; produce one cost/benefit ruling (e.g., Ren paid-model)
   - CMO: Ingest current Payhip/Chinook data; publish funnel diagnosis identifying view→purchase drop-off; draft one A/B CTA hypothesis

5. **Add memory files for each agent**
   - Create `memory/finance.cfo.md` and `memory/growth.cmo.md` with operational context

6. **Verify end-to-end autonomy**
   - Run both scripts manually; confirm outputs land in configured dirs
   - Check logs for clean execution
   - Confirm `gen_org.py` output matches manifest

---

# BLOCKERS

- No executable scripts exist for either agent (script_path: null for both)
- No schedules defined (scheduled: false for both)
- No output directories configured (output_dir: null for both)
- No memory files present (memory_present: false for both)
- `gen_org.py` executive division and manifest registration unverified — may need manifest edits
- All outputs require Board review before external publish (governance gate, not technical blocker)
