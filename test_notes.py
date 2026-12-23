"""Run: python -m unittest   (from this folder). Covers what came from poe2-build-forge: a build as it is, and the player's own notes."""
import json
import unittest

import builds
import core
import notes
import server
import test_builds
from test_builds import GAME, GEMS, PLAN, by_id, made

setUpModule = test_builds.setUpModule
GROUP = f'<Skill enabled="true"><Gem gemId="{GEMS}SkillGemIceNova"/><Gem gemId="{GEMS}SupportGemEcho"/></Skill>'
SAVE = f"""<PathOfBuilding2><Build level="20" className="Monk" ascendClassName="Invoker"/><Notes>^1Hit ^xFF0000things</Notes>
<Tree activeSpec="1"><Spec nodes="2,3,4,999"><WeaponSet1 nodes="3"/><WeaponSet2 nodes="4,999"/></Spec></Tree>
<Skills activeSkillSet="1"><SkillSet id="1">{GROUP}{GROUP}</SkillSet></Skills>
<Items activeItemSet="1"><Item id="1">Rarity: RARE
Doom Crown
Ancestral Tiara
Implicits: 0
+50 to maximum Life</Item>
<Item id="2">Rarity: UNIQUE
Storm Loop
Sapphire Ring
Implicits: 0</Item>
<ItemSet id="1"><Slot name="Helmet" itemId="1"/><Slot name="Ring 1" itemId="2"/></ItemSet></Items></PathOfBuilding2>"""


def plain(mine_too=None):
    out = builds.plain(core.parse_pob(SAVE, GAME, "Storms"), {}, GAME, mine_too)
    return out, json.loads(out["text"])


class Plain(unittest.TestCase):
    def test_a_path_of_building_save_becomes_a_game_file(self):
        out, doc = plain()
        self.assertEqual((doc["name"], doc["ascendancy"], doc["description"]), ("Storms", "Monk2", "Hit things"))
        self.assertEqual(doc["passives"], [{"id": "n2"}, {"id": "n3", "weapon_set": 1}, {"id": "n4", "weapon_set": 2}])
        self.assertEqual(doc["skills"], [{"id": GEMS + "SkillGemIceNova", "level_interval": [1, 100],  # the second, equal group is dropped
                                          "support_skills": [{"id": GEMS + "SupportGemEcho", "level_interval": [1, 100]}]}])
        rows = by_id(doc["inventory_slots"], "inventory_id")
        self.assertIn("+50 to maximum Life", rows["Helm1"]["additional_text"])
        self.assertEqual((rows["Ring1"]["unique_name"], rows["Ring1"]["level_interval"]), ("Storm Loop", [1, 100]))
        self.assertIn("1 passives", out["notes"][0])  # a point the data does not know is said, never dropped in silence

    def test_a_build_file_keeps_its_own_words_and_gets_no_advice(self):
        out = builds.plain(core.parse_plan(json.dumps(PLAN), GAME), PLAN, GAME)
        doc = json.loads(out["text"])
        self.assertEqual(doc["skills"][0]["additional_text"], "Your main skill.")
        self.assertEqual((doc["skills"][0]["level_interval"], doc["skills"][1]["level_interval"]), ([6, 100], [1, 100]))
        self.assertNotRegex(out["text"], "DO NEXT|Put this in|Take 1")

    def test_a_point_listed_again_is_written_once_for_each_weapon_set(self):
        plan = {"name": "Twice", "passives": ["n2", {"id": "n2"}, {"id": "n2", "weapon_set": 2}, {"id": "n2", "weapon_set": 2}]}
        doc = json.loads(builds.plain(core.parse_plan(json.dumps(plan), GAME), plan, GAME)["text"])
        self.assertEqual(doc["passives"], [{"id": "n2"}, {"id": "n2", "weapon_set": 2}])


class Notes(unittest.TestCase):
    def test_notes_survive_a_new_export(self):
        doc = plain()[1]
        doc["passives"][1]["additional_text"] = "<b>{Mine}"
        doc["skills"][0]["support_skills"][0]["additional_text"] = "Swap for bosses"
        mine = notes.take(doc)
        again = plain(mine)[1]
        self.assertEqual((again["passives"][1]["additional_text"], again["skills"][0]["support_skills"][0]["additional_text"]), ("<b>{Mine}", "Swap for bosses"))
        self.assertEqual(notes.take(again), mine)

    def test_a_note_goes_above_the_advice_and_is_not_said_twice(self):
        helm = made(mine_too={"slot Helm1": "Never sell \u2013 <pink>{ever}"})[1]["inventory_slots"][0]["additional_text"]
        self.assertTrue(helm.startswith("Never sell - "), helm)
        self.assertIn("Doom Crown", helm)
        nova = made(mine_too={"skill SkillGemIceNova": "Your main skill."})[1]["skills"][0]["additional_text"]
        self.assertEqual(nova.count("Your main skill."), 1)

    def test_a_note_with_no_place_is_said(self):
        self.assertTrue(any("1 of your own notes" in x and "nX" in x for x in made(mine_too={"passive nX": "gone"})[0]["notes"]))

    def test_charms_are_told_apart_by_place_or_by_order(self):
        for rows in ([{}, {}, {}], [{}, {"slot_x": 1}, {"slot_x": 2}]):
            doc = {"inventory_slots": [{"inventory_id": "Charm1", "additional_text": str(n), **x} for n, x in enumerate(rows)]}
            self.assertEqual(notes.take(doc), {"slot Charm1": "0", "slot Charm1@1": "1", "slot Charm1@2": "2"})


class LevelRanges(unittest.TestCase):
    def test_gems_and_gear_always_carry_one(self):
        for plan in (PLAN, None):  # the game showed no gear hint without one
            doc = made(plan)[1]
            rows = doc["skills"] + doc["inventory_slots"] + [x for s in doc["skills"] if isinstance(s, dict) for x in s.get("support_skills", [])]
            self.assertTrue(rows)
            self.assertEqual([x for x in rows if not (isinstance(x, dict) and "level_interval" in x)], [])


class Server(test_builds.Server):
    """The same made-up folder, with the two new requests."""

    def test_plain_needs_no_character(self):
        out = server.game_build({"plan": self.body["plan"], "plain": True})
        self.assertEqual((builds.problems(out["text"], GAME), out["own"]), ([], 0))
        self.assertNotIn("DO NEXT", out["text"])

    def test_own_notes_are_kept_for_one_build_until_forgotten(self):
        mine = {"name": "Mine", "passives": [{"id": "n3", "additional_text": "My own words"}]}
        self.assertEqual(server.keep_notes({**self.body, "text": json.dumps(mine)}), {"own": 1})
        self.assertIn("My own words", server.game_build(self.body)["text"])
        self.assertNotIn("My own words", server.game_build({"character": self.body["character"]})["text"])
        for text in (server.game_build(self.body)["text"], json.dumps({"name": "x", "passives": ["n2"]}), "nonsense"):
            with self.assertRaises(core.BuildError):
                server.keep_notes({**self.body, "text": text})
        self.assertEqual(server.game_build(self.body)["own"], 1)  # a refused file leaves the old notes alone
        server.keep_notes({**self.body, "clear": True})
        self.assertNotIn("My own words", server.game_build(self.body)["text"])


if __name__ == "__main__":
    unittest.main()
