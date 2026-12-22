import tempfile
import unittest
from unittest import mock

import core
import masters
import server


class Masters(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        swap = mock.patch.object(server, "CACHE", server.Path(folder.name))
        swap.start()
        self.addCleanup(swap.stop)

    def marks(self, who, mark):
        shown = next(m for m in server.atlas_masters({})["masters"] if m["name"] == who)
        return [p["name"] for row in shown["rows"] for p in row if p[mark]]

    def test_every_master_has_four_rows_of_three_with_their_own_names(self):
        shown = masters.view({})["masters"]
        self.assertEqual([[len(row) for row in m["rows"]] for m in shown], [[3] * 4] * 3)
        self.assertEqual(len({p["name"] for m in shown for row in m["rows"] for p in row}), 36)

    def test_marks_are_kept_between_visits_and_a_row_holds_one(self):
        for name in ("Breeding Season", "Will of the Draiocht", "Mighty Prey"):
            server.atlas_masters({"master": "Hilda", "passive": name, "mark": "planned"})
        self.assertEqual(self.marks("Hilda", "planned"), ["Mighty Prey", "Will of the Draiocht"])
        self.assertEqual(self.marks("Hilda", "taken"), [])

    def test_planned_and_taken_are_apart_and_a_second_press_takes_a_mark_off(self):
        for mark in ("planned", "taken", "planned"):
            server.atlas_masters({"master": "Jado", "passive": "Long Days", "mark": mark})
        self.assertEqual((self.marks("Jado", "planned"), self.marks("Jado", "taken")), ([], ["Long Days"]))

    def test_a_press_can_say_on_or_off_so_an_old_page_does_not_flip_it(self):
        for on, left in ((True, ["Long Days"]), (True, ["Long Days"]), (False, []), (False, [])):
            server.atlas_masters({"master": "Jado", "passive": "Long Days", "mark": "taken", "on": on})
            self.assertEqual(self.marks("Jado", "taken"), left)

    def test_one_master_is_active_at_a_time(self):
        server.atlas_masters({"active": "Hilda"})
        self.assertEqual(server.atlas_masters({"active": "Doryani"})["active"], "Doryani")
        self.assertEqual(server.atlas_masters({"active": ""})["active"], "")

    def test_wrong_names_are_refused_and_change_nothing(self):
        server.atlas_masters({"active": "Hilda"})
        for wrong in ({"active": "Nobody"}, {"active": ["Hilda"]}, {"master": "Hilda", "passive": "Long Days", "mark": "taken"},
                      {"master": "Hilda", "passive": "Mighty Prey", "mark": "best"},
                      {"master": ["Hilda"], "passive": "Mighty Prey", "mark": "taken"}):
            with self.subTest(wrong), self.assertRaises(core.BuildError):
                server.atlas_masters(wrong)
        self.assertEqual(server.atlas_masters({})["active"], "Hilda")
        self.assertEqual(self.marks("Hilda", "taken"), [])

    def test_a_saved_name_that_is_gone_is_left_out(self):
        server.save_json("my-masters.json", {"active": "Old", "planned": ["Gone", "Mighty Prey"], "taken": None})
        self.assertEqual(server.atlas_masters({})["active"], "")
        self.assertEqual(self.marks("Hilda", "planned"), ["Mighty Prey"])


if __name__ == "__main__":
    unittest.main()
