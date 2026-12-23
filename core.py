"""Ring of Exiles core: read build plans and characters, compare them, rank the gaps. Standard library only."""
import base64
import json
import re
import zlib
from xml.etree import ElementTree

SLOT_FROM_POB = {
    "Weapon 1": "Weapon1", "Weapon 2": "Offhand1", "Weapon 1 Swap": "Weapon2", "Weapon 2 Swap": "Offhand2",
    "Helmet": "Helm1", "Body Armour": "BodyArmour1", "Gloves": "Gloves1", "Boots": "Boots1", "Amulet": "Amulet1",
    "Belt": "Belt1", "Ring 1": "Ring1", "Ring 2": "Ring2", "Flask 1": "Life Flask", "Flask 2": "Mana Flask",
    "Charm 1": "Charm 1", "Charm 2": "Charm 2", "Charm 3": "Charm 3",
}
# Every slot that can be compared. Charms are left out: plans only name their base.
SLOT_LABEL = {
    "Weapon1": "Weapon", "Offhand1": "Off hand", "Weapon2": "Swap weapon", "Offhand2": "Swap off hand",
    "Helm1": "Helmet", "BodyArmour1": "Body armour", "Gloves1": "Gloves", "Boots1": "Boots", "Amulet1": "Amulet",
    "Belt1": "Belt", "Ring1": "Ring 1", "Ring2": "Ring 2", "Life Flask": "Life flask", "Mana Flask": "Mana flask",
}
FILTER_CLASS = {
    "Staff": "Staves", "Warstaff": "Quarterstaves", "Wand": "Wands", "Sceptre": "Sceptres", "Focus": "Foci",
    "Bow": "Bows", "Crossbow": "Crossbows", "Quiver": "Quivers", "Spear": "Spears", "Dagger": "Daggers",
    "Talisman": "Talismans", "One Hand Mace": "One Hand Maces", "Two Hand Mace": "Two Hand Maces",
    "One Hand Sword": "One Hand Swords", "Two Hand Sword": "Two Hand Swords", "Buckler": "Bucklers",
    "Targe": "Targes", "CrestShield": "Crest Shields", "TowerShield": "Tower Shields", "TrapTool": "Traps",
    "Helmet": "Helmets", "Body Armour": "Body Armours", "Gloves": "Gloves", "Boots": "Boots", "Amulet": "Amulets",
    "Belt": "Belts", "Ring": "Rings",
}
DEFENCES = {"energy_shield": "BaseEnergyShield", "armour": "BaseArmour", "evasion": "BaseEvasion"}
NUMBER = re.compile(r"\d+(?:\.\d+)?")
ROLL = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")  # a range such as (41-45)
NUMERALS = ["I", "II", "III", "IV", "V"]


class BuildError(ValueError):
    """A file or code that is not a build we can read. The message is shown to the user."""


# ---------------------------------------------------------------- reading

def gem_key(gem_id):
    """Plans and PoB disagree on Items/Gem and Items/Gems, so compare on the last part only."""
    return gem_id.rsplit("/", 1)[-1]


def gem_name(gem_id, data):
    known = data["gems"].get(gem_key(gem_id))
    return known["name"] if known else re.sub(r"^(Skill|Support)Gem", "", gem_key(gem_id))


def is_support(gem_id, data):
    known = data["gems"].get(gem_key(gem_id))
    return known["support"] if known else "Support" in gem_id


def make_skill(gem_id, others, data):
    """`ids` has the full ids, the skill's own first, because names alone cannot be written back to a .build file."""
    return {"name": gem_name(gem_id, data), "supports": [gem_name(x, data) for x in others], "ids": [gem_id, *others]}


def strip_markup(text):
    text = re.sub(r"<[^<>]*>", "", text or "")
    return text.replace("{", "").replace("}", "").strip()


def plan_content(raw):
    """(wrapper, content) of an in-game build plan: a .build file, or one the game synced from a build site."""
    try:
        doc = json.loads(raw)
    except ValueError as error:
        raise BuildError("That is not a readable .build file.") from error
    wrapper = doc.get("build", doc) if isinstance(doc, dict) else {}
    content = wrapper.get("content", wrapper) if isinstance(wrapper, dict) else {}
    if not isinstance(content, dict) or not (content.get("passives") or content.get("skills")):
        raise BuildError("That file has no passives or skills in it.")
    return wrapper, content


