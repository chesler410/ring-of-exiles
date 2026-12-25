"""Ring of Exiles: a local page that compares your PoE2 character with a build plan. Run: python server.py

Listens on this PC only. It reads files the game and Path of Building 2 already save, and fetches public game data. It never signs in anywhere, and it only writes to its own cache folder, "Ring of Exiles.filter" and, when asked, "Ring of Exiles.build".
Removing a build or filter moves its file into the cache folder, and it can be put back.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import assess
import builds
import core
import gems
import item_check
import lookup
import loot
import masters
import notes as own
import packaged
import places
import shop
import suggest
import trees
import worn

HERE = Path(__file__).parent
CACHE = packaged.data_folder()
IMPORTS = CACHE / "imports"
SOUNDS = HERE / "sounds"
GAME = places.find("game")
POB = places.find("pob_builds")
OUT_FILTER = GAME / "Ring of Exiles.filter"
PORT = int(os.environ.get("ROE_PORT") or 8777)
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
TABLES = "https://repoe-fork.github.io/poe2/"
NINJA = "https://poe.ninja/poe2/api/"
PRICE_TYPES = ["Currency", "UncutGems", "LineageSupportGems", "Runes", "Essences"]
LOCK = threading.Lock()
ITEM_LOCK = threading.Lock()
STARTED = time.time()  # the page reloads itself when this changes
PAGE_SEEN = 0  # when an open page last checked in
RELOAD = 3  # exit code that asks for a fresh copy
PAGE_TIMEOUT = 90  # browsers slow background tabs down to one check a minute


VERSION = "0.2.0"  # a release tag has to match this: v0.2.0
REPO = "chesler410/ring-of-exiles"
CONTACT = f"https://github.com/{REPO}"  # pobb.in and poe.ninja ask for one
AGENT = f"ring-of-exiles/{VERSION}" + (f" (contact: {CONTACT})" if CONTACT else "")


def fetch(url, limit=30_000_000):
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=40) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise core.BuildError("That download is too large.")
    return body.decode("utf-8")


def cached(name, max_age, make):
    """Reuse a cache file until it is too old. If a refresh fails, keep the old copy."""
    path = CACHE / name
    if path.exists() and time.time() - path.stat().st_mtime < max_age:
        return json.loads(path.read_text(encoding="utf-8"))
    try:
        value = make()
    except (OSError, ValueError, KeyError):
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        raise
    path.write_text(json.dumps(value), encoding="utf-8")
    return value


def game_data():
    def make():
        names = ("passive_skill_trees/Default.min.json", "skill_gems.min.json", "base_items.min.json")
        return core.prune_data(*[json.loads(fetch(TABLES + n)) for n in names])
    return cached("gamedata-3.json", 3 * 86400, make)


# As the trade site spells them, the current one first. Change this when a league starts. Players can type one that is not here.
LEAGUES = ["Conquerors of Wraeclast", "Standard", "Early Access", "HC Conquerors of Wraeclast", "Hardcore", "HC Early Access"]


def current_league():
    return places.answers()["league"] or LEAGUES[0]


def live_prices():
    """Off, and never in the download: poe.ninja asks that apps do not call it from players' own PCs. The Fellowship tab links there."""
    return places.answers()["live_prices"] and not packaged.FROZEN


def prices():
    if not live_prices():
        raise core.BuildError("Ring of Exiles does not fetch prices. poe.ninja has them: https://poe.ninja/poe2")
    league = current_league()

    def make():
        rows, rates = [], {}
        for kind in PRICE_TYPES:
            query = urllib.parse.urlencode({"league": league, "type": kind})
            got = json.loads(fetch(f"{NINJA}economy/exchange/current/overview?{query}"))
            rates = got["core"]["rates"] or rates
            names = {i["id"]: i["name"] for i in got["items"]}
            rows += [{"name": names[x["id"]], "type": kind, "divine": x["primaryValue"],
                      "volume": x.get("volumePrimaryValue"),
                      "change": (x.get("sparkline") or {}).get("totalChange")}
                     for x in got["lines"] if x["id"] in names and x.get("primaryValue")]
        return {"league": league, "rates": rates, "rows": rows, "fetched": time.time()}
    return cached(f"prices-{re.sub(r'[^a-z0-9]+', '-', league.lower())}.json", 3600, make)


def setup():
    """What setup knows and what is still missing, for the page, the command line and the skill."""
    return {"places": places.report(), "answers": places.answers(), "leagues": LEAGUES, "live_prices": live_prices(), "currencies": places.CURRENCIES,
            "wear_slots": worn.SLOTS, "version": VERSION, "packaged": packaged.FROZEN}


def save_setup(body):
    """Keep the answers and start using them at once."""
    global GAME, POB, OUT_FILTER
    places.save(body)
    GAME, POB = places.find("game"), places.find("pob_builds")
    OUT_FILTER = GAME / "Ring of Exiles.filter"
    item_check.INSTALL = places.find("pob_install")
    for kept in (shop.stat_ids, assess.installed):
        kept.cache_clear()
    return setup()


