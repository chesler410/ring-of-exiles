"""Ring of Exiles from the command line, for AI agents and scripts. Prints JSON. Run: python roe.py --help

Uses the same code, saves and settings as the page, and works whether or not the page is running.
"""
import argparse
import json
import sys
import urllib.error

import core
import server


def choose(entries, wanted, last, what):
    """An entry by id or part of its name, else the last one used, else the only one there is."""
    usable = [x for x in entries if not x.get("error")]
    if wanted:
        found = [x for x in usable if x["id"] == wanted] or [x for x in usable if x["name"].lower() == wanted.lower()] \
            or [x for x in usable if wanted.lower() in x["name"].lower()]
    else:
        found = [x for x in usable if x["id"] == last] or usable
    if len(found) == 1:
        return found[0]["id"]
    if not usable:
        raise core.BuildError(f"There is no {what} yet. Run: python roe.py import")
    names = "; ".join(f"{x['name']} ({x['id']})" for x in found or usable)
    raise core.BuildError(f"Say which {what} with --{what}. Choices: {names}")


def body(options, partly=False):
    """The same request the page would send. `partly` allows a missing plan or character, or "none" for neither of those listed.
    A choice made by name is remembered."""
    state = server.state()
    last = state["settings"]

    def one(entries, what):
        wanted = getattr(options, what)
        if "none" in (wanted, None if wanted else last.get(what)):
            if partly:
                return None
            raise core.BuildError(f"This needs a {what}. Name one with --{what}, or add one with: python roe.py import")
        if partly and not wanted and not any(not x.get("error") for x in entries):
            return None
        return choose(entries, wanted, last.get(what), what)

    character = one(state["characters"], "character")
    if options.character and character:  # its own build and goals, not those of the character before
        own = next(x for x in state["characters"] if x["id"] == character).get("last") or {}
        last = {**last, "plan": own.get("plan") or last.get("plan"), "character": character, "goals": own.get("goals")}
    plan = one(state["plans"], "plan")
    goals = last.get("goals") or {} if (plan, character) == (last.get("plan"), last.get("character")) else {}
    if options.plan or options.character:
        server.keep_choice(plan or "none", character or "none", goals)
    return {"plan": plan, "character": character, "goals": goals}


def read_text(path):
    if path in (None, "-"):
        return sys.stdin.read()
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except FileNotFoundError as error:
        raise core.BuildError(f"There is no file called {path}.") from error


def ask(options):
    """Needs nothing else. A named character or plan adds what the player has and can use."""
    context = body(options, partly=True) if options.character or options.plan else {}
    return server.ask({**context, "question": " ".join(options.question), **{k: getattr(options, k) for k in ("level", "weapon", "tag", "kind")}})


def setup(options):
    changes = {}
    for pair in options.answers:
        name, sign, value = pair.partition("=")
        if not sign:
            raise core.BuildError("Give answers as name=value, for example currency=exalted.")
        try:
            changes[name] = json.loads(value)
        except ValueError:  # plain text needs no quotes
            changes[name] = value
    return server.save_setup(changes) if changes else server.setup()


def make_filter(options):
    request, state = body(options), server.state()
    used = next((x["id"] for x in state["filters"] if x.get("in_use")), None)
    return server.make_filter({**request, "filter": choose(state["filters"], options.base, used, "base")})


def wear(options):
    state = server.state()
    request = {"character": choose(state["characters"], options.character, state["settings"].get("character"), "character")}
    return server.wear({**request, "off": options.slot} if options.off else {**request, "slot": options.slot, "item": read_text(options.file)})


def answer(options):
    if (options.value is None) != options.undo:
        raise core.BuildError("Give one of the answers the question offers, or --undo to take it back.")
    return server.answer({**body(options, partly=True), "id": options.question, "answer": options.value})


def passive_tree(options):
    """What the Trees tab shows, without the drawing."""
    return {k: v for k, v in server.tree(body(options)).items() if k != "map"}


def atlas(options):
    """Search the atlas, or set what is taken and wanted. Ids come from --find."""
    changes = {k: [x.strip() for x in v.split(",") if x.strip()] for k, v in (("taken", options.taken), ("targets", options.targets))
               if v is not None}
    view = server.atlas(changes)
    unknown = [x for k, ids in changes.items() for x in ids if x not in view[k]]
    if unknown:
        raise core.BuildError(f"Not on the atlas: {', '.join(unknown)}. Find ids with --find. The others were saved.")
    if options.find:
        words = options.find.lower().split()
        return [{"tree": t["name"], **{k: n[k] for k in ("id", "name", "kind", "stats")}} for t in view["trees"] for n in t["map"]["nodes"]
                if all(w in " ".join([n["name"], *n["stats"]]).lower() for w in words)]
    return {**view, "trees": [{k: v for k, v in t.items() if k != "map"} for t in view["trees"]]}


def game_build(options):
    """The in-game build as a preview. The file itself is only written where it is asked for."""
    made = server.game_build({**body(options, partly=True), "stages": options.stages, "plain": options.plain, "save": options.save})
    if options.file:
        with open(options.file, "x", encoding="utf-8", newline="\n") as handle:  # never over a file that is there
            handle.write(made["text"])
    return {k: v for k, v in made.items() if k != "text"}


def keep_notes(options):
    return server.keep_notes({**body(options, partly=True), **({"clear": True} if options.clear else {"text": read_text(options.file)})})


def import_build(options):
    return server.import_build({"role": options.role, "name": options.name or "", "text": options.link or read_text(options.file)})


def remove(options):
    return server.remove({"back" if options.back else "id": options.id})


