# GOAL
Find legitimate, accessible ways to earn small amounts of money online (surveys, microtasks, cashback, passive browser income, testing platforms, freelance micro-gigs), verify their legitimacy and current payout terms, and maintain a ranked opportunity register — find and evaluate, never sign up or transact.

## AUTONOMY CHECKLIST
- [✓] project.yaml exists
- [✓] GOALS.md present
- [✓] Agent `petty_cash.scout` registered (soul_present: true, memory_present: true)
- [✓] Scout script executable at `/opt/data/agentic-os-root/workspace/scripts/ui_watcher.sh`
- [✓] Scout scheduled (scheduled: true)
- [✗] Output directory configured (output_dir: null)
- [✗] Fresh output produced on cadence (output_fresh: false)
- [✗] Clean recent logs (log_recent_success: false)
- [✗] End-to-end pipeline verified (requires all above)

## NEXT ACTIONS
1. Define `output_dir` in agent config / project.yaml for ranked opportunity register artifacts
2. Implement scraper/verification logic in `ui_watcher.sh` (or delegated script) to fetch current rates, payout terms, legitimacy signals
3. Add output generation: write ranked register (JSON/MD/CSV) to `output_dir`) on each run
4. Verify script runs cleanly on schedule — check logs, fix errors until `log_recent_success: true`
5. Confirm fresh register appears each cadence (`output_fresh: true`)

## BLOCKERS
- No output directory configured — register has nowhere to land
- Scout script (`ui_watcher.sh`) appears to be a UI watcher, not a web scraper for survey/microtask platforms — may need replacement or wrapper
- No verification of legitimacy/payout scraping logic implemented yet
- Logs show no recent success — schedule may run but produce no usable output
