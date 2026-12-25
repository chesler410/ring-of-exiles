import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import item_check
import packaged
import places
import server


class DataFolder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.code, self.own = Path(folder.name) / "code", Path(folder.name) / "own"
        self.code.mkdir()
        for target, name, value in ((packaged, "HERE", self.code), (packaged, "own_folder", lambda: self.own)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("ROE_DATA", None)

    def test_the_download_keeps_data_outside_its_own_folder(self):
        """A new version is a new folder, so data inside it would be left behind."""
        (self.code / "cache").mkdir()
        with mock.patch.object(packaged, "FROZEN", True):
            self.assertEqual(packaged.data_folder(), self.own)

    def test_a_source_copy_keeps_its_cache_folder(self):
        self.assertEqual(packaged.data_folder(), self.code / "cache")
        self.own.mkdir()
        (self.code / "cache").mkdir()
        self.assertEqual(packaged.data_folder(), self.code / "cache")

    def test_a_fresh_source_copy_shares_the_downloads_data(self):
        """So an AI agent working from the source sees what the player set up in the download."""
        self.own.mkdir()
        self.assertEqual(packaged.data_folder(), self.own)

    def test_it_can_be_put_somewhere_else(self):
        with mock.patch.dict(os.environ, ROE_DATA=str(self.code / "x")):
            self.assertEqual(packaged.data_folder(), self.code / "x")


class Frozen(unittest.TestCase):
    def test_libraries_of_the_download_do_not_leak_into_other_programs(self):
        with mock.patch.dict(os.environ, LD_LIBRARY_PATH="/ours", LD_LIBRARY_PATH_ORIG="/theirs"):
            packaged.restore_library_path()
            self.assertEqual(os.environ["LD_LIBRARY_PATH"], "/theirs")
        with mock.patch.dict(os.environ, LD_LIBRARY_PATH="/ours"):
            os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
            packaged.restore_library_path()
            self.assertNotIn("LD_LIBRARY_PATH", os.environ)

    def test_path_of_building_runs_through_the_program_itself(self):
        """There is no separate Python in the download."""
        with mock.patch.object(packaged, "FROZEN", True), mock.patch.object(item_check, "WINDOWS", True):
            self.assertEqual(item_check.command("x.lua")[1], packaged.HOST_FLAG)


class Updates(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root, self.asked, self.tag = Path(folder.name), 0, "v9.0.0"
        for target, name, value in ((server, "CACHE", self.root), (places, "SETUP", self.root / "setup.json"), (server, "fetch", self.fetch)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def fetch(self, url, limit=None):
        self.asked += 1
        if isinstance(self.tag, Exception):
            raise self.tag
        return server.json.dumps({"tag_name": self.tag, "html_url": "https://example.com/evil"})

    def test_a_newer_version_is_offered_with_our_own_link(self):
        found = server.update({})
        self.assertEqual((found["newest"], found["newer"]), ("9.0.0", True))
        self.assertNotIn("example.com", found["url"])

    def test_the_same_or_an_older_version_is_not(self):
        for tag in ("v" + server.VERSION, "v0.0.1"):
            self.tag = tag
            self.assertFalse(server.update({"now": True})["newer"])

    def test_numbers_are_compared_as_numbers(self):
        self.tag = "v0.10.0"
        with mock.patch.object(server, "VERSION", "0.9.0"):
            self.assertTrue(server.update({})["newer"])

    def test_it_asks_once_a_day_unless_told_to(self):
        server.update({})
        server.update({})
        self.assertEqual(self.asked, 1)
        server.update({"now": True})
        self.assertEqual(self.asked, 2)
        with mock.patch.object(server.time, "time", return_value=time.time() + 90000):
            server.update({})
        self.assertEqual(self.asked, 3)

    def test_it_can_be_turned_off_and_still_asked_by_hand(self):
        places.save({"update_check": False})
        self.assertFalse(server.update({})["newer"])
        self.assertEqual(self.asked, 0)
        self.assertTrue(server.update({"now": True})["newer"])

    def test_a_failed_check_is_quiet_and_waits_a_day(self):
        for problem in (OSError("offline"), "not a version", "v1.0.0<script>"):
            with self.subTest(problem):
                self.tag = problem
                found = server.update({"now": True})
                self.assertEqual((found["newer"], found["failed"]), (False, True))
        server.update({})
        self.assertEqual(self.asked, 3)


if __name__ == "__main__":
    unittest.main()
