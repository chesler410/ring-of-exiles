# Mac and Linux

Researched 2026-12-19 against Path of Building 2 (PoB) v0.26.0. **Nobody has used it on a Mac or Linux PC yet.** Windows is the only
system it was really used on. The tests pass on GitHub's Mac and Linux machines (2026-12-19), with made-up data and without Path of Building.

## Short answer

Likely to work. PoB's calculator is plain Lua, and PoB's own tests run it on Linux for every change. The tool now has the code for it, but
**that code has never run on a Mac or on Linux.** It needs one thing the system may not have: a **recent LuaJIT, from July 2026 or later**.
None of PoB's other Windows DLLs are needed for what we use.

## Proven here (on Windows)

PoB's files were copied to a scratch folder and files were removed until something broke.

| Test | Result |
|---|---|
| All DLLs removed except `lua51.dll` | Stops: `module 'lua-utf8' not found` |
| Same, plus a one-line stand-in for `lua-utf8` | Works. 891 of 891 totals, the item check and the gem report match the full install exactly |
| A LuaJIT from another program, version 2.1.0-beta3 | Fails: `Modules/Main.lua:340: '=' expected near '+'` |
| PoB's own Lua | LuaJIT 2.1.1784580905, which is 2026-07-20 |
| File name upper and lower case, 158 checked references | No mismatch, so a case-sensitive disk should be fine |

One real save was used, so another build might reach code that this one does not.

Which DLLs matter for `stats.lua`, `compare.lua` and `gems.lua`:

| File | Needed? | Why |
|---|---|---|
| `lua51.dll` | Yes | This is LuaJIT. Mac and Linux need their own |
| `lua-utf8.dll` | No | Only text boxes and number formatting use it. Lua's own `string` is enough here |
| `lcurl.dll`, `libcurl.dll` | No | Downloads. PoB's headless file skips it |
| `socket.dll` | No | Only the sign-in helper |
| `lzip.dll` | No | Never loaded in these runs |
| `SimpleGraphic.dll` and the rest | No | The window and graphics |

## Read about, not tested

- PoB's tests run on Linux (Alpine) with LuaJIT built from source, and its CI runs `luajit HeadlessWrapper.lua`:
  [test.yml](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/.github/workflows/test.yml),
  [Dockerfile](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/Dockerfile).
  The public image is `ghcr.io/pathofbuildingcommunity/pathofbuilding-tests`, linux/amd64 only.