def update(body):
    """Whether GitHub has a newer version. Asks at most once a day, unless the player presses the button. Only the version number is
    read, and the link is our own, so a tampered reply cannot send anyone elsewhere. Nothing is downloaded or installed."""
    kept = load_json("update.json", {})
    if body.get("now") or (places.answers()["update_check"] and time.time() - kept.get("checked", 0) > 86400):
        try:
            tag = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest", 1_000_000))["tag_name"]
            newest = tag[1:] if re.fullmatch(r"v\d{1,4}\.\d{1,4}\.\d{1,4}", tag) else None
        except (OSError, ValueError, KeyError, TypeError):
            newest = None
        kept = {"checked": time.time(), "newest": newest or kept.get("newest"), "failed": not newest}
        save_json("update.json", kept)
    newest, failed = kept.get("newest"), kept.get("failed", False)
    number = lambda text: tuple(map(int, text.split(".")))
    newer = bool(newest and not failed and number(newest) > number(VERSION))
    return {"version": VERSION, "newest": newest, "newer": newer, "failed": failed, "url": f"https://github.com/{REPO}/releases/latest"}


def file_id(path):
    return hashlib.sha256(str(path).encode()).hexdigest()[:16]


def plan_files():
    folders = [(GAME / "OnlineBuildPlans", "*.json", "synced in game"), (GAME / "BuildPlanner", "*.build", "local file"),
               (IMPORTS, "plan-*.*", "imported")]
    found = [(p, where) for folder, pattern, where in folders if folder.exists() for p in folder.glob(pattern)]
    return [x for x in found if not builds.ours(x[0].read_text(encoding="utf-8", errors="replace"))]  # made from one of the others


def character_files():
    found = [(p, "Path of Building 2") for p in POB.rglob("*.xml")] if POB.exists() else []
    return found + [(p, "imported") for p in IMPORTS.glob("character-*.xml")]


def filter_files():
    def ours(path):  # what this tool wrote, under any name: starting from it would stack the rules twice
        with path.open(encoding="utf-8", errors="replace") as handle:
            return handle.readline().startswith("# Ring of Exiles. Local filter made from")
    found = [p for p in GAME.glob("*.filter") if not ours(p)] if GAME.exists() else []
    online = GAME / "OnlineFilters"
    return found + (list(online.iterdir()) if online.exists() else [])


def display_name(path):
    """Imports are stored as plan-Name.build or character-Name.xml."""
    return re.sub(r"^(plan|character)-", "", path.stem) if path.parent == IMPORTS else path.stem


FILLED = {}  # the last save of each character with its quest rewards put back, because recalculating takes seconds
FILL_LOCK = threading.Lock()


def wearing(path):
    """Items the user says they put on since this save was made."""
    return worn.current(load_json("worn.json", {}).get(file_id(path), []), path.stat().st_mtime)


def wear(body):
    """Put an item on, or take one off with `off`, on a working copy of the save. Nothing is kept unless it fits."""
    path = pick(character_files(), body.get("character"))
    if path.suffix != ".xml":
        raise core.BuildError("This needs a character saved in Path of Building 2.")
    if body.get("off"):
        entries = worn.remove(wearing(path), body["off"])
    else:
        entries = worn.add(wearing(path), body.get("slot"), body.get("item"), time.time())
        worn.apply(path.read_text(encoding="utf-8"), entries)
    with LOCK:
        save_json("worn.json", {**load_json("worn.json", {}), file_id(path): entries})
    return {"worn": worn_list(path)}


def worn_list(path):
    """What to show for each item put on. A copied item has its name on the line after its rarity."""
    return [{"slot": x["slot"], "when": x["when"], "name": re.search(r"Rarity:[^\n]*\n\s*([^\r\n]*)", x["item"])[1].strip()}
            for x in wearing(path)]


def character_text(path):
    """A character's save, with the quest rewards Path of Building's import dropped and the items put on since.
    The save itself is not changed."""
    with FILL_LOCK:
        entries = wearing(path)
        stamp = (path.stat().st_mtime_ns, path.stat().st_size, str(entries))
        if FILLED.get(path, (None,))[0] != stamp:
            text = path.read_text(encoding="utf-8")
            if path.suffix != ".xml":
                return text, False
            everyone = load_json("quests.json", {})
            kept = everyone.get(file_id(path), [])
            text, now, filled = core.keep_quests(text, kept)
            if now != kept:
                save_json("quests.json", {**everyone, file_id(path): now})
            try:
                text, totals = worn.apply(text, entries)
            except core.BuildError:  # it fitted when it was added, so a Path of Building update may be the cause
                entries, totals = [], {}
            if filled and not entries:
                totals = item_check.calculate("stats.lua", text)
            text = core.put_stats(text, totals) if totals else text
            FILLED[path] = (stamp, text, filled)
        return FILLED[path][1:]


def read_character(path, data):
    text, filled = character_text(path)
    build = core.parse_pob(text, data, display_name(path))
    if filled:
        build["warnings"].append("Path of Building's import dropped your quest rewards again, so the ones from your last "
                                 "complete save are used here. You don't need to tick them.")
    return build


def read_build(path, data):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".xml":
        return core.parse_pob(text, data, display_name(path))
    return core.parse_plan(text, data)


def pick(files, wanted):
    """Files are chosen by id from our own listing, so a request can never name a path."""
    for entry in files:
        path = entry[0] if isinstance(entry, tuple) else entry
        if file_id(path) == wanted:
            return path
    raise core.BuildError("That file is no longer there. Pick another one.")


def filter_name(path):
    if path.suffix == ".filter":
        return path.stem
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line in (handle.readline() for _ in range(5)):
            if line.startswith("#name:"):
                return line[6:].strip() + " (online)"
    return path.name


