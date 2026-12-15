#!/usr/bin/env python3
"""Tests unitaires de sonos_buddy.py avec un faux module soco injecté dans sys.modules.

Aucun accès réseau réel : soco.discover() retourne des enceintes simulées.
"""

import io
import json
import os
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import sonos_buddy


class FakeGroup:
    def __init__(self, coordinator, members):
        self.coordinator = coordinator
        self.members = members


class FakePlayer:
    def __init__(self, name, volume=30, mute=False, play_state="PAUSED", track=None):
        self.player_name = name
        self.volume = volume
        self.mute = mute
        self.play_state = play_state
        self.group = FakeGroup(self, [self])
        self._track = track or {"title": "Titre test", "artist": "Artiste test"}
        self.calls = []

    def join(self, other):
        self.calls.append(("join", other.player_name))

    def unjoin(self):
        self.calls.append(("unjoin",))

    def play(self):
        self.calls.append(("play",))

    def pause(self):
        self.calls.append(("pause",))

    def set_volume(self, value):
        self.calls.append(("set_volume", value))
        self.volume = value

    def get_current_track_info(self):
        return self._track


def install_fake_soco(players):
    module = types.ModuleType("soco")
    module.discover = lambda: list(players)
    sys.modules["soco"] = module


class SonosMenuTest(unittest.TestCase):
    def setUp(self):
        self.salon = FakePlayer("Salon", volume=40, play_state="PLAYING")
        self.era = FakePlayer("Era 100", volume=40)
        self.cuisine = FakePlayer("Cuisine", volume=25, play_state="PAUSED")
        group = FakeGroup(self.salon, [self.salon, self.era])
        self.salon.group = group
        self.era.group = group
        self.players = [self.salon, self.era, self.cuisine]
        install_fake_soco(self.players)
        self.presets = [
            {"name": "Salon complet", "coordinator": "Salon", "members": ["Era 100"]}
        ]
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        presets_path = os.path.join(self._tmp.name, "presets.json")
        with open(presets_path, "w", encoding="utf-8") as fh:
            json.dump({"presets": self.presets}, fh)
        self._old_presets_file = sonos_buddy.PRESETS_FILE
        sonos_buddy.PRESETS_FILE = presets_path
        self.addCleanup(setattr, sonos_buddy, "PRESETS_FILE", self._old_presets_file)

    def tearDown(self):
        sys.modules.pop("soco", None)

    def test_menu_sections_and_states(self):
        menu = sonos_buddy.build_menu(self.players, self.presets)
        self.assertIn("3 enceinte(s)", menu)
        self.assertIn("1 groupe(s)", menu)
        self.assertIn("Salon complet", menu)
        self.assertIn("[x] Salon", menu)
        self.assertIn("(coordinateur)", menu)
        self.assertIn("[x] Era 100", menu)
        self.assertIn("groupe «Salon»", menu)
        self.assertIn("[ ] Cuisine", menu)
        self.assertIn("vol 40%", menu)
        self.assertIn("vol 25%", menu)
        self.assertIn("Titre test — Artiste test", menu)
        self.assertIn('param1="apply"', menu)
        self.assertIn('param1="playpause"', menu)
        self.assertIn('param1="vol"', menu)
        self.assertIn('param1="mute"', menu)
        self.assertIn('param1="ungroup"', menu)
        self.assertIn('param1="join"', menu)
        self.assertIn("refresh=true", menu)
        self.assertIn("terminal=false", menu)

    def test_menu_without_players(self):
        menu = sonos_buddy.build_menu([], [])
        self.assertIn("Aucune enceinte trouvée", menu)

    def test_discover_sorted_by_name(self):
        players = sonos_buddy.discover_players()
        self.assertEqual([p.player_name for p in players], ["Cuisine", "Era 100", "Salon"])

    def test_apply_preset_joins_members_to_coordinator(self):
        rc = sonos_buddy.cmd_apply(self.players, "Salon complet")
        self.assertEqual(rc, 0)
        self.assertIn(("join", "Salon"), self.era.calls)

    def test_apply_unknown_preset(self):
        self.assertEqual(sonos_buddy.cmd_apply(self.players, "Inconnu"), 1)

    def test_join(self):
        rc = sonos_buddy.cmd_join(self.players, "Salon", "Cuisine")
        self.assertEqual(rc, 0)
        self.assertIn(("join", "Salon"), self.cuisine.calls)

    def test_join_unknown_player(self):
        self.assertEqual(sonos_buddy.cmd_join(self.players, "Salon", "Inconnue"), 1)

    def test_ungroup(self):
        rc = sonos_buddy.cmd_ungroup(self.players, "Era 100")
        self.assertEqual(rc, 0)
        self.assertIn(("unjoin",), self.era.calls)

    def test_playpause_playing_pauses(self):
        sonos_buddy.cmd_playpause(self.players, "Salon")
        self.assertIn(("pause",), self.salon.calls)
        self.assertNotIn(("play",), self.salon.calls)

    def test_playpause_paused_plays(self):
        sonos_buddy.cmd_playpause(self.players, "Cuisine")
        self.assertIn(("play",), self.cuisine.calls)
        self.assertNotIn(("pause",), self.cuisine.calls)

    def test_vol_clamped_high(self):
        self.cuisine.volume = 95
        sonos_buddy.cmd_vol(self.players, "Cuisine", "10")
        self.assertIn(("set_volume", 100), self.cuisine.calls)

    def test_vol_clamped_low(self):
        self.cuisine.volume = 5
        sonos_buddy.cmd_vol(self.players, "Cuisine", "-10")
        self.assertIn(("set_volume", 0), self.cuisine.calls)

    def test_vol_normal(self):
        sonos_buddy.cmd_vol(self.players, "Cuisine", "10")
        self.assertIn(("set_volume", 35), self.cuisine.calls)

    def test_mute_toggle(self):
        self.assertFalse(self.cuisine.mute)
        sonos_buddy.cmd_mute(self.players, "Cuisine")
        self.assertTrue(self.cuisine.mute)
        sonos_buddy.cmd_mute(self.players, "Cuisine")
        self.assertFalse(self.cuisine.mute)

    def test_unknown_player_commands(self):
        self.assertEqual(sonos_buddy.cmd_ungroup(self.players, "Inconnue"), 1)
        self.assertEqual(sonos_buddy.cmd_playpause(self.players, "Inconnue"), 1)
        self.assertEqual(sonos_buddy.cmd_vol(self.players, "Inconnue", "5"), 1)
        self.assertEqual(sonos_buddy.cmd_mute(self.players, "Inconnue"), 1)

    def test_load_presets_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "presets.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"presets": self.presets}, fh)
            self.assertEqual(sonos_buddy.load_presets(path), self.presets)

    def test_load_presets_missing_or_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(sonos_buddy.load_presets(os.path.join(tmp, "absent.json")), [])
            bad = os.path.join(tmp, "bad.json")
            with open(bad, "w", encoding="utf-8") as fh:
                fh.write("{pas du json")
            self.assertEqual(sonos_buddy.load_presets(bad), [])

    def test_main_menu_mode_prints_menu(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = sonos_buddy.main(["sonos_buddy.py"])
        self.assertEqual(rc, 0)
        self.assertIn("enceinte(s)", out.getvalue())

    def test_main_bad_usage(self):
        self.assertEqual(sonos_buddy.main(["sonos_buddy.py", "bidule"]), 2)
        self.assertEqual(sonos_buddy.main(["sonos_buddy.py", "vol", "Salon"]), 2)
        self.assertEqual(sonos_buddy.main(["sonos_buddy.py", "join", "Salon"]), 2)

    def test_main_vol_command_end_to_end(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = sonos_buddy.main(["sonos_buddy.py", "vol", "Cuisine", "10"])
        self.assertEqual(rc, 0)
        self.assertIn(("set_volume", 35), self.cuisine.calls)

    def test_action_escapes_quotes_and_backslashes(self):
        item = sonos_buddy.action("test", 'Nom "Salon" \\ spécial')
        self.assertIn('param1="Nom \\"Salon\\" \\\\ spécial"', item)

    def test_menu_without_players_has_no_phantom_param(self):
        menu = sonos_buddy.build_menu([], [])
        self.assertIn("Relancer la découverte", menu)
        self.assertNotIn('param1="refresh"', menu)

    def test_main_vol_invalid_delta_returns_usage(self):
        self.assertEqual(sonos_buddy.main(["sonos_buddy.py", "vol", "Cuisine", "abc"]), 2)

    def test_apply_partial_returns_error(self):
        presets_path = sonos_buddy.PRESETS_FILE
        with open(presets_path, "w", encoding="utf-8") as fh:
            json.dump({"presets": [
                {"name": "Partiel", "coordinator": "Salon", "members": ["Era 100", "Inconnue"]}
            ]}, fh)
        rc = sonos_buddy.cmd_apply(self.players, "Partiel")
        self.assertEqual(rc, 1)
        self.assertIn(("join", "Salon"), self.era.calls)


if __name__ == "__main__":
    unittest.main()
