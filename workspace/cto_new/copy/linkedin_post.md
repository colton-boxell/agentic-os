# LinkedIn Launch Post — Agentic OS Starter Kit

I've spent the last months watching teams wrestle with the same frustrations: per-seat pricing that scales with headcount, vendor lock-in that makes migration painful, and hosted agents that are black boxes you can't audit or customize. Today I'm excited to share something we built internally to break that cycle — the Agentic OS Starter Kit.

The Kit is a complete, self-hosted AI agent operating system that runs on nothing more than cron and the filesystem. There are no external services, no databases to manage, and no hidden dependencies. It ships with a working example agent that can research, draft, and execute file-system tasks right out of the box, a board gateway that logs and approves every agent action for oversight, and a guardrail stack that enforces safety, budget limits, and policy automatically.

We smoke-tested the kit this week: Vera (our internal orchestrator) booted the system, routed a message through the example agent, and handled a missing API key gracefully — zero dependencies, zero external calls, all logic contained locally. The entire stack is MIT licensed, meaning you own the code completely, can modify it, and even resell derivative works without paying royalties.

To lower the barrier to entry, we've bundled free-tier OpenRouter model access so you can run agents at $0 inference cost from day one, with a clear path to bring your own models when you're ready.

If you're a CTO or senior engineer tired of renting your AI infrastructure, this is built for you.

[Link to kit on cto.new]

#AIAgents #SelfHosted #OpenSource #MIT #AgentOS #CTO #EngineeringLeadership
