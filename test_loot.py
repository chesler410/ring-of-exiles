"""Loot filter tests. The base filter here is made up, in NeverSink's layout, so no game files are needed."""
import time
import unittest

import core
import loot
from test_core import DATA, PLAN, POB

BASE = """#Online Item Filter
#name:X
#====
# NeverSink's Indepth Loot Filter
# AUTHOR:   NeverSink
#====
# [[0400]] IDENTIFIED MODS

#====
# [[0100]] Gold
#====

Show # %D7 $type->gold $tier->stack3
	StackSize >= 5000
	BaseType == "Gold"

Show # %H3 $type->gold $tier->any
	BaseType == "Gold"

Show # $type->questlikeexception $tier->questitems
	Class == "Quest Items"

Show # %D7 $type->exotic->exceptional $tier->sockets
	Sockets >= 3
	Rarity Normal Magic Rare

#====
# [[0400]] IDENTIFIED MODS
#====

Show # $type->decorators->rareeg $tier->deco
	Rarity Rare
	SetBorderColor 0 0 0 255
	Continue

Show # %D4 $type->ut->rare $tier->gear2a
	UnidentifiedItemTier >= 2
	Rarity Rare
	BaseType == "Solar Amulet" "Conjurer Mantle"
	SetFontSize 42
	PlayAlertSound 2 300
	PlayEffect Yellow

Show # %D3 $type->rr $tier->weak
	Rarity Rare
	AreaLevel >= 65

Show # %D5 $type->endgame->flasks $tier->top
	ItemLevel >= 83
	BaseType == "Ultimate Life Flask" "Ultimate Mana Flask"

Hide # $type->hidelayer $tier->rares
	Rarity Normal Magic Rare
	Class == "Amulets" "Belts" "Body Armours" "Boots" "Gloves" "Helmets" "Rings" "Staves" "Mana Flasks"

Show # %D3 $type->leveling->rare $tier->acts
	Rarity Rare
	AreaLevel <= 64

Show # %H5 $type->sockets->general $tier->d
	Class == "Augment"
	BaseType == "Iron Rune" "Greater Storm Rune"

Show # $type->gems->uncut $tier->skill20 !apex_stier
	GemLevel >= 20
	BaseType "Uncut Skill Gem"

Hide # $type->gems->uncut $tier->exhide
	BaseType "Uncut Skill Gem" "Uncut Spirit Gem" "Uncut Support Gem"

Show # $type->waystones $tier->special
	WaystoneTier >= 1
	Class == "Waystones"

Show # $type->currency $tier->s !apex_stier
	Class == "Stackable Currency"
	BaseType == "Divine Orb" "Perfect Jeweller's Orb"

Show # $type->currency $tier->c
	Class == "Stackable Currency"
	BaseType == "Chaos Orb" "Exalted Orb" "Orb of Annulment" "Vaal Orb" "Regal Orb"

Hide # $type->currency $tier->exhide
	Class == "Stackable Currency"
	BaseType == "Exalted Orb" "Greater Jeweller's Orb" "Scroll of Wisdom"

Show # $type->uniques $tier->t1 !apex_stier
	Rarity Unique
	BaseType == "Overseer Tablet"

Show # $type->fragments->generic $tier->s !apex_stier
	BaseType == "Simulacrum"

Show # $type->fragments->generic $tier->c !fragments_c
	BaseType == "Overseer Tablet" "Sacred Bloom"

Show # $type->miscmapitemsextra $tier->reward !fragments_a
	Rarity Magic Rare Unique
	BaseType == "Inscribed Ultimatum"

Show # $type->miscmapitemsextra $tier->low !fragments_fragdmuted
	BaseType == "Inscribed Ultimatum" "Djinn Barya"
"""
DIVINE = {"Divine Orb": 1, "Orb of Annulment": 0.4, "Chaos Orb": 0.05, "Vaal Orb": 0.02, "Regal Orb": 0.005,
          "Exalted Orb": 0.01, "Uncut Skill Gem (Level 19)": 0.3, "Uncut Skill Gem (Level 18)": 0.25,
          "Uncut Skill Gem (Level 5)": 0.002, "Mystery Orb": 2, "Iron Rune": 0.06}
PRICES = {"league": "Test", "rates": {"exalted": 100}, "fetched": time.time(),
          "rows": [{"name": n, "type": "Currency", "divine": v, "change": 0} for n, v in DIVINE.items()]}


def money(name, **more):
    return {"Class": "Stackable Currency", "BaseType": name, "AreaLevel": 75, "ItemLevel": 75, **more}