def load_json(name, default):
    path = CACHE / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(name, value):
    (CACHE / name).write_text(json.dumps(value), encoding="utf-8")


def filter_in_use():
    """The filter the game has picked, as its settings file names it."""
    config = GAME / "poe2_production_Config.ini"
    text = config.read_text(encoding="utf-8", errors="replace") if config.exists() else ""
    selected = re.search(r"^item_filter=(.*)$", text, re.M)
    return selected.group(1).strip() if selected else ""


def used(path):
    return filter_in_use() in (path.name, path.stem)


def on_this_pc(path):
    """Synced builds and filters belong to the account, and the game downloads those again. Only the others can be removed here."""
    return path.parent == IMPORTS or path.suffix in (".build", ".filter")


def keep_choice(plan, character, goals):
    """Remember what was picked, and for each character what it follows, so going back to it brings its build and goals along."""
    save_json("settings.json", {"plan": plan, "character": character, "goals": goals})
    pairs = load_json("pairs.json", {})
    save_json("pairs.json", {**pairs, character: {**pairs.get(character, {}), "plan": plan, "goals": goals}})


def last_setup(character, plans, pairs, settings):
    """What to show when this character is picked: the build it followed last, else the newest one for its class."""
    kept = pairs.get(character["id"]) or (settings if settings.get("character") == character["id"] else {})
    usable = [x for x in plans if not x.get("error")]
    fits = [x for x in usable if x.get("class") and x["class"] == character.get("class")]
    # A build for another class was only being looked at, unless there is nothing better.
    if any(x["id"] == kept.get("plan") and (x in fits or not x.get("class") or not fits) for x in usable):
        return {"plan": kept["plan"], "goals": kept.get("goals") or {}, "filter": kept.get("filter")}
    return {"plan": max(fits, key=lambda x: x["modified"])["id"] if fits else None, "goals": {}, "filter": kept.get("filter")}


# ---------------------------------------------------------------- endpoints

def tidy(entries, hidden):
    """Split a list into what to show and what the user hid. The game keeps old downloads, so only one entry per name
    and author is used: a synced one before an import, because it stays current, then the newest."""
    best = {}
    for entry in sorted(entries, key=lambda x: (x.get("where") == "imported", -x["modified"])):
        best.setdefault((entry["name"], entry.get("author")), entry)
    keep = [x for x in entries if x.get("in_use") or x is best[x["name"], x.get("author")]]
    keep.sort(key=lambda x: -x["modified"])
    away = [x for x in keep if x["id"] in hidden and not x.get("in_use")]
    return [x for x in keep if x not in away], away


def hide(body):
    """Hide entries from the lists or bring them back. No file is deleted."""
    with LOCK:
        ids = load_json("hidden.json", [])
        show, more = body.get("show") or [], body.get("hide") or []
        ids = [x for x in ids if x not in show] + [str(x) for x in more if x not in ids]
        save_json("hidden.json", ids)
    return {}


def remove(body):
    """Take a build or filter off this PC's lists by moving its file into our own cache, or put it back with `back`."""
    with LOCK:
        away = load_json("removed.json", [])
        if body.get("back"):
            entry = next((x for x in away if x["id"] == body["back"]), None)
            if not entry or not (CACHE / "removed" / entry["id"]).exists():
                raise core.BuildError("That file is not here any more, so it cannot be put back.")
            path = Path(entry["path"])
            if path.exists():
                raise core.BuildError(f"There is a newer file called {path.name} now. Remove that one first.")
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(CACHE / "removed" / entry["id"], path)
            save_json("removed.json", [x for x in away if x is not entry])
            return {"name": entry["name"]}
        plans = [p for p, _ in plan_files()]
        path = pick(plans + filter_files(), body.get("id"))
        if not on_this_pc(path):
            raise core.BuildError("That one is on your Path of Exile account, and the game would download it again. Hide it here, or delete "
                                  "or unsubscribe from it on pathofexile2.com.")
        kind = "plan" if path in plans else "filter"
        if kind == "filter" and used(path):
            raise core.BuildError("The game is using that filter. Pick another one in the game's options first.")
        try:
            name = read_build(path, game_data())["name"] if kind == "plan" else filter_name(path)
        except (core.BuildError, OSError, ValueError):
            name = display_name(path)
        entry = {"id": f"{file_id(path)}-{time.time_ns()}", "name": name, "kind": kind, "path": str(path), "when": time.time()}
        (CACHE / "removed").mkdir(exist_ok=True)
        shutil.move(path, CACHE / "removed" / entry["id"])
        save_json("removed.json", [entry, *away])
    return entry


