import unittest

import gems


def numbers(dps=0, cost=0, best=1000, per_second=0):
    return {"dps": dps, "cost": cost, "best": best, "perSecond": per_second}


def skill(**change):
    base = {"name": "Nova", "level": 1, "top": 1, "quality": 0, "fromItem": False, "helper": False, "best": 1000,
            "now": numbers(1000, 100), "supports": {}, "following": {"needs": 66, "missing": {}}}
    return {**base, **change}


class Gems(unittest.TestCase):
    def test_a_usable_level_is_recommended(self):
        row = gems.advise(skill(top=2, atTop=numbers(1150, 112, 1150)), 65, "Nova")
        self.assertEqual((row["call"], row["gains"]), ("level", ["+15% damage", "mana cost 100 to 112"]))

    def test_a_costly_level_on_a_weak_skill_is_a_choice(self):
        row = gems.advise(skill(name="Shroud", now=numbers(2, 23), top=9, atTop=numbers(3, 60)), 65, "Nova")
        self.assertEqual(row["call"], "choice")

    def test_a_level_that_changes_nothing_is_low_priority(self):
        row = gems.advise(skill(name="Aura", now=numbers(), top=2, atTop=numbers()), 65, "Nova")
        self.assertEqual(row["call"], "low")

    def test_waiting_says_what_is_needed(self):
        self.assertIn("character level 66", gems.advise(skill(), 65, "Nova")["next"])
        row = gems.advise(skill(following={"needs": 36, "missing": ["37 Dex"]}), 65, "Nova")
        self.assertEqual((row["call"], row["next"]), ("wait", "Gem level 2 needs 37 Dex."))
        both = gems.advise(skill(following={"needs": 66, "missing": ["120 Int"]}), 65, "Nova")["next"]
        self.assertEqual(both, "Gem level 2 needs character level 66 and 120 Int.")

    def test_helpers_are_judged_by_the_strongest_skill(self):
        row = gems.advise(skill(name="Curse", helper=True, without=numbers(best=800)), 65, "Nova")
        self.assertEqual((row["dps"], round(row["helps"], 2)), (0, 0.25))

    def test_supports_show_damage_and_mana(self):
        extra = {"name": "Area", "without": numbers(1000, best=1000, per_second=80)}
        row = gems.advise(skill(now={**numbers(1000, 100), "perSecond": 100}, supports=[extra]), 65, "Nova")
        self.assertEqual((row["supports"][0]["own"], row["supports"][0]["mana"]), (0, 0.25))

    def test_changed_text_skips_base_damage_and_repeats(self):
        pairs = gems.changed_lines([["Deals 1 to 2 Cold Damage", "Limit 72", "Limit 72", "Same"],
                                    ["Deals 2 to 3 Cold Damage", "Limit 74", "Limit 74", "Same"]])
        self.assertEqual(pairs, [{"before": "Limit 72", "after": "Limit 74"}])


if __name__ == "__main__":
    unittest.main()
