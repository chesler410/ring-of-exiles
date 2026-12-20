import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import core
import places


class Places(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patch = mock.patch.object(places, "SETUP", self.root / "setup.json")
        patch.start()
        self.addCleanup(patch.stop)

    def folder(self, *parts):
        path = self.root.joinpath(*parts)
        path.mkdir(parents=True)
        return path

    def test_the_first_folder_that_exists_is_used(self):
        real = self.folder("second")
        with mock.patch.object(places, "candidates", return_value=[self.root / "first", real]):
            self.assertEqual(places.find("game"), real)
            self.assertTrue(places.report()["game"]["found"])

    def test_nothing_found_still_gives_a_path_and_says_so(self):
        with mock.patch.object(places, "candidates", return_value=[self.root / "first"]):
            self.assertEqual(places.find("game"), self.root / "first")
            self.assertFalse(places.report()["game"]["found"])

    def test_an_answer_wins_and_survives_a_restart(self):
        mine = self.folder("My Games")
        with mock.patch.object(places, "candidates", return_value=[self.folder("guess")]):
            places.save({"game": str(mine), "league": "Standard", "currency": "divine"})
            self.assertEqual(places.find("game"), mine)
        self.assertEqual(json.loads(places.SETUP.read_text(encoding="utf-8"))["league"], "Standard")
        self.assertEqual(places.answers()["currency"], "divine")

    def test_clearing_an_answer_goes_back_to_the_default(self):
        places.save({"currency": "divine"})
        places.save({"currency": ""})
        self.assertEqual(places.answers()["currency"], "exalted")

    def test_bad_answers_are_refused_and_nothing_is_saved(self):
        for bad in ({"game": str(self.root / "missing")}, {"currency": "gold"}, {"sound_from": -1}, {"sound_from": "lots"},
                    {"waystone_tier": 99}, {"surprise": 1}, {"league": "x" * 200}, {"league": "A/../B"}, {"always_show": "Orb"},
                    {"sounds": {"good": "../up.mp3"}}, {"sounds": {"loud": "a.mp3"}},
                    {"sounds": {"good": "a.exe"}}):
            with self.subTest(bad), self.assertRaises(core.BuildError):
                places.save({"league": "Standard", **bad})
            self.assertFalse(places.SETUP.exists())

    def test_a_damaged_file_does_not_stop_the_page(self):
        places.SETUP.write_text("{", encoding="utf-8")
        self.assertEqual(places.answers()["currency"], "exalted")

    def test_every_system_has_somewhere_to_look(self):
        for system in ("win32", "darwin", "linux"):
            with self.subTest(system), mock.patch.object(places.sys, "platform", system), \
                    mock.patch.object(places, "documents", return_value=self.root):
                for name in places.FOLDERS:
                    self.assertTrue(places.candidates(name))

    def test_a_game_added_to_steam_by_hand_is_found_on_linux(self):
        game = self.folder(".steam", "steam", "steamapps", "compatdata", "123", "pfx", "drive_c", "users", "steamuser",
                           "Documents", "My Games", "Path of Exile 2")
        with mock.patch.object(places.sys, "platform", "linux"), mock.patch.object(places.Path, "home", return_value=self.root):
            self.assertEqual(places.find("game"), game)

    def test_each_system_says_where_to_look_and_nobody_is_taken_as_having_checked(self):
        hints = set()
        for system in ("win32", "darwin", "linux"):
            with mock.patch.object(places.sys, "platform", system), mock.patch.object(places, "documents", return_value=self.root):
                found = places.report()
            hints.add(found["game"]["hint"])
            for name in places.FOLDERS:
                self.assertTrue(found[name]["hint"] and found[name]["looked"])
        self.assertEqual(len(hints), 3)
        self.assertFalse(places.answers()["folders_checked"])
        places.save({"folders_checked": True})
        self.assertTrue(places.answers()["folders_checked"])
        with self.assertRaises(core.BuildError):
            places.save({"folders_checked": "maybe"})

    def test_what_the_player_said_about_the_build_is_kept(self):
        places.save({"about": "Monk with a quarterstaff. Runs out of mana."})
        self.assertIn("Monk", places.answers()["about"])
        with self.assertRaises(core.BuildError):
            places.save({"about": "x" * 1001})

    def test_a_steam_library_on_another_disk_is_found_on_linux(self):
        games = self.folder("disk two", "SteamLibrary")
        game = self.folder("disk two", "SteamLibrary", "steamapps", "compatdata", places.STEAM_ID, "pfx", "drive_c", "users", "steamuser",
                           "Documents", "My Games", "Path of Exile 2")
        steam = self.folder(".steam", "steam", "steamapps")
        (steam / "libraryfolders.vdf").write_text('"libraryfolders"\n{\n "1"\n {\n  "path"  "%s"\n }\n}' % games.as_posix(), encoding="utf-8")
        with mock.patch.object(places.sys, "platform", "linux"), mock.patch.object(places.Path, "home", return_value=self.root):
            self.assertEqual(places.find("game"), game)

    def test_the_path_of_building_ports_are_found(self):
        saves = ("Path of Building (PoE2)", "Builds")
        ports = (("linux", (".local", "share", "RustyPathOfBuilding2"), (".local", "share", "RustyPathOfBuilding2", "userdata", *saves)),
                 ("darwin", ("Library", "Application Support", "PathOfBuildingMacPoE2", "src"), ("Library", "Application Support", *saves)))
        for system, install, builds in ports:
            install, builds = self.root.joinpath(*install), self.folder(*builds)
            install.mkdir(parents=True, exist_ok=True)
            with self.subTest(system), mock.patch.object(places.sys, "platform", system), \
                    mock.patch.object(places.Path, "home", return_value=self.root):
                self.assertEqual((places.find("pob_install"), places.find("pob_builds")), (install, builds))


if __name__ == "__main__":
    unittest.main()
