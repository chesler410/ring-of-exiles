"""Turns Path of Building's numbers for each skill gem into advice: level it, leave it, or wait."""
import re

import item_check

MINOR = 0.01  # changes under 1% are noise
COSTLY = 0.5  # a level jump that raises the mana cost by more than this is a choice, not a free upgrade


def gain(before, after):
    return (after - before) / before if before else 0


def changed_lines(text):
    """Pairs of gem text that differ between two levels, such as a curse's level limit. Base damage is left out."""
    before, after = text
    if len(before) != len(after):
        return []
    pairs = dict.fromkeys((a, b) for a, b in zip(before, after) if a != b and not re.match(r"Deals [\d.]+ to ", a))
    return [{"before": a, "after": b} for a, b in pairs]


def advise(skill, character, strongest):
    """One row for the page. The damage figures treat each skill alone, cast without a break."""
    now, top, following = skill["now"], skill.get("atTop"), skill.get("following")
    row = {"name": skill["name"], "level": skill["level"], "top": skill["top"], "quality": skill["quality"], "from_item": skill["fromItem"],
           "dps": 0 if skill["helper"] else now["dps"], "share": 0 if skill["helper"] else now["dps"] / skill["best"] if skill["best"] else 0,
           "cost": now["cost"], "gains": [], "lines": [], "helps": 0, "call": "wait"}
    if skill.get("without"):
        row["helps"] = gain(skill["without"]["best"], skill["best"])
    if top:
        own, best, cost = gain(now["dps"], top["dps"]), gain(skill["best"], top["best"]), gain(now["cost"], top["cost"])
        row["lines"] = changed_lines(skill.get("text") or [[], []])
        if row["share"] >= MINOR and own >= MINOR:
            row["gains"].append(f"{own:+.0%} damage")
        if skill["name"] != strongest and best >= MINOR / 2:
            row["gains"].append(f"{best:+.1%} {strongest} damage")
        if cost >= MINOR:
            row["gains"].append(f"mana cost {now['cost']:.0f} to {top['cost']:.0f}")
        helps = row["gains"] or row["lines"]
        row["call"] = "low" if not helps else "choice" if cost > COSTLY and row["share"] < 0.05 else "level"
    if following:
        missing = following["missing"] if isinstance(following["missing"], list) else []
        if following["needs"] > character:
            row["next"] = f"Gem level {skill['top'] + 1} needs character level {following['needs']}."
        elif missing:
            row["next"] = f"Gem level {skill['top'] + 1} needs {' and '.join(missing)}."
    row["supports"] = []
    for support in skill["supports"] if isinstance(skill["supports"], list) else []:
        without = support["without"]
        row["supports"].append({"name": support["name"], "own": gain(without["dps"], now["dps"]) if row["dps"] else 0,
                                "best": gain(without["best"], skill["best"]), "mana": gain(without["perSecond"], now["perSecond"])})
    return row


def report(build_text):
    result = item_check.calculate("gems.lua", build_text)
    rows = [advise(s, result["character"], result["best"]) for s in result["skills"]]
    rows.sort(key=lambda r: (-r["share"], -r["helps"]))
    return {"strongest": result["best"], "character": result["character"], "rows": rows}
