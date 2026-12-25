"""Asks Path of Building 2 what a pasted item would change. Uses the installed copy, without opening its window."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import core
import packaged
import places

HOME = Path(__file__).parent / "pob"
INSTALL = places.find("pob_install")
WINDOWS = os.name == "nt"


def item_copy(item_text):
    """The item as copied in game, or a plain sentence when it is something else."""
    item_text = item_text.strip() if isinstance(item_text, str) else ""
    if "Rarity:" not in item_text or len(item_text) > 20_000:
        raise core.BuildError("Paste a whole item: hover over it in game and press Ctrl + C.")
    return item_text


def check_item(build_text, item_text):
    return calculate("compare.lua", build_text, item_copy(item_text))


def command(script):
    """How to run a script from pob/. Windows uses Path of Building's own LuaJIT. Other systems need their own, untested so far."""
    if WINDOWS and packaged.FROZEN:
        return [sys.executable, packaged.HOST_FLAG, str(HOME / "host.py"), str(INSTALL), str(HOME / script)]
    if WINDOWS:
        return [sys.executable, "-I", str(HOME / "host.py"), str(INSTALL), str(HOME / script)]
    lua = os.environ.get("ROE_LUAJIT") or shutil.which("luajit")
    if not lua:
        raise core.BuildError("Item and gem calculations need LuaJIT, version 2.1 from July 2026 or later. Install the luajit package, "
                              "or set ROE_LUAJIT to where the program is. Everything else works without it.")
    return [lua, str(HOME / script)]


def calculate(script, build_text, item_text=""):
    """Run one of the scripts in pob/ inside the installed Path of Building 2 and return what it worked out."""
    if not (INSTALL / "Launch.lua").exists():
        raise core.BuildError("Path of Building 2 is not installed, and this needs its calculator.")
    run = command(script)
    with tempfile.TemporaryDirectory() as folder:
        build, item, out = (Path(folder) / n for n in ("build.xml", "item.txt", "out.json"))
        build.write_text(core.decode_pob(build_text), encoding="utf-8")
        item.write_text(item_text, encoding="utf-8")
        env = {**os.environ, "ROE_HOME": HOME.as_posix(), "ROE_BUILD": str(build), "ROE_ITEM": str(item), "ROE_OUT": str(out)}
        try:
            done = subprocess.run(run, cwd=None if WINDOWS else INSTALL, env=env, capture_output=True, timeout=90)
        except subprocess.TimeoutExpired as error:
            raise core.BuildError("Path of Building took too long. Try again.") from error
        except OSError as error:
            raise core.BuildError(f"{run[0]} could not be started: {error.strerror}.") from error
        if not out.exists():
            problem = done.stderr.decode(errors="replace")[-300:]
            if "'=' expected near" in problem:  # Path of Building uses +=, which LuaJIT only has since July 2026
                raise core.BuildError("This LuaJIT is too old for this version of Path of Building. It needs one from July 2026 or later.")
            raise core.BuildError("Path of Building could not start its calculator: " + problem)
        result = json.loads(out.read_text(encoding="utf-8", errors="replace"))
    if result.get("error"):
        raise core.BuildError(result["error"])
    return result


# How much a full swing in each area counts, and how big a total is a real difference. Judgement calls: tune freely.
WEIGHT = {"damage": 25, "bulk": 25, "casting": 15, "element": 5, "chaos": 3}
CLOSE = 1.0
SPARE = "Spirit to spare"


def change(before, after, cap=1.0):
    """Relative change, limited so one huge swing cannot hide everything else."""
    return max(-cap, min(cap, (after - before) / before)) if before else 0


def verdict(slot, weights=WEIGHT):
    """Is the pasted item better than the worn one for this build? Resistances count at the endgame penalty, up to 75%.
    weights: how much each area counts, like WEIGHT, plus armour, evasion and spirit. One that is missing counts for nothing."""
    weight = {**dict.fromkeys((*WEIGHT, "armour", "evasion", "spirit"), 0), **weights}
    if slot.get("flask"):
        old, new = slot["flask"]["before"], slot["flask"]["after"]
        if not old:
            return {"call": "better", "gains": ["that slot is empty"], "costs": []}
        parts = {"recovery per use": 10 * change(old["total"], new["total"])}
        if old.get("refill") and new.get("refill"):
            parts["recovery over time"] = 10 * change(old["total"] / old["refill"], new["total"] / new["refill"])
    else:
        b, a = slot["before"], slot["after"]
        bulk = [x.get("Life", 0) + x.get("EnergyShield", 0) for x in (b, a)]
        parts = {"life and energy shield": weight["bulk"] * change(*bulk),
                 "armour": weight["armour"] * change(b.get("Armour", 0), a.get("Armour", 0)),
                 "evasion": weight["evasion"] * change(b.get("Evasion", 0), a.get("Evasion", 0)),
                 # 100 Spirit, about what the whole campaign gives, counts in full.
                 SPARE: weight["spirit"] * max(-1, min(1, (a.get("SpiritUnreserved", 0) - b.get("SpiritUnreserved", 0)) / 100)),
                 "chaos resistance": weight["chaos"] * (min(75, a.get("ChaosResist", 0)) - min(75, b.get("ChaosResist", 0))) / 75}
        for kind in ("Fire", "Cold", "Lightning"):
            before, after = (min(75, x) for x in slot["acts"][-1][f"{kind}Resist"])
            parts[f"{kind.lower()} resistance"] = weight["element"] * (after - before) / 75
        if slot["skills"]:
            main = max(slot["skills"], key=lambda s: s["dps"][0])
            parts[f"{main['name']} damage"] = weight["damage"] * change(*main["dps"])
            # Mana drained per second, net of regen. Less drain means longer casting.
            drain = [max(1, use - x.get("ManaRegenRecovery", 0)) for use, x in zip(main["perSecond"], (b, a))]
            seconds = [x.get("Mana", 0) / d for x, d in zip((b, a), drain)]
            parts["casting time before mana runs out"] = weight["casting"] * change(*seconds)
    score = sum(parts.values())
    ranked = sorted(parts, key=lambda name: -abs(parts[name]))
    out = {"call": "better" if score >= CLOSE else "worse" if score <= -CLOSE else "same",
           "gains": [n for n in ranked if parts[n] > 0.05], "costs": [n for n in ranked if parts[n] < -0.05]}
    if not slot.get("flask") and slot["after"].get("SpiritUnreserved", 0) < min(0, slot["before"].get("SpiritUnreserved", 0)):
        out["call"] = "worse"
        out["costs"] = ["Spirit, so a skill would switch off"] + [x for x in out["costs"] if x != SPARE]
    return out


def plan_match(plan, mine, result):
    """Adds how well the worn and the pasted item match the plan, per slot."""
    item = core.parse_pob_item(result.pop("raw"))
    for slot in result["slots"]:
        key = core.SLOT_FROM_POB[slot["slot"]]
        for when, gear in (("match_before", mine["gear"]), ("match_after", {**mine["gear"], key: item})):
            rows = core.compare_gear(plan, {**mine, "gear": gear})[1]
            slot[when] = next((r["score"] for r in rows if r["slot"] == key), None)
    return result
