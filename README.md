# Ring of Exiles

Compares your Path of Exile 2 character with the build you follow, and tells you what to fix first. It runs on your own PC,
for any class and any build.

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.

> **Use it at your own risk.** Grinding Gear Games has not reviewed or approved this tool. Its rules warn that using programs that interact with the game or its files can cost you your account. Ring of Exiles never touches the running game. It reads the builds, filters and settings the game keeps in your Documents folder, and writes only its own filter and build file there, when you ask.
> See [the rules as we read them](docs/LICENCES.md#grinding-gear-games).

## What it does

- **Finds out what you are building.** Class, main skill, how it deals damage, how it stays alive. It asks when it is not sure.
- **Ranks what to fix first** across gems, passives, gear, resistances, mana and Spirit.
- **Is this item better?** Copy an item in game, paste it, and Path of Building 2 does the sums. Put it on, press one button, and everything counts it.
- **Gems:** what to level, and what each support really adds.
- **Trees:** your next passive points in order, and the shortest way to the atlas points you want. Each atlas tree can say which guide or plan it follows. The atlas masters are there too.
- **Into the game:** makes a file for the game's own Build Planner from your save and your plan, with your next points, gem swaps and what to look for in each
  slot. How it looks in game has not been checked yet. It can also turn a Path of Building code into a game file as it is, and it keeps your own
  notes from one export to the next.
- **Shop:** trade site searches for your weakest slots, in the currency you choose.
- **Loot filter:** adds possible upgrades, map items and its own sounds to a copy of your filter.
- **Fellowship:** no single tool does it all, so this one links to those that do the rest better: prices, guides, filters, crafting and lookups.

## Download

| Your PC | Download | Then |
|---|---|---|
| **Windows** | [Ring-of-Exiles-Windows.zip](https://github.com/chesler410/ring-of-exiles/releases/latest/download/Ring-of-Exiles-Windows.zip) | Extract all of it, open **Ring of Exiles.exe** |
| **Mac**, M1 or later | [Ring-of-Exiles-Mac.zip](https://github.com/chesler410/ring-of-exiles/releases/latest/download/Ring-of-Exiles-Mac.zip) | Open the zip, then **Ring of Exiles** |
| **Linux**, 64-bit Intel or AMD | [Ring-of-Exiles-Linux.zip](https://github.com/chesler410/ring-of-exiles/releases/latest/download/Ring-of-Exiles-Linux.zip) | Extract all of it, open **Ring of Exiles** in the folder |

There is nothing to install. [Path of Building 2](https://pathofbuilding.community/) is needed for your character, item checks and gem tests.

**Your PC may warn you the first time,** because the download is not signed. Only continue if you got it from this page.
- **Windows:** choose **More info**, then **Run anyway**.
- **Mac:** close the warning, open **System Settings**, **Privacy & Security**, and choose **Open Anyway**.

Windows is the only system it was really used on. The Mac and Linux downloads were only started and checked by a build machine, and item checks
there also need LuaJIT. See [Mac and Linux](docs/PLATFORMS.md).

## Start

1. Open the program. It has no window of its own: the page opens in your browser at http://127.0.0.1:8777.
2. It asks where your game files are. Windows, Linux and Mac keep them in different places, so check its guesses.
3. In Path of Building 2, import your character and save it.
4. Follow a build on Mobalytics, Maxroll or PoE Vault with your game account linked, and the game brings it to your PC. Or paste a
   pobb.in link in the **Add build** tab.

You can change the folders later in the **Setup** tab. The tool keeps running after you close the page: press **Stop** in the Setup tab to stop it.

**Updates:** the page tells you when a new version is out. Download it and open it instead of the old one. Your builds and settings stay. You can turn
the check off in the Setup tab.

**With Python instead:** get the source, then open **Ring of Exiles.cmd** on Windows or run `sh ring-of-exiles.sh` on Mac and Linux. It was tested
on Python 3.14, and there is nothing else to install.

## Connect your preferred AI agent, if you want

Everything above works without one. An agent adds the conversation: it asks what you are after, explains the advice, and works through
upgrades with you.

An agent needs the source and [Python](https://www.python.org/downloads/), not only the download. It finds what you set up in the download by itself.

Open your agent in the source folder and type `/ring-of-exiles`, or say:

> Use the ring-of-exiles skill in this folder to help with my Path of Exile 2 build. Start by finding out what I am building.

It is written for agents that run on your PC and read Agent Skills, such as Claude Code, Codex, Gemini CLI, Copilot and Cursor. A chat page
in a browser cannot see your files. [Which agents, and how](docs/AGENTS-SUPPORT.md).

The company behind your agent sees what the agent reads, which can include your character and build.

## Good to know

- **It is as fresh as your last save in Path of Building 2.** Grinding Gear Games is not accepting new apps right now, so a tool like this
  cannot read your character live. [What else was looked at](docs/LIVE-STATS.md).
- **A filter cannot read an unidentified item.** It marks what could be good. Identify it, then check it.
- **It has no prices.** The Fellowship tab links to poe.ninja for currency and Exiled Exchange 2 for single items.
- **Scores are judgement calls.** Gear is compared with the build's ideal items, so a low gear score is normal while leveling.
- **It never buys, trades, signs in or asks for a password.**

## Your data

Your builds, settings and answers stay on your PC. Do not share that folder:
- **Windows:** `%LOCALAPPDATA%\Ring of Exiles`
- **Mac:** `~/Library/Application Support/Ring of Exiles`
- **Linux:** `~/.local/share/ring-of-exiles`
- **With Python:** `cache` in the source folder

Once a day it asks GitHub for the newest version number. The tool downloads public game tables,
and opens a pobb.in link if you paste one. It sends no character data. Its trade links contain the stats to search
for, and go out only when you click them.

It writes into the game's folder only when you make a filter or press **Save to the game's folder**: `Ring of Exiles.filter` with the sound files it
uses, and `Ring of Exiles.build`.

## Made possible by

[Path of Building Community](https://pathofbuilding.community/) ([source](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2)),
[repoe-fork](https://repoe-fork.github.io/poe2/), [poe.ninja](https://poe.ninja/poe2),
[NeverSink](https://github.com/NeverSinkDev/NeverSink-Filter-for-PoE2), [FilterBlade](https://www.filterblade.xyz/?game=Poe2),
[Exiled Exchange 2](https://kvan7.github.io/Exiled-Exchange-2/), [pobb.in](https://pobb.in/), [Mobalytics](https://mobalytics.gg/poe-2),
[Maxroll](https://maxroll.gg/poe2), [PoE Vault](https://www.poe-vault.com/poe2) and [Grinding Gear Games](https://www.grindinggear.com/).

The Credits tab says what each one does here and how to support them. Licences are in [docs/LICENCES.md](docs/LICENCES.md).

## Licence

[MIT](LICENSE) for this project's own code and sounds. Path of Exile 2's names and data belong to Grinding Gear Games and are not covered. The two
Path of Building files in `pob` keep [their own MIT notice](pob/LICENSE.md).

## For developers

Python standard library only, one page, no build step. `python -m unittest` runs the tests, and they need no game files.
Read [docs/NOTES.md](docs/NOTES.md) first. It also says how to make a release.
