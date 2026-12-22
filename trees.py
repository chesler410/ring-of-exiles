"""Passive tree and atlas tree: read them, compare the passive tree with a plan, and work out a walkable order of points.
Reads Path of Building's tree file and repoe-fork's atlas table. Writes nothing. Standard library only."""
import heapq
import json
import math
import re
from pathlib import Path
from xml.etree import ElementTree

import core

PLAN_ORDER = 0.95  # share of a plan that must already be in walking order before its own order is trusted
EXACT = 8  # up to this many atlas targets the cheapest path is proven, above it is a close guess
ATTRIBUTES = {"Str": "Strength", "Dex": "Dexterity", "Int": "Intelligence"}
PER_NODE = 5  # every attribute point gives +5
BIG = ("notable", "keystone", "socket")


# ---------------------------------------------------------------- reading the passive tree

TOKEN = re.compile(r'\[\s*(?:(-?\d+)|"((?:[^"\\]|\\.)*)")\s*\]\s*=|("(?:[^"\\]|\\.)*")|([A-Za-z_]\w*)\s*=|,(\s*\})', re.S)
ESCAPE = re.compile(r"\\(\d{1,3}|.)", re.S)
KEEP = {"n": "\\n", "t": "\\t", "r": "\\r", '"': '\\"', "\\": "\\\\", "\n": "\\n"}


def read_lua(text):
    """The plain data in a Lua file that only returns a table. It is rewritten as JSON, so no Lua ever runs."""
    def escape(match):
        return chr(int(match[1])) if match[1].isdigit() and int(match[1]) > 31 else KEEP.get(match[1], match[1])

    def swap(match):
        if match[3]:
            return ESCAPE.sub(escape, match[3]) if "\\" in match[3] else match[3]
        return match[5] or f'"{match[1] or match[2] or match[4]}":'

    return json.loads(TOKEN.sub(swap, text[text.index("{"):]), strict=False)


def listed(table):
    """A Lua list arrives as {"1": ..., "2": ...}."""
    return list(table.values()) if isinstance(table, dict) else table or []


def place(x, y, radius, angle):
    return x + math.sin(angle) * radius, y - math.cos(angle) * radius


