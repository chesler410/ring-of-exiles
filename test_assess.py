"""Run: python -m unittest   (from this folder). Made-up plans for very different builds. Needs no game files."""
import copy
import unittest
from unittest import mock

import assess
import core


def gem(name, tags, support=False, **more):
    return {"name": name, "support": support, "tags": tags.split(), **more}


GEMS = {
    "SkillGemFrostWall": gem("Frost Wall", "spell area cold duration", req={"int": 100}),
    "SkillGemEssenceDrain": gem("Essence Drain", "spell projectile chaos duration"),
    "SkillGemContagion": gem("Contagion", "spell area chaos duration"),
    "SkillGemSpark": gem("Spark", "spell projectile lightning"),
    "SkillGemDespair": gem("Despair", "spell area chaos curse"),
    "SkillGemChains": gem("Temporal Chains", "spell area curse"),
    "SkillGemBlasphemy": gem("Blasphemy", "buff persistent area aura meta", per_curse=60),
    "SkillGemHerald": gem("Herald of Ice", "attack buff persistent cold herald", spirit=[30]),
    "SkillGemLightningArrow": gem("Lightning Arrow", "attack projectile area lightning", req={"dex": 100}),
    "SkillGemBoneshatter": gem("Boneshatter", "attack melee strike area", req={"str": 100}),
    "SkillGemGrenade": gem("Explosive Grenade", "attack projectile area grenade fire"),
    "SkillGemSniper": gem("Skeletal Sniper", "minion persistent physical fire", spirit=[90, 65, 50]),
    "SkillGemWarrior": gem("Skeletal Warrior", "minion persistent physical", spirit=[60, 44, 33]),
    "SkillGemPounce": gem("Pounce", "attack minion shapeshift melee mark travel"),
    "SkillGemEffigy": gem("Dark Effigy", "totem spell projectile area chaos"),
    "SkillGemGift": gem("Odd Gift", "buff persistent"),
    "SkillGemPlayerDefaultDagger": gem("Dagger Stab", "attack melee strike"),
    "SupportGemA": gem("Alpha I", "support", True), "SupportGemB": gem("Beta I", "support", True),
    "SupportGemC": gem("Gamma I", "support", True),
    "SupportGemClarity": gem("Clarity I", "support", True, spirit=[10]),
    "SupportGemCurse": gem("Heavy Curse", "support", True, reserve=40),
}


def base(cls, kinds="", **more):
    return {"class": cls, "level": 1, "defences": kinds.split(), **more}


BASES = {
    "Robe": base("Body Armour", "energy_shield", values={"energy_shield": 100}, req={"int": 90}),
    "Circlet": base("Helmet", "energy_shield", values={"energy_shield": 50}),
    "Plate": base("Body Armour", "armour", values={"armour": 500}, req={"str": 120}),
    "Great Helm": base("Helmet", "armour", values={"armour": 200}),
    "Leather": base("Body Armour", "evasion", values={"evasion": 400}, req={"dex": 110}),
    "Hood": base("Helmet", "evasion", values={"evasion": 150}),
    "Mixed Coat": base("Body Armour", "armour evasion"),
    "Old Staff": base("Staff"), "Long Bow": base("Bow"), "Big Mace": base("Two Hand Mace"),
    "Arbalest": base("Crossbow"), "Rattle": base("Sceptre"), "Gold Ring": base("Ring"),
}
PASSIVES = {str(n): {"id": i, "name": name, "notable": False, "free": False} for n, (i, name) in enumerate([
    ("AscendancyWitch3Notable1", "Soulless"), ("AscendancyRanger1Small1", "Speed"), ("witch_sorceress_notable1", "Power"),
    ("ci", "Chaos Inoculation"), ("bm", "Blood Magic"), ("AscendancyWarrior1Start", "Titan"), ("plain", "Spell Damage")])}
DATA = {"gems": GEMS, "bases": BASES, "passives": PASSIVES}
NOTHING = {"gems": {}, "bases": {}, "accuracy": [], "damage": [], "passives": {}}
MONSTERS = {**NOTHING, "accuracy": [100] * 100, "damage": [50] * 100}


