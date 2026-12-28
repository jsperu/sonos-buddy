#!/usr/bin/env bash
# sonos-buddy — désinstallation (conserve le repo et la config utilisateur)
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLIST="${HOME}/Library/LaunchAgents/com.sonos-buddy.airconnect.plist"
PLUGIN="${HOME}/Library/Application Support/SwiftBar/Plugins/sonos_buddy.py"

echo "==> Arrêt du LaunchAgent AirConnect"
launchctl unload "$PLIST" 2>/dev/null || true
rm -f "$PLIST"

echo "==> Suppression du plugin SwiftBar"
rm -f "$PLUGIN"

echo "==> Suppression du venv Python et du binaire airupnp"
rm -rf "$REPO_DIR/.venv" "$REPO_DIR/bin"

echo "==> Terminé."
echo "    Conservés : le repo ($REPO_DIR) et la config (~/.config/sonos-buddy/)."
echo "    Pour tout supprimer, supprimez aussi ~/.config/sonos-buddy/ et ~/Library/Logs/sonos-buddy/."