def arc(a, b, radius):
    """Centre of a curved link, worked out the way Path of Building does. None for a straight one."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    gap = math.hypot(dx, dy)
    if not radius or not 0 < gap < abs(radius) * 2:
        return None
    side = math.copysign(math.sqrt(radius * radius - gap * gap / 4), radius)
    return round(a[0] + dx / 2 + side * dy / gap), round(a[1] + dy / 2 - side * dx / gap), abs(radius)


def load_passive(install):
    """The newest passive tree inside a Path of Building 2 folder. Takes a moment, so keep the result."""
    found = [(tuple(map(int, x.parent.name.split("_"))), x) for x in Path(install).glob("TreeData/*/tree.lua")
             if re.fullmatch(r"\d+(_\d+)*", x.parent.name)]
    if not found:
        raise core.BuildError("No passive tree was found. The Trees tab needs Path of Building 2 installed.")
    path = max(found)[1]
    try:
        return read_passive(read_lua(path.read_text(encoding="utf-8")), path.parent.name)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
        raise core.BuildError("Path of Building's passive tree is not laid out the way this version expects.") from error


def read_passive(raw, version):
    radii, angles = (listed(raw["constants"][x]) for x in ("orbitRadii", "orbitAnglesByOrbit"))
    nodes, near, links, classes = {}, {}, [], {}
    for key, n in raw["nodes"].items():
        group = raw["groups"].get(str(n.get("group")))
        if n.get("isOnlyImage") or not group:
            continue
        x, y = place(group["x"], group["y"], radii[n["orbit"]], listed(angles[n["orbit"]])[n["orbitIndex"]])
        starts = listed(n.get("classesStart"))
        nodes[key] = {
            "id": key, "key": n.get("stringId"), "x": round(x), "y": round(y), "starts": starts,
            "ascendancy": n.get("ascendancyName"),
            "name": ", ".join(starts) or n["name"], "stats": stat_lines(n), "options": n.get("options") or {},
            "free": bool(n.get("isFreeAllocate")), "pick": bool(n.get("isMultipleChoiceOption")),
            "locked": [str(x) for x in listed((n.get("unlockConstraint") or {}).get("nodes"))],
            "variant": bool(n.get("variantRequirement")),
            "kind": ("start" if starts or n.get("isAscendancyStart") else "keystone" if n.get("isKeystone") else
                     "socket" if n.get("isJewelSocket") else "attribute" if n.get("isAttribute") else
                     "notable" if n.get("isNotable") else "small"),
        }
        near[key] = set()
    for key, n in raw["nodes"].items():
        for link in listed(n.get("connections")):
            other = str(link["id"])
            if key == other or key not in nodes or other not in nodes or key in near[other]:
                continue
            near[key].add(other)
            near[other].add(key)
            if nodes[key]["ascendancy"] != nodes[other]["ascendancy"]:
                continue
            a, b, m = nodes[key], nodes[other], raw["nodes"][other]
            bend = None
            if link["orbit"]:
                size = radii[abs(link["orbit"])] if abs(link["orbit"]) < len(radii) else 0
                bend = arc((a["x"], a["y"]), (b["x"], b["y"]), math.copysign(size, link["orbit"]))
            elif n["orbit"] and (n["group"], n["orbit"]) == (m["group"], m["orbit"]):
                group = raw["groups"][str(n["group"])]
                bend = round(group["x"]), round(group["y"]), radii[n["orbit"]]
            links.append((key, other, bend))
    for entry in listed(raw["classes"]):
        classes[str(entry.get("integerId"))] = {"name": entry["name"], "ascendancies": {
            x.get("internalId"): {"name": x["name"], "base": x.get("replace") or x["name"]}
            for x in listed(entry.get("ascendancies"))}}
    return {"version": version, "nodes": nodes, "near": near, "links": links, "classes": classes,
            "by_key": {n["key"]: k for k, n in nodes.items()}}


def stat_lines(node):
    return [line for text in listed(node.get("stats")) for line in text.split("\n") if line.strip()]


# ---------------------------------------------------------------- walking a tree

def reach(near, owned, enter, price=lambda x: 1, modes=None):
    """Cheapest way from anything owned to every point that can be entered. Returns costs and the step before each.
    `owned` and `modes` give the weapon set of a point, 0 for a normal one. A weapon set point only leads to its own set."""
    modes = modes or {}
    cost, before, queue = {}, {}, [(0, i, x) for i, x in enumerate(owned)]
    done, number = set(), len(queue)
    while queue:
        so_far, _, a = heapq.heappop(queue)
        if a in done:
            continue
        done.add(a)
        mode = owned[a] if a in owned else modes.get(a, 0)
        for b in near[a]:
            if b in owned or b in done or not enter(b) or (mode and modes.get(b, 0) != mode):
                continue
            total = so_far + price(b)
            if b not in cost or total < cost[b]:
                cost[b], before[b] = total, a
                number += 1
                heapq.heappush(queue, (total, number, b))
    return cost, before


def path_to(goal, before):
    path = [goal]
    while before[path[-1]] in before:
        path.append(before[path[-1]])
    return path[::-1]


def arrange(near, owned, left, big, in_order=False, price=lambda x: 1, modes=None):
    """Put the points in `left` in an order you can click. Every step touches something owned. Takes what it can reach
    out of `left` and adds it to `owned`. Either follows the order of `left`, or goes for the closest big point first."""
    steps = []
    while left:
        cost, before = reach(near, owned, left.__contains__, price, modes)
        if not cost:
            break
        goals = [x for x in left if x in cost]
        if in_order:
            path = path_to(goals[0], before)
        else:
            paths = [path_to(x, before) for x in goals if x in big] or [path_to(min(goals, key=cost.get), before)]
            path = max(paths, key=lambda p: (sum(x in big for x in p) / max(cost[p[-1]], 0.5), -cost[p[-1]]))
        for x in path:
            owned[x] = (modes or {}).get(x, 0)
            del left[x]
        steps += path
    return steps


def joined(near, seeds, inside):
    """Everything in `inside` that hangs together with the seeds."""
    found, queue = set(), list(seeds)
    while queue:
        for b in near[queue.pop()]:
            if b in inside and b not in found:
                found.add(b)
                queue.append(b)
    return found


def in_walking_order(near, start, wanted):
    """Is the plan's list already an order you could click? Points that are not joined to the rest are left out."""
    together = joined(near, [start], set(wanted))
    have, fine = {start}, 0
    for x in wanted:
        if x in together:
            fine += bool(near[x] & have)
            have.add(x)
    return bool(together) and fine / len(together) >= PLAN_ORDER


# ---------------------------------------------------------------- the passive view

