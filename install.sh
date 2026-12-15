#!/usr/bin/env bash
# sonos-buddy — installation (macOS Apple Silicon uniquement)
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$REPO_DIR/bin"
VENV_DIR="$REPO_DIR/.venv"
CONFIG_HOME="${HOME}/.config/sonos-buddy"
PLIST_NAME="com.sonos-buddy.airconnect.plist"
LAUNCH_AGENTS_DIR="${HOME}/Library/LaunchAgents"
LOG_DIR="${HOME}/Library/Logs/sonos-buddy"
SWIFTBAR_PLUGIN_DIR="${HOME}/Library/Application Support/SwiftBar/Plugins"
AIRCONNECT_REPO="philippe44/AirConnect"

echo "==> Vérification de la plateforme"
if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "ERREUR : ce script ne fonctionne que sur macOS." >&2
  exit 1
fi
if [[ "$(uname -m)" != "arm64" ]]; then
  echo "ERREUR : Apple Silicon (arm64) requis — ce Mac est en $(uname -m), aucune version Rosetta n'est fournie." >&2
  exit 1
fi

echo "==> Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  echo "ERREUR : Homebrew est requis (https://brew.sh)." >&2
  exit 1
fi

echo "==> SwiftBar"
if ! command -v swiftbar >/dev/null 2>&1 && [[ ! -d "/Applications/SwiftBar.app" ]]; then
  brew install --cask swiftbar
fi

echo "==> Environnement Python (.venv + soco)"
python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install --upgrade pip >/dev/null
"$VENV_DIR/bin/pip" install "soco>=0.30"

echo "==> Téléchargement d'airupnp (AirConnect, build macOS arm64)"
mkdir -p "$BIN_DIR"
ASSET_URL="$(curl -fsSL "https://api.github.com/repos/${AIRCONNECT_REPO}/releases/latest" | python3 -c '
import json, sys
data = json.load(sys.stdin)
candidates = [a["browser_download_url"] for a in data["assets"]
              if "airupnp" in a["name"].lower()
              and "macos" in a["name"].lower()
              and "arm64" in a["name"].lower()]
if not candidates:
    sys.exit("aucun asset airupnp macOS arm64 trouvé dans la dernière release")
print(candidates[0])
')"
echo "    asset : $ASSET_URL"
TMP_ASSET="$(mktemp)"
curl -fsSL "$ASSET_URL" -o "$TMP_ASSET"
if [[ "$ASSET_URL" == *.zip ]]; then
  unzip -o "$TMP_ASSET" -d "$BIN_DIR" >/dev/null
  rm -f "$TMP_ASSET"
  find "$BIN_DIR" -type f -name "airupnp*" -exec chmod +x {} +
else
  mv "$TMP_ASSET" "$BIN_DIR/airupnp"
  chmod +x "$BIN_DIR/airupnp"
fi

echo "==> LaunchAgent AirConnect (démarrage auto au login)"
mkdir -p "$LAUNCH_AGENTS_DIR" "$LOG_DIR"
sed -e "s|@BIN_PATH@|$BIN_DIR/airupnp|g" -e "s|@LOG_DIR@|$LOG_DIR|g" \
  "$REPO_DIR/launchd/$PLIST_NAME.template" > "$LAUNCH_AGENTS_DIR/$PLIST_NAME"
launchctl unload "$LAUNCH_AGENTS_DIR/$PLIST_NAME" 2>/dev/null || true
launchctl load "$LAUNCH_AGENTS_DIR/$PLIST_NAME"

echo "==> Plugin SwiftBar"
mkdir -p "$SWIFTBAR_PLUGIN_DIR"
# Le shebang pointe vers le Python du .venv pour que SoCo soit disponible.
sed "1s|.*|#!$VENV_DIR/bin/python|" "$REPO_DIR/src/sonos_buddy.py" > "$SWIFTBAR_PLUGIN_DIR/sonos_buddy.py"
chmod +x "$SWIFTBAR_PLUGIN_DIR/sonos_buddy.py"

echo "==> Configuration"
mkdir -p "$CONFIG_HOME"
if [[ ! -f "$CONFIG_HOME/presets.json" ]]; then
  cp "$REPO_DIR/config/presets.example.json" "$CONFIG_HOME/presets.json"
  echo "    préréglages d'exemple copiés dans $CONFIG_HOME/presets.json"
fi

echo
echo "==> Installation terminée. Checklist réseau / pare-feu :"
echo "    - Mac et enceintes Sonos sur le même Wi-Fi (pas d'isolation client/AP)."
echo "    - Pare-feu macOS : autoriser les connexions entrantes pour airupnp et SwiftBar,"
echo "      ou laisser le pare-feu désactivé sur le réseau domestique."
echo "    - Ports utilisés : UDP 1900 (SSDP), UDP 5353 (mDNS/Bonjour), TCP 1400 (UPnP Sonos),"
echo "      ports éphémères AirPlay. Voir docs/TROUBLESHOOTING.md."
echo "    - Les enceintes apparaissent comme sorties AirPlay dans Control Center / app Musique."
echo "    - Le menu SwiftBar se met à jour automatiquement (relancez SwiftBar si besoin)."
