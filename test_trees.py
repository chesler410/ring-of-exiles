"""Run: python -m unittest   (from this folder). Uses made-up trees, so it needs no game files."""
import json
import tempfile
import unittest
from pathlib import Path

import core
import trees


def lua(value):
    if isinstance(value, dict):
        body = ",\n".join(f"{f'[{k}]' if isinstance(k, int) else k}={lua(v)}" for k, v in value.items())
        return "{\n" + body + "\n}"
    if isinstance(value, bool):
        return str(value).lower()
    return json.dumps(value)


def node(name, *links, group=1, **more):
    return {"connections": {i: {"id": x, "orbit": 0} for i, x in enumerate(links, 1)}, "group": group, "orbit": 0,
            "orbitIndex": 0, "name": name, "stats": {1: f"gives {name}"}, **more}


CHOICES = {i: {"name": x, "stats": {1: f"+5 to {x}"}} for i, x in enumerate(("Strength", "Dexterity", "Intelligence"), 1)}
# start 1 - 2 - 3 - 4(Big) and 3 - 5(attribute) - 6 - 7(Far), 2 - 8(attribute), 4 - 9(bridge, unplanned) - 10 - 11(Island)
NODES = {
    1: node("SIX", 2, 20, 30, classesStart={1: "Shadow", 2: "Monk"}),
    2: node("Small A", 3, 8), 3: node("Small B", 4, 5), 4: node("Big", 9, isNotable=True),
    5: node("Attribute", 6, isAttribute=True, options=CHOICES), 6: node("Small C", 7), 7: node("Far", isNotable=True),
    8: node("Attribute", isAttribute=True, options=CHOICES), 9: node("Bridge", 10), 10: node("Small D", 11),
    11: node("Island", isNotable=True), 12: node("Picture", 2, isOnlyImage=True),
    13: node("Anointed", 9, isNotable=True),
    14: node("Fancy", 2, isSwitchable=True, options={"Monk": {"name": "Monkish", "stats": {1: "gives calm"}}}),
    20: node("Invoker", 21, ascendancyName="Invoker", isAscendancyStart=True, group=2),
    21: node("Calm", 22, ascendancyName="Invoker", group=2),
    22: node("Storm", ascendancyName="Invoker", isNotable=True, group=2),
    40: node("Jewel Socket", 8, isJewelSocket=True),
    50: node("RANGER", 51, classesStart={1: "Ranger"}), 51: node("Small E", 52), 52: node("Aim", isNotable=True),
    30: node("Assassin", 31, ascendancyName="Assassin", isAscendancyStart=True, group=2),
    31: node("Stab", ascendancyName="Assassin", isNotable=True, group=2),
}
NODES = {k: {**n, "stringId": f"n{k}", "skill": k} for k, n in NODES.items()}
TREE = {"nodes": NODES, "groups": {1: {"x": 10.5, "y": -20}, 2: {"x": 900, "y": 0}},
        "constants": {"orbitRadii": {1: 0, 2: 82}, "orbitAnglesByOrbit": {1: {1: 0}, 2: {1: 0, 2: 1.5707963267949}}},
        "classes": {1: {"name": "Monk", "integerId": 10, "ascendancies": {1: {"name": "Invoker", "internalId": "Monk2"}}},
                    2: {"name": "Shadow", "integerId": 4, "ascendancies": {1: {"name": "Assassin", "internalId": "Shadow1"}}}}}


def install(folder, **versions):
    for name, data in versions.items():
        (Path(folder) / "TreeData" / name).mkdir(parents=True)
        (Path(folder) / "TreeData" / name / "tree.lua").write_text("return " + data, encoding="utf-8")
    return folder


def save(nodes, inner="", **more):
    extra = "".join(f' {k}="{v}"' for k, v in more.items())
    return (f'<PathOfBuilding2><Build level="20"/><Tree activeSpec="1"><Spec nodes="{nodes}" classInternalId="10" '
            f'ascendancyInternalId="Monk2"{extra}>{inner}</Spec></Tree></PathOfBuilding2>')


def view(plan, mine, text=None, stats=None, **more):
    return trees.passive_view({"passives": [f"n{x}" for x in plan], **more},
                              {"passives": [f"n{x}" for x in mine], "stats": stats or {}}, LOADED, text)


def ids(steps):
    return [int(x["id"]) for x in steps]


