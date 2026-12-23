"""Run: python -m unittest   (from this folder). Uses made-up gems and results. The last class needs Path of Building 2 and is skipped without it."""
import json
import re
import unittest
from unittest import mock

import core
import item_check
import lookup
import suggest
import test_lookup

LEAP, SPIN = "Metadata/LeapingCut", "Metadata/SpinningCut"


def part(dps, cost=9, **other):
    return {"label": "Hit", "dps": dps, "hit": dps, "cost": cost, "other": other}


def tried(name, dps, cost=9, uncounted=(), **other):
    return {"id": "Metadata/" + name, "uncounted": list(uncounted), "parts": [part(dps, cost, **other)]}


def skill(gem_id, tries=(), picks=(), **more):
    """One skill as pob/supports.lua writes it: 100 damage, and an area of 1."""
    return {"id": gem_id, "name": "", "level": 1, "from_item": False, "added": False, "open": 2, "supports": [], "parts": [part(100, area=1)],
            "tries": list(tries), "picks": list(picks), **more}


class Now(unittest.TestCase):
    def setUp(self):
        self.calculate = mock.Mock()
        for patch in (mock.patch.object(lookup, "load", side_effect=test_lookup.data), mock.patch.object(item_check, "calculate", self.calculate)):
            patch.start()
            self.addCleanup(patch.stop)

    def now(self, *skills, **options):
        """The answer, and what the calculator was asked."""
        self.calculate.return_value = {"character": 2, "mana": 50, "str": 11, "dex": 11, "int": 7, "enemy": 2, "tried": 1,
                                       "used": {"str": 5, "dex": 0, "int": 0}, "skills": list(skills)}
        found = suggest.now("save", **options)
        json.dumps(found)
        return found, json.loads(self.calculate.call_args[0][2])

    def more(self, *tries, **options):
        return self.now(skill(SPIN, tries, **options))[0]["skills"][0]["more"]

    def test_a_gain_that_cannot_be_calculated_is_null_and_never_zero(self):
        more = self.more(tried("WideArc", 100, area=2), tried("StillMind", 100, uncounted=["Hits  Bounce"]), tried("MoreBouncesI", 137))
        self.assertEqual([(x["name"], x["gain"]) for x in more], [("More Bounces I", 0.37), ("Wide Arc", None), ("Still Mind", None)])
        self.assertEqual(more[1]["changes"], {"area": {"before": 1, "after": 2}})
        self.assertIn("cannot calculate this: Hits Bounce", more[2]["note"])
        self.assertIsNone(more[0]["note"])

    def test_a_skill_without_damage_has_no_gains(self):
        self.assertIsNone(self.more(tried("WideArc", 5), parts=[part(0)])[0]["gain"])

    def test_losses_come_last_and_a_partial_number_says_so(self):
        more = self.more(tried("WideArc", 80), tried("StillMind", 100), tried("MoreBouncesI", 120, uncounted=["Bounces"]))
        self.assertEqual([(x["name"], x["gain"]) for x in more], [("More Bounces I", 0.2), ("Still Mind", None), ("Wide Arc", -0.2)])
        self.assertIn("not in this number: Bounces", more[0]["note"])

    def test_a_pick_has_its_gain_after_the_earlier_ones(self):
        pick = {"id": "Metadata/WideArc", "gain": 0.12, "before": 9, "after": 11}
        found = self.now(skill(SPIN, [tried("WideArc", 130, 10), tried("StillMind", 100)], [pick]))[0]
        first = found["skills"][0]
        self.assertEqual([(x["name"], x["gain"], x["mana"], x["cost"], x["attribute"]) for x in first["picks"]],
                         [("Wide Arc", 0.12, {"before": 9, "after": 11}, 5, "Strength")])
        self.assertEqual([x["name"] for x in first["more"]], ["Still Mind"])
        self.assertEqual(first["uses_from_full"], 5)
        self.assertEqual(found["attributes"], {"used": {"str": 5, "dex": 0, "int": 0}, "have": {"str": 11, "dex": 11, "int": 7}})

    def test_a_skill_the_save_lacks_is_added_once(self):
        asked = self.now(skill(LEAP), add=["spinning cut", "leaping cut"], mine={"level": 2, "gems": [LEAP]})[1]
        self.assertEqual(asked["add"], [{"id": SPIN, "level": 3}])
        with self.assertRaisesRegex(core.BuildError, "no skill called spoon"):
            self.now(add=["spoon"])

    def test_the_support_level_is_that_of_the_best_one_in_use(self):
        self.assertEqual(self.now()[1]["tier"], 1)
        with mock.patch.dict(test_lookup.GEMS[7], tier=2):
            mine = {"level": 2, "gems": ["Metadata/WideArc", SPIN]}
            self.assertEqual(self.now(mine=mine)[1]["tier"], 2)
            self.assertEqual(self.now(mine=mine, tier=4)[1]["tier"], 4)
        for wrong in (0, 6, "2"):
            with self.assertRaises(core.BuildError):
                self.now(tier=wrong)

    def test_two_own_skills_that_work_together(self):
        found = self.now(skill(SPIN), skill("Metadata/QuickStep"), skill(LEAP), skill(LEAP))[0]["combos"]
        self.assertEqual([(x["steps"], x["through"], x["gain"]) for x in found], [(["Leaping Cut", "Spinning Cut"], "Calm Stance", None)])
        self.assertIn("slash twice", found[0]["why"])
        self.assertEqual(self.now(skill(SPIN))[0]["combos"], [])

    def test_words_in_nearly_every_gem_do_not_link_two_skills(self):
        gives = {"id": "a", "name": "A", "lines": ["Inflicts Exposure on [Enemy|Enemies]."]}
        uses = {"id": "b", "name": "B", "lines": ["Consumes [Enemy|Enemies]."]}
        with mock.patch.object(lookup, "roles_of", lambda g, _: {"gives": "x"} if g is gives else {"uses": "y"}), mock.patch.object(lookup, "KEYWORD", re.compile("Enemies")):
            self.assertEqual(suggest.combos([gives, uses]), [])

    def test_a_skill_from_an_item_gets_no_picks_but_counts_for_combos(self):
        found = self.now(skill(SPIN), skill(LEAP, from_item=True))[0]
        self.assertEqual(([x["name"] for x in found["skills"]], len(found["combos"])), (["Spinning Cut"], 1))


