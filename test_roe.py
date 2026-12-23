import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import core
import roe

STATE = {"plans": [{"id": "p1", "name": "Frost Witch"}, {"id": "p2", "name": "Bow Ranger"}, {"id": "p3", "name": "Broken", "error": "x"}],
         "characters": [{"id": "c1", "name": "Mine"}], "filters": [{"id": "f1", "name": "Base"}, {"id": "f2", "name": "Used", "in_use": True}],
         "settings": {"plan": "p2", "character": "gone"}}


class Commands(unittest.TestCase):
    def run_command(self, *words, **replace):
        calls = {"state": mock.Mock(return_value=STATE), "save_json": mock.Mock(), **replace}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.multiple(roe.server, **calls), redirect_stdout(out), redirect_stderr(err):
            code = roe.main(list(words))
        return code, json.loads(out.getvalue() or "null"), err.getvalue()

    def test_the_last_choice_is_used_and_a_lone_character_needs_no_choice(self):
        analyze = mock.Mock(return_value={"gaps": []})
        self.assertEqual(self.run_command("check", analyze=analyze)[0], 0)
        self.assertEqual({k: analyze.call_args[0][0][k] for k in ("plan", "character")}, {"plan": "p2", "character": "c1"})

    def test_a_build_can_be_named_in_part(self):
        analyze = mock.Mock(return_value={})
        self.run_command("check", "--plan", "frost", analyze=analyze)
        self.assertEqual(analyze.call_args[0][0]["plan"], "p1")

    def test_an_unclear_name_is_explained(self):
        code, out, err = self.run_command("check", "--plan", "r", analyze=mock.Mock())
        self.assertEqual((code, out), (1, None))
        self.assertIn("Frost Witch", err)

    def test_a_failure_is_one_plain_line(self):
        code, _, err = self.run_command("check", analyze=mock.Mock(side_effect=core.BuildError("No build yet.")))
        self.assertEqual((code, err), (1, "No build yet.\n"))

    def test_a_game_build_goes_to_a_new_file_and_to_the_game_only_when_asked(self):
        make = mock.Mock(return_value={"text": "{}", "preview": "p", "saved": None})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.build"
            code, out, _ = self.run_command("build", "--file", str(path), game_build=make)
            self.assertEqual((code, out, path.read_text()), (0, {"preview": "p", "saved": None}, "{}"))
            self.assertEqual((make.call_args[0][0]["save"], make.call_args[0][0]["stages"]), (False, False))
            self.assertEqual(self.run_command("build", "--file", str(path), game_build=make)[0], 1)
        self.run_command("build", "--save", game_build=make)
        self.assertTrue(make.call_args[0][0]["save"])

    def test_setup_answers_keep_their_kind(self):
        save = mock.Mock(return_value={})
        self.run_command("setup", "league=My League", "sound_from=10", 'always_show=["Orb"]', "game=", save_setup=save)
        save.assert_called_once_with({"league": "My League", "sound_from": 10, "always_show": ["Orb"], "game": ""})

    def test_the_build_can_be_assessed_before_everything_is_there(self):
        for part, sent in (("plans", {"character": "c1"}), ("characters", {"plan": "p2"})):
            look = mock.Mock(return_value={})
            self.run_command("assess", state=mock.Mock(return_value={**STATE, part: []}), assessment=look)
            self.assertEqual({k: v for k, v in look.call_args[0][0].items() if v and k != "goals"}, sent)

    def test_a_found_character_can_be_turned_down(self):
        look, keep = mock.Mock(return_value={}), mock.Mock()
        self.run_command("assess", "--character", "none", assessment=look, keep_choice=keep)
        self.assertEqual((look.call_args[0][0]["plan"], look.call_args[0][0]["character"]), ("p2", None))
        self.assertEqual(keep.call_args[0][1], "none")
        declined = {**STATE, "settings": {"plan": "p2", "character": "none"}}
        self.run_command("assess", state=mock.Mock(return_value=declined), assessment=look)
        self.assertIsNone(look.call_args[0][0]["character"])
        code, _, err = self.run_command("check", state=mock.Mock(return_value=declined), analyze=mock.Mock())
        self.assertEqual(code, 1)
        self.assertIn("needs a character", err)

    def test_a_named_plan_is_remembered(self):
        keep = mock.Mock()
        self.run_command("assess", "--plan", "frost", assessment=mock.Mock(return_value={}), keep_choice=keep)
        keep.assert_called_once_with("p1", "c1", {})

    def test_a_named_character_brings_its_own_build(self):
        two = {**STATE, "characters": [*STATE["characters"], {"id": "c9", "name": "Knight", "last": {"plan": "p1", "goals": {"life": 5}}}]}
        look = mock.Mock(return_value={})
        self.run_command("check", "--character", "knight", state=mock.Mock(return_value=two), analyze=look, keep_choice=mock.Mock())
        self.assertEqual({k: look.call_args[0][0][k] for k in ("plan", "character", "goals")}, {"plan": "p1", "character": "c9", "goals": {"life": 5}})

    def test_removing_and_putting_back(self):
        remove = mock.Mock(return_value={})
        self.run_command("remove", "p1", remove=remove)
        self.run_command("remove", "p1-5", "--back", remove=remove)
        self.assertEqual([x[0][0] for x in remove.call_args_list], [{"id": "p1"}, {"back": "p1-5"}])

    def test_unknown_atlas_points_and_missing_files_are_said(self):
        code, _, err = self.run_command("atlas", "--targets", "7,999", atlas=mock.Mock(return_value={"trees": [], "targets": ["7"]}))
        self.assertEqual(code, 1)
        self.assertIn("999", err)
        err = self.run_command("item", "not-there.txt", compare_item=mock.Mock())[2]
        self.assertEqual(err, "There is no file called not-there.txt.\n")

    def test_an_answer_and_its_undo(self):
        answer = mock.Mock(return_value={})
        self.run_command("answer", "style", "minion", answer=answer)
        self.assertEqual((answer.call_args[0][0]["id"], answer.call_args[0][0]["answer"]), ("style", "minion"))
        self.run_command("answer", "style", "--undo", answer=answer)
        self.assertIsNone(answer.call_args[0][0]["answer"])

    def test_wearing_an_item_and_taking_it_off(self):
        wear = mock.Mock(return_value={"worn": []})
        with mock.patch.object(roe, "read_text", return_value="Rarity: Rare"):
            self.run_command("wear", "Ring 1", "ring.txt", wear=wear)
        self.assertEqual(wear.call_args[0][0], {"character": "c1", "slot": "Ring 1", "item": "Rarity: Rare"})
        self.run_command("wear", "Ring 1", "--off", wear=wear)
        self.assertEqual(wear.call_args[0][0], {"character": "c1", "off": "Ring 1"})

    def test_the_trees_leave_out_the_drawing(self):
        self.assertEqual(self.run_command("tree", tree=mock.Mock(return_value={"steps": [1], "map": {"big": 1}}))[1], {"steps": [1]})
        atlas = mock.Mock(return_value={"targets": ["7", "8"], "trees": [{"name": "Main", "map": {"nodes": [
            {"id": "7", "name": "Storms", "kind": "notable", "stats": ["x"]}, {"id": "8", "name": "Small", "kind": "small", "stats": []}]}}]})
        self.assertEqual(self.run_command("atlas", atlas=atlas)[1]["trees"], [{"name": "Main"}])
        self.run_command("atlas", "--targets", "7,8", atlas=atlas)
        self.assertEqual(atlas.call_args[0][0], {"targets": ["7", "8"]})
        self.assertEqual([x["id"] for x in self.run_command("atlas", "--find", "storm", atlas=atlas)[1]], ["7"])

    def test_a_question_needs_no_quotes(self):
        ask = mock.Mock(return_value={"kind": "none"})
        self.assertEqual(self.run_command("ask", "supports", "for", "cyclone", "--level", "12", "--weapon", "sword", ask=ask)[1], {"kind": "none"})
        ask.assert_called_once_with({"question": "supports for cyclone", "level": 12, "weapon": "sword", "tag": None, "kind": None})
        self.run_command("ask", "war", "banner", "--character", "mine", ask=ask, keep_choice=mock.Mock())
        self.assertEqual({k: ask.call_args[0][0][k] for k in ("question", "character", "plan")},
                         {"question": "war banner", "character": "c1", "plan": "p2"})

    def test_supports_can_count_a_skill_the_save_lacks(self):
        make = mock.Mock(return_value={})
        self.run_command("supports", "--add", "charged slash", "--tier", "2", first_supports=make)
        self.assertEqual({k: make.call_args[0][0][k] for k in ("character", "add", "tier")}, {"character": "c1", "add": ["charged slash"], "tier": 2})

    def test_the_filter_starts_from_the_one_in_use(self):
        make = mock.Mock(return_value={})
        self.run_command("filter", make_filter=make)
        self.assertEqual(make.call_args[0][0]["filter"], "f2")


if __name__ == "__main__":
    unittest.main()
