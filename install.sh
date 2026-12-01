#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Mika Kaukolinna
# Installs the application icon and launcher (and optionally a systemd service) for the current user.
#
#   ./install.sh            icon + application menu launcher (GUI)
#   ./install.sh --service  systemd --user service without a GUI
#   ./install.sh --uninstall
#
# The launcher and icon are installed under the application ID (fi.mika.AudioOutputSelector)
# so that GNOME matches the window to the icon instead of showing a generic gear.
# Restart the program if it is already running after installing.
#
# Do not use the service and the GUI's "Start in the background at login" setting at the same time.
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
    echo "Removed."
    ;;
  --service)
    chmod +x "$LAUNCHER"
    mkdir -p "$UNITS"
    render "$DIR/data/audio-output-selector.service.in" "$UNITS/audio-output-selector.service"
    systemctl --user daemon-reload
    systemctl --user enable --now audio-output-selector.service
    echo "Service is running. Logs: journalctl --user -u audio-output-selector -f"
    ;;
  "")
    chmod +x "$LAUNCHER"
    mkdir -p "$APPS" "$(dirname "$ICON_FILE")"
    cp "$DIR/data/icons/hicolor/scalable/apps/$APP_ID.svg" "$ICON_FILE"
    render "$DIR/data/$APP_ID.desktop.in" "$APPS/$APP_ID.desktop"
    rm -f "$APPS/audio-output-selector.desktop"  # name used by the old version
    refresh_caches
    echo "Installed: $APPS/$APP_ID.desktop"
    echo "Installed: $ICON_FILE"
    echo "Restart the program so that the new icon is shown."
    ;;
  *)
    echo "Unknown option: $1" >&2
    exit 1
    ;;
esac
