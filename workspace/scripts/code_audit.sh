#!/usr/bin/env bash
# code_audit.sh — Biweekly (every other Friday) agentic code audit (code_audit.cass)
# Audits key project scripts for agentic friction, token waste, and financial safety.
# Files [Task] findings as kanban proposals, packages a PDF summary, sends it to Telegram.
# Cron: 0 8 * * 5 TZ=America/Edmonton ${WORKSPACE}/scripts/code_audit.sh >> /opt/data/agentic-os-root/system/logs/code_audit.log 2>&1
# ponytail: cron has no native "every other week" — fires every Friday, script gates on
# ISO-week parity below. Upgrade to a persistent scheduler if the parity ever needs to shift.

set -euo pipefail

export HERMES_HOME="/opt/data"
OS_ROOT="${OS_ROOT:-${HERMES_HOME}/agentic-os-root}"
WORKSPACE="${WORKSPACE:-$OS_ROOT/workspace}"
# shellcheck source=/opt/data/agentic-os-root/system/scripts/lib/common.sh
source "$OS_ROOT/system/scripts/lib/common.sh"
HERMES_BIN="${HERMES_BIN:-/opt/hermes/.venv/bin/hermes}"
TODAY=$(TZ=America/Edmonton date +%Y-%m-%d)
AUDIT_DIR="${OS_ROOT}/data/audit"
SOUL_FILE="${WORKSPACE}/code_audit/SOUL.md"
MEMORY_FILE="${OS_ROOT}/memory/agents/code_audit.cass.md"
SUGGESTIONS_FILE="${AUDIT_DIR}/SUGGESTIONS.md"
FLAG_FILE="${AUDIT_DIR}/.last_run"
LOG_TAG="[code_audit]"
SCRATCH=$(mktemp -d)
trap '_aos_emit_run_end $?; rm -rf "$SCRATCH"' EXIT

echo "$LOG_TAG Starting audit — $TODAY"

ISO_WEEK=$(TZ=America/Edmonton date +%V)
if (( 10#$ISO_WEEK % 2 != 0 )); then
    echo "$LOG_TAG Off week (ISO week $ISO_WEEK) — biweekly cadence, skipping"
    exit 0
fi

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

# ── File [Task] findings as kanban proposals (bus.py propose = the tracking) ──
PROPOSALS_FILED=0
PROPOSAL_LINES=""
while IFS= read -r line; do
    TASK_TEXT=$(sed -E 's/^[[:space:]]*[-*]?[[:space:]]*\[Task\][[:space:]]*//' <<< "$line")
    [[ -z "${TASK_TEXT// /}" ]] && continue
    if python3 "$OS_ROOT/system/scripts/bus.py" propose \
        --from code_audit.cass --project code_audit \
        --subject "${TASK_TEXT:0:200}" \
        --body "Filed from code audit ${TODAY}. Full report: data/audit/SUGGESTIONS.md" \
        >> "${AUDIT_DIR}/.propose.log" 2>&1; then
        PROPOSALS_FILED=$((PROPOSALS_FILED + 1))
        PROPOSAL_LINES+=$'\n'"- ${TASK_TEXT}"
    else
        echo "$LOG_TAG WARNING: propose failed for: ${TASK_TEXT:0:80}" >&2
    fi
done < <(grep -E '^[[:space:]]*[-*]?[[:space:]]*\[Task\]' <<< "$REPORT" || true)
echo "$LOG_TAG Filed $PROPOSALS_FILED proposal(s) to code_audit board"

# ── Package PDF summary and send to Telegram ──────────────────────────────────
PDF_MD="${SCRATCH}/audit_summary_${TODAY}.md"
PDF_FILE="${AUDIT_DIR}/audit_summary_${TODAY}.pdf"

cat > "$PDF_MD" << MDEOF
---
title: "Code Audit Summary — ${TODAY}"
---

**Agent:** Cass (code_audit.cass)
**Files audited:** ${FILE_COUNT}
**Proposals filed this cycle:** ${PROPOSALS_FILED}

## Proposals filed

${PROPOSAL_LINES:-(none this cycle)}

---

${REPORT}
MDEOF

if pandoc "$PDF_MD" -o "$PDF_FILE" --pdf-engine=weasyprint 2>>"${AUDIT_DIR}/.pandoc_err.log"; then
    echo "$LOG_TAG PDF summary written: $PDF_FILE"
    if telegram_send_document "$PDF_FILE" "Code Audit Summary — ${TODAY} (${PROPOSALS_FILED} proposals filed)"; then
        echo "$LOG_TAG Telegram delivery OK"
    else
        echo "$LOG_TAG ERROR: Telegram delivery failed" >&2
    fi
else
    echo "$LOG_TAG ERROR: pandoc PDF generation failed (see .pandoc_err.log)" >&2
fi

echo "$LOG_TAG Audit complete — $TODAY"
