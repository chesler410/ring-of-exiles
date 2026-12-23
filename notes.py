"""The player's own notes on a build, kept apart from the file they were written in, so they survive every new export.

Brought over from poe2-build-forge, where they were called a sidecar. A note belongs to what it is written on: a passive and its weapon set, a
gem, or a slot and its place in it. That is worked out the same way in the old file and the new one.
"""
import core


def keyed(rows, name):
    """(key, row as an object) for each row. A second one with the same name gets a number."""
    seen, out = {}, []
    for row in map(core.entry, rows or []):
        key = name(row)
        seen[key] = seen.get(key, 0) + 1
        out.append((key if seen[key] == 1 else f"{key}#{seen[key]}", row))
    return out


def passive(row):
    return row["id"] + (f"@{row['weapon_set']}" if row.get("weapon_set") else "")


def gem(row):
    return core.gem_key(row["id"])


def slots(rows):
    """Some makers number charms and flasks by slot_x, and some leave it at 0 and rely on the order. Both give the same key."""
    count, out = {}, []
    for row in rows or []:
        kind = row["inventory_id"]
        place = row.get("slot_x") or count.get(kind, 0)
        count[kind] = place + 1
        out.append((f"{kind}@{place}" if place else kind, row))
    return out


def places(doc):
    """(key, row) for every place in a build that can hold a note."""
    for key, row in keyed(doc.get("passives"), passive):
        yield f"passive {key}", row
    for key, row in keyed(doc.get("skills"), gem):
        yield f"skill {key}", row
        for inner, support in keyed(row.get("support_skills"), gem):
            yield f"skill {key} support {inner}", support
    for key, row in slots(doc.get("inventory_slots")):
        yield f"slot {key}", row


def take(doc):
    """Every note in a build, by what it is written on."""
    return {key: row["additional_text"] for key, row in places(doc) if isinstance(row.get("additional_text"), str) and row["additional_text"].strip()}


def put(doc, notes, over=False):
    """Write the notes into a build made of objects, above what is there, or in place of it with `over`. Returns the keys that had no place."""
    left = dict(notes)
    for key, row in places(doc):
        note = left.pop(key, None)
        if note is None:
            continue
        there = row.get("additional_text")
        if over or not there:
            row["additional_text"] = note
        elif note not in there:
            row["additional_text"] = f"{note}\n{there}"
    return list(left)
