#!/usr/bin/env python3
"""
hermes_lite.py — Minimal OpenRouter inference wrapper for the Agentic OS Starter Kit.

Replaces the proprietary Hermes binary. Reads OPENROUTER_API_KEY from env.
Default model: nvidia/nemotron-3.5-content-safety:free (free tier, no quota spend).
Override with OPENROUTER_MODEL env var.

Usage (CLI):
    echo "Your prompt here" | python3 hermes_lite.py
    python3 hermes_lite.py -q "Your prompt here"

Usage (Python):
    from hermes_lite import call
    reply = call("Your prompt here")
"""

import json
import os
import sys
import urllib.request
import urllib.error

_API_URL = "https://openrouter.ai/api/v1/chat/completions"
_DEFAULT_MODEL = os.environ.get("OPENROUTER_MODEL", "nvidia/nemotron-3.5-content-safety:free")


def call(prompt: str, model: str = _DEFAULT_MODEL) -> str:
    """Send prompt to OpenRouter, return text response. Raises on failure."""
    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY not set")

    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()

    req = urllib.request.Request(
        _API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/your-org/agentic-os-kit",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:500]
        raise RuntimeError(f"OpenRouter HTTP {e.code}: {body}") from e

    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError) as e:
        raise RuntimeError(f"Unexpected response shape: {data}") from e


def main():
    if "-q" in sys.argv:
        idx = sys.argv.index("-q")
        if idx + 1 >= len(sys.argv):
            print("Usage: hermes_lite.py -q <prompt>", file=sys.stderr)
            sys.exit(1)
        prompt = sys.argv[idx + 1]
    elif not sys.stdin.isatty():
        prompt = sys.stdin.read().strip()
    else:
        print("Usage: echo 'prompt' | hermes_lite.py  OR  hermes_lite.py -q 'prompt'",
              file=sys.stderr)
        sys.exit(1)

    try:
        print(call(prompt))
    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
