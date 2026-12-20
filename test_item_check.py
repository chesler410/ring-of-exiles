"""Run: python -m unittest   (from this folder). Uses made-up data and never starts Path of Building."""
import copy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import assess
import core
import item_check

BEFORE = {"Life": 1200, "EnergyShield": 800, "Mana": 700, "ManaRegenRecovery": 40, "ChaosResist": 20, "Armour": 5000, "Evasion": 1000,
          "SpiritUnreserved": 10}
IDENTITY = {"style": "spell", "layers": ["energy shield"], "resource": "mana", "no_chaos": False, "confidence": {"style": "sure"}}


def slot(damage=1000, **after):
    return {"slot": "Helmet", "before": BEFORE, "after": {**BEFORE, **after},
            "acts": [{"penalty": -60, **{f"{k}Resist": [50, 50] for k in ("Fire", "Cold", "Lightning")}}],
            "skills": [{"name": "Hit", "dps": [1000, damage], "perSecond": [140, 140]}]}


class Verdict(unittest.TestCase):
    def test_the_usual_weights_ignore_armour_evasion_and_spare_spirit(self):
        for change in ({"Armour": 0}, {"Evasion": 9000}, {"SpiritUnreserved": 90}):
            self.assertEqual(item_check.verdict(slot(**change)), {"call": "same", "gains": [], "costs": []})

    def test_weights_can_come_from_the_build(self):
        weights = {**item_check.WEIGHT, "armour": 10, "evasion": 10, "spirit": 15}
        for change, word in (({"Armour": 7000}, "armour"), ({"Evasion": 1500}, "evasion"), ({"SpiritUnreserved": 40}, "Spirit to spare")):
            found = item_check.verdict(slot(**change), weights)
            self.assertEqual((found["call"], found["gains"]), ("better", [word]))
        self.assertEqual(item_check.verdict(slot(Armour=3000), weights)["costs"], ["armour"])

    def test_a_missing_weight_counts_for_nothing(self):
        self.assertEqual(item_check.verdict(slot(damage=2000, Life=100, Armour=1), {"chaos": 3})["call"], "same")

    def test_spirit_that_switches_a_skill_off_is_still_worse(self):
        found = item_check.verdict(slot(Life=3000, SpiritUnreserved=-5), {"bulk": 25, "spirit": 15})
        self.assertEqual((found["call"], found["costs"].count("Spirit, so a skill would switch off")), ("worse", 1))
        self.assertNotIn("Spirit to spare", found["costs"])

    def test_a_melee_armour_build_and_a_caster_judge_the_same_item_differently(self):
        item = slot(Armour=7500, Mana=560)  # much more armour, a fifth less mana
        melee = assess.weights({**copy.deepcopy(IDENTITY), "style": "attack", "layers": ["armour"]})["item"]
        caster = assess.weights(copy.deepcopy(IDENTITY))["item"]
        self.assertEqual(item_check.verdict(item, melee)["call"], "better")
        self.assertEqual(item_check.verdict(item, caster)["call"], "worse")


class Calculator(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patch = mock.patch.object(item_check, "INSTALL", Path(folder.name))
        patch.start()
        self.addCleanup(patch.stop)

    def test_it_says_when_path_of_building_is_missing(self):
        with self.assertRaisesRegex(core.BuildError, "not installed"):
            item_check.calculate("stats.lua", "<x/>")

    def test_outside_windows_it_uses_luajit_and_says_what_is_missing(self):
        with mock.patch.object(item_check, "WINDOWS", False), mock.patch.dict("os.environ", {"ROE_LUAJIT": ""}):
            with mock.patch.object(item_check.shutil, "which", return_value="/usr/bin/luajit"):
                self.assertEqual(item_check.command("stats.lua"), ["/usr/bin/luajit", str(item_check.HOME / "stats.lua")])
            with mock.patch.object(item_check.shutil, "which", return_value=None), \
                    self.assertRaisesRegex(core.BuildError, "LuaJIT.*July 2026"):
                item_check.command("stats.lua")
        with mock.patch.object(item_check, "WINDOWS", False), mock.patch.dict("os.environ", {"ROE_LUAJIT": "/opt/luajit"}):
            self.assertEqual(item_check.command("stats.lua")[0], "/opt/luajit")

    def test_an_old_luajit_is_named_as_the_problem(self):
        (item_check.INSTALL / "Launch.lua").write_text("")
        failed = subprocess.CompletedProcess([], 1, b"", b"Modules/Main.lua:340: '=' expected near '+'")
        with mock.patch.object(item_check.subprocess, "run", return_value=failed), \
                mock.patch.object(item_check, "command", return_value=["luajit"]), \
                self.assertRaisesRegex(core.BuildError, "too old"):
            item_check.calculate("stats.lua", "<x/>")


if __name__ == "__main__":
    unittest.main()