- **Too old fails.** PoB now uses `+=`, which LuaJIT gained on 2026-07-20:
  [commit a2ce8114](https://github.com/LuaJIT/LuaJIT/commit/a2ce8114f107464473070427e69e84f4923bd08a). Linux packages are often older.
- **Too new also fails, without a fix.** Since 2026-10-20 LuaJIT reads a first line starting with `#` as an instruction
  ([commit c41d727d](https://github.com/LuaJIT/LuaJIT/commit/c41d727d)), and `Launch.lua` and `HeadlessWrapper.lua` start with `#@`.
  The [pob-mcp notes](https://github.com/ianderse/pob-mcp#2-choose-a-compatible-luajit-interpreter) report the error. Homebrew's
  [current luajit](https://github.com/Homebrew/homebrew-core/blob/HEAD/Formula/l/luajit.rb) is newer than that, so Mac users would hit it.
  `pob/start.lua` blanks that line.

## What the tool does

| File | Change | How sure |
|---|---|---|
| `pob/start.lua` | Blanks a first line starting with `#`, and uses a stand-in when `lua-utf8` is missing | **Proven here** on Windows |
| `item_check.py` | Looks for `Launch.lua`, not `lua51.dll` | **Proven here** on Windows |
| `item_check.command()` | Off Windows, runs `luajit` with PoB's folder as the working folder | **Untested on Mac and Linux** |
| `pob/host.py` | No change. Only Windows uses it | |

- `luajit` is found on the `PATH`. Set `ROE_LUAJIT` to use another one. If there is none, the page says what to install.
- A LuaJIT that is too old is named as the problem. Seen here with the 2.1.0-beta3 one.
- The route for other systems was tried on Windows with a small program standing in for `luajit`. The gem report was identical. That checks our side
  of it, not LuaJIT on those systems.
- Windows gives the same output as before: totals, gem report, and the item check for 16 real items (apart from the new armour and evasion
  values in the item check).

## Ways to get PoB there

PoB itself is Windows only. Its guide says to use Wine on Linux:
[CONTRIBUTING.md](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/CONTRIBUTING.md).

| Option | System | Notes |
|---|---|---|
| [Rusty Path of Building](https://github.com/meehl/rusty-path-of-building) | Linux first, also Mac | On [Flathub](https://flathub.org/en/apps/community.pathofbuilding.PathOfBuilding). Downloads PoB's own Lua files, so our scripts can use them. Its LuaJIT is inside the program, so a separate one is still needed |
| [PathOfBuilding-Mac](https://github.com/stevschmid/PathOfBuilding-Mac) | Mac, M1 and later | Has a PoE2 version. Same point about LuaJIT |
| Wine, Bottles or Lutris | Linux | Players report it works, with sign-in trouble for some: [693](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/issues/693), [1324](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/issues/1324) |
| PoB's official native work | Both | Open, not merged: [Linux](https://github.com/PathOfBuildingCommunity/PathOfBuilding-SimpleGraphic/pull/98), [Mac](https://github.com/PathOfBuildingCommunity/PathOfBuilding-SimpleGraphic/pull/111) |

With Wine, PoB's Lua files are ordinary files in the Wine folder, so a native `luajit` should be able to use them. Untested.

## Where files live

`My Games/Path of Exile 2` below holds filters, `BuildPlanner` and `OnlineBuildPlans`, as seen on Windows.

### Game

| System | Folder | Source |
|---|---|---|
| Windows | `Documents/My Games/Path of Exile 2` | Seen here |
| Linux, Steam | `~/.steam/steam/steamapps/compatdata/2694490/pfx/drive_c/users/steamuser/Documents/My Games/Path of Exile 2` | [GamingOnLinux](https://www.gamingonlinux.com/2024/12/path-of-exile-2-now-in-early-access-and-it-works-on-steam-deck-linux/comment_id=273704), for the config file. Steam app id is 2694490 |
| SteamOS | `/home/deck/.local/share/Steam/steamapps/compatdata/<id>/pfx/...`, then as above | [GGG's docs](https://www.pathofexile.com/developer/docs/game) show the id 2315204395, not 2694490. Perhaps a non-Steam install. So search every `compatdata/*` folder |
| Mac, CrossOver | `drive_c/users/crossover/Documents/My Games/Path of Exile 2` in the bottle. A player says `~/Documents/My Games/Path of Exile 2` opens it too | [GGG forum](https://pathofexile.com/forum/view-thread/3589326/page/3) |
| Mac, native | **Unknown** | See below |

A native Mac client came with 1.0 on 2026-12-11, for M1 Pro, M2 and later: [games.gg](https://games.gg/path-of-exile-2/guides/path-of-exile-2-mac-requirements-install-fixes/),
[gaming.net](https://www.gaming.net/path-of-exile-mac-requirements-guide/). GGG's own announcement was not found. Neither that nor GGG's docs give
its folders. Do not guess: ask the player to find Item Filter in the game's options, press the folder button, and paste the path.

Steam libraries can sit on other disks. `steamapps/libraryfolders.vdf` in the Steam folder lists them (from general knowledge, not checked).

### Path of Building 2

| Install | Lua files | Saves |
|---|---|---|
| Windows | `%APPDATA%/Path of Building Community (PoE2)` | `Documents/Path of Building (PoE2)/Builds` |
| Rusty, Linux | `~/.local/share/RustyPathOfBuilding2` | `userdata/Path of Building (PoE2)/Builds` inside that folder |
| Rusty, Flathub | Probably `~/.var/app/community.pathofbuilding.PathOfBuilding/data/RustyPathOfBuilding2` | As above |
| PathOfBuilding-Mac | `~/Library/Application Support/PathOfBuildingMacPoE2/src` | `~/Library/Application Support/Path of Building (PoE2)/Builds` |
| Wine | `drive_c/users/<user>/AppData/Roaming/Path of Building Community (PoE2)` | `drive_c/users/<user>/Documents/Path of Building (PoE2)/Builds` |

Setup (`places.py`) looks in the Rusty and PathOfBuilding-Mac folders too, but that was never tried on those systems.

The Windows row was seen here. The others were worked out from each project's source
([Rusty](https://github.com/meehl/rusty-path-of-building/blob/HEAD/src/args.rs),
[Mac](https://github.com/stevschmid/PathOfBuilding-Mac/blob/HEAD/MACOS_PORT.md)), or from how Flatpak and Wine normally lay out folders.
The player can also move the saves folder in PoB's options.

## Before saying "supported"

1. Run `stats.lua` on Linux and on a Mac with a current LuaJIT, and compare with the Windows numbers for the same save. Floating point may differ in the
   last digits, so compare rounded values.
2. GitHub's test machines can do this for free on a public repo, but they need PoB's files and a LuaJIT download, so that is a step for later.
3. Have one Linux and one Mac player confirm the folders.

Until then, say: "Windows is tested. On Mac and Linux the page may work, and item checks need LuaJIT."

Docker was installed here but stopped, and no Linux with Lua was present. Nothing was installed or started, so nothing was proven on Linux.