def read_spec(text, tree):
    """What only the save knows: class, ascendancy, weapon set points and the attribute picked on each attribute point."""
    blank = {"class": None, "ascendancy": None, "sets": {}, "chosen": {}, "version": None}
    if not text:
        return blank
    try:
        root = ElementTree.fromstring(core.decode_pob(text))
    except ElementTree.ParseError as error:
        raise core.BuildError("That Path of Building file is damaged.") from error
    box = root.find("Tree")
    specs = box.findall("Spec") if box is not None else []
    at = box.get("activeSpec") or "1" if specs else ""
    if not at.isdigit() or not 1 <= int(at) <= len(specs):
        return blank
    spec = specs[int(at) - 1]
    found = tree["classes"].get(spec.get("classInternalId"), {"name": None, "ascendancies": {}})
    chosen, override = {}, spec.find("Overrides/AttributeOverride")
    for short, name in ATTRIBUTES.items() if override is not None else []:
        chosen.update(dict.fromkeys((override.get(short.lower() + "Nodes") or "").split(","), name))
    sets = {n: int(x.tag[9:]) for x in spec if re.fullmatch(r"WeaponSet\d", x.tag) for n in (x.get("nodes") or "").split(",")}
    return {"class": found["name"], "ascendancy": found["ascendancies"].get(spec.get("ascendancyInternalId"), {}).get("name"),
            "sets": sets, "chosen": chosen, "version": spec.get("treeVersion")}


