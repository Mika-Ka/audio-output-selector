# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Mika Kaukolinna
import os
import string
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from audio_output_selector import i18n
from audio_output_selector.core import Config


def placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


class TranslationTableTests(unittest.TestCase):
    def test_all_languages_have_same_keys(self):
        reference = set(i18n.STRINGS[i18n.DEFAULT_LANGUAGE])
        for code in i18n.LANGUAGES:
            self.assertIn(code, i18n.STRINGS, f"no strings for {code}")
            self.assertEqual(set(i18n.STRINGS[code]), reference, f"keys differ in {code}")

    def test_placeholders_match_between_languages(self):
        reference = i18n.STRINGS[i18n.DEFAULT_LANGUAGE]
        for code, table in i18n.STRINGS.items():
            for key, text in table.items():
                self.assertEqual(placeholders(text), placeholders(reference[key]), f"{code}:{key}")

    def test_no_empty_translations(self):
        for code, table in i18n.STRINGS.items():
            for key, text in table.items():
                self.assertTrue(text.strip(), f"{code}:{key} is empty")


class LanguageSelectionTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_explicit_language(self):
        i18n.set_language("fi")
        self.assertEqual(i18n.tr("quit_button"), "Lopeta ohjelma")
        i18n.set_language("en")
        self.assertEqual(i18n.tr("quit_button"), "Quit")

    def test_format_arguments(self):
        i18n.set_language("en")
        self.assertEqual(i18n.tr("err_save", error="disk full"), "Saving settings failed: disk full")
        i18n.set_language("fi")
        self.assertEqual(i18n.tr("err_save", error="levy täynnä"), "Asetusten tallennus epäonnistui: levy täynnä")

    def test_unknown_key_returns_key(self):
        self.assertEqual(i18n.tr("no_such_key"), "no_such_key")

    def test_unknown_language_falls_back_to_english(self):
        self.assertEqual(i18n.set_language("xx"), "en")
        self.assertEqual(i18n.tr("quit_button"), "Quit")

    def _detect(self, **env):
        clean = {k: v for k, v in os.environ.items() if k not in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")}
        with mock.patch.dict(os.environ, {**clean, **env}, clear=True):
            return i18n.detect_system_language()

    def test_auto_detects_system_language(self):
        self.assertEqual(self._detect(LANG="fi_FI.UTF-8"), "fi")
        self.assertEqual(self._detect(LANG="en_US.UTF-8"), "en")
        self.assertEqual(self._detect(LANG="de_DE.UTF-8"), "en")  # not supported -> English
        self.assertEqual(self._detect(LANGUAGE="fi:en", LANG="en_US.UTF-8"), "fi")
        self.assertEqual(self._detect(LC_ALL="fi_FI.UTF-8", LANG="en_US.UTF-8"), "fi")
        self.assertEqual(self._detect(LANG="C.UTF-8"), "en")
        self.assertEqual(self._detect(), "en")

    def test_auto_setting_uses_detected_language(self):
        with mock.patch.object(i18n, "detect_system_language", return_value="fi"):
            self.assertEqual(i18n.set_language(i18n.AUTO), "fi")


class ConfigLanguageTests(unittest.TestCase):
    def test_default_is_auto(self):
        self.assertEqual(Config().language, i18n.AUTO)

    def test_roundtrip(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        Config(language="fi", path=path).save()
        self.assertEqual(Config.load(path).language, "fi")

    def test_invalid_language_is_ignored(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        path.write_text('{"language": "klingon"}')
        self.assertEqual(Config.load(path).language, i18n.AUTO)
        path.write_text('{"language": 5}')
        self.assertEqual(Config.load(path).language, i18n.AUTO)

    def test_old_config_without_language_loads(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        path.write_text('{"enabled": false, "priority": ["bluez_output."]}')
        loaded = Config.load(path)
        self.assertEqual(loaded.language, i18n.AUTO)
        self.assertFalse(loaded.enabled)


if __name__ == "__main__":
    unittest.main()
