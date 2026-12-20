"""Run: python -m unittest   (from this folder). The last class needs Path of Building 2 and is skipped without it."""
import json
import unittest
from unittest import mock

import core
import item_check
import worn

RING = "Item Class: Rings\nRarity: Rare\nTest Loop\nSapphire Ring\n--------\nItem Level: 60\n--------\n" \
       "+25%% to Cold Resistance (implicit)\n--------\n+%d to maximum Life"
STAFF = "Item Class: Staves\nRarity: Normal\nAshen Staff\n--------\nItem Level: 10"
FOCUS = "Item Class: Foci\nRarity: Normal\nTwig Focus\n--------\nItem Level: 10"
WAND = "Item Class: Wands\nRarity: Normal\nWithered Wand\n--------\nItem Level: 10"
SAVE = """<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding2><Build level="60" targetVersion="0_1" className="Witch" ascendClassName="None" mainSocketGroup="1" viewMode="ITEMS"/>
</PathOfBuilding2>"""


class Entries(unittest.TestCase):
    def test_the_same_slot_is_replaced_and_others_stay(self):
        first = worn.add([], "Ring 1", RING % 10, 100)
        both = worn.add(first, "Ring 2", RING % 20, 110)
        again = worn.add(both, "Ring 1", RING % 30, 120)
        self.assertEqual([(x["slot"], x["when"]) for x in again], [("Ring 2", 110), ("Ring 1", 120)])
        self.assertIn("+30 to", again[1]["item"])
        self.assertEqual(len(first), 1)

    def test_undo_takes_back_one_or_all(self):
        both = worn.add(worn.add([], "Ring 1", RING % 10, 1), "Belt", RING % 20, 2)
        self.assertEqual([x["slot"] for x in worn.remove(both, "Belt")], ["Ring 1"])
        self.assertEqual(worn.remove(both), [])

    def test_a_newer_save_wins(self):
        both = worn.add(worn.add([], "Ring 1", RING % 10, 100), "Belt", RING % 20, 200)
        self.assertEqual([x["slot"] for x in worn.current(both, 150)], ["Belt"])
        self.assertEqual(worn.current(both, 200), [])
        self.assertEqual(worn.current(both, 50), both)

    def test_bad_input_gets_a_plain_sentence(self):
        for slot, item in (("Ring 1", "hello"), ("Ring 1", "Rarity: RARE\n" + "x" * 20_001), ("Pocket", RING % 1), (None, RING % 1),
                           ("Ring 1", None), ("Ring 1", "Rarity: Rare\nSapphire Ring\n--------\nUnidentified")):
            with self.assertRaises(core.BuildError):
                worn.add([], slot, item, 1)

    def test_nothing_worn_does_not_start_the_calculator(self):
        with mock.patch.object(item_check, "calculate") as calculate:
            self.assertEqual(worn.apply(SAVE, []), (SAVE, {}))
        calculate.assert_not_called()

    def test_the_weapon_goes_in_before_the_off_hand(self):
        entries = worn.add(worn.add([], "Weapon 2", FOCUS, 1), "Weapon 1", WAND, 2)
        with mock.patch.object(item_check, "calculate", return_value={"xml": "new", "stats": {"Life": 5}}) as calculate:
            self.assertEqual(worn.apply(SAVE, entries), ("new", {"Life": 5}))
        script, text, items = calculate.call_args[0]
        self.assertEqual((script, text), ("wear.lua", SAVE))
        self.assertEqual([x["slot"] for x in json.loads(items)], ["Weapon 1", "Weapon 2"])


@unittest.skipUnless((item_check.INSTALL / "Launch.lua").exists(), "Path of Building 2 is not installed")
class Calculated(unittest.TestCase):
    """Uses the installed calculator and a made-up, empty level 60 Witch."""

    def wear(self, *pairs, save=SAVE):
        entries = []
        for number, (slot, item) in enumerate(pairs):
            entries = worn.add(entries, slot, item, number)
        return worn.apply(save, entries)

    def test_worn_items_change_the_totals_and_can_be_stacked(self):
        base = item_check.calculate("stats.lua", SAVE)
        text, stats = self.wear(("Ring 2", RING % 50), ("Ring 1", RING % 30))
        self.assertEqual(stats["ColdResist"] - base["ColdResist"], 50)
        self.assertGreater(stats["Life"], base["Life"])
        again = item_check.calculate("stats.lua", text)
        self.assertEqual(again, stats)
        _, more = self.wear(("Ring 1", RING % 70), save=text)
        self.assertGreater(more["Life"], stats["Life"])
        self.assertEqual(more["ColdResist"], stats["ColdResist"])

    def test_a_two_handed_weapon_empties_the_off_hand(self):
        def hands(text):
            return set(core.parse_pob(text, {"passives": {}, "gems": {}, "bases": {}})["gear"])
        text, _ = self.wear(("Weapon 2", FOCUS), ("Weapon 1", WAND))
        self.assertEqual(hands(text), {"Weapon1", "Offhand1"})
        self.assertEqual(hands(self.wear(("Weapon 1", STAFF), save=text)[0]), {"Weapon1"})

    def test_what_does_not_fit_gets_a_plain_sentence(self):
        for slot, item, words in (("Helmet", RING % 5, "does not fit"), ("Ring 1", "Rarity: Rare\nNo Such\nThing", "does not recognise")):
            with self.assertRaisesRegex(core.BuildError, words):
                self.wear((slot, item))


if __name__ == "__main__":
    unittest.main()