def gear(cls, base, tier, rarity="Rare", **more):
    return {"Class": cls, "BaseType": base, "UnidentifiedItemTier": tier, "Rarity": rarity, "AreaLevel": 75,
            "ItemLevel": 75, "DropLevel": 70, **more}


class LootTest(unittest.TestCase):
    def setUp(self):
        self.data = {**DATA, "bases": {
            **DATA["bases"], "Solar Amulet": {"class": "Amulet", "level": 30, "defences": []},
            "Jade Amulet": {"class": "Amulet", "level": 1, "defences": []},
            "Conjurer Mantle": {"class": "Body Armour", "level": 70, "defences": ["energy_shield", "armour"]}}}
        self.plan = core.parse_plan(PLAN, self.data)
        self.plan["gear"].update({slot: {"name": base, "base": base, "unique": False, "mods": ["+50 to maximum Life"]}
                                  for slot, base in (("Amulet1", "Jade Amulet"), ("BodyArmour1", "Conjurer Mantle"))})
        self.mine = core.parse_pob(POB, self.data)

    def build(self, level=80, prices=PRICES, options=None, base=BASE, goals=None):
        result = {**core.analyze(self.plan, self.mine, self.data, goals), "level": level}
        return loot.build_filter(base, "X", self.plan, result, self.data, self.mine, prices, options)

    def hit(self, text, drop):
        found = loot.first_match(loot.parse_rules(text), drop)
        return found and found["title"]

    def style(self, text, drop):
        return loot.first_match(loot.parse_rules(text), drop)["style"]

    def sound(self, text, drop):
        return next((x for x in self.style(text, drop) if "AlertSound" in x), None)

    def test_each_price_band_gets_its_own_look(self):
        text, summary = self.build()
        for name, start in (("Divine Orb", "100"), ("Orb of Annulment", "20"), ("Chaos Orb", "5"), ("Vaal Orb", "1")):
            self.assertIn(f"price: {start} exalted or more", self.hit(text, money(name)))
            self.assertEqual(self.sound(text, money(name)) is None, name == "Vaal Orb")
        self.assertIn("$type->currency", self.hit(text, money("Regal Orb")))  # under 1 exalted keeps its old look
        self.assertEqual(summary["bands"], {"jackpot": 1, "great": 3, "good": 2, "visible": 2})

    def test_a_stack_of_cheap_currency_still_makes_a_sound(self):
        text, _ = self.build()
        self.assertIsNone(self.sound(text, money("Exalted Orb", StackSize=4)))
        self.assertIsNotNone(self.sound(text, money("Exalted Orb", StackSize=5)))

    def test_the_sound_price_can_split_a_band(self):
        text, _ = self.build(options={"sound_from": 35})
        self.assertIsNotNone(self.sound(text, money("Orb of Annulment")))
        self.assertIsNone(self.sound(text, money("Chaos Orb")))
        self.assertIsNone(self.sound(text, {"BaseType": "Uncut Skill Gem", "GemLevel": 19}))
        text, _ = self.build(options={"sound_from": 1})
        self.assertIsNotNone(self.sound(text, money("Vaal Orb")))

    def test_uncut_gems_are_priced_by_level(self):
        text, _ = self.build()
        for level, title in ((20, "skill20"), (19, "price: 20"), (18, "price: 20"), (5, "exhide")):
            self.assertIn(title, self.hit(text, {"Class": "Skill Gems", "BaseType": "Uncut Skill Gem", "GemLevel": level,
                                                 "AreaLevel": 75}))
        self.assertNotIn("(Level", text)

    def test_gold_quest_and_exceptional_items_keep_their_rules(self):
        prices = {**PRICES, "rows": PRICES["rows"] + [{"name": "Gold", "divine": 5}]}
        text, _ = self.build(prices=prices)
        self.assertIn("stack3", self.hit(text, money("Gold", StackSize=6000)))
        self.assertIn("gold $tier->any", self.hit(text, money("Gold", StackSize=10)))
        self.assertIn("questitems", self.hit(text, {"Class": "Quest Items", "BaseType": "Some Key"}))
        self.assertIn("exceptional", self.hit(text, gear("Staves", "Chiming Staff", 5, Sockets=3)))
        self.assertLess(text.index("price: 100"), text.index("# [[0100]] Gold"))
        self.assertLess(text.index("# [[0100]] Gold"), text.index("upgrade, tier 4"))

    def test_names_the_base_filter_does_not_know_are_left_out(self):
        text, summary = self.build(options={"always_show": ["Made Up Rune"]})
        self.assertEqual(summary["skipped"], ["Made Up Rune", "Mystery Orb"])
        self.assertNotIn("Mystery Orb", text)
        self.assertIn("Mystery Orb", " ".join(summary["notes"]))

    def test_missing_prices_keep_the_old_look(self):
        for prices in (None, {}, {"rows": [], "rates": {}}, {"rows": PRICES["rows"], "rates": {}}):
            text, summary = self.build(prices=prices)
            self.assertIn("$type->currency", self.hit(text, money("Divine Orb")))
            self.assertIn("No prices", summary["notes"][0])
            self.assertIn("upgrade", self.hit(text, gear("Staves", "Chiming Staff", 4)))
        old = self.build(prices={**PRICES, "fetched": time.time() - 2 * 86400})[1]
        self.assertIn("more than a day old", old["notes"][0])

    def test_always_shown_items_survive_a_strict_filter(self):
        text, _ = self.build(prices=None, options={"always_show": ["Scroll of Wisdom"]})
        for name in ("Greater Jeweller's Orb", "Scroll of Wisdom"):
            self.assertIn("always shown", self.hit(text, money(name)))
        self.assertIn("$type->currency", self.hit(text, money("Perfect Jeweller's Orb")))  # already loud, so left alone
        for level, title in ((1, "exhide"), (2, "always shown"), (5, "always shown")):
            self.assertIn(title, self.hit(text, {"BaseType": "Uncut Support Gem", "GemLevel": level, "AreaLevel": 80}))

    def test_map_gear_is_loud_from_tier_4_and_quiet_at_tier_3(self):
        text, summary = self.build()
        self.assertEqual(set(summary["classes"]), {"Staves", "Helmets", "Amulets", "Body Armours"})
        es = {"BaseEnergyShield": 50}
        for drop in (gear("Staves", "Any Staff", 4), gear("Amulets", "Jade Amulet", 5),
                     gear("Helmets", "Any Tiara", 4, **es)):
            self.assertIn("upgrade, tier 4", self.hit(text, drop))
            quiet = {**drop, "UnidentifiedItemTier": 3}
            self.assertIn("maybe, tier 3", self.hit(text, quiet))
            self.assertIsNone(self.sound(text, quiet))
            self.assertIn("hidelayer", self.hit(text, {**drop, "UnidentifiedItemTier": 2}))
        # A base that sells keeps its colour at tier 2, without the sound and beam that tier 3 does not get either.
        sells = loot.first_match(loot.parse_rules(text), gear("Amulets", "Solar Amulet", 2))
        self.assertEqual((sells["title"][4:], sells["style"]), ("$type->ut->rare $tier->gear2a", ["SetFontSize 42"]))
        self.assertIn("PlayAlertSound 2", self.sound(self.build(64)[0], gear("Bows", "Solar Amulet", 2)))
        # Every piece in the plan has energy shield, one has armour too, none has evasion.
        for defences, fits in ((es, True), ({**es, "BaseArmour": 9}, True), ({**es, "BaseEvasion": 9}, False),
                               ({"BaseArmour": 99}, False)):
            hit = self.hit(text, gear("Body Armours", "Any Robe", 4, **defences))
            self.assertEqual("upgrade" in hit, fits, defences)
        self.assertNotIn("plan base", text)

    def test_the_defence_type_comes_from_the_plan(self):
        for kinds, tests in ((["evasion"], ["BaseEnergyShield 0", "BaseArmour 0", "BaseEvasion > 0"]), ([], None)):
            bases = {n: {**b, "defences": kinds} for n, b in self.data["bases"].items()}
            self.assertEqual(loot.defence_tests(self.plan, {"bases": bases}), tests)
        self.data["bases"]["Conjurer Mantle"]["defences"] = ["armour"]  # nothing in common, so each slot uses its own base
        text, _ = self.build()
        self.assertIn("upgrade", self.hit(text, gear("Body Armours", "Any Plate", 4, BaseArmour=99)))
        self.assertNotIn("upgrade", self.hit(text, gear("Helmets", "Any Helm", 4, BaseArmour=99)))

    def test_spirit_bases_light_up_only_while_spirit_is_short(self):
        white = gear("Amulets", "Solar Amulet", 0, "Normal")
        mantle = gear("Body Armours", "Conjurer Mantle", 0, BaseEnergyShield=9, BaseArmour=9)
        for goals, lit in (({"spirit": 200}, True), ({"spirit": 50}, False), (None, False)):
            text, summary = self.build(goals=goals)
            self.assertEqual("bases with Spirit" in self.hit(text, white), lit)
            self.assertEqual("bases with Spirit" in self.hit(text, mantle), lit)
            self.assertEqual("Spirit" in " ".join(summary["notes"]), lit)
        self.mine["gear"]["Amulet1"] = {"name": "x", "base": "Solar Amulet", "unique": False, "mods": []}
        text, _ = self.build(goals={"spirit": 200})
        self.assertNotIn("Spirit", self.hit(text, white))  # already wearing one
        self.assertIn("Spirit", self.hit(text, mantle))
        for name in self.plan["gear"]:
            self.plan["gear"][name] = {**self.plan["gear"][name], "base": "Chiming Staff"}
        self.assertNotIn("bases with Spirit", self.build(goals={"spirit": 200})[0])  # the plan has no slot for them

    def test_no_loud_flask_rules_in_maps(self):
        flask = gear("Mana Flasks", "Ultimate Mana Flask", 0, "Magic", AreaLevel=70, ItemLevel=70)
        self.assertNotIn("Ring of Exiles flask", self.build(80)[0])
        self.assertIn("hidelayer", self.hit(self.build(80)[0], flask))
        self.assertIn("endgame->flasks", self.hit(self.build(80)[0], {**flask, "ItemLevel": 83}))
        self.assertIn("Ring of Exiles flask", self.hit(self.build(64)[0], flask))

    def test_map_items_are_lifted_but_never_made_quieter(self):
        text, _ = self.build()
        for name, rarity, title in (("Overseer Tablet", "Rare", "map items"), ("Overseer Tablet", "Unique", "uniques"),
                                    ("Djinn Barya", "Normal", "map items"), ("Inscribed Ultimatum", "Normal", "map items"),
                                    ("Inscribed Ultimatum", "Rare", "reward"), ("Simulacrum", "Normal", "generic"),
                                    ("Sacred Bloom", "Normal", "map items")):
            self.assertIn(title, self.hit(text, {"Class": "x", "BaseType": name, "Rarity": rarity, "AreaLevel": 75}))

    def test_waystones_from_the_chosen_tier(self):
        stone = {"Class": "Waystones", "BaseType": "Waystone", "AreaLevel": 75}
        text, _ = self.build(options={"waystone_tier": 6})
        for tier, more, title in ((5, {}, "special"), (6, {}, "Exiles waystones"), (14, {}, "Exiles waystones"),
                                  (15, {}, "special"), (10, {"Corrupted": True}, "special"),
                                  (6, {"AreaLevel": 60}, "special")):
            self.assertIn(title, self.hit(text, {**stone, "WaystoneTier": tier, **more}))
        text, summary = self.build(options={"waystone_tier": 15})
        self.assertNotIn("Ring of Exiles waystones", text)
        self.assertIn("Waystones of tier 15", " ".join(summary["notes"]))

    def test_sound_files_replace_the_game_sounds(self):
        text, _ = self.build(options={"sounds": {"jackpot": "big win.wav", "upgrade": "up.wav", "great": ""}})
        style = self.style(text, money("Divine Orb"))
        self.assertIn('CustomAlertSoundOptional "big win.wav" 300', style)
        self.assertIn("PlayAlertSound 6 300", style)  # what plays if the file is missing
        self.assertIn("up.wav", str(self.style(text, gear("Staves", "Chiming Staff", 4))))
        self.assertIn("PlayAlertSound", self.sound(text, money("Orb of Annulment")))

    def test_bad_options_get_a_plain_message(self):
        for options in ({"sound_from": "x"}, {"sound_from": 0}, {"sound_from": "nan"}, {"waystone_tier": 17},
                        {"sounds": {"good": 'a"b'}}, {"sounds": {"good": "a\nHide"}}):
            with self.subTest(options), self.assertRaises(core.BuildError):
                self.build(options=options)

    def test_credits_stay_and_the_sync_header_goes(self):
        text, _ = self.build(base="#Online Item Filter\n#name:X\n# Licence: some terms\n" + BASE.split("\n", 2)[2])
        self.assertNotIn("Online Item Filter", text)
        for kept in ("Licence: some terms", "# NeverSink's Indepth Loot Filter", "# AUTHOR:   NeverSink"):
            self.assertIn(kept, text)

    def test_the_owners_own_tier_rules_come_after_ours(self):
        own = "Show # mine\n\tRarity Rare\n\tUnidentifiedItemTier >= 3\n\n"
        heading = "#====\n# [[0400]] IDENTIFIED MODS\n#===="
        text, _ = self.build(base=BASE.replace(heading, own + heading))
        self.assertIn("upgrade", self.hit(text, gear("Staves", "Chiming Staff", 4)))
        self.assertIn("mine", self.hit(text, gear("Bows", "Any Bow", 4)))

    def test_a_filter_with_no_sections_still_works(self):
        text, _ = self.build(base='Show\n\tBaseType "Divine Orb"\n')
        self.assertIn("price: 100", self.hit(text, money("Divine Orb")))
        self.assertIn("upgrade", self.hit(text, gear("Staves", "Chiming Staff", 4)))

    def test_nothing_to_highlight_is_said_plainly(self):
        self.plan["gear"] = {}
        with self.assertRaises(core.BuildError):
            self.build(64, prices=None, base='Show\n\tBaseType "Gold"\n')
        _, summary = self.build(64)
        self.assertIn("no gear is highlighted", " ".join(summary["notes"]))