def state():
    global PAGE_SEEN
    PAGE_SEEN = time.time()
    data = game_data()
    plans, characters = [], []
    for found, out in ((plan_files(), plans), (character_files(), characters)):
        for path, where in found:
            entry = {"id": file_id(path), "where": where, "modified": path.stat().st_mtime, "removable": on_this_pc(path)}
            try:
                build = read_build(path, data)
                entry.update(name=build["name"], author=build["author"], updated=build["updated"], level=build["level"])
                entry["class"] = assess.find_class(build)[0]
            except (core.BuildError, OSError, ValueError) as error:
                entry.update(name=display_name(path), error=str(error))
            out.append(entry)
        out.sort(key=lambda x: -x["modified"])
    selected = filter_in_use()
    filters = [{"id": file_id(p), "name": filter_name(p), "modified": p.stat().st_mtime,
                "in_use": selected in (p.name, p.stem), "removable": on_this_pc(p)} for p in filter_files()]
    hidden = load_json("hidden.json", [])
    (plans, old_plans), (filters, old_filters) = tidy(plans, hidden), tidy(filters, hidden)
    settings, pairs = load_json("settings.json", {}), load_json("pairs.json", {})
    for entry in characters:
        entry["last"] = last_setup(entry, plans, pairs, settings)
    return {"plans": plans, "characters": characters, "filters": filters, "settings": settings,
            "hidden": {"plan": old_plans, "filter": old_filters}, "removed": load_json("removed.json", []), "started": STARTED, "marks": {x: saved_mark(x) for x in ("atlas", "masters")}}


def pair_of(body):
    return f"{body.get('plan') or ''}:{body.get('character') or ''}"


def identify(body, plan, mine):
    """What the build is, with the user's answers in it. An answer that no longer fits its question is left out."""
    identity = assess.identify(plan, mine, game_data())
    for key, value in load_json("answers.json", {}).get(pair_of(body), {}).items():
        try:
            identity = assess.apply_answers(identity, {key: value})
        except core.BuildError:
            continue
    return identity


def assess_build(body, plan, mine):
    """What the build is, what to aim for and what is still worth asking."""
    identity = identify(body, plan, mine)
    return {"identity": identity, "goals": assess.goals(identity, plan, mine, game_data()),
            "weights": assess.weights(identity), "questions": assess.questions(identity)}


def assessment(body):
    """Works with a build to follow, a character, or both."""
    data = game_data()
    plan = read_build(pick(plan_files(), body["plan"]), data) if body.get("plan") else None
    mine = read_character(pick(character_files(), body["character"]), data) if body.get("character") else None
    if not plan and not mine:
        raise core.BuildError("Add a build to follow or a character first.")
    return assess_build(body, plan, mine)


def answer(body):
    """Keep one answer about the build, or take it back when the answer is empty."""
    key, value, pair = body.get("id"), body.get("answer"), pair_of(body)
    if value is not None:
        asked = {q["id"]: q["options"] for q in assessment(body)["questions"]}
        if value not in asked.get(key, []):
            raise core.BuildError("That answer does not match the question. Load the questions again.")
    with LOCK:
        everything = load_json("answers.json", {})
        mine = {k: v for k, v in everything.get(pair, {}).items() if k != key}
        everything[pair] = mine if value is None else {**mine, key: value}
        save_json("answers.json", everything)
    return assessment(body)


def own_goals(body):
    """The goals the user typed. Zero switches a suggested goal off, and an empty one goes back to the suggestion."""
    return {k: float(v) for k, v in (body.get("goals") or {}).items() if v is not None}


def compare(body):
    data = game_data()
    plan_path = pick(plan_files(), body.get("plan"))
    mine_path = pick(character_files(), body.get("character"))
    plan, mine = read_build(plan_path, data), read_character(mine_path, data)
    result, goals = compare_builds(body, plan, mine)
    result["worn"] = worn_list(mine_path)
    return plan, mine_path, result, goals


def compare_builds(body, plan, mine):
    data = game_data()
    build = assess_build(body, plan, mine)
    goals = {k: v["value"] for k, v in build["goals"].items()} | own_goals(body)
    goals = {k: v for k, v in goals.items() if v}
    result = core.analyze(plan, mine, data, goals, build["weights"]["areas"])
    result["build"] = build
    return result, goals


def analyze(body):
    plan, mine_path, result, goals = compare(body)
    plan_id, pair = body["plan"], f"{body['plan']}:{body['character']}"
    with LOCK:
        # A page that only checks again may be behind, so it does not bring back what was picked before.
        if not body.get("background") or not load_json("settings.json", {}):
            keep_choice(plan_id, body["character"], own_goals(body))
        # A plan that changed since last time: keep showing the difference until it is dismissed.
        seen = load_json("seen-plans.json", {})
        if plan_id not in seen or body.get("accept_plan"):
            seen[plan_id] = plan
            save_json("seen-plans.json", seen)
        result["plan_changes"] = core.plan_changes(seen[plan_id], plan, game_data())
        # A new save of the same character against the same plan: say what got better or worse.
        history = load_json("history.json", {})
        past = history.get(pair, [])
        now = {"modified": mine_path.stat().st_mtime, "scores": result["scores"], "goals": goals,
               "gear": {g["label"]: g["score"] for g in result["gear"]}, "plan": plan["updated"]}
        if not past or past[-1]["modified"] != now["modified"]:
            past = (past + [now])[-50:]
        else:
            past[-1] = now
        history[pair] = past
        save_json("history.json", history)
    result["worse"], result["better"] = [], []
    if len(past) > 1 and past[-2]["plan"] == now["plan"]:
        # Suggested goals move with the character, and then the scores are not comparable. Gear does not depend on them.
        for group in ("scores", "gear") if past[-2]["goals"] == now["goals"] else ("gear",):
            for name, score in now[group].items():
                before = past[-2][group].get(name)
                if before is not None and score is not None and score != before:
                    side = result["worse"] if score < before else result["better"]
                    side.append({"name": name, "before": before, "after": score})
    result["modified"] = now["modified"]
    result["plan"] = {k: plan[k] for k in ("name", "author", "link", "updated")}
    return result


