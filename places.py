"""Where things are on this PC, and the few answers setup needs. Looks first, and only asks for what it cannot find.

Answers are kept in setup.json in the data folder, which never goes into the repo.
"""
import json
import os
import re
import sys
from pathlib import Path

import core
import packaged

SETUP = packaged.data_folder() / "setup.json"
FOLDERS = {
    "game": "The game's own folder, with filters and synced builds",
    "pob_builds": "Path of Building 2 saves",
    "pob_install": "Path of Building 2 itself, for item and gem calculations",
}
CURRENCIES = ("exalted", "divine", "chaos", "any")
GUIDE = "In the game's options, find Item Filter. The folder button beside it opens this folder."
HINTS = {  # where each system usually keeps them. Only Windows was seen on a real PC
    "win32": {"game": "Usually Documents, My Games, Path of Exile 2. " + GUIDE,
              "pob_builds": "Usually Documents, Path of Building (PoE2), Builds.",
              "pob_install": "The folder with Path of Building's own files, such as Launch.lua."},
    "darwin": {"game": "No usual place is known for the Mac version yet. " + GUIDE,
               "pob_builds": "With PathOfBuilding-Mac, usually Library, Application Support, Path of Building (PoE2), Builds.",
               "pob_install": "The folder with Path of Building's own files, such as Launch.lua."},
    "linux": {"game": "Usually inside Steam's compatdata folder, under drive_c, users, steamuser, Documents, My Games. " + GUIDE,
              "pob_builds": "Inside your Wine folder or Rusty Path of Building's folder. It ends in Path of Building (PoE2), Builds.",
              "pob_install": "The folder with Path of Building's own files, such as Launch.lua."},
}
DEFAULTS = {"about": "", "folders_checked": False, "league": "", "currency": "exalted", "sound_from": 5, "waystone_tier": 1, "always_show": [], "update_check": True, "live_prices": False,
            "sounds": {"jackpot": "roe_jackpot.mp3", "great": "roe_great.mp3", "good": "roe_good.mp3", "upgrade": "roe_upgrade.mp3"}}
STEAM_ID = "2694490"  # Path of Exile 2 on Steam, which names its Proton folder on Linux


def documents():
    """The real Documents folder. OneDrive and company PCs move it, so Windows is asked instead of guessing."""
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                return Path(os.path.expandvars(winreg.QueryValueEx(key, "Personal")[0]))
        except OSError:
            pass
    return Path.home() / "Documents"