def parse_plan(raw, data):
    wrapper, content = plan_content(raw)
    try:
        return read_plan(wrapper, content, data)
    except (AttributeError, KeyError, TypeError) as error:
        raise BuildError("That .build file is not laid out the way the game writes them.") from error


def entry(x):
    """A passive, skill or support is either an id or an object with one."""
    return {"id": x} if isinstance(x, str) else x


def plan_item(item):
    """What one inventory hint asks for: a name on the first line, then modifiers."""
    lines = [x.strip() for x in strip_markup(item.get("additional_text")).splitlines() if x.strip()]
    unique = item.get("unique_name")
    name = unique or (lines[0] if lines else "")
    mods = [re.sub(r"^\d+\.\s+", "", x) for x in (lines if unique else lines[1:])]
    return {"name": name, "base": name, "unique": bool(unique), "mods": mods}


def read_plan(wrapper, content, data):
    skills = []
    for skill in map(entry, content.get("skills") or []):
        skills.append(make_skill(skill["id"], [entry(s)["id"] for s in skill.get("support_skills") or []], data))
    gear, charms = {}, 0
    for item in content.get("inventory_slots") or []:
        wanted = plan_item(item)
        slot = item.get("inventory_id", "")
        if slot == "Flask1":
            slot = "Mana Flask" if "mana" in wanted["name"].lower() else "Life Flask"
        elif slot == "Charm1":
            charms += 1
            slot = f"Charm {charms}"
        gear[slot] = wanted
    author = content.get("author")
    if "@" in (author or ""):  # Mobalytics exports put the account's email address here
        author = None
    return {
        "name": content.get("name") or "Unnamed plan", "author": author, "link": content.get("link"),
        "updated": wrapper.get("lastUpdate"), "level": None, "skills": skills, "gear": gear, "stats": {},
        "passives": [entry(p)["id"] for p in content.get("passives") or []], "ascendancy": content.get("ascendancy"),
        "weapon_sets": {p["id"]: p["weapon_set"] for p in map(entry, content.get("passives") or []) if p.get("weapon_set") in (1, 2)},
    }


def decode_pob(text):
    """Accept PoB XML, or the export code PoB copies to the clipboard."""
    text = text.strip()
    if not text.startswith("<"):
        try:
            packed = base64.urlsafe_b64decode(re.sub(r"\s", "", text) + "===")
            unzip = zlib.decompressobj()
            xml = unzip.decompress(packed, 20_000_000)
            text = xml.decode("utf-8")
        except Exception as error:
            raise BuildError("That is not a Path of Building code or XML.") from error
        if unzip.unconsumed_tail:
            raise BuildError("That Path of Building code is too large.")
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise BuildError("That XML has declarations a Path of Building file never has.")
    return text


QUEST = re.compile(r'<Input\b[^>]*\bname="quest[^"]*"[^>]*/>')
# Every reward the campaign gives as a hidden passive. Path of Building saves from v0.26.0 and before never have these, because its tree
# did not know them. Once one is in the save, Path of Building counts the rewards from there, and ticks would count them twice.
QUEST_PASSIVES = frozenset("7753 7855 9654 14354 17386 22820 30762 34570 44745 46213 48343 49123 49308 52660 55625 57906 61559 61963 "
                           "64768".split())


def quest_passives(text):
    """Whether the tree Path of Building has selected holds campaign rewards as passives."""
    trees = re.findall(r'<Spec\b[^>]*\bnodes="([^"]*)"', text)
    chosen = re.search(r'<Tree\b[^>]*\bactiveSpec="(\d+)"', text)
    index = int(chosen[1]) - 1 if chosen else 0
    return 0 <= index < len(trees) and not QUEST_PASSIVES.isdisjoint(trees[index].split(","))


def keep_quests(text, kept):
    """Path of Building's character import can switch every campaign reward off. Remember the last save that had some,
    and put them back into one that has none. Returns the text, what to remember, and whether it was filled in."""
    found = [x.group(0) for x in QUEST.finditer(text)]
    if any('boolean="false"' not in x for x in found):
        return text, found, False
    if not found or not kept or quest_passives(text):
        return text, kept, False
    at = text.index(found[0])
    return text[:at] + "".join(kept) + QUEST.sub("", text[at:]), kept, True


