# GOALS — example_agent

## Goal

Serve as a working demonstration of the Agentic OS agent pattern.

## Done when

- Agent is registered in `system/manifest.json` via `sync_workspace.py`
- `python3 system/scripts/orchestrator.py` runs cleanly and logs a `vera end` entry
- A bus message sent to `example.agent` is routed by Vera and a reply memo appears in `system/bus/system.vera/inbox/`
- `gen_org.py` generates an `ORG.md` showing example.agent in its division
