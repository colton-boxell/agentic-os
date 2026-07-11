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
    args = parser.parse_args()

    hermes_bin = os.environ.get("HERMES_BIN", "/opt/hermes/.venv/bin/hermes")
    result = subprocess.run(
        [hermes_bin, "chat", "-Q", "-q", args.prompt],
        capture_output=True, text=True, timeout=300,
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
