"""Writes a .build file for the game's own Build Planner from the plan a player follows and their newest save.

What the format allows, and what is only a guess about how the game shows it, is in docs/BUILD-FILES.md. Every number here comes from the
save, Path of Building or the plan. The reasons are the plan's own words, or what the point or gem says.
"""
import json
import re
import textwrap

import assess
import core
import notes as own

AUTHOR = "Ring of Exiles"  # how a file made here is told apart from one that was not
FILE = "Ring of Exiles.build"
TOP_LEVEL = 100
ALWAYS = [1, TOP_LEVEL]  # without a level range the game showed no gear hints at all, and each gem only at its own unlock level
NAME_LENGTH = 40  # the longest name seen in a real file. No limit is documented
FONTS = set("rbiusml")
COLOURS = set("red orange yellow green blue indigo violet black white grey bronze silver gold unique".split())
RGB = re.compile(r"rgb\((\d{1,3}), ?(\d{1,3}), ?(\d{1,3})\)")
# Inventories table ids seen in real files, and Offhand2, which goes with Weapon2.
SLOTS = {"Weapon1", "Weapon2", "Offhand1", "Offhand2", "Helm1", "BodyArmour1", "Gloves1", "Boots1", "Amulet1", "Belt1", "Ring1", "Ring2", "Flask1", "Charm1"}
PLACE = {"Life Flask": ("Flask1", 0), "Mana Flask": ("Flask1", 1), "Charm 1": ("Charm1", 0), "Charm 2": ("Charm1", 1), "Charm 3": ("Charm1", 2)}
NUMBERING = re.compile(r"Step #?\d+|New point \d+\b.*|Next node:.*|-+", re.I)  # the plan's own step numbers, which no longer fit once some are taken
STATS = {"Str": "Strength", "Dex": "Dexterity", "Int": "Intelligence"}


# ---------------------------------------------------------------- text

def bare(text):
    """Text from a save or a table, safe to put inside markup."""
    return re.sub(r"[<>{}]", "", str(text)).replace("\u2013", "-").replace("\u2014", "-").strip()


def markup_problem(text):
    """What is wrong with the markup, or None. Only what the documentation lists is allowed."""
    depth = 0
    for part in re.finditer(r"<([^<>{}]*)>\{|[<>{}]", text):
        tag = part[1]
        if tag is not None:
            rgb = RGB.fullmatch(tag)
            if not (tag in FONTS | COLOURS or rgb and all(int(x) <= 255 for x in rgb.groups())):
                return f"the markup <{tag}> is not documented"
            depth += 1
        elif part[0] == "}" and depth:
            depth -= 1
        else:
            return f"a stray {part[0]} in the text"
    return "markup that is never closed" if depth else None


def own_words(text):
    """The plan's own text, less its step numbers. Its markup stays when it can."""
    text = (text if isinstance(text, str) else "").replace("\u2013", "-").replace("\u2014", "-").strip()
    lines = [x.strip() for x in core.strip_markup(text).splitlines()]
    useful = [x for x in lines if not NUMBERING.fullmatch(x)]
    if not any(useful):
        return ""
    if len(useful) < len(lines) or markup_problem(text):
        useful = [re.sub(r"^Levels? \d+(?: (?:to|and) \d+)?\. ", "", x) for x in useful] if len(useful) < len(lines) else useful
        text = bare("\n".join(useful))
        return text[:1].upper() + text[1:]
    return text


def number(value):
    return f"{value:,.0f}"


def listing(words):
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def lines(*parts):
    return "\n".join(x for x in parts if x)


# ---------------------------------------------------------------- the check

def interval_ok(value):
    whole = [x for x in (value if isinstance(value, list) else [value]) if isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= TOP_LEVEL]
    return len(whole) == 2 and whole[0] <= whole[1] if isinstance(value, list) else len(whole) == 1


def known_gem(gem_id, data, support=None):
    found = data["gems"].get(core.gem_key(gem_id)) if isinstance(gem_id, str) and gem_id.startswith("Metadata/") else None
    return bool(found) and support in (None, found["support"])