def import_build(body):
    text, role = (body.get("text") or "").strip(), body.get("role")
    if role not in ("plan", "character"):
        raise core.BuildError("Choose whether this is the build to follow or your character.")
    if not text:
        raise core.BuildError("Paste a code or choose a file first.")
    link = re.fullmatch(r"(?:https?://)?pobb\.in/([\w-]+)(?:/raw)?/?", text)
    if link:
        text = fetch(f"https://pobb.in/{link.group(1)}/raw")
    elif re.match(r"https?://", text):
        raise core.BuildError("Only pobb.in links can be read. For Mobalytics, Maxroll or PoE Vault, subscribe to the "
                              "build on their site. The game syncs it and it shows up in the list here.")
    data = game_data()
    if text.startswith("{"):
        if role == "character":
            raise core.BuildError("A .build file is a plan. Your character has to come from Path of Building 2.")
        if builds.ours(text):
            raise core.BuildError("That build was made here from another one. Follow the one it was made from.")
        core.parse_plan(text, data)
        suffix = ".build"
    else:
        text = core.decode_pob(text)
        core.parse_pob(text, data)
        suffix = ".xml"
    name = re.sub(r"[^\w .-]", "", body.get("name") or "").strip(" .")[:60] or time.strftime("Import %Y-%m-%d %H%M%S")
    path = IMPORTS / f"{role}-{name}{suffix}"
    path.write_text(text, encoding="utf-8")
    return {"id": file_id(path)}


def copy_sounds(chosen, folder):
    """Put our sounds beside the filter, where the game looks for them. A file that is already there is left alone."""
    for name in chosen.values():
        if name and (SOUNDS / name).exists() and not (folder / name).exists():
            shutil.copyfile(SOUNDS / name, folder / name)


def make_filter(body):
    plan, mine_path, result, _ = compare(body)
    base = pick(filter_files(), body.get("filter"))
    try:
        price_list = prices()
    except (OSError, ValueError, KeyError, core.BuildError):
        price_list = None  # the filter still works, and its notes say so
    answers = places.answers()
    options = {k: answers[k] for k in ("sound_from", "waystone_tier", "always_show", "sounds")}
    text, summary = loot.build_filter(base.read_text(encoding="utf-8"), filter_name(base), plan, result, game_data(),
                                      read_character(mine_path, game_data()), price_list, options)
    copy_sounds(answers["sounds"], OUT_FILTER.parent)
    OUT_FILTER.write_text(text, encoding="utf-8", newline="")
    with LOCK:
        pairs, who = load_json("pairs.json", {}), body.get("character")
        save_json("pairs.json", {**pairs, who: {**pairs.get(who, {}), "filter": body.get("filter")}})
    return {"name": OUT_FILTER.stem, **summary}


def filter_text(body):
    """The filter made last, for pasting into the player's own account page. Nothing is uploaded from here."""
    if not OUT_FILTER.exists():
        raise core.BuildError("Make the filter first.")
    return {"text": OUT_FILTER.read_text(encoding="utf-8")}


def page_closed(body):
    global PAGE_SEEN
    PAGE_SEEN = 0
    return {}


def compare_item(body):
    data = game_data()
    plan = read_build(pick(plan_files(), body.get("plan")), data)
    mine_path = pick(character_files(), body.get("character"))
    mine = read_character(mine_path, data)
    weights = assess_build(body, plan, mine)["weights"]["item"]
    with ITEM_LOCK:  # one calculator at a time
        result = item_check.check_item(character_text(mine_path)[0], body.get("item"))
    for slot in result["slots"]:
        slot["verdict"] = item_check.verdict(slot, weights)
    if result["slots"]:
        try:
            result["similar"] = shop.similar(result["raw"], result["slots"][0]["slot"], current_league(), mine["level"],
                                             currency=places.answers()["currency"])
        except (OSError, core.BuildError):  # the verdict is still useful without a link
            result["similar"] = None
    return item_check.plan_match(plan, mine, result)


GEM_REPORTS = {}  # the last report per save, because Path of Building takes a few seconds


def gem_report(body):
    path = pick(character_files(), body.get("character"))
    key = (str(path), path.stat().st_mtime, str(wearing(path)))
    with ITEM_LOCK:
        if key not in GEM_REPORTS:
            report = gems.report(character_text(path)[0])
            GEM_REPORTS.clear()
            GEM_REPORTS[key] = report
    return GEM_REPORTS[key]


HELD = {"Warstaff": "Staff", "Staff": "Caster Staff"}  # Path of Building calls a quarterstaff a Staff


def held_weapons(gear, data):
    """The kinds of weapon in both hands, as gems name them. None when one is not known, because then nothing can be ruled out."""
    held = [data["bases"].get(item["base"], {}).get("class") for slot, item in gear.items() if slot.startswith(("Weapon", "Offhand"))]
    return None if None in held else [HELD.get(x, x) for x in held] or ["None"]


