"""Ring of Exiles loot filter: copies a chosen filter and adds rules for money and for real gear upgrades.

The game uses the first rule that fits, unless that rule says Continue. So price rules go above everything, and gear rules
go after the base filter's own gold, quest and exceptional item rules."""
import math
import re
import time

from core import DEFENCES, FILTER_CLASS, BuildError, mod_totals

MAP_LEVEL = 65
CUSTOM_SOUND = "CustomAlertSoundOptional"  # without "Optional", one missing file stops the whole filter from loading
# What one item is worth in Exalted Orbs, biggest first.
BANDS = [(100, "jackpot"), (20, "great"), (5, "good"), (1, "visible")]
# Money is gold, gear upgrades are magenta, map items are purple or blue. Each starts with its four Set lines.
LOOKS = {
    "jackpot": ["SetFontSize 45", "SetTextColor 0 0 0 255", "SetBorderColor 255 255 255 255",
                "SetBackgroundColor 255 215 0 255", "PlayEffect Red", "MinimapIcon 0 Red Star"],
    "great": ["SetFontSize 45", "SetTextColor 0 0 0 255", "SetBorderColor 255 255 255 255",
              "SetBackgroundColor 255 150 40 255", "PlayEffect Orange", "MinimapIcon 0 Orange Circle"],
    "good": ["SetFontSize 42", "SetTextColor 255 215 0 255", "SetBorderColor 255 215 0 255",
             "SetBackgroundColor 75 50 0 255", "PlayEffect Yellow", "MinimapIcon 1 Yellow Circle"],
    "visible": ["SetFontSize 40", "SetTextColor 235 205 130 255", "SetBorderColor 150 120 50 255",
                "SetBackgroundColor 30 22 0 255", "MinimapIcon 2 White Circle"],
    "upgrade": ["SetFontSize 45", "SetTextColor 255 255 255 255", "SetBorderColor 255 225 60 255",
                "SetBackgroundColor 200 0 160 255", "PlayEffect Yellow", "MinimapIcon 0 Yellow Star"],
    "maybe": ["SetFontSize 42", "SetTextColor 255 180 240 255", "SetBorderColor 200 0 160 255",
              "SetBackgroundColor 55 0 45 255", "MinimapIcon 2 Pink Star"],
    "endgame": ["SetFontSize 45", "SetTextColor 255 255 255 255", "SetBorderColor 220 170 255 255",
                "SetBackgroundColor 105 30 180 255", "PlayEffect Purple", "MinimapIcon 1 Purple Hexagon"],
    "waystone": ["SetFontSize 43", "SetTextColor 255 255 255 255", "SetBorderColor 120 200 255 255",
                 "SetBackgroundColor 15 75 140 255", "PlayEffect Blue Temp", "MinimapIcon 1 Blue Square"],
    "weak slot": ["SetFontSize 45", "SetTextColor 0 0 0 255", "SetBorderColor 255 0 200 255",
                  "SetBackgroundColor 255 225 60 255", "PlayEffect Pink", "MinimapIcon 0 Pink Star"],
}
SOUNDS = {"jackpot": "6 300", "great": "1 300", "good": "2 200", "upgrade": "1 300", "endgame": "2 200",
          "waystone": "4 200", "weak slot": "2 300"}
JEWELLERY = ("Amulets", "Rings")
# Things every build uses. They stay visible even when they are cheap and the base filter is a strict one.
ALWAYS_SHOW = ["Greater Jeweller's Orb", "Perfect Jeweller's Orb", "Exalted Orb",
               *[f"Uncut Support Gem (Level {n})" for n in (2, 3, 4, 5)]]
# Bases with Spirit built in, except sceptres, which all have it. From Path of Building 2 v0.26.0 and the repoe-fork tables.
SPIRIT_BASES = ("Solar Amulet", "Conjurer Mantle", "Runeforged Conjurer Mantle", "Runemastered Corvus Mantle",
                "Striking Spear", "Temple Spear", "Anima Quarterstaff", "Pious Quarterstaff")
