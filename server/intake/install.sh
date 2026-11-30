#!/bin/bash
# Install/refresh the intake backend. Idempotent. Run as root (deploy.sh calls it).
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
APP=/opt/lampbotics-intake
install -d -m 755 "$APP"
install -m 644 "$REPO/server/intake/server.mjs" "$APP/server.mjs"
install -m 644 "$REPO/config/site.json" "$APP/site.json"

# Secrets file: created empty once, never overwritten, never in git.
install -d -m 700 /etc/lampbotics
if [ ! -f /etc/lampbotics/intake.env ]; then
  umask 077
  cat > /etc/lampbotics/intake.env <<'ENV'
# LampBotics intake secrets. Root-only (chmod 600). Never commit or paste these anywhere.
# Set values with:  sudo /root/lampbotics-website/server/intake/set-secret.sh NAME
OLLAMA_API_KEY=
GMAIL_APP_PASSWORD=
ENV
fi
chmod 600 /etc/lampbotics/intake.env

UNIT=/etc/systemd/system/lampbotics-intake.service
if ! cmp -s "$REPO/server/intake/lampbotics-intake.service" "$UNIT"; then
  install -m 644 "$REPO/server/intake/lampbotics-intake.service" "$UNIT"
  systemctl daemon-reload
fi
systemctl enable --quiet lampbotics-intake
systemctl restart lampbotics-intake
sleep 1
systemctl is-active --quiet lampbotics-intake && echo "intake: running" || { echo "intake: FAILED"; journalctl -u lampbotics-intake -n 20 --no-pager; exit 1; }
