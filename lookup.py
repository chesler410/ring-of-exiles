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
from pathlib import Path

import core
import item_check

CACHE = Path(__file__).parent / "cache" / "gem-lookup.json"
LOCK = threading.Lock()
KEPT = {}  # the data in memory, with the state of the files it came from
SHOWN = 400  # the most gems in one section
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
ROLES = {"gives": "Gives it", "uses": "Does more with it, or uses it up", "works": "Supports skills that do", "mentions": "Also mentions it"}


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
            "colour": {1: "red", 2: "green", 3: "blue"}.get(gem.get("colour")), "group": gem.get("category"), "cost_more": first.get("cost_more"),
            "text": text, "why": why}


def damage(effect, index, number):
    """Attack damage of one part at one gem level, as a percentage of the weapon's. None if the data has no number for it."""
    if "Attack" not in effect["types"]:
        return None
    own = effect["parts"][number]["damage"]
    row = own if any(own) else [x.get("damage") for x in effect["levels"]] if number == 0 else []
    return round(100 * (row[index] or 1), 1) if any(row) else None  # a level with no number means 100%


def detail(gem, level=None):
    """Everything about one gem. With a character level, `usable` is the highest gem level it can use."""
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
    # Spirit and cost can sit on another part of the gem, such as a banner's.
    others = [e["levels"][0] for e in gem["effects"] if e["levels"]]
    return {**card(gem), "attributes": gem["attributes"], "spirit": next((x["spirit"] for x in others if x.get("spirit")), None),
            "cast_time": main.get("cast_time"), "parts": parts, "levels": rows, "needs": [w for _, w in terms(main["require"])],
            "never": [w for _, w in terms(main["exclude"])],
            "usable": max((r["level"] for r in rows if r["needs_level"] <= level), default=None) if level else None}


def section(name, title, found):
    """`count` is all of them, `items` the first ones. Versions of one gem that say the same, such as Sword Slash, are shown once."""
    found = list({(g["name"], g["how"], why): (g, why) for g, why in reversed(found)}.values())[::-1]
    return {"id": name, "title": title, "count": len(found), "items": [card(g, why) for g, why in found[:SHOWN]]}


# ---------------------------------------------------------------- reading a question

