# Saturday Grocery-List Delivery — Design

**Date:** 2026-07-20
**Chore:** #2 of 5 (session chores)
**Status:** Design — approved verbally, spec for review

## Problem

Colton wants the week's grocery plan pushed to Telegram every Saturday morning so
he can schedule an online order or prep for a shopping trip. The plan already
exists — `workspace/grocery_planning/scripts/generate_plan.py` writes a weekly
`weekly/week_YYYY_WNN.md` (meal plan + schedule + categorized shopping list +
budget) — but nothing delivers it. There is no grocery cron today.

## Decision (from brainstorming)

- **Payload:** the **full** weekly markdown (meal plan + schedule + full shopping
  list + budget), split across multiple Telegram messages (the file is ~5.5KB and
  Telegram's per-message limit is 4096 chars).
- **Timing:** **Saturday 10:00** system time (America/Edmonton).
- **Freshness:** if the current ISO-week file is missing, **generate it first**
  (`generate_plan.py`), then send; if it still can't be produced, send a short
  "plan not ready" note and log ERROR.
- Delivery reuses `system/scripts/send_telegram.sh` (sources `common.sh`, retries,
  targets Colton's chat). Sending is independent of the Telegram daemon — only
  *receiving* has the single-consumer constraint — so there is no conflict.

## Components

### `workspace/grocery_planning/scripts/send_weekly.py` (new)
Single responsibility: resolve → (generate if missing) → chunk → send.

- **Week resolution** (must match the generator exactly):
  `year, week_num, _ = datetime.today().isocalendar()`,
  `week_label = f"{year}-W{week_num:02d}"`,
  `path = WEEKLY_DIR / f"week_{week_label.replace('-', '_')}.md"`
  where `WEEKLY_DIR = <grocery_planning>/weekly`.
- **Generate if missing:** if `path` doesn't exist, run
  `python generate_plan.py` (cwd = scripts dir; it defaults to the current week)
  via `subprocess`, then re-check. If still missing → send the "plan not ready"
  note, log ERROR, exit non-zero.
- **Chunking** — pure function `split_markdown(text, max_len=3900) -> list[str]`:
  split on top-level `## ` section boundaries; greedily pack whole sections into a
  chunk until the next section would exceed `max_len`; if a *single* section
  exceeds `max_len`, hard-split it on line boundaries. Never emit a chunk longer
  than `max_len`. (3900 leaves headroom under the 4096 hard limit for the per-part
  header.) The document title block before the first `## ` travels with the first
  chunk.
- **Send:** for each chunk `i` of `n`, prefix `🛒 Weekly Groceries (i/n)\n\n` and
  send via `bash system/scripts/send_telegram.sh "<chunk>"`, in order, small delay
  between sends. If any send fails, log ERROR and continue with the rest (partial
  delivery beats none), exit non-zero at the end.
- **`--dry-run`:** print the chunks (with part headers) to stdout instead of
  sending; also print the resolved week path and whether a generate would run.
- **Logging:** `system/logs/grocery_weekly.log`, structured
  `[ts] [LEVEL] [grocery_weekly] msg`.

### Cron
`0 10 * * 6 <python> <send_weekly.py> >> system/logs/grocery_weekly.log 2>&1`
(Saturday 10:00 America/Edmonton). Interpreter: the one `generate_plan.py` runs
under (`/opt/hermes/venv/bin/python` if present, else `python3`) — grocery
scripts import `yaml`, so use the venv that has it.

## Data flow

```
cron (Sat 10:00) → send_weekly.py
  → resolve week_YYYY_WNN.md  (generate_plan.py if missing)
  → split_markdown(full text) → [chunk 1..n]
  → for each: send_telegram.sh "🛒 (i/n)\n\n<chunk>" → Colton's phone
```

## Error handling

- File missing AND generate fails → one "⚠️ This week's grocery plan isn't ready"
  message, log ERROR, exit 1.
- `generate_plan.py` non-zero → log its stderr, fall through to the missing-file
  path.
- A chunk send fails → log ERROR, keep sending remaining chunks, exit 1 so the
  failure is visible in logs/exit status.

## Testing / "done when"

- Unit: `split_markdown` — every chunk ≤ `max_len`; section boundaries preserved;
  concatenating chunk bodies (minus injected part headers) reproduces the source
  order; an oversized single section is line-split and still ≤ `max_len`.
- Unit: week-path resolution yields `week_<year>_W<NN>.md` for a known date.
- `--dry-run` on the current week prints N chunks, each ≤ limit, no send.
- Verify the generate-if-missing path with a `generate_plan.py --dry-run` (confirms
  the generator runs clean in this env).
- Manual: one real run → the full plan arrives on the phone as ordered parts.
- Cron line present: `crontab -l | grep send_weekly` shows the Saturday entry.

## Out of scope

- Changing what `generate_plan.py` produces (meal selection, budget, formatting).
- Interactive grocery commands over Telegram (the daemon could add these later).
- Retry/scheduling beyond the single Saturday cron + send_telegram's own retry.
