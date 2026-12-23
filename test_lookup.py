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

    def names(self, answer, *keys):
        json.dumps(answer)
        return {k: [x["name"] for x in answer[k]] for k in keys or ("enters", "stronger", "supports", "mentions") if answer[k]}

    def test_a_mechanic_is_split_into_who_gives_it_and_who_uses_it(self):
        found = lookup.ask("calm stance")
        self.assertEqual(self.names(found), {"enters": ["Leaping Cut"], "stronger": ["Spinning Cut"], "supports": ["Still Mind"], "mentions": ["Quick Step"]})
        self.assertEqual(found["stronger"][0]["why"], "If used from Calm Stance, slash twice.")
        self.assertEqual((found["kind"], found["meaning"], found["data"]["version"], found["character"]), ("keyword", "Stand very still.", "1", None))

    def test_a_type_alone_is_not_a_link_to_a_mechanic(self):
        with mock.patch.dict(GEMS[4]["effects"][0], types=["Attack", "CalmStance"]):
            self.assertNotIn("Big Swing", str(self.names(lookup.ask("calm stance"))))

    def test_what_gives_and_what_uses(self):
        self.assertEqual(self.names(lookup.ask("What gives fury charges?")), {"enters": ["Cold Dart"]})
        self.assertEqual(self.names(lookup.ask("what consumes a fury charge")), {"stronger": ["Big Swing"]})

    def test_supports_for_a_skill(self):
        for question in ("supports for spinning cut", "Which supports work with Spinning Cut?", "spinning cut supports"):
            found = lookup.ask(question)
            self.assertEqual((found["kind"], self.names(found, "others")), ("supports", {"others": ["Wide Arc", "Old Trick"]}), question)
        self.assertEqual((found["in_plan"], found["others_count"], found["attribute_total"]), ([], 2, []))

    def test_supports_of_the_plan_come_apart_with_what_they_ask_for(self):
        plan = {"Metadata/SpinningCut": {"from": 12, "supports": ["Metadata/WideArc", "Metadata/Unheard"]}}
        found = lookup.ask("supports for spinning cut", mine={"level": 3, "str": 4, "gems": []}, plan=plan)
        self.assertEqual(self.names(found, "in_plan", "others"), {"in_plan": ["Wide Arc"], "others": ["Old Trick"]})
        self.assertEqual(found["attribute_total"], [{"attribute": "Strength", "needs": 5, "have": 4}])
        self.assertEqual(found["skill"]["plan_from"], 12)

    def test_does_this_support_fit(self):
        found = lookup.ask("can more bounces support cold dart")
        self.assertEqual((found["kind"], found["fits"]), ("fit", True))
        found = lookup.ask("does more bounces work with big swing")
        self.assertFalse(found["fits"])
        self.assertIn("projectile", found["say"])

    def test_one_gem_with_its_levels(self):
        found = lookup.ask("spinning cut")
        self.assertEqual((found["kind"], found["tier"], found["from_level"], found["how"], found["weapons"]), ("skill", 3, 6, "uncut", ["One Hand Sword"]))
        self.assertEqual((found["summary"], found["needs"]["level"], found["spirit"], found["plan_from"]), ("Slash around you.", 6, None, None))
        self.assertEqual([x["cost"] for x in found["levels"]], ["4 Mana", "5 Mana", "6 Mana"])
        # A level the data has no number for does 100%.
        self.assertEqual([x["parts"][0]["damage_percent"] for x in found["levels"]], [65, 100, 120])
        found = lookup.ask("cold dart")
        self.assertEqual(found["effects"], ["Deals 5 to 8 Cold Damage"])
        self.assertEqual(found["levels"][0]["parts"][0]["damage_text"], ["Deals 5 to 8 Cold Damage"])

    def test_the_gem_a_player_can_make_comes_first(self):
        found = lookup.ask("big swing")
        self.assertEqual((found["how"], [x["how"] for x in found["same_name"]]), ("uncut", ["item"]))

    def test_the_status_follows_the_character(self):
        def say(name, **more):
            mine = {"level": 9, "str": 99, "dex": 99, "int": 99, "spirit": 0, "gems": [], "weapons": ["One Hand Sword"], **more}
            return [x["type"] for x in lookup.ask(name, mine=mine)["status"]]
        self.assertEqual(say("spinning cut"), ["now"])
        self.assertEqual(say("spinning cut", level=5), ["later"])
        self.assertEqual(say("spinning cut", weapons=["Bow"]), ["later"])
        self.assertEqual(say("spinning cut", weapons=None), ["now"])  # not known, so not held against it
        self.assertEqual(say("spinning cut", str=0), ["later"])
        self.assertEqual(say("spinning cut", gems=["Metadata/SpinningCut"]), ["have"])
        self.assertEqual(lookup.ask("spinning cut")["status"], [])  # nothing is known about the player
        with mock.patch.dict(GEMS[1]["effects"][0]["levels"][0], spirit=30):
            found = lookup.ask("spinning cut", mine={"level": 9, "str": 99, "spirit": 5, "gems": [], "weapons": None})
        self.assertEqual(found["status"], [{"type": "later", "text": "Not yet: needs 30 Spirit, you have 5"}])

    def test_filters_in_words_and_as_options(self):
        self.assertEqual(self.names(lookup.ask("sword skills"), "gems"), {"gems": ["Leaping Cut", "Spinning Cut"]})
        self.assertEqual(self.names(lookup.ask("sword skills i can use at level 2"), "gems"), {"gems": ["Leaping Cut"]})
        self.assertEqual(self.names(lookup.ask(weapon="sword", tag="area"), "gems"), {"gems": ["Spinning Cut"]})
        self.assertEqual(self.names(lookup.ask("calm stance", weapon="sword", level=2)), {"enters": ["Leaping Cut"]})
        for wrong in ({"weapon": "spoon"}, {"tag": "tasty"}, {"kind": "both"}):
            with self.assertRaises(core.BuildError):
                lookup.ask("", **wrong)

    def test_no_answer_is_said_and_never_guessed(self):
        found = lookup.ask("how do I beat the last boss")
        self.assertEqual((found["kind"], found["say"], found["suggestion"]), ("none", lookup.NOTHING, None))
        for typed, meant in (("spining cut", "Spinning Cut"), ("clam stanse", "Calm Stance")):  # only a hint about spelling
            found = lookup.ask(typed)
            self.assertEqual((found["kind"], found["query"], found["suggestion"]), ("none", typed, meant))
        with self.assertRaises(core.BuildError):
            lookup.ask("  ")

    def test_a_name_inside_a_longer_question_is_answered(self):
        found = lookup.ask("what does big swing do for my friend")
        self.assertEqual((found["kind"], found["title"]), ("skill", "Big Swing"))
        self.assertEqual(lookup.ask("my friend has bigger swings")["kind"], "none")
        self.assertEqual(lookup.ask("best skill for a new friend")["kind"], "none")

    def test_loose_matches_say_so(self):
        found = lookup.ask("fury hit harder")
        self.assertEqual((self.names(found), found["loose"]), ({"mentions": ["Big Swing"]}, True))
        self.assertIn("No gem says", found["say"])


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