def problems(text, data):
    """Everything in a .build file that breaks the documented format, or that names something the game data does not know."""
    try:
        doc = json.loads(text)
    except ValueError:
        return ["It is not readable JSON."]
    if not isinstance(doc, dict):
        return ["It is not a single build."]
    out, passives = [], {p["id"] for p in data["passives"].values()}

    def fields(where, row, needed, optional):
        out.extend(f"{where}: {k} is not a documented field." for k in row if k != needed and k not in optional)
        for key, value in row.items():
            if key == "level_interval" and not interval_ok(value):
                out.append(f"{where}: the level range {value} is not one the format allows.")
            elif key in ("slot_x", "slot_y", "weapon_set") and not (isinstance(value, int) and not isinstance(value, bool)
                                                                     and 0 <= value <= (2 if key == "weapon_set" else 99)):
                out.append(f"{where}: {key} is {value}.")
            elif key in ("additional_text", "unique_name") and (not isinstance(value, str) or key == "additional_text" and markup_problem(value)):
                out.append(f"{where}: {markup_problem(value) if isinstance(value, str) else key + ' is not text'}.")

    if not isinstance(doc.get("name"), str) or not doc["name"]:
        out.append("It has no name.")
    for key, value in doc.items():
        if key in ("author", "link", "description", "ascendancy"):
            if not isinstance(value, str):
                out.append(f"The {key} is not text.")
            elif re.search(r"[<>{}]", value):
                out.append(f"Markup is documented for additional_text only, not for the {key}.")
        elif key not in ("name", "passives", "skills", "inventory_slots"):
            out.append(f"{key} is not a documented field.")
    rows = {}
    for key in ("passives", "skills", "inventory_slots"):
        rows[key] = doc.get(key, [])
        if not isinstance(rows[key], list) or not all(isinstance(x, dict) or isinstance(x, str) and key != "inventory_slots" for x in rows[key]):
            out.append(f"{key} is not a list of the documented kind.")
            rows[key] = []
    seen = set()
    for row in map(core.entry, rows["passives"]):
        where = f"Passive {row.get('id')}"
        fields(where, row, "id", ("level_interval", "weapon_set", "additional_text"))
        if row.get("id") not in passives:
            out.append(f"{where} is not on the passive tree.")
        elif (row["id"], row.get("weapon_set")) in seen:  # one point can be in both weapon sets
            out.append(f"{where} is listed twice.")
        seen.add((str(row.get("id")), row.get("weapon_set") if isinstance(row.get("weapon_set"), int) else None))
    for row in map(core.entry, rows["skills"]):
        where = f"Skill {row.get('id')}"
        fields(where, row, "id", ("level_interval", "additional_text", "support_skills"))
        if not known_gem(row.get("id"), data, False):
            out.append(f"{where} is not a known skill gem.")
        for support in map(core.entry, row.get("support_skills") or []):  # a meta gem holds skills, so any gem can be here
            fields(f"{where}, support", support, "id", ("level_interval", "additional_text"))
            if not known_gem(support.get("id"), data):
                out.append(f"{where}: {support.get('id')} is not a known gem.")
    for row in rows["inventory_slots"]:
        where = f"Slot {row.get('inventory_id')}"
        fields(where, row, "inventory_id", ("slot_x", "slot_y", "level_interval", "unique_name", "additional_text"))
        if row.get("inventory_id") not in SLOTS:
            out.append(f"{where} was never seen in a real file.")
    if re.search("[\u2013\u2014]", json.dumps(doc, ensure_ascii=False)):
        out.append("It has long dashes in it.")
    return out


# ---------------------------------------------------------------- passives

def with_levels(steps, level, sets):
    """Each point with the level it can be taken at, if every level gives one point and none is waiting to be spent. None if not known.
    Weapon set points are shared, so the first in one set also pays for one in the other."""
    spent, sets, out = 0, {1: sets.get("1", 0), 2: sets.get("2", 0)}, []
    paid = max(sets.values())
    for step in steps:
        if step["set"] in sets and step["points"]:
            sets[step["set"]] += 1
            spent, paid = spent + max(0, max(sets.values()) - paid), max(paid, *sets.values())
        else:
            spent += step["points"]
        out.append((step, level + spent if level else None))
    return out


