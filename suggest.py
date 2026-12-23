"""Which supports to put in a character's skills now, for any build and without a plan.

Path of Building's calculator tries every support that fits, on a copy of the save and against an ordinary enemy of the character's own
level (pob/supports.lua). A support whose value it cannot work out gets no number, because 0% would call it useless.
"""
import json

import core
import item_check
import lookup

SOCKETS = 2  # support sockets a new skill gem has. A judgement call: saves do not say how many there are
GAIN = 0.01  # a smaller change in damage is noise
TOP = 5  # the highest tier of support in the data
# Too common to be a link between two skills.
COMMON = set("skill hit damage attack spell strike enemy debuff buff life mana physical fire cold lightning chaos elemental projectile area aoe melee "
             "weapon sword minion ally target critical duration consume channel enemies energy".split()) | {"critical hit"}


def held_tier(held, gems):
    """The highest uncut support level the player has had: that of the best support already in use, else 1."""
    return max([1, *(gems[x]["tier"] for x in held if gems[x]["support"])])


def total(parts):
    return sum(x["dps"] for x in parts)


def judge(tried, base):
    """(gain, note) of one support. The gain is None when the sums cannot show it, and the note says why."""
    before = total(base)
    change = (total(tried["parts"]) - before) / before if before > 0 else None
    missing = [" ".join(x.split()) for x in tried["uncounted"]] if isinstance(tried["uncounted"], list) else []
    if change is not None and abs(change) >= GAIN:
        return round(change, 3), "Part of what it does is not in this number: " + " ".join(missing) if missing else None
    if missing:
        return None, "Path of Building cannot calculate this: " + " ".join(missing)
    return None, "This makes no difference to damage in a plain hit, so its value depends on how you play."


def other_changes(tried, base):
    """What else moved, such as area or chains, from the first part of the skill where it did."""
    out = {}
    for now, was in zip(tried["parts"], base):
        for name, value in (now["other"] or {}).items() if isinstance(now["other"], dict) else ():
            old = was["other"].get(name) if isinstance(was["other"], dict) else None
            if old is not None and abs(value - old) > 1e-6:
                out.setdefault(name, {"before": round(old, 2), "after": round(value, 2)})
    return out


def suggestion(gem, tried, base):
    gain, note = judge(tried, base)
    return {**lookup.card(gem), "gain": gain, "note": note, "cost": 5 if gem.get("colour") in (1, 2, 3) else 0, "changes": other_changes(tried, base),
            "mana": {"before": base[0]["cost"], "after": tried["parts"][0]["cost"]}, "why": lookup.effect_of(gem).get("description")}


def rank(row):
    """Known gains first, best first. Then what cannot be calculated, and what lowers the damage last."""
    return (-(row["gain"] or 0), not row["changes"], row["tier"], row["name"])


def combos(gems):
    """Pairs of the character's own skills where one gives something and the other gets more from it, by the gems' own text."""
    out = []
    words = {lookup.simple(x): x for g in gems for line in g["lines"] for x in lookup.KEYWORD.findall(line)}
    for topic, name in sorted(words.items()):
        if topic in COMMON:
            continue
        roles = [(g, lookup.roles_of(g, topic)) for g in gems]
        for first, a in roles:
            for then, b in roles:
                if first["name"] != then["name"] and "gives" in a and "uses" in b and "gives" not in b:
                    found = {"steps": [first["name"], then["name"]], "through": name, "why": f"{a['gives']} {b['uses']}", "gain": None}
                    if found not in out:  # a skill can be in the save twice
                        out.append(found)
    return out


def now(build_text, add=(), tier=None, sockets=SOCKETS, mine=None, plan=None):
    """Picks for every skill in the save, and for skills in `add`, names of gems the player got since.
    `tier` is the highest uncut support level the player has. Left out, it is that of the best support already in use."""
    data = lookup.load()
    mine, plan = lookup.own(data, mine, plan)
    gems = {g["id"]: g for g in data["gems"]}
    new = []
    for name in add:
        gem = lookup.one_named(name, data["gems"], False)
        if not gem:
            raise core.BuildError(f"There is no skill called {name}.")
        new.append(gem)
    if tier is None:
        tier = held_tier(mine["gems"] if mine else [], gems)
    if not (isinstance(tier, int) and 1 <= tier <= TOP):
        raise core.BuildError(f"The support level has to be a number from 1 to {TOP}.")
    if not (isinstance(sockets, int) and 1 <= sockets <= 5):
        raise core.BuildError("A skill has 1 to 5 support sockets.")
    have = set(mine["gems"]) if mine else set()
    wanted = {"tier": tier, "sockets": sockets, "gain": GAIN, "add": [{"id": g["id"], "level": max(1, g["tier"])} for g in new if g["id"] not in have]}
    result = item_check.calculate("supports.lua", build_text, json.dumps(wanted))
    skills, own = [], []
    for skill in result["skills"]:
        gem = gems.get(skill.get("id"))
        if not gem:
            continue
        own.append(gem)
        if skill["from_item"]:
            continue
        rows = {x["id"]: suggestion(gems[x["id"]], x, skill["parts"]) for x in skill["tries"] if x["id"] in gems}
        # The gain of a second pick counts with the first one in, so it can differ from trying it alone.
        picks = [{**rows[x["id"]], "gain": round(x["gain"], 3), "mana": {"before": x["before"], "after": x["after"]}} for x in skill["picks"]]
        chosen = {x["id"] for x in picks}
        skills.append({"id": gem["id"], "name": gem["name"], "level": skill["level"], "added": skill["added"], "has": [gems[x]["name"] for x in skill["supports"] if x in gems],
                       "free_sockets": skill["open"], "uses_from_full": int(result["mana"] // skill["parts"][0]["cost"]) if skill["parts"][0]["cost"] else None,
                       "parts": [{"label": p["label"], "dps": round(p["dps"], 1)} for p in skill["parts"]],
                       "picks": picks, "more": sorted((r for i, r in rows.items() if i not in chosen), key=rank)})
    lookup.label([x for s in skills for x in [s, *s["picks"], *s["more"]]], gems, mine, plan)
    say = "First picks. " + " ".join(f"{s['name']}: {s['picks'][0]['name']}." for s in skills if s["picks"]) if any(s["picks"] for s in skills) \
        else "No free socket can be filled with a gain that can be calculated." if skills else "This save has no skills to put supports in."
    return {**lookup.frame("now", "What to put in your skills now", say, data, mine or {"level": result["character"]}), "skills": skills, "combos": combos(own),
            "attributes": {"used": result["used"], "have": {k: round(result[k]) for k in ("str", "dex", "int")}}, "mana": round(result["mana"]),
            "support_level": tier, "sockets_assumed": sockets, "enemy_level": result["enemy"], "tried": result["tried"]}
