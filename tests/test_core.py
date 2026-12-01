# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Mika Kaukolinna
import tempfile
import unittest
from pathlib import Path

from audio_output_selector.core import (
    BLUEZ_PREFIX,
    Config,
    Sink,
    State,
    Switcher,
    autostart_exec,
    best_sink,
    entry_matches,
    rank,
    sink_description,
)

BT = "bluez_output.AA_BB_CC_DD_EE_FF.1"
BT2 = "bluez_output.11_22_33_44_55_66.1"
HDMI = "alsa_output.pci-0000_01_00.1.hdmi-stereo"
SPEAKER = "alsa_output.pci-0000_00_1f.3.analog-stereo"


class FakeBackend:
    def __init__(self, sinks, default):
        self.sinks = list(sinks)
        self.default = default
        self.moved = []

    def list_sinks(self):
        return [Sink(n, n) for n in self.sinks]

    def get_default_sink(self):
        return self.default

    def set_default_sink(self, name):
        self.default = name

    def move_inputs(self, name):
        self.moved.append(name)


def make_switcher(sinks, default, priority=None, enabled=True):
    config = Config(enabled=enabled, priority=priority or [BLUEZ_PREFIX, HDMI],
                    path=Path(tempfile.mkdtemp()) / "config.json")
    backend = FakeBackend(sinks, default)
    return Switcher(config, backend), backend


class MatchingTests(unittest.TestCase):
    def test_prefix_and_exact_matching(self):
        self.assertTrue(entry_matches(BLUEZ_PREFIX, BT))
        self.assertFalse(entry_matches(BLUEZ_PREFIX, HDMI))
        self.assertTrue(entry_matches(HDMI, HDMI))
        self.assertFalse(entry_matches(HDMI, HDMI + "2"))

    def test_rank_and_best(self):
        priority = [BLUEZ_PREFIX, HDMI]
        self.assertEqual(rank(BT, priority), 0)
        self.assertEqual(rank(HDMI, priority), 1)
        self.assertIsNone(rank(SPEAKER, priority))
        self.assertEqual(best_sink([HDMI, BT, SPEAKER], priority), BT)
        self.assertEqual(best_sink([HDMI, SPEAKER], priority), HDMI)
        self.assertIsNone(best_sink([SPEAKER], priority))