def put_stats(text, stats):
    def swap(match):
        value = stats.get(match[2])
        return f"{match[1]}{value}{match[3]}" if isinstance(value, (int, float)) else match[0]
    return re.sub(r'(<PlayerStat stat="([^"]*)" value=")[^"]*(")', swap, text)


def parse_pob(text, data, name="Path of Building import"):
    try:
        root = ElementTree.fromstring(decode_pob(text))
    except ElementTree.ParseError as error:
        raise BuildError("That Path of Building file is damaged.") from error
    if root.tag == "PathOfBuilding":
        raise BuildError("That is a Path of Exile 1 build. This tool reads PoE2 builds.")
    build = root.find("Build")
    if root.tag != "PathOfBuilding2" or build is None:
        raise BuildError("That is not a Path of Building 2 build.")
    stats = {}
    for stat in build.findall("PlayerStat"):
        try:
            stats[stat.get("stat")] = float(stat.get("value"))
        except (TypeError, ValueError):
            pass

    def active(parent, child, attribute):
        """The set PoB has selected. Falls back to the parent itself for files that have no sets."""
        box = root.find(parent)
        if box is None:
            return None
        options = box.findall(child)
        wanted = box.get(attribute)
        return next((x for x in options if x.get("id") == wanted), options[0] if options else box)

    tree = root.find("Tree")
    specs = tree.findall("Spec") if tree is not None else []
    index = int(tree.get("activeSpec") or 1) - 1 if tree is not None else 0
    spec = specs[index] if 0 <= index < len(specs) else None
    numbers = [n for n in (spec.get("nodes") or "").split(",") if n] if spec is not None else []
    passives = [data["passives"][n]["id"] for n in numbers if n in data["passives"]]

    sets = {data["passives"][n]["id"]: number for number in (1, 2) for box in (spec.findall(f"WeaponSet{number}") if spec is not None else [])
            for n in (box.get("nodes") or "").split(",") if n in data["passives"]}

    warnings = []
    config = active("Config", "ConfigSet", "activeConfigSet")
    quests = [x for x in config.findall("Input") if (x.get("name") or "").startswith("quest")] if config is not None else []
    if quests and all(x.get("boolean") == "false" for x in quests) and QUEST_PASSIVES.isdisjoint(numbers):
        warnings.append("Every campaign quest reward is off in Path of Building, so Spirit, resistances and mana read low. "
                        "Tick the ones you have done in its Configuration tab, then save.")
    if stats.get("SpiritUnreserved", 0) < 0:
        warnings.append(f"Path of Building counts {-stats['SpiritUnreserved']:.0f} less Spirit than your active skills "
                        "reserve, so its Spirit total is probably wrong. Compare it with your character sheet.")

    skills, main_skill = [], None
    groups = active("Skills", "SkillSet", "activeSkillSet")
    for number, group in enumerate(groups.findall("Skill") if groups is not None else [], 1):
        if group.get("enabled") == "false":
            continue
        gems = [g.get("gemId") for g in group.findall("Gem") if g.get("gemId") and g.get("enabled") != "false"]
        main = next((g for g in gems if not is_support(g, data)), None)
        if main:
            gems.remove(main)
            if number == int(build.get("mainSocketGroup") or 1):
                main_skill = gem_name(main, data)
            skills.append(make_skill(main, gems, data))

    items = {item.get("id"): parse_pob_item(item.text or "") for item in root.findall("Items/Item")}
    slots = active("Items", "ItemSet", "activeItemSet")
    gear = {}
    for slot in slots.findall("Slot") if slots is not None else []:
        key, item = SLOT_FROM_POB.get(slot.get("name")), items.get(slot.get("itemId"))
        if key and item:
            if key.endswith("Flask"):
                key = "Mana Flask" if "mana" in item["base"].lower() else "Life Flask"
            gear[key] = item
    kind, ascendancy = (x if x != "None" else None for x in (build.get("className"), build.get("ascendClassName")))
    return {
        "name": name, "author": None, "link": None, "updated": None, "level": int(build.get("level") or 0),
        "class": kind, "ascendancy": ascendancy,
        "skills": skills, "gear": gear, "stats": stats, "passives": passives, "weapon_sets": sets,
        "about": re.sub(r"\^(?:x[0-9A-Fa-f]{6}|\d)", "", root.findtext("Notes") or "").strip(),  # without its colour codes
        "unmapped": len(numbers) - len(passives), "warnings": warnings, "main_skill": main_skill,
    }


