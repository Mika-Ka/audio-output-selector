# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Mika Kaukolinna
"""User interface languages and translations.

Adding a new language: add the language code and name to the `LANGUAGES` dictionary
and copy `STRINGS["en"]` as the new language, translated. The tests make sure that
all languages have the same keys and the same `{placeholders}`.
"""

from __future__ import annotations

import os
import re

AUTO = "auto"
DEFAULT_LANGUAGE = "en"

# The languages' own names (always shown in their own language).
LANGUAGES: dict[str, str] = {
    "fi": "Suomi",
    "en": "English",
}

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "app_title": "Audio Output Switcher",
        "quit_button": "Quit",
        "quit_tooltip": "Quits the program completely (closing the window keeps it running in the background)",
        "current_output": "Current audio output",
        "auto_switch": "Switch audio output automatically",
        "autostart": "Start in the background at login",
        "language": "Language",
        "language_auto": "Automatic (system language)",
        "priority_title": "Priority order (highest first)",
        "bluetooth_all": "Bluetooth devices (all)",
        "add_button": "Add to list",
        "apply_button": "Apply priority now",
        "apply_tooltip": "Selects the best available device in the list right away",
        "status_in_use": "in use",
        "status_connected": "connected",
        "status_disconnected": "not connected",
        "move_up": "Move up",
        "move_down": "Move down",
        "remove": "Remove from list",
        "err_save": "Saving settings failed: {error}",
        "err_autostart": "Changing the autostart setting failed: {error}",
        "cli_description": "Automatically switches the audio output to Bluetooth headphones and back.",
        "cli_background": "start in the background without a window (used by autostart)",
        "cli_headless": "run without a user interface (e.g. as a systemd --user service)",
        "cli_verbose": "print more information",
    },
    "fi": {
        "app_title": "Äänilähdön vaihtaja",
        "quit_button": "Lopeta ohjelma",
        "quit_tooltip": "Sulkee ohjelman kokonaan (ikkunan sulkeminen jättää sen taustalle)",
        "current_output": "Nykyinen äänilähtö",
        "auto_switch": "Vaihda äänilähtö automaattisesti",
        "autostart": "Käynnistä kirjautuessa taustalle",
        "language": "Kieli",
        "language_auto": "Automaattinen (järjestelmän kieli)",
        "priority_title": "Prioriteettijärjestys (ylin ensin)",
        "bluetooth_all": "Bluetooth-laitteet (kaikki)",
        "add_button": "Lisää listalle",
        "apply_button": "Käytä prioriteettia nyt",
        "apply_tooltip": "Valitsee listan parhaan saatavilla olevan laitteen heti",
        "status_in_use": "käytössä",
        "status_connected": "kytkettynä",
        "status_disconnected": "ei kytkettynä",
        "move_up": "Siirrä ylemmäs",
        "move_down": "Siirrä alemmas",
        "remove": "Poista listalta",
        "err_save": "Asetusten tallennus epäonnistui: {error}",
        "err_autostart": "Automaattikäynnistyksen asetus epäonnistui: {error}",
        "cli_description": "Vaihtaa äänilähdön automaattisesti BT-kuulokkeisiin ja takaisin.",
        "cli_background": "käynnistä taustalle ilman ikkunaa (käytetään automaattikäynnistyksessä)",
        "cli_headless": "aja ilman käyttöliittymää (esim. systemd --user -palveluna)",
        "cli_verbose": "tulosta lisätietoja",
    },
}

_current = DEFAULT_LANGUAGE


def is_valid_setting(value: object) -> bool:
    """Whether the value is acceptable for the `language` field of the config file."""
    return value == AUTO or (isinstance(value, str) and value in LANGUAGES)


def detect_system_language() -> str:
    """Works out the language from environment variables (LANGUAGE, LC_ALL, LC_MESSAGES, LANG)."""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        for part in value.split(":"):
            match = re.match(r"([a-z]{2,3})(?:[_.@-]|$)", part.strip().lower())
            if match:
                # The first language code decides; an unsupported language -> default (English).
                return match.group(1) if match.group(1) in LANGUAGES else DEFAULT_LANGUAGE
    return DEFAULT_LANGUAGE


def resolve(setting: str) -> str:
    """Converts a setting (`auto`, `fi`, `en`) into an actual language code."""
    if setting == AUTO:
        return detect_system_language()
    return setting if setting in LANGUAGES else DEFAULT_LANGUAGE


def set_language(setting: str) -> str:
    """Activates the language and returns the language code that is used."""
    global _current
    _current = resolve(setting)
    return _current


def get_language() -> str:
    return _current


def tr(key: str, **kwargs: object) -> str:
    """Returns the text for the key in the current language."""
    text = STRINGS.get(_current, {}).get(key) or STRINGS[DEFAULT_LANGUAGE].get(key, key)
    return text.format(**kwargs) if kwargs else text
