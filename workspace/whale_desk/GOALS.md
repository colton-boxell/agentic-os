# Whale Desk — Goals

**Project:** whale_desk
**Division:** quant
**Charter:** Paper-only Polymarket prediction-market desk. Build a verifiable track record before any live-capital discussion.

---

## Mission

Determine whether copying top Polymarket traders generates positive ROI after realistic slippage, with sufficient resolved trades to be statistically meaningful. The desk operates on paper capital only until the Board decides otherwise.

---

## Paper-Only Charter

The whale desk is paper-only. This is not a temporary constraint — it is the charter. Every trade is a data point in a track record that will either justify a live-capital request or demonstrate that the strategy does not survive realistic conditions.

**Why paper first:**
- Leaderboard filters have survivorship bias; the paper phase measures whether edge survives both filter assumptions and copy-entry slippage
- Unanimous five-persona deliberation takes time to calibrate; paper stakes make honest deliberation more likely than live stakes
- Legal compliance (Alberta Polymarket status) must be confirmed before any live discussion

---

## Promotion Criteria (frozen, spec §3.3)

These thresholds are frozen. They cannot be changed by any agent or any automated process — only the Board can amend them.

| Criterion | Status |
|---|---|
| ≥25 resolved paper trades in paper_ledger.csv | Not started |
| Positive ROI after simulated slippage (all resolved trades) | Not started |
| legal.regulatory (Owen Marsh) Alberta compliance note filed | Not started |
| Explicit written Board approval via bus gateway | Not started |
| Board-set dedicated bankroll cap defined in writing | Not started |

Until all five are met: **paper only, no exceptions**.

---

## Done When

**Phase 1 — Infrastructure ready** when:
- [ ] `scripts/scrape_leaderboard.sh` stub in place (Ren integration post-swarm)
- [ ] `scripts/filter_whales.py` running and passing fixture tests
- [ ] `data/whale_desk/paper_ledger.csv` created with header row
- [ ] All five stakeholder personas registered in manifest

**Phase 2 — Paper track record** when:
- [ ] ≥25 resolved paper trades logged in paper_ledger.csv
- [ ] Positive ROI after simulated slippage confirmed
- [ ] Owen Marsh Alberta compliance note filed with legal.counsel

**Phase 3 — Live-capital decision** (Board-gated):
- [ ] Board receives and approves a promotion request via bus gateway
- [ ] Board defines bankroll cap in writing
- [ ] Phase 3 does not begin until the Board issues explicit written approval

---

## What Success Looks Like

A paper ledger with ≥25 resolved trades, a positive ROI after simulated slippage, and a Legal compliance note — delivered to the Board as evidence for a live-capital decision. If the paper track record is negative, the desk closes without live capital ever being discussed.
