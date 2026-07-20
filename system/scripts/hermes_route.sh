#!/usr/bin/env bash
# hermes_route.sh {omniroute|direct}
# Flips the model.default and model.base_url in Hermes' config.yaml.
# omniroute → route through the loopback OmniRoute proxy (os-standard combo)
# direct    → route straight at OpenRouter (rollback)
set -euo pipefail

CONFIG="${CONFIG_YAML:-/opt/data/config.yaml}"
DIRECT_DEFAULT="nvidia/nemotron-3-super-120b-a12b:free"
DIRECT_BASE="https://openrouter.ai/api/v1"
PROXY_DEFAULT="os-standard"
PROXY_BASE="http://127.0.0.1:20128/v1"

mode="${1:-}"
case "$mode" in
  omniroute) new_default="$PROXY_DEFAULT";  new_base="$PROXY_BASE"  ;;
  direct)    new_default="$DIRECT_DEFAULT"; new_base="$DIRECT_BASE" ;;
  *) echo "usage: $0 {omniroute|direct}" >&2; exit 2 ;;
esac

[[ -f "$CONFIG" ]] || { echo "config not found: $CONFIG" >&2; exit 1; }
cp -p "$CONFIG" "${CONFIG}.bak"

tmp="$(mktemp)"
# Only rewrite the two keys inside the top-level model: block (first occurrence).
awk -v nd="$new_default" -v nb="$new_base" '
  $0 ~ /^model:/ { inblk=1 }
  inblk && /^[^[:space:]]/ && $0 !~ /^model:/ { inblk=0 }
  inblk && /^[[:space:]]+default:/ { sub(/default:.*/, "default: " nd); }
  inblk && /^[[:space:]]+base_url:/ { sub(/base_url:.*/, "base_url: " nb); }
  { print }
' "$CONFIG" > "$tmp"
mv "$tmp" "$CONFIG"

echo "routed → $mode"
grep -E '^[[:space:]]+(default|base_url):' "$CONFIG" | head -2