def passive_view(plan, mine, tree, save_text=None):
    """Compare the points a character has with the ones a plan wants. `save_text` adds what only the save knows.
    `plan["weapon_sets"]` may map a point's id to the weapon set (1 or 2) the plan takes it in."""
    nodes, near, spec = tree["nodes"], tree["near"], read_spec(save_text, tree)

    def known(entry):
        listing = list(dict.fromkeys(entry.get("passives") or []))
        return [tree["by_key"][x] for x in listing if x in tree["by_key"]], sum(x not in tree["by_key"] for x in listing)

    (wanted, lost), (have, gone) = known(plan), known(mine)
    base = {a["name"]: a["base"] for c in tree["classes"].values() for a in c["ascendancies"].values()}
    class_of = {a["name"]: c["name"] for c in tree["classes"].values() for a in c["ascendancies"].values()}

    def ascendancy(points):
        return next((nodes[x]["ascendancy"] for x in points if nodes[x]["ascendancy"]), None)

    my_asc, plan_asc = spec["ascendancy"] or ascendancy(have), ascendancy(wanted)
    my_class = spec["class"] or class_of.get(my_asc) or class_of.get(plan_asc)
    starts = [k for k, n in nodes.items() if n["starts"]]

    def start_of(name, points):
        return next((k for k in starts if name in nodes[k]["starts"]), None) or \
            next((k for k in starts if near[k] & set(points)), None)

    start = start_of(my_class, have) or start_of(None, wanted)
    plan_start = start if start and near[start] & set(wanted) else start_of(class_of.get(plan_asc), wanted) or start
    asc_start = next((k for k, n in nodes.items() if n["kind"] == "start" and n["ascendancy"]
                      and n["ascendancy"] == base.get(my_asc or plan_asc)), None)
    roots = [x for x in (start, asc_start) if x]
    weapon_sets = plan.get("weapon_sets") or {}
    sets = {x: spec["sets"].get(x, 0) for x in have}
    modes = {x: weapon_sets[nodes[x]["key"]] for x in wanted if weapon_sets.get(nodes[x]["key"])}

    def real(x):
        return nodes[x]["kind"] != "start" and not nodes[x]["free"]

    def spends(x):  # the pick inside a multiple choice point costs nothing extra
        return real(x) and not nodes[x]["pick"]

    def main(x):
        return not nodes[x]["ascendancy"]

    def show(x, **more):
        n, pick = nodes[x], spec["chosen"].get(x)
        version = n["options"].get(my_asc) or n["options"].get(my_class) or {}
        if n["kind"] == "attribute" and pick:
            version = {"name": f"Attribute: {pick}", "stats": [f"+{PER_NODE} to {pick}"]}
        return {"id": x, "name": version.get("name") or n["name"], "kind": n["kind"],
                "stats": stat_lines(version) or n["stats"], **more}

    planned, taken = [x for x in wanted if real(x)], [x for x in have if real(x)]
    plan_main, plan_side = [x for x in planned if main(x)], [x for x in planned if not main(x)]
    # A taken point keeps its weapon set only when the plan says it wants one there.
    owned = {**{x: sets[x] if modes.get(x) else 0 for x in have if main(x)}, **({start: 0} if start else {})}
    first_owned = dict(owned)
    if plan_start != start:  # nobody walks across the whole tree, so show how a new character of that class would go
        owned = {plan_start: 0}
    todo = {x: None for x in plan_main if x not in owned}
    by_plan = bool(start) and in_walking_order(near, plan_start, plan_main)
    big = {k for k, n in nodes.items() if n["kind"] in BIG}
    left = dict(todo)

    def enter(x):
        return main(x) and real(x) and not nodes[x]["variant"] and all(y in owned for y in nodes[x]["locked"])

    steps, bridges = arrange(near, owned, left, big, by_plan, modes=modes), set()
    while left and owned:  # what is left is not joined to the rest, so walk there through points the plan does not list
        cost, before = reach(near, owned, lambda x: x in left or enter(x), lambda x: 1 if x in left else 1000, modes)
        islands = [x for x in left if x in cost and (x not in big or near[x] & left.keys())]
        if not islands:
            break
        path = path_to(min(islands, key=cost.get), before)
        bridges.update(x for x in path if x not in left)
        for x in path:
            owned[x] = modes.get(x, 0)
            left.pop(x, None)
        steps += path + arrange(near, owned, left, big, by_plan, modes=modes)
    cost = reach(near, owned, lambda x: x in left or enter(x), modes=modes)[0] if left else {}
    apart = [show(x, points=cost.get(x)) for x in left]

    same = not plan_asc or not my_asc or base.get(plan_asc) == base.get(my_asc)
    asc_steps = []
    if asc_start and same:
        links = {k: {x for x in v if not main(x)} for k, v in near.items() if not main(k)}
        got = dict.fromkeys([asc_start, *(x for x in have if not main(x)), *(x for x in links[asc_start] if nodes[x]["free"])], 0)
        asc_left = {x: None for x in plan_side if x not in got}
        asc_steps = arrange(links, got, asc_left, big, in_walking_order(links, asc_start, plan_side))

    short = shortages(mine.get("stats") or {}, tree, first_owned, todo, spec["chosen"], enter, modes)
    picks = iter([x["stat"] for x in short for _ in range(x["nodes"])] if plan_start == start else [])

    def numbered(points):
        goals, ahead = [], ""
        for x in reversed(points):
            ahead = show(x)["name"] if x in big else ahead
            goals.append(ahead)
        return [show(x, n=i, goal=goal, set=modes.get(x, 0), bridge=x in bridges, points=int(spends(x)),
                     choose=next(picks, "") if nodes[x]["kind"] == "attribute" else "")
                for i, (x, goal) in enumerate(zip(points, reversed(goals)), 1)]

    far = reach(near, first_owned, enter, lambda x: int(spends(x)), modes)[0]
    off = [x for x in taken if x not in planned]
    refund = peel(near, roots, set(have), off)
    per_set = {str(s): sum(sets[x] == s for x in taken) for s in (1, 2)}
    used, asc_used = (sum(spends(x) for x in taken if main(x) is side) for side in (True, False))
    state = dict.fromkeys(todo, "later")
    for points in (steps, asc_steps):
        until = next((i for i, x in enumerate(points, 1) if x in big), len(points))
        state.update({x: "next" if i < until else "later" for i, x in enumerate(points)})
    state.update({**dict.fromkeys([*have, *roots], "taken"), **dict.fromkeys(off, "off")})
    number = {x: i for points in (steps, asc_steps) for i, x in enumerate(points, 1)}

    notes = []
    if not start:
        notes.append("The starting class could not be worked out, so no order is shown. Pick a character or a plan with passives.")
    if not same:
        notes.append(f"The plan is for {plan_asc} ({class_of.get(plan_asc)}) and your character is {my_asc} ({my_class}), so its "
                     "ascendancy points are left out.")
    if plan_start != start:
        notes.append(f"The plan starts at {nodes[plan_start]['name']} and your character at {nodes[start]['name']}. "
                     "The order shown is for a new character.")
    if bridges:
        notes.append(f"Parts of the plan are not joined up. Walking there takes {count(len(bridges), 'extra point')} "
                     "that its list does not have. They are marked.")
    if apart:
        sockets = sum(x["kind"] == "socket" for x in apart)
        alone = [x["name"] for x in apart if x["kind"] != "socket"] + [count(sockets, "jewel socket")] * bool(sockets)
        notes.append(f"Left out of the order, because nothing in the plan leads there: {', '.join(alone)}. "
                     "Some guides list points that an item grants, such as an anointed amulet. Check yours first.")
    if lost or gone:
        notes.append(f"Skipped {count(lost + gone, 'point')} that tree {tree['version'].replace('_', '.')} does not have.")
    if spec["version"] and spec["version"] != tree["version"]:
        notes.append("This save was made on another version of the passive tree. Open it in Path of Building and convert it.")

    return {
        "version": tree["version"].replace("_", "."), "class": my_class, "ascendancy": my_asc or plan_asc,
        "order": "plan" if by_plan else "near",
        "order_note": ("In the plan's own order. Its list can be clicked from start to end, so it looks like the order it was "
                       "built in." if by_plan else
                       "Closest notable first. The plan's own list is not in an order you can click, so this one was worked out."),
        "points": {"used": used, "ascendancy": asc_used, "sets": per_set, "spent": used - min(per_set.values()),
                   "planned": sum(map(spends, plan_main)), "planned_ascendancy": sum(map(spends, plan_side)),
                   "on_plan": sum(spends(x) and x in planned for x in taken if main(x)),
                   "left": sum(map(spends, steps)), "left_ascendancy": sum(map(spends, asc_steps))},
        "steps": numbered(steps), "ascendancy_steps": numbered(asc_steps), "apart": apart, "short": short,
        "off_plan": [show(x, loose=loose) for x, loose in refund], "unknown": lost + gone, "notes": notes,
        "map": draw(tree, state, number, show, {my_asc, base.get(my_asc), base.get(plan_asc) if same else None}, bridges, far),
    }


