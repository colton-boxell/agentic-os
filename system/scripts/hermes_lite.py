#!/usr/bin/env python3
"""Thin Hermes CLI wrapper used by sales agents.

Usage: hermes_lite.py -q "prompt"
       hermes_lite.py --stdin < prompt.txt   (for prompts too large for argv)
       hermes_lite.py --stdin --model openrouter/google/gemini-2.5-flash < prompt.txt
Prints the model response to stdout with markdown fences stripped.
Exits non-zero on Hermes failure or empty response.
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from proc_isolation import ProcTimeout, run_isolated


def strip_fences(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        if lines[-1].strip() == "```":
            lines = lines[1:-1]
        else:
            lines = lines[1:]
        raw = "\n".join(lines).strip()
    return raw


def main() -> int:
    parser = argparse.ArgumentParser(description="Hermes CLI wrapper")
    parser.add_argument("-q", dest="prompt", help="Prompt text")
    parser.add_argument("--stdin", action="store_true",
                        help="Read the prompt from stdin instead of -q — avoids the OS "
                             "argv-length limit (os.posix_spawn's 'Argument list too long') "
                             "that a large prompt passed as a CLI arg can hit")
    parser.add_argument("--tier", choices=["standard", "precision"],
                        default="standard", help="Model tier (precision → os-precision combo)")
    parser.add_argument("--model", help="Explicit -m MODEL string to pass to hermes "
                        "(e.g. openrouter/google/gemini-2.5-flash) — overrides --tier")
    parser.add_argument("--print-argv", action="store_true",
                        help="Print the hermes argv that would run, then exit 0 (dry run)")
    args = parser.parse_args()
    if args.stdin:
        args.prompt = sys.stdin.read()
    elif not args.prompt:
        parser.error("either -q PROMPT or --stdin is required")

    hermes_bin = os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes")
    os_root = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
    # Dedicated HERMES_HOME for one-shot CLI replies: same model/provider
    # routing (OmniRoute) and credentials (.env symlinked from /opt/data) as
    # the main HERMES_HOME=/opt/data config, but WITHOUT its mcp_servers
    # (playwright, firecrawl). Those spin up a headless Chromium + npx
    # installs on every single invocation since each call is a fresh
    # session with no MCP connection reuse — that was hanging every call
    # here past the 300s timeout. See hermes_lite_home/config.yaml.
    hermes_home = os.environ.get(
        "HERMES_LITE_HOME", str(Path(os_root) / "system" / "hermes_lite_home")
    )
    argv = [hermes_bin, "chat", "-Q", "-q", args.prompt]
    if args.model:
        argv += ["-m", args.model]
    elif args.tier == "precision":
        argv += ["-m", "os-precision"]

    if args.print_argv:
        print(" ".join(argv))
        return 0

    try:
        returncode, stdout, stderr = run_isolated(
            argv, timeout=300, cwd=os_root,
            env={**os.environ, "HERMES_HOME": hermes_home},
        )
    except ProcTimeout as e:
        # run_isolated has already killed hermes chat's entire process
        # group (including any tool-call subprocess it started) — nothing
        # is left running. See proc_isolation.py.
        print(f"hermes call {e}", file=sys.stderr)
        return 1
    if returncode != 0:
        print(f"hermes exited {returncode}: {stderr[:2000]}", file=sys.stderr)
        return 1
    output = strip_fences(stdout)
    if not output:
        print("hermes returned empty response", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
