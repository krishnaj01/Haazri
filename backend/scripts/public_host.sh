#!/usr/bin/env bash
# Point the stack at a public hostname (e.g. an ngrok domain) or back to localhost.
#   scripts/public_host.sh rambling-handwoven-apricot.ngrok-free.dev
#   scripts/public_host.sh localhost
# Then: docker compose up -d   (recreates the services whose env changed)
set -euo pipefail
cd "$(dirname "$0")/.."
HOST="${1:?usage: $0 <hostname|localhost>}"
[ -f .env ] || { echo ".env missing (run scripts/gen_secrets.py)"; exit 1; }

set_var() {  # set_var KEY VALUE — replace or append in .env
  if grep -q "^$1=" .env; then sed -i "s#^$1=.*#$1=\"$2\"#" .env; else echo "$1=\"$2\"" >> .env; fi
}
set_var PUBLIC_HOST "$HOST"
set_var PUBLIC_URL "https://$HOST"
# Through a tunnel the browser reaches the dev server on 443; locally via nginx on 8443.
if [ "$HOST" = "localhost" ]; then set_var DAISY_HMR_PORT 8443; else set_var DAISY_HMR_PORT 443; fi

echo "PUBLIC_URL=https://$HOST"
echo "Google Cloud console → OAuth client must list:"
echo "  Authorized JavaScript origin : https://$HOST"
echo "  Authorized redirect URI      : https://$HOST/api/v1/auth/google/callback"