def count(number, word):
    return f"{number} {word}{'' if number == 1 else 's'}"


def shortages(stats, tree, owned, todo, chosen, enter, modes):
    """Attributes below what gear and gems need now, with the nearest attribute points that fix it."""
    nodes, found = tree["nodes"], []
    spare = {name: int(stats.get(short, 0) - stats.get("Req" + short, 0)) for short, name in ATTRIBUTES.items()}
    if min(spare.values()) >= 0:
        return []
    cost = reach(tree["near"], owned, lambda x: x in todo or enter(x), modes=modes)[0]
    close = sorted((x for x in cost if nodes[x]["kind"] == "attribute"), key=lambda x: (cost[x], x not in todo))
    take = dict.fromkeys(close[:1] + [x for x in close if x in todo][:1])
    for short, name in ATTRIBUTES.items():
        missing = -spare[name]
        if missing <= 0:
            continue
        need, change = math.ceil(missing / PER_NODE), []
        for x, other in chosen.items():
            if x in owned and other != name and spare[other] >= PER_NODE and len(change) < need:
                spare[other] -= PER_NODE
                change.append({"id": x, "from": other})
        found.append({"stat": name, "have": int(stats.get(short, 0)), "need": int(stats["Req" + short]), "missing": missing,
                      "nodes": need, "change": change if len(change) == need else [],
                      "take": [{"id": x, "points": cost[x], "on_plan": x in todo} for x in take]})
    return found


def peel(near, starts, have, off):
    """Off plan points in an order they can be refunded, with whether each can go without cutting off another point."""
    result, off = [], list(off)
    while off:
        whole = joined(near, starts, have)
        loose = next((x for x in off if len(joined(near, starts, have - {x})) == len(whole) - (x in whole)), None)
        if loose is None:
            break
        result.append((loose, True))
        off.remove(loose)
        have = have - {loose}
    return result + [(x, False) for x in off]


def draw(tree, state, number, show, ascendancies, bridges, far):
    """Points and links for the page. Other ascendancies and points that are not on the map are left out.
    `far` says how many points away each one is from the character's own tree."""
    nodes = {k: n for k, n in tree["nodes"].items() if k in state or (
        n["ascendancy"] in ascendancies if n["ascendancy"] else tree["near"][k] and not n["locked"])}
    at = {k: i for i, k in enumerate(nodes)}
    return {"nodes": [{**show(k), "x": n["x"], "y": n["y"], "state": state.get(k, "rest"), "n": number.get(k, 0),
                       "bridge": k in bridges, "away": far.get(k), "ascendancy": bool(n["ascendancy"])} for k, n in nodes.items()],
            "links": [[at[a], at[b], *(bend or ())] for a, b, bend in tree["links"] if a in at and b in at]}


# ---------------------------------------------------------------- the atlas