def ask_context(body):
    """What the player has and what the plan uses, for lookup.py. A part that is not picked is None."""
    data, mine, plan = game_data(), None, None
    if body.get("character"):
        path = pick(character_files(), body["character"])
        build = read_character(path, data)
        stats = build["stats"]
        mine = {"level": build["level"], "saved": path.stat().st_mtime, "gems": [x for s in build["skills"] for x in s["ids"]],
                "spirit": stats.get("SpiritUnreserved"), "weapons": held_weapons(build["gear"], data),
                **{k.lower(): stats.get(k) for k in ("Str", "Dex", "Int")}}
    if body.get("plan"):
        path = pick(plan_files(), body["plan"])
        content = core.plan_content(path.read_text(encoding="utf-8"))[1] if path.suffix != ".xml" else {}
        levels = {}
        for x in content.get("skills") or []:  # a plan can list a skill once per stage: the lowest level is where it starts
            if isinstance(x, dict) and builds.interval_ok(x.get("level_interval")):
                levels[x["id"]] = min(x["level_interval"][0], levels.get(x["id"], 100))
        plan = {}
        for skill in read_build(path, data)["skills"]:
            row = plan.setdefault(skill["ids"][0], {"from": levels.get(skill["ids"][0]), "supports": []})
            row["supports"] += [x for x in skill["ids"][1:] if x not in row["supports"]]
    return mine, plan


def ask(body):
    """A question in plain words. The character and the plan are optional."""
    mine, plan = ask_context(body) if body.get("character") or body.get("plan") else (None, None)
    return lookup.ask(body.get("question") or "", *(body.get(k) for k in ("level", "weapon", "tag", "kind")), mine=mine, plan=plan)


SUGGESTIONS = {}  # the last answer per save, because Path of Building takes a few seconds


def first_supports(body):
    """Supports to socket now. `add` names skills the save does not have yet, `tier` is the highest uncut support level the player has."""
    path = pick(character_files(), body.get("character"))
    add, tier = body.get("add") or [], body.get("tier")
    if not (isinstance(add, list) and len(add) <= 9 and all(isinstance(x, str) for x in add)):
        raise core.BuildError("Skills to add have to be a list of up to 9 names.")
    key = str([str(path), path.stat().st_mtime, wearing(path), body.get("plan"), add, tier])
    with ITEM_LOCK:
        if key not in SUGGESTIONS:
            mine, plan = ask_context(body)
            made = suggest.now(character_text(path)[0], add, tier, mine=mine, plan=plan)
            SUGGESTIONS.clear()
            SUGGESTIONS[key] = made
        return SUGGESTIONS[key]


def shopping(body):
    plan, mine_path, result, _ = compare(body)
    data, league = game_data(), current_league()
    try:
        budget = max(0, int(body.get("budget") or 0))
    except (TypeError, ValueError) as error:
        raise core.BuildError("The budget has to be a whole number of exalted orbs.") from error
    rows = shop.shopping_list(plan, read_character(mine_path, data), result["gear"], data, league, budget, body.get("strict"),
                              currency=places.answers()["currency"])
    return {"league": league, "rows": rows}


@lru_cache(maxsize=1)
def passive_tree(install):
    return trees.load_passive(install)


def tree(body):
    """The passive tree: what is taken, what comes next and what is off the plan."""
    data, path = game_data(), pick(character_files(), body.get("character"))
    plan = read_build(pick(plan_files(), body.get("plan")), data)
    return trees.passive_view(plan, read_character(path, data), passive_tree(item_check.INSTALL), character_text(path)[0])


def game_build(body):
    """A build for the game's own planner, from the newest save and the plan. Only `save` writes it to the game's folder."""
    if not body.get("character") and not (body.get("plain") and body.get("plan")):
        raise core.BuildError("Add your character first. The Add build tab has the steps.")
    data, words = game_data(), own_notes(body)
    plan_path = pick(plan_files(), body["plan"]) if body.get("plan") else None
    plan = read_build(plan_path, data) if plan_path else None
    content = core.plan_content(plan_path.read_text(encoding="utf-8"))[1] if plan_path and plan_path.suffix != ".xml" else {}
    mine_path = pick(character_files(), body["character"]) if body.get("character") and not (plan and body.get("plain")) else None
    mine = read_character(mine_path, data) if mine_path else None

    def done(out, said=()):
        return {**out, "notes": [*said, *out["notes"]], "own": len(words), "saved": str(builds.save(out["text"], GAME)) if body.get("save") else None}

    if body.get("plain"):
        return done(builds.plain(plan or mine, content, data, words))
    result, _ = compare_builds(body, plan or mine, mine)
    view = nodes = report = None
    notes = []
    try:
        passives = passive_tree(item_check.INSTALL)
        view, nodes = trees.passive_view(plan or mine, mine, passives, character_text(mine_path)[0]), passives["nodes"]
    except core.BuildError as error:
        notes.append(f"No walking order for the passives. {error}")
    try:
        report = gem_report(body)
    except core.BuildError as error:
        notes.append(f"No gem levels or damage figures, because Path of Building could not work them out. {error}")
    when = time.strftime("%Y-%m-%d", time.localtime(mine_path.stat().st_mtime))
    out = builds.make(plan, content, mine, result, data, view, nodes, report, when, bool(body.get("stages")), words)
    return done(out, notes)


def own_notes(body):
    """The player's own notes for this build, or for the character when no build is followed."""
    return load_json("notes.json", {}).get(body.get("plan") or body.get("character"), {})


