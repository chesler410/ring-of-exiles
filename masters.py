"""The atlas masters: what each row offers, and which passives the player planned or took.
The game data tables this tool uses do not list them, so the names come from a guide and the effects are in our own words."""
import core

SOURCE = {"name": "games.gg", "read": "2026-12-22",
          "link": "https://games.gg/path-of-exile-2/guides/path-of-exile-2-all-atlas-masters-passives/"}
MARKS = ("planned", "taken")
TOUGH, MORE = "Tougher monsters", "More monsters"
# Each passive: name, effect, then a warning where it makes your maps harder.
MASTERS = {
    "Hilda": ("Hunting. Visit her campsite, then hunt the Great Beasts she marks.", (
        (("Breeding Season", "15% increased rare monsters, and they are more likely to have extra modifiers.", TOUGH, MORE),
         ("Mighty Prey", "Map bosses have a 25% chance to become Powerful Map Bosses.", TOUGH),
         ("Contagious Carrion", "An essence can jump to a unique monster when the monster holding it dies.", TOUGH)),
        (("Dangerous Game", "Rogue Exiles have a 20% chance to flee to a nearby map and upgrade their gear.", TOUGH),
         ("Soul Eaters", "The map boss grows stronger with the monsters you kill in the map.", TOUGH),
         ("Will of the Draiocht", "Azmeri Spirits cannot possess rare monsters.")),
        (("Call of the Spirits", "Possessed unique monsters can release spirits when they die."),
         ("Ancient Inscriptions", "Tablet modifiers are stronger for each type of tablet that affects the map."),
         ("Lethal Adaptation", "Unique monsters with modifiers have 40% increased effectiveness.", TOUGH)),
        (("Patient Battue", "25% chance that a rare monster is replaced by a random map boss, and 5% for three more.", TOUGH),
         ("Gutting and Skinning", "A small chance of an extra unique item from pinnacle bosses and unique monsters."),
         ("Claimed Territories", "Overlord's Influence and Overlord's Domain have a 45% chance to add twice as much content.")))),
    "Jado": ("Spycraft. Complete an Anomaly map, then help him track down artefacts.", (
        (("Trove Seekers", "100% increased rare chests, and strongboxes are twice as likely to be unique."),
         ("In The Wrong Hands", "Powerful Map Bosses drop one more unique item."),
         ("Unexpected Missions", "Corrupted waystones open maps with one more random modifier.", TOUGH)),
        (("Unforeseen Threats", "5% chance to reveal a nearby Anomaly map when you finish a map."),
         ("Mysterious Gifts", "Rare strongbox monsters and unique monsters can drop a Cryptic Key."),
         ("Secrets of the Azmeri", "Killing a possessed monster lets its spirit possess you for a while.")),
        (("Partial Translations", "Tablet modifiers are 0% to 40% stronger, at random."),
         ("Stolen Relics", "Unique strongboxes can hold a Twilight Reliquary Key."),
         ("Long Days", "20% more chance of random extra content.")),
        (("Keen Appraisal", "50% increased exceptional items found."),
         ("Untold Histories", "More lineage supports, but pinnacle bosses take 35% less damage.", TOUGH),
         ("Ancient Activations", "Powerful Map Bosses have a 5% chance to add an Ancient Modifier to a nearby map.")))),
    "Doryani": ("Science. Clear a Corrupted Nexus, then cleanse more Corruption.", (
        (("Stitch the Flesh", "One more revival in your maps, up to 6."),
         ("Archaic Corruption", "Monsters released from essences are corrupted. 13% chance to corrupt an essence one more time.", TOUGH),
         ("Evolutionary Pressure", "More item rarity, but stronger monsters, for each modifier on the map.", TOUGH)),
        (("Improved Calibration", "Prefixes or suffixes on your waystones have 25% more effect.", TOUGH),
         ("Disengaged Safeties", "Your maps are irradiated.", TOUGH),
         ("Careful Procurement", "Packs of magic monsters have a 35% chance of one more modifier.", TOUGH)),
        (("Volatile Connection", "15% chance that an area is cleansed or corrupted."),
         ("Mechanical Guardians", "Most strongboxes are guarded by a Construct that wakes when you open them.", TOUGH),
         ("Hidden Patterns", "10% chance to open up nearby maps when you finish a map.")),
        (("Dam the River", "Spirits can influence rare monsters, and only possess at full empowerment.", TOUGH),
         ("Remnants of Greatness", "Map bosses have a 20% chance to guard a Terraformer that changes nearby biomes."),
         ("Head of the Snake", "More uniques from pinnacle bosses, but you cannot revive in those fights.", TOUGH)))),
}


def row_of(who, name):
    """The names that share a row with this passive."""
    rows = MASTERS[who][1] if isinstance(who, str) and who in MASTERS else ()
    for row in rows:
        names = [p[0] for p in row]
        if name in names:
            return names
    raise core.BuildError("That master does not have that passive. Load the page again.")


def change(kept, body):
    """What to keep after one press on the page. A row holds one planned and one taken passive. `on` says what the press is
    meant to do, so a page that is behind never does the opposite. Without it a press flips the mark."""
    known = {p[0] for _, rows in MASTERS.values() for row in rows for p in row}
    now = {k: [x for x in kept.get(k) or [] if x in known] for k in MARKS}
    now["active"] = kept.get("active") if kept.get("active") in list(MASTERS) else ""
    if "active" in body:
        if body["active"] not in ["", *MASTERS]:
            raise core.BuildError("There is no atlas master called that.")
        now["active"] = body["active"]
    if "passive" in body:
        name, mark = body["passive"], body.get("mark")
        if mark not in MARKS:
            raise core.BuildError("A passive can only be planned or taken.")
        row = row_of(body.get("master"), name)
        on = body["on"] if "on" in body else name not in now[mark]
        now[mark] = [x for x in now[mark] if x not in (row if on else [name])] + ([name] if on else [])
    return now


def view(kept):
    def show(p):
        return {"name": p[0], "effect": p[1], "harder": list(p[2:]), **{k: p[0] in (kept.get(k) or []) for k in MARKS}}
    return {"active": kept.get("active") or "", "source": SOURCE,
            "masters": [{"name": who, "about": about, "rows": [[show(p) for p in row] for row in rows]}
                        for who, (about, rows) in MASTERS.items()]}
