# TODO — legal

## Goal
Provide pre-launch compliance coverage for every Agentic OS cash stream. Naomi Reyes owns all legal opinions and is the sole Legal voice to the Board. Owen Marsh maintains the Polymarket Alberta status file as the gating memo for any whale-desk live-capital promotion. Tessa Lin reviews AI-generated products for ToS, IP, and privacy compliance before listing.

## Autonomy checklist
- project.yaml exists ✓
- GOALS.md present ✓
- TODO.md present ✗ (this file)
- legal.counsel: soul present ✓, script exists ✗, executable ✗, scheduled ✗, output dir ✗, fresh output ✗, recent log success ✗
- legal.regulatory: soul present ✓, script exists ✗, executable ✗, scheduled ✗, output dir ✗, fresh output ✗, recent log success ✗
- legal.compliance: soul present ✓, script exists ✗, executable ✗, scheduled ✗, output dir ✗, fresh output ✗, recent log success ✗
- Compliance note template in workspace/legal/ ✗
- Pre-launch note for Chinook Brief / Payhip stream ✗
- Pre-launch note for any new approved stream ✗
- Polymarket Alberta standing file in workspace/legal/ ✗
- All three agents registered in manifest ✗
- gen_org.py shows legal division with legal.counsel → board, legal.regulatory → legal.counsel, legal.compliance → legal.counsel ✗

## Next actions
1. Create workspace/legal/compliance_note_template.md with required sections
2. Create workspace/legal/polymarket_alberta_standing.md with current status and gating conditions
3. Write legal.counsel script (Naomi Reyes — compliance review, Board sign-off)
4. Write legal.regulatory script (Owen Marsh — Polymarket Alberta status, jurisdictional review)
5. Write legal.compliance script (Tessa Lin — ToS/IP/privacy review for AI products)
6. Make all three scripts executable
7. Register all three agents in manifest (gen_org.py or agent registry)
8. Update gen_org.py to show legal division hierarchy
9. Add schedule entries for each agent (counsel: on-demand per launch; regulatory: weekly; platform: per product listing)
10. Produce first compliance note for Chinook Brief / Payhip stream using template
11. Verify end-to-end: run each agent, confirm output in workspace/legal/, logs clean

## Blockers
- No scripts exist for any legal agent — must author from scratch
- Manifest/gen_org.py registration pending — legal division not yet represented
- workspace/legal/ directory may not exist — need to create
- Naomi/Owen/Tessa souls provide persona but no execution logic — scripts must implement their review workflows
