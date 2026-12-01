# Audio Output Switcher

[Suomeksi](README.md)

Automatically switches the audio output to Bluetooth headphones when they are connected, and back to, for example, HDMI when they are turned off. Made for Ubuntu 26.04 (PipeWire/WirePlumber), where this no longer happens automatically.

## Try the quick fix first

PipeWire/WirePlumber remembers a default device that was selected manually. If HDMI has once been selected by hand in the settings, it may override the headphones. Reset the defaults:

```bash
rm ~/.local/state/wireplumber/default-nodes
systemctl --user restart wireplumber
```

If this helps, you do not need the program.

## Requirements

- Ubuntu with PipeWire (or PulseAudio) and `pactl` (package `pulseaudio-utils`)
- Python 3 and the GTK4 PyGObject bindings (`python3-gi`, `gir1.2-gtk-4.0`) – usually already present on Ubuntu. The `--headless` mode alone does not need GTK.

There are no other dependencies to install.

## Installing from the .deb package (recommended)

There is a ready-made installation package for Ubuntu that you can download and install without cloning the repository:

```bash
sudo apt install ./audio-output-selector_1.0.0_all.deb
```

`apt` installs the required dependencies (`python3-gi`, `gir1.2-gtk-4.0`, `pulseaudio-utils`) automatically. After installation the program is available in the application menu and with the command `audio-output-selector`. A systemd service is also included, but it is not enabled by default: `systemctl --user enable --now audio-output-selector`. To remove: `sudo apt remove audio-output-selector`. Your settings (`~/.config/audio-output-selector/`) are left in place when removing.

### Building the package

```bash
./packaging/build-deb.sh
```

The script produces the file `dist/audio-output-selector_<version>_all.deb`. The version is read from `audio_output_selector/__init__.py`. To publish a new version: bump `__version__`, run the script and attach the `.deb` to a GitHub release (Releases).

## Running without the package

Run from the project directory:

```bash
./audio-output-selector              # opens the settings window
./audio-output-selector --background # starts in the background without a window
./audio-output-selector --headless   # no user interface (e.g. as a systemd service)
./audio-output-selector -v           # prints more information (logging)
./audio-output-selector --help
```

The program is a single background process. If it is already running, starting it again just opens the existing window.

### Application menu launcher

```bash
./install.sh
```

After this the program can be found in the application menu as "Audio Output Switcher" (in Finnish "Äänilähdön vaihtaja"). The installation saves the launcher and the program's own icon (headphones) under `~/.local/share`. To remove: `./install.sh --uninstall`.

**Dock/panel icon:** without installation GNOME does not recognize the window and shows a generic gear icon in the dock. Run `./install.sh` once and restart the program. If the icon does not change right away, log out and back in. The icon is the file `data/icons/hicolor/scalable/apps/fi.mika.AudioOutputSelector.svg`, and you can replace it with your own (keep the file name).

### Starting at login

There are two options. Do not use both at the same time.

1. **Window setting (recommended):** turn on "Start in the background at login" in the window. The program then starts at login without a window, and you can open the window by starting the program again.
2. **systemd service (no user interface):**
   ```bash
   ./install.sh --service
   ```
   Service logs: `journalctl --user -u audio-output-selector -f`. In this case settings are changed directly in the file `~/.config/audio-output-selector/config.json`.

## Using the window

- **Current audio output** – shows which device is the default right now.
- **Switch audio output automatically** – an on/off switch. When the switch is turned on, the best device in the priority list is selected right away.
- **Start in the background at login** – adds or removes autostart.
- **Language** – choose the interface language: *Automatic (system language)*, *Suomi* or *English*. The language changes immediately without restarting, and the choice is saved.
- **Priority order** – the topmost device has the highest priority. Each row shows whether the device is *in use*, *connected* or *not connected*.
  - Use the arrow buttons to move a device up or down, and the minus button to remove it from the list.
  - Use the dropdown and the **Add to list** button below the list to add a device. The choices also include "Bluetooth devices (all)", which matches any BT headset.