SAVE = """<PathOfBuilding2><Build level="2" targetVersion="0_1" className="Duelist" ascendClassName="None" mainSocketGroup="1" viewMode="TREE"/>
<Skills activeSkillSet="1"><SkillSet id="1"><Skill enabled="true" mainActiveSkill="1">
<Gem gemId="Metadata/Items/Gems/SkillGemBloodiedBlade" nameSpec="Bloodied Blade" skillId="ChannelledBloodiedBladePlayer" level="1" quality="0" enabled="true" count="1"/>
</Skill></SkillSet></Skills>
<Tree activeSpec="1"><Spec treeVersion="1_0" classInternalId="3" ascendClassId="0" nodes=""/></Tree>
<Items activeItemSet="1"><Item id="1">Rarity: NORMAL
Shortsword</Item><ItemSet id="1"><Slot name="Weapon 1" itemId="1"/></ItemSet></Items></PathOfBuilding2>"""


@unittest.skipUnless((item_check.INSTALL / "Launch.lua").exists(), "Path of Building 2 is not installed")
class Installed(unittest.TestCase):
    """A made-up new character. No exact damage here, because that changes with the game."""

    @classmethod
    def setUpClass(cls):
        wanted = {"tier": 1, "sockets": 2, "gain": suggest.GAIN, "add": [{"id": "Metadata/Items/Gems/SkillGemChargedSlash", "level": 1}]}
        cls.found = item_check.calculate("supports.lua", SAVE, json.dumps(wanted))
        cls.own = [x for x in cls.found["skills"] if not x["from_item"]]  # the sword brings a skill too

    def test_the_enemy_is_of_the_characters_own_level(self):
        self.assertEqual((self.found["character"], self.found["enemy"]), (2, 2))
        self.assertGreater(self.found["chance"], 90)

    def test_the_gems_tab_uses_a_fair_enemy_until_maps(self):
        chosen = SAVE.replace("<Items ", '<Config activeConfigSet="1"><ConfigSet id="1"><Input name="enemyLevel" number="40"/></ConfigSet></Config><Items ')
        later = SAVE.replace('level="2"', 'level="70"')
        low, own, high = (item_check.calculate("gems.lua", x)["enemy"] for x in (SAVE, chosen, later))
        self.assertEqual((low, own), (2, 40))  # the character's level, and the one the player set
        self.assertGreater(high, 70)

    def test_the_picks_fit_the_attributes(self):
        self.assertEqual([(x["added"], len(x["picks"])) for x in self.own], [(False, 2), (True, 2)])
        for name, used in self.found["used"].items():
            self.assertLessEqual(used, self.found[name])
        self.assertEqual(sum(self.found["used"].values()), 20)

    def test_no_support_makes_damage_negative(self):
        for one in self.own:
            self.assertGreater(len(one["tries"]), 20)
            for each in one["tries"]:
                self.assertGreaterEqual(min(p["dps"] for p in each["parts"]), 0, each["id"])


if __name__ == "__main__":
    unittest.main()
