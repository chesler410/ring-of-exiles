"""Run: python -m unittest   (from this folder). Uses made-up data, so it needs no game files."""
import base64
import json
import unittest
import zlib

import core
import item_check

DATA = {
    "passives": {
        "1": {"id": "start", "name": "Start", "notable": False, "free": True},
        "2": {"id": "cast1", "name": "Cast Speed", "notable": False, "free": False},
        "3": {"id": "raw", "name": "Raw Power", "notable": True, "free": False},
        "4": {"id": "other", "name": "Iron Will", "notable": True, "free": False},
    },
    "gems": {
        "SkillGemIceNova": {"name": "Ice Nova", "support": False},
        "SkillGemComet": {"name": "Comet", "support": False},
        "SupportGemArea": {"name": "Magnified Area I", "support": True},
        "SupportGemAreaTwo": {"name": "Magnified Area II", "support": True},
        "SupportGemEcho": {"name": "Spell Echo", "support": True},
    },
    "bases": {
        "Chiming Staff": {"class": "Staff", "level": 25, "defences": []},
        "Ancestral Tiara": {"class": "Helmet", "level": 80, "defences": ["energy_shield"]},
    },
}
PLAN = json.dumps({"build": {"lastUpdate": "2026-12-14", "content": {
    "name": "Test Lich", "passives": [{"id": "cast1"}, "raw"],
    "skills": [{"id": "Metadata/Items/Gems/SkillGemIceNova",
                "support_skills": ["Metadata/Items/Gems/SupportGemAreaTwo", {"id": "Metadata/Items/Gem/SupportGemEcho"}]}],
    "inventory_slots": [
        {"inventory_id": "Helm1", "additional_text": "<m>{<b>{Ancestral Tiara}\n+100 to maximum Life\n+40% to Cold Resistance}"},
        {"inventory_id": "Weapon1", "additional_text": "<m>{<b>{Chiming Staff}\n37% increased Cast Speed}"},
        {"inventory_id": "Flask1", "additional_text": "<m>{<b>{Ultimate Mana Flask}\n80% increased Amount Recovered}"}],
}}})
POB = """<PathOfBuilding2><Build level="64"><PlayerStat stat="FireResist" value="75"/><PlayerStat stat="ColdResist" value="30"/>
<PlayerStat stat="LightningResist" value="-15"/><PlayerStat stat="ManaRegenRecovery" value="50"/>
<PlayerStat stat="ManaPerSecondCost" value="200"/><PlayerStat stat="Spirit" value="100"/></Build>
<Tree activeSpec="2"><Spec nodes="4"/><Spec nodes="1,2,4,99"/></Tree>
<Skills activeSkillSet="1"><SkillSet id="1"><Skill enabled="true">
<Gem gemId="Metadata/Items/Gem/SupportGemArea" enabled="true"/><Gem gemId="Metadata/Items/Gem/SkillGemIceNova" enabled="true"/></Skill>
<Skill enabled="false"><Gem gemId="Metadata/Items/Gem/SkillGemComet" enabled="true"/></Skill></SkillSet></Skills>
<Items activeItemSet="1"><Item id="7">
Rarity: RARE
Doom Crown
Ancestral Tiara
Implicits: 0
{crafted}+50 to maximum Life
<ModRange id="1"/></Item><ItemSet id="1"><Slot name="Helmet" itemId="7"/><Slot name="Weapon 1" itemId="0"/></ItemSet></Items>
</PathOfBuilding2>"""


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.plan = core.parse_plan(PLAN, DATA)
        self.mine = core.parse_pob(POB, DATA)
        self.result = core.analyze(self.plan, self.mine, DATA, {"spirit": 200})

    def test_same_build_scores_full_marks(self):
        result = core.analyze(self.plan, self.plan, DATA)
        self.assertEqual([result["scores"][k] for k in ("gems", "passives", "gear")], [100, 100, 100])
        self.assertEqual(result["gaps"], [])

    def test_gems_use_the_active_set_and_count_lower_tiers_as_half(self):
        row = self.result["gems"][0]
        self.assertEqual((row["missing"], row["upgrade"]), (["Spell Echo"], ["Magnified Area II"]))
        self.assertEqual(self.result["scores"]["gems"], 62)  # 2 + 0.5 of 4
        self.assertEqual(self.result["extra_skills"], [])  # the disabled Comet group is ignored

    def test_the_real_roll_is_worked_out_and_a_planned_range_counts_from_its_low_end(self):
        item = core.parse_pob_item("Rarity: RARE\nDoom Crown\nAncestral Tiara\nImplicits: 0\n"
                                   "{tags:life}{range:0.421}+(140-159) to maximum Life\n{range:0.5}Regenerate (1.5-2) Life\n+(1-3) to Spirit")
        self.assertEqual(item["mods"], ["+148 to maximum Life", "Regenerate 1.8 Life", "+(1-3) to Spirit"])
        self.assertEqual(core.mod_totals(["+(40-44)% to Cold Resistance", "Adds 1 to (28-32) Damage"]),
                         {"+#% to cold resistance": 40, "adds # to # damage": 14.5})

    def test_full_gem_ids_are_kept_with_the_names(self):
        self.assertEqual(self.plan["skills"][0]["ids"], ["Metadata/Items/Gems/SkillGemIceNova", "Metadata/Items/Gems/SupportGemAreaTwo",
                                                         "Metadata/Items/Gem/SupportGemEcho"])

    def test_passives_use_the_active_spec_and_skip_free_and_unknown_nodes(self):
        info = self.result["passives"]
        self.assertEqual((info["spent"], info["on_plan"], self.result["unmapped"]), (2, 1, 1))
        self.assertEqual((info["next"], info["off_plan"]), (["Raw Power"], ["Iron Will"]))

    def test_gear_scores_by_modifier(self):
        rows = {r["slot"]: r for r in self.result["gear"]}
        self.assertEqual(rows["Helm1"]["score"], 25)  # half the life, none of the resistance
        self.assertEqual(rows["Helm1"]["missing"], ["+40% to Cold Resistance"])
        self.assertEqual((rows["Weapon1"]["score"], rows["Mana Flask"]["score"]), (0, 0))

    def test_stats(self):
        scores = self.result["scores"]
        self.assertEqual((scores["resistances"], scores["mana"], scores["spirit"]), (47, 25, 50))

    def test_other_builds_get_their_own_goals(self):
        more = "".join(f'<PlayerStat stat="{k}" value="{v}"/>' for k, v in (("Armour", 900), ("Evasion", 5), ("ChaosResist", 10), ("Str", 80)))
        mine = core.parse_pob(POB.replace("</Build>", more + "</Build>"), DATA)
        rows = {r["name"]: (r["have"], r["goal"]) for r in
                core.analyze(self.plan, mine, DATA, {"armour": 1000, "chaos": 30, "str": 100})["stats"]}
        self.assertEqual((rows["Armour"], rows["Chaos resistance"], rows["Strength"]), ((900, 1000), (10, 30), (80, 100)))
        self.assertNotIn("Evasion", rows)

    def test_weights_change_the_order_and_mana_can_be_left_out(self):
        weights = {**core.WEIGHT, "mana": 0, "spirit": 90}
        result = core.analyze(self.plan, self.mine, DATA, {"spirit": 200}, weights)
        self.assertIsNone(result["scores"]["mana"])
        self.assertEqual(result["gaps"][0]["area"], "spirit")
        self.assertNotEqual(self.result["gaps"][0]["area"], "spirit")

    def test_class_is_read_where_the_file_says_it(self):
        self.assertEqual((self.mine["class"], self.mine["ascendancy"]), (None, None))
        text = POB.replace('<Build level="64">', '<Build level="64" className="Witch" ascendClassName="None">')
        mine = core.parse_pob(text, DATA)
        self.assertEqual((mine["class"], mine["ascendancy"]), ("Witch", None))
        named = json.loads(PLAN)
        named["build"]["content"]["ascendancy"] = "Witch1"
        self.assertEqual(core.parse_plan(json.dumps(named), DATA)["ascendancy"], "Witch1")

    def test_weapon_set_points_are_marked(self):
        raw = json.dumps({"name": "X", "passives": [{"id": "a", "weapon_set": 2}, {"id": "b"}, "c"]})
        self.assertEqual(core.parse_plan(raw, DATA)["weapon_sets"], {"a": 2})

    def test_game_data_keeps_tags_requirements_and_values(self):
        gem = {"a/Nova": {"base_item": {"display_name": "Nova"}, "gem_type": "active", "tags": ["cold"]}}
        base = {"x": {"name": "Cap", "item_class": "Helmet", "release_state": "released", "drop_level": 5,
                      "requirements": {"strength": 9, "dexterity": 0, "intelligence": 0}, "properties": {"armour": {"min": 1, "max": 7}}},
                "y": {"name": "Band", "item_class": "Ring", "release_state": "released", "drop_level": 1,
                      "properties": None}}
        data = core.prune_data({"passives": {}}, gem, base)
        self.assertEqual(data["gems"]["Nova"]["tags"], ["cold"])
        self.assertEqual((data["bases"]["Cap"]["req"]["str"], data["bases"]["Cap"]["values"]), (9, {"armour": 7}))
        self.assertEqual((data["bases"]["Band"]["req"], data["bases"]["Band"]["values"]), ({}, {}))

    def test_the_class_start_is_not_a_spent_point(self):
        def tile(name):
            return {"id": name, "name": name, "is_notable": False, "is_keystone": False, "is_free": False, "is_ascendancy_starting_node": False}
        data = core.prune_data({"roots": [7], "passives": {"7": tile("WITCH"), "8": tile("Cast Speed")}}, {}, {})
        self.assertEqual([p["free"] for p in data["passives"].values()], [True, False])
        self.assertEqual(core.compare_passives({"passives": ["WITCH", "Cast Speed"]}, {"passives": ["WITCH"]}, data)[1]["planned"], 1)

    def test_warns_about_quests_left_off_and_names_the_main_skill(self):
        self.assertEqual(self.result["warnings"], [])
        config = '<Config><ConfigSet id="1"><Input boolean="false" name="questAct 1"/></ConfigSet></Config>'
        text = POB.replace("</PathOfBuilding2>", config + "</PathOfBuilding2>").replace(
            "</Build>", '<PlayerStat stat="SpiritUnreserved" value="-99"/></Build>')
        result = core.analyze(self.plan, core.parse_pob(text, DATA), DATA, {})
        self.assertEqual(len(result["warnings"]), 2)
        self.assertIn("Ice Nova", next(r["name"] for r in result["stats"] if "cost" in r["name"]))

    def test_quest_rewards_survive_an_import_that_drops_them(self):
        def save(*inputs):
            return '<Config><ConfigSet id="1">' + "".join(inputs) + "</ConfigSet></Config>"
        ticked, choice = '<Input boolean="true" name="questAct 1A"/>', '<Input name="questAct 4B" string="+5% Fire"/>'
        off = '<Input boolean="false" name="questAct 1A"/>'
        text, kept, filled = core.keep_quests(save(ticked, choice), [])
        self.assertEqual((text, kept, filled), (save(ticked, choice), [ticked, choice], False))
        self.assertEqual(core.keep_quests(save(off), kept), (save(ticked, choice), kept, True))
        self.assertEqual(core.keep_quests(save(off), []), (save(off), [], False))

    def test_quest_rewards_that_came_as_passives_are_not_added_twice(self):
        off, ticked = ('<Input boolean="%s" name="questAct 1A"/>' % x for x in ("false", "true"))
        save = f'<Tree activeSpec="2"><Spec nodes="1"/><Spec nodes="1,46213"/></Tree><Config>{off}</Config>'
        self.assertEqual(core.keep_quests(save, [ticked]), (save, [ticked], False))
        other = save.replace('activeSpec="2"', 'activeSpec="1"')
        self.assertEqual(core.keep_quests(other, [ticked]), (other.replace(off, ticked), [ticked], True))
        text = POB.replace('nodes="1,2,4,99"', 'nodes="1,2,4,99,46213"').replace(
            "</PathOfBuilding2>", f'<Config><ConfigSet id="1">{off}</ConfigSet></Config></PathOfBuilding2>')
        self.assertEqual(core.parse_pob(text, DATA)["warnings"], [])

    def test_recalculated_stats_replace_the_saved_ones(self):
        text = '<Build><PlayerStat stat="Spirit" value="1"/><PlayerStat stat="Odd" value="2"/></Build>'
        self.assertEqual(core.put_stats(text, {"Spirit": 200}), text.replace('value="1"', 'value="200"'))

    def test_pasted_item_is_matched_against_the_plan(self):
        raw = "Rarity: RARE\nNew Crown\nAncestral Tiara\nImplicits: 0\n+100 to maximum Life\n+40% to Cold Resistance"
        slot = item_check.plan_match(self.plan, self.mine, {"raw": raw, "slots": [{"slot": "Helmet"}]})["slots"][0]
        self.assertLess(slot["match_before"], 100)
        self.assertEqual(slot["match_after"], 100)
        with self.assertRaises(core.BuildError):
            item_check.check_item(POB, "not an item")

    def gear_slot(self, **after):
        before = {"Life": 1200, "EnergyShield": 800, "Mana": 700, "ManaRegenRecovery": 40, "ChaosResist": 20}
        element = {k: after.pop(k, [50, 50]) for k in ("FireResist", "ColdResist", "LightningResist")}
        damage = after.pop("damage", 1000)
        return {"slot": "Helmet", "before": before, "after": {**before, **after}, "acts": [{"penalty": -60, **element}],
                "skills": [{"name": "Snap", "dps": [1000, damage], "perSecond": [140, 140]}]}

    def test_verdict_weighs_what_the_build_needs(self):
        for change, expected in (({}, "same"), ({"Life": 1500}, "better"), ({"EnergyShield": 500}, "worse"),
                                 ({"damage": 1200}, "better"), ({"ColdResist": [-26, 10]}, "better"),
                                 ({"ColdResist": [75, 75], "Life": 1190}, "same"),
                                 ({"Life": 1500, "damage": 1200, "SpiritUnreserved": -20}, "worse")):
            with self.subTest(change):
                self.assertEqual(item_check.verdict(self.gear_slot(**change))["call"], expected)
        mixed = item_check.verdict(self.gear_slot(Life=900, ColdResist=[-26, 10]))
        self.assertEqual((mixed["gains"], mixed["costs"]), (["cold resistance"], ["life and energy shield"]))

    def test_flask_verdict(self):
        worn = {"total": 534, "refill": 13.3}
        for new, expected in (({"total": 310, "refill": 20}, "worse"), ({"total": 560, "refill": 13.3}, "same"),
                              ({"total": 640, "refill": 13.3}, "better")):
            slot = {"slot": "Flask 2", "flask": {"before": worn, "after": new}}
            self.assertEqual(item_check.verdict(slot)["call"], expected)

    def test_export_code_reads_like_the_file(self):
        code = base64.urlsafe_b64encode(zlib.compress(POB.encode())).decode().rstrip("=")
        self.assertEqual(core.parse_pob(code, DATA), self.mine)

    def test_bad_input_gets_a_plain_message(self):
        for text in ("hello", "<PathOfBuilding/>", "<a", "<!DOCTYPE x><PathOfBuilding2/>", ""):
            with self.subTest(text), self.assertRaises(core.BuildError):
                core.parse_pob(text, DATA)
        for text in ("{}", "[]", "nope", '{"skills": [{"name": "x"}]}', '{"passives": [1]}'):
            with self.subTest(text), self.assertRaises(core.BuildError):
                core.parse_plan(text, DATA)

    def test_one_point_off_the_plan_reads_as_one(self):
        def title(count):
            passives = {"off_plan_count": count, "off_plan": [], "next": [], "spent": 10}
            return core.rank_gaps([], 0, passives, [], {}, [], {"passives": 1})[0]["title"]
        self.assertEqual(title(1), "1 passive point is off the plan")
        self.assertEqual(title(2), "2 passive points are off the plan")

    def test_plan_changes(self):
        self.assertIsNone(core.plan_changes(self.plan, self.plan, DATA))
        newer = json.loads(PLAN)
        newer["build"]["content"]["passives"] = ["cast1", "other"]
        changes = core.plan_changes(self.plan, core.parse_plan(json.dumps(newer), DATA), DATA)
        self.assertEqual(changes["passives"], {"added": ["Iron Will"], "removed": ["Raw Power"]})

    def test_an_email_address_is_not_shown_as_the_author(self):
        for author, shown in (("someone@example.com", None), ("Guide Writer", "Guide Writer")):
            raw = core.json.dumps({"name": "X", "author": author, "passives": ["a"]})
            self.assertEqual(core.parse_plan(raw, DATA)["author"], shown)


if __name__ == "__main__":
    unittest.main()
