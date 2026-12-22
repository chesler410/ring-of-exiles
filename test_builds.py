"""Run: python -m unittest   (from this folder). Uses made-up data, so it needs no game files."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import builds
import core
import server
import test_trees
from test_core import DATA

NAMES = {x: n for x, n in test_trees.NODES.items() if "stringId" in n}
GAME = {**DATA, "passives": {str(x): {"id": f"n{x}", "name": n["name"], "notable": bool(n.get("isNotable")), "free": False} for x, n in NAMES.items()},
        "gems": {**DATA["gems"], "SkillGemCurseAura": {"name": "Curse Aura", "support": False, "tags": ["meta"]}}}
GEMS = "Metadata/Items/Gems/"
PLAN = {"name": "Monk of Storms - a long guide name that goes on (20 to 40)", "ascendancy": "Monk2", "link": "https://example.com/guide",
        "description": "<b>{Hit things}\nThen loot \u2013 slowly.",
        "passives": ["n2", {"id": "n3", "additional_text": "<m>{<b>{Step #2}\n<i>{Next node: Big}}"},
                     {"id": "n4", "additional_text": "<b>{New point 9: Big}\nHits harder."}, "n5", "n6", {"id": "n7", "weapon_set": 1}, "n21", "n22"],
        "skills": [{"id": GEMS + "SkillGemIceNova", "level_interval": [6, 100], "additional_text": "Your main skill.",
                    "support_skills": [GEMS + "SupportGemAreaTwo", {"id": GEMS + "SupportGemEcho", "level_interval": 14}]},
                   {"id": GEMS + "SkillGemComet"}, {"id": GEMS + "SkillGemCurseAura"}],
        "inventory_slots": [
            {"inventory_id": "Helm1", "level_interval": [10, 100], "additional_text": "Ancestral Tiara\n1. +100 to maximum Life\n2. +(40-44)% to Cold Resistance"},
            {"inventory_id": "Boots1", "additional_text": "<b>{Fast boots}\nAnything with movement speed."},
            {"inventory_id": "Ring1", "unique_name": "Storm Loop"},
            {"inventory_id": "Flask1", "slot_x": 1, "additional_text": "Ultimate Mana Flask"}]}
HAT = {"name": "Doom Crown", "base": "Ancestral Tiara", "unique": False,
       "mods": ["+50 to maximum Life", "+30% to Fire Resistance", "+12% to Cold and Chaos Resistances", "+20 to Spirit", "Bonded: +9 to Spirit"]}
MINE = {"name": "Me", "level": 20, "class": "Monk", "ascendancy": "Invoker", "main_skill": "Ice Nova", "passives": ["n2", "n8", "n21"], "warnings": [],
        "skills": [{"name": "Ice Nova", "supports": ["Magnified Area I", "Freeze"], "ids": [GEMS + "SkillGemIceNova", GEMS + "SupportGemArea", GEMS + "SupportGemFreeze"]}],
        "gear": {"Helm1": HAT, "Boots1": {"name": "Mud Shoes", "base": "Sandals", "unique": False, "mods": []}},
        "stats": {"FireResist": 75.0, "FireResistOverCap": 4.0, "ColdResist": 60.0, "ColdResistOverCap": 0.0, "Spirit": 100.0, "SpiritUnreserved": 5.0,
                  "Mana": 500.0, "ManaRegenRecovery": 50.0, "ManaPerSecondCost": 100.0, "Str": 10.0, "ReqStr": 18.0, "Life": 800.0}}


def setUpModule():
    test_trees.setUpModule()


def made(plan=PLAN, mine=MINE, tree=True, **more):
    parsed = core.parse_plan(json.dumps(plan), GAME) if plan else mine
    result = core.analyze(parsed, mine, GAME, {"life": 900})
    view = test_trees.trees.passive_view(parsed, mine, test_trees.LOADED) if tree else None
    out = builds.make(None if plan is None else parsed, plan or {}, mine, result, GAME, view, test_trees.LOADED["nodes"], when="2026-12-22", **more)
    return out, json.loads(out["text"])


def by_id(rows, key="id"):
    return {x[key]: x for x in rows}


class Make(unittest.TestCase):
    def setUp(self):
        self.out, self.doc = made()

    def test_the_result_is_valid_and_reads_back(self):
        self.assertEqual(builds.problems(self.out["text"], GAME), [])
        back = core.parse_plan(self.out["text"], GAME)
        self.assertEqual(([s["name"] for s in back["skills"]], back["ascendancy"], back["weapon_sets"]), (["Ice Nova", "Comet", "Curse Aura"], "Monk2", {"n7": 1}))
        self.assertEqual((self.doc["author"], self.doc["link"]), ("Ring of Exiles", PLAN["link"]))
        self.assertLessEqual(len(self.doc["name"]), 40)
        self.assertNotIn("(", self.doc["name"])

    def test_passives_come_in_walking_order_with_a_level_and_where_they_lead(self):
        self.assertEqual([p["id"] for p in self.doc["passives"]], ["n2", "n21", "n3", "n4", "n5", "n6", "n7", "n22"])
        rows = by_id(self.doc["passives"])
        self.assertNotIn("additional_text", rows["n2"])  # taken
        self.assertEqual(rows["n3"]["additional_text"], "<b>{Take 1 of 5, level 21}\nOn the way to Big: gives Big")
        self.assertIn("On the way to Far: gives Far", rows["n6"]["additional_text"])
        self.assertEqual(rows["n4"]["additional_text"], "<b>{Take 2 of 5, level 22}\nHits harder.")  # the plan's own numbering goes, its reason stays
        self.assertIn("Choose Strength", rows["n5"]["additional_text"])
        self.assertIn("ascendancy", rows["n22"]["additional_text"].lower())
        self.assertEqual(rows["n7"]["weapon_set"], 1)
        self.assertFalse(any("level_interval" in p for p in self.doc["passives"]))

    def test_levels_on_passives_are_a_choice(self):
        rows = by_id(made(stages=True)[1]["passives"])
        self.assertEqual((rows["n3"]["level_interval"], rows["n7"]["level_interval"]), ([21, 100], [25, 100]))
        self.assertNotIn("level_interval", rows["n2"])
        self.assertNotIn("level_interval", rows["n22"])

    def test_points_past_level_100_say_so(self):
        rows = by_id(made(mine={**MINE, "level": 99}, stages=True)[1]["passives"])
        self.assertIn("level 100}", rows["n3"]["additional_text"])
        self.assertIn("Past level 100", rows["n4"]["additional_text"])
        self.assertNotIn("level_interval", rows["n4"])

    def test_gems_say_what_comes_out_and_what_goes_in(self):
        nova = self.doc["skills"][0]
        self.assertIn("Take out Freeze, put in Spell Echo.", nova["additional_text"])
        self.assertIn("Upgrade to Magnified Area II.", nova["additional_text"])
        self.assertIn("Your main skill.", nova["additional_text"])
        self.assertEqual(nova["level_interval"], [6, 100])
        area, echo = nova["support_skills"]
        self.assertIn("Magnified Area I", area["additional_text"])
        self.assertEqual((echo["additional_text"], echo["level_interval"]), ("<orange>{Put this in, for Freeze}", 14))
        self.assertIn("Add this skill", self.doc["skills"][1]["additional_text"])

    def test_gem_levels_and_what_supports_add_come_from_the_report(self):
        report = {"strongest": "Ice Nova", "character": 20, "rows": [{"name": "Ice Nova", "level": 5, "top": 6, "call": "level", "gains": ["+9% damage"],
                  "next": "Gem level 7 needs character level 26 and 40 Int.", "supports": [{"name": "Freeze", "own": 0.2, "best": 0.2, "mana": 0.1}]}]}
        plan = copy.deepcopy(PLAN)
        plan["skills"][0]["support_skills"] = [GEMS + "SupportGemFreeze"]
        with mock.patch.dict(GAME["gems"], {"SupportGemFreeze": {"name": "Freeze", "support": True}}):
            doc = made(plan, gems=report)[1]
        self.assertIn("Level it from 5 to 6: +9% damage.", doc["skills"][0]["additional_text"])
        self.assertIn("40 Int", doc["description"])
        self.assertEqual(doc["skills"][0]["support_skills"][0]["additional_text"], "<green>{You have this}\n+20% damage, +10% mana use, by Path of Building.")

    def test_gear_names_what_is_missing_and_what_a_swap_must_replace(self):
        rows = by_id(self.doc["inventory_slots"], "inventory_id")
        hat = rows["Helm1"]["additional_text"]
        self.assertIn("Weakest slot: replace Doom Crown", hat)
        self.assertIn("Look for: +(40-44)% to Cold Resistance", hat)
        self.assertIn("at least 26% fire resistance, 12% cold resistance and 15 Spirit.", hat)  # 4 fire is spare, cold is under the cap, 5 Spirit is free
        self.assertEqual(rows["Helm1"]["level_interval"], [10, 100])
        boots = rows["Boots1"]["additional_text"]  # advice in words cannot be scored, so it is only repeated
        self.assertTrue("You wear Mud Shoes" in boots and "Anything with movement speed." in boots and "replace" not in boots, boots)
        self.assertEqual(rows["Ring1"]["unique_name"], "Storm Loop")
        self.assertIn("Empty", rows["Ring1"]["additional_text"])
        self.assertEqual(rows["Flask1"]["slot_x"], 1)

    def test_a_matching_item_is_kept_in_a_few_words(self):
        mine = copy.deepcopy(MINE)
        mine["gear"]["Helm1"]["mods"] = ["+120 to maximum Life", "+41% to Cold Resistance"]
        text = by_id(made(mine=mine)[1]["inventory_slots"], "inventory_id")["Helm1"]["additional_text"]
        self.assertTrue(text.startswith("<green>{Keep Doom Crown}"), text)
        self.assertNotIn("+100", text)

    def test_the_description_leads_with_what_to_do_and_has_no_markup(self):
        text = self.doc["description"]
        self.assertLess(text.index("DO NEXT"), text.index("WATCH"))
        self.assertLess(text.index("WATCH"), text.index("FROM THE PLAN"))
        for part in ("Level 21: take Small B, on the way to Big.", "Cold resistance is 60, 15 under the cap.", "Strength is 8 short", "lasts about 10 seconds", "Spirit: 5 of 100 free", "Hit things\nThen loot - slowly.",
                     "Curse Aura", "Life 800 of 900"):
            self.assertIn(part, text)
        self.assertNotRegex(text, r"[<>{}\u2013\u2014]")

    def test_the_preview_has_all_of_it_without_markup(self):
        for part in ("DO NEXT", "Small B", "Spell Echo", "Helmet", "Storm Loop"):
            self.assertIn(part, self.out["preview"])
        self.assertNotRegex(self.out["preview"], r"[<>{}]")

    def test_no_plan_only_records_what_there_is(self):
        out, doc = made(None)
        self.assertEqual(builds.problems(out["text"], GAME), [])
        self.assertIn("No plan", doc["description"])
        self.assertEqual((doc["ascendancy"], len(doc["passives"])), ("Monk2", 3))
        self.assertNotIn("Take 1", out["text"])

    def test_nothing_left_no_gear_and_no_tree_still_work(self):
        bare = {**MINE, "gear": {}, "skills": [], "stats": {}, "level": 0, "ascendancy": None, "class": None}
        for plan, mine, tree in ((PLAN, bare, True), (PLAN, bare, False), (PLAN, {**MINE, "passives": [f"n{x}" for x in (2, 3, 4, 5, 6, 7, 21, 22)]}, True),
                                 ({"name": "Tiny", "passives": ["n2"]}, bare, True), ({"skills": [GEMS + "SkillGemComet"]}, bare, True)):
            out, _ = made(plan, mine, tree)
            self.assertEqual(builds.problems(out["text"], GAME), [])
        self.assertIn("No passive points left", made(PLAN, {**MINE, "passives": [f"n{x}" for x in (2, 3, 4, 5, 6, 7, 21, 22)]})[1]["description"])

    def test_a_plan_for_another_class_gives_no_levels_and_lists_nothing_twice(self):
        mine = {**MINE, "passives": ["n2", "n51"]}
        out, doc = made({"name": "Ranger", "passives": ["n51", "n52"]}, mine)
        self.assertEqual([p["id"] for p in doc["passives"]], ["n51", "n52"])
        self.assertTrue(doc["passives"][1]["additional_text"].startswith("<b>{Take 2 of 2}"))
        self.assertIn("Next passive: Small E", doc["description"])
        self.assertIn("another class", doc["description"])
        self.assertNotIn("Refund", doc["description"])
        self.assertTrue(any("new character" in x for x in out["notes"]))

    def test_things_the_game_data_does_not_know_are_left_out_and_said(self):
        plan = copy.deepcopy(PLAN)
        plan["passives"].append("made_up")
        plan["skills"][0]["support_skills"].append(GEMS + "SupportGemNope")
        plan["skills"].append({"id": GEMS + "SkillGemNope"})
        plan["inventory_slots"].append({"inventory_id": "Tail1", "additional_text": "x"})
        plan["inventory_slots"][1]["additional_text"] = "<sparkle>{Shiny} boots } here"
        out, doc = made(plan)
        self.assertEqual(builds.problems(out["text"], GAME), [])
        self.assertNotIn("Nope", out["text"])
        self.assertEqual(sum("left out" in x.lower() for x in out["notes"]), 1)


class Check(unittest.TestCase):
    def test_each_documented_rule_is_checked(self):
        good = {"name": "x", "passives": ["n2", {"id": "n3", "level_interval": [0, 100], "weapon_set": 0}],
                "skills": [{"id": GEMS + "SkillGemComet", "additional_text": "<m>{<rgb(1, 2, 255)>{a} b}"}], "inventory_slots": [{"inventory_id": "Helm1", "slot_x": 0}]}
        self.assertEqual(builds.problems(json.dumps(good), GAME), [])
        for change in ({"name": None}, {"extra": 1}, {"link": 5}, {"passives": "n2"}, {"passives": ["nope"]}, {"passives": ["n2", "n2"]},
                       {"passives": [{"id": "n2", "level_interval": [5, 2]}]}, {"passives": [{"id": "n2", "level_interval": [1, 101]}]},
                       {"passives": [{"id": "n2", "level_interval": True}]}, {"passives": [{"id": "n2", "weapon_set": 3}]},
                       {"passives": [{"id": "n2", "slot_x": 1}]}, {"passives": [{}]}, {"skills": [GEMS + "SkillGemNope"]}, {"skills": [GEMS + "SupportGemEcho"]},
                       {"skills": [{"id": GEMS + "SkillGemComet", "support_skills": [GEMS + "SupportGemNope"]}]},
                       {"skills": [{"id": GEMS + "SkillGemComet", "additional_text": "<b>{open"}]}, {"inventory_slots": [{"inventory_id": "Tail1"}]},
                       {"skills": [{"id": GEMS + "SkillGemComet", "additional_text": "<pink>{x}"}]}, {"inventory_slots": [{"inventory_id": "Helm1", "slot_y": -1}]},
                       {"skills": [{"id": GEMS + "SkillGemComet", "additional_text": "<rgb(1,2,256)>{x}"}]}, {"description": "<b>{x}"},
                       {"description": "a \u2013 b"}):
            with self.subTest(change):
                self.assertEqual(len(builds.problems(json.dumps({**good, **change}), GAME)), 1)
        self.assertEqual(len(builds.problems("{", GAME)), 1)


class Save(unittest.TestCase):
    def test_only_our_own_file_is_ever_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "BuildPlanner"
            with self.assertRaises(core.BuildError):
                builds.save('{"author": "Ring of Exiles"}', Path(folder) / "missing")
            path = builds.save('{"author": "Ring of Exiles", "name": "1"}', Path(folder))
            self.assertEqual((path.parent, path.name), (home, "Ring of Exiles.build"))
            builds.save('{"author": "Ring of Exiles", "name": "2"}', Path(folder))
            self.assertIn('"2"', path.read_text(encoding="utf-8"))
            for theirs in ('{"author": "Someone"}', "not json", "[]"):
                path.write_text(theirs, encoding="utf-8")
                with self.assertRaises(core.BuildError):
                    builds.save('{"author": "Ring of Exiles"}', Path(folder))
                self.assertEqual(path.read_text(encoding="utf-8"), theirs)
            self.assertEqual([p.name for p in home.iterdir()], ["Ring of Exiles.build"])


class Server(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        (self.home / "imports").mkdir()
        self.plan = self.home / "imports" / "plan-A.build"
        self.plan.write_text(json.dumps(PLAN), encoding="utf-8")
        me = self.home / "imports" / "character-B.xml"
        me.write_text("<x/>", encoding="utf-8")
        self.body = {"plan": server.file_id(self.plan), "character": server.file_id(me)}
        for name, value in (("CACHE", self.home), ("IMPORTS", self.home / "imports"), ("GAME", self.home), ("POB", self.home / "none"),
                            ("game_data", lambda: GAME), ("read_character", lambda *_: copy.deepcopy(MINE)), ("character_text", lambda _: (None, False)),
                            ("gem_report", mock.Mock(side_effect=core.BuildError("no calculator"))), ("passive_tree", lambda _: test_trees.LOADED)):
            patch = mock.patch.object(server, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_a_preview_writes_nothing_and_saving_is_asked_for(self):
        out = server.game_build(self.body)
        self.assertEqual((builds.problems(out["text"], GAME), out["saved"]), ([], None))
        self.assertTrue(any("Path of Building" in x for x in out["notes"]))
        self.assertFalse((self.home / "BuildPlanner").exists())
        self.assertTrue(Path(server.game_build({**self.body, "save": True})["saved"]).exists())

    def test_our_own_file_is_not_offered_as_a_build_to_follow(self):
        server.game_build({**self.body, "save": True})
        self.assertEqual([p.name for p, _ in server.plan_files()], ["plan-A.build"])
        with self.assertRaises(core.BuildError):
            server.import_build({"role": "plan", "text": server.game_build(self.body)["text"]})

    def test_a_plan_for_another_stage_is_said_first(self):
        self.plan.write_text(json.dumps({**PLAN, "name": "Late game"}), encoding="utf-8")
        text = json.loads(server.game_build(self.body)["text"])["description"]
        self.assertIn("WATCH\n- The plan is for endgame and you are in campaign", text)

    def test_a_character_alone_is_enough(self):
        self.assertIn("No plan", json.loads(server.game_build({"character": self.body["character"]})["text"])["description"])
        with self.assertRaises(core.BuildError):
            server.game_build({"plan": self.body["plan"]})


if __name__ == "__main__":
    unittest.main()