class CampaignTest(unittest.TestCase):
    """Below level 65 the gear rules are the ones the first version wrote."""
    def setUp(self):
        self.plan = core.parse_plan(PLAN, DATA)
        self.mine = core.parse_pob(POB, DATA)
        self.result = core.analyze(self.plan, self.mine, DATA, {"spirit": 200})

    def test_gear_rules_go_before_the_gear_section_and_after_gold(self):
        base = ("#Online Item Filter\n#name:X\n#====\n# [[0400]] MODS\n#====\n# [[0100]] Gold\nShow\n\tBaseType == \"Gold\"\n"
                "#====\n# [[0400]] MODS\n#====\nShow\n\tRarity Rare\n")
        text, summary = loot.build_filter(base, "X", self.plan, self.result, DATA, self.mine)
        self.assertEqual(summary["classes"], ["Staves", "Helmets"])
        self.assertNotIn("Online Item Filter", text)
        self.assertLess(text.index("Gold\""), text.index("Ring of Exiles gap"))
        self.assertLess(text.index("Ring of Exiles gap: Helmets"), text.index("Show\r\n\tRarity Rare"))
        self.assertIn("BaseEnergyShield > 0\r\n\tBaseArmour 0\r\n\tBaseEvasion 0\r\n\tDropLevel >= 44", text)
        # The plan's own base and high unidentified tiers get the loud style, ahead of the ordinary one.
        self.assertIn('BaseType == "Ancestral Tiara"', text)
        self.assertLess(text.index("UnidentifiedItemTier >= 4"), text.index("Ring of Exiles gap"))
        self.assertNotIn("UnidentifiedItemTier >= 2", text)

    def test_only_map_filters_drop_plain_gear(self):
        base = ("Show # %D3 $type->rr $tier->weak\n\tRarity Rare\n\nShow # %D4 $type->rr $tier->good\n\tRarity Rare\n\n"
                "Show # %D3 $type->leveling->rare $tier->acts\n\tRarity Rare\n\nShow # %D1 $type->currency $tier->orbs\n\tRarity Normal\n")
        for level, maps in ((64, False), (65, True)):
            text, _ = loot.build_filter(base, "X", self.plan, {**self.result, "level": level}, DATA, self.mine)
            self.assertEqual("#Show # %D3 $type->rr $tier->weak\r\n#\tRarity Rare" in text, maps)
            for kept in ("%D4 $type->rr", "%D3 $type->leveling", "%D1 $type->currency"):
                self.assertIn("\nShow # " + kept, text)
            self.assertEqual("Ring of Exiles gap" in text, not maps)

    def test_only_shows_flasks_that_can_beat_the_worn_one(self):
        worn = {"name": "x", "base": "Concentrated Ultimate Mana Flask of the Sylvan", "unique": False}
        for mods, level in (([], 1), (["63% increased Amount Recovered"], 56), (["69% increased Amount Recovered"], 67),
                            (["80% increased Amount Recovered"], None)):
            rules = loot.flask_rules(self.plan, {**self.mine, "gear": {"Mana Flask": {**worn, "mods": mods}}})
            self.assertEqual(len(rules), 0 if level is None else 1)
            if level:
                self.assertIn(f'BaseType == "Ultimate Mana Flask"\n\tItemLevel >= {level}\n', rules[0])


class ThinMarkets(unittest.TestCase):
    def test_a_price_hardly_anyone_paid_does_not_make_a_drop_loud(self):
        def worth(**volume):
            return loot.worth({"rates": {"exalted": 100}, "rows": [{"name": "Odd Rune", "divine": 2, **volume}]})["Odd Rune"]
        self.assertEqual(worth(volume=50), 200)
        self.assertEqual(worth(), 200)  # an older price list has no volumes
        self.assertLess(worth(volume=0.5), 5)


if __name__ == "__main__":
    unittest.main()