COMMANDS = {
    "setup": (setup, "show what setup found, or save answers given as name=value"),
    "list": (lambda o: server.state(), "list the builds, characters and filters on this PC"),
    "assess": (lambda o: server.assessment(body(o, partly=True)), "what the build is, what it needs, and what is still unclear"),
    "answer": (answer, "answer one question from assess, by its id"),
    "check": (lambda o: server.analyze(body(o)), "compare the character with the build and rank what to fix"),
    "item": (lambda o: server.compare_item({**body(o), "item": read_text(o.file)}), "is this item better? Reads item text copied in game"),
    "wear": (wear, "count an item as worn until the next Path of Building save"),
    "gems": (lambda o: server.gem_report(body(o)), "what to level, and what each support adds"),
    "ask": (ask, "look up skills and supports in the game data, in plain words"),
    "supports": (lambda o: server.first_supports({**body(o, partly=True), "add": o.add, "tier": o.tier}), "which supports to put in each skill now, for any build"),
    "shop": (lambda o: server.shopping({**body(o), "budget": o.budget, "strict": o.strict}), "trade site searches, weakest slot first"),
    "tree": (passive_tree, "which passive points to take next, and which are off the plan"),
    "atlas": (atlas, "the cheapest way to the atlas points you want"),
    "build": (game_build, "a build for the game's own planner: next points, gem swaps and gear notes for this character"),
    "notes": (keep_notes, "keep your own notes from a .build file you wrote in, and put them in every build made from now on"),
    "filter": (make_filter, "write the Ring of Exiles loot filter"),
    "prices": (lambda o: server.prices(), "currency, rune, essence and gem prices, if live_prices is on"),
    "links": (lambda o: server.fellowship(), "sites and tools for prices, guides, filters and lookups"),
    "import": (import_build, "add a build or character from a code, a pobb.in link or a file"),
    "remove": (remove, "take a build or filter off the lists, by its id from list. Its file is kept and can be put back"),
    "credits": (lambda o: server.credits(), "who made the things this uses"),
}


def parser():
    top = argparse.ArgumentParser(prog="roe.py", description="Ring of Exiles from the command line. Prints JSON.")
    commands = top.add_subparsers(dest="command", required=True)
    made = {name: commands.add_parser(name, help=text) for name, (_, text) in COMMANDS.items()}
    for name in set(made) & {"check", "item", "gems", "shop", "filter", "assess", "answer", "tree", "build", "notes", "ask", "supports"}:
        more = ', or "none" if it is not listed' if name in ("assess", "answer", "build", "notes", "supports") else ""
        made[name].add_argument("--plan", help="id or part of the name; the last one used if left out" + more)
        made[name].add_argument("--character", help="id or part of the name; the last one used if left out" + more)
    made["setup"].add_argument("answers", nargs="*", metavar="name=value")
    made["ask"].add_argument("question", nargs="*", help='for example: "ready stance", "supports for cyclone", "what gives frenzy charges"')
    made["ask"].add_argument("--level", type=int, help="character level: only gems it can use")
    made["ask"].add_argument("--weapon", help="only skills for this weapon, such as sword")
    made["ask"].add_argument("--tag", help="only gems with this tag, such as lightning")
    made["ask"].add_argument("--kind", choices=("skill", "support"))
    made["supports"].add_argument("--add", action="append", default=[], metavar="SKILL", help="a skill the save does not have yet; can be repeated")
    made["supports"].add_argument("--tier", type=int, help="the highest uncut support gem level you have; that of your best support if left out")
    made["answer"].add_argument("question", help="the id of the question")
    made["answer"].add_argument("value", nargs="?", help="one of the options it offers")
    made["answer"].add_argument("--undo", action="store_true", help="take the answer back")
    made["atlas"].add_argument("--find", help="words in a point's name or effect")
    made["atlas"].add_argument("--taken", help="ids you have in game, with commas; replaces the saved list")
    made["atlas"].add_argument("--targets", help="ids you want, with commas; replaces the saved list")
    made["wear"].add_argument("slot", choices=server.worn.SLOTS, metavar="slot", help="one of: " + ", ".join(server.worn.SLOTS))
    made["wear"].add_argument("--character", help="id or part of the name; the last one used if left out")
    made["wear"].add_argument("--off", action="store_true", help="take it off again")
    for name in ("item", "import", "wear", "notes"):
        made[name].add_argument("file", nargs="?", help="a file to read; standard input if left out")
    made["remove"].add_argument("id", help="its id under plans or filters, or with --back its id under removed")
    made["remove"].add_argument("--back", action="store_true", help="put it back where it was")
    made["import"].add_argument("--role", choices=("plan", "character"), required=True)
    made["import"].add_argument("--name")
    made["import"].add_argument("--link", help="a pobb.in link, instead of a file")
    made["shop"].add_argument("--budget", type=int)
    made["shop"].add_argument("--strict", choices=("easy", "normal", "strict"), default="normal")
    made["build"].add_argument("--file", help="also write it to this new file")
    made["build"].add_argument("--save", action="store_true", help="also put it in the game's BuildPlanner folder, as Ring of Exiles.build")
    made["build"].add_argument("--stages", action="store_true", help="give each coming passive its level as a level range. Not checked in game")
    made["build"].add_argument("--plain", action="store_true", help="only the build as it is, with no advice. Needs no character")
    made["notes"].add_argument("--clear", action="store_true", help="forget the notes kept for this build")
    made["filter"].add_argument("--base", help="the filter to start from; the one the game uses if left out")
    return top


def main(words=None):
    options = parser().parse_args(words)
    server.IMPORTS.mkdir(parents=True, exist_ok=True)
    try:
        result = COMMANDS[options.command][0](options)
    except (core.BuildError, OSError, urllib.error.URLError) as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
