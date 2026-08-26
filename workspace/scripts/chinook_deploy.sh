#!/usr/bin/env bash
# chinook_deploy.sh — build the Chinook Brief site and sync it to the site
# container's volume on the VPS host (same pattern as postiz-proxy, static
# files instead of a proxy_pass target). Called automatically from
# chinook_daily.sh right after new content is written, so the site is live
# before that day's post gets queued for social. Also safe to run by hand.
set -euo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/../../system/scripts/lib/common.sh"

SITE_DIR="$WORKSPACE/chinook_site"
HOST_KEY="/opt/data/home/.ssh/aos_deploy_ed25519"
HOST="aos-deploy@172.16.1.1"
HOST_DIST="chinook-site/dist/"

with_lock chinook_deploy

npm --prefix "$SITE_DIR" run build
emit_event exec ok "step=astro_build"

rsync -az --delete -e "ssh -i $HOST_KEY -o StrictHostKeyChecking=accept-new" \
  "$SITE_DIR/dist/" "$HOST:$HOST_DIST"
emit_event exec ok "step=rsync_dist"

echo "[chinook_deploy] synced $SITE_DIR/dist/ -> $HOST:$HOST_DIST"