class SwitcherTests(unittest.TestCase):
    def test_startup_picks_best_available(self):
        sw, backend = make_switcher([HDMI, BT], HDMI)
        sw.reconcile()
        self.assertEqual(backend.default, BT)
        self.assertEqual(backend.moved, [BT])

    def test_connect_and_disconnect_headphones(self):
        sw, backend = make_switcher([HDMI], HDMI)
        sw.reconcile()
        self.assertEqual(backend.default, HDMI)

        backend.sinks.append(BT)  # the headphones are connected
        sw.reconcile()
        self.assertEqual(backend.default, BT)

        backend.sinks.remove(BT)  # the headphones are turned off
        backend.default = HDMI  # (PipeWire may also switch on its own)
        sw.reconcile()
        self.assertEqual(backend.default, HDMI)

    def test_falls_back_when_pipewire_picks_unlisted_device(self):
        sw, backend = make_switcher([HDMI, SPEAKER], HDMI)
        sw.reconcile()
        backend.sinks.append(BT)
        sw.reconcile()
        self.assertEqual(backend.default, BT)
        backend.sinks.remove(BT)
        backend.default = SPEAKER  # PipeWire picked something else
        sw.reconcile()
        self.assertEqual(backend.default, HDMI)

    def test_manual_choice_is_kept_when_nothing_changes(self):
        sw, backend = make_switcher([HDMI, BT], BT)
        sw.reconcile()
        backend.default = HDMI  # the user picked HDMI manually
        sw.reconcile()
        self.assertEqual(backend.default, HDMI)

    def test_lower_priority_new_device_does_not_steal_default(self):
        sw, backend = make_switcher([BT], BT)
        sw.reconcile()
        backend.sinks.append(HDMI)
        sw.reconcile()
        self.assertEqual(backend.default, BT)

    def test_second_bluetooth_device_with_equal_priority_does_not_steal(self):
        sw, backend = make_switcher([HDMI, BT], BT)
        sw.reconcile()
        backend.sinks.append(BT2)
        sw.reconcile()
        # Equal priority: no switch, because the new device is not higher up.
        self.assertEqual(backend.default, BT)

    def test_disabled_does_nothing(self):
        sw, backend = make_switcher([HDMI, BT], HDMI, enabled=False)
        sw.reconcile()
        backend.sinks.append(BT2)
        sw.reconcile()
        self.assertEqual(backend.default, HDMI)

    def test_force_overrides_manual_choice(self):
        sw, backend = make_switcher([HDMI, BT], BT)
        sw.reconcile()
        backend.default = HDMI
        sw.reconcile(force=True)
        self.assertEqual(backend.default, BT)

    def test_fallback_seeded_from_current_default(self):
        sw, backend = make_switcher([HDMI], HDMI, priority=[BLUEZ_PREFIX])
        sw._seed_fallback()
        self.assertEqual(sw.config.priority, [BLUEZ_PREFIX, HDMI])
        self.assertTrue(sw.config.path.exists())

    def test_notifies_listener(self):
        states = []
        sw, backend = make_switcher([HDMI, BT], HDMI)
        sw.on_update = states.append
        sw.reconcile()
        self.assertEqual(len(states), 1)
        self.assertIsInstance(states[0], State)
        self.assertEqual(states[0].default, BT)


class ConfigTests(unittest.TestCase):
    def test_roundtrip(self):
        path = Path(tempfile.mkdtemp()) / "sub" / "config.json"
        config = Config(enabled=False, priority=[HDMI, BLUEZ_PREFIX], path=path)
        config.save()
        loaded = Config.load(path)
        self.assertFalse(loaded.enabled)
        self.assertEqual(loaded.priority, [HDMI, BLUEZ_PREFIX])

    def test_missing_and_corrupt_files_give_defaults(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        self.assertEqual(Config.load(path).priority, [BLUEZ_PREFIX])
        path.write_text("{ not json")
        self.assertTrue(Config.load(path).enabled)
        path.write_text('{"enabled": "yes", "priority": [1, 2]}')
        loaded = Config.load(path)
        self.assertTrue(loaded.enabled)
        self.assertEqual(loaded.priority, [BLUEZ_PREFIX])

    def test_duplicates_removed(self):
        path = Path(tempfile.mkdtemp()) / "config.json"
        path.write_text(f'{{"priority": ["{HDMI}", "{HDMI}"]}}')
        self.assertEqual(Config.load(path).priority, [HDMI])


class SinkDescriptionTests(unittest.TestCase):
    def test_uses_description(self):
        self.assertEqual(sink_description({"name": BT, "description": "WH-1000XM5"}), "WH-1000XM5")

    def test_null_description_falls_back_to_other_properties(self):
        item = {"name": BT, "description": "(null)", "properties": {"device.alias": "(null)", "node.nick": "Headset"}}
        self.assertEqual(sink_description(item), "Headset")

    def test_falls_back_to_technical_name(self):
        for item in (
            {"name": BT, "description": "(null)", "properties": {"device.alias": "(null)"}},
            {"name": BT, "description": "  "},
            {"name": BT},
        ):
            self.assertEqual(sink_description(item), BT)


class AutostartTests(unittest.TestCase):
    def test_exec_quotes_paths_with_spaces(self):
        line = autostart_exec(Path("/home/a b/audio-output-selector"), "/usr/bin/python3")
        self.assertEqual(line, '"/usr/bin/python3" "/home/a b/audio-output-selector" --background')


if __name__ == "__main__":
    unittest.main()
