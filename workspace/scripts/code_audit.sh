#!/usr/bin/env bash
# code_audit.sh — Biweekly agentic code audit (code_audit.cass)
# Audits key project scripts for agentic friction, token waste, and financial safety.
# Cron: 0 3 1,15 * * TZ=America/Edmonton ${WORKSPACE}/scripts/code_audit.sh >> /opt/data/agentic-os-root/system/logs/code_audit.log 2>&1

set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
AUDIT_DIR="${OS_ROOT}/data/audit"
SOUL_FILE="${WORKSPACE}/code_audit/SOUL.md"
MEMORY_FILE="${OS_ROOT}/memory/agents/code_audit.cass.md"
SUGGESTIONS_FILE="${AUDIT_DIR}/SUGGESTIONS.md"
FLAG_FILE="${AUDIT_DIR}/.last_run"
LOG_TAG="[code_audit]"
SCRATCH=$(mktemp -d)
trap 'rm -rf "$SCRATCH"' EXIT

echo "$LOG_TAG Starting audit — $TODAY"

"$OS_ROOT/system/scripts/preflight.sh" code_audit || exit 1

mkdir -p "$AUDIT_DIR"

# ── File collector: gather target files up to MAX_CHARS total ─────────────────
MAX_CHARS=24000

COLLECTED_FILES=$(WORKSPACE="$WORKSPACE" python3 - <<'PYEOF'
import os, sys

WS = os.environ["WORKSPACE"]

TARGETS = [
    (f"{WS}/trading",                          [".py", ".sh"], 8000),
    ("/opt/data/agentic-os-root/system/scripts",     [".py", ".sh"], 6000),
    (f"{WS}/scripts",                          [".sh", ".py"], 6000),
    (f"{WS}/amazon_storefront",                [".py", ".sh"], 4000),
]

SKIP_DIRS = {"__pycache__", ".git", ".venv", "node_modules"}

def collect(root, exts, char_budget):
    files = []
    for dirpath, dirs, filenames in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in sorted(filenames):
            if any(fn.endswith(e) for e in exts):
                files.append(os.path.join(dirpath, fn))
    # sort by mtime desc (most recently modified first)
    files.sort(key=lambda f: os.path.getmtime(f), reverse=True)
    out = []
    used = 0
    for f in files:
        try:
            content = open(f).read()
        except Exception:
            continue
        if used + len(content) > char_budget:
            content = content[:max(0, char_budget - used)] + "\n... [truncated]"
            out.append((f, content))
            break
        out.append((f, content))
        used += len(content)
        if used >= char_budget:
            break
    return out

sections = []
for root, exts, budget in TARGETS:
    if not os.path.isdir(root):
        continue
    files = collect(root, exts, budget)
    for path, content in files:
        rel = os.path.relpath(path, "/opt/data")
        sections.append(f"### FILE: {rel}\n```\n{content}\n```")

print("\n\n".join(sections))
PYEOF
)

if [[ -z "${COLLECTED_FILES// /}" ]]; then
    echo "$LOG_TAG ERROR: no files collected for audit" >&2
    exit 1
fi

FILE_COUNT=$(echo "$COLLECTED_FILES" | grep -c "^### FILE:" || true)
echo "$LOG_TAG Collected $FILE_COUNT file(s) for audit"

# ── Build prompt ───────────────────────────────────────────────────────────────
SOUL=$(cat "$SOUL_FILE")
MEMORY_CONTEXT=""
if [[ -s "$MEMORY_FILE" ]]; then
    MEMORY_CONTEXT=$(cat "$MEMORY_FILE")
fi

LAST_RUN_NOTE=""
if [[ -f "$FLAG_FILE" ]]; then
    LAST_RUN_NOTE="Previous audit: $(cat "$FLAG_FILE")"
fi

PROMPT=$(TODAY="$TODAY" WORKSPACE="$WORKSPACE" OS_ROOT="$OS_ROOT" python3 - <<'PYEOF'
import os, sys

today         = os.environ["TODAY"]
ws            = os.environ["WORKSPACE"]
os_root       = os.environ["OS_ROOT"]
soul          = open(f"{ws}/code_audit/SOUL.md").read()
mem_path      = f"{os_root}/memory/agents/code_audit.cass.md"
memory_ctx    = open(mem_path).read() if os.path.exists(mem_path) and os.path.getsize(mem_path) > 0 else ""
last_run_note = ""
flag_file     = "/opt/data/agentic-os-root/data/audit/.last_run"
if os.path.exists(flag_file):
    last_run_note = f"Previous audit date: {open(flag_file).read().strip()}"

files_env = "/tmp/_audit_files.txt"

parts = [
    soul,
    "",
    "---",
    "",
    f"AUDIT DATE: {today}",
    last_run_note,
    "",
    "MEMORY / PRIOR FINDINGS CONTEXT:",
    memory_ctx if memory_ctx else "(no prior audit memory)",
    "",
    "---",
    "",
    "FILES TO AUDIT:",
    "",
]
print("\n".join(parts))
PYEOF
)

# Combine prompt + collected files in a temp file to avoid arg-length limits
FULL_PROMPT="${PROMPT}

${COLLECTED_FILES}

---

Produce the full audit report now. Use the output format from your SOUL.md:
1. Per-module Summary
2. Critical Findings (Blockers) with Before/After snippets
3. Optimization Recommendations
4. Actionable Tasks as [Task] bullet items

Lead with a one-line overall status. Prioritize trading/ findings above all others.
Today's date: ${TODAY}."

echo "$LOG_TAG Calling hermes for audit analysis..."
REPORT=$(timeout 300 "$HERMES_BIN" -z "$FULL_PROMPT" 2>/tmp/code_audit_hermes_err.log) || {
    echo "$LOG_TAG ERROR: hermes exited with code $?" >&2
    cat /tmp/code_audit_hermes_err.log >&2
    exit 1
}

if [[ -z "${REPORT// /}" ]]; then
    echo "$LOG_TAG ERROR: hermes returned empty report" >&2
    exit 1
fi

# ── Write SUGGESTIONS.md ──────────────────────────────────────────────────────
cat > "$SUGGESTIONS_FILE" << MDEOF
# Code Audit — SUGGESTIONS.md
**Audit Date:** ${TODAY}
**Agent:** Cass (code_audit.cass)
**Files Audited:** ${FILE_COUNT}

---

${REPORT}
MDEOF

echo "$LOG_TAG SUGGESTIONS.md written ($(wc -l < "$SUGGESTIONS_FILE") lines)"

# ── Write flag file for daily brief ──────────────────────────────────────────
echo "$TODAY" > "$FLAG_FILE"
echo "$LOG_TAG Flag written: $FLAG_FILE"

echo "$LOG_TAG Audit complete — $TODAY"