def passive_rows(plan, mine, view, nodes, stages):
    """(the passives, the points still to take as (step, level), whether those start from what is taken). Taken ones come first, each touching
    the last ones."""
    sets, at = plan.get("weapon_sets") or {}, {n["id"]: n for n in view["map"]["nodes"]} if view else {}

    def row(key, text="", level=None):
        out = {"id": key}
        if stages and level and level <= TOP_LEVEL:
            out["level_interval"] = [level, TOP_LEVEL]
        if key in sets:
            out["weapon_set"] = sets[key]
        return {**out, "additional_text": text} if text else out

    have = set(mine["passives"])
    if not view:
        return [row(x, "" if x in have else plan["words"].get(x) or "Not taken yet.") for x in dict.fromkeys(plan["passives"])], [], True
    near = {}
    for a, b, *_ in view["map"]["links"]:
        a, b = view["map"]["nodes"][a]["id"], view["map"]["nodes"][b]["id"]
        near.setdefault(a, []).append(b)
        near.setdefault(b, []).append(a)
    planned = {x for x, n in nodes.items() if n["key"] in set(plan["passives"])}
    stuck = {x["id"]: x for x in view["off_plan"] if not x["loose"]}  # off the plan, but other points hang on them
    walk = [x for x, n in at.items() if n["kind"] == "start"]
    for x in walk:
        walk += [y for y in near.get(x, []) if y not in walk and at[y]["state"] in ("taken", "off")]
    walk += [x for x in nodes if nodes[x]["key"] in have and x not in walk]
    # A plan for another class starts elsewhere, so its order is for a new character and today's points and level say nothing about it.
    joined = not view["steps"] or any(at[y]["state"] in ("taken", "off") for y in near.get(view["steps"][0]["id"], []))
    if not joined:
        walk = []
    out = [row(nodes[x]["key"], "Not on the plan. Other points hang on it, so keep it for now." if x in stuck else "")
           for x in walk if nodes[x]["key"] in have and nodes[x]["kind"] != "start" and (x in planned or x in stuck)]

    steps = with_levels(view["steps"], joined and mine["level"], view["points"]["sets"])
    effect = {s["name"]: "; ".join(s["stats"]) for s in view["steps"] + view["ascendancy_steps"] if s["kind"] in ("notable", "keystone")}

    def say(step, head):
        key, goal = nodes[step["id"]]["key"], step["goal"]
        reason = plan["words"].get(key)
        way = f"On the way to {bare(goal)}{'.' if reason else ': ' + bare(effect[goal])}" if goal in effect and goal != step["name"] else \
            f"On the way to a {bare(goal).lower()}" if goal and goal != step["name"] else ""
        return lines(f"<b>{{{head}}}", way, f"Choose {step['choose']}, you are short of it." if step["choose"] else "",
                     "Not on the plan's own list, but it is needed to get across." if step["bridge"] else "", reason)

    for step, level in steps:
        when = f"level {level}" if level and level <= TOP_LEVEL else ""
        text = say(step, ", ".join(filter(None, (f"Take {step['n']} of {len(steps)}", when))))
        out.append(row(nodes[step["id"]]["key"], lines(text, f"Past level {TOP_LEVEL}, unless you refund others." if level and not when else ""), level))
    for step in view["ascendancy_steps"]:
        out.append(row(nodes[step["id"]]["key"], say(step, f"Ascendancy point {step['n']} of {len(view['ascendancy_steps'])}")))
    for x in view["apart"]:
        key = nodes[x["id"]]["key"]
        out.append(row(key, lines("Nothing in the plan leads here. It may come from an item, such as an anointed amulet.", plan["words"].get(key))))
    on_tree = {n["key"] for n in nodes.values()}
    out += [row(x, plan["words"].get(x, "")) for x in dict.fromkeys(plan["passives"]) if x not in on_tree]
    return out, steps, joined


# ---------------------------------------------------------------- gems

def swap(row):
    """A gem change in one or two sentences, or nothing."""
    into, out = row["missing"], row["extra"] if row["missing"] else []
    parts = [f"Take out {listing(out)}, put in {listing(into)}." if into and len(out) == len(into) else f"Put in {listing(into)}." if into else "",
             f"Not in the plan: {listing(out)}." if len(out) != len(into) and out else "", f"Upgrade to {listing(row['upgrade'])}." if row["upgrade"] else ""]
    return " ".join(filter(None, parts))


def gem_level_text(report):
    if not report:
        return ""
    move = f"from {report['level']} to {report['top']}"
    gains = ", ".join(report["gains"])
    return lines({"level": f"Level it {move}: {gains or 'its own text improves'}.", "choice": f"Levelling it {move} costs mana: {gains}.",
                  "low": f"Level it {move} last: nothing found that it helps."}.get(report["call"], ""), report.get("next", ""))


def skill_rows(plan, mine, content, compared, reports):
    owned, out = {s["name"]: s for s in mine["skills"]}, []
    listed = [core.entry(x) for x in content.get("skills") or []] or [{}] * len(plan["skills"])
    for skill, source, row in zip(plan["skills"], listed, compared):
        have, report = owned.get(skill["name"]), reports.get(skill["name"])
        change = swap(row)
        head = "<orange>{Add this skill}" if not have else f"<orange>{{Change its supports}}\n{change}" if change else \
            "<green>{Supports match the plan}" if skill["supports"] else ""
        sockets = len(skill["supports"]) - len(have["supports"]) if have else 0
        entry = {"id": skill["ids"][0], **kept_levels(source), "additional_text": lines(
            head, f"It needs {len(skill['supports'])} support sockets. You use {len(have['supports'])} now." if sockets > 0 else "",
            gem_level_text(report), own_words(source.get("additional_text")))}
        worth = {s["name"]: s for s in (report or {}).get("supports", [])}
        supports = []
        for name, gem_id, theirs in zip(skill["supports"], skill["ids"][1:], [core.entry(x) for x in source.get("support_skills") or []] or
                                        [{}] * len(skill["supports"])):
            if not have or name in row["missing"]:
                text = f"<orange>{{Put this in{', for ' + row['extra'][0] if have and len(row['missing']) == len(row['extra']) == 1 else ''}}}"
            elif name in row["upgrade"]:
                lower = next((x for x in have["supports"] if core.split_tier(x)[0] == core.split_tier(name)[0]), "")
                text = f"<orange>{{Upgrade from {lower}}}"
            else:
                found = worth.get(name) or {}
                # A loss of damage is left out: Path of Building tests each skill alone, and does not count what a longer or wider spell adds.
                gains = [f"{found[k]:+.0%} {what}" for k, what in (("own", "damage"), ("mana", "mana use")) if (found.get(k) or 0) >= 0.01]
                text = "<green>{You have this}" + (f"\n{', '.join(gains)}, by Path of Building." if gains else "")
            supports.append({"id": gem_id, **kept_levels(theirs), "additional_text": lines(text, own_words(theirs.get("additional_text")))})
        if supports:
            entry["support_skills"] = supports
        if not entry["additional_text"]:
            del entry["additional_text"]
        out.append(entry)
    return out


