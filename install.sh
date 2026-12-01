#!/usr/bin/env bash
# Asentaa sovelluskuvakkeen (ja halutessa systemd-palvelun) nykyiselle käyttäjälle.
#
#   ./install.sh            sovellusvalikon pikakuvake (GUI)
#   ./install.sh --service  GUI:ton systemd --user -palvelu
#   ./install.sh --uninstall
#
# Älä käytä palvelua ja GUI:n "Käynnistä kirjautuessa" -asetusta yhtä aikaa.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAUNCHER="$DIR/audio-output-selector"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

render() { sed "s|@LAUNCHER@|$LAUNCHER|g" "$1" > "$2"; }

case "${1:-}" in
  --uninstall)
    systemctl --user disable --now audio-output-selector.service 2>/dev/null || true
    rm -f "$APPS/audio-output-selector.desktop" "$UNITS/audio-output-selector.service"
    systemctl --user daemon-reload 2>/dev/null || true
    echo "Poistettu."
    ;;
  --service)
    chmod +x "$LAUNCHER"
    mkdir -p "$UNITS"
    render "$DIR/data/audio-output-selector.service.in" "$UNITS/audio-output-selector.service"
    systemctl --user daemon-reload
    systemctl --user enable --now audio-output-selector.service
    echo "Palvelu käynnissä. Lokit: journalctl --user -u audio-output-selector -f"
    ;;
  "")
    chmod +x "$LAUNCHER"
    mkdir -p "$APPS"
    render "$DIR/data/audio-output-selector.desktop.in" "$APPS/audio-output-selector.desktop"
    echo "Asennettu: $APPS/audio-output-selector.desktop"
    ;;
  *)
    echo "Tuntematon valinta: $1" >&2
    exit 1
    ;;
esac