def rolled(line, at=None):
    """Path of Building writes a roll as {range:0.75}+(41-45)%, which is +44%. Without a range the text stays as it is."""
    found = re.search(r"\{range:([\d.]+)\}", line)
    at = float(found[1]) if found else at
    if at is None:
        return line

    def value(match):
        low, high = float(match[1]), float(match[2])
        return f"{low + at * (high - low):.{max(len(x.partition('.')[2]) for x in match.groups())}f}"
    return ROLL.sub(value, line)


def parse_pob_item(text):
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    start = next((i for i, x in enumerate(lines) if x.startswith("Rarity:")), None)
    rarity = lines[start].split(":", 1)[1].strip().upper() if start is not None else "NORMAL"
    lines = lines[start + 1:] if start is not None else lines
    name = lines[0] if lines else "Unknown"
    base = lines[1] if rarity in ("RARE", "UNIQUE") and len(lines) > 1 else name
    at = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), None)
    mods = [re.sub(r"\{[^{}]*\}", "", rolled(x)) for x in lines[at + 1:]] if at is not None else []
    return {"name": name, "base": base, "unique": rarity == "UNIQUE", "mods": [x for x in mods if x != "Corrupted"]}


# ---------------------------------------------------------------- comparing

def percent(part, whole):
    return round(100 * part / whole) if whole else None


def split_tier(name):
    """'Magnified Area II' becomes ('Magnified Area', 2). Tiers of one support count as partly right."""
    found = re.fullmatch(r"(.+?)\s+(I|II|III|IV|V)", name)
    return (found.group(1), NUMERALS.index(found.group(2)) + 1) if found else (name, 1)


def compare_gems(plan, mine):
    points = total = 0
    rows, owned = [], {s["name"]: s for s in mine["skills"]}
    for skill in plan["skills"]:
        have = owned.get(skill["name"])
        row = {"name": skill["name"], "have": bool(have), "missing": [], "upgrade": [], "extra": []}
        spare = {split_tier(s)[0]: s for s in have["supports"]} if have else {}
        earned = 2 if have else 0
        for support in skill["supports"]:
            kind, level = split_tier(support)
            held = spare.pop(kind, None)
            if held is None:
                row["missing"].append(support)
            elif split_tier(held)[1] < level:
                earned += 0.5
                row["upgrade"].append(support)
            else:
                earned += 1
        row["extra"] = sorted(spare.values())
        row["lost"] = 2 + len(skill["supports"]) - earned
        points += earned
        total += 2 + len(skill["supports"])
        rows.append(row)
    planned = {s["name"] for s in plan["skills"]}
    return percent(points, total), rows, sorted(n for n in owned if n not in planned), total


def compare_passives(plan, mine, data):
    """Score the share of points already spent that are on the plan, so a lower level is not a fault."""
    info = {p["id"]: p for p in data["passives"].values()}

    def label(p):
        return info.get(p, {}).get("name") or p

    def notable(p):
        return info.get(p, {}).get("notable")

    planned = {p for p in plan["passives"] if not info.get(p, {}).get("free")}
    spent = [p for p in dict.fromkeys(mine["passives"]) if not info.get(p, {}).get("free")]
    on_plan = [p for p in spent if p in planned]
    return percent(len(on_plan), len(spent)), {
        "spent": len(spent), "on_plan": len(on_plan), "planned": len(planned),
        "next": [label(p) for p in plan["passives"] if notable(p) and p not in spent][:6],
        "off_plan": [label(p) for p in spent if p not in planned and notable(p)],
        "off_plan_count": len(spent) - len(on_plan),
    }


def mod_kind(mod):
    return NUMBER.sub("#", rolled(mod, 0)).strip().lower()


def mod_totals(mods):
    """'+30% to Cold Resistance' becomes {'+#% to cold resistance': 30}. Repeated lines add up, and a range counts from its low end."""
    totals = {}
    for mod in (m for m in mods if not m.startswith("Grants Skill")):  # comes with the base, not a roll
        numbers = [float(n) for n in NUMBER.findall(rolled(mod, 0))]
        totals[mod_kind(mod)] = totals.get(mod_kind(mod), 0) + (sum(numbers) / len(numbers) if numbers else 1)
    return totals


