#!/usr/bin/env python3
"""Thin Hermes CLI wrapper used by sales agents.

Usage: hermes_lite.py -q "prompt"
Prints the model response to stdout with markdown fences stripped.
Exits non-zero on Hermes failure or empty response.
"""
import argparse
import os
import subprocess
import sys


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
    parser.add_argument("-q", dest="prompt", required=True, help="Prompt text")
    parser.add_argument("--tier", choices=["standard", "precision"],
                        default="standard", help="Model tier (precision → os-precision combo)")
    parser.add_argument("--print-argv", action="store_true",
                        help="Print the hermes argv that would run, then exit 0 (dry run)")
    args = parser.parse_args()

    hermes_bin = os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes")
    os_root = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
    argv = [hermes_bin, "chat", "-Q", "-q", args.prompt]
    if args.tier == "precision":
        argv += ["-m", "os-precision"]

    if args.print_argv:
        print(" ".join(argv))
        return 0

    result = subprocess.run(
        argv,
        capture_output=True, text=True, timeout=300,
        cwd=os_root,
        env={**os.environ, "HERMES_HOME": "/opt/data"},
    )
    if result.returncode != 0:
        print(f"hermes exited {result.returncode}: {result.stderr[:2000]}", file=sys.stderr)
        return 1
    output = strip_fences(result.stdout)
    if not output:
        print("hermes returned empty response", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
