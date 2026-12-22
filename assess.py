"""Finds out what a build is, with evidence, and works out goals, weights and questions from that. Any class, any build.

Everything read from a plan or character is a reading, not a fact: each field carries a confidence (high, medium, low, none, or
told when the user answered), and evidence in plain sentences. Judgement calls are the numbers in capitals, and say so.
Gem tags, Spirit costs and base items come from the game data when it has them, else from the installed Path of Building 2.
"""
import copy
import re
from collections import Counter
from functools import lru_cache

import core
import item_check

# Codes as the game and Path of Building write them. From Path of Building 2, TreeData/1_0/tree.lua.
ASCENDANCY = {
    "Witch1": "Infernalist", "Witch2": "Blood Mage", "Witch3": "Lich", "Witch3b": "Abyssal Lich", "Ranger1": "Deadeye",
    "Ranger3": "Pathfinder", "Duelist1": "Master at Arms", "Duelist2": "Knight", "Shadow1": "Assassin", "Shadow2": "Infiltrator",
    "Warrior1": "Titan", "Warrior2": "Warbringer", "Warrior3": "Smith of Kitava", "Sorceress1": "Stormweaver",
    "Sorceress2": "Chronomancer", "Sorceress3": "Disciple of Varashta", "Huntress1": "Amazon", "Huntress2": "Spirit Walker",
    "Huntress3": "Ritualist", "Mercenary1": "Tactician", "Mercenary2": "Witchhunter", "Mercenary3": "Gemling Legionnaire",
    "Monk1": "Martial Artist", "Monk2": "Invoker", "Monk3": "Acolyte of Chayula", "Druid1": "Oracle", "Druid2": "Shaman",
}
CLASSES = sorted({re.sub(r"\d.*", "", code) for code in ASCENDANCY})
# The first passives name the classes that start there.
START = {"witch_sorceress": ["Witch", "Sorceress"], "ranger_huntress": ["Ranger", "Huntress"]}
STAGES = ["campaign", "early maps", "endgame"]
MAPS, ENDGAME = 65, 80  # the level each stage starts at. Judgement calls
STYLES = ["spell", "attack", "minion", "totem", "trap"]
ELEMENTS = ["physical", "fire", "cold", "lightning", "chaos"]
DEFENCE_OPTIONS = ["life", "energy shield", "armour", "evasion", "hybrid", "mana"]
HELPERS = {"buff", "curse", "mark", "travel", "warcry", "herald", "aura", "banner", "meta", "link", "persistent"}
WEAPON_STYLE = {"Staff": "spell", "Wand": "spell", "Sceptre": "minion", **dict.fromkeys((
    "Warstaff", "Bow", "Crossbow", "Spear", "Dagger", "Talisman", "One Hand Mace", "Two Hand Mace", "One Hand Sword",
    "Two Hand Sword"), "attack")}
ARMOUR_SLOTS = {"BodyArmour1": 3, "Offhand1": 2, "Helm1": 1, "Gloves1": 1, "Boots1": 1}  # rough share of a set's defences
LAYER = {"energy_shield": "energy shield", "armour": "armour", "evasion": "evasion"}
STAT = {"energy_shield": "EnergyShield", "armour": "Armour", "evasion": "Evasion"}
GEM_LEVELS = [0, 3, 6, 10, 14, 18, 22, 26, 31, 36, 41, 46, 52, 58, 64, 66, 72, 78, 84, 90]  # character level each gem level needs
KNOWN = ("high", "medium", "told")
UNSURE, KEEP = "Not sure", "Yes, keep it"
JUDGEMENT = "A judgement call, not game data: "


# ---------------------------------------------------------------- what the installed Path of Building knows