def words(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", ""))


def singular(word):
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
    return word if CUE.fullmatch(word) and word != "charges" else singular(word)


def topic_sections(topic, gems, only=None):
    """Gems whose own text has the topic, by how they use it."""
    found = {name: [] for name in ROLES}
    for gem in gems:
        roles = {}
        for effect in gem["effects"]:  # Bloodied Blade comes with a skill called Ready Stance
            if effect["id"] != gem["main"] and effect["active"] and simple(effect["name"]) == topic != simple(gem["name"]):
                roles["gives"] = f"Comes with {effect['name']}."
        for line in gem["lines"]:
            kind = role(line, topic)
            if kind and (kind not in roles or roles[kind].startswith("Comes with")):
                roles[kind] = line
        for kind in roles if roles.keys() & {"gives", "uses"} else list(roles)[:1]:
            if kind in ("gives", "uses") or not roles.keys() & {"gives", "uses"}:
                found[kind].append((gem, roles[kind]))
    return [section(k, ROLES[k], v) for k, v in found.items() if v and (not only or k == only)]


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


def ask(question="", level=None, weapon=None, tag=None, kind=None):
    """The answer to a question in plain words, ready for JSON. `level` is the character's.
    `answer` is a sentence, `gem` the details when one gem was meant, `sections` the lists. `kind` says which it is:
    gem, supports, fit, topic, list or nothing. `near` has gem names spelled almost like the question."""
    data = load()
    tokens = words(question or "")
    if len(question or "") > 200:
        raise core.BuildError("Keep the question under 200 letters.")
    said, tokens = read_filters(tokens)
    level = level or said.get("level")
    filters = {k: v for k, v in (("level", level), ("weapon", weapon), ("tag", tag), ("kind", kind)) if v}
    gems = sift(data["gems"], **filters) if filters else data["gems"]
    out = {"question": question or "", "filters": filters, "source": data["source"], "kind": "nothing", "answer": NOTHING, "gem": None,
           "sections": [], "near": []}
    if not tokens and not filters:
        raise core.BuildError("Type a skill, a support, or something a skill does, such as Ready Stance.")
    text = " ".join(tokens)
    return {**out, **(answer(text, data["gems"], gems, level, filters) or near(text, data["gems"], filters))}


def near(text, gems, filters):
    names = {g["name"].lower(): g["name"] for g in gems}
    found = [names[x] for x in difflib.get_close_matches(text, names, 5, 0.75)]
    return {"near": found, **({"answer": "Nothing matches that with these filters."} if filters else {})}


def answer(text, every, gems, level, filters):
    """The parts of the answer that are not empty, or None. `every` is all gems, `gems` only those that pass the filters."""
    if not text:
        return listed(gems)
    exact = by_name(text, every)
    if exact:
        return about(exact, every, gems, level)
    found = CAN.match(text)
    if found:
        support, skill = one_named(found["support"], every, True), one_named(found["skill"], every, False)
        if support and skill:
            good, why = fits(support, skill)
            return {"kind": "fit", "fits": good, "answer": f"{'Yes' if good else 'No'}. {support['name']} {'fits' if good else 'does not fit'} {skill['name']}. {why}",
                    "gem": None, "sections": [section("gems", "The two gems", [(support, ""), (skill, "")])]}
    found = SUPPORTS.match(text)
    if found:
        skill = one_named(re.sub(r"^(?:a|an|the|my) ", "", found["skill"] or found["skill2"] or found["skill3"]), every, False)
        if skill:
            pool = [g for g in gems if g["support"]] if filters.keys() - {"level"} else every
            return for_skill(skill, pool)
    for pattern, only in ((GIVES, "gives"), (USES, "uses"), (ABOUT, None)):
        found = pattern.match(text)
        if found:
            named = by_name(found["topic"], every) if not only else []
            return about(named, every, gems, level) if named else topic(found["topic"], every, gems, only)
    return worded(text, every, gems) or topic(text, every, gems, None)


def about(exact, every, gems, level):
    """One gem by name. The others are gems whose text names it."""
    gem = exact[0]
    allowed = {g["id"] for g in gems}
    sections = [section("same", "Others with this name", [(g, HOW[g["how"]]) for g in exact[1:]])] if exact[1:] else []
    others = topic_sections(simple(gem["name"]), [g for g in every if g["id"] in allowed and g not in exact])
    count = len(supports_for(gem, every)) if not gem["support"] else None
    return {"kind": "gem", "gem": {**detail(gem, level), "supports": count}, "sections": sections + others,
            "answer": f"{gem['name']} is a {'support' if gem['support'] else 'skill'}. {HOW[gem['how']]}"
                      + (f" of level {gem['tier']} or higher." if gem["how"] == "uncut" else ".")}


def for_skill(skill, pool):
    found = supports_for(skill, pool)
    parts = [section("fits", "Made from uncut support gems", [x for x in found if x[0]["how"] == "uncut"]),
             section("lineage", "Lineage supports", [x for x in found if x[0]["how"] == "lineage"]),
             section("other", "Not known how to get, or Standard only", [x for x in found if x[0]["how"] not in ("uncut", "lineage")])]
    return {"kind": "supports", "gem": card(skill), "sections": [x for x in parts if x["count"]],
            "answer": f"{len(found)} supports can go into {skill['name']} by its skill types. Whether one is worth it is a different question."}


def worded(text, every, gems):
    """A question made only of weapons, tags, "skills" and "supports", such as "lightning sword skills"."""
    known = {t for g in every for t in g["tag_ids"]} - {"support", "grants_active_skill"}
    left, picked = " " + simple(text) + " ", {}
    for name in sorted(WEAPONS, key=len, reverse=True):
        if f" {name} " in left and "weapon" not in picked:
            picked["weapon"], left = name, left.replace(f" {name} ", " ")
    tags, rest = [], []
    for word in left.split():
        tag = next((t for t in known if singular(t) == TAGS.get(word, word) or t == TAGS.get(word, word)), None)
        if word in ("skill", "support"):
            picked["kind"] = word
        elif tag:
            tags.append(tag)
        elif word not in FILLER:
            rest.append(word)
    if rest or not (picked or tags):
        return None
    return {**listed(sift(gems, **picked, tag=",".join(tags))), "understood": {**picked, "tag": tags}}


def listed(gems):
    return gems and {"kind": "list", "answer": f"{len(gems)} gems match.", "sections": [section("list", "Matching gems", [(g, "") for g in gems])]} or {}


def topic(text, every, gems, only):
    """Gems whose text has the phrase. Failing that, gems with all the words in one sentence, and it says so."""
    wanted = simple(text)
    named = [g for g in gems if set(wanted.split()) <= set(simple(g["name"]).split())]
    parts = topic_sections(wanted, gems, only)
    if parts:
        extra = [section("named", "Named like that", [(g, "") for g in named])] if named and not only else []
        count = len({x["id"] for p in parts for x in p["items"]})
        return {"kind": "topic", "topic": wanted, "sections": extra + parts, "answer": f"{sum(p['count'] for p in parts)} gems talk about \"{text}\". "
                "They are sorted by the wording of the sentence shown with each." if count > 1 else f"One gem talks about \"{text}\"."}
    if named and not only:
        return {"kind": "list", "answer": f"{len(named)} gem{'s have' if len(named) > 1 else ' has'} that in the name.",
                "sections": [section("named", "Named like that", [(g, "") for g in named])]}
    need = {singular(w) for w in wanted.split()} - FILLER
    loose = [(g, line) for g in gems for line in g["lines"] if need and need <= set(simple(line).split())]
    loose = list({g["id"]: (g, line) for g, line in reversed(loose)}.values())[::-1]
    return loose and {"kind": "topic", "topic": wanted, "answer": f"No gem says \"{text}\", but {len(loose)} have all those words in one sentence.",
                      "sections": [section("words", "All the words in one sentence", loose)]} or None