- **Apply priority now** – selects the best available device in the list right away, even if you have selected another one manually.
- **Quit** (in the title bar) – quits the program completely. Closing the window only hides it, and the program keeps running in the background.

There is no tray icon, because GNOME would need a separate extension for it.

## Language

The interface is available in Finnish and English. By default (`auto`) the language is worked out from the system language (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`): on a Finnish system the interface is in Finnish, otherwise in English. You can change the language from the "Language" choice in the window or from the `language` field of the config file. It also affects the command-line `--help` text.

Log messages and error messages in the terminal are always in English.

### Adding a new language

1. Add the language code and the language's own name to the `LANGUAGES` dictionary in `audio_output_selector/i18n.py`.
2. Copy `STRINGS["en"]` as a new entry with the same code as the language and translate the texts. Do not change the keys or the `{placeholders}`.
3. Run the tests. They make sure that all languages have the same keys and placeholders.

## How switching works

The program listens for audio devices being added and removed with the `pactl subscribe` command.

- **On startup** the best available device by priority is selected.
- **A new device appears:** if it is higher in the priority list than the current default device, the program switches to it.
- **A device that was in use disappears** (e.g. the headphones are turned off): the program returns to the best remaining device, e.g. HDMI.
- **Playing streams** are moved to the new device (`pactl move-sink-input`).
- **A manual choice is not changed**, unless the set of devices changes.
- **After waking from suspend** the situation is checked after a short while, once the BT device has had time to reconnect.

On the first start the current default device (e.g. HDMI) is added to the priority list as a fallback device. If the headphones are already the default at that point, add the fallback device yourself in the window.

## Settings

Saved in the file `~/.config/audio-output-selector/config.json`:

```json
{
  "enabled": true,
  "priority": [
    "bluez_output.",
    "alsa_output.pci-0000_01_00.1.hdmi-stereo"
  ],
  "language": "auto"
}
```

- `enabled` – automatic switching on (`true`) or off (`false`).
- `language` – interface language: `auto` (system language), `fi` or `en`. A missing or invalid value means `auto`.
- `priority` – devices in priority order, highest first. A name that ends with a dot (e.g. `bluez_output.`) matches all devices whose name starts with it. Other names match only a device with exactly the same name.

You can see the device names with the command `pactl list short sinks`. Changes to the file take effect after the program is restarted.

## Troubleshooting

- **Switching does not happen:** check that the "Switch audio output automatically" switch is on and that the headphones are in the list (or that "Bluetooth devices (all)" has been added). Run `./audio-output-selector -v` and check the log to see whether any switches show up.
- **The headphones do not show up as devices:** make sure the headphones use the A2DP profile (`pactl list short sinks` shows a device whose name starts with `bluez_output.`).
- **The sound switches but some application stays on the old device:** press "Apply priority now". Some applications may remember their own device choice.
- **`pactl not found`:** install `pulseaudio-utils`.
- **The headphones are shown with a technical name (`bluez_output.…`):** some headphones report their name to PipeWire as `(null)`. The program then uses the device's technical name. The behavior does not change.

## Development

Tests (no audio server required):

```bash
python3 -m unittest discover -s tests -t .
```

Structure:

- `audio_output_selector/core.py` – pactl wrapper, settings and switching logic (no GTK dependency)
- `audio_output_selector/gui.py` – GTK4 user interface
- `audio_output_selector/i18n.py` – languages and translations
- `audio_output_selector/__main__.py` – command line
- `data/` – templates for the launcher and the systemd service, and the icon (SVG), used by `install.sh` and the package
- `packaging/build-deb.sh` – builds the `.deb` package
- `tests/` – unit tests

## License

This program is free software: you can redistribute it and/or modify it under the terms of the [GNU General Public License](https://www.gnu.org/licenses/gpl-3.0.html) as published by the Free Software Foundation, version 3 of the License (`GPL-3.0-only`). This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY. The full license text is in the file [LICENSE](LICENSE).

Copyright (C) 2026 Mika Kaukolinna
