import re
import unittest
from pathlib import Path

import roe

HERE = Path(__file__).parent
COPIES = [HERE / folder / "skills" / "ring-of-exiles" / "SKILL.md" for folder in (".claude", ".agents")]


class Skill(unittest.TestCase):
    def setUp(self):
        self.text = COPIES[0].read_text(encoding="utf-8")

    def test_both_copies_are_the_same(self):
        self.assertEqual(*(p.read_bytes() for p in COPIES))

    def test_the_header_follows_the_standard(self):
        head = dict(line.split(": ", 1) for line in self.text.split("---")[1].strip().splitlines())
        self.assertEqual(head["name"], COPIES[0].parent.name)
        self.assertLessEqual(len(head["description"]), 1024)
        self.assertLessEqual(len(head["compatibility"]), 500)

    def test_every_command_it_names_exists(self):
        table = re.findall(r"^\| [^|]+\| `([a-z]+)", self.text, re.M)
        used = set(re.findall(r"`(setup|list|assess|answer|import|check)\b", self.text)) | set(table) - {"python"}
        self.assertGreater(len(table), 6)
        self.assertLessEqual(used, set(roe.COMMANDS))

    def test_every_option_it_names_exists(self):
        known = {o for p in roe.parser()._subparsers._group_actions[0].choices.values() for a in p._actions for o in a.option_strings}
        self.assertLessEqual(set(re.findall(r"`?(--[a-z]+)", self.text)), known)


if __name__ == "__main__":
    unittest.main()
