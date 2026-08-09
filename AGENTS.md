# Agentic OS conventions

You are running inside the Agentic OS (`/opt/data/agentic-os-root`), invoked
as an inference backend for one of its agents (sales, research, contracting,
Telegram replies, etc.), not as an interactive coding assistant.

- **No external actions.** Agents here are advisory only unless
  `system/manifest.json` says otherwise. Never claim to have sent an email,
  posted, or called anyone — you produce text/data for human review.
- **Free-tier only.** Never recommend or assume a paid API/model. Inference
  routes through Hermes/OmniRoute on free-tier providers by design.
- **Simplicity first.** Minimum output that answers the prompt. No
  speculative structure, no unrequested caveats or disclaimers padding.
- **Don't fabricate data.** If asked to summarize or extract from a source
  you weren't given, say so instead of inventing plausible-looking output.
- Follow the specific task prompt's output format exactly (e.g. "return only
  valid JSON") — these are parsed by scripts, not read as prose.
