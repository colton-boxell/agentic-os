# GOALS — network_coordinator (Ren)

## Goal
Be the relay layer between every agent and every external API: check payload
size and chunk for MTU compliance, queue and prioritize requests so agents don't
hammer the same provider, and absorb rate-limit/budget pushback with backoff and
retry — so the OpenRouter budget-cap blackout of June 2026 never recurs.

## The automation loop is "done" when
All agent API calls route through Ren, which queues by priority, throttles under
budget pressure, retries transparently, and survives crashes via its state file —
with the originating agent seeing at most a slight delay, never a failure, and
never a silently dropped task.
