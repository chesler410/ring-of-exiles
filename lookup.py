"""Answers plain questions about skill and support gems from the game data in the installed Path of Building 2.

There is no AI here. Words are matched with gem names and the gems' own text, and supports are checked with the same type rules
Path of Building uses. If nothing matches, the answer says so.
Path of Building reads its own files once (pob/lookup.lua, some seconds), and the result is kept in cache/ until those files change.
"""
import difflib
import hashlib
import json
import re
import threading
import time
from collections import Counter
from pathlib import Path

import core
import packaged
import item_check

CACHE = packaged.data_folder() / "gem-lookup.json"
LOCK = threading.Lock()
KEPT = {}  # the data in memory, with the state of the files it came from
NOTHING = "Nothing in the gem data matches that. It covers skills and supports, not passives, items or monsters."

HOW = {"uncut": "Made from an uncut gem", "item": "Comes from an item", "passive": "Comes from a passive", "lineage": "A lineage support, not made from an uncut gem",
       "legacy": "Only exists in Standard", "unknown": "The data does not say how to get it"}
WEAPONS = {"sword": ["One Hand Sword", "Two Hand Sword"], "mace": ["One Hand Mace", "Two Hand Mace"], "axe": ["One Hand Axe", "Two Hand Axe"],
           "quarterstaff": ["Staff"], "warstaff": ["Staff"], "unarmed": ["None"],
           **{x.lower(): [x] for x in ("Bow", "Crossbow", "Spear", "Dagger", "Claw", "Flail", "Talisman", "One Hand Sword", "Two Hand Sword",
                                       "One Hand Mace", "Two Hand Mace", "One Hand Axe", "Two Hand Axe")}}
TAGS = {"aoe": "area", "str": "strength", "dex": "dexterity", "int": "intelligence", "channeling": "channelling"}
FILLER = set("a an the any all i me my can could do does use used using usable have get for with that which what are is of at and in on me show list find "
             "gem please there available".split())

# How a sentence talks about something. The nearest of these words before the topic decides, so "Consumes Parried to grant you a
# Frenzy Charge" gives Frenzy Charges. The sentence is always returned with it, so a reader can judge.
CUES = [("gives", r"grant(?:s|ing)?|gain(?:s|ing|ed)?|generat(?:e|es|ing|ed)|places?|placing|enter(?:s|ing)?|gives?|giving|creat(?:e|es|ing)|"
                  r"provid(?:e|es|ing)|inflict(?:s|ing)?|appl(?:y|ies|ying)|caus(?:e|es|ing)|summons?|leav(?:e|es|ing)"),
        ("uses", r"consum(?:e|es|ed|ing)|expend(?:s|ed|ing)?|spend(?:s|ing)?|us(?:e|ed|ing) (?:this skill )?(?:from|in|while)|from|while|requires?|per|"
                 r"for each|if you have|when(?:ever)? (?:you|they)|against|bypass\w*|removes?|detonat\w+|charges|hitting an?")]
CUE = re.compile("|".join(rf"\b(?P<{name}>{words})\b" for name, words in CUES))
TRIGGER = re.compile(r"\b(?:when|whenever|while|if|after|on)(?: \w+){0,3} $")  # "when you gain it" is about having it, not giving it
KEYWORD = re.compile(r"(?<=[a-z,] )[A-Z][a-z]+(?: [A-Z][a-z]+)*")  # the game writes its own terms with capitals, such as Ready Stance
ATTRIBUTES = {"str": "Strength", "dex": "Dexterity", "int": "Intelligence"}
# What a support is for, from the words in its own text.
PURPOSE = {"damage": r"\bdamage\b", "speed": r"\bspeed\b|cooldown", "area": r"area of effect|\bradius\b", "life": r"\blife\b|\bleech", "mana": r"\bmana\b|\bcosts?\b"}
ROLES = ("gives", "uses", "works", "mentions")  # "works" is a support for skills that give or use it


# ---------------------------------------------------------------- loading

def files():
    data = item_check.INSTALL / "Data"
    return [item_check.INSTALL / "manifest.xml", data / "Gems.lua", *sorted((data / "Skills").glob("*.lua")),
            *sorted((data / "StatDescriptions").glob("*.lua")), item_check.HOME / "lookup.lua"]


