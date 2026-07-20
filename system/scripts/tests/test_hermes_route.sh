#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SCRIPT="$HERE/../hermes_route.sh"
tmp="$(mktemp -d)"
cfg="$tmp/config.yaml"
cat > "$cfg" <<'YAML'
model:
  default: nvidia/nemotron-3-super-120b-a12b:free
  provider: openrouter
  base_url: https://openrouter.ai/api/v1
  api_mode: chat_completions
providers: {}
YAML

# Point the script at the fixture via env override.
CONFIG_YAML="$cfg" bash "$SCRIPT" omniroute
grep -q 'default: os-standard' "$cfg"        || { echo "FAIL: default not os-standard"; exit 1; }
grep -q 'base_url: http://127.0.0.1:20128/v1' "$cfg" || { echo "FAIL: base_url not proxy"; exit 1; }

# Rollback restores the original OpenRouter values.
CONFIG_YAML="$cfg" bash "$SCRIPT" direct
grep -q 'default: nvidia/nemotron-3-super-120b-a12b:free' "$cfg" || { echo "FAIL: default not restored"; exit 1; }
grep -q 'base_url: https://openrouter.ai/api/v1' "$cfg"          || { echo "FAIL: base_url not restored"; exit 1; }

# Non-model lines are untouched.
grep -q 'providers: {}' "$cfg" || { echo "FAIL: clobbered unrelated lines"; exit 1; }
echo "PASS"
