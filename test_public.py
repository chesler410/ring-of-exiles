"""What must be true before this folder is shared: no personal data in the files git would publish."""
import getpass
import re
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).parent


def published():
    """Every file git tracks or would add, as text. Skips when this is a plain download without git."""
    try:
        found = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=HERE, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise unittest.SkipTest("This needs git and a repo.") from error
    for name in filter(None, found.stdout.decode().split("\0")):
        path = HERE / name
        if path.is_file() and path.suffix != ".mp3":
            yield name, path.read_text(encoding="utf-8", errors="replace")


class Public(unittest.TestCase):
    def test_no_home_folder_or_user_name(self):
        user = getpass.getuser()
        for name, text in published():
            with self.subTest(name):
                self.assertIsNone(re.search(r"[A-Z]:[\\/]+(Users|dev)[\\/]+\w", text))
                if len(user) > 3 and user.lower() not in ("runner", "root", "user", "admin"):
                    self.assertIsNone(re.search(rf"\b{re.escape(user)}\b", text, re.I))

    def test_no_personal_files(self):
        names = [name for name, _ in published()]
        self.assertTrue(names)
        for name in names:
            self.assertFalse(name.startswith("cache/") or name.endswith((".filter", ".build", ".local.json", ".xml")), name)

    def test_no_long_dashes(self):
        theirs = ("pob/HeadlessWrapper.lua", "pob/_SimpleGraphic.def.lua", "pob/LICENSE.md")
        for name, text in published():
            if name not in theirs:
                with self.subTest(name):
                    self.assertIsNone(re.search("[\u2013\u2014]", text))


if __name__ == "__main__":
    unittest.main()