def plain(text):
    """'[Rarity|Rare] Monsters' is shown in game as 'Rare Monsters'."""
    return re.sub(r"\[(?:[^\[\]|]*\|)?([^\[\]|]*)\]", r"\1", text)


TOUGHER = re.compile("|".join((
    r"to maximum Monster Modifiers on Rare", r"^(?!.*Strongbox).*chance (?:of|to have an?) (?:additional )?(?:\w+ )?Modifier",
    r"Monsters? .*\bhave .*Modifiers?\b", r"Boss(?:es)? have .*Modifier", r"Monsters are Empowered", r"Effectiveness", r"Area Level",
    r"more powerful Boss", r"into a Powerful Map Boss", r"may Possess Map Bosses", r"(?:minimum|maximum) empowerment",
    r"Explicit Modifiers on your Waystones", r"replaced by a random Map Boss", r"Corrupts a Rare or Unique Monster",
    r"Alter the difficulty", r"Runic Modifiers to future", r"always Manifest .*Demons", r"add Modifiers to revealed Maps",
    r"Select .*(?:Monster Bonus|bonus for (?:Rare|Magic|Runic))", r"may have up to \d+ Modifiers")), re.I)
MORE = re.compile("|".join((
    r"increased (?:(?:Magic|Rare|number of) )?Monsters?\b(?! Rarity)",
    r"additional (?:\w+ ){0,3}(?:packs?|boss(?:es)?|waves?|Pits?|Monsters?)\b", r"Duplicated", r"in Pairs",
    r"(?:double|increased) Pack Size", r"summon (?:packs|additional|a random)", r"(?:Monster )Packs? .*increased chance",
    r"number of Monster Packs", r"\bInvaded\b", r"Vaal Unique Monster", r"spawn all Monsters", r"spawn \d+% increased Monsters",
    r"chance to be (?:guarded by )?(?:Magic|Rare)\b", r"to contain a Boss", r"Overrun", r"Hive to a nearby",
    r"occupied by the Undead", r"Worshipped by", r"Worshippers to be Magic", r"additional Unique Boss")), re.I)
REWARD = re.compile(r"Rarity of Items|Quantity of|\bdrop|\bfound\b|Reroll|Favours|Tribute", re.I)


def harder(lines):
    """Labels for a point whose text makes monsters tougher or adds more of them. Read from the words, so it can miss one."""
    told = [x for x in lines if not REWARD.search(x)]
    return [label for label, words in (("Tougher monsters", TOUGHER), ("More monsters", MORE)) if any(map(words.search, told))]


def load_atlas(raw):
    """The atlas tree from repoe-fork's Atlas.min.json."""
    try:
        return read_atlas(json.loads(raw))
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
        raise core.BuildError("The atlas tree could not be read. Try again later.") from error


def read_atlas(data):
    nodes, near, links, spot = {}, {}, [], {}
    for group in data["groups"]:
        for p in group["passives"]:
            h, n = str(p["hash"]), data["passives"][str(p["hash"])]
            size = data["orbit_radii"][p["radius"]]
            x, y = place(group["x"], group["y"], size, math.tau * p["position_clockwise"] / data["skills_per_orbit"][p["radius"]])
            lines = [line.strip() for text in n.get("stat_text") or [] for line in plain(text).split("\n") if line.strip()]
            nodes[h] = {"id": h, "name": n.get("name") or "Start", "x": round(x), "y": round(y), "stats": lines,
                        "free": bool(n.get("is_free")), "harder": harder(lines), "group": (n.get("atlas_subtree") or {}).get("id"),
                        "kind": ("start" if n.get("is_atlas_root") else "keystone" if n.get("is_keystone") else
                                 "notable" if n.get("is_notable") else "small")}
            near[h], spot[h] = set(), (group["x"], group["y"], size)
    for group in data["groups"]:
        for p in group["passives"]:
            h = str(p["hash"])
            for other, curve in zip(map(str, p["connections"]), p.get("splines") or [0] * len(p["connections"])):
                if other == h or h in near[other]:
                    continue
                near[h].add(other)
                near[other].add(h)
                a, b, bend = nodes[h], nodes[other], None
                if curve and abs(curve) < len(data["orbit_radii"]):
                    bend = arc((a["x"], a["y"]), (b["x"], b["y"]), math.copysign(data["orbit_radii"][abs(curve)], curve))
                elif not curve and spot[h] == spot[other] and spot[h][2]:
                    bend = round(spot[h][0]), round(spot[h][1]), spot[h][2]
                links.append((h, other, bend))
    return {"nodes": nodes, "near": near, "links": links, "roots": [str(x) for x in data["roots"]]}


