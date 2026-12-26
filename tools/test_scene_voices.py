"""Tests for the engine-free scene voice logic (game/python-packages/scene_voices.py).
Run: python -m unittest tools/test_scene_voices.py"""

import pathlib
import random
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "game" / "python-packages"))

from scene_voices import (  # noqa: E402
    ShuffleBag, build_registry, choose_profile, parse_voice_path, pick_gap,
    pick_relative_volume, reconcile_actions, sandbox_voice_for, set_name,
)


class ParseTests(unittest.TestCase):
    def test_game_and_mod_paths(self):
        self.assertEqual(parse_voice_path("audio/voice/bright/moan-heavy-03.ogg"), ("bright", "moan-heavy", 3))
        self.assertEqual(parse_voice_path("mods/X/audio/voice/vixen/climax-12.ogg"), ("vixen", "climax", 12))

    def test_rejects(self):
        for path in ("audio/voice/bright/heavy.ogg", "audio/voice/CREDITS.txt", "audio/ui/collect.ogg",
                     "audio/voice/bright/moan-heavy-3.ogg"):
            self.assertIsNone(parse_voice_path(path), path)

    def test_registry_orders_by_index_and_merges_mods(self):
        registry = build_registry(["audio/voice/soft/gasp-10.ogg", "audio/voice/soft/gasp-02.ogg",
                                   "mods/M/audio/voice/soft/gasp-05.ogg", "audio/voice/soft/notes.txt"])
        self.assertEqual(registry["soft"]["gasp"], ["audio/voice/soft/gasp-02.ogg",
                                                    "mods/M/audio/voice/soft/gasp-05.ogg",
                                                    "audio/voice/soft/gasp-10.ogg"])

    def test_set_name(self):
        self.assertEqual(set_name("moan", "heavy"), "moan-heavy")
        self.assertEqual(set_name("climax", None), "climax")


class BagTests(unittest.TestCase):
    def test_every_item_once_per_round(self):
        bag = ShuffleBag(list("abcde"), random.Random(1))
        self.assertEqual(sorted(bag.next() for _ in range(5)), list("abcde"))

    def test_no_repeat_across_rounds(self):
        bag = ShuffleBag(list("abc"), random.Random(7))
        sequence = [bag.next() for _ in range(300)]
        self.assertTrue(all(a != b for a, b in zip(sequence, sequence[1:])))

    def test_empty_bag_gives_nothing(self):
        # a saved voice whose files are gone (renamed set, removed mod) must
        # not crash the voice tick
        self.assertIsNone(ShuffleBag([], random.Random(0)).next())

    def test_single_item_repeats(self):
        bag = ShuffleBag(["a"], random.Random(0))
        self.assertEqual([bag.next() for _ in range(3)], ["a", "a", "a"])


class PickTests(unittest.TestCase):
    def test_gap_ranges(self):
        rng = random.Random(3)
        self.assertTrue(all(2.5 <= pick_gap("soft", rng) <= 6.0 for _ in range(500)))
        self.assertTrue(all(0.8 <= pick_gap("heavy", rng) <= 3.0 for _ in range(500)))
        self.assertTrue(all(2.5 <= pick_gap("whatever", rng) <= 6.0 for _ in range(50)))

    def test_oral_gaps_are_short(self):
        # oral is one continuous act: seconds of silence read as drop-outs
        rng = random.Random(5)
        self.assertTrue(all(0.3 <= pick_gap("soft", rng, "oral") <= 1.2 for _ in range(500)))
        self.assertTrue(all(0.1 <= pick_gap("heavy", rng, "oral") <= 0.6 for _ in range(500)))
        self.assertTrue(all(2.5 <= pick_gap("soft", rng, "moan") <= 6.0 for _ in range(500)))
        self.assertTrue(all(2.5 <= pick_gap("soft", rng, "unknownkind") <= 6.0 for _ in range(50)))

    def test_volume_never_above_one(self):
        rng = random.Random(4)
        volumes = [pick_relative_volume(rng) for _ in range(500)]
        self.assertTrue(all(0.63 <= v <= 1.0 for v in volumes))
        self.assertLess(min(volumes), 0.7)      # the spread is really used


class ProfileTests(unittest.TestCase):
    def test_choice(self):
        self.assertEqual(choose_profile(None, []), (None, False))
        self.assertEqual(choose_profile("soft", ["soft"]), ("soft", True))
        self.assertEqual(choose_profile(("soft", "breathy"), []), ("soft", False))
        self.assertEqual(choose_profile(("soft", "breathy"), ["soft"]), ("breathy", False))
        self.assertEqual(choose_profile(("soft", "breathy"), ["soft", "breathy"]), ("soft", True))


class SandboxTests(unittest.TestCase):
    def test_defaults(self):
        self.assertIsNone(sandbox_voice_for("handjob", None))
        self.assertEqual(sandbox_voice_for("blowjob", None), ("oral", "heavy"))
        for position in ("missionary", "doggy", "cowgirl"):
            self.assertEqual(sandbox_voice_for(position, None), ("moan", "heavy"))

    def test_unknown_position_is_silent(self):
        self.assertIsNone(sandbox_voice_for("reverse_cowgirl", None))

    def test_map_overrides_defaults(self):
        voice_map = {"handjob": ("moan", "soft"), "blowjob": None}
        self.assertEqual(sandbox_voice_for("handjob", voice_map), ("moan", "soft"))
        self.assertIsNone(sandbox_voice_for("blowjob", voice_map))
        self.assertEqual(sandbox_voice_for("doggy", voice_map), ("moan", "heavy"))


class ReconcileTests(unittest.TestCase):
    WANTED = {"scene_voice_1": "bright/moan-heavy"}

    def test_idle_wanted_channel_rebuilds(self):
        self.assertEqual(reconcile_actions(self.WANTED, {}, ["scene_voice_1"], False, False), ([], ["scene_voice_1"]))

    def test_changed_set_rebuilds(self):
        self.assertEqual(reconcile_actions(self.WANTED, {"scene_voice_1": "bright/moan-soft"}, [], False, False),
                         ([], ["scene_voice_1"]))

    def test_unwanted_playing_channel_stops(self):
        self.assertEqual(reconcile_actions({}, {"scene_voice_2": "soft/oral-soft"}, [], False, False),
                         (["scene_voice_2"], []))

    def test_muted_or_skipping_never_rebuilds(self):
        self.assertEqual(reconcile_actions(self.WANTED, {}, ["scene_voice_1"], True, False)[1], [])
        self.assertEqual(reconcile_actions(self.WANTED, {}, ["scene_voice_1"], False, True)[1], [])

    def test_matching_and_busy_does_nothing(self):
        self.assertEqual(reconcile_actions(self.WANTED, dict(self.WANTED), [], False, False), ([], []))


if __name__ == "__main__":
    unittest.main()