def plan(name, skills, gear=(), passives=()):
    return {"name": name, "author": None, "link": None, "updated": None, "level": None, "stats": {}, "passives": list(passives),
            "skills": [{"name": n, "supports": list(s)} for n, *s in skills],
            "gear": {slot: {"name": b, "base": b, "unique": False, "mods": list(mods)} for slot, b, *mods in gear}}


def character(level, stats, skills=(), gear=(), main=None, passives=()):
    return {**plan("Mine", skills, gear, passives), "level": level, "stats": stats, "main_skill": main, "warnings": []}


COLD = plan("Frost Wall Lich - Act 4", [
    ("Frost Wall", "Alpha I", "Beta I", "Gamma I"), ("Spark", "Alpha I"), ("Blasphemy", "Despair", "Temporal Chains", "Heavy Curse")],
    [("Weapon1", "Old Staff", "+4 to Level of all Cold Spell Skills"), ("BodyArmour1", "Robe", "+60 to maximum Life"),
     ("Helm1", "Circlet", "+40 to maximum Life", "100% increased Energy Shield")], ["AscendancyWitch3Notable1"])
BOW = plan("Deadeye maps", [("Lightning Arrow", "Alpha I", "Beta I"), ("Herald of Ice",)],
           [("Weapon1", "Long Bow"), ("BodyArmour1", "Leather", "+50 to maximum Life"), ("Helm1", "Hood")],
           ["AscendancyRanger1Small1"])
MINIONS = plan("Army", [("Skeletal Sniper", "Alpha I", "Beta I"), ("Skeletal Warrior", "Alpha I"), ("Pounce",)],
               [("Weapon1", "Rattle"), ("BodyArmour1", "Robe")])
MELEE = plan("Titan Endgame", [("Boneshatter", "Alpha I", "Beta I")],
             [("Weapon1", "Big Mace"), ("BodyArmour1", "Plate", "+100 to maximum Life", "+100 to Armour", "50% increased Armour"),
              ("Helm1", "Great Helm", "+50 to maximum Life")], ["AscendancyWarrior1Start"])
CROSSBOW = plan("Grenadier", [("Explosive Grenade", "Alpha I", "Beta I")],
                [("Weapon1", "Arbalest"), ("BodyArmour1", "Leather"), ("Helm1", "Hood")])