def compare_gear(plan, mine):
    rows = []
    for slot, label in SLOT_LABEL.items():
        want, have = plan["gear"].get(slot), mine["gear"].get(slot)
        if not want:
            continue
        row = {"slot": slot, "label": label, "want": want["name"], "have": have["name"] if have else None,
               "missing": [], "low": []}
        wanted = {} if want["unique"] else mod_totals(want["mods"])
        if wanted:
            owned = mod_totals(have["mods"]) if have else {}
            earned = 0
            for kind, amount in wanted.items():
                got = owned.get(kind, 0)
                earned += min(1, got / amount) if amount else 1
                text = next(m for m in want["mods"] if mod_kind(m) == kind)
                if not got:
                    row["missing"].append(text)
                elif got < amount * 0.5:
                    row["low"].append(f"{text} (you have {got:g})")
            row["score"] = percent(earned, len(wanted))
        else:  # a unique, or a plan that only names the base
            match = have and want["name"].lower() in (have["name"].lower(), have["base"].lower())
            row["score"] = 100 if match else 0
            if not match:
                row["missing"].append(want["name"])
        rows.append(row)
    return percent(sum(r["score"] for r in rows), 100 * len(rows)), rows


def compare_stats(mine, goals, mana=True):
    stats, rows = mine["stats"], []
    scores = {"resistances": None, "mana": None, "spirit": None}

    def check(area, name, have, goal):
        rows.append({"area": area, "name": name, "have": have, "goal": goal})

    for kind in ("Fire", "Cold", "Lightning"):
        if f"{kind}Resist" in stats:
            check("resistances", f"{kind} resistance", stats[f"{kind}Resist"], 75)
    regen = stats.get("ManaRegenRecovery")
    if mana and regen is not None and stats.get("ManaPerSecondCost"):
        check("mana", f"Mana regen against {mine.get('main_skill') or 'main skill'} cost, per second", regen, stats["ManaPerSecondCost"])
    for area, key, stat, name in (
        ("mana", "mana", "Mana", "Maximum mana"), ("mana", "regen", "ManaRegenRecovery", "Mana regen per second"),
        ("spirit", "spirit", "Spirit", "Spirit"), ("defence", "life", "Life", "Life"),
        ("defence", "es", "EnergyShield", "Energy shield"), ("defence", "armour", "Armour", "Armour"),
        ("defence", "evasion", "Evasion", "Evasion"), ("defence", "chaos", "ChaosResist", "Chaos resistance"),
        ("attributes", "str", "Str", "Strength"), ("attributes", "dex", "Dex", "Dexterity"),
        ("attributes", "int", "Int", "Intelligence"),
    ):
        if goals.get(key) and stat in stats and (mana or area != "mana"):
            check(area, name, stats[stat], goals[key])
    for area in scores:
        parts = [max(0, min(1, r["have"] / r["goal"])) for r in rows if r["area"] == area]
        scores[area] = percent(sum(parts), len(parts))
    return scores, rows


def analyze(plan, mine, data, goals=None, weights=None):
    weights = weights or WEIGHT
    gems, gem_rows, extra_skills, gem_points = compare_gems(plan, mine)
    passives, passive_info = compare_passives(plan, mine, data)
    gear, gear_rows = compare_gear(plan, mine)
    stat_scores, stat_rows = compare_stats(mine, goals or {}, bool(weights["mana"]))
    scores = {"gems": gems, "passives": passives, "gear": gear, **stat_scores}
    return {
        "scores": scores, "gems": gem_rows, "extra_skills": extra_skills, "passives": passive_info, "gear": gear_rows,
        "stats": stat_rows, "gaps": rank_gaps(gem_rows, gem_points, passive_info, gear_rows, scores, stat_rows,
                                             weights),
        "level": mine["level"], "unmapped": mine.get("unmapped", 0),
        "warnings": mine.get("warnings", []),
    }


# How much each area matters, and how hard each kind of fix is. Judgement calls, not game data: tune freely.
WEIGHT = {"gems": 25, "passives": 20, "gear": 25, "resistances": 15, "mana": 10, "spirit": 5}
EFFORT = {"respec": 1.0, "gem": 1.3, "gear": 2.2}