def kept_levels(source):
    """The plan's own level range when the format allows it, else every level."""
    return {"level_interval": source["level_interval"] if interval_ok(source.get("level_interval")) else ALWAYS}


# ---------------------------------------------------------------- gear

def carried(item):
    """What an item gives that the rest of the build may lean on: resistances, Spirit and attributes. Bonded lines are left out."""
    out = {}
    for mod in item["mods"]:
        found = re.fullmatch(r"\+(\d+)% to (.+?) Resistances?", mod)
        kinds = ["Fire", "Cold", "Lightning"] if found and found[2] == "all Elemental" else re.findall(r"Fire|Cold|Lightning|Chaos", found[2]) \
            if found and "aximum" not in found[2] else []
        if not found and (found := re.fullmatch(r"\+(\d+) to (.+)", mod)):
            kinds = ["Spirit"] if found[2] == "Spirit" else list(STATS) if found[2] == "all Attributes" else \
                [k for k, v in STATS.items() if v in re.split(r" and |, ", found[2])]
        for kind in kinds:
            out[kind] = out.get(kind, 0) + int(found[1])
    return out


def replace_text(item, stats):
    """What another item in this slot has to bring so nothing drops: what this one gives, less what is spare."""
    gives, needs = carried(item), []
    for kind in ("Fire", "Cold", "Lightning"):
        if f"{kind}ResistOverCap" in stats and (need := gives.get(kind, 0) - max(0, stats[f"{kind}ResistOverCap"])) > 0:
            needs.append(f"{need:.0f}% {kind.lower()} resistance")
    if "SpiritUnreserved" in stats and (need := gives.get("Spirit", 0) - max(0, stats["SpiritUnreserved"])) > 0:
        needs.append(f"{need:.0f} Spirit")
    for short, name in STATS.items():
        if short in stats and "Req" + short in stats and (need := gives.get(short, 0) - max(0, stats[short] - stats["Req" + short])) > 0:
            needs.append(f"{need:.0f} {name}")
    return f"A replacement needs at least {listing(needs)}." if needs else ""


def is_mod(line):
    """A modifier can be compared. A sentence of advice cannot."""
    if re.search(r"[.:!?]$|[.!?] ", line):
        return False
    return bool(re.match(r"[+-]?\(?\d|Allocates |Grants Skill", line) or re.search(r"\d", line) and re.match(
        r"Adds|Gain|Causes|Regenerate|Hits|Allies|Empowered|Has|Attacks|Minions|Projectiles|Leech|Recover", line))


def judge(want, have, data):
    """(state, compared row) for one slot. The state is keep, better, get, base or told: advice in words, which cannot be scored."""
    row = core.compare_gear({"gear": {"Helm1": want}}, {"gear": {"Helm1": have} if have else {}})[1][0]
    fits = have and want["name"].lower() in f"{have['name']} {have['base']}".lower()
    if want["unique"]:
        return "keep" if fits else "get", {**row, "missing": [], "low": []}
    mods = [m for m in want["mods"] if is_mod(m)]
    if not mods or len(mods) < len(want["mods"]) / 2:
        return ("keep" if fits else "base" if want["name"] in data["bases"] or "Flask" in want["name"] or "Charm" in want["name"] else "told"), row
    if have and not row["missing"] and not row["low"]:
        return "keep", row
    return "better" if have else "get", row


def slot_of(entry, want):
    """The save's name for the slot a plan entry is about."""
    slot = entry["inventory_id"]
    if slot == "Flask1":
        return "Mana Flask" if "mana" in want["name"].lower() or entry.get("slot_x") == 1 and "life" not in want["name"].lower() else "Life Flask"
    return f"Charm {(entry.get('slot_x') or 0) + 1}" if slot == "Charm1" else slot