def cheapest(near, owned, goals, price):
    """The cheapest set of points that joins every goal to something owned. Proven for a few goals (Dreyfus and Wagner's
    method), nearest goal first for many. Returns the points and whether that is proven."""
    if len(goals) > EXACT:
        have, left = dict(owned), goals
        while left:
            cost, before = reach(near, have, lambda x: True, price)
            left = [x for x in left if x in cost]
            if left:
                have.update(dict.fromkeys(path_to(min(left, key=cost.get), before), 0))
        return have.keys() - owned.keys(), False
    if not goals:
        return set(), True
    full = (1 << len(goals)) - 1
    paid = {x: 0 if x in owned else price(x) for x in near}
    best, back = [{} for _ in range(full + 1)], [{} for _ in range(full + 1)]  # per group of goals: cost at each point, and how
    for group in range(1, full + 1):
        cost, how = best[group], back[group]
        if group & (group - 1) == 0:
            goal = goals[group.bit_length() - 1]
            cost[goal] = paid[goal]
        part = (group - 1) & group
        while part > group - part:
            for x, a in best[part].items():
                b = best[group - part].get(x)
                if b is not None and a + b - paid[x] < cost.get(x, math.inf):
                    cost[x], how[x] = a + b - paid[x], part
            part = (part - 1) & group
        queue = [(c, x) for x, c in cost.items()]
        heapq.heapify(queue)
        while queue:
            c, a = heapq.heappop(queue)
            if c > cost[a]:
                continue
            # Ticked points are paid for, so from any of them you can carry on from every other one.
            for b in near[a] | owned.keys() if a in owned else near[a]:
                if c + paid[b] < cost.get(b, math.inf):
                    cost[b], how[b] = c + paid[b], a
                    heapq.heappush(queue, (c + paid[b], b))
    chosen, todo = set(), [(full, x) for x in owned if x in best[full]][:1]
    while todo:
        group, x = todo.pop()
        chosen.add(x)
        how = back[group].get(x)
        if isinstance(how, int):
            todo += [(how, x), (group - how, x)]
        elif how:
            todo.append((group, how))
    return chosen - owned.keys(), True


def roads(links, firm, owned, nodes, planned):
    """For each point that is not joined to the start: what to take on the way there. A planned point follows the planned
    path. The others go the cheapest way, through planned points when that costs nothing extra."""
    def price(x):
        return 0 if nodes[x]["free"] or x in owned else 1001 if nodes[x]["harder"] else 1000 - (x in planned) * 0.01

    found = {}
    for enter, goals in ((lambda x: True, links), (lambda x: x in planned or x in owned, planned)):
        cost, before = reach(links, firm, enter, price)
        found.update({x: [y for y in path_to(x, before)[:-1] if y not in owned] for x in goals if x in cost})
    return found


def atlas_change(atlas, view, change):
    """One change to the ticks and targets in `view`, made without breaking the rule that ticks are joined to the start.
    `change` lists ids under take, drop, aim or unaim. With `exact`, which undo uses, only the named points are ticked.
    Returns the new lists, what really changed (None for an undo) and a sentence about it."""
    points = {n["id"]: n for t in view["trees"] for n in t["map"]["nodes"] if n["kind"] != "start"}
    asked = {k: change.get(k) or [] for k in ("take", "drop", "aim", "unaim")}
    if any(not isinstance(v, list) or any(not isinstance(x, str) or x not in points for x in v) for v in asked.values()):
        raise core.BuildError("That point is not on the atlas tree. Load the page again.")

    def name(x):
        return points[x]["name"]

    taken, targets, exact, said = view["taken"], view["targets"], bool(change.get("exact")), []
    more = [x for goal in asked["take"] for x in ([] if exact else points[goal]["on_way"]) + [goal]]
    more = [x for x in dict.fromkeys(more) if x not in taken]
    less = [x for x in dict.fromkeys(asked["drop"]) if x in taken]
    after = [x for x in taken if x not in less] + more
    near, roots = atlas["near"], atlas["roots"]
    cut = joined(near, roots, set(taken)) - joined(near, roots, set(after)) - set(less) if less else set()
    if cut:
        more, less, after = [], [], taken
        said.append(f"Nothing changed, because that would cut off {count(len(cut), 'point')} you ticked: {', '.join(sorted(map(name, cut)))}.")
    elif asked["take"] and not more:
        said.append(f"{name(asked['take'][0])} was already taken.")
    elif asked["drop"] and not less:
        said.append(f"{name(asked['drop'][0])} was not ticked.")
    if more:
        way = [x for x in more if x not in asked["take"]]
        goal = next((x for x in asked["take"] if x in more), None)
        said.append(f"Joined {name(asked['take'][0])} to the start with {count(len(way), 'point')}: {', '.join(map(name, way))}." if not goal else
                    f"Took {name(goal)} and {count(len(way), 'point')} on the way: {', '.join(map(name, way))}." if way else
                    f"Took {name(goal)}" + (f" and {len(more) - 1} more." if len(more) > 1 else "."))
    if less:
        said.append(f"Unticked {name(less[0])}" + (f" and {len(less) - 1} more." if len(less) > 1 else "."))
    aims = [x for x in dict.fromkeys(asked["aim"]) if x not in targets]
    gone = [x for x in dict.fromkeys(asked["unaim"]) if x in targets]
    said += [f"{name(x)} is now a target." for x in aims] + [f"{name(x)} is not a target any more." for x in gone]
    return {"taken": after, "targets": [x for x in targets if x not in gone] + aims, "said": " ".join(said),
            "did": None if exact else {"take": more, "drop": less, "aim": aims, "unaim": gone}}


