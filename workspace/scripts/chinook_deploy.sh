#!/usr/bin/env bash
# chinook_deploy.sh — build the Chinook Brief site and sync it to the site
# container's volume on the VPS host (same pattern as postiz-proxy, static
# files instead of a proxy_pass target). Called from chinook_publish.sh once
# a day's post is approved, so the site goes live together with the social
# posts, not before. Also safe to run by hand.
set -euo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/../../system/scripts/lib/common.sh"

SITE_DIR="$WORKSPACE/chinook_site"
HOST_KEY="/opt/data/home/.ssh/aos_deploy_ed25519"
HOST="aos-deploy@172.16.1.1"
HOST_DIST="chinook-site/dist/"

with_lock chinook_deploy

# Astro/Vite only reads PUBLIC_GA4_ID from its own build-time env, not from
# /opt/data/.env — bridge the one value we centralize secrets in here so the
# GA4 tag actually renders once Colton pastes the measurement ID in.
GA4_ID=""
[[ -f /opt/data/.env ]] && GA4_ID="$(grep -m1 '^GA4_MEASUREMENT_ID=' /opt/data/.env | cut -d= -f2-)"

PUBLIC_GA4_ID="$GA4_ID" npm --prefix "$SITE_DIR" run build
emit_event exec ok "step=astro_build"

rsync -az --delete -e "ssh -i $HOST_KEY -o StrictHostKeyChecking=accept-new" \
  "$SITE_DIR/dist/" "$HOST:$HOST_DIST"
emit_event exec ok "step=rsync_dist"

echo "[chinook_deploy] synced $SITE_DIR/dist/ -> $HOST:$HOST_DIST"
