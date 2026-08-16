# GOALS — network_coordinator (Ren)

## Goal
Be the relay layer between every agent and the external network for everything
that isn't inference (Hermes/OmniRoute owns inference): web search and scrape
via Firecrawl with a local Crawl4AI fallback, queued and rate-limited the way
inference used to be; and the enforcement point for SecOps-approved external
actions — re-verifying the payload hash and consuming the one-time verdict
token before any real HTTP call leaves the OS.

## The automation loop is "done" when
All agent web-fetch requests and all SecOps-approved external actions route
through Ren, which queues by priority, throttles under provider pushback,
retries transparently, denies-with-reason on a tampered payload or spent
token, and survives crashes via its state file — with the originating agent
seeing at most a slight delay, never a silent failure or a silently dropped
task.
