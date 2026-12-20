"""Builds searches for the official trade site. It only writes links: it never reads listings, signs in or buys.

Stat ids come from the copy of the trade site's stat list that Path of Building 2 installs.
"""
import base64
import gzip
import json
import re
import urllib.parse
from functools import lru_cache

import core
import item_check

SITE = "https://www.pathofexile.com/trade2/search/"
CATEGORY = {
    "Staff": "weapon.staff", "Wand": "weapon.wand", "Focus": "armour.focus", "Helmet": "armour.helmet",
    "Body Armour": "armour.chest", "Gloves": "armour.gloves", "Boots": "armour.boots", "Amulet": "accessory.amulet",
    "Ring": "accessory.ring", "Belt": "accessory.belt",
    # The rest are the ids Path of Building 2 uses for its own trade searches.
    "Warstaff": "weapon.warstaff", "Sceptre": "weapon.sceptre", "Bow": "weapon.bow", "Crossbow": "weapon.crossbow",
    "Quiver": "armour.quiver", "Spear": "weapon.spear", "Dagger": "weapon.dagger", "Talisman": "weapon.talisman",
    "One Hand Mace": "weapon.onemace", "Two Hand Mace": "weapon.twomace", "One Hand Sword": "weapon.onesword",
    "Two Hand Sword": "weapon.twosword", "Buckler": "armour.buckler", "Targe": "armour.shield",
    "CrestShield": "armour.shield", "TowerShield": "armour.shield", "TrapTool": "weapon.trap",
}
# The plan lists endgame rolls, so ask for a share of them, on this many modifiers.
STRICT = {"easy": (0.4, 2), "normal": (0.4, 3), "strict": (0.65, 3)}
RESIST_MIN = 20
PSEUDO = {f"#% to {kind} resistance": f"pseudo.pseudo_total_{kind}_resistance" for kind in ("fire", "cold", "lightning", "chaos")}
PSEUDO["#% to all elemental resistances"] = "pseudo.pseudo_total_all_elemental_resistances"


def stat_key(text):
    return core.mod_kind(text).replace("+", "")


@lru_cache(maxsize=1)
def stat_ids():
    stats = item_check.INSTALL / "Data" / "TradeSiteStats.lua"
    if not stats.exists():
        raise core.BuildError("Path of Building 2 is not installed, and its trade stat list is needed for this.")
    found = re.findall(r'\["id"\] = "(explicit\.[^"]+)",\s*\["text"\] = "([^"]*)"', stats.read_text(encoding="utf-8"))
    ids = {}
    for number, text in found:
        ids.setdefault(text.replace("+", "").strip().lower(), number)
    return ids


def wanted_stats(mods, local, ids, share):
    """Trade filters for the modifiers the trade site knows. Damage ranges and base-only lines are skipped."""
    out = []
    for kind, amount in core.mod_totals([m for m in mods if not m.startswith("Bonded:")]).items():
        key = kind.replace("+", "")
        number = PSEUDO.get(key) or (local and ids.get(key + " (local)")) or ids.get(key)
        if number and key.count("#") == 1:
            least = max(1, int(amount * share))
            out.append({"id": number, "min": least, "text": kind.replace("#", str(least), 1)})
    return out


def link(league, category, must, some, count, level=None, budget=None, currency="exalted"):
    def rows(stats):
        return [{"id": s["id"], "value": {"min": s["min"]}} for s in stats]

    filters = {"type_filters": {"filters": {"category": {"option": category}, "rarity": {"option": "nonunique"}}}}
    if level:
        filters["req_filters"] = {"filters": {"lvl": {"max": level}}}
    price = {**({} if currency == "any" else {"option": currency}), **({"max": budget} if budget else {})}
    if price:  # with no currency named, the site reads the limit as its worth in exalted
        filters["trade_filters"] = {"filters": {"price": price}}
    groups = [{"type": "and", "filters": rows(must)}]
    if some:
        groups.append({"type": "count", "value": {"min": min(count, len(some))}, "filters": rows(some)})
    query = {"status": {"option": "securable"}, "stats": groups, "filters": filters}
    packed = base64.urlsafe_b64encode(gzip.compress(json.dumps(query, separators=(",", ":")).encode(), mtime=0)).decode()
    return SITE + urllib.parse.quote(league) + "/" + packed


def weakest_resistance(stats):
    """The elemental resistance furthest under 75% at the endgame penalty, or None."""
    low = min(("Fire", "Cold", "Lightning"), key=lambda k: stats.get(f"{k}Resist", 75))
    return low if stats.get(f"{low}Resist", 75) < 75 else None


def shopping_list(plan, mine, gear, data, league, budget=None, strict="normal", ids=None, currency="exalted"):
    """One search per slot, weakest first, with the total budget split by how much each slot is missing."""
    ids = stat_ids() if ids is None else ids
    share, count = STRICT.get(strict, STRICT["normal"])
    need, rows, seen = weakest_resistance(mine["stats"]), [], set()
    for row in sorted(gear, key=lambda g: g["score"]):
        want = plan["gear"][row["slot"]]
        base = data["bases"].get(want["base"])
        category = CATEGORY.get(base["class"]) if base else None
        if not category or category in seen or want["unique"] or not want["mods"] or row["score"] >= 100:
            continue  # two rings share one search: the weaker one comes first
        some = wanted_stats(want["mods"], not category.startswith("accessory."), ids, share)
        must = []
        if need and not category.startswith("weapon."):
            number = PSEUDO[f"#% to {need.lower()} resistance"]
            must = [{"id": number, "min": RESIST_MIN, "text": f"+{RESIST_MIN}% to {need} resistance in total"}]
            some = [s for s in some if s["id"] != number]
        if not some:
            continue
        seen.add(category)
        rows.append({"slot": row["label"], "have": row["have"], "score": row["score"], "category": category,
                     "must": must, "some": some, "count": min(count, len(some)),
                     "weight": (100 - row["score"]) * (2 if category.startswith("weapon.") else 1)})
    total = sum(r["weight"] for r in rows)
    for row in rows:
        weight = row.pop("weight")
        row["budget"] = max(1, int(budget * weight / total)) if budget else None
        row["url"] = link(league, row["category"], row["must"], row["some"], row["count"], mine["level"], row["budget"],
                          currency)
        row["must"], row["some"] = [s["text"] for s in row["must"]], [s["text"] for s in row["some"]]
    return rows


def similar(raw, slot, league, level, ids=None, currency="exalted"):
    """A search for items like a pasted one: the same kind, most of its modifiers, at 80% of its rolls or better."""
    category = {"Helmet": "armour.helmet", "Body Armour": "armour.chest", "Gloves": "armour.gloves", "Boots": "armour.boots",
                "Amulet": "accessory.amulet", "Ring 1": "accessory.ring", "Ring 2": "accessory.ring",
                "Belt": "accessory.belt"}.get(slot)
    if not category:
        return None
    stats = wanted_stats(core.parse_pob_item(raw)["mods"], category.startswith("armour."), stat_ids() if ids is None else ids, 0.8)
    return link(league, category, [], stats, max(1, len(stats) - 1), level, currency=currency) if stats else None
