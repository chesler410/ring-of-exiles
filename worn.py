"""Items put on since the last Path of Building save. They go on a copy of the save, which itself never changes.

An entry is {"slot": Path of Building's slot name, "item": text copied in game, "when": seconds since 1970}.
Whoever calls this keeps the list. Every function returns a new one.
"""
import json

import core
import item_check

# Weapon 1 comes first, because what fits in the off hand depends on it. Swapped weapons and jewels are not covered.
SLOTS = ("Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt",
         "Flask 1", "Flask 2", "Charm 1", "Charm 2", "Charm 3")


def add(entries, slot, item, when):
    """Wear an item. It replaces an earlier one in the same slot."""
    if slot not in SLOTS:
        raise core.BuildError("Pick the slot you wear it in.")
    item = item_check.item_copy(item)
    if "Unidentified" in (line.strip() for line in item.splitlines()):
        raise core.BuildError("Identify the item first, then copy it again.")
    return remove(entries, slot) + [{"slot": slot, "item": item, "when": when}]


def remove(entries, slot=None):
    """Undo one slot, or everything."""
    return [x for x in entries if slot and x["slot"] != slot]


def current(entries, saved_at):
    """The entries that still count. A save made at the same time or later already has the truth, so it wins."""
    return [x for x in entries if x["when"] > saved_at]


def apply(save_text, entries):
    """The build with every entry worn, and its new totals. One Path of Building run, about 3 seconds."""
    if not entries:
        return save_text, {}
    items = [{"slot": x["slot"], "item": x["item"]} for x in sorted(entries, key=lambda x: SLOTS.index(x["slot"]))]
    result = item_check.calculate("wear.lua", save_text, json.dumps(items))
    return result["xml"], result["stats"]