def gear_entries(plan, content):
    """The plan's inventory hints, or the same made from a Path of Building save, which has none."""
    found = [x for x in content.get("inventory_slots") or [] if isinstance(x, dict) and x.get("inventory_id") in SLOTS]
    if content:
        return found
    out = []
    for slot, item in plan["gear"].items():
        place, x = PLACE.get(slot, (slot, 0))
        out.append({"inventory_id": place, **({"slot_x": x} if x else {}), **({"unique_name": item["name"]} if item["unique"] else {}),
                    "additional_text": bare(lines(item["base"], *[m for m in item["mods"] if not m.startswith("Bonded")]))})
    return out


def slot_rows(plan, mine, content, data, following):
    """(the inventory hints, the weakest slot as (label, row) or None)."""
    rows, stats = [], mine["stats"]
    for entry in gear_entries(plan, content):
        want = core.plan_item(entry)
        slot = slot_of(entry, want)
        have = mine["gear"].get(slot)
        state, row = judge(want, have, data)
        rows.append((entry, slot, want, have, state, row))
    weak = min((r for r in rows if r[4] in ("better", "get") and r[1] in core.SLOT_LABEL and not r[2]["unique"]), key=lambda r: r[5]["score"], default=None)
    out = []
    for this in rows:
        entry, slot, want, have, state, row = this
        name, first = bare(have["name"]) if have else "", "Weakest slot: " if this is weak else ""
        head = {"keep": f"<green>{{Keep {name}}}", "better": f"<orange>{{{first}replace {name}}}" if first else f"<orange>{{Could be better: {name}}}",
                "get": f"<orange>{{{first}{'you wear ' + name if have else 'Empty'}. Get {bare(want['name'])}}}",
                }.get(state, f"<b>{{You wear {name}}}" if have else "<red>{Empty}")
        need = [f"{title} {'; '.join(map(bare, row[key][:4]))}" for title, key in (("Look for:", "missing"), ("Too low:", "low")) if row[key]] \
            if state == "better" else []
        words = own_words(entry.get("additional_text"))
        if state == "keep" and (not content or all(is_mod(m) for m in want["mods"])):
            words = ""  # the plan's list is what is already worn
        text = lines(head, *need, replace_text(have, stats) if have else "", f"<b>{{The plan says:}}\n{words}" if words else "")
        out.append({k: v for k, v in entry.items() if k in ("inventory_id", "slot_x", "slot_y") and v} | kept_levels(entry) |
                   ({"unique_name": want["name"]} if want["unique"] else {}) | {"additional_text": text})
    named = {r[1] for r in rows}
    for slot in core.SLOT_LABEL:
        have = mine["gear"].get(slot)
        if have and slot not in named and slot not in PLACE and (text := replace_text(have, stats)):
            out.append({"inventory_id": slot, "level_interval": ALWAYS, "additional_text": f"<b>{{You wear {bare(have['name'])}}}\nThe plan does not mention this slot.\n{text}"})
    return out, weak and (core.SLOT_LABEL[weak[1]], weak[5], weak[3])


# ---------------------------------------------------------------- the description

def next_steps(result, view, steps, weak, joined):
    """The first things to do, in the order the tool ranks them. The next passive always gets a line."""
    gems, out, geared = {r["name"]: r for r in result["gems"]}, [], False
    for gap in result["gaps"]:
        if gap["area"] == "gems" and gap["about"] in gems and sum(x[0] == "gems" for x in out) < 3:
            row = gems[gap["about"]]
            text = f"{row['name']}: {swap(row)}" if row["have"] else f"Add {row['name']}" + (f" with {listing(row['missing'])}." if row["missing"] else ".")
            out.append(("gems", text))
        elif gap["area"] == "gear" and weak and not geared:
            label, row, have = weak
            wants = (row["missing"] + row["low"])[:3]
            geared = True
            out.append(("gear", f"Weakest slot, {label}{'' if have else ' (empty)'}: look for {'; '.join(map(bare, wants)) or bare(row['want'])}."))
        elif gap["area"] == "passives" and view and joined:
            loose = [x["name"] for x in view["off_plan"] if x["loose"]]
            if loose:
                out.append(("passives", f"Refund {bare(listing(loose if len(loose) < 5 else [*loose[:3], f'{len(loose) - 3} more']))}. Not on the plan, and "
                                        "nothing hangs on them. Each one frees a point for the next step."))
    if steps:
        step, level = steps[0]
        goal = f", on the way to {step['goal']}" if step["goal"] and step["goal"] != step["name"] else ""
        when = f"Level {level}: take" if level and level <= TOP_LEVEL else "Next passive:"
        out.append(("passive", f"{when} {bare(step['name'] + goal)}."))
    return [f"{n}. {text}" for n, (_, text) in enumerate(out, 1)]