def blocks(path, start):
    """The entries of one of Path of Building's data files, by key."""
    parts = re.split(start, path.read_text(encoding="utf-8"), flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def read_skill(text):
    """Spirit per gem level, per socketed curse, and the percentage a support adds to it."""
    number = re.search(r'"blasphemy_base_spirit_reservation_per_socketed_curse", (\d+)', text)
    extra = re.search(r"reservationMultiplier = (-?\d+)", text)
    return {"spirit": [int(x) for x in re.findall(r"spiritReservationFlat = (\d+)", text)][:20],
            "per_curse": int(number[1]) if number else 0, "reserve": int(extra[1]) if extra else 0}


def read_gem(text, skills):
    ids = re.findall(r'(?:grantedEffectId|additionalGrantedEffectId\d) = "([^"]+)"', text)
    parts = [skills[i] for i in ids if i in skills]
    return {"tags": re.findall(r"^\t\t\t(\w+) = true", text, re.M),
            "req": {k.lower(): int(v) for k, v in re.findall(r"req(Str|Dex|Int) = (\d+)", text)},
            **{key: next((p[key] for p in parts if p[key]), None) for key in ("spirit", "per_curse", "reserve")}}


def read_base(text):
    values = re.search(r"\tarmour = \{([^}]*)\}", text)
    needs = re.search(r"\treq = \{([^}]*)\}", text)
    values = dict(re.findall(r"(\w+) = (\d+)", values[1])) if values else {}
    return {"values": {k: int(values[STAT[k]]) for k in STAT if STAT[k] in values},
            "req": {k: int(v) for k, v in re.findall(r"(str|dex|int) = (\d+)", needs[1])} if needs else {}}


@lru_cache(maxsize=1)
def installed():
    """Gem, base, passive and monster numbers from the installed Path of Building 2. Parts it cannot read stay empty."""
    out = {"gems": {}, "bases": {}, "accuracy": [], "damage": [], "passives": {}}
    data = item_check.INSTALL / "Data"
    try:
        skills = {}
        for path in (data / "Skills").glob("*_*.lua"):
            skills.update({k: read_skill(v) for k, v in blocks(path, r'^skills\["([^"]+)"\] = ').items()})
        for text in blocks(data / "Gems.lua", r'^\t\["([^"]+)"\] = ').values():
            name, entry = re.search(r'\tname = "([^"]+)"', text), read_gem(text, skills)
            # Some gems are listed twice, once as granted by an item. Prefer the one with a Spirit cost.
            if name and (name[1] not in out["gems"] or entry["spirit"] and not out["gems"][name[1]]["spirit"]):
                out["gems"][name[1]] = entry
        for path in (data / "Bases").glob("*.lua"):
            for text in blocks(path, r'^itemBases\["([^"]+)"\] = ').values():
                name = re.search(r'\tname = "([^"]+)"', text)
                if name:
                    out["bases"].setdefault(name[1], read_base(text))
        misc = (data / "Misc.lua").read_text(encoding="utf-8")
        for key, table in (("accuracy", "monsterAccuracyTable"), ("damage", "monsterDamageTable")):
            found = re.search(table + r" = \{([^}]*)\}", misc)
            out[key] = [float(x) for x in re.findall(r"[\d.]+", found[1])] if found else []
        trees = [p for p in (item_check.INSTALL / "TreeData").glob("*_*/tree.lua") if re.fullmatch(r"\d+_\d+", p.parent.name)]
        newest = max(trees, key=lambda p: tuple(map(int, p.parent.name.split("_"))), default=None)
        for number, text in (blocks(newest, r"^\t\t\[(\d+)\]=") if newest else {}).items():
            stats = re.search(r"\n\t\t\tstats=\{(.*?)\n\t\t\t\}", text, re.S)
            out["passives"][number] = re.findall(r'\]="([^"]*)"', stats[1]) if stats else []
    except (OSError, ValueError):
        pass
    return out


def gem_info(name, data):
    """What is known about a gem. Game data wins, and Path of Building fills what it lacks."""
    own = next((dict(g, key=k) for k, g in (data or {}).get("gems", {}).items() if g["name"] == name), {})
    info = {**installed()["gems"].get(name, {}), **{k: v for k, v in own.items() if v is not None}}
    info["tags"] = set(info.get("tags") or ())
    return info


def base_info(name, data):
    return {**installed()["bases"].get(name, {}), **((data or {}).get("bases", {}).get(name) or {})}


# ---------------------------------------------------------------- what the build is

def title_names(title, skill):
    """Does the plan's name mention this skill, in full or as initials such as ED for Essence Drain?"""
    initials = "".join(re.findall(r"\b[A-Z]", skill))
    return skill.lower() in title.lower() or len(initials) > 1 and bool(re.search(rf"\b{initials}\b", title))


def stage_of(level):
    return STAGES[(level >= MAPS) + (level >= ENDGAME)]


def far_apart(planned, actual):
    """Endgame plans are used from the first maps on, so only campaign against maps is worth a warning."""
    return bool(planned and actual) and (planned == "campaign") != (actual == "campaign")


def title_stage(title):
    """The stage a plan's own name claims, and the level if it gives one."""
    level = re.search(r"\b(?:level|lvl)s?\s*(\d+)(?:\s*-\s*(\d+))?", title, re.I)
    if level:
        number = min(100, int(level[2] or level[1]))
        return stage_of(number), number
    for stage, pattern in (("early maps", r"early (end\s?game|maps?)"), ("endgame", r"end\s?game|late game|pinnacle|\buber"),
                           ("early maps", r"\bmaps?\b|\bmapping\b"), ("campaign", r"\bacts?\b|\bcampaign\b|\blevell?ing\b")):
        if re.search(pattern, title, re.I):
            return stage, None
    return None, None


def likely_classes(build):
    return next((names for start, names in START.items() if any(p.startswith(start + "_notable") for p in build["passives"])), [])


def find_class(build):
    """(class, ascendancy, confidence, why) from one plan or character."""
    if build.get("class"):
        return build["class"], build.get("ascendancy"), "high", f"it is saved as {build.get('ascendancy') or build['class']}."
    codes = Counter(m[1] for m in (re.match(r"Ascendancy([A-Za-z]+\d+)", p) for p in build["passives"]) if m)
    named = build.get("ascendancy") in ASCENDANCY
    code = build["ascendancy"] if named else codes.most_common(1)[0][0] if codes else None
    if code:
        cls = re.sub(r"\d.*", "", code)
        name = ASCENDANCY.get(code)
        return cls, name, "high", f"it {'is marked' if named else 'takes passives'} for {name or cls}."
    title = build["name"] or ""
    for code, name in ASCENDANCY.items():
        if re.search(rf"\b{name}\b", title, re.I):
            return re.sub(r"\d.*", "", code), name, "medium", f"its name says {name}, with no ascendancy passives to confirm it."
    for cls in CLASSES:
        if re.search(rf"\b{cls}\b", title, re.I):
            return cls, None, "medium", f"its name says {cls}."
    names = likely_classes(build)
    return None, None, "none", f"its first passives are where {' and '.join(names)} start, so it is likely one of those." if names \
        else "nothing in it names a class."


def skill_style(tags):
    """How a skill deals damage. Totems, traps and minions come before the spell or attack they use."""
    return next((s for s in ("totem", "trap", "minion", "attack", "spell") if s in tags), None)


def is_helper(tags, style):
    """Buffs, curses and movement support the main skill. Persistent minions are the exception: they are the damage."""
    if tags & {"travel", "mark"} or style != "minion":
        return bool(tags & HELPERS)
    return "buff" in tags


def read_skills(plan, mine, data):
    """The build's skills, the likeliest main skill first."""
    build = plan if plan and plan["skills"] else mine
    if not build:
        return []
    title, rows = (plan or {}).get("name") or "", []
    mods = " ".join(m for gear in build["gear"].values() for m in gear["mods"]).lower()
    skills = list(build["skills"])
    for skill in build["skills"]:  # a trigger gem holds the skill it casts, next to its supports
        if "meta" in gem_info(skill["name"], data)["tags"]:
            inside = [s for s in skill["supports"] if gem_info(s, data)["tags"] and "support" not in gem_info(s, data)["tags"]]
            skills += [{"name": s, "supports": [x for x in skill["supports"] if x not in inside]} for s in inside]
    for skill in skills:
        info = gem_info(skill["name"], data)
        if "PlayerDefault" in info.get("key", "") or info.get("support"):
            continue
        style = skill_style(info["tags"])
        types = [e for e in ELEMENTS if e in info["tags"]] or (["physical"] if style == "attack" else [])
        signs = len(skill["supports"]) + any(f"all {e} " in mods for e in types)  # "+1 to Level of all Cold Spell Skills"
        # What is selected in Path of Building only breaks a tie: an import selects something by itself.
        signs += 0.5 * bool(mine and mine.get("main_skill") == skill["name"])
        helper = is_helper(info["tags"], style) or style == "spell" and not types  # a spell with no element only helps
        rows.append({"name": skill["name"], "style": style, "types": types, "signs": signs,
                     "named": title_names(title, skill["name"]), "helper": helper})
    return sorted(rows, key=lambda r: (r["helper"], not r["named"], -r["signs"]))


def word_votes(build, data):
    """Style signs without gem tags: the weapon, the modifiers on gear and the names of the passives."""
    names = {p["id"]: p["name"] for p in (data or {}).get("passives", {}).values()}
    lines = [m for gear in build["gear"].values() for m in gear["mods"]] + [names.get(p, "") for p in build["passives"]]
    votes = Counter()
    for line in lines:
        votes[next((style for style, pattern in (
            ("minion", r"\bminion"), ("totem", r"\btotem"), ("trap", r"\btraps?\b"), ("spell", r"\bspell|\bcast speed"),
            ("attack", r"\battack|\bmelee|\bprojectile")) if re.search(pattern, line, re.I)), None)] += 1
    weapon = build["gear"].get("Weapon1")
    votes[WEAPON_STYLE.get(base_info(weapon["base"], data).get("class")) if weapon else None] += 3
    votes.pop(None, None)
    return votes


def has_passive(name, builds, data):
    ids = {p["id"] for p in (data or {}).get("passives", {}).values() if p["name"] == name}
    return any(ids & set(b["passives"]) for b in builds)


def read_defence(plan, mine, data, say):
    """(defence, layers, confidence)."""
    builds = [b for b in (plan, mine) if b]
    if has_passive("Chaos Inoculation", builds, data):
        say("It takes Chaos Inoculation, so life is 1 and energy shield is the whole pool.")
        return "energy shield", ["energy shield"], "high"
    mana = ["mana"] if has_passive("Mind Over Matter", builds, data) else []
    if mana:
        say("It takes Mind Over Matter, so mana absorbs damage too.")
    for build in builds:
        share, pieces = Counter(), 0
        for slot, size in ARMOUR_SLOTS.items():
            kinds = base_info(build["gear"][slot]["base"], data).get("defences") if slot in build["gear"] else None
            pieces += bool(kinds)
            for kind in kinds or []:
                share[LAYER[kind]] += size / len(kinds)
        if not pieces:
            continue
        rolls = sum(flat(g, LIFE) > 0 for g in build["gear"].values())
        total, (top, size) = sum(share.values()), share.most_common(1)[0]
        layers = mana + [k for k, v in share.most_common() if v > total / 3] + ["life"] * bool(rolls)
        part = size / total
        say(f"{'The plan' if build is plan else 'Your gear'} has {pieces} armour pieces, {part:.0%} {top} by base, and "
            f"{rolls} items with life on them.")
        sure = "high" if part >= 0.75 and pieces >= 3 else "medium" if part >= 0.6 and pieces > 1 or pieces >= 3 else "low"
        if mana:
            return "mana", layers, "medium"
        mixed = part < 0.6 or top == "energy shield" and rolls >= 2
        return "hybrid" if mixed else top, layers, sure
    stats = mine["stats"] if mine else {}
    if mana or "Life" in stats:
        pool = ["energy shield" if stats.get("EnergyShield", 0) > stats["Life"] else "life"] if "Life" in stats else []
        say("No armour bases are known, so the defence goes by totals and keystones alone.")
        return (mana + pool)[0], mana + pool, "medium" if mana else "low"
    return None, [], "none"


def identify(plan, mine, data):
    """What the build is. Either of plan and mine can be None."""
    evidence, sure = [], {}
    say = evidence.append
    builds = [b for b in (plan, mine) if b]
    out = {"has_plan": bool(plan), "has_character": bool(mine), "answered": []}

    found = [(who, *find_class(b)) for who, b in (("Your character", mine), ("The plan", plan)) if b]
    who, out["class"], out["ascendancy"], sure["class"], why = next((f for f in found if f[1]), found[0] if found else (
        "", None, None, "none", ""))
    sure["ascendancy"] = sure["class"] if out["ascendancy"] else "none"
    say(f"{who}: {why}" if found else "There is no plan or character yet.")
    out["likely_classes"] = next((x for x in map(likely_classes, builds) if x), [])
    out["plan_class"] = next((f[1] for f in found if f[0] == "The plan"), None)
    if out["plan_class"] and out["plan_class"] != out["class"]:
        say(f"The plan is for a {out['plan_class']}, but your character is a {out['class']}.")

    stage, level = title_stage((plan or {}).get("name") or "")
    if plan and plan.get("level"):  # a Path of Building save followed as a plan
        stage, level = stage_of(plan["level"]), plan["level"]
    out["plan_stage"], out["level"] = stage, (mine or {}).get("level") or level
    if mine and mine.get("level"):
        out["stage"], sure["stage"] = stage_of(mine["level"]), "high"
        say(f"Your character is level {mine['level']}, which counts as {out['stage']}.")
        if far_apart(stage, out["stage"]):
            say(f"The plan says it is for {stage}, so its gear and gems may not fit your level.")
    else:
        out["stage"], sure["stage"] = stage, "medium" if stage else "none"
        if stage:
            say(f"The plan's name or level points to {stage}.")

    usable = [s for s in read_skills(plan, mine, data) if not s["helper"]]
    out["candidates"] = [{k: s[k] for k in ("name", "style", "types")} for s in usable[:6]]
    out["main_skill"], sure["main_skill"] = None, "none"
    if usable:
        first, second = usable[0], usable[1] if len(usable) > 1 else {"named": False, "signs": -9}
        ahead = first["signs"] - second["signs"]
        out["main_skill"] = first["name"]
        if not first["style"]:
            sure["main_skill"] = "low"
        elif first["named"]:
            sure["main_skill"] = "high" if not second["named"] else "medium" if ahead >= 1 else "low"
        else:
            sure["main_skill"] = "medium" if ahead >= 2 else "low"
        if first["named"]:
            say(f"The plan's name mentions {first['name']}" + (f" and {second['name']}." if second["named"] else "."))
        elif sure["main_skill"] == "low":
            say(f"The main skill is unclear: it could be {' or '.join(s['name'] for s in usable[:6])}.")
        else:
            say(f"{first['name']} stands out from the other damage skills, mostly by its support gems.")

    votes, types = Counter(), Counter()
    for n, skill in enumerate(usable):
        weight = (2 if n == 0 else 1) * (1 + skill["signs"])
        votes[skill["style"]] += weight
        for element in skill["types"]:
            types[element] += weight / len(skill["types"])
    votes.pop(None, None)
    tagged = bool(votes)
    if not tagged and builds:
        votes = word_votes(plan or mine, data)
    out["style"], size = votes.most_common(1)[0] if votes else (None, 0)
    part = size / max(1, sum(votes.values()))
    sure["style"] = "none" if not votes else "low" if not tagged or part < 0.5 else "high" if part >= 0.7 else "medium"
    if tagged:
        say(f"Going by gem tags, {part:.0%} of its damage skills are {out['style']}, with the main skill counted double.")
    elif votes:
        say(f"Gem tags are not available, so {out['style']} is a guess from the weapon, gear and passives.")
    out["damage_types"] = [k for k, v in types.most_common() if v >= max(types.values()) / 4]
    sure["damage_types"] = "none" if not types else "high" if sure["main_skill"] == "high" and usable[0]["types"] else "medium"
    if types:
        say(f"Its damage skills are tagged {', '.join(out['damage_types'])}. Extra damage types from gear are not counted.")

    out["defence"], out["layers"], sure["defence"] = read_defence(plan, mine, data, say)
    out["no_chaos"] = has_passive("Chaos Inoculation", builds, data)

    stats, selected = mine["stats"] if mine else {}, (mine or {}).get("main_skill") or "The selected skill"
    out["resource"], sure["resource"] = None, "none"
    if has_passive("Blood Magic", builds, data):
        out["resource"], sure["resource"] = "life", "high"
        say("It takes Blood Magic, so skills cost life and there is no mana to plan for.")
    elif stats.get("LifeCost", 0) > 0 and not stats.get("ManaCost"):
        out["resource"], sure["resource"] = "life", "medium"
        say(f"{selected} costs life and no mana in Path of Building.")
    elif out["style"] == "minion":
        out["resource"], sure["resource"] = "Spirit", "medium" if sure["style"] in KNOWN else "low"
        say("Minions are limited by Spirit more than by mana.")
    elif stats.get("ManaCost", 0) > 0:
        out["resource"], sure["resource"] = "mana", "high"
        say(f"{selected} costs {stats['ManaCost']:.0f} mana in Path of Building.")
    elif out["style"]:
        out["resource"], sure["resource"] = "mana", "low"
        say("Nothing shows what its skills cost, so this assumes mana, as for most skills.")
    out["uses_mana"], sure["uses_mana"] = out["resource"] == "mana", sure["resource"]
    return {**out, "confidence": sure, "evidence": evidence}


# ---------------------------------------------------------------- goals

LIFE, MANA, CHAOS = r"\+(\d+) to maximum Life", r"\+(\d+) to maximum Mana", r"\+(\d+)% to Chaos Resistance"


def goal(value, why, source):
    """source is plan, character, rule of thumb, game rule or unknown. No value means there is nothing honest to suggest."""
    return {"value": round(value) if value else None, "why": why, "source": source}


def gem_level(level):
    """The highest gem level a character level allows. Attributes can hold it lower."""
    return sum(level >= need for need in GEM_LEVELS) if level else len(GEM_LEVELS)


def flat(item, pattern):
    return sum(float(m[1]) for m in (re.match(pattern, core.rolled(mod, 0)) for mod in item["mods"]) if m)


def spirit_need(build, level, data):
    """What the build's skills reserve, as (name, Spirit) pairs, the skills with no known cost, and whether it runs minions."""
    parts, unknown, minions = [], [], False
    for skill in build["skills"]:
        info, others = gem_info(skill["name"], data), [gem_info(s, data) for s in skill["supports"]]
        levels = info.get("spirit") or []
        need = levels[min(gem_level(level), len(levels)) - 1] if levels else 0
        curses = sum("curse" in o["tags"] and "support" not in o["tags"] for o in others)
        need += (info.get("per_curse") or 0) * curses
        if not need:
            if "persistent" in info["tags"]:
                unknown.append(skill["name"])
            continue
        need += sum((o.get("spirit") or [0])[0] for o in others if "support" in o["tags"])
        for other in others:
            need *= 1 + (other.get("reserve") or 0) / 100
        minions = minions or skill_style(info["tags"]) == "minion" and "buff" not in info["tags"]
        parts.append((skill["name"] + (f" with {curses} curses" if info.get("per_curse") and curses > 1 else ""), round(need)))
    return parts, unknown, minions


def spirit_goal(identity, plan, mine, data):
    stats = mine["stats"] if mine else {}
    used = stats.get("Spirit", 0) - stats.get("SpiritUnreserved", stats.get("Spirit", 0))
    if plan and any(gem_info(s["name"], data)["tags"] for s in plan["skills"]):
        parts, unknown, minions = spirit_need(plan, identity["level"], data)
        why = "The plan's skills reserve: " + ", ".join(f"{name} {n}" for name, n in parts) + "." if parts else \
            "None of the plan's skills has a Spirit cost this can read."
        if any(name.endswith("curses") for name, _ in parts):
            why += " If the plan means one curse or the other, it needs less."
        if minions:
            why += " You need at least this: it counts one of each minion, because plans do not say how many to run."
        if unknown:
            why += f" No cost is known for {', '.join(unknown)}."
        numbers = {p["id"]: n for n, p in (data or {}).get("passives", {}).items()}
        texts = [t for p in plan["passives"] for t in installed()["passives"].get(numbers.get(p), [])]
        changes = [t for t in texts if re.search(r"reservation|no spirit", t, re.I)]
        if changes:
            why += f" Not counted, and it can change this: {'; '.join(changes[:3])}."
        return goal(sum(n for _, n in parts), why, "plan")
    if used > 0:
        return goal(used, "Your active skills reserve this much now.", "character")
    return goal(None, "Nothing here shows what your skills reserve.", "unknown")


def wished_gear(plan, mine):
    """The plan's items where it names modifiers, and what is worn everywhere else."""
    wished = {slot: item for slot, item in plan["gear"].items() if item["mods"] and not item["unique"]} if plan else {}
    return {**(mine["gear"] if mine else {}), **wished} if wished else {}


def set_defence(gear, kind, data):
    """Armour, evasion or energy shield on a set of gear, before passives."""
    total, words = 0, LAYER[kind].title()
    for item in gear.values():
        base = base_info(item["base"], data)
        amount = (base.get("values") or {}).get(kind, 0) + flat(item, rf"\+(\d+) to (?:maximum )?{words}")
        more = flat(item, rf"(\d+)% increased (?:maximum |[\w ]+ and )?{words}") if base.get("defences") else 0
        total += amount * (1 + more / 100)
    return total


def pool_goal(plan, mine, stat, name, pattern, start=None):
    """Life or mana: what you have now, with the plan's items swapped in. Or a minimum when there is only a plan."""
    wanted = sum(flat(i, pattern) for i in wished_gear(plan, mine).values())
    if not wanted:
        return None
    if not mine or stat not in mine["stats"]:
        return goal(start + wanted, f"The plan's items add {wanted:.0f} {name} to the {start} a character has at that level. Passives, "
                    "attributes and quests come on top, so this is a minimum.", "plan") if start else None
    now, worn = mine["stats"][stat], sum(flat(i, pattern) for i in mine["gear"].values())
    value = now + (wanted - worn) * (1 + mine["stats"].get(f"Spec:{stat}Inc", 0) / 100)
    if value <= now:
        return goal(now, f"You already have as much {name} as the plan's items would give. Keep it.", "plan")
    return goal(value, f"You have {now:.0f}. The plan's items give {wanted:.0f} {name} where yours give {worn:.0f}.", "plan")


def defence_goal(plan, mine, kind, data):
    """Armour, evasion or energy shield from the plan's items, scaled by what passives do for yours."""
    wanted, name = set_defence(wished_gear(plan, mine), kind, data), LAYER[kind]
    if not wanted:
        return None
    now, worn = (mine["stats"].get(STAT[kind], 0), set_defence(mine["gear"], kind, data)) if mine else (0, 0)
    if not mine and sum(slot in plan["gear"] for slot in ARMOUR_SLOTS) < 4:
        return None  # too few pieces to add up to a total
    if not worn:
        return goal(max(now, wanted), f"The plan's items carry this much {name}. Passives come on top, so it is a minimum.", "plan")
    if wanted <= worn:
        return goal(now, f"You already have as much {name} as the plan's items would give. Keep it.", "plan")
    return goal(wanted * max(1, now / worn), f"You have {now:.0f}. The plan's items carry {wanted:.0f} {name} where yours carry "
                f"{worn:.0f}, before passives.", "plan")


# Life and energy shield for each character level, when no plan says better.
POOL = {"life": {"life": 30}, "energy shield": {"es": 30}, "both": {"life": 20, "es": 10}}


def rule_goal(identity, key, level):
    """A rule of thumb for a defence. Always labelled as a judgement call."""
    if level and level < MAPS:
        return goal(None, "There is no honest rule of thumb before maps. Keep your gear close to your level.", "unknown")
    known = [x for x in ("energy shield", "life") if x in identity["layers"]]
    each = POOL["both" if len(known) == 2 else known[0] if known else "life"].get(key)
    if key in ("life", "es"):
        if not level or not identity["defence"] or not each:
            return goal(None, "Depends on your level and how you defend, which are not both known.", "unknown")
        return goal(each * level, f"{JUDGEMENT}{each} for each of {level} levels.", "rule of thumb")
    table = installed()["accuracy" if key == "evasion" else "damage"]
    if not level or len(table) < level:
        return goal(None, "Needs your level and the installed Path of Building 2 to work out.", "unknown")
    number = table[level - 1]
    if key == "evasion":  # Path of Building: a monster misses 0.95 * evasion / (evasion + 4 * accuracy) of its attacks
        return goal(number * 2 / 0.45, f"{JUDGEMENT}enough to evade half the attacks of a level {level} monster.", "rule of thumb")
    return goal(number * 10, f"{JUDGEMENT}enough to halve a typical hit from a level {level} monster. Big hits get through "  # and
                "more.", "rule of thumb")  # armour stops armour / (armour + 10 * damage)


def chaos_goal(identity, plan, mine):
    if identity["no_chaos"]:
        return goal(None, "Chaos Inoculation makes you immune to chaos damage.", "game rule")
    wanted = sum(flat(i, CHAOS) for i in wished_gear(plan, mine).values())
    if wanted:
        now, worn = (mine["stats"].get("ChaosResist", 0), sum(flat(i, CHAOS) for i in mine["gear"].values())) if mine else (0, 0)
        return goal(min(75, max(now, now + wanted - worn)), "The chaos resistance you would have with the plan's items." if mine else
                    "The chaos resistance on the plan's items. Quests and passives come on top.", "plan")
    if identity["stage"] in STAGES[1:]:
        return goal(30, JUDGEMENT + "some chaos resistance helps in maps. No plan here lists any.", "rule of thumb")
    return goal(None, "Nothing here asks for it before maps.", "unknown")


def goals(identity, plan=None, mine=None, data=None):
    """Suggested goals by stat, each {value, why, source}. Stats the build does not care about are left out."""
    out = {kind: goal(75, "75% is the normal cap, for every build.", "game rule") for kind in ("fire", "cold", "lightning")}
    level = int(identity["level"] or {"early maps": MAPS, "endgame": 90}.get(identity["stage"], 0))
    out["spirit"] = spirit_goal(identity, plan, mine, data)
    out["chaos"] = chaos_goal(identity, plan, mine)
    if not identity["no_chaos"]:
        # Every character starts from 16 life and gains 12 a level.
        out["life"] = pool_goal(plan, mine, "Life", "life", LIFE, 16 + 12 * level if level else None) or rule_goal(
            identity, "life", level)
    for key, kind in (("es", "energy_shield"), ("armour", "armour"), ("evasion", "evasion")):
        if LAYER[kind] in identity["layers"]:
            out[key] = defence_goal(plan, mine, kind, data)
            if not out[key] and (key == "es" or identity["layers"][0] == kind):
                out[key] = rule_goal(identity, key, level)
    if identity["uses_mana"]:
        out["regen"], out["mana"] = mana_goals(identity, plan, mine)
    out.update(attribute_goals(identity, plan, mine, data))
    out.update(saved_goals(plan, out))
    return {k: v for k, v in out.items() if v}


def saved_goals(plan, wanted):
    """A plan that is a Path of Building save brings its own totals, which beat any estimate."""
    stats, out = plan["stats"] if plan else {}, {}
    reserved = stats.get("Spirit", 0) - stats.get("SpiritUnreserved", 0)
    for key, value in {"life": stats.get("Life"), "es": stats.get("EnergyShield"), "armour": stats.get("Armour"),
                       "evasion": stats.get("Evasion"), "mana": stats.get("Mana"), "spirit": reserved,
                       "chaos": min(75, stats.get("ChaosResist", 0)), "str": stats.get("ReqStr"), "dex": stats.get("ReqDex"),
                       "int": stats.get("ReqInt")}.items():
        if (key in wanted or key in ("str", "dex", "int")) and value and value > 0:
            out[key] = goal(value, f"Path of Building's own number in the plan, saved at level {plan['level']}.", "plan")
    return out


def mana_goals(identity, plan, mine):
    """(regeneration, mana). Only a character shows what a skill costs, and only for the skill selected in Path of Building."""
    stats, selected, main = mine["stats"] if mine else {}, (mine or {}).get("main_skill"), identity["main_skill"]
    cost = stats.get("ManaPerSecondCost")
    mana, short = pool_goal(plan, mine, "Mana", "mana", MANA), 0
    if not cost:
        regen = goal(None, "Needs a character from Path of Building, to see what your main skill costs.", "unknown")
    elif identity["confidence"]["main_skill"] not in KNOWN:
        regen = goal(None, "Say which skill is your main one first.", "unknown")
    elif selected and selected != main:
        regen = goal(None, f"Path of Building has {selected} selected, but the main skill looks like {main}. Select {main} there and "
                     "save to see what it costs.", "unknown")
    else:
        regen = goal(cost, f"What {selected or 'your selected skill'} costs per second if you never stop. Flasks and pauses cover "
                     "part of it, so less can be enough.", "character")
        short = cost - stats.get("ManaRegenRecovery", 0)
    if not mana:
        mana = goal(short * 10, JUDGEMENT + "ten seconds of your main skill on top of your regeneration.", "rule of thumb") \
            if short > 0 else goal(None, "Nothing here shows you need more.", "unknown")
    return regen, mana


def attribute_goals(identity, plan, mine, data):
    """The most Strength, Dexterity and Intelligence the plan's bases and gems ask for, or your own gear without a plan."""
    out, level = {}, identity["level"]
    for key, name in (("str", "Strength"), ("dex", "Dexterity"), ("int", "Intelligence")):
        if not plan:
            needs = mine["stats"].get(f"Req{key.title()}") if mine else None
            if needs:
                out[key] = goal(needs, f"The most {name} your gear and gems ask for.", "character")
            continue
        asks = [((base_info(i["base"], data).get("req") or {}).get(key, 0), i["name"]) for i in plan["gear"].values()]
        for skill in identity["candidates"] if level else []:  # buffs and movement skills can stay at a low level
            share = (gem_info(skill["name"], data).get("req") or {}).get(key, 0)
            if share:  # Path of Building's formula, at the highest gem level your own level allows
                number = gem_level(level)
                needs = round((5 + (GEM_LEVELS[number - 1] - 3) * 1.7) * (share / 100) ** 0.9) + 4
                asks.append((needs if needs >= 8 else 0, f"{skill['name']} at gem level {number}"))
        most, what = max(asks, default=(0, ""))
        if most:
            out[key] = goal(most, f"{what} needs it, the most {name} of the plan's gear and damage skills.", "plan")
    return out


# ---------------------------------------------------------------- weights

# What a style changes. Judgement calls, like the weights in core.py and item_check.py they start from.
AREAS = {
    "attack": {"gear": 32, "mana": 3},  # an attack's damage starts from the weapon
    "minion": {"gems": 30, "gear": 22, "mana": 3, "spirit": 10},
    None: {"gear": 30, "mana": 5},
}
ITEM = {
    "trap": {"casting": 8},
    "attack": {"damage": 30, "casting": 5},
    "minion": {"damage": 10, "casting": 3, "spirit": 15},  # Path of Building's damage figure here is yours, not your minions'
    None: {"casting": 8},
}


def weights(identity):
    """{"areas": like core.WEIGHT, "item": item_check.WEIGHT plus armour, evasion and spirit, "notes": what changed and why}."""
    style, layers = identity["style"], identity["layers"]
    areas = {**core.WEIGHT, **AREAS.get(style, {})}
    item = {**item_check.WEIGHT, "armour": 0, "evasion": 0, "spirit": 5, **ITEM.get(style, {})}
    notes = ["Weights are judgement calls, not game data."]
    if identity["resource"] == "life":
        areas["mana"] = item["casting"] = 0
        notes.append("Skills cost life, so mana counts for nothing.")
    if identity["no_chaos"]:
        item["chaos"] = 0
        notes.append("Immune to chaos damage, so chaos resistance counts for nothing.")
    for kind in ("armour", "evasion"):
        if kind in layers:
            item[kind] = 10 if layers[0] == kind else 5
            notes.append(f"The build uses {kind}, so it counts on items.")
    if style == "minion":
        notes.append("Path of Building's damage figure leaves minions out, so it counts less.")
    if identity["confidence"]["style"] not in KNOWN:
        notes.append("How the build deals damage is not certain, so these may be off.")
    scale = 100 / sum(areas.values())
    areas = {k: round(v * scale) for k, v in areas.items()}
    areas["gear"] += 100 - sum(areas.values())  # what rounding left over
    return {"areas": areas, "item": item, "notes": notes}


# ---------------------------------------------------------------- questions

def questions(identity):
    """What is still worth asking, most useful first. Nothing that was found out or answered."""
    sure, out = identity["confidence"], []

    def ask(key, question, options, why):
        if key not in identity["answered"]:
            out.append({"id": key, "question": question, "options": options, "why": why})

    change = [KEEP, "No, I will pick another"]
    if not identity["has_plan"]:
        ask("plan", "Do you have a build to follow?", ["I will import one", "No plan yet"],
            "Without one, most goals are rules of thumb.")
    if identity["plan_class"] and identity["plan_class"] != identity["class"]:
        ask("plan_class", f"This plan is for a {identity['plan_class']} and you play a {identity['class']}. Keep it?", change,
            "Its ascendancy does not exist for your class.")
    if far_apart(identity["plan_stage"], identity["stage"]):
        ask("plan_stage", f"This plan is for {identity['plan_stage']} and you are in {identity['stage']}. Keep it?", change,
            "Scores and goals only mean something against a plan for your level.")
    if sure["stage"] not in KNOWN:
        ask("stage", "How far are you?", STAGES + [UNSURE], "Goals depend on it.")
    if sure["class"] not in KNOWN:
        likely = identity["likely_classes"]
        ask("class", "Which class is it?", likely + [c for c in CLASSES if c not in likely] + [UNSURE],
            "Nothing here says it for certain.")
    if sure["main_skill"] == "low" and len(identity["candidates"]) > 1:
        ask("main_skill", "Which skill does most of your damage?", [c["name"] for c in identity["candidates"]] + [UNSURE],
            "Several skills look equally important.")
    if sure["style"] not in KNOWN:
        ask("style", "How do you deal damage?", STYLES + [UNSURE], "It decides how much weapons, mana and Spirit count.")
    if sure["defence"] not in KNOWN:
        ask("defence", "What keeps you alive?", DEFENCE_OPTIONS + [UNSURE], "It decides which defences count on gear.")
    return out


def apply_answers(identity, answers):
    """A copy of the identity with the user's answers in it. Answers are {question id: one of its options}."""
    out, asked = copy.deepcopy(identity), {q["id"]: q for q in questions(identity)}
    for key, answer in answers.items():
        if key not in asked or answer not in asked[key]["options"]:
            raise core.BuildError("That answer does not match the question. Load the questions again.")
        out["answered"].append(key)
        if answer == UNSURE or key.startswith("plan"):
            continue
        out[key], out["confidence"][key] = answer, "told"
        out["evidence"].append(f"You said: {asked[key]['question']} {answer[0].upper()}{answer[1:]}.")
        if key == "main_skill":
            chosen = next(c for c in out["candidates"] if c["name"] == answer)
            out["damage_types"] = chosen["types"] + [t for t in out["damage_types"] if t not in chosen["types"]]
            if chosen["style"] and "style" not in answers:
                out["style"], out["confidence"]["style"] = chosen["style"], "high"
        elif key == "class" and out["ascendancy"]:
            out["ascendancy"], out["confidence"]["ascendancy"] = None, "none"
        elif key == "defence":
            out["layers"] = ["energy shield", "life"] if answer == "hybrid" else [answer]
    if out["style"] != identity["style"] and out["resource"] != "life":
        out["resource"] = "Spirit" if out["style"] == "minion" else "mana"
        out["uses_mana"] = out["resource"] == "mana"
        out["confidence"]["resource"] = out["confidence"]["uses_mana"] = "low"
    return out