def atlas_view(atlas, taken, targets):
    """Every atlas tree on its own, with what is ticked and the cheapest walkable order to the chosen targets."""
    nodes, near = atlas["nodes"], atlas["near"]
    taken, targets = ([x for x in dict.fromkeys(map(str, y or [])) if x in nodes and nodes[x]["kind"] != "start"]
                      for y in (taken, targets))
    trees = []
    for root in atlas["roots"]:
        inside = joined(near, [root], nodes) | {root}
        owned = {x: 0 for x in [root, *taken] if x in inside}
        goals = [x for x in targets if x in inside and x not in owned]
        links = {x: near[x] for x in inside}
        chosen, exact = cheapest(links, owned, goals, lambda x: 0 if nodes[x]["free"] else 1001 if nodes[x]["harder"] else 1000)
        left = {x: None for x in [*goals, *chosen] if x in chosen}
        order = arrange(links, dict(owned), left, set(goals), price=lambda x: 0 if nodes[x]["free"] else 1)
        number = {x: i for i, x in enumerate(order, 1)}
        ahead = next((i for i, x in enumerate(order, 1) if x in goals), 0)
        steps, goal = [], ""
        for x in reversed(order):
            n, goal = nodes[x], nodes[x]["name"] if x in goals else goal
            steps.insert(0, {"id": x, "n": number[x], "name": n["name"], "kind": n["kind"], "stats": n["stats"],
                             "harder": n["harder"], "goal": goal, "target": x in goals, "points": int(not n["free"])})
        firm = dict.fromkeys(joined(near, [root], owned) | {root}, 0)  # ticks that are joined to the start
        loose = len(owned) - len(firm)
        ways = roads(links, firm, owned, nodes, number)
        holds = {x: [y for y in firm if y not in joined(near, [root], firm.keys() - {x}) and y not in (x, root)]
                 for x in firm if x != root}
        at = {x: i for i, x in enumerate(x for x in nodes if x in inside)}

        def state(x):
            return "taken" if x in owned else "rest" if x not in number else "next" if number[x] <= ahead else "later"

        trees.append({
            "id": root, "name": nodes[root]["group"] or "Main atlas", "steps": steps, "cost": sum(x["points"] for x in steps),
            "exact": exact, "taken": sum(not nodes[x]["free"] for x in owned if x != root),
            "total": sum(not nodes[x]["free"] for x in inside if x != root),
            "notes": [f"{count(loose, 'ticked point')} not joined to the start. Tick the points in between."] if loose else [],
            "map": {"nodes": [{**nodes[x], "n": number.get(x, 0), "target": x in targets, "state": state(x),
                               "on_way": ways.get(x, []), "holds": holds.get(x, []),
                               "away": sum(not nodes[y]["free"] for y in [*ways.get(x, []), x] if y not in owned)} for x in at],
                    "links": [[at[a], at[b], *(bend or ())] for a, b, bend in atlas["links"] if a in at and b in at]}})
    return {"trees": trees, "taken": taken, "targets": targets,
            "unlocks": "How each point is unlocked is not in the data, so it is unknown here. Check it in game."}
