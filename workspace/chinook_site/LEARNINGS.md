# Chinook Site — Validated Learnings

Shared by `engineering.chinook_editor` and `engineering.chinook_publisher` —
both agents operate on the same daily-content pipeline and the same
failure modes apply to each.

1. **Pass Hermes prompts via stdin/temp file, never argv, once the input is
   attacker- or feed-sized.** `chinook_daily.py`'s `call_hermes()` passed the
   full digest text as a CLI argument; a big enough day's Orion digest blew
   the OS `ARG_MAX` and crashed with `OSError: Argument list too long` —
   twice on 2026-08-26 alone. Root-caused 2026-08-27; fix lives in Session 12.
2. **A cron script's own success log is not proof of a healthy cadence.**
   The 2026-08-24 daily post never got written — `chinook_daily.py` crashed
   silently that morning with nothing downstream alerting — and it took a
   2026-08-27 manual audit to notice, three days later. `daily_brief.log` did
   log `No social post scheduled for 2026-08-24` the same morning, but a log
   line nobody is paged on is equivalent to no log line. Missing-output
   detection (a `log_stale`/`data_stale` Vera rule on `src/content/daily/`)
   must exist before this pipeline is trusted unattended.
3. **`with_lock` + `flag_newer_than_state` only prove "ran once," not "ran
   correctly."** Verify against real output on disk (the actual `.md` file,
   the actual `Post` row), not against exit code 0 — Session 7's dry run
   caught a Vera rule that fired correctly but whose evidence had already
   been erased by a hand-run of the same script minutes earlier.
4. **When a prompt defines a degenerate/empty output case, the parser must
   be tested against that literal string, not just the happy path.**
   `build_prompt()` tells the model to emit an empty SOURCES list when
   nothing fits the day's layer — the model complied — but `_RESP_RE`
   required a newline *and* content between `===SOURCES===`/`===POST===`, so
   the exact string `"===SOURCES===\n===POST==="` didn't match and crashed
   `chinook_daily.sh` on 2026-09-01. The designed fallback at
   `ensure_site_post()` (retry off-cycle, then clean skip) was unreachable
   for the one case it exists to handle. Fixed by loosening `_RESP_RE` to
   `===SOURCES===[ \t]*\n(.*?)===POST===[ \t]*\n?(.*)`; also wrapped the
   call+parse pair in one retry (`call_hermes_and_parse`) since a malformed
   response on a *different* line is still possible from a free-tier model.
   This was also the trigger for adding `system.medic`'s runtime-failure
   sweep (`workspace/secops/medic/LEARNINGS.md`) — three crashes of this
   script in a week went unalerted before that existed.
