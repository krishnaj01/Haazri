#!/usr/bin/env bash
# Expose the local nginx through ngrok on PUBLIC_HOST (your ngrok static domain).
#   scripts/tunnel.sh          # DaisyUI frontend (nginx :8443)
#   scripts/tunnel.sh 443      # original frontend (nginx :443)
# The API and WebSocket are same-origin behind either port, so both work through the tunnel.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${1:-8443}"
HOST="$(grep '^PUBLIC_HOST=' .env | cut -d= -f2- | tr -d '"')"
[ "$HOST" != "localhost" ] || { echo "Run scripts/public_host.sh <your-ngrok-domain> first"; exit 1; }
exec ngrok http --url="$HOST" "https://localhost:$PORT"