def setUpModule():
    global LOADED
    with tempfile.TemporaryDirectory() as folder:
        LOADED = trees.load_passive(install(folder, **{"0_5": "{}", "0_12": "{}", "1_0": lua(TREE), "legion": "{}"}))


class Loading(unittest.TestCase):
    def test_newest_version_is_read_and_lua_text_survives(self):
        self.assertEqual(LOADED["version"], "1_0")
        self.assertEqual(trees.read_lua('return {a="x=1, [2]={\\"q\\"}",[3]={b=-1.5,c=true,},["d e"]="it\\\'s"}'),
                         {"a": 'x=1, [2]={"q"}', "3": {"b": -1.5, "c": True}, "d e": "it's"})

    def test_links_work_both_ways_and_pictures_are_left_out(self):
        self.assertEqual(LOADED["near"]["2"], {"1", "3", "8", "14"})
        self.assertNotIn("12", LOADED["nodes"])

    def test_missing_or_broken_tree_is_a_plain_message(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(core.BuildError):
                trees.load_passive(folder)
            with self.assertRaises(core.BuildError):
                trees.load_passive(install(folder, **{"1_0": "{nodes={"}))

    def test_an_orbit_position_is_turned_into_a_point(self):
        x, y = trees.place(10, 20, 82, 1.5707963267949)
        self.assertEqual((round(x), round(y)), (92, 20))


class Order(unittest.TestCase):
    def walkable(self, out, owned):
        near, owned = LOADED["near"], {str(x) for x in owned} | {"1", "20"}
        for step in out["steps"] + out["ascendancy_steps"]:
            self.assertTrue(near[step["id"]] & owned, step["name"])
            owned.add(step["id"])

    def test_a_walkable_plan_keeps_its_own_order(self):
        out = view([2, 3, 5, 6, 7, 4], [2])
        self.assertEqual((out["order"], ids(out["steps"])), ("plan", [3, 5, 6, 7, 4]))
        self.walkable(out, [2])

    def test_a_shuffled_plan_goes_to_the_nearest_notable_first(self):
        out = view([7, 6, 4, 5, 3, 2], [2])
        self.assertEqual((out["order"], ids(out["steps"])), ("near", [3, 4, 5, 6, 7]))
        self.assertEqual([x["goal"] for x in out["steps"]], ["Big", "Big", "Far", "Far", "Far"])
        self.walkable(out, [2])

    def test_points_missing_from_the_plan_are_added_and_marked(self):
        out = view([2, 3, 4, 10, 11, 13], [2, 3, 4])
        self.assertEqual([(int(x["id"]), x["bridge"]) for x in out["steps"]], [(9, True), (10, False), (11, False), (13, False)])
        self.walkable(out, [2, 3, 4])

    def test_a_single_far_notable_may_be_an_anoint_so_it_is_kept_apart(self):
        out = view([2, 3, 13], [2, 3])
        self.assertEqual((ids(out["steps"]), ids(out["apart"]), out["apart"][0]["points"]), ([], [13], 3))

    def test_a_lone_jewel_socket_is_kept_apart_too(self):
        out = view([2, 3, 40], [2, 3])
        self.assertEqual((ids(out["steps"]), ids(out["apart"]), out["apart"][0]["points"]), ([], [40], 2))

    def test_a_plan_for_another_class_starts_from_that_class(self):
        out = view([51, 52], [2, 3], save("2,3"))
        self.assertEqual((ids(out["steps"]), ids(out["off_plan"])), ([51, 52], [3, 2]))
        self.assertTrue(any("Ranger" in x for x in out["notes"]))
        self.assertFalse(view([2, 4], [2, 3], save("2,3"))["notes"])

    def test_duplicates_and_unknown_points_do_not_count_twice(self):
        out = view([2, 3, 2, 3, 99], [])
        self.assertEqual((ids(out["steps"]), out["points"]["planned"], out["unknown"]), ([2, 3], 2, 1))

    def test_nothing_taken_starts_at_the_class(self):
        self.assertEqual(ids(view([2, 3, 4], [])["steps"]), [2, 3, 4])

    def test_next_stops_at_a_notable_and_the_rest_is_later(self):
        out = view([2, 3, 4, 5, 6, 7], [2])
        state = {int(x["id"]): x["state"] for x in out["map"]["nodes"]}
        self.assertEqual([state[x] for x in (2, 3, 4, 5, 8)], ["taken", "next", "next", "later", "rest"])


class Points(unittest.TestCase):
    def test_ascendancy_is_counted_and_ordered_on_its_own(self):
        out = view([2, 22, 21], [1, 2, 20], save("1,2,20"))
        self.assertEqual((ids(out["steps"]), ids(out["ascendancy_steps"])), ([], [21, 22]))
        self.assertEqual((out["points"]["used"], out["points"]["ascendancy"], out["ascendancy"]), (1, 0, "Invoker"))

    def test_another_ascendancy_is_a_note_not_a_path(self):
        out = view([2, 31], [2, 21], save("2,21"))
        self.assertEqual(out["ascendancy_steps"], [])
        self.assertTrue(any("Assassin" in x and "Invoker" in x for x in out["notes"]))

    def test_off_plan_points_say_what_can_be_refunded_now(self):
        out = view([2, 3, 4], [2, 3, 4, 5, 6])
        self.assertEqual([(int(x["id"]), x["loose"]) for x in out["off_plan"]], [(6, True), (5, True)])
        out = view([2, 4], [2, 3, 4])
        self.assertEqual([(int(x["id"]), x["loose"]) for x in out["off_plan"]], [(3, False)])

    def test_weapon_set_points_count_once_for_both_sets(self):
        out = view([2, 3], [2, 3, 5, 4], save("2,3,4,5", '<WeaponSet1 nodes="4"/><WeaponSet2 nodes="5"/>'))
        self.assertEqual((out["points"]["used"], out["points"]["sets"], out["points"]["spent"]), (4, {"1": 1, "2": 1}, 3))

    def test_a_weapon_set_point_never_leads_to_a_normal_one(self):
        out = view([2, 3, 4, 10, 11, 9], [2, 3, 4], weapon_sets={"n9": 1})
        self.assertEqual([int(x["id"]) for x in out["steps"]], [9])
        self.assertEqual(out["steps"][0]["set"], 1)

    def test_class_versions_of_a_point_are_shown(self):
        out = view([2, 14], [2], save("2"))
        self.assertEqual((out["steps"][0]["name"], out["steps"][0]["stats"]), ("Monkish", ["gives calm"]))


class Away(unittest.TestCase):
    def test_the_map_says_how_many_points_away_a_passive_is(self):
        shown = {n["id"]: n.get("away") for n in view([2, 3], [2])["map"]["nodes"]}
        self.assertEqual((shown["2"], shown["3"], shown["4"]), (None, 1, 2))


class Attributes(unittest.TestCase):
    CHOSEN = '<Overrides><AttributeOverride strNodes="" dexNodes="" intNodes="8"/></Overrides>'

    def test_chosen_attribute_is_read_from_the_save(self):
        out = view([2, 3], [2, 8], save("2,8", self.CHOSEN))
        self.assertEqual((out["off_plan"][0]["name"], out["off_plan"][0]["stats"]),
                         ("Attribute: Intelligence", ["+5 to Intelligence"]))

    def test_a_shortage_points_at_the_nearest_attribute_on_the_plan(self):
        stats = {"Int": 20, "ReqInt": 25, "Str": 10, "ReqStr": 0}
        out = view([2, 3, 5, 6], [2, 3], save("2,3"), stats)
        short = out["short"][0]
        self.assertEqual((len(out["short"]), short["stat"], short["missing"], short["nodes"]), (1, "Intelligence", 5, 1))
        self.assertEqual([(x["id"], x["points"], x["on_plan"]) for x in short["take"]], [("5", 1, True)])
        self.assertEqual([x["choose"] for x in out["steps"]], ["Intelligence", ""])

    def test_a_shortage_can_be_fixed_by_changing_a_spare_attribute(self):
        out = view([2, 3], [2, 8], save("2,8", self.CHOSEN), {"Int": 40, "ReqInt": 20, "Dex": 7, "ReqDex": 12})
        self.assertEqual((out["short"][0]["stat"], out["short"][0]["change"]), ("Dexterity", [{"id": "8", "from": "Intelligence"}]))
        out = view([2, 3], [2, 8], save("2,8", self.CHOSEN), {"Int": 24, "ReqInt": 20, "Dex": 7, "ReqDex": 12})
        self.assertEqual(out["short"][0]["change"], [])


def stop(h, *links, **more):
    return {"hash": h, "connections": list(links), "position_clockwise": 0, "radius": 0, "splines": [0] * len(links)}, \
        {"hash": h, "id": f"a{h}", "name": f"N{h}", "is_notable": True, "stat_text": [], **more}


# 1 - 2 - 3 - 4, 1 - 5 - 4, 5 - 6, 4 - 7(free), and a second tree 50 - 51
STOPS = [stop(1, 2, 5, is_atlas_root=True, name=None, is_notable=False), stop(2, 3, is_notable=False), stop(3, 4, is_notable=False),
         stop(4, 7, stat_text=["+1 to maximum [MonsterModifiers|Monster Modifiers] on [Rarity|Rare] Monsters"]),
         stop(5, 6, 4, is_notable=False), stop(6), stop(7, is_free=True, is_notable=False),
         stop(50, 51, is_atlas_root=True, atlas_subtree={"id": "Ritual"}), stop(51, atlas_subtree={"id": "Ritual"})]
ATLAS = json.dumps({"roots": [1, 50], "orbit_radii": [0, 82], "skills_per_orbit": [1, 12],
                    "groups": [{"x": i, "y": 0, "passives": [a]} for i, (a, _) in enumerate(STOPS)],
                    "passives": {str(b["hash"]): b for _, b in STOPS}})


class Atlas(unittest.TestCase):
    def setUp(self):
        self.atlas = trees.load_atlas(ATLAS)

    def main(self, taken, targets):
        return trees.atlas_view(self.atlas, taken, targets)["trees"][0]

    def test_sub_trees_are_separate(self):
        out = trees.atlas_view(self.atlas, [], ["51"])
        self.assertEqual([(x["name"], len(x["map"]["nodes"]), ids(x["steps"])) for x in out["trees"]],
                         [("Main atlas", 7, []), ("Ritual", 2, [51])])

    def test_targets_share_the_cheapest_path(self):
        out = self.main([], ["4", "6"])
        self.assertEqual((ids(out["steps"]), out["cost"], out["exact"]), ([5, 4, 6], 3, True))

    def test_no_targets_walks_the_whole_tree_only_when_asked(self):
        self.assertEqual(self.main(["5"], [])["steps"], [])
        self.assertEqual(ids(self.main(["5"], ["5"])["steps"]), [])

    def test_free_points_cost_nothing(self):
        self.assertEqual(self.main([1, 2, 3, 4], [7])["cost"], 0)

    def test_many_targets_still_give_a_walkable_order(self):
        out = self.main([], [2, 3, 4, 5, 6, 7])
        owned = {"1"}
        for step in out["steps"]:
            self.assertTrue(self.atlas["near"][step["id"]] & owned)
            owned.add(step["id"])
        self.assertEqual(len(out["steps"]), 6)

    def test_harder_monsters_are_flagged_and_markup_is_removed(self):
        step = self.main([], ["4"])["steps"][-1]
        self.assertEqual(step["stats"], ["+1 to maximum Monster Modifiers on Rare Monsters"])
        self.assertEqual(step["harder"], ["Tougher monsters"])

    def test_reward_lines_are_not_flagged(self):
        for line in ("10% chance for Rogue Exiles to drop an additional Waystone", "35% increased Medallions found",
                     "15% increased Rarity of Items Dropped by Unique Monsters", "5% increased effect of Explicit Modifiers on Tablets",
                     "300% increased chance of Shrines", "Ritual Altars allow rerolling Favours an additional time"):
            self.assertEqual(trees.harder([line]), [], line)
        for line, label in (("1 Rare Monster per Area is Duplicated", "More monsters"),
                            ("75% increased Rare Monsters", "More monsters"),
                            ("10% chance to summon an additional boss", "More monsters"),
                            ("Atziri's Temple has +1 Area Level", "Tougher monsters"),
                            ("Minions of Essence Monsters are Empowered", "Tougher monsters")):
            self.assertEqual(trees.harder([line]), [label], line)

    def test_a_tick_that_is_not_joined_up_is_noted(self):
        self.assertTrue(self.main(["6"], [])["notes"])
        self.assertFalse(self.main(["5", "6"], [])["notes"])

    def changed(self, taken, targets, **change):
        now = trees.atlas_view(self.atlas, taken, targets)
        return trees.atlas_change(self.atlas, now, change)

    def test_a_far_point_is_taken_with_the_cheapest_way_to_it(self):
        out = self.changed([], [], take=["3"])
        self.assertEqual((out["taken"], out["did"]["take"]), (["2", "3"], ["2", "3"]))
        self.assertIn("N2", out["said"])
        self.assertEqual(self.changed(["2"], [], take=["3"])["did"]["take"], ["3"])
        self.assertEqual(self.changed(["2"], [], take=["2"])["did"]["take"], [])

    def test_the_way_follows_the_planned_path_when_there_is_one(self):
        shown = {n["id"]: n for n in self.main([], ["3"])["map"]["nodes"]}
        self.assertEqual((shown["3"]["on_way"], shown["3"]["away"]), (["2"], 2))
        self.assertEqual({n["id"]: n["on_way"] for n in self.main([], ["2", "3", "4"])["map"]["nodes"]}["4"], ["2", "3"])
        self.assertEqual({n["id"]: n["on_way"] for n in self.main([], [])["map"]["nodes"]}["4"], ["5"])

    def test_a_point_that_holds_others_is_not_unticked_alone(self):
        shown = {n["id"]: n for n in self.main(["5", "6", "4"], [])["map"]["nodes"]}
        self.assertEqual((sorted(shown["5"]["holds"]), shown["6"]["holds"], shown["1"]["holds"]), (["4", "6"], [], []))
        out = self.changed(["5", "6", "4"], [], drop=["5"])
        self.assertEqual((out["taken"], out["did"]["drop"]), (["5", "6", "4"], []))
        self.assertIn("Nothing changed", out["said"])
        self.assertEqual(self.changed(["5", "6", "4"], [], drop=["5", "4", "6"])["taken"], [])
        self.assertEqual(self.changed(["2", "3", "4", "5"], [], drop=["5"])["taken"], ["2", "3", "4"])  # still joined the other way

    def test_a_loose_tick_can_be_joined_up_or_taken_off(self):
        shown = {n["id"]: n for n in self.main(["6"], [])["map"]["nodes"]}
        self.assertEqual((shown["6"]["on_way"], shown["6"]["holds"]), (["5"], []))
        self.assertEqual(self.changed(["6"], [], take=["6"])["taken"], ["6", "5"])
        self.assertEqual(self.changed(["6"], [], drop=["6"])["taken"], [])

    def test_undo_puts_back_exactly_what_changed(self):
        for taken, targets, change in ((["5"], [], {"take": ["4"]}), (["5", "6", "4"], ["4"], {"drop": ["5", "6", "4"]}),
                                       (["6"], [], {"drop": ["6"]}), ([], ["4"], {"aim": ["6"]}), ([], ["4"], {"unaim": ["4"]})):
            with self.subTest(change):
                out = self.changed(taken, targets, **change)
                did = out["did"]
                self.assertTrue(any(did.values()))
                back = self.changed(out["taken"], out["targets"], take=did["drop"], drop=did["take"], aim=did["unaim"],
                                    unaim=did["aim"], exact=True)
                self.assertEqual((set(back["taken"]), set(back["targets"])), (set(taken), set(targets)))
                self.assertIsNone(back["did"])

    def test_undo_never_cuts_off_newer_ticks(self):
        out = self.changed(["5", "6"], [], drop=["5"], exact=True)
        self.assertEqual((out["taken"], out["said"][:15]), (["5", "6"], "Nothing changed"))

    def test_wrong_changes_are_refused(self):
        for wrong in ({"take": ["999"]}, {"take": ["1"]}, {"take": "4"}, {"aim": [["4"]]}, {"drop": [{}]}):
            with self.subTest(wrong), self.assertRaises(core.BuildError):
                self.changed([], [], **wrong)

    def test_a_link_marked_straight_is_straight(self):
        data = json.loads(ATLAS)
        data["groups"][0]["passives"][0]["splines"] = [2147483647, 1]
        self.assertEqual([x[2] for x in trees.read_atlas(data)["links"][:2]], [None, (2, -82, 82)])

    def test_unknown_ids_are_ignored_and_bad_data_is_a_plain_message(self):
        self.assertEqual(self.main(["nope", 999], ["x"])["steps"], [])
        for raw in ("", "[]", "{}", "<html>"):
            with self.assertRaises(core.BuildError):
                trees.load_atlas(raw)


if __name__ == "__main__":
    unittest.main()
