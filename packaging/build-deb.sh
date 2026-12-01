#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Mika Kaukolinna
# Builds an installable Debian/Ubuntu package: dist/audio-output-selector_<version>_all.deb
#
#   ./packaging/build-deb.sh
#
# Install (for the recipient):  sudo apt install ./audio-output-selector_<version>_all.deb
# Remove:                       sudo apt remove audio-output-selector
#
# The version is read from audio_output_selector/__init__.py.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PKG="audio-output-selector"
APP_ID="fi.mika.AudioOutputSelector"
VERSION="$(python3 -c 'import re,pathlib; print(re.search(r"__version__\s*=\s*\"([^\"]+)\"", pathlib.Path("audio_output_selector/__init__.py").read_text()).group(1))')"
MAINTAINER="Mika Kaukolinna <146257617+Mika-Ka@users.noreply.github.com>"
HOMEPAGE="https://github.com/Mika-Ka/audio-output-selector"

STAGE="$ROOT/build/deb/${PKG}_${VERSION}"
OUT="$ROOT/dist/${PKG}_${VERSION}_all.deb"
LIB="$STAGE/usr/lib/$PKG"
DOC="$STAGE/usr/share/doc/$PKG"

rm -rf "$STAGE"
mkdir -p "$LIB/audio_output_selector" "$STAGE/usr/bin" "$DOC" \
         "$STAGE/usr/share/applications" \
         "$STAGE/usr/share/icons/hicolor/scalable/apps" \
         "$STAGE/usr/lib/systemd/user" "$STAGE/DEBIAN" "$ROOT/dist"

# Program: the package and the launcher script. The /usr/bin command is a symbolic link to the
# launcher script; the script finds the package through realpath.
install -m 644 audio_output_selector/*.py "$LIB/audio_output_selector/"
install -m 755 audio-output-selector "$LIB/audio-output-selector"
ln -s "../lib/$PKG/audio-output-selector" "$STAGE/usr/bin/$PKG"

# Launcher, icon and an optional systemd user service (disabled by default).
render() { sed "s|@LAUNCHER@|/usr/bin/$PKG|g" "$1" > "$2"; chmod 644 "$2"; }
render "data/$APP_ID.desktop.in" "$STAGE/usr/share/applications/$APP_ID.desktop"
render "data/$PKG.service.in" "$STAGE/usr/lib/systemd/user/$PKG.service"
install -m 644 "data/icons/hicolor/scalable/apps/$APP_ID.svg" \
        "$STAGE/usr/share/icons/hicolor/scalable/apps/$APP_ID.svg"

# Documentation
install -m 644 README.md README.en.md "$DOC/"
# License: GPL version 3 (GPL-3.0-only). The full text is on every Debian/Ubuntu system in
# /usr/share/common-licenses/GPL-3, so it is referenced instead of duplicated (Debian policy).
if [ ! -f LICENSE ]; then
  echo "ERROR: the LICENSE file is missing from the repository." >&2
  exit 1
fi
cat > "$DOC/copyright" <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: $PKG
Source: $HOMEPAGE

Files: *
Copyright: 2026 Mika Kaukolinna
License: GPL-3

License: GPL-3
 This program is free software: you can redistribute it and/or modify
 it under the terms of the GNU General Public License as published by
 the Free Software Foundation, version 3 of the License.
 .
 This program is distributed in the hope that it will be useful,
 but WITHOUT ANY WARRANTY; without even the implied warranty of
 MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 GNU General Public License for more details.
 .
 You should have received a copy of the GNU General Public License
 along with this program.  If not, see <https://www.gnu.org/licenses/>.
 .
 On Debian systems, the complete text of the GNU General Public License
 version 3 can be found in "/usr/share/common-licenses/GPL-3".
EOF
chmod 644 "$DOC/copyright"
{
  echo "$PKG ($VERSION) unstable; urgency=low"
  echo
  echo "  * Release $VERSION."
  echo
  echo " -- $MAINTAINER  $(date -R)"
} | gzip -9n > "$DOC/changelog.Debian.gz"
chmod 644 "$DOC/changelog.Debian.gz"

# Package metadata. The icon caches and the .desktop database are refreshed by dpkg triggers.
INSTALLED_SIZE="$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: $PKG
Version: $VERSION
Section: sound
Priority: optional
Architecture: all
Depends: python3 (>= 3.9), python3-gi, gir1.2-gtk-4.0, pulseaudio-utils
Recommends: pipewire-pulse | pulseaudio
Installed-Size: $INSTALLED_SIZE
Maintainer: $MAINTAINER
Homepage: $HOMEPAGE
Description: Automatic audio output switcher for Bluetooth headphones
 Switches the default audio output to Bluetooth headphones when they are
 connected and back to a fallback device (for example HDMI) when they are
 turned off. Works with PipeWire and PulseAudio through pactl.
 .
 Includes a GTK4 settings window with a device priority list and a language
 selection (Finnish and English), and an optional headless mode that can be
 run as a systemd user service.
EOF

# Permissions: directories 755, files as above; owner set to root.
find "$STAGE" -type d -exec chmod 755 {} +
dpkg-deb --root-owner-group --build "$STAGE" "$OUT" >/dev/null
echo "Package built: $OUT"