def warnings(mine, result, reports, plan):
    stats, out, identity = mine["stats"], [], (result.get("build") or {}).get("identity") or {}
    if assess.far_apart(identity.get("plan_stage"), identity.get("stage")):
        out.append(f"The plan is for the {identity['plan_stage']} and you are in {identity['stage']}, so its advice may not fit.".replace("the early", "early").replace("the endgame", "endgame"))
    for kind in ("Fire", "Cold", "Lightning"):
        if stats.get(f"{kind}Resist", 75) < 75:
            out.append(f"{kind} resistance is {number(stats[kind + 'Resist'])}, {number(75 - stats[kind + 'Resist'])} under the cap.")
    for short, name in STATS.items():
        missing = stats.get("Req" + short, 0) - stats.get(short, 0)
        if short in stats and missing > 0:
            out.append(f"{name} is {number(missing)} short of what your gear and gems ask for.")
    cost, regen, pool = (stats.get(k, 0) for k in ("ManaPerSecondCost", "ManaRegenRecovery", "Mana"))
    if cost > regen and pool:
        out.append(f"Mana: {mine.get('main_skill') or 'your main skill'} without a break costs {number(cost)} a second and you regain {number(regen)}. "
                   f"A full {number(pool)} lasts about {pool / (cost - regen):.0f} seconds.")
    if "SpiritUnreserved" in stats:
        out.append(f"Spirit: {number(stats['SpiritUnreserved'])} of {number(stats.get('Spirit', 0))} free.")
    waiting = {}
    for name in (s["name"] for s in plan["skills"]):
        if (reports.get(name) or {}).get("next"):
            waiting.setdefault(reports[name]["next"], []).append(name)
    for text, names in sorted(waiting.items(), key=lambda x: -len(x[1]))[:3]:
        out.append(f"{text[:-1]}: {listing(names) if len(names) < 4 else f'{len(names)} gems'}.")
    # The plan's Spirit is an estimate from its skills, so it says nothing once all of them are running.
    running = stats.get("SpiritUnreserved", -1) >= 0 and all(r["have"] for r in result["gems"])
    under = [f"{r['name']} {number(r['have'])} of {number(r['goal'])}" for r in result["stats"]
             if r["area"] != "resistances" and "cost" not in r["name"] and r["have"] < r["goal"] and not (running and r["area"] == "spirit")]
    if under:
        out.append(f"Under your goals: {', '.join(under)}.")
    return out + [bare(x) for x in mine.get("warnings", [])]


def describe(plan, mine, content, result, data, view, steps, joined, weak, reports, when, following):
    meta = {k for k, g in data["gems"].items() if "meta" in (g.get("tags") or [])}
    held = [s["name"] for s in plan["skills"] if core.gem_key(s["ids"][0]) in meta]
    changes = [f"{r['name']}: {swap(r)}" for r in result["gems"] if r["name"] in held and swap(r)]
    big = [(s["name"], level) for s, level in steps if s["kind"] in ("notable", "keystone") and (level or 0) <= TOP_LEVEL]
    credit = f", by {bare(plan['author'])}" if plan.get("author") else ""
    path = "No walking order: the passive tree was not found." if not view else "No passive points left on the plan." if following and not steps else \
        f"{len(steps)} points to go. " + ", ".join(f"{bare(n)}{f' ({level})' if level else ''}" for n, level in big[:8]) + (
            ", and more" if len(big) > 8 else "") + (". Levels assume one point each and none saved up." if steps[0][1] else ".") if following else ""
    todo, watch = next_steps(result, view, steps, weak, joined) if following else [], warnings(mine, result, reports, plan)
    source = own_words(core.strip_markup(content.get("description") if isinstance(content.get("description"), str) else ""))
    head = f"Level {mine['level']}, from" if mine["level"] else "From"
    parts = [f"{head} the save of {when}. " + (
                 f"Follows: {bare(plan['name'])}{credit}." if following else "No plan was picked, so this only shows what you have.")]
    for title, body in (("DO NEXT", todo or (["Nothing. Gems, gear and passives match the plan."] if following else [])), ("WATCH", ["- " + x for x in watch]),
                        ("PASSIVES", [path] if path else []),
                        ("META GEMS", [f"The game's notes say the planner does not support these, so check here: {listing(held)}.", *(changes or ["No changes."])]
                         if held and following else []),
                        ("FROM THE PLAN", [bare(source)] if source and following else [])):
        if body:
            parts.append(lines(title, *body))
    return "\n\n".join(parts)


# ---------------------------------------------------------------- the file

