import itertools
import tempfile
import unittest
from pathlib import Path

import make_sounds as ms

NAMES = ["good", "good2", "upgrade", "upgrade2", "great", "great2", "jackpot", "jackpot2"]
LONGEST = {"good": 0.7, "upgrade": 1.1, "great": 1.6, "jackpot": 2.5}


def kind(name):
    return name.rstrip("2")


class Sounds(unittest.TestCase):
    """The WAV originals are not in the repo, so a fresh download renders them first. The MP3 files ship."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.files = {name: ms.OUT / f"roe_{name}.wav" for name in NAMES}
        for name, path in cls.files.items():
            if not path.exists():
                ms.write(name, Path(folder.name))
                cls.files[name] = Path(folder.name) / path.name
        cls.facts = {name: ms.measure(path) for name, path in cls.files.items()}

    def test_every_sound_ships_as_mp3(self):
        self.assertEqual(sorted(ms.SOUNDS), sorted(NAMES))
        for name in NAMES:
            mp3 = (ms.OUT / f"roe_{name}.mp3").read_bytes()
            self.assertTrue(mp3[:3] == b"ID3" or mp3[0] == 0xFF and mp3[1] & 0xE0 == 0xE0, name)

    def test_format(self):
        for name, f in self.facts.items():
            self.assertEqual((f["rate"], f["bits"], f["channels"]), (44100, 16, 2), name)

    def test_short_enough(self):
        for name, f in self.facts.items():
            self.assertLess(f["seconds"], LONGEST[kind(name)], name)

    def test_no_clipping_no_dc_and_headroom(self):
        for name, f in self.facts.items():
            self.assertEqual(f["clipped"], 0, name)
            self.assertLessEqual(f["peak_db"], -2.9, name)
            self.assertGreaterEqual(f["peak_db"], -8, name)
            self.assertLess(abs(f["dc"]), 0.001, name)

    def test_starts_fast_and_ends_silent(self):
        for name, f in self.facts.items():
            self.assertLess(f["onset"], 0.03, name)
            self.assertLess(f["end_db"], -60, name)

    def test_better_drops_are_louder_and_longer(self):
        for low, high in (("good", "upgrade"), ("upgrade", "great"), ("great", "jackpot")):
            for a, b in itertools.product((low, low + "2"), (high, high + "2")):
                self.assertGreater(self.facts[b]["loud_db"], self.facts[a]["loud_db"] + 0.8, (a, b))
                self.assertGreater(self.facts[b]["seconds"], self.facts[a]["seconds"] + 0.1, (a, b))

    def test_energy_sits_where_it_is_heard(self):
        for name, f in self.facts.items():
            self.assertTrue(700 < f["centroid"] < 4000, (name, f["centroid"]))

    def test_distinct(self):
        for a, b in itertools.combinations(NAMES, 2):
            self.assertLess(ms.likeness(self.files[a], self.files[b]), 0.9, (a, b))
        self.assertGreater(ms.likeness(self.files["good"], self.files["good"]), 0.999)

    def test_files_match_the_generator(self):
        """One step of tolerance, because the last digit of a sine can differ between systems."""
        with tempfile.TemporaryDirectory() as folder:
            for name in ("good", "upgrade2"):
                fresh = ms.read(ms.write(name, Path(folder)))[0]
                shipped = ms.read(self.files[name])[0]
                self.assertEqual(len(fresh), len(shipped))
                self.assertLessEqual(max(abs(a - b) for a, b in zip(fresh, shipped)), 1)

    def test_filter_line_cannot_break_the_filter(self):
        self.assertEqual(ms.filter_line("jackpot"), 'CustomAlertSoundOptional "roe_jackpot.mp3" 300')
        with self.assertRaises(KeyError):
            ms.filter_line("nope")
        with self.assertRaises(ValueError):
            ms.filter_line("good", 301)


if __name__ == "__main__":
    unittest.main()
