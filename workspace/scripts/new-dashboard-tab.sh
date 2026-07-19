#!/usr/bin/env bash
# new-dashboard-tab.sh — scaffold a new Mercurial dashboard center tab.
#
# Usage: ./workspace/scripts/new-dashboard-tab.sh <tab-name> [label]
#
#   tab-name  snake_case or kebab-case identifier (e.g. "trading", "health_check")
#   label     optional display label (defaults to tab-name with spaces)
#
# Creates:
#   src/components/<tab-name>/<PascalName>Tab.tsx  — component skeleton
#   tests/<tab-name>/render.test.mjs               — placeholder test
#
# Prints manual steps for store.ts and App.tsx (one-liner surgical edits).
set -euo pipefail

DASHBOARD_ROOT="$(cd "$(dirname "$0")/../mercurial_dashboard" && pwd)"

# ── args ──────────────────────────────────────────────────────────────────────
if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <tab-name> [label]" >&2
  exit 1
fi

TAB_RAW="$1"
# Normalise to snake_case for directories/ids, PascalCase for component name
TAB_ID="${TAB_RAW//-/_}"          # kebab → snake
LABEL="${2:-${TAB_ID//_/ }}"      # default: snake → spaced

# PascalCase: split on _ or - and capitalise each word
PASCAL=""
IFS="_-" read -ra PARTS <<< "$TAB_RAW"
for part in "${PARTS[@]}"; do
  PASCAL+="${part^}"
done
COMPONENT="${PASCAL}Tab"

COMP_DIR="${DASHBOARD_ROOT}/src/components/${TAB_ID}"
COMP_FILE="${COMP_DIR}/${COMPONENT}.tsx"
TEST_DIR="${DASHBOARD_ROOT}/tests/${TAB_ID}"
TEST_FILE="${TEST_DIR}/render.test.mjs"

# ── guard ─────────────────────────────────────────────────────────────────────
if [[ -e "$COMP_FILE" ]]; then
  echo "Error: ${COMP_FILE} already exists — aborting." >&2
  exit 1
fi

# ── component skeleton ────────────────────────────────────────────────────────
mkdir -p "$COMP_DIR"
cat > "$COMP_FILE" << SKELETON
import { memo } from 'react';
import { springs } from '../../theme/tokens';

/**
 * ${COMPONENT} — center tab for the Mercurial dashboard.
 *
 * Replace this skeleton with your feature. Guidelines in PATTERNS.md.
 */
export const ${COMPONENT} = memo(function ${COMPONENT}() {
  return (
    <div className="glass-deep flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto p-6">
      <h2 className="text-sm font-light tracking-mercurial text-mercury-300">
        ${LABEL}
      </h2>
      {/* TODO: implement ${COMPONENT} */}
    </div>
  );
});
SKELETON

echo "Created: ${COMP_FILE}"

# ── test skeleton ─────────────────────────────────────────────────────────────
mkdir -p "$TEST_DIR"
cat > "$TEST_FILE" << TESTSKEL
import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

// Placeholder test suite for ${COMPONENT}.
// Replace with real tests once the component has logic to exercise.

describe('${COMPONENT}', () => {
  it('placeholder — replace with real tests', () => {
    assert.ok(true);
  });
});
TESTSKEL

echo "Created: ${TEST_FILE}"

# ── manual steps ──────────────────────────────────────────────────────────────
cat << MANUAL

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Manual edits required (3 files, ~4 lines total)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. src/state/store.ts — extend centerTab union (both UISlice lines):
   Add  | '${TAB_ID}'  to:
     centerTab: '...' | '${TAB_ID}';
     setCenterTab: (t: '...' | '${TAB_ID}') => void;

2. src/App.tsx — three locations:

   a) Tab array:
      (['hub', 'canvas', 'kanban', 'agents', 'study', 'career', '${TAB_ID}'] as const).map(...)

   b) Label map (inside the .map body):
      t === '${TAB_ID}' ? '${LABEL}' :

   c) isDisabled (inside the .map body, before StudySpace else):
      || t === '${TAB_ID}'

   d) Import + render branch (before the StudySpace fallback):
      import { ${COMPONENT} } from './components/${TAB_ID}/${COMPONENT}';
      ...
      : centerTab === '${TAB_ID}' ? (
        <${COMPONENT} />
      ) : (
        <StudySpace />   ← keep StudySpace as the final else

3. After edits, verify TypeScript:
     cd workspace/mercurial_dashboard && npx tsc --noEmit

4. Then build and reload:
     npm run build

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MANUAL