def shown(doc, data):
    """The whole file in plain text, for reading on the page before it goes in the game."""
    names, out = {p["id"]: p["name"] for p in data["passives"].values()}, [doc["name"], "", doc["description"]]

    def block(title, text):
        first, *rest = core.strip_markup(text).splitlines() or [""]
        out.extend([f"{title}: {first}" if first else title, *("    " + x for x in rest)])

    told = [p for p in doc["passives"] if p.get("additional_text")]
    out += ["", f"PASSIVE TREE, on hover ({len(doc['passives'])} points, {len(told)} with a note)"]
    for p in told:
        block(names.get(p["id"], p["id"]), p["additional_text"])
    out += ["", "GEMS, on hover when you use an uncut gem"]
    for s in doc["skills"]:
        block(core.gem_name(s["id"], data), s.get("additional_text", ""))
        for x in map(core.entry, s.get("support_skills", [])):
            block("  - " + core.gem_name(x["id"], data), x.get("additional_text", "").replace("\n", " "))
    out += ["", "INVENTORY, on hover over the slot's marker"]
    for s in doc["inventory_slots"]:
        label = core.SLOT_LABEL.get(s["inventory_id"]) or ("Charm" if s["inventory_id"] == "Charm1" else "Flask") + f" {s.get('slot_x', 0) + 1}"
        block(label + (f", unique {s['unique_name']}" if s.get("unique_name") else ""), s.get("additional_text", ""))
    return "\n".join(out)


def make(plan, content, mine, result, data, view=None, nodes=None, gems=None, when="", stages=False, mine_too=None):
    """The file and a preview of it. `plan` is None when there is only a character. `content` is the plan file's own JSON, if it was one.
    `stages` gives each coming passive the level it can be taken at as its level range. `mine_too` has the player's own notes."""
    following, notes = plan is not None, []
    plan = {**(plan or mine)}
    passive_ids = {p["id"] for p in data["passives"].values()}
    plan["words"] = {x["id"]: own_words(x.get("additional_text")) for x in map(core.entry, content.get("passives") or [])}
    lost = [x for x in plan["passives"] if x not in passive_ids]
    plan["passives"] = [x for x in plan["passives"] if x in passive_ids]
    # Gems the game data does not know go, together with their place in the plan's own file.
    kept, listed = [], []
    for skill, source in zip(plan["skills"], [core.entry(x) for x in content.get("skills") or []] or [{}] * len(plan["skills"])):
        if not known_gem(skill["ids"][0], data, False):
            lost.append(skill["ids"][0])
            continue
        good = [n for n, x in enumerate(skill["ids"][1:]) if known_gem(x, data)]
        lost += [x for x in skill["ids"][1:] if not known_gem(x, data)]
        kept.append({"name": skill["name"], "supports": [skill["supports"][n] for n in good], "ids": [skill["ids"][0], *(skill["ids"][n + 1] for n in good)]})
        theirs = source.get("support_skills") or []
        listed.append({**source, "support_skills": [theirs[n] for n in good] if theirs else []})
    plan["skills"], content = kept, {**content, "skills": listed} if content else content
    lost += [str(x.get("inventory_id")) for x in content.get("inventory_slots") or [] if x.get("inventory_id") not in SLOTS]
    if lost:
        notes.append(f"Left out, because the game data here does not know them: {', '.join(bare(core.gem_key(x)) for x in lost)}.")
    compared = core.compare_gems(plan, mine)[1]
    result = {**result, "gems": compared}

    reports = {r["name"]: r for r in reversed((gems or {}).get("rows", []))}  # sorted strongest first, so the strongest copy of a gem wins
    passives, steps, joined = passive_rows(plan, mine, view, nodes or {}, stages)
    passives = [p for p in passives if p["id"] in passive_ids]
    slots, weak = slot_rows(plan, mine, content, data, following)
    if not joined:
        mine = {**mine, "warnings": [*mine.get("warnings", []), "This plan starts at another class, so the passive order is for a new character."]}
    code = plan.get("ascendancy") if plan.get("ascendancy") in assess.ASCENDANCY else next(
        (k for k, v in assess.ASCENDANCY.items() if v == (plan.get("ascendancy") or mine.get("ascendancy"))), None)
    name = textwrap.shorten(f"RoE {mine['level'] or ''}: {bare(plan['name']) if following else 'as you are now'}".replace(" :", ":"), NAME_LENGTH, placeholder="")
    doc = {"name": re.sub(r"\s*\([^)]*$|[\s,:&+-]+$", "", name), "author": AUTHOR}
    if isinstance(plan.get("link"), str) and re.match(r"https?://", plan["link"]):
        doc["link"] = bare(plan["link"])
    doc["description"] = describe(plan, mine, content, result, data, view, steps, joined, weak, reports, when, following)
    if code:
        doc["ascendancy"] = code
    doc.update(passives=passives, skills=skill_rows(plan, mine, content, compared, reports) if following else [
        gem_entry(s["ids"]) for s in plan["skills"]], inventory_slots=slots)
    return finish(doc, data, notes + (view["notes"] if view else []), mine_too)


def gem_entry(ids):
    """A skill and its supports, without a word about them."""
    return {"id": ids[0], "level_interval": ALWAYS, **({"support_skills": [{"id": x, "level_interval": ALWAYS} for x in ids[1:]]} if ids[1:] else {})}