def keep_notes(body):
    """Take the notes out of a .build file the player wrote in, and keep them for this build. `clear` forgets them."""
    key = body.get("plan") or body.get("character")
    if not key:
        raise core.BuildError("Pick the build or character these notes are for first.")
    pick(plan_files() if body.get("plan") else character_files(), key)
    found = {}
    if not body.get("clear"):
        text = body.get("text") or ""
        if builds.ours(text):
            raise core.BuildError("That file was made here, so its notes are this tool's advice and not yours.")
        core.parse_plan(text, game_data())
        found = own.take(core.plan_content(text)[1])
        if not found:
            raise core.BuildError("That file has no notes in it.")
    with LOCK:
        kept = load_json("notes.json", {})
        kept.pop(key, None)
        save_json("notes.json", {**kept, key: found} if found else kept)
    return {"own": len(found)}


ATLAS = {}  # the loaded atlas tree, because reading it takes a moment


def atlas_data():
    raw = cached("atlas.json", 3 * 86400, lambda: json.loads(fetch(TABLES + "passive_skill_trees/Atlas.min.json")))
    if not ATLAS:
        ATLAS["tree"] = trees.load_atlas(json.dumps(raw))
    return ATLAS["tree"]


def atlas_plan(plan, aims):
    """Which guide or plan one atlas tree follows, in the user's words. Its targets are kept too, to tell when they change."""
    name, link, note = (str(plan.get(k) or "").strip()[:size] for k, size in (("name", 80), ("link", 300), ("note", 300)))
    if plan.get("tree") not in aims:
        raise core.BuildError("That atlas tree is not there any more. Load the page again.")
    if link and not re.fullmatch(r"https?://\S+", link):
        raise core.BuildError("The link has to start with http:// or https://.")
    return {plan["tree"]: {"name": name, "link": link, "note": note, "targets": aims[plan["tree"]]}} if name else {}


def atlas(body):
    """The atlas tree with the ticks, targets and plan names the user set. The game does not share them, so they are kept here."""
    with LOCK:
        kept = load_json("my-atlas.json", {"taken": [], "targets": []})
        view = trees.atlas_view(atlas_data(), body.get("taken", kept["taken"]), body.get("targets", kept["targets"]))
        if body.get("change"):
            made = trees.atlas_change(atlas_data(), view, body["change"])
            view = {**trees.atlas_view(atlas_data(), made["taken"], made["targets"]), "did": made["did"], "said": made["said"]}
        shown, plans = view.get("trees", []), kept.get("plans", {})
        aims = {t["id"]: sorted(n["id"] for n in t["map"]["nodes"] if n["target"]) for t in shown}
        if body.get("plan"):  # an empty name takes the plan off
            named = atlas_plan(body["plan"], aims)
            plans = {k: v for k, v in plans.items() if k != body["plan"]["tree"]} | named
        if body:
            save_json("my-atlas.json", {"taken": view["taken"], "targets": view["targets"], "plans": plans})
    for t in shown:
        plan = plans.get(t["id"])
        t["plan"] = plan and {"name": plan["name"], "link": plan["link"], "note": plan["note"], "changed": plan["targets"] != aims[t["id"]]}
    return view


def saved_mark(name):
    """Changes when what the user marked on the atlas or the masters does, so an open page can tell that it is behind."""
    path = CACHE / f"my-{name}.json"
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else ""


def atlas_page(body):
    """The atlas for the page, which sends one change at a time. A whole list may come from a page that has been open for
    hours, and would wipe what was ticked since."""
    if "taken" in body or "targets" in body or not isinstance(body.get("change", {}), dict):
        raise core.BuildError("This page is older than Ring of Exiles itself, so nothing was changed. Load the page again.")
    return {**atlas(body), "marks": saved_mark("atlas")}


def atlas_masters(body):
    """The atlas masters with what the user planned and took. The game does not share these either."""
    with LOCK:
        kept = masters.change(load_json("my-masters.json", {}), body)
        if body:
            save_json("my-masters.json", kept)
    return {**masters.view(kept), "marks": saved_mark("masters")}


def credits():
    return json.loads((HERE / "credits.json").read_text(encoding="utf-8"))


def fellowship():
    """The sites and tools that do the rest, grouped by what a player wants to know."""
    return json.loads((HERE / "fellowship.json").read_text(encoding="utf-8"))


GET = {"/api/state": state, "/api/setup": setup, "/api/credits": credits, "/api/fellowship": fellowship}
FILES = {"/": ("index.html", "text/html"), "/trees.js": ("trees.js", "text/javascript"),
         "/more.js": ("more.js", "text/javascript"), "/ask.js": ("ask.js", "text/javascript"),
         **{f"/sounds/{p.name}": (f"sounds/{p.name}", "audio/mpeg") for p in SOUNDS.glob("*.mp3")}}