def candidates(name):
    """Likely folders, best first. Only the Windows ones have been tried on a real PC."""
    home, docs = Path.home(), documents()
    app, saves, game = "Path of Building Community (PoE2)", "Path of Building (PoE2)", Path("My Games") / "Path of Exile 2"
    if sys.platform == "win32":
        roaming = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
        data = Path(os.environ.get("PROGRAMDATA") or "C:/ProgramData")
        return {"game": [docs / game], "pob_builds": [docs / saves / "Builds"], "pob_install": [roaming / app, data / app]}[name]
    if sys.platform == "darwin":
        library = home / "Library" / "Application Support"
        return {"game": [docs / game], "pob_builds": [library / saves / "Builds", docs / saves / "Builds"],
                "pob_install": [library / "PathOfBuildingMacPoE2" / "src", library / app, home / app]}[name]
    steam = [home / ".steam" / "steam", home / ".local" / "share" / "Steam",
             home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam"]
    for library in list(steam):  # games can sit on other disks, which Steam lists here
        try:
            steam += map(Path, re.findall(r'"path"\s+"([^"]+)"', (library / "steamapps" / "libraryfolders.vdf").read_text(encoding="utf-8")))
        except OSError:
            pass
    # Proton names this folder after the Steam app, or after a random number if the game was added by hand.
    prefixes = [s / "steamapps" / "compatdata" / STEAM_ID for s in steam]
    prefixes += [x for s in steam for x in sorted(s.glob("steamapps/compatdata/*")) if (x / "pfx").is_dir() and x not in prefixes]
    users = [x / "pfx" / "drive_c" / "users" / "steamuser" for x in prefixes]
    wine = home / ".wine" / "drive_c" / "users" / home.name
    rusty = [home / ".local" / "share" / "RustyPathOfBuilding2",
             home / ".var" / "app" / "community.pathofbuilding.PathOfBuilding" / "data" / "RustyPathOfBuilding2"]
    return {"game": [u / "Documents" / game for u in users] + [docs / game],
            "pob_builds": [r / "userdata" / saves / "Builds" for r in rusty] + [docs / saves / "Builds"] + [u / "Documents" / saves / "Builds" for u in [wine, *users]],
            "pob_install": rusty + [u / "AppData" / "Roaming" / app for u in [wine, *users]] + [home / app]}[name]


def saved():
    try:
        found = json.loads(SETUP.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def answers():
    kept = saved()
    return {**DEFAULTS, **kept, "sounds": {**DEFAULTS["sounds"], **kept.get("sounds", {})}}


def find(name):
    """The folder to use: the saved answer, else the first candidate that exists, else the first candidate."""
    chosen = saved().get(name)
    if chosen:
        return Path(chosen)
    options = candidates(name)
    return next((p for p in options if p.is_dir()), options[0])


def report():
    return {name: {"path": str(find(name)), "found": find(name).is_dir(), "what": what, "chosen": bool(saved().get(name)),
                   "hint": HINTS.get(sys.platform, HINTS["linux"])[name], "looked": [str(p) for p in candidates(name)]}
            for name, what in FOLDERS.items()}


def whole(name, value, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise core.BuildError(f"{name} has to be a number from {low} to {high}.")


def save(changes):
    """Check every answer before keeping any of them. An empty answer goes back to the default."""
    for name, value in changes.items():
        if name not in FOLDERS and name not in DEFAULTS:
            raise core.BuildError(f"Setup has no question called {name}.")
        if value in ("", None):
            continue
        if name in FOLDERS and not (isinstance(value, str) and Path(value).is_absolute() and Path(value).is_dir()):
            raise core.BuildError(f"That folder is not there: {value}")
        if name == "currency" and value not in CURRENCIES:
            raise core.BuildError("Search prices in one of: " + ", ".join(CURRENCIES) + ".")
        if name == "league" and not (isinstance(value, str) and re.fullmatch(r"[\w' ()-]{1,60}", value)):
            raise core.BuildError("That does not look like a league name.")
        if name == "about" and not (isinstance(value, str) and len(value) <= 1000):
            raise core.BuildError("Keep what you say about your build under 1000 letters.")
        if name in ("folders_checked", "update_check", "live_prices") and not isinstance(value, bool):
            raise core.BuildError(f"{name} has to be true or false.")
        if name == "sound_from":
            whole("The price that plays a sound", value, 1, 100000)
        if name == "waystone_tier":
            whole("The Waystone tier", value, 1, 16)
        if name == "always_show" and not (isinstance(value, list) and len(value) <= 100
                                          and all(isinstance(x, str) and re.fullmatch(r"[^\"\r\n]{1,80}", x) for x in value)):
            raise core.BuildError("Items to always show have to be a list of item names.")
        if name == "sounds" and not (isinstance(value, dict) and set(value) <= set(DEFAULTS["sounds"]) and all(
                x == "" or isinstance(x, str) and re.fullmatch(r"[\w .-]{1,80}\.(mp3|wav|ogg)", x) for x in value.values())):
            raise core.BuildError("Sounds have to be file names such as my-sound.mp3, for: " + ", ".join(DEFAULTS["sounds"]) + ".")
    kept = {k: v for k, v in {**saved(), **changes}.items() if v not in ("", None)}
    SETUP.parent.mkdir(parents=True, exist_ok=True)
    SETUP.write_text(json.dumps(kept, indent=1), encoding="utf-8")
    return answers()