# Highest "increased Amount Recovered" a flask can roll, and the item level it needs. From Path of Building 2 v0.26.0.
FLASK_RECOVERY = [(45, 1), (50, 11), (55, 23), (60, 34), (65, 46), (70, 56), (75, 67), (80, 83)]
# When fewer divines than this changed hands, the price is a guess: show the drop, but never loudly. A judgement call.
THIN, THIN_WORTH = 2, 4.9
UNCUT = re.compile(r"(Uncut (?:Skill|Spirit|Support) Gem) \(Level (\d+)\)$")


# ---------------------------------------------------------------- reading a filter

# What a drop is when nothing else is said about it. A test on anything not listed here fails.
PLAIN = {"Rarity": "Normal", "StackSize": 1, "Quality": 0, "Sockets": 0, "UnidentifiedItemTier": 0, "Corrupted": False,
         "Mirrored": False, "AnyEnchantment": False, "TwiceCorrupted": False, "IsVaalUnique": False,
         "HasVaalUniqueMod": False, "HasExplicitMod": 0, "BaseArmour": 0, "BaseEvasion": 0, "BaseEnergyShield": 0}
RARITIES = ["Normal", "Magic", "Rare", "Unique"]
COMPARE = {"": lambda a, b: a == b, "=": lambda a, b: a == b, "==": lambda a, b: a == b, ">=": lambda a, b: a >= b,
           "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "<": lambda a, b: a < b}


def parse_rules(text):
    """The active rules of a filter, in order. Rules that are commented out are left out."""
    rules = []
    for line in text.splitlines():
        start = re.match(r"(Show|Hide)\b\s*#?\s*(.*)", line)
        if start:
            rules.append({"show": start[1] == "Show", "title": start[2].strip(), "tests": [], "style": [],
                          "continue": False})
            continue
        line = line.strip()
        if not line or line.startswith("#") or not rules:
            continue
        name, _, rest = line.partition(" ")
        if name == "Continue":
            rules[-1]["continue"] = True
        elif re.match(r"Set|Play|Custom|Minimap|Disable|Enable", name):
            rules[-1]["style"].append(line)
        else:
            op, rest = re.match(r"\s*([<>=]*)\s*(.*)", rest).groups()
            rules[-1]["tests"].append((name, op, [a or b for a, b in re.findall(r'"([^"]*)"|(\S+)', rest)]))
    return rules


def fits(test, drop):
    name, op, values = test
    if name not in drop:
        return False
    have = drop[name]
    if name in ("Class", "BaseType"):
        return have in values if op == "==" else any(v in have for v in values)
    if name == "Rarity" and op in ("", "=", "=="):
        return have in values
    if name == "Rarity":
        return COMPARE[op](RARITIES.index(have), RARITIES.index(values[0]))
    if isinstance(have, bool):
        return str(have) == values[0]
    return COMPARE[op](have, float(values[0]))


def first_match(rules, drop):
    """The rule the game would use for a drop, or None. Rules that say Continue only decorate, so they are passed over."""
    drop = {**PLAIN, **drop}
    return next((r for r in rules if not r["continue"] and all(fits(t, drop) for t in r["tests"])), None)


def item_names(rules):
    """Every item name the filter itself uses. The game may refuse a whole filter over one unknown name."""
    return {v for r in rules for name, _, values in r["tests"] if name == "BaseType" for v in values}


def own_rule(rules, name, **drop):
    """The filter's rule for an item it names, in a high map. Its class is not known here, so class tests are skipped."""
    named = [{**r, "tests": [t for t in r["tests"] if t[0] != "Class"]} for r in rules
             if any(t[0] == "BaseType" and name in t[2] for t in r["tests"])]
    return first_match(named, {"BaseType": name, "AreaLevel": 82, "ItemLevel": 65, **drop})


# ---------------------------------------------------------------- writing rules

def rule(name, conditions, style):
    return "\n\t".join([f"Show # {name}"] + conditions + style)


def quoted(names):
    return " ".join(f'"{n}"' for n in sorted(names))


def look(name, sounds, sound=None):
    """The style lines, with the sound of `sound` or of the look itself. Pass sound=False for a silent one."""
    lines, sound = LOOKS[name], name if sound is None else sound
    if sound is False:
        return lines
    # The game's own sound stays as well: it plays when the file is missing.
    custom = [f'{CUSTOM_SOUND} "{sounds[sound]}" 300'] if sounds.get(sound) else []
    return lines[:4] + [f"PlayAlertSound {SOUNDS[sound]}"] + custom + lines[4:]


def read_options(options):
    options = options or {}
    try:
        sound_from = float(options.get("sound_from", 5))
        tier = int(options.get("waystone_tier", 1))
        if not (0 < sound_from < math.inf and 1 <= tier <= 16):
            raise ValueError
    except (TypeError, ValueError) as error:
        raise BuildError("The sound price must be above 0, and the Waystone tier must be 1 to 16.") from error
    sounds = {k: v for k, v in (options.get("sounds") or {}).items() if v}
    if any(not isinstance(v, str) or re.search(r'["\r\n]', v) for v in sounds.values()):
        raise BuildError("A sound file name cannot contain quotes or line breaks.")
    return sound_from, tier, list(dict.fromkeys(ALWAYS_SHOW + list(options.get("always_show") or []))), sounds


def worth(prices):
    """What one of each item sells for, in Exalted Orbs."""
    prices = prices or {}
    rate = (prices.get("rates") or {}).get("exalted")
    values = {}
    for row in prices.get("rows") or [] if rate else []:
        if row.get("divine"):
            value, volume = round(row["divine"] * rate, 2), row.get("volume")
            values[row["name"]] = min(value, THIN_WORTH) if volume is not None and volume < THIN else value
    return values


def item_rules(title, names, conditions, style):
    """Rules for items by name. Uncut gems are written the way NeverSink writes them: a base type and a gem level."""
    plain, gems, rules = [], {}, []
    for name in names:
        gem = UNCUT.match(name)
        gems.setdefault(gem[1], []).append(int(gem[2])) if gem else plain.append(name)
    if plain:
        rules.append(rule(title, conditions + [f"BaseType == {quoted(plain)}"], style))
    for gem, levels in sorted(gems.items()):
        levels.sort()
        starts = [n for n in levels if n - 1 not in levels]
        ends = [n for n in levels if n + 1 not in levels]
        for low, high in zip(starts, ends):
            level = [f"GemLevel {low}"] if low == high else [f"GemLevel >= {low}", f"GemLevel <= {high}"]
            rules.append(rule(f"{title}: {gem}", conditions + level + [f'BaseType "{gem}"'], style))
    return rules


def money_rules(values, sound_from, sounds):
    """One look per price band. Anything under 1 exalted is left to the base filter."""
    rules, counts, top = [], {}, math.inf
    for floor, band in BANDS:
        names = [n for n, v in values.items() if floor <= v < top]
        counts[band], top = len(names), floor
        loud = [n for n in names if values[n] >= sound_from]
        quiet = [n for n in names if values[n] < sound_from]
        title = f"Ring of Exiles price: {floor} exalted or more"
        rules += item_rules(title, loud, [], look(band, sounds, "good" if band == "visible" else None))
        stacks = [n for n in quiet if not UNCUT.match(n)]
        if stacks:  # a stack is worth a sound long before a single one is
            rules += item_rules(title + ", in a stack", stacks, [f"StackSize >= {math.ceil(sound_from / floor)}"],
                                look("good" if band == "visible" else band, sounds))
        rules += item_rules(title + ", quiet", quiet, [], look(band, sounds, False))
    return rules, counts


def flask_rules(plan, mine, sounds=None):
    """Show the plan's flasks only from the item level where one can recover more than the flask you wear."""
    rules = []
    for slot in ("Life Flask", "Mana Flask"):
        want, have = plan["gear"].get(slot), mine["gear"].get(slot)
        if not want or want["unique"] or (have and have["unique"]):
            continue
        owned = mod_totals(have["mods"]) if have and want["base"].lower() in have["base"].lower() else {}
        worn = owned.get("#% increased amount recovered", 0)
        # The next tier up, so a small reroll inside the tier you already have does not light up.
        level = next((level for top, level in FLASK_RECOVERY if top - 4 > worn), None)
        if level:
            rules.append(rule(f"Ring of Exiles flask: {slot}", [
                "Rarity Magic", f'BaseType == "{want["base"]}"', f"ItemLevel >= {level}"], look("upgrade", sounds or {})))
    return rules


def hunted(plan, result, data):
    """Slots where the plan asks for a rare and yours is not there yet, weakest first: (row, base name, base, class)."""
    for row in sorted(result["gear"], key=lambda r: r["score"]):
        want = plan["gear"][row["slot"]]
        base = data["bases"].get(want["base"])
        cls = FILTER_CLASS.get(base["class"]) if base else None
        # A named base or unique is not a rare to hunt for.
        if cls and row["score"] < 100 and not want["unique"] and want["mods"]:
            yield row, want["base"], base, cls


def drop_level(result):
    # Armour bases scale with level. Weapons and jewellery do not need this: good staff bases are level 2 and 25.
    return f"DropLevel >= {max(1, min(65, (result['level'] or 1) - 20))}"


def campaign_gear(plan, result, data, mine, sounds, limit=3):
    """Before maps: the plan's bases, flasks, and every rare for the weakest slots."""
    rules, classes, loud = [], [], flask_rules(plan, mine, sounds)
    for row, name, base, cls in hunted(plan, result, data):
        if row["score"] < 80:
            # Ring and amulet bases carry a useful built-in modifier, so for a slot this weak even a white one can help.
            rarity = "Rarity Normal Magic Rare" if cls in JEWELLERY and row["score"] < 25 else "Rarity Rare"
            chase = rule(f"Ring of Exiles plan base: {name}", [rarity, f'BaseType == "{name}"'], look("upgrade", sounds))
            if chase not in loud:
                loud.append(chase)
        if cls in classes or len(classes) >= limit:
            continue
        classes.append(cls)
        conditions = ["Rarity Rare", f'Class == "{cls}"']
        if base["defences"]:
            conditions += [f"{test} > 0" if kind in base["defences"] else f"{test} 0" for kind, test in DEFENCES.items()]
            conditions.append(drop_level(result))
        loud.append(rule(f"Ring of Exiles high tier: {cls}", conditions + ["UnidentifiedItemTier >= 4"],
                         look("upgrade", sounds)))
        rules.append(rule(f"Ring of Exiles gap: {cls}", conditions, look("weak slot", sounds)))
    return loud + rules, classes


def defence_tests(plan, data):
    """Which armour suits the build, from all the plan's armour. A type every piece has is needed, a type no piece has is
    ruled out, and a type only some have is allowed. Returns None when the pieces share nothing."""
    bases = [data["bases"].get(g["base"]) for g in plan["gear"].values() if not g["unique"]]
    kinds = [set(b["defences"]) for b in bases if b and b["defences"]]
    shared = set.intersection(*kinds) if kinds else set()
    if not shared:
        return None
    used = set.union(*kinds)
    return [f"{test} > 0" if kind in shared else f"{test} 0" for kind, test in DEFENCES.items()
            if kind in shared or kind not in used]


def spirit_bases(result, data, mine, known, wanted):
    """Bases with Spirit built in, for slots the plan fills, while the Spirit goal is not met."""
    if not any(s["area"] == "spirit" and s["have"] < s["goal"] for s in result["stats"]):
        return []
    worn = [x["base"] for x in mine["gear"].values()]
    have = {data["bases"][b]["class"] for b in SPIRIT_BASES if b in data["bases"] and any(b in w for w in worn)}
    found = []
    for name in SPIRIT_BASES:
        base = data["bases"].get(name)
        kinds = wanted.get(FILTER_CLASS.get(base["class"])) if base and name in known else None
        if kinds is not None and base["class"] not in have and all(
                (kind in base["defences"]) == test.endswith("> 0") for kind, name_ in DEFENCES.items()
                for test in kinds if test.startswith(name_)):
            found.append(name)
    return found


def map_gear(plan, result, data, mine, known, sounds):
    """In maps: loud for unidentified tier 4 and up, a quiet colour for tier 3, nothing for the rest."""
    suits, wanted = defence_tests(plan, data), {}
    for _, _, base, cls in hunted(plan, result, data):
        tests = []
        if base["defences"]:
            own = [f"{test} > 0" if kind in base["defences"] else f"{test} 0" for kind, test in DEFENCES.items()]
            tests = suits or own
        wanted.setdefault(cls, tests)
    groups, rules = {}, []
    for cls, tests in wanted.items():
        groups.setdefault(tuple(tests), []).append(cls)
    for tier, title, style in ((4, "upgrade, tier 4 and up", look("upgrade", sounds)),
                               (3, "maybe, tier 3", look("maybe", sounds, False))):
        for tests, classes in groups.items():
            conditions = ["Rarity Rare", f"UnidentifiedItemTier >= {tier}", f"Class == {quoted(classes)}", *tests]
            rules.append(rule(f"Ring of Exiles {title}", conditions + ([drop_level(result)] if tests else []), style))
    spirit = spirit_bases(result, data, mine, known, wanted)
    if spirit:
        rules.insert(0, rule("Ring of Exiles bases with Spirit", [
            "Rarity Normal Magic Rare", f"BaseType == {quoted(spirit)}"], look("upgrade", sounds)))
    return rules, list(wanted), spirit


def endgame_rules(base_rules, known, tier, sounds):
    """Lift tablets, trial keys, boss fragments and ordinary Waystones. Anything the base filter already gives one of its
    two biggest looks keeps it, and so do unique tablets."""
    kinds = re.compile(r"\$type->(fragments|maplike|miscmapitemsextra)\b")
    names = {n for n in known if re.search(r"( Tablet|^Djinn Barya|^Inscribed Ultimatum)$", n)}
    for r in base_rules:
        if kinds.search(r["title"]):
            names |= item_names([r])
    groups, rules = {}, []
    for name in names:
        plain = []
        for rarity in RARITIES[:3]:
            own = own_rule(base_rules, name, Rarity=rarity)
            if not own or not re.search(r"!(apex_stier|fragments_a)\b", own["title"]):
                plain.append(rarity)
        if plain:
            every = len(plain) == 3 and not name.endswith(" Tablet")
            groups.setdefault(() if every else tuple(plain), []).append(name)
    for rarities, found in sorted(groups.items()):
        rules.append(rule("Ring of Exiles map items", [f"AreaLevel >= {MAP_LEVEL}"]
                          + ([f"Rarity {' '.join(rarities)}"] if rarities else [])
                          + [f"BaseType == {quoted(found)}"], look("endgame", sounds)))
    if tier <= 14:  # tier 15 and up, and corrupted ones, have their own bigger looks
        rules.append(rule("Ring of Exiles waystones", [
            f"AreaLevel >= {MAP_LEVEL}", f"WaystoneTier >= {tier}", "WaystoneTier <= 14", "Corrupted False",
            "AnyEnchantment False", 'Class == "Waystones"'], look("waystone", sounds)))
    return rules


def hide_plain_gear(lines):
    """Switch off NeverSink's rules for ordinary endgame gear, as its Very Strict version does. %D3 marks a rule that ends
    after Strict. Currency, runes, waystones, uniques and exceptional items keep their own rules."""
    out, off = [], False
    for line in lines:
        if re.match(r"#?(Show|Hide)\b", line):
            off = bool(re.match(r"Show\b.*%D[0-3] \$type->(endgame|ut|rr|rare)\b", line))
        elif not line.strip():
            off = False
        out.append("#" + line if off else line)
    return out


def quiet_tier_2(lines):
    """Take the sound and beam off NeverSink's rules for unidentified tier 2, which is common in maps. The look stays."""
    tier_2, out = False, []
    for line in lines:
        if re.match(r"#?(Show|Hide)\b", line):
            tier_2 = False
        tier_2 = tier_2 or bool(re.match(r"\s+UnidentifiedItemTier (>= )?2\b", line))
        out.append("#" + line if tier_2 and re.match(r"\s+Play(AlertSound|Effect)\b", line) else line)
    return out


def drop_sync_header(lines):
    """The game may take a copy for an online filter if its sync header stays. Credits found in it are kept."""
    kept = []
    if lines[0].startswith("#Online Item Filter"):
        while lines and lines[0].startswith("#") and not lines[0].startswith("#="):
            line = lines.pop(0)
            if re.search(r"licen[cs]e|copyright|author", line, re.I):
                kept.append(line)
    return kept + lines


def section_start(lines, at):
    """Step back from a rule over its NeverSink section heading, so new rules do not split the two."""
    back = at
    while back and (not lines[back - 1].strip() or lines[back - 1].startswith("#")):
        back -= 1
        if re.match(r"# \[\[\d+\]\]", lines[back]):
            return back - 1 if back and lines[back - 1].startswith("#=") else back
    return at


def gear_start(lines, first):
    """Where gear rules go: ahead of section 0400, or of the owner's own tier rules if those come sooner."""
    sections = [i for i, x in enumerate(lines) if x.startswith("# [[0400]]")]  # contents list, then the section
    at = sections[-1] - 1 if len(sections) > 1 else first
    tier = next((i for i, x in enumerate(lines[:at]) if x.strip().startswith("UnidentifiedItemTier")), None)
    if tier is None:
        return at
    while not re.match(r"(Show|Hide)\b", lines[tier]):
        tier -= 1
    while tier and (not lines[tier - 1].strip() or lines[tier - 1].startswith("#")):
        tier -= 1
    return tier if lines[tier].strip() else tier + 1


def build_filter(base_text, base_name, plan, result, data, mine, prices=None, options=None):
    """A copy of the base filter with price rules on top and gear rules ahead of its own. Returns (text, summary)."""
    sound_from, tier, always, sounds = read_options(options)
    lines = drop_sync_header(base_text.lstrip("\ufeff").replace("\r\n", "\n").split("\n"))
    base_rules, notes = parse_rules("\n".join(lines)), []
    known, maps = item_names(base_rules), (result["level"] or 1) >= MAP_LEVEL

    def usable(name):
        gem = UNCUT.match(name)
        return (gem[1] if gem else name) in known and name != "Gold"  # gold has its own stack rules

    values = worth(prices)
    if not values:
        notes.append("No prices were available, so currency keeps the look of the filter you started from.")
    elif prices.get("fetched") and time.time() - prices["fetched"] > 86400:
        notes.append("These prices are more than a day old.")
    skipped = sorted(n for n in {*[n for n, v in values.items() if v >= 1], *always[len(ALWAYS_SHOW):]} if not usable(n))
    if skipped:
        notes.append(f"Left out because the filter you started from does not know them: {', '.join(skipped)}.")
    values = {n: v for n, v in values.items() if usable(n)}
    top, bands = money_rules(values, sound_from, sounds)

    used = []
    for name in (n for n in always if usable(n) and values.get(n, 0) < 1):
        gem = UNCUT.match(name)
        own = own_rule(base_rules, gem[1], GemLevel=int(gem[2])) if gem else own_rule(base_rules, name)
        if own and not own["show"]:
            used.append(name)
    top += item_rules("Ring of Exiles always shown", used, [], look("visible", sounds, False))

    if maps:
        gear, classes, spirit = map_gear(plan, result, data, mine, known, sounds)
        gear = endgame_rules(base_rules, known, tier, sounds) + gear
        lines = quiet_tier_2(hide_plain_gear(lines))
        if spirit:
            notes.append(f"Your Spirit is under its goal, so these are highlighted too: {', '.join(spirit)}.")
        if tier > 14:
            notes.append("Waystones of tier 15 and 16 keep the look of the filter you started from.")
    else:
        gear, classes = campaign_gear(plan, result, data, mine, sounds)
        notes.append(f"These are the campaign rules. Make the filter again at level {MAP_LEVEL} for the map rules.")
    if not classes:
        notes.append("The plan names no rare items for your weak slots, so no gear is highlighted.")
    if not top and not gear:
        raise BuildError("There are no prices, and the plan names no rare bases for your weak slots, so there is nothing "
                         "to highlight.")

    first = next((i for i, x in enumerate(lines) if re.match(r"(Show|Hide)\b", x)), len(lines))
    at = gear_start(lines, first)
    start = min(section_start(lines, first), at)

    def block(title, rules):
        return [f"# Ring of Exiles rules: {title}", "", *"\n\n".join(rules).split("\n"), ""] if rules else []

    head = [f"# Ring of Exiles. Local filter made from {base_name}."]
    if "NeverSink" in base_text:
        head.append("# Built on NeverSink's filter. Their credits and links are kept below.")
    if values:
        head.append(f"# Prices: poe.ninja, {prices.get('league') or 'league not known'}. They do not update by themselves.")
    lines = (head + [""] + lines[:start] + block("what sells", top) + lines[start:at]
             + block("map items and gear upgrades" if maps else "your weakest slots", gear) + lines[at:])
    return "\r\n".join(lines), {"classes": classes, "bands": bands, "rules": len(top) + len(gear), "skipped": skipped,
                                "notes": notes}
