#!/bin/bash
# Securely set one secret for the intake backend, without it appearing on screen,
# in shell history or in any file other than /etc/lampbotics/intake.env (root-only).
# Usage: sudo ./set-secret.sh OLLAMA_API_KEY      or      sudo ./set-secret.sh GMAIL_APP_PASSWORD
set -euo pipefail
NAME="${1:-}"
case "$NAME" in OLLAMA_API_KEY|GMAIL_APP_PASSWORD) ;; *) echo "Usage: $0 OLLAMA_API_KEY|GMAIL_APP_PASSWORD"; exit 1;; esac
[ "$EUID" -eq 0 ] || { echo "Run as root (sudo)."; exit 1; }
FILE=/etc/lampbotics/intake.env
install -d -m 700 /etc/lampbotics
[ -f "$FILE" ] || { umask 077; : > "$FILE"; }
read -rsp "Paste $NAME (input hidden), then press Enter: " VALUE; echo
VALUE="$(printf '%s' "$VALUE" | tr -d '\r\n')"
[ -n "$VALUE" ] || { echo "Nothing entered; no change."; exit 1; }
TMP="$(mktemp /etc/lampbotics/.intake.env.XXXXXX)"; chmod 600 "$TMP"
grep -v "^${NAME}=" "$FILE" > "$TMP" || true
printf '%s=%s\n' "$NAME" "$VALUE" >> "$TMP"
mv "$TMP" "$FILE"; chmod 600 "$FILE"; unset VALUE
systemctl restart lampbotics-intake 2>/dev/null && echo "Saved $NAME and restarted the intake service." || echo "Saved $NAME. (Service not installed yet; it will pick this up on start.)"
