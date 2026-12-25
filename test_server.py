import json
import socket
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

import core
import server
from test_core import DATA, PLAN, POB

PORT = None  # each test in Restart picks its own
REAL_FETCH = server.fetch


class Restart(unittest.TestCase):
    def setUp(self):
        global PORT
        # Picked just before it is used: one picked when the tests start can be taken by a download in the meantime.
        with socket.create_server(("127.0.0.1", 0)) as free:
            PORT = free.getsockname()[1]
        hosts = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
        for name, value in (("PORT", PORT), ("HOSTS", hosts)):
            patch = mock.patch.object(server, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def serve(self):
        running, self.page_open = server.claim_port()
        self.addCleanup(running.server_close)
        thread = threading.Thread(target=lambda: (running.serve_forever(), running.server_close()), daemon=True)
        thread.start()
        return running, thread

    def test_second_start_replaces_the_first(self):
        _, first = self.serve()
        second_server, second = self.serve()
        first.join(5)
        self.assertFalse(first.is_alive())
        self.assertTrue(second.is_alive())
        second_server.shutdown()

    def test_restart_knows_if_the_page_is_still_open(self):
        for seen, expected in ((server.time.time(), True), (0, False)):
            self.serve()
            with mock.patch.object(server, "PAGE_SEEN", seen):
                running, _ = self.serve()
            self.assertIs(self.page_open, expected)
            running.shutdown()

    def test_closing_the_page_is_noticed(self):
        running, _ = self.serve()
        with mock.patch.object(server, "PAGE_SEEN", server.time.time()):
            request = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/closed", data=b"{}",
                                             headers={"Content-Type": "application/json"})
            urllib.request.urlopen(request, timeout=5).close()
            self.assertEqual(server.PAGE_SEEN, 0)
        running.shutdown()

    def test_other_websites_cannot_stop_it(self):
        running, thread = self.serve()
        request = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/quit", data=b"{}", headers={
            "Content-Type": "application/json", "Origin": "https://example.com"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 403)
        self.assertIn("error", json.loads(caught.exception.read()))
        caught.exception.close()
        self.assertTrue(thread.is_alive())
        running.shutdown()

    def test_a_different_program_on_the_port_is_left_alone(self):
        class Other(server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_error(404)

            def log_message(self, *args):
                pass

        server.ThreadingHTTPServer.allow_reuse_address = False
        other = server.ThreadingHTTPServer(("127.0.0.1", PORT), Other)
        self.addCleanup(other.server_close)
        threading.Thread(target=other.serve_forever, daemon=True).start()
        self.assertIsNone(server.claim_port()[0])
        other.shutdown()


class NoWindow(unittest.TestCase):
    """Ring of Exiles.cmd starts it with pythonw, which has nowhere to print."""
    def start(self, program, code, said=b""):
        done = server.subprocess.CompletedProcess([], code, stderr=said)
        with mock.patch.object(server.sys, "executable", program), mock.patch.object(server.sys, "argv", ["server.py"]), \
                mock.patch.object(server.subprocess, "run", return_value=done) as self.ran, \
                mock.patch.object(server, "show_problem") as shown:
            with self.assertRaises(SystemExit) as stopped:
                server.main()
        self.assertEqual(stopped.exception.code, code)
        return [call.args[0] for call in shown.call_args_list]

    def test_a_problem_is_shown_when_there_is_no_terminal(self):
        self.assertEqual(self.start("pythonw.exe", 1, b"Port 8777 is in use\r\n"), ["Port 8777 is in use"])
        self.assertIn("exit code 5", self.start("pythonw.exe", 5)[0])

    def test_printing_has_somewhere_to_go(self):
        """Without a terminal the server used to stop at its first flushed print, which is the one before a reload."""
        self.start("pythonw.exe", 0)
        self.assertEqual(self.ran.call_args.kwargs["stdout"], server.subprocess.DEVNULL)
        self.start("python.exe", 0)
        self.assertIsNone(self.ran.call_args.kwargs["stdout"])

    def test_a_normal_stop_or_a_terminal_shows_nothing_extra(self):
        self.assertEqual(self.start("pythonw.exe", 0), [])
        self.assertEqual(self.start("python.exe", 1), [])


class Lists(unittest.TestCase):
    def test_a_list_drops_old_copies_and_hidden_entries(self):
        entries = [{"id": "import", "name": "Lich", "modified": 9, "where": "imported"},
                   {"id": "old", "name": "Lich", "modified": 1, "where": "synced in game"},
                   {"id": "synced", "name": "Lich", "modified": 5, "where": "synced in game"},
                   {"id": "other", "name": "Lich", "author": "Someone", "modified": 4, "where": "synced in game"},
                   {"id": "gone", "name": "Monk", "modified": 8, "where": "synced in game"}]
        shown, hidden = server.tidy(entries, ["gone", "deleted long ago"])
        self.assertEqual([x["id"] for x in shown], ["synced", "other"])
        self.assertEqual([x["id"] for x in hidden], ["gone"])

    def test_the_filter_in_use_stays_listed(self):
        entries = [{"id": "a", "name": "X", "modified": 1, "in_use": True}, {"id": "b", "name": "X", "modified": 2}]
        self.assertEqual([x["id"] for x in server.tidy(entries, ["a"])[0]], ["b", "a"])

    def test_our_own_filters_and_their_backups_are_not_offered_as_a_start(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "GAME", server.Path(folder)):
            for name, text in (("Mine", "# X"), ("Ring of Exiles.backup", "# Ring of Exiles. Local filter made from Mine.")):
                (server.GAME / f"{name}.filter").write_text(text, encoding="utf-8")
            self.assertEqual([p.stem for p in server.filter_files()], ["Mine"])

    def test_hiding_and_bringing_back(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "CACHE", server.Path(folder)):
            server.hide({"hide": ["a"]})
            server.hide({"hide": ["b", "a"]})
            self.assertEqual(server.load_json("hidden.json", []), ["a", "b"])
            server.hide({"show": ["a"]})
            self.assertEqual(server.load_json("hidden.json", []), ["b"])


class Removing(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = server.Path(folder.name)
        self.game, self.imports = self.home / "game", self.home / "cache" / "imports"
        for made in (self.imports, self.game / "OnlineBuildPlans", self.game / "OnlineFilters"):
            made.mkdir(parents=True)
        for name, value in (("CACHE", self.home / "cache"), ("IMPORTS", self.imports), ("GAME", self.game), ("POB", self.home / "none"),
                            ("game_data", lambda: DATA)):
            patch = mock.patch.object(server, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.plan = self.imports / "plan-A.build"
        self.plan.write_text(PLAN, encoding="utf-8")

    def test_a_build_leaves_the_list_and_comes_back_unchanged(self):
        gone = server.remove({"id": server.file_id(self.plan)})
        self.assertFalse(self.plan.exists())
        self.assertEqual([x["id"] for x in server.state()["removed"]], [gone["id"]])
        self.assertEqual(server.state()["plans"], [])
        server.remove({"back": gone["id"]})
        self.assertEqual(self.plan.read_text(encoding="utf-8"), PLAN)
        self.assertEqual((server.state()["removed"], len(server.state()["plans"])), ([], 1))

    def test_putting_back_never_replaces_a_newer_file_and_both_copies_are_kept(self):
        first = server.remove({"id": server.file_id(self.plan)})
        self.plan.write_text(PLAN + " ", encoding="utf-8")
        with self.assertRaises(core.BuildError):
            server.remove({"back": first["id"]})
        self.assertEqual(self.plan.read_text(encoding="utf-8"), PLAN + " ")
        server.remove({"id": server.file_id(self.plan)})
        server.remove({"back": first["id"]})
        self.assertEqual(self.plan.read_text(encoding="utf-8"), PLAN)

    def test_what_is_synced_in_use_or_unknown_stays(self):
        synced, online = self.game / "OnlineBuildPlans" / "a.json", self.game / "OnlineFilters" / "b"
        used, spare = self.game / "Used.filter", self.game / "Spare.filter"
        for path in (synced, online, used, spare):
            path.write_text("#name:X", encoding="utf-8")
        (self.game / "poe2_production_Config.ini").write_text("item_filter=Used.filter", encoding="utf-8")
        for path in (synced, online, used, self.home / "other.txt"):
            with self.subTest(path.name), self.assertRaises(core.BuildError):
                server.remove({"id": server.file_id(path)})
        self.assertTrue(synced.exists() and online.exists() and used.exists())
        self.assertEqual(server.remove({"id": server.file_id(spare)})["kind"], "filter")
        self.assertFalse(spare.exists())


class Swapping(unittest.TestCase):
    PLANS = [{"id": "old", "class": "Duelist", "modified": 1}, {"id": "new", "class": "Duelist", "modified": 2},
             {"id": "lich", "class": "Witch", "modified": 9}, {"id": "bad", "class": "Duelist", "modified": 10, "error": "x"}]

    def test_a_new_character_gets_the_newest_build_for_its_class(self):
        found = server.last_setup({"id": "d", "class": "Duelist"}, self.PLANS, {}, {"plan": "lich", "character": "w", "goals": {"life": 1}})
        self.assertEqual((found["plan"], found["goals"]), ("new", {}))
        self.assertIsNone(server.last_setup({"id": "m", "class": "Monk"}, self.PLANS, {}, {})["plan"])
        self.assertIsNone(server.last_setup({"id": "m", "class": None}, [{"id": "x", "class": None, "modified": 1}], {}, {})["plan"])

    def test_each_character_keeps_its_own_build_and_goals(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "CACHE", server.Path(folder)):
            server.keep_choice("old", "d", {"life": 2000})
            server.keep_choice("lich", "w", {})
            pairs, settings = server.load_json("pairs.json", {}), server.load_json("settings.json", {})
        self.assertEqual(settings["character"], "w")
        found = server.last_setup({"id": "d", "class": "Duelist"}, self.PLANS, pairs, settings)
        self.assertEqual((found["plan"], found["goals"]), ("old", {"life": 2000}))
        left = [x for x in self.PLANS if x["id"] != "old"]  # its build was removed
        self.assertEqual(server.last_setup({"id": "d", "class": "Duelist"}, left, pairs, settings)["plan"], "new")

    def test_looking_at_another_class_does_not_stick(self):
        pairs = {"w": {"plan": "new", "goals": {"life": 1}}}  # a Duelist build, opened while the Witch was picked
        found = server.last_setup({"id": "w", "class": "Witch"}, self.PLANS, pairs, {})
        self.assertEqual((found["plan"], found["goals"]), ("lich", {}))
        self.assertEqual(server.last_setup({"id": "m", "class": "Monk"}, self.PLANS, {"m": {"plan": "new"}}, {})["plan"], "new")

    def test_the_choice_made_before_this_was_kept_per_character_still_counts(self):
        found = server.last_setup({"id": "w", "class": "Witch"}, self.PLANS, {}, {"plan": "lich", "character": "w", "goals": {"life": 1}})
        self.assertEqual((found["plan"], found["goals"]), ("lich", {"life": 1}))


class Quests(unittest.TestCase):
    def test_a_reset_save_is_filled_in_and_recalculated_once(self):
        on, off = ('<Build><PlayerStat stat="Spirit" value="%d"/></Build><Config><Input boolean="%s" name="questAct 1"/></Config>' % x
                   for x in ((200, "true"), (1, "false")))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "CACHE", server.Path(folder)), \
                mock.patch.object(server.item_check, "calculate", return_value={"Spirit": 200}) as calculate:
            path = server.Path(folder) / "me.xml"
            path.write_text(on, encoding="utf-8")
            self.assertEqual(server.character_text(path), (on, False))
            path.write_text(off + "   ", encoding="utf-8")
            for _ in range(2):
                self.assertEqual(server.character_text(path), (on + "   ", True))
            self.assertEqual(calculate.call_count, 1)


class SetupAnswers(unittest.TestCase):
    def test_the_made_filter_can_be_copied(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "OUT_FILTER", server.Path(folder) / "x.filter"):
            with self.assertRaises(core.BuildError):
                server.filter_text({})
            server.OUT_FILTER.write_text("Show\r\n", encoding="utf-8", newline="")
            self.assertEqual(server.filter_text({})["text"], "Show\n")



class Worn(unittest.TestCase):
    RING = "Item Class: Rings\nRarity: Rare\nDoom Loop\nIron Ring\n--------\n+20 to Spirit"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = server.Path(folder.name) / "me.xml"
        self.path.write_text("<Save/>", encoding="utf-8")
        os.utime(self.path, (1e9, 1e9))  # well before any item, because clocks can tick slowly
        self.apply = mock.Mock(side_effect=lambda text, entries: (text + "".join(x["slot"] for x in entries), {}))
        for target, name, value in ((server, "CACHE", self.path.parent), (server.worn, "apply", self.apply),
                                    (server, "character_files", lambda: [(self.path, "here")])):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.me = {"character": server.file_id(self.path)}

    def test_an_item_counts_until_it_is_taken_off(self):
        told = server.wear({**self.me, "slot": "Ring 1", "item": self.RING})
        self.assertEqual([(x["slot"], x["name"]) for x in told["worn"]], [("Ring 1", "Doom Loop")])
        self.assertEqual(server.character_text(self.path)[0], "<Save/>Ring 1")
        self.assertEqual(server.wear({**self.me, "off": "Ring 1"}), {"worn": []})
        self.assertEqual(server.character_text(self.path)[0], "<Save/>")

    def test_a_newer_save_wins(self):
        server.wear({**self.me, "slot": "Ring 1", "item": self.RING})
        later = server.time.time() + 60
        os.utime(self.path, (later, later))
        self.assertEqual(server.character_text(self.path)[0], "<Save/>")
        self.assertEqual(server.wearing(self.path), [])

    def test_an_item_that_does_not_fit_is_not_kept(self):
        self.apply.side_effect = core.BuildError("That does not fit there.")
        with self.assertRaises(core.BuildError):
            server.wear({**self.me, "slot": "Helmet", "item": self.RING})
        self.assertEqual(server.wearing(self.path), [])

    def test_an_item_that_stops_working_does_not_block_the_page(self):
        server.wear({**self.me, "slot": "Ring 1", "item": self.RING})
        server.FILLED.clear()
        self.apply.side_effect = core.BuildError("No.")
        self.assertEqual(server.character_text(self.path)[0], "<Save/>")




class Setup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = server.Path(folder.name)
        names = ("GAME", "POB", "OUT_FILTER")
        kept = {name: getattr(server, name) for name in names}
        self.addCleanup(lambda: [setattr(server, name, value) for name, value in kept.items()])
        install = server.item_check.INSTALL
        self.addCleanup(lambda: setattr(server.item_check, "INSTALL", install))
        for target, name, value in ((server, "CACHE", self.root), (server.places, "SETUP", self.root / "setup.json")):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.asked = []
        patch = mock.patch.object(server, "fetch", self.fake_fetch)
        patch.start()
        self.addCleanup(patch.stop)

    def fake_fetch(self, url, limit=0):
        self.asked.append(url)
        return json.dumps({"core": {"rates": {"exalted": 100}}, "items": [], "lines": []})

    def test_a_new_folder_is_used_without_a_restart(self):
        game = self.root / "game"
        game.mkdir()
        answer = server.save_setup({"game": str(game)})
        self.assertEqual((server.GAME, server.OUT_FILTER), (game, game / "Ring of Exiles.filter"))
        self.assertTrue(answer["places"]["game"]["found"])

    def test_poe_ninja_is_not_asked_unless_a_source_copy_turns_it_on(self):
        self.assertFalse(server.setup()["live_prices"])
        with self.assertRaises(core.BuildError):
            server.prices()
        server.save_setup({"live_prices": True})
        with mock.patch.object(server.packaged, "FROZEN", True), self.assertRaises(core.BuildError):
            server.prices()
        self.assertEqual(self.asked, [])

    def test_a_league_newer_than_this_tool_can_be_typed(self):
        self.assertEqual(server.current_league(), server.LEAGUES[0])
        server.save_setup({"league": "Next League"})
        self.assertEqual(server.current_league(), "Next League")

    def test_every_link_in_the_fellowship_is_complete(self):
        links = [x for group in server.fellowship() for x in group["links"]]
        self.assertGreater(len(links), 9)
        for link in links:
            self.assertTrue(link["name"] and link["what"] and link["url"].startswith("https://"), link)

    def test_prices_follow_the_chosen_league(self):
        server.save_setup({"live_prices": True})
        self.assertEqual(server.prices()["league"], server.LEAGUES[0])
        server.save_setup({"league": "Hardcore"})
        self.assertEqual(server.prices()["league"], "Hardcore")
        self.assertIn("league=Hardcore", self.asked[-1])

    def test_downloads_say_who_is_asking(self):
        with mock.patch.object(server.urllib.request, "urlopen", side_effect=OSError) as opened, self.assertRaises(OSError):
            REAL_FETCH("https://example.com")
        agent = opened.call_args[0][0].get_header("User-agent")
        self.assertTrue(agent.startswith("ring-of-exiles/"), agent)

    def test_the_filter_uses_saved_answers_and_survives_missing_prices(self):
        server.places.save({"sound_from": 20})
        base = self.root / "base.filter"
        base.write_text("Show", encoding="utf-8")
        build = mock.Mock(return_value=("Show", {"classes": [], "notes": []}))
        with mock.patch.multiple(server, compare=mock.Mock(return_value=({}, None, {}, {})), read_character=mock.Mock(),
                                 game_data=mock.Mock(), prices=mock.Mock(side_effect=core.BuildError), GAME=self.root,
                                 OUT_FILTER=self.root / "out.filter"), mock.patch.object(server.loot, "build_filter", build):
            self.assertEqual(server.make_filter({"filter": server.file_id(base)})["classes"], [])
        self.assertEqual((self.root / "out.filter").read_text(encoding="utf-8"), "Show")
        self.assertIsNone(build.call_args[0][6])
        self.assertEqual(build.call_args[0][7]["sound_from"], 20)
        self.assertEqual(build.call_args[0][7]["sounds"]["jackpot"], "roe_jackpot.mp3")
        self.assertTrue((self.root / "roe_jackpot.mp3").exists())

    def test_sounds_never_replace_a_file_of_your_own(self):
        mine = self.root / "roe_jackpot.mp3"
        mine.write_bytes(b"mine")
        server.copy_sounds({"jackpot": "roe_jackpot.mp3", "good": "my own.mp3", "great": ""}, self.root)
        self.assertEqual(mine.read_bytes(), b"mine")
        self.assertEqual([p.name for p in self.root.glob("*.mp3")], ["roe_jackpot.mp3"])

    def test_only_listed_files_are_served(self):
        self.assertNotIn("server.py", server.FILES)
        for name in server.FILES.values():
            self.assertTrue((server.HERE / name[0]).exists(), name)


class Asking(unittest.TestCase):
    def test_weapons_are_named_as_gems_name_them(self):
        data = {"bases": {"Long Stick": {"class": "Warstaff"}, "Shiny Stick": {"class": "Staff"}, "Blade": {"class": "One Hand Sword"}}}
        for base, name in (("Long Stick", "Staff"), ("Shiny Stick", "Caster Staff"), ("Blade", "One Hand Sword")):
            self.assertEqual(server.held_weapons({"Weapon1": {"base": base}, "Boots": {"base": "?"}}, data), [name])
        self.assertEqual(server.held_weapons({}, data), ["None"])
        self.assertIsNone(server.held_weapons({"Weapon1": {"base": "New Thing"}}, data))  # not known is not the same as empty

    def test_the_plan_gives_each_skill_its_first_level_and_all_its_supports(self):
        with tempfile.TemporaryDirectory() as folder:
            path = server.Path(folder) / "x.build"
            path.write_text(json.dumps({"skills": [{"id": "a", "level_interval": [20, 30]}, {"id": "a", "level_interval": [8, 20]}, {"id": "b"}]}), encoding="utf-8")
            skills = [{"ids": ["a", "s1"]}, {"ids": ["a", "s1", "s2"]}, {"ids": ["b"]}]
            with mock.patch.multiple(server, game_data=mock.Mock(), plan_files=mock.Mock(), pick=mock.Mock(return_value=path),
                                     read_build=mock.Mock(return_value={"skills": skills})):
                mine, plan = server.ask_context({"plan": "p"})
        self.assertEqual((mine, plan), (None, {"a": {"from": 8, "supports": ["s1", "s2"]}, "b": {"from": None, "supports": []}}))


class Assessment(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        imports = server.Path(folder.name) / "imports"
        imports.mkdir()
        (imports / "plan-A.build").write_text(PLAN, encoding="utf-8")
        (imports / "character-B.xml").write_text(POB, encoding="utf-8")
        for name, value in (("CACHE", imports.parent), ("IMPORTS", imports), ("GAME", imports / "none"), ("POB", imports / "none"),
                            ("game_data", lambda: DATA)):
            patch = mock.patch.object(server, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        # Without Path of Building's gem tables, so the same on every PC.
        patch = mock.patch.object(server.assess, "installed", return_value={"gems": {}, "bases": {}, "accuracy": [], "damage": [], "passives": {}})
        patch.start()
        self.addCleanup(patch.stop)
        self.plan = server.file_id(imports / "plan-A.build")
        self.mine = server.file_id(imports / "character-B.xml")

    def test_works_with_both_or_either(self):
        for body in ({"plan": self.plan, "character": self.mine}, {"plan": self.plan}, {"character": self.mine}):
            with self.subTest(body):
                self.assertIn("evidence", server.assessment(body)["identity"])
        with self.assertRaises(server.core.BuildError):
            server.assessment({})

    def test_an_answer_is_kept_and_can_be_taken_back(self):
        body = {"plan": self.plan, "character": self.mine}
        asked = server.assessment(body)["questions"]
        self.assertTrue(asked)
        first = asked[0]
        after = server.answer({**body, "id": first["id"], "answer": first["options"][0]})
        self.assertNotIn(first["id"], [q["id"] for q in after["questions"]])
        self.assertNotIn(first["id"], [q["id"] for q in server.assessment(body)["questions"]])
        with self.assertRaises(server.core.BuildError):
            server.answer({**body, "id": asked[-1]["id"], "answer": "nonsense"})
        self.assertIn(first["id"], [q["id"] for q in server.answer({**body, "id": first["id"], "answer": None})["questions"]])

    def test_an_answer_that_no_longer_fits_is_skipped(self):
        server.save_json("answers.json", {f"{self.plan}:{self.mine}": {"gone": "x"}})
        self.assertIn("identity", server.assessment({"plan": self.plan, "character": self.mine}))

    def test_your_own_goal_beats_the_suggestion_and_zero_switches_it_off(self):
        body = {"plan": self.plan, "character": self.mine}
        suggested = {"spirit": {"value": 150, "why": "", "source": ""}, "life": {"value": None, "why": "", "source": ""},
                     "fire": {"value": 75, "why": "", "source": ""}}
        with mock.patch.object(server.assess, "goals", return_value=suggested):
            self.assertEqual(server.compare(body)[3], {"spirit": 150, "fire": 75})
            self.assertEqual(server.compare({**body, "goals": {"spirit": 200}})[3]["spirit"], 200)
            self.assertNotIn("spirit", server.compare({**body, "goals": {"spirit": 0}})[3])
            result = server.analyze({**body, "goals": {"spirit": 200, "mana": None}})
        self.assertEqual(server.load_json("settings.json", {})["goals"], {"spirit": 200})
        self.assertEqual(result["build"]["goals"], suggested)
        # A page that only checks again must not bring back a plan that was changed somewhere else.
        server.save_json("settings.json", {"plan": "newer", "character": "c", "goals": {}})
        server.analyze({**body, "background": True})
        self.assertEqual(server.load_json("settings.json", {})["plan"], "newer")
        (server.CACHE / "settings.json").unlink()
        server.analyze({**body, "background": True})  # nothing chosen yet, so this is the choice
        self.assertEqual(server.load_json("settings.json", {})["plan"], body["plan"])


class Atlas(unittest.TestCase):
    def test_two_open_pages_do_not_undo_each_other(self):
        from test_trees import ATLAS
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "CACHE", server.Path(folder)), \
                mock.patch.object(server, "atlas_data", return_value=server.trees.load_atlas(ATLAS)):
            before = server.atlas_page({})["marks"]
            self.assertEqual(server.atlas_page({})["marks"], before)
            server.atlas_page({"change": {"take": ["2"]}})
            second = server.atlas_page({"change": {"aim": ["6"]}})  # from a page that never saw the tick
            self.assertEqual((second["taken"], second["targets"], second["did"]["aim"]), (["2"], ["6"], ["6"]))
            self.assertNotEqual(second["marks"], before)
            self.assertEqual(second["marks"], server.saved_mark("atlas"))
            for old in ({"taken": [], "targets": []}, {"taken": []}, {"change": ["2"]}):  # whole lists come from an older page
                with self.assertRaises(core.BuildError):
                    server.atlas_page(old)
            self.assertEqual(server.atlas_page({})["taken"], ["2"])

    def test_ticks_and_targets_are_kept_between_visits(self):
        def view(atlas, taken, targets):
            return {"taken": [x for x in taken if x != "gone"], "targets": targets}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "CACHE", server.Path(folder)), \
                mock.patch.object(server, "atlas_data", return_value={}), mock.patch.object(server.trees, "atlas_view", view):
            self.assertEqual(server.atlas({}), {"taken": [], "targets": []})
            server.atlas({"taken": ["a", "gone"], "targets": ["b"]})
            self.assertEqual(server.atlas({}), {"taken": ["a"], "targets": ["b"]})

    def test_each_tree_says_which_plan_it_follows(self):
        def view(atlas, taken, targets):
            return {"taken": taken, "targets": targets, "trees": [
                {"id": r, "map": {"nodes": [{"id": x, "target": x in targets} for x in ids]}} for r, ids in (("1", "ab"), ("2", "cd"))]}

        def plans():
            return [t["plan"] for t in server.atlas({})["trees"]]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "CACHE", server.Path(folder)), \
                mock.patch.object(server, "atlas_data", return_value={}), mock.patch.object(server.trees, "atlas_view", view):
            server.atlas({"targets": ["a", "c"]})
            self.assertEqual(plans(), [None, None])
            server.atlas({"plan": {"tree": "1", "name": " Rares first ", "link": "https://example.com/a", "note": "Safe first"}})
            self.assertEqual(plans(), [{"name": "Rares first", "link": "https://example.com/a", "note": "Safe first",
                                        "changed": False}, None])
            server.atlas({"targets": ["a", "d"]})  # a target of the other tree
            self.assertFalse(plans()[0]["changed"])
            server.atlas({"targets": ["b", "d"], "taken": ["a"]})
            self.assertEqual((plans()[0]["name"], plans()[0]["changed"]), ("Rares first", True))
            for wrong in ({"link": "javascript:alert(1)"}, {"link": "example.com"}, {"tree": "9"}):
                with self.assertRaises(server.core.BuildError):
                    server.atlas({"plan": {"tree": "1", "name": "x", **wrong}})
            server.atlas({"plan": {"tree": "1", "name": ""}})
            self.assertEqual(plans(), [None, None])


class Reload(unittest.TestCase):
    def test_only_finished_code_changes_count(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "HERE", server.Path(folder)):
            code = server.HERE / "a.py"
            code.write_text("x = 1", encoding="utf-8")
            (server.HERE / "test_a.py").write_text("x = 1", encoding="utf-8")
            before = server.code_state()
            self.assertFalse(server.new_code(before))
            (server.HERE / "test_a.py").write_text("x = 22", encoding="utf-8")
            self.assertFalse(server.new_code(before))
            code.write_text("x = (", encoding="utf-8")
            self.assertFalse(server.new_code(before))
            code.write_text("x = 333", encoding="utf-8")
            self.assertTrue(server.new_code(before))


if __name__ == "__main__":
    unittest.main()