def rank_gaps(gems, gem_points, passives, gear, scores, stats, weights):
    """Each gap is worth the weighted points it loses, divided by effort so cheap fixes rise."""
    gaps = []

    def add(area, title, detail, loss, cost, about=None):
        if loss > 0:
            gaps.append({"area": area, "title": title, "detail": detail, "cost": cost, "about": about,
                         "rank": round(loss / EFFORT[cost], 3)})

    for row in gems:
        steps = []
        if row["missing"]:
            steps.append(("Add " if row["have"] else "Supports: ") + ", ".join(row["missing"]))
        if row["upgrade"]:
            steps.append("Upgrade to " + ", ".join(row["upgrade"]))
        if row["extra"] and steps:
            steps.append("Not in the plan: " + ", ".join(row["extra"]))
        title = f"Fix {row['name']} supports" if row["have"] else f"Add {row['name']}"
        add("gems", title, ". ".join(steps), weights["gems"] * row["lost"] / max(1, gem_points), "gem", row["name"])
    if passives["off_plan_count"]:
        named = ", ".join(passives["off_plan"][:4])
        upcoming = ", ".join(passives["next"][:3]) or "nothing left"
        count = passives["off_plan_count"]
        add("passives", f"{count} passive {'point is' if count == 1 else 'points are'} off the plan",
            (f"Notables: {named}. " if named else "") + f"Next on the plan: {upcoming}",
            weights["passives"] * passives["off_plan_count"] / max(1, passives["spent"]), "respec")
    for row in gear:
        add("gear", f"{row['label']}: {row['score']}% of the ideal item",
            "Look for: " + "; ".join((row["missing"] + row["low"])[:4]) if row["missing"] or row["low"]
            else "Same modifiers, higher rolls",
            weights["gear"] * (100 - row["score"]) / 100 / len(gear), "gear", row["slot"])
    for area, title in (("resistances", "Resistances are under 75%"), ("mana", "Mana is under its goals"),
                        ("spirit", "Spirit is under its goal")):
        short = [s for s in stats if s["area"] == area and s["have"] < s["goal"]]
        if short:
            add(area, title, "; ".join(f"{s['name']}: {s['have']:.0f} of {s['goal']:.0f}" for s in short),
                weights[area] * (100 - scores[area]) / 100, "gear")
    return sorted(gaps, key=lambda g: -g["rank"])


def plan_changes(old, new, data):
    """What moved between two versions of the same plan, or None."""
    names = {p["id"]: p["name"] for p in data["passives"].values()}

    def parts(plan):
        gems = {s["name"] for s in plan["skills"]}
        gems |= {f"{s['name']}: {x}" for s in plan["skills"] for x in s["supports"]}
        gear = {f"{SLOT_LABEL.get(k, k)}: {v['name']}" for k, v in plan["gear"].items()}
        return {"gems": gems, "gear": gear, "passives": set(plan["passives"])}

    before, after, out = parts(old), parts(new), {}
    for area in before:
        out[area] = {"added": sorted(names.get(x, x) for x in after[area] - before[area]),
                     "removed": sorted(names.get(x, x) for x in before[area] - after[area])}
    return out if any(v["added"] or v["removed"] for v in out.values()) else None


# ---------------------------------------------------------------- game data

def prune_data(tree, gems, bases):
    """Keep only what the comparison needs from the repoe-fork tables."""
    passives, starts = {}, set(tree.get("roots", []))  # the class starts cost no point
    for number, p in tree["passives"].items():
        passives[str(p.get("hash", number))] = {
            "id": p["id"], "name": p["name"], "notable": p["is_notable"] or p["is_keystone"],
            "free": p["is_free"] or p["is_ascendancy_starting_node"] or int(p.get("hash", number)) in starts}
    known = {gem_key(k): {"name": g["base_item"]["display_name"], "support": g["gem_type"] == "support",
                          "tags": g.get("tags") or []}
             for k, g in gems.items() if g.get("base_item")}
    items = {}
    for b in bases.values():
        if b["item_class"] in FILTER_CLASS and b["release_state"] == "released":
            needs, values = b.get("requirements") or {}, b["properties"] or {}
            items[b["name"]] = {"class": b["item_class"], "level": b["drop_level"],
                                "defences": [k for k in DEFENCES if k in values],
                                "values": {k: values[k]["max"] for k in DEFENCES if k in values},
                                "req": {k[:3]: needs[k] for k in ("strength", "dexterity", "intelligence") if k in needs}}
    return {"passives": passives, "gems": known, "bases": items}
