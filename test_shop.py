import base64
import gzip
import json
import unittest

import core
import shop

IDS = {"# to maximum life": "explicit.life", "#% increased cast speed": "explicit.cast",
       "# to maximum energy shield": "explicit.es", "# to maximum energy shield (local)": "explicit.es_local"}
DATA = {"bases": {"Crown": {"class": "Helmet"}, "Pole": {"class": "Staff"}, "Band": {"class": "Ring"}}}


def item(base, *mods):
    return {"name": base, "base": base, "unique": False, "mods": list(mods)}


PLAN = {"gear": {
    "Helm1": item("Crown", "+100 to maximum Life", "+50 to maximum Energy Shield", "+40% to Cold Resistance", "Adds 1 to 5 Cold Damage"),
    "Weapon1": item("Pole", "20% increased Cast Speed"),
    "Ring1": item("Band", "+100 to maximum Life"), "Ring2": item("Band", "+100 to maximum Life")}}
GEAR = [{"slot": s, "label": s, "have": "x", "score": n} for s, n in (("Helm1", 50), ("Weapon1", 50), ("Ring1", 80), ("Ring2", 20))]


def query(url):
    return json.loads(gzip.decompress(base64.urlsafe_b64decode(url.rsplit("/", 1)[1])))


class Shop(unittest.TestCase):
    def rows(self, **stats):
        mine = {"level": 65, "stats": stats}
        return {r["slot"]: r for r in shop.shopping_list(PLAN, mine, GEAR, DATA, "My League", 100, "normal", IDS)}

    def test_searches_ask_for_the_weakest_resistance_and_part_of_the_plan(self):
        rows = self.rows(FireResist=75, ColdResist=-20, LightningResist=60)
        search = query(rows["Helm1"]["url"])
        must, some = search["stats"]
        self.assertEqual(must["filters"], [{"id": "pseudo.pseudo_total_cold_resistance", "value": {"min": 20}}])
        self.assertEqual({f["id"]: f["value"]["min"] for f in some["filters"]}, {"explicit.life": 40, "explicit.es_local": 20})
        self.assertEqual(search["filters"]["req_filters"]["filters"]["lvl"]["max"], 65)
        self.assertEqual(rows["Weapon1"]["must"], [])  # staves do not roll resistances

    def test_the_search_currency_can_be_changed(self):
        for currency, price in (("divine", {"option": "divine"}), ("any", None)):
            found = query(shop.link("Standard", "armour.helmet", [], [], 0, currency=currency))["filters"].get("trade_filters")
            self.assertEqual(found and found["filters"]["price"], price)
        capped = query(shop.link("Standard", "armour.helmet", [], [], 0, budget=5, currency="any"))
        self.assertEqual(capped["filters"]["trade_filters"]["filters"]["price"], {"max": 5})  # the site reads this as exalted worth

    def test_every_weapon_and_armour_a_plan_can_name_has_a_search(self):
        self.assertEqual(sorted(set(core.FILTER_CLASS) - set(shop.CATEGORY)), [])

    def test_searches_only_show_items_priced_in_exalted(self):
        for budget, price in ((None, {"option": "exalted"}), (5, {"option": "exalted", "max": 5})):
            packed = shop.link("Standard", "accessory.ring", [], [], 0, budget=budget).rsplit("/", 1)[1]
            query = json.loads(gzip.decompress(base64.urlsafe_b64decode(packed)))
            self.assertEqual(query["filters"]["trade_filters"]["filters"]["price"], price)

    def test_rings_share_one_search_and_the_budget_is_split(self):
        rows = self.rows(ColdResist=10)
        self.assertNotIn("Ring1", rows)
        self.assertLessEqual(sum(r["budget"] for r in rows.values()), 100)
        self.assertGreater(rows["Weapon1"]["budget"], rows["Helm1"]["budget"])
        self.assertIn("/My%20League/", rows["Ring2"]["url"])

    def test_no_resistance_is_forced_once_all_are_capped(self):
        self.assertEqual(self.rows(FireResist=75, ColdResist=75, LightningResist=75)["Helm1"]["must"], [])

    def test_similar_items(self):
        raw = "Rarity: RARE\nNew\nBand\nImplicits: 0\n+100 to maximum Life\n10% increased Cast Speed"
        stats = query(shop.similar(raw, "Ring 1", "L", 65, IDS))["stats"][1]
        self.assertEqual([f["value"]["min"] for f in stats["filters"]], [80, 8])
        self.assertIsNone(shop.similar(raw, "Flask 1", "L", 65, IDS))


if __name__ == "__main__":
    unittest.main()