def finish(doc, data, said, mine_too, over=False):
    """Add the player's own notes, check the file and show it. `over` puts a note in place of what the build says there."""
    lost = own.put(doc, {k: safe(v) for k, v in (mine_too or {}).items()}, over)
    if lost:
        said = [*said, f"{len(lost)} of your own notes had no place in this build, because it does not have: {', '.join(bare(x) for x in lost[:5])}"
                       f"{' and more' if len(lost) > 5 else ''}. They are still kept."]
    text = json.dumps(doc, ensure_ascii=False, indent=1)
    wrong = problems(text, data)
    if wrong:
        raise core.BuildError("The build did not pass its own check, so it was not made. " + " ".join(wrong[:3]))
    return {"name": doc["name"], "file": FILE, "text": text, "preview": shown(doc, data), "notes": said}


def safe(text):
    """Someone's own text. Its markup stays when the format allows it."""
    text = text.replace("\u2013", "-").replace("\u2014", "-").strip()
    return bare(text) if markup_problem(text) else text


def plain(plan, content, data, mine_too=None):
    """The build as it is, with no advice: a Path of Building save or code, or a .build file, turned into a file for the game."""
    known, lost, seen = {p["id"] for p in data["passives"].values()}, [], set()
    if plan.get("unmapped"):
        lost.append(f"{plan['unmapped']} passives")

    def keep(row, *more):
        """The parts of an entry the format allows."""
        text = safe(row["additional_text"]) if isinstance(row.get("additional_text"), str) else ""
        return {k: row[k] for k in more if row.get(k)} | ({"additional_text": text} if text else {})

    passives = []
    for row in map(core.entry, content.get("passives") or [{"id": x, "weapon_set": plan.get("weapon_sets", {}).get(x)} for x in plan["passives"]]):
        mark = (row["id"], row.get("weapon_set") or None)
        if row["id"] not in known:
            lost.append(row["id"])
        elif mark not in seen:  # guide sites list some points two or three times
            seen.add(mark)
            passives.append({"id": row["id"], **(kept_levels(row) if "level_interval" in row else {}), **keep(row, "weapon_set")})
    skills = []
    for row in map(core.entry, content.get("skills") or ([] if content else [gem_entry(s["ids"]) for s in plan["skills"]])):
        if not known_gem(row["id"], data, False):
            lost.append(row["id"])
            continue
        supports = [core.entry(x) for x in row.get("support_skills") or []]
        lost += [x["id"] for x in supports if not known_gem(x["id"], data)]
        supports = [{"id": x["id"], **kept_levels(x), **keep(x)} for x in supports if known_gem(x["id"], data)]
        made = {"id": row["id"], **kept_levels(row), **keep(row), **({"support_skills": supports} if supports else {})}
        if made not in skills:  # Path of Building can hold the same group once for each weapon set
            skills.append(made)
    slots = [{"inventory_id": x["inventory_id"], **kept_levels(x), **keep(x, "slot_x", "slot_y", "unique_name")} for x in gear_entries(plan, content)]
    lost += [str(x.get("inventory_id")) for x in content.get("inventory_slots") or [] if x.get("inventory_id") not in SLOTS]
    code = plan.get("ascendancy") if plan.get("ascendancy") in assess.ASCENDANCY else next(
        (k for k, v in assess.ASCENDANCY.items() if v == plan.get("ascendancy")), None)
    doc = {"name": textwrap.shorten(bare(plan["name"]), NAME_LENGTH, placeholder="") or "Build", "author": AUTHOR}
    if isinstance(plan.get("link"), str) and re.match(r"https?://", plan["link"]):
        doc["link"] = bare(plan["link"])
    about = content.get("description") if content else plan.get("about")
    doc["description"] = "\n\n".join(filter(None, (f"By {bare(plan['author'])}." if plan.get("author") else "",
                                                  bare(core.strip_markup(about)) if isinstance(about, str) else "")))
    if code:
        doc["ascendancy"] = code
    doc.update(passives=passives, skills=skills, inventory_slots=slots)
    said = [f"Left out, because the game data here does not know them: {', '.join(bare(core.gem_key(x)) for x in dict.fromkeys(lost))}."] if lost else []
    return finish(doc, data, said, mine_too, over=True)


def ours(text):
    """Whether this tool made the file, going by its author. The game's synced copies keep it."""
    try:
        doc = json.loads(text)
    except ValueError:
        return False
    for key in ("build", "content"):
        doc = doc.get(key, doc) if isinstance(doc, dict) else {}
    return isinstance(doc, dict) and doc.get("author") == AUTHOR


def save(text, game):
    """Write it where the game's documentation says builds go. A file with that name that was not made here is never touched."""
    if not game.is_dir():
        raise core.BuildError("The game's folder was not found. Check it in the Setup tab.")
    path = game / "BuildPlanner" / FILE
    if path.exists() and not ours(path.read_text(encoding="utf-8", errors="replace")):
        raise core.BuildError(f"There is already a {FILE} that was not made here, so it was left alone. Rename it first.")
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path
