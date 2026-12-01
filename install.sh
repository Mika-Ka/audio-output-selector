#!/usr/bin/env bash
# Asentaa sovelluskuvakkeen (ja halutessa systemd-palvelun) nykyiselle käyttäjälle.
#
#   ./install.sh            kuvake + sovellusvalikon pikakuvake (GUI)
#   ./install.sh --service  GUI:ton systemd --user -palvelu
#   ./install.sh --uninstall
#
# Pikakuvake ja kuvake asennetaan sovellustunnisteen nimellä (fi.mika.AudioOutputSelector),
# jotta GNOME yhdistää ikkunan kuvakkeeseen eikä näytä yleistä hammasratasta.
# Käynnistä jo käynnissä oleva ohjelma uudelleen asennuksen jälkeen.
#
# Älä käytä palvelua ja GUI:n "Käynnistä kirjautuessa" -asetusta yhtä aikaa.
set -euo pipefail

APP_ID="fi.mika.AudioOutputSelector"
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAUNCHER="$DIR/audio-output-selector"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor"
ICON_FILE="$ICONS/scalable/apps/$APP_ID.svg"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

render() { sed "s|@LAUNCHER@|$LAUNCHER|g" "$1" > "$2"; }

refresh_caches() {
  command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" 2>/dev/null || true
  command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$ICONS" 2>/dev/null || true
}

case "${1:-}" in
  --uninstall)
    systemctl --user disable --now audio-output-selector.service 2>/dev/null || true
    rm -f "$APPS/$APP_ID.desktop" "$APPS/audio-output-selector.desktop" \
          "$ICON_FILE" "$UNITS/audio-output-selector.service"
    systemctl --user daemon-reload 2>/dev/null || true
    refresh_caches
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
    mkdir -p "$APPS" "$(dirname "$ICON_FILE")"
    cp "$DIR/data/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICON_FILE"
    render "$DIR/data/$APP_ID.desktop.in" "$APPS/$APP_ID.desktop"
    rm -f "$APPS/audio-output-selector.desktop"  # vanhan version nimi
    refresh_caches
    echo "Asennettu: $APPS/$APP_ID.desktop"
    echo "Asennettu: $ICON_FILE"
    echo "Käynnistä ohjelma uudelleen, jotta uusi kuvake tulee näkyviin."
    ;;
  *)
    echo "Tuntematon valinta: $1" >&2
    exit 1
    ;;
esac