POST = {"/api/game-build": game_build, "/api/notes": keep_notes, "/api/analyze": analyze, "/api/import": import_build, "/api/filter": make_filter, "/api/filter-text": filter_text,
        "/api/item": compare_item, "/api/closed": page_closed, "/api/update": update, "/api/shop": shopping, "/api/gems": gem_report, "/api/ask": ask, "/api/supports": first_supports,
        "/api/hide": hide, "/api/remove": remove, "/api/setup": save_setup, "/api/assess": assessment, "/api/answer": answer,
        "/api/wear": wear, "/api/tree": tree, "/api/atlas": atlas_page, "/api/masters": atlas_masters}


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, kind="application/json"):
        payload = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def run(self, action, *args):
        try:
            self.reply(200, action(*args))
        except core.BuildError as error:
            self.reply(400, {"error": str(error)})
        except (urllib.error.URLError, TimeoutError) as error:
            self.reply(502, {"error": f"Could not download that: {error}"})
        except Exception as error:  # the page should show a failure, not hang
            self.log_error("%r", error)
            self.reply(500, {"error": f"{type(error).__name__}: {error}"})

    def trusted(self):
        """Other websites must not be able to drive this server through the browser."""
        origin = self.headers.get("Origin")
        ok = self.headers.get("Host") in HOSTS and (not origin or urllib.parse.urlsplit(origin).netloc in HOSTS)
        if not ok:
            self.reply(403, {"error": "This page only answers on this PC."})
        return ok

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if not self.trusted():
            return
        if path in FILES:
            name, kind = FILES[path]
            self.reply(200, (HERE / name).read_bytes(), kind)
        elif path in GET:
            self.run(GET[path])
        else:
            self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if not self.trusted():
            return
        if self.path == "/api/quit" and self.headers.get("Content-Type") == "application/json":
            self.reply(200, {"quitting": True, "page_open": time.time() - PAGE_SEEN < PAGE_TIMEOUT})
            with LOCK:  # let a save finish first
                self.server.shutdown()
            return
        action, size = POST.get(self.path), int(self.headers.get("Content-Length") or 0)
        if not action or self.headers.get("Content-Type") != "application/json" or size > 10_000_000:
            self.reply(400, {"error": "Bad request"})
            return
        try:
            body = json.loads(self.rfile.read(size))
        except ValueError:
            body = None
        if not isinstance(body, dict):
            self.reply(400, {"error": "Bad request"})
            return
        self.run(action, body)

    def log_message(self, *args):
        pass


def ask_old_copy_to_quit():
    """The old copy's answer, or None if whatever is on the port is not a copy that can quit."""
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/quit", data=b"{}",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            answer = json.loads(response.read(1000))
    except (OSError, ValueError):
        return None
    return answer if isinstance(answer, dict) and answer.get("quitting") else None


def claim_port():
    """Start listening. A copy that is already running is replaced, so a restart always runs the current code.

    Returns the server (None if the port is taken) and whether the old copy's page is still open in a browser.
    """
    # On Windows, reuse lets two copies share the port. Elsewhere, a restart has to wait a minute without it.
    ThreadingHTTPServer.allow_reuse_address, ThreadingHTTPServer.allow_reuse_port = os.name != "nt", False
    answer = None
    for _ in range(50):
        try:
            return ThreadingHTTPServer(("127.0.0.1", PORT), Handler), bool(answer and answer.get("page_open"))
        except OSError:
            answer = answer or ask_old_copy_to_quit()
            if not answer:
                return None, False
            time.sleep(0.1)
    return None, False


def code_state():
    return {p.name: (p.stat().st_mtime_ns, p.stat().st_size) for p in HERE.glob("*.py") if not p.name.startswith("test_")}


def new_code(before):
    """True once the code on disk differs from what is running and all of it can be read as Python."""
    try:
        if code_state() == before:
            return False
        for name in code_state():
            compile((HERE / name).read_text(encoding="utf-8"), name, "exec")
    except (OSError, SyntaxError, ValueError):  # a file is still being written
        return False
    return True


def watch_code(server, before, changed):
    while not new_code(before):
        time.sleep(2)
    changed.set()
    with LOCK:  # let a save finish first
        server.shutdown()


def serve():
    before = code_state()
    IMPORTS.mkdir(parents=True, exist_ok=True)
    server, page_open = claim_port()
    if not server:
        sys.exit(f"Port {PORT} is in use and could not be taken over. Close any other Ring of Exiles tab, then try again.")
    print(f"Ring of Exiles is at http://127.0.0.1:{PORT}  (Ctrl+C stops it)")
    if page_open:
        print("The page is already open in your browser. That tab reloads itself within about a minute.")
    elif "--no-browser" not in sys.argv:
        webbrowser.open(f"http://127.0.0.1:{PORT}")
    changed = threading.Event()
    threading.Thread(target=watch_code, args=(server, before, changed), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    server.server_close()
    if changed.is_set():
        print("Ring of Exiles was updated. Starting the new version.", flush=True)
        sys.exit(RELOAD)


def show_problem(text):
    """A Windows message box, for when there is no terminal to print to."""
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, text, "Ring of Exiles", 0x10)  # 0x10: error icon


def main():
    """Run the server as a child, and start it again whenever its code has changed."""
    options = sys.argv[1:]
    windowless = sys.executable.lower().endswith("pythonw.exe") or (packaged.FROZEN and os.name == "nt")
    child = [sys.executable] if packaged.FROZEN else [sys.executable, __file__]
    # Without a terminal, printing fails unless it is sent somewhere.
    out, said = (subprocess.DEVNULL, subprocess.PIPE) if windowless else (None, None)
    try:
        while (done := subprocess.run([*child, "--serve", *options], stdout=out, stderr=said)).returncode == RELOAD:
            options = ["--no-browser"]
    except KeyboardInterrupt:
        sys.exit(0)
    if windowless and done.returncode:
        show_problem(done.stderr.decode(errors="replace").strip()[-1500:]
                     or f"Ring of Exiles stopped unexpectedly, exit code {done.returncode}.")
    sys.exit(done.returncode)


if __name__ == "__main__":
    packaged.prepare()
    serve() if "--serve" in sys.argv else main()
