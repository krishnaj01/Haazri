#!/usr/bin/env bash
# Expose the local nginx through ngrok on PUBLIC_HOST (your ngrok static domain).
#   scripts/tunnel.sh
# The SPA, API and WebSocket are all same-origin behind nginx :443.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${1:-443}"
HOST="$(grep '^PUBLIC_HOST=' .env | cut -d= -f2- | tr -d '"')"
[ "$HOST" != "localhost" ] || { echo "Run scripts/public_host.sh <your-ngrok-domain> first"; exit 1; }
exec ngrok http --url="$HOST" "https://localhost:$PORT"
