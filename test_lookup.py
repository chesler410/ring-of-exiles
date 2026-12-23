"""Run: python -m unittest   (from this folder). Uses made-up gems. The last class needs Path of Building 2 and is skipped without it."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import core
import item_check
import lookup


def effect(name, types=(), text="", lines=(), support=False, **more):
    """One part of a gem, as pob/lookup.lua writes it."""
    return {"id": name.replace(" ", ""), "name": name, "description": text, "support": support, "active": not support, "types": list(types),
            "minion_types": [], "weapons": [], "require": [], "exclude": [], "add": [], "ignore_minion": False, "no_support": False,
            "levels": [{"level": 1, "needs": 0, "cost": "4 Mana", "damage": 0.65}, {"level": 2, "needs": 3, "cost": "5 Mana"},
                       {"level": 3, "needs": 6, "cost": "6 Mana", "damage": 1.2}],
            "parts": [{"label": name, "text": [list(lines)] * 3, "damage": [False] * 3, "crit": [False] * 3}], **more}


def gem(name, *effects, tags=(), tier=1, colour=1, **more):
    main = effects[0]
    return {"id": "Metadata/" + name.replace(" ", ""), "name": name, "type": "Support" if main["support"] else "Attack", "tags": ", ".join(tags),
            "tag_ids": list(tags), "tier": tier, "main": main["id"], "support": main["support"], "colour": colour,
            "attributes": {"str": 100, "dex": 0, "int": 0}, "families": [], "lineage": False, "legacy": False, "hidden": False,
            "from_item": False, "from_tree": False, "effects": list(effects), **more}


def support(name, require=(), exclude=(), text="", **more):
    rules = {k: more.pop(k) for k in ("add", "ignore_minion") if k in more}
    return gem(name, effect(name, text=text, support=True, require=list(require), exclude=list(exclude), **rules), **more)


SWORD = {"weapons": ["One Hand Sword"]}
GEMS = [
    gem("Leaping Cut", effect("Leaping Cut", ["Attack", "Melee"], "Holding down the Skill places you in Calm Stance.", **SWORD),
        effect("Calm Stance", ["Stance"], "Stand very still."), tags=["attack", "sword", "melee"]),
    gem("Spinning Cut", effect("Spinning Cut", ["Attack", "Melee", "Area"], "Slash around you. If used from Calm Stance, slash twice.",
                               **SWORD), tags=["attack", "sword", "area"], tier=3),
    gem("Quick Step", effect("Quick Step", ["Travel"], "Step aside. Can be used in Calm Stance without breaking it."), tags=["travel"]),
    gem("Cold Dart", effect("Cold Dart", ["Spell", "Projectile"], "Grants you a Fury Charge on Hit.", ["Deals 5 to 8 Cold Damage"]),
        tags=["spell", "cold"]),
    gem("Big Swing", effect("Big Swing", ["Attack"], "Consumes a Fury Charge to hit harder."), tags=["attack"]),
    gem("Big Swing", effect("Big Swing Relic", ["Attack"], "Hit harder."), tags=["attack"], tier=0, from_item=True),
    support("More Bounces I", ["Projectile"], text="Supports Projectile Skills."),
    support("Wide Arc", ["Area"], ["Travel"]),
    support("Still Mind", ["Stance"], text="Supports Skills which place you in Calm Stance."),
    support("Old Trick", legacy=True, tier=0),
]


def data():
    return lookup.prepare({"state": "x", "source": {"name": "Made up", "version": "1"}, "gems": json.loads(json.dumps(GEMS))})


class Rules(unittest.TestCase):
    """The support rules, on their own."""

    def fits(self, types, require=(), exclude=(), minion=(), **more):
        skill = effect("Skill", types, minion_types=list(minion))
        return lookup.fits(support("Support", require, exclude, **more), gem("Skill", skill))[0]

    def test_any_needed_type_is_enough(self):
        self.assertTrue(self.fits(["Attack"], ["Spell", "Attack"]))
        self.assertFalse(self.fits(["Attack"], ["Spell", "Projectile"]))
        self.assertTrue(self.fits(["Attack"]))  # no rule at all

    def test_an_unwanted_type_wins_over_a_needed_one(self):
        self.assertFalse(self.fits(["Attack", "Channel"], ["Attack"], ["Channel"]))

    def test_and_or_and_not_come_after_what_they_join(self):
        melee_area = ["Melee", "Area", "AND"]
        self.assertFalse(self.fits(["Melee"], melee_area))
        self.assertTrue(self.fits(["Melee", "Area"], melee_area))
        either = ["Attack", "Warcry", "OR", "Hit", "AND"]
        self.assertTrue(self.fits(["Warcry", "Hit"], either))
        self.assertFalse(self.fits(["Warcry", "Attack"], either))
        self.assertTrue(self.fits(["Attack"], ["Spell", "NOT"]))
        self.assertFalse(self.fits(["Attack", "Triggered"], ["Attack", "Triggered", "NOT", "AND"]))
        self.assertTrue(self.fits(["Spell"], ["Attack", "Triggered", "NOT", "AND", "Spell"]))  # what is left over is another way in

    def test_minion_types_count_as_needed_ones_but_never_as_unwanted(self):
        self.assertTrue(self.fits(["Minion"], ["Attack"], minion=["Attack"]))
        self.assertFalse(self.fits(["Minion"], ["Attack"], minion=["Attack"], ignore_minion=True))
        self.assertTrue(self.fits(["Minion"], ["Minion"], ["Attack"], minion=["Attack"]))

    def test_a_skill_that_takes_no_supports(self):
        skill = gem("Skill", effect("Skill", ["Attack"], no_support=True))
        self.assertEqual(lookup.fits(support("Support"), skill), (False, "This skill cannot be supported."))

    def test_one_part_of_a_gem_is_enough_and_the_part_is_named(self):
        skill = gem("Cut", effect("Cut", ["Attack"]), effect("Calm Stance", ["Stance"]))
        good, why = lookup.fits(support("Support", ["Stance"]), skill)
        self.assertTrue(good)
        self.assertIn("Calm Stance part", why)

    def test_a_gems_own_support_part_adds_its_types(self):
        own = effect("Own", support=True, require=["Curse"], add=["Aura"])
        self.assertTrue(lookup.fits(support("Support", ["Aura"]), gem("Skill", effect("Skill", ["Curse"]), own))[0])
        self.assertFalse(lookup.fits(support("Support", ["Aura"]), gem("Skill", effect("Skill", ["Attack"]), own))[0])

    def test_the_reason_is_in_words(self):
        why = lookup.fits(support("Support", ["SkillConsumesShock", "Area", "OR"]), gem("Skill", effect("Skill", ["Attack"])))[1]
        self.assertIn("(skill consumes shock or area)", why)


class Questions(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(lookup, "load", side_effect=data)
        patch.start()
        self.addCleanup(patch.stop)

    def names(self, answer):
        json.dumps(answer)
        return {s["id"]: [x["name"] for x in s["items"]] for s in answer["sections"]}

    def test_a_mechanic_is_split_into_who_gives_it_and_who_uses_it(self):
        found = lookup.ask("calm stance")
        self.assertEqual(self.names(found), {"gives": ["Leaping Cut"], "uses": ["Spinning Cut"], "works": ["Still Mind"], "mentions": ["Quick Step"]})
        self.assertEqual(found["sections"][1]["items"][0]["why"], "If used from Calm Stance, slash twice.")
        self.assertEqual(found["source"]["version"], "1")

    def test_what_gives_and_what_uses(self):
        self.assertEqual(self.names(lookup.ask("What gives fury charges?")), {"gives": ["Cold Dart"]})
        self.assertEqual(self.names(lookup.ask("what consumes a fury charge")), {"uses": ["Big Swing"]})

    def test_supports_for_a_skill(self):
        for question in ("supports for spinning cut", "Which supports work with Spinning Cut?", "spinning cut supports"):
            found = lookup.ask(question)
            self.assertEqual((found["kind"], self.names(found)), ("supports", {"fits": ["Wide Arc"], "other": ["Old Trick"]}), question)

    def test_does_this_support_fit(self):
        found = lookup.ask("can more bounces support cold dart")
        self.assertEqual((found["kind"], found["fits"]), ("fit", True))
        found = lookup.ask("does more bounces work with big swing")
        self.assertFalse(found["fits"])
        self.assertIn("projectile", found["answer"])

    def test_one_gem_with_its_levels(self):
        found = lookup.ask("spinning cut", level=4)["gem"]
        self.assertEqual((found["tier"], found["from_level"], found["usable"], found["how"]), (3, 6, 2, "uncut"))
        self.assertEqual([x["cost"] for x in found["levels"]], ["4 Mana", "5 Mana", "6 Mana"])
        # A level the data has no number for does 100%.
        self.assertEqual([x["parts"][0]["damage_percent"] for x in found["levels"]], [65, 100, 120])
        self.assertEqual(lookup.ask("cold dart")["gem"]["levels"][0]["parts"][0]["damage_text"], ["Deals 5 to 8 Cold Damage"])

    def test_the_gem_a_player_can_make_comes_first(self):
        found = lookup.ask("big swing")
        self.assertEqual((found["gem"]["how"], self.names(found)["same"]), ("uncut", ["Big Swing"]))

    def test_filters_in_words_and_as_options(self):
        self.assertEqual(self.names(lookup.ask("sword skills")), {"list": ["Leaping Cut", "Spinning Cut"]})
        self.assertEqual(self.names(lookup.ask("sword skills i can use at level 2")), {"list": ["Leaping Cut"]})
        self.assertEqual(self.names(lookup.ask(weapon="sword", tag="area")), {"list": ["Spinning Cut"]})
        self.assertEqual(self.names(lookup.ask("calm stance", weapon="sword", level=2)), {"gives": ["Leaping Cut"]})
        for wrong in ({"weapon": "spoon"}, {"tag": "tasty"}, {"kind": "both"}):
            with self.assertRaises(core.BuildError):
                lookup.ask("", **wrong)

    def test_no_answer_is_said_and_never_guessed(self):
        found = lookup.ask("how do I beat the last boss")
        self.assertEqual((found["kind"], found["answer"], found["gem"], found["sections"]), ("nothing", lookup.NOTHING, None, []))
        found = lookup.ask("spining cut")  # only a hint about spelling
        self.assertEqual((found["kind"], found["near"]), ("nothing", ["Spinning Cut"]))
        with self.assertRaises(core.BuildError):
            lookup.ask("  ")

    def test_loose_matches_say_so(self):
        found = lookup.ask("fury hit harder")
        self.assertEqual(self.names(found), {"words": ["Big Swing"]})
        self.assertIn("No gem says", found["answer"])


class Wording(unittest.TestCase):
    def test_the_nearest_word_decides(self):
        for line, kind in (("Consumes Parried to grant you a Fury Charge.", "gives"), ("Consume your Rage to gain Fury Charges.", "gives"),
                           ("When you gain a Fury Charge, explode.", "uses"), ("Gain Cold Damage if a Fury Charge was Consumed", "uses"),
                           ("Cannot generate Fury Charges", "mentions"), ("Grants Rage when you spend Fury Charges", "uses"),
                           ("Requires a Fury Charge to use.", "uses"), ("+1 to maximum Fury Charges", "mentions"), ("Hits hard.", None)):
            self.assertEqual(lookup.role(line, "fury charge"), kind, line)


class Keeping(unittest.TestCase):
    """The cache follows the files it was made from."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.install = Path(folder.name) / "pob"
        (self.install / "Data" / "Skills").mkdir(parents=True)
        for name, text in (("Launch.lua", ""), ("Data/Gems.lua", "a"), ("changelog.txt", "VERSION[beta][2026/01/02]\n"),
                           ("manifest.xml", '<PoBVersion>\n<Version branch="beta" number="9.8.7"/>')):
            (self.install / name).write_text(text)
        self.calculate = mock.Mock(side_effect=lambda *_: {"gems": json.loads(json.dumps(GEMS))})
        for patch in (mock.patch.object(item_check, "INSTALL", self.install), mock.patch.object(item_check, "calculate", self.calculate),
                      mock.patch.object(lookup, "CACHE", Path(folder.name) / "cache" / "x.json"), mock.patch.dict(lookup.KEPT, clear=True)):
            patch.start()
            self.addCleanup(patch.stop)

    def test_it_is_read_once_until_path_of_building_changes(self):
        self.assertEqual((lookup.load()["source"]["version"], lookup.load()["source"]["released"]), ("9.8.7", "2026-01-02"))
        lookup.KEPT.clear()  # a new start reads the file
        lookup.load()
        self.assertEqual(self.calculate.call_count, 1)
        (self.install / "Data" / "Gems.lua").write_text("changed")
        lookup.load()
        self.assertEqual(self.calculate.call_count, 2)

    def test_it_says_when_path_of_building_is_missing(self):
        (self.install / "Launch.lua").unlink()
        with self.assertRaisesRegex(core.BuildError, "not installed"):
            lookup.ask("anything")


@unittest.skipUnless((item_check.INSTALL / "Launch.lua").exists(), "Path of Building 2 is not installed")
class Installed(unittest.TestCase):
    def test_every_skill_takes_the_same_supports_as_in_path_of_building(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(lookup, "CACHE", Path(folder) / "x.json"):
            gems = lookup.load()["gems"]
        theirs = item_check.calculate("lookup.lua", "<PathOfBuilding2/>", "check")
        self.assertGreater(len(theirs), 100)
        for skill in gems:
            if not skill["support"]:
                self.assertEqual({s["id"] for s, _ in lookup.supports_for(skill, gems)}, set(theirs[skill["id"]]), skill["name"])


if __name__ == "__main__":
    unittest.main()