def state():
    """Changes when Path of Building updates its data."""
    found = [(p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in files() if p.is_file()]
    return hashlib.sha256(json.dumps([str(item_check.INSTALL), found]).encode()).hexdigest()


def source():
    """Which data this is and how old, for showing next to an answer."""
    def first(name, pattern):
        try:
            with (item_check.INSTALL / name).open(encoding="utf-8", errors="replace") as handle:
                found = re.search(pattern, handle.read(2000))
        except OSError:
            return None
        return found and found[1]
    released = first("changelog.txt", r"VERSION\[\w*\]\[(\d{4}/\d\d/\d\d)\]")
    gems = item_check.INSTALL / "Data" / "Gems.lua"
    return {"name": "Path of Building 2", "version": first("manifest.xml", r'<Version[^>]* number="([^"]+)"'),
            "released": released and released.replace("/", "-"),
            "data_changed": time.strftime("%Y-%m-%d", time.localtime(gems.stat().st_mtime)) if gems.is_file() else None}


def load():
    """{"gems": [...], "source": {...}}. Asks Path of Building only when its files changed."""
    if not (item_check.INSTALL / "Launch.lua").exists():
        raise core.BuildError("Path of Building 2 is not installed, and gem answers come from its data.")
    with LOCK:
        now = state()
        if KEPT.get("state") == now:
            return KEPT
        try:
            kept = json.loads(CACHE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        if kept.get("state") != now:
            kept = {"state": now, "source": source(), "gems": item_check.calculate("lookup.lua", "<PathOfBuilding2/>")["gems"]}
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps(kept), encoding="utf-8")
        KEPT.clear()
        KEPT.update(prepare(kept))
        return KEPT


def prepare(kept):
    """Adds what searching needs: a clean name, how to get the gem, and its sentences."""
    for gem in kept["gems"]:
        gem["name"] = re.sub(r":? ?\{0\}", "", gem["name"]).strip()
        gem["how"] = next((how for how, on in (("legacy", gem["legacy"]), ("lineage", gem["lineage"]), ("item", gem["from_item"]),
                                               ("passive", gem["from_tree"]), ("uncut", gem["tier"])) if on), "unknown")
        lines = []
        for effect in gem["effects"]:
            lines += re.split(r"(?<=[.!?])\s+", effect.get("description") or "")
            lines += [" ".join(x.split()) for part in effect["parts"] for x in (part["text"] or [[]])[0]]
        gem["lines"] = list(dict.fromkeys(x for x in lines if x))
    kept["gems"].sort(key=order)
    kept["keywords"] = [x for x, n in Counter(x for g in kept["gems"] for x in {y for z in g["lines"] for y in KEYWORD.findall(z)}).items() if n > 1]
    return kept


def order(gem):
    """What a player can make first, skills before supports."""
    return (gem["how"] != "uncut", gem["support"], gem["tier"], gem["name"])


# ---------------------------------------------------------------- the support rules

def terms(expression):
    """A postfix list of types as separate conditions, any of which is enough. Each is (function, words)."""
    stack = []
    for word in expression:
        if word in ("AND", "OR") and len(stack) > 1:
            (b, second), (a, first) = stack.pop(), stack.pop()
            both = word == "AND"
            stack.append(((lambda t, a=a, b=b: a(t) and b(t)) if both else (lambda t, a=a, b=b: a(t) or b(t)),
                          f"({first} {word.lower()} {second})"))
        elif word == "NOT" and stack:
            a, first = stack.pop()
            stack.append((lambda t, a=a: not a(t), f"not {first}"))
        elif word not in ("AND", "OR", "NOT"):
            stack.append((lambda t, word=word: word in t, plain(word)))
    return stack


def plain(name):
    """SkillConsumesShock becomes "skill consumes shock"."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).lower()


def effect_of(gem):
    return next(e for e in gem["effects"] if e["id"] == gem["main"])


def judge(support, effect, types):
    """Can this support effect support a skill with these types? (yes or no, why). The same checks, in the same order, as
    canGrantedEffectSupportActiveSkill in Path of Building's CalcTools.lua."""
    if effect["no_support"]:
        return False, "This skill cannot be supported."
    against = [words for test, words in terms(support["exclude"]) if test(types)]
    if against:
        return False, "It does not work with skills of this kind: " + ", ".join(against) + "."
    if not support["require"]:
        return True, "It supports any skill."
    reach = types if support["ignore_minion"] else types | set(effect["minion_types"])
    met = [words for test, words in terms(support["require"]) if test(reach)]
    if met:
        return True, "The skill has what it needs: " + ", ".join(met) + "."
    return False, "The skill has none of what it needs: " + ", ".join(words for _, words in terms(support["require"])) + "."


def skills_of(gem):
    """The gem's active parts with their types, counting types the gem's own support part adds."""
    own = [e for e in gem["effects"] if e["support"]]
    for effect in gem["effects"]:
        if effect["active"]:
            types = set(effect["types"])
            for _ in own:
                for part in own:
                    if judge(part, effect, types)[0]:
                        types |= set(part["add"])
            yield effect, types


def fits(support, gem):
    """Does a support gem fit a skill gem? One fitting part of the gem is enough, as in Path of Building."""
    results = [(*judge(effect_of(support), effect, types), effect) for effect, types in skills_of(gem)]
    good = next((r for r in results if r[0]), None)
    if good:
        part = "" if good[2]["id"] == gem["main"] or good[2]["name"] == gem["name"] else f" This is for its {good[2]['name']} part."
        return True, good[1] + part
    main = next((r for r in results if r[2]["id"] == gem["main"]), results[0] if results else None)
    return False, main[1] if main else "This gem has no skill to support."


def supports_for(gem, gems):
    return [(s, why) for s in gems if s["support"] for good, why in [fits(s, gem)] if good]


# ---------------------------------------------------------------- what is shown

def needed(level, share):
    """The attribute a skill gem asks for. The same sum as getGemStatRequirement in Path of Building."""
    value = int((5 + (level - 3) * 1.7) * (share / 100) ** 0.9 + 0.5) + 4 if share else 0
    return value if value >= 8 else 0


def first_level(gem):
    """The character level a skill gem asks for at the lowest gem level it is made at, its tier. Supports have no level in the data."""
    rows = effect_of(gem)["levels"]
    row = next((x for x in rows if x["level"] == max(1, gem["tier"])), None)
    return None if gem["support"] or not row else max(1, row["needs"])


def uses_weapon(gem, wanted):
    return any(set(wanted) & set(e["weapons"]) for e in gem["effects"] if e["active"])


def card(gem, why=""):
    text = effect_of(gem).get("description") or next((e["description"] for e in gem["effects"] if e.get("description")), "")
    first = (effect_of(gem)["levels"] or [{}])[0]
    return {"id": gem["id"], "name": gem["name"], "kind": "support" if gem["support"] else "skill", "type": gem["type"], "tags": gem["tags"],
            "weapon": gem.get("weapon"), "tier": gem["tier"] or None, "from_level": first_level(gem), "how": gem["how"], "how_text": HOW[gem["how"]],
            "group": gem.get("category"), "cost_more": first.get("cost_more"),
            "attribute": {1: "Strength", 2: "Dexterity", 3: "Intelligence"}.get(gem.get("colour")) if gem["support"] else None,
            "text": text, "why": why or None}


def damage(effect, index, number):
    """Attack damage of one part at one gem level, as a percentage of the weapon's. None if the data has no number for it."""
    if "Attack" not in effect["types"]:
        return None
    own = effect["parts"][number]["damage"]
    row = own if any(own) else [x.get("damage") for x in effect["levels"]] if number == 0 else []
    return round(100 * (row[index] or 1), 1) if any(row) else None  # a level with no number means 100%


def detail(gem):
    """Everything about one gem, with what each gem level asks for and does."""
    main, parts = effect_of(gem), []
    for effect in gem["effects"]:
        for number, part in enumerate(effect["parts"]):
            texts = part["text"] or [[]]
            parts.append({"skill": effect["name"], "label": part["label"], "first": texts[0], "last": texts[-1]})
    rows = []
    for index, row in enumerate(main["levels"]):
        shown = [{"label": p["label"], "damage_percent": damage(main, index, n), "crit": (p["crit"][index] or row.get("crit")),
                  "damage_text": [x for x in p["text"][index] if re.search(r"\d.* damage", x, re.I) and re.search(r"\d+ to \d+", x)]}
                 for n, p in enumerate(main["parts"])]
        rows.append({k: v for k, v in {
            "level": row["level"], "needs_level": max(1, row["needs"]), **{k: needed(row["needs"], v) for k, v in gem["attributes"].items()},
            "cost": row.get("cost"), "spirit": row.get("spirit"), "cooldown": row.get("cooldown"), "speed_percent": row.get("speed"),
            "parts": [x for x in shown if x["damage_percent"] or x["damage_text"]]}.items() if v is not None})
    if gem["support"]:
        rows = []
    return {**card(gem), "attributes": gem["attributes"], "spirit": spirit(gem),
            "cast_time": main.get("cast_time"), "parts": parts, "levels": rows}


def status(gem, mine, plan):
    """What the player's own character and plan say about a gem: a list of {type, text}. Types are plan, have, now, later and unknown.
    Without a character there is little to say, and nothing is assumed."""
    out = []
    planned = (plan or {}).get(gem["id"])
    if planned:
        out.append({"type": "plan", "text": "In your plan" + (f" from level {planned['from']}" if planned.get("from") else "")})
    if mine and gem["id"] in mine["gems"]:
        return [*out, {"type": "have", "text": "You have this"}]
    if gem["how"] != "uncut":
        return [*out, {"type": "unknown", "text": HOW[gem["how"]]}]
    if gem["support"]:
        return [*out, {"type": "unknown", "text": f"Needs an uncut support gem of level {gem['tier']} or higher"}]
    if not mine:
        return out
    row = next((x for x in effect_of(gem)["levels"] if x["level"] == max(1, gem["tier"])), {"needs": 0})
    if row["needs"] > mine["level"]:
        return [*out, {"type": "later", "text": f"Later: needs level {row['needs']}, you are {mine['level']}"}]
    wants = [(needed(row["needs"], share), mine.get(k), ATTRIBUTES[k]) for k, share in gem["attributes"].items()]
    wants.append((spirit(gem), mine.get("spirit"), "Spirit"))
    short = [f"{want:g} {what}, you have {have:g}" for want, have, what in wants if want and have is not None and want > have]
    allowed = {w for e in gem["effects"] if e["active"] for w in e["weapons"]}
    if mine.get("weapons") is not None and allowed and not allowed & set(mine["weapons"]):
        short.append("another weapon")
    return [*out, {"type": "later", "text": "Not yet: needs " + " and ".join(short)} if short else {"type": "now", "text": "You can use this now"}]


def spirit(gem):
    """The Spirit it keeps reserved. It can sit on another part of the gem, such as a banner's."""
    return next((e["levels"][0]["spirit"] for e in gem["effects"] if e["levels"] and e["levels"][0].get("spirit")), None)


# ---------------------------------------------------------------- reading a question

def words(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", ""))


def singular(word):
    if len(word) > 4 and word.endswith("ies"):  # enemies, abilities
        return word[:-3] + "y"
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def simple(text):
    return " ".join(map(singular, words(text)))


def by_name(text, gems):
    """Gems called exactly this, the ones a player can make first."""
    return [g for g in gems if simple(g["name"]) == simple(text)]


def one_named(text, gems, support=None):
    """The gem meant by a name: exact, else the only one whose name has all the words. A support may leave out its number."""
    pool = [g for g in gems if support is None or g["support"] == support]
    found = by_name(text, pool) or [g for g in pool if simple(core.split_tier(g["name"])[0]) == simple(text)]
    if not found and simple(text):
        found = [g for g in pool if set(simple(text).split()) <= set(simple(g["name"]).split())]
        found = found if len({g["name"] for g in found}) == 1 else []
    return found[0] if found else None


def role(line, topic):
    """How a sentence uses the topic, or None if it is not in there."""
    text = " ".join(map(singular_kept, re.findall(r"[a-z0-9'%+-]+|[.,;:]", line.lower())))
    spot = re.search(rf"\b{re.escape(topic)}\b", text)
    if not spot:
        return None
    before = text[:spot.start()]
    if re.match(r"supports? .*\b(which|that|with|to)\b", before):
        return "works"
    if re.match(r"[^,.]{0,20}\b(?:consumed|expended)\b", text[spot.end():]):
        return "uses"
    cue = None
    for cue in CUE.finditer(before):
        pass
    if re.search(r"\b(?:cannot|can't|without|never|not)\b[^,]*$", before) or not cue:
        return "mentions"
    if re.match(r"[^,.]{0,12}\bwithout\b", text[spot.end():]):
        return "mentions"
    if cue.lastgroup == "gives" and (TRIGGER.search(before[:cue.start()]) or cue.start() == 0 and cue[0].endswith("ing")):
        return "uses"
    return cue.lastgroup


def singular_kept(word):
    """Singular for topic words only: verbs such as grants keep their form, because the cues list both."""
    return word if word == "this" or CUE.fullmatch(word) and word != "charges" else singular(word)


def roles_of(gem, topic):
    """{role: sentence} for one gem and one keyword, in its simple form."""
    roles = {}
    for effect in gem["effects"]:  # Bloodied Blade comes with a skill called Ready Stance
        if effect["id"] != gem["main"] and effect["active"] and simple(effect["name"]) == topic != simple(gem["name"]):
            roles["gives"] = f"Comes with {effect['name']}."
    for line in gem["lines"]:
        kind = role(line, topic)
        if kind and (kind not in roles or roles[kind].startswith("Comes with")):
            roles[kind] = line
    strong = {k: v for k, v in roles.items() if k in ("gives", "uses")}
    return strong or dict(list(roles.items())[:1])


def sorted_roles(topic, gems):
    found = {name: [] for name in ROLES}
    for gem in gems:
        for kind, line in roles_of(gem, topic).items():
            found[kind].append((gem, line))
    return found


def read_filters(tokens):
    """(filters, words left over). Takes "level 12", weapons, tags and "skills" or "supports" out of a question."""
    text, filters = " ".join(tokens), {}
    level = re.search(r"\b(?:level|lvl) (\d{1,3})\b", text)
    if level:
        filters["level"], text = int(level[1]), text.replace(level[0], " ")
    return filters, text.split()


def sift(gems, level=None, weapon=None, tag=None, kind=None):
    """The gems that pass every filter. A level leaves out supports, because the data has no level for them."""
    if weapon and weapon.lower() not in WEAPONS and singular(weapon.lower()) not in WEAPONS:
        raise core.BuildError("Weapons are: " + ", ".join(sorted(WEAPONS)) + ".")
    known = {t for g in gems for t in g["tag_ids"]} - {"support", "grants_active_skill"}
    tags = [TAGS.get(t, t) for t in re.split(r"[ ,]+", tag.lower())] if tag else []
    wrong = [t for t in tags if t not in known]
    if wrong:
        raise core.BuildError(f"There is no tag called {', '.join(wrong)}. Tags are: " + ", ".join(sorted(known)) + ".")
    if kind not in (None, "", "skill", "support"):
        raise core.BuildError("Kind is skill or support.")
    wanted = weapon and (WEAPONS.get(weapon.lower()) or WEAPONS[singular(weapon.lower())])
    return [g for g in gems if (not kind or g["support"] == (kind == "support")) and set(tags) <= set(g["tag_ids"])
            and (not weapon or uses_weapon(g, wanted))
            and (not level or first_level(g) is not None and g["how"] == "uncut" and first_level(g) <= level)]


SUPPORTS = re.compile(r"^(?:(?:what|which|best|good|show|list|all) )*(?:support gems?|supports?)(?: gems?)? (?:for|of|in|on|with|fit|fits|work with|works with|"
                      r"can i use (?:for|with|in|on)|can support|go with|go in) (?P<skill>.+)$|^(?:what|which) (?:can )?supports? (?P<skill3>.+)$|"
                      r"^(?P<skill2>.+) supports?$")
CAN = re.compile(r"^(?:can|does|do|will|would|is) (?P<support>.+?) (?:be used |able to |allowed )?(?:support|supports|work with|work on|works with|fit|fit in|"
                 r"fit into|go in|go with|socket into|used with|with) (?P<skill>.+)$")
GIVES = re.compile(r"^(?:what|which|how|where|who)(?: \w+){0,4}? (?:gives?|grants?|generates?|gains?|get|makes?|creates?|enters?|inflicts?|applies|apply|causes?)"
                   r"(?: me| you| a| an| the)* (?P<topic>.+)$")
USES = re.compile(r"^(?:what|which|how)(?: \w+){0,3}? (?:uses?|consumes?|needs?|spends?|requires?|expends?|works? with|does more (?:from|with|in)|do more (?:from|with|in)|"
                  r"benefits? from)(?: a| an| the)* (?P<topic>.+)$")
ABOUT = re.compile(r"^(?:what (?:is|are|does)|whats|tell me about|explain|how does|show me|show)(?: a| an| the)? (?P<topic>.+?)(?: do| work)?$")


def ask(question="", level=None, weapon=None, tag=None, kind=None, mine=None, plan=None):
    """The answer to a question in plain words, ready for JSON. `level`, `weapon`, `tag` and `kind` leave gems out.
    `mine` and `plan` (from server.ask_context) only add what the player has, can use now, or plans to use.

    Always there: kind, title, say, status, data, character. The rest depends on kind:
    skill (also one support), supports, fit, keyword, list or none. A field the data cannot fill is null."""
    data = load()
    if len(question or "") > 200:
        raise core.BuildError("Keep the question under 200 letters.")
    said, tokens = read_filters(words(question or ""))
    level = level or said.get("level")
    filters = {k: v for k, v in (("level", level), ("weapon", weapon), ("tag", tag), ("kind", kind)) if v}
    if not tokens and not filters:
        raise core.BuildError("Type a skill, a support, or something a skill does, such as Ready Stance.")
    mine, plan = own(data, mine, plan)
    gems, text = sift(data["gems"], **filters) if filters else data["gems"], " ".join(tokens)
    found = answer(text, data, gems, filters) or nothing(question or "", text, data, filters)
    kind, title, say = found.pop("kind"), found.pop("title"), found.pop("say")
    by_id = {g["id"]: g for g in data["gems"]}
    parts = [x for value in [found, *found.values()] for x in (value if isinstance(value, list) else [value])]
    label([x for x in parts if isinstance(x, dict) and x.get("id") in by_id], by_id, mine, plan)
    if kind == "supports":
        planned(found, plan, mine)
    return {**frame(kind, title, say, data, mine), "status": found.get("status", []), "question": question or "", "filters": filters, **found}


def own(data, mine, plan):
    """The same with the gem ids used here. Saves write SkillGemChainSupport where plans and the game write SupportGemChain.
    mine: {"level", "saved", "str", "dex", "int", "spirit", "weapons", "gems": [ids]}. plan: {skill id: {"from": level, "supports": [ids]}}."""
    ids = {core.gem_key(g[k]): g["id"] for g in data["gems"] for k in ("game_id", "id") if g.get(k)}

    def known(values):
        return [ids[core.gem_key(x)] for x in values if core.gem_key(x) in ids]
    rows = {i: {**v, "supports": known(v.get("supports", []))} for k, v in (plan or {}).items() for i in known([k])}
    for row in list(rows.values()):  # a support is in the plan from the level of its first skill
        for support in row["supports"]:
            rows.setdefault(support, {"from": row.get("from"), "supports": []})
    return mine and {**mine, "gems": known(mine["gems"])}, rows


def frame(kind, title, say, data, mine):
    """What every answer has, so the page can always say how fresh it is."""
    origin = data["source"]
    return {"kind": kind, "title": title, "say": say, "status": [], "data": {"name": origin["name"], "version": origin["version"], "date": origin.get("data_changed")},
            "character": {"level": mine["level"], "saved": mine.get("saved")} if mine else None}


def label(cards, by_id, mine, plan):
    """Puts the player's own status on every gem."""
    for x in cards:
        x["status"] = status(by_id[x["id"]], mine, plan)
        x["plan_from"] = (plan.get(x["id"]) or {}).get("from")


def planned(found, plan, mine):
    """Splits supports into the plan's own and the others, and adds up the attributes the plan's ask for."""
    wanted = (plan.get(found["skill"]["id"]) or {}).get("supports", [])
    chosen = sorted((x for x in found["supports"] if x["id"] in wanted), key=lambda x: wanted.index(x["id"]))
    total = Counter(x["attribute"] for x in chosen if x["attribute"])
    found["in_plan"] = chosen
    found["others"] = [x for x in found.pop("supports") if x not in chosen]
    found["others_count"] = len(found["others"])
    found["attribute_total"] = [{"attribute": name, "needs": 5 * n, "have": (mine or {}).get(key)} for key, name in ATTRIBUTES.items() for n in [total[name]] if n]
    found["groups"] = [{"name": name, "ids": [x["id"] for x in found["others"] if name in x["purpose"]]} for name in PURPOSE]


def nothing(question, text, data, filters):
    """Said plainly. `suggestion` is only about spelling and is never used as an answer."""
    names = {x.lower(): x for x in [*data["keywords"], *(g["name"] for g in data["gems"])]}
    close = [names[x] for x in difflib.get_close_matches(text, names, 3, 0.75)]
    return {"kind": "none", "title": f"Nothing found for \"{question}\"", "say": "Nothing matches that with these filters." if filters else NOTHING, "query": question,
            "suggestion": close[0] if close else None, "suggestions": close}


def answer(text, data, gems, filters):
    """The answer to a question without its filters, or None. `gems` are those that pass the filters."""
    every = data["gems"]
    if not text:
        return listed(gems)
    exact = by_name(text, every)
    if exact:
        return about(exact)
    found = CAN.match(text)
    if found:
        support, skill = one_named(found["support"], every, True), one_named(found["skill"], every, False)
        if support and skill:
            good, why = fits(support, skill)
            return {"kind": "fit", "title": f"{support['name']} and {skill['name']}", "fits": good, "why": why, "support": card(support), "skill": card(skill),
                    "say": f"{'Yes' if good else 'No'}. {support['name']} {'fits' if good else 'does not fit'} {skill['name']}. {why}"}
    found = SUPPORTS.match(text)
    if found:
        skill = one_named(re.sub(r"^(?:a|an|the|my) ", "", found["skill"] or found["skill2"] or found["skill3"]), every, False)
        if skill:
            return for_skill(skill, [g for g in gems if g["support"]] if filters.keys() - {"level"} else every)
    for pattern, only in ((GIVES, "gives"), (USES, "uses"), (ABOUT, None)):
        found = pattern.match(text)
        if found:
            named = [] if only else by_name(found["topic"], every)
            made = about(named) if named else keyword(found["topic"], data, gems, only)
            if made:
                return made
    return worded(text, every, gems) or keyword(text, data, gems, None) or inside(text, data, gems)


COMMON = {"skill", "support", "attack", "spell", "gem", "level", "damage", "enemy", "ally"}  # in nearly every question, so not what it is about


def inside(text, data, gems):
    """A longer question that has one name in it, such as "what does War Banner do for my friend". The longest name counts."""
    asked, names = f" {simple(text)} ", {simple(x): x for x in [*data["keywords"], *(g["name"] for g in data["gems"])]}
    name = max((x for x in names if len(x) > 3 and x not in COMMON and f" {x} " in asked), key=len, default=None)
    exact = by_name(name, data["gems"]) if name else []
    return about(exact) if exact else keyword(names[name].lower(), data, gems, None) if name else None


def about(exact):
    """One gem by name, the one a player can make first."""
    gem = exact[0]
    full, main = detail(gem), effect_of(gem)
    lines = [x for e in gem["effects"] for p in e["parts"] for x in (p["text"] or [[]])[0]]
    how = HOW[gem["how"]] + (f" of level {gem['tier']} or higher" if gem["how"] == "uncut" else "")
    return {**full, "support": gem["support"], "kind": "skill", "title": gem["name"], "say": f"{gem['name']}. {how}.", "effects": list(dict.fromkeys(" ".join(x.split()) for x in lines)),
            "summary": re.split(r"(?<=[.!?])\s", full["text"])[0] or None, "weapons": sorted({w for e in gem["effects"] if e["active"] for w in e["weapons"]}),
            "needs": None if gem["support"] else {"level": first_level(gem), **{k: next((x[k] for x in full["levels"] if x["level"] == max(1, gem["tier"])), None) for k in ATTRIBUTES}},
            "fits_types": [w for _, w in terms(main["require"])], "never_types": [w for _, w in terms(main["exclude"])],
            "same_name": [{"how": g["how"], "how_text": HOW[g["how"]], "id": g["id"]} for g in exact[1:]]}


def for_skill(skill, pool):
    found = [{**card(s, why), "purpose": purpose(s)} for s, why in supports_for(skill, pool)]
    return {"kind": "supports", "title": f"Supports for {skill['name']}", "skill": card(skill), "supports": found,
            "say": f"{len(found)} supports can go into {skill['name']}. Whether one is worth it is a different question."}


def purpose(gem):
    text = " ".join(gem["lines"]).lower()
    return [name for name, pattern in PURPOSE.items() if re.search(pattern, text)]


def worded(text, every, gems):
    """A question made only of weapons, tags, "skills" and "supports", such as "lightning sword skills"."""
    known = {t for g in every for t in g["tag_ids"]} - {"support", "grants_active_skill"}
    left, picked = " " + simple(text) + " ", {}
    for name in sorted(WEAPONS, key=len, reverse=True):
        if f" {name} " in left and "weapon" not in picked:
            picked["weapon"], left = name, left.replace(f" {name} ", " ")
    tags, rest = [], []
    for word in left.split():
        tag = next((t for t in known if TAGS.get(word, word) in (t, singular(t))), None)
        if word in ("skill", "support"):
            picked["kind"] = word
        elif tag:
            tags.append(tag)
        elif word not in FILLER:
            rest.append(word)
    if rest or not (picked or tags):
        return None
    return {**listed(sift(gems, **picked, tag=",".join(tags))), "understood": {**picked, "tags": tags}}


def listed(gems, title="Matching gems"):
    """An empty list is an answer too: it says that nothing passes."""
    return {"kind": "list", "title": title, "say": f"{len(gems)} gem{'' if len(gems) == 1 else 's'} match{'es' if len(gems) == 1 else ''}.", "gems": [card(g) for g in gems]}


def once(found):
    """Cards for (gem, sentence) pairs. Versions of one gem that say the same, such as Sword Slash, are shown once."""
    return [card(g, why) for g, why in {(g["name"], g["how"], why): (g, why) for g, why in reversed(found)}.values()][::-1]


def keyword(text, data, gems, only):
    """Gems whose own text has the phrase, by how they use it. Failing that, names, and then all the words in one sentence, and it says so.
    The types are not used for this: Cyclone is a "readied skill" by type, but nothing in its text gets better from Ready Stance."""
    wanted = simple(text)
    named = [g for g in gems if set(wanted.split()) <= set(simple(g["name"]).split())]
    found = sorted_roles(wanted, gems)
    title = next((k for k in data["keywords"] if simple(k) == wanted), text)
    if any(found[k] for k in ([only] if only else found)):
        parts = {name: once([x for x in found[key] if not x[0]["support"]]) for name, key in (("enters", "gives"), ("stronger", "uses"), ("mentions", "mentions"))}
        helpers = [(g, why, key) for key in ROLES for g, why in found[key] if g["support"]]
        parts["supports"] = [{**card(g, why), "role": key} for g, why, key in {g["id"]: (g, why, key) for g, why, key in reversed(helpers)}.values()][::-1]
        if only:  # asked for one side only
            parts = {k: v for k, v in parts.items() if k in ({"gives": "enters", "uses": "stronger"}[only], "supports")}
            parts["supports"] = [x for x in parts["supports"] if x["role"] == only]
        meaning = next((e["description"] for g in data["gems"] for e in g["effects"] if simple(e["name"]) == wanted and e.get("description") and not e["support"]), None)
        numbers = [f"{len(parts[k])} {words}" for k, words in (("enters", "give it"), ("stronger", "use it"), ("supports", "are supports for it")) if parts.get(k)]
        return {"kind": "keyword", "title": title, "say": f"{title}. " + ("Of the gems that talk about it, " + ", ".join(numbers) + "." if numbers else "Gems only mention it."),
                "topic": wanted, "asked": only, "meaning": meaning, "loose": False, "enters": [], "stronger": [], "mentions": [], "supports": [], **parts, "gems": [card(g) for g in named]}
    if named and not only:
        return listed(named, f"Gems with \"{text}\" in the name")
    need = {singular(w) for w in wanted.split()} - FILLER
    loose = [(g, line) for g in gems for line in g["lines"] if need and need <= set(simple(line).split())]
    loose = once(list({g["id"]: (g, line) for g, line in reversed(loose)}.values())[::-1])
    return loose and {"kind": "keyword", "title": text, "topic": wanted, "asked": only, "meaning": None, "loose": True, "enters": [], "stronger": [], "supports": [],
                      "say": f"No gem says \"{text}\", but {len(loose)} have all those words in one sentence.", "mentions": loose, "gems": []} or None