class AssessTest(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(assess, "installed", return_value=MONSTERS)
        self.installed = patch.start()
        self.addCleanup(patch.stop)

    def who(self, plan=None, mine=None, data=DATA):
        return assess.identify(plan, mine, data)

    def goals(self, plan=None, mine=None):
        return assess.goals(self.who(plan, mine), plan, mine, DATA)

    def test_cold_caster(self):
        who = self.who(COLD)
        self.assertEqual([who[k] for k in ("class", "ascendancy", "stage", "style", "main_skill", "defence", "resource")],
                         ["Witch", "Lich", "campaign", "spell", "Frost Wall", "hybrid", "mana"])
        self.assertEqual(who["damage_types"][0], "cold")
        self.assertEqual(who["layers"], ["energy shield", "life"])
        self.assertEqual(who["confidence"]["class"], "high")
        self.assertTrue(who["uses_mana"])

    def test_bow_attacker(self):
        who = self.who(BOW)
        self.assertEqual([who[k] for k in ("class", "ascendancy", "stage", "style", "main_skill", "defence")],
                         ["Ranger", "Deadeye", "early maps", "attack", "Lightning Arrow", "evasion"])
        self.assertEqual(who["damage_types"], ["lightning"])

    def test_minions(self):
        who = self.who(MINIONS)
        self.assertEqual((who["style"], who["main_skill"], who["defence"]), ("minion", "Skeletal Sniper", "energy shield"))
        self.assertIsNone(who["class"])
        self.assertEqual(who["confidence"]["class"], "none")
        got = self.goals(MINIONS, character(90, {}))["spirit"]
        self.assertEqual(got["value"], 83)  # 50 + 33, one of each, at the highest gem level
        self.assertIn("at least", got["why"])

    def test_melee_armour_and_life(self):
        who = self.who(MELEE)
        self.assertEqual([who[k] for k in ("class", "ascendancy", "stage", "style", "defence", "damage_types")],
                         ["Warrior", "Titan", "endgame", "attack", "armour", ["physical"]])
        self.assertEqual(who["layers"], ["armour", "life"])

    def test_evasion_crossbow(self):
        who = self.who(CROSSBOW)
        self.assertEqual((who["style"], who["defence"], who["damage_types"]), ("attack", "evasion", ["fire"]))

    def test_totem(self):
        self.assertEqual(self.who(plan("x", [("Dark Effigy", "Alpha I")]))["style"], "totem")

    def test_initials_in_the_title_name_the_main_skill(self):
        who = self.who(plan("ED Starter", [("Contagion", "Alpha I"), ("Essence Drain", "Alpha I")]))
        self.assertEqual((who["main_skill"], who["confidence"]["main_skill"]), ("Essence Drain", "high"))

    def test_a_tie_for_main_skill_is_asked_not_guessed(self):
        who = self.who(plan("x", [("Spark", "Alpha I"), ("Frost Wall", "Alpha I")]))
        self.assertEqual(who["confidence"]["main_skill"], "low")
        ask = next(q for q in assess.questions(who) if q["id"] == "main_skill")
        self.assertEqual(ask["options"], ["Spark", "Frost Wall", assess.UNSURE])
        told = assess.apply_answers(who, {"main_skill": "Frost Wall"})
        self.assertEqual((told["main_skill"], told["damage_types"][0]), ("Frost Wall", "cold"))
        self.assertEqual(who["main_skill"], "Spark")  # the first reading is left alone
        self.assertNotIn("main_skill", [q["id"] for q in assess.questions(told)])

    def test_default_attacks_and_buffs_are_never_the_main_skill(self):
        mine = character(70, {}, [("Dagger Stab", "Alpha I", "Beta I", "Gamma I"), ("Herald of Ice", "Alpha I", "Beta I"), ("Spark",)],
                         main="Dagger Stab")
        self.assertEqual(self.who(None, mine)["main_skill"], "Spark")

    def test_nothing_at_all(self):
        who = self.who()
        self.assertEqual(set(who["confidence"].values()), {"none"})
        self.assertEqual([q["id"] for q in assess.questions(who)], ["plan", "stage", "class", "style", "defence"])
        self.assertEqual(sum(assess.weights(who)["areas"].values()), 100)
        goals = assess.goals(who)
        self.assertEqual(goals["fire"]["value"], 75)
        self.assertIsNone(goals["life"]["value"])
        for goal in goals.values():
            self.assertEqual(set(goal), {"value", "why", "source"})

    def test_character_without_a_plan(self):
        mine = character(90, {"Life": 2000, "EnergyShield": 10, "Evasion": 100, "Armour": 3000, "ManaCost": 8, "Spirit": 100,
                              "SpiritUnreserved": 40, "ReqStr": 150, "Str": 120}, [("Boneshatter", "Alpha I")],
                         [("BodyArmour1", "Plate", "+10 to maximum Life")], "Boneshatter")
        who = self.who(None, mine)
        self.assertEqual((who["stage"], who["style"], who["defence"]), ("endgame", "attack", "armour"))
        goals = assess.goals(who, None, mine, DATA)
        self.assertEqual((goals["spirit"]["value"], goals["spirit"]["source"]), (60, "character"))
        self.assertEqual((goals["str"]["value"], goals["str"]["source"]), (150, "character"))
        self.assertEqual((goals["life"]["value"], goals["life"]["source"]), (2700, "rule of thumb"))
        self.assertIn("judgement call", goals["life"]["why"])
        self.assertEqual((goals["armour"]["value"], goals["armour"]["source"]), (500, "rule of thumb"))  # halves a 50 damage hit
        self.assertNotIn("es", goals)
        self.assertEqual(assess.questions(who)[0]["id"], "plan")

    def test_goals_follow_the_plans_gear(self):
        mine = character(90, {"Life": 2000, "Armour": 1000, "Spec:LifeInc": 10}, [("Boneshatter", "Alpha I")],
                         [("BodyArmour1", "Plate", "+30 to maximum Life")], "Boneshatter")
        goals = self.goals(MELEE, mine)
        self.assertEqual((goals["life"]["value"], goals["life"]["source"]), (2132, "plan"))  # 2000 + (150 - 30) * 1.1
        self.assertEqual(goals["armour"]["value"], 2200)  # worn 500 shows as 1000, the plan's pieces are 900 + 200
        self.assertEqual(goals["str"]["value"], 157)  # Boneshatter at gem level 20 needs more than the body armour

    def test_a_goal_is_never_under_what_you_have(self):
        mine = character(90, {"Life": 3000}, [], [("BodyArmour1", "Plate", "+500 to maximum Life")])
        goal = self.goals(MELEE, mine)["life"]
        self.assertEqual(goal["value"], 3000)
        self.assertIn("already", goal["why"])

    def test_spirit_counts_curses_supports_and_names_what_it_cannot_count(self):
        goal = self.goals(COLD)["spirit"]
        self.assertEqual(goal["value"], 168)  # two curses at 60 each, 40% more from the support
        self.assertIn("2 curses", goal["why"])
        wanted = plan("x", [("Herald of Ice", "Clarity I"), ("Odd Gift",)])
        goal = self.goals(wanted)["spirit"]
        self.assertEqual(goal["value"], 40)
        self.assertIn("Odd Gift", goal["why"])

    def test_keystones(self):
        chaos = plan("x", [("Spark", "Alpha I")], [("BodyArmour1", "Robe", "+60 to maximum Life")], ["ci"])
        who = self.who(chaos)
        self.assertEqual((who["defence"], who["confidence"]["defence"]), ("energy shield", "high"))
        goals = assess.goals(who, chaos, character(90, {"Life": 1, "EnergyShield": 5000}), DATA)
        self.assertIsNone(goals["chaos"]["value"])
        self.assertNotIn("life", goals)
        self.assertEqual(assess.weights(who)["item"]["chaos"], 0)
        blood = self.who(plan("x", [("Spark", "Alpha I")], passives=["bm"]))
        self.assertEqual((blood["resource"], blood["uses_mana"]), ("life", False))
        weights = assess.weights(blood)
        self.assertEqual((weights["areas"]["mana"], weights["item"]["casting"]), (0, 0))
        self.assertEqual(sum(weights["areas"].values()), 100)
        self.assertNotIn("mana", assess.goals(blood))

    def test_regen_goal_needs_the_right_skill_selected(self):
        stats = {"ManaPerSecondCost": 80, "ManaRegenRecovery": 20, "Mana": 400}
        mine = character(70, stats, [("Frost Wall", "Alpha I")], main="Frost Wall")
        self.assertEqual(self.goals(COLD, mine)["regen"]["value"], 80)
        mine["main_skill"] = "Spark"
        goal = self.goals(COLD, mine)["regen"]
        self.assertIsNone(goal["value"])
        self.assertIn("Spark", goal["why"])

    def test_plan_for_another_stage_or_class_is_questioned(self):
        mine = character(85, {}, [("Boneshatter",)], passives=["AscendancyWarrior1Start"])
        who = self.who(COLD, mine)
        self.assertEqual((who["class"], who["stage"]), ("Warrior", "endgame"))
        self.assertEqual([q["id"] for q in assess.questions(who)][:2], ["plan_class", "plan_stage"])
        told = assess.apply_answers(who, {"plan_class": assess.KEEP, "plan_stage": assess.KEEP})
        self.assertFalse([q for q in assess.questions(told) if q["id"].startswith("plan_")])

    def test_the_skill_selected_in_path_of_building_is_only_a_hint(self):
        """An import selects some skill by itself, so it must not settle a tie or give a regeneration goal."""
        two = plan("x", [("Spark", "Alpha I"), ("Frost Wall", "Alpha I")])
        mine = character(70, {"ManaPerSecondCost": 24, "ManaCost": 9}, [("Frost Wall",)], main="Frost Wall")
        who = self.who(two, mine)
        self.assertEqual((who["main_skill"], who["confidence"]["main_skill"]), ("Frost Wall", "low"))
        self.assertIsNone(self.goals(two, mine)["regen"]["value"])
        told = assess.apply_answers(who, {"main_skill": "Frost Wall"})
        self.assertEqual(assess.goals(told, two, mine, DATA)["regen"]["value"], 24)

    def test_two_skills_in_the_title_are_asked_about(self):
        who = self.who(plan("ED Contagion", [("Contagion", "Alpha I"), ("Essence Drain", "Alpha I")]))
        self.assertEqual(who["confidence"]["main_skill"], "low")

    def test_neighbouring_stages_are_not_questioned(self):
        who = self.who(MELEE, character(70, {}, passives=["AscendancyWarrior1Start"]))
        self.assertEqual((who["plan_stage"], who["stage"]), ("endgame", "early maps"))
        self.assertNotIn("plan_stage", [q["id"] for q in assess.questions(who)])

    def test_one_mixed_piece_does_not_make_a_layer(self):
        bases = {**BASES, "Vest": base("Body Armour", "armour energy_shield"), "Slippers": base("Boots", "energy_shield"),
                 "Mitts": base("Gloves", "energy_shield")}
        gear = [("BodyArmour1", "Vest"), ("Helm1", "Circlet"), ("Gloves1", "Mitts"), ("Boots1", "Slippers")]
        who = self.who(plan("x", [("Spark",)], gear), data={**DATA, "bases": bases})
        self.assertEqual(who["layers"], ["energy shield"])

    def test_a_plan_with_few_armour_pieces_gives_no_total(self):
        self.assertEqual(self.goals(MELEE)["armour"]["source"], "rule of thumb")

    def test_a_path_of_building_plan_brings_its_own_totals(self):
        saved = {**copy.deepcopy(MELEE), "level": 92, "stats": {"Life": 3100, "Armour": 9000, "EnergyShield": 5, "Spirit": 130,
                 "SpiritUnreserved": 10, "ChaosResist": 80, "ReqStr": 170}}
        goals = self.goals(saved, character(70, {"Life": 1500}))
        self.assertEqual([goals[k]["value"] for k in ("life", "armour", "spirit", "chaos", "str")], [3100, 9000, 120, 75, 170])
        self.assertTrue(all(goals[k]["source"] == "plan" for k in ("life", "armour", "spirit", "chaos", "str")))
        self.assertIn("level 92", goals["life"]["why"])
        self.assertNotIn("es", goals)

    def test_likely_classes_come_first(self):
        who = self.who(plan("x", [("Spark",)], passives=["witch_sorceress_notable1"]))
        ask = next(q for q in assess.questions(who) if q["id"] == "class")
        self.assertEqual(ask["options"][:2], ["Witch", "Sorceress"])
        self.assertEqual(len(ask["options"]), len(set(ask["options"])))

    def test_a_skill_inside_a_trigger_gem_can_be_the_main_one(self):
        data = {**DATA, "gems": {**GEMS, "SkillGemTrigger": gem("Cast on Freeze", "buff persistent meta", spirit=[100])}}
        who = self.who(plan("x", [("Spark", "Alpha I"), ("Cast on Freeze", "Frost Wall", "Alpha I"), ("Blasphemy", "Despair")]), data=data)
        self.assertEqual([c["name"] for c in who["candidates"]], ["Spark", "Frost Wall"])

    def test_helper_gems_do_not_set_attribute_goals(self):
        """A movement or curse gem can stay at a low level, so it must not ask for attributes."""
        wanted = plan("x", [("Spark", "Alpha I"), ("Frost Dash",)])
        data = {**DATA, "gems": {**GEMS, "SkillGemDash": gem("Frost Dash", "spell travel", req={"dex": 50})}}
        mine = character(90, {})
        self.assertNotIn("dex", assess.goals(self.who(wanted, mine, data), wanted, mine, data))

    def test_no_rule_of_thumb_before_maps(self):
        mine = character(13, {"Life": 150}, [("Spark",)], [("BodyArmour1", "Plate")])
        goals = self.goals(None, mine)
        self.assertIsNone(goals["life"]["value"])
        self.assertIsNone(goals["armour"]["value"])

    def test_a_spell_with_no_element_is_not_a_damage_skill(self):
        data = {**DATA, "gems": {**GEMS, "SkillGemSigil": gem("Sigil", "spell area duration stages")}}
        who = self.who(plan("x", [("Sigil", "Alpha I", "Beta I"), ("Spark",)]), data=data)
        self.assertEqual([c["name"] for c in who["candidates"]], ["Spark"])

    def test_weights(self):
        self.assertEqual(assess.weights(self.who(COLD))["areas"], core.WEIGHT)
        bow, army = (assess.weights(self.who(p)) for p in (BOW, MINIONS))
        self.assertLess(bow["areas"]["mana"], core.WEIGHT["mana"])
        self.assertGreater(army["areas"]["spirit"], core.WEIGHT["spirit"])
        self.assertGreater(bow["item"]["evasion"], bow["item"]["armour"])
        self.assertLess(army["item"]["damage"], bow["item"]["damage"])

    def test_works_without_gem_tags(self):
        """Today's cached game data has only names, and Path of Building may not be installed."""
        self.installed.return_value = NOTHING
        data = copy.deepcopy(DATA)
        data["gems"] = {k: {"name": g["name"], "support": g["support"]} for k, g in GEMS.items()}
        data["bases"] = {k: {x: b[x] for x in ("class", "level", "defences")} for k, b in BASES.items()}
        for which, style in ((COLD, "spell"), (BOW, "attack"), (MINIONS, "minion"), (MELEE, "attack"), (CROSSBOW, "attack")):
            who = self.who(which, data=data)
            self.assertEqual((who["style"], who["confidence"]["style"]), (style, "low"), which["name"])
            self.assertIn("style", [q["id"] for q in assess.questions(who)])
            goals = assess.goals(who, which, data=data)
            self.assertIsNone(goals["spirit"]["value"])

    def test_stage_from_the_plans_name(self):
        for name, stage in (("ACT 2 - Starter", "campaign"), ("Level 6-13 - Starter", "campaign"), ("Lich - Endgame Maps", "endgame"),
                            ("Acts 5-6 & Early Endgame", "early maps"), ("Deep Late Game", "endgame"), ("Level 92 boss", "endgame")):
            self.assertEqual(self.who(plan(name, [("Spark",)]))["stage"], stage, name)
        self.assertIsNone(self.who(plan("Contact sheet", [("Spark",)]))["stage"])

    def test_answers(self):
        who = assess.apply_answers(self.who(), {"class": "Monk", "style": "attack", "defence": "evasion", "stage": "endgame",
                                                "plan": "No plan yet"})
        self.assertEqual((who["class"], who["style"], who["layers"], who["confidence"]["style"]), ("Monk", "attack", ["evasion"], "told"))
        self.assertEqual(assess.questions(who), [])
        self.assertTrue(any("You said" in x for x in who["evidence"]))
        same = assess.apply_answers(self.who(), {"class": assess.UNSURE})
        self.assertIsNone(same["class"])
        for bad in ({"class": "Wizard"}, {"nonsense": "x"}, {"class": ["Monk"]}):
            with self.assertRaises(core.BuildError):
                assess.apply_answers(self.who(), bad)

    def test_odd_input(self):
        empty = plan("", [])
        empty["name"] = None
        self.goals(empty)
        unknown = plan("x", [("Skill Nobody Knows", "Alpha I")], [("Weapon1", "Nothing Known")])
        who = self.who(unknown)
        self.assertEqual((who["main_skill"], who["confidence"]["main_skill"]), ("Skill Nobody Knows", "low"))
        self.assertIsNone(who["style"])


if __name__ == "__main__":
    unittest.main()
