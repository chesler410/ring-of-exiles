# Notes for developers

## Files

| File | Job |
|---|---|
| `server.py` | The local page's server, on 127.0.0.1 only. Downloads, caches and endpoints |
| `roe.py` | The same features as JSON commands, for agents and scripts |
| `core.py` | Reads builds and saves, compares them, ranks the gaps |
| `assess.py` | Works out what a build is, its goals and what matters for it, and what to ask |
| `places.py` | Finds the folders and keeps the setup answers |
| `builds.py` | Writes a `.build` file for the game's own planner. The format is in `docs/BUILD-FILES.md` |
| `notes.py` | The player's own notes on a build, kept apart so a new export does not lose them |
| `loot.py` | Writes the filter |
| `shop.py` | Writes trade site searches |
| `trees.py`, `trees.js` | Passive and atlas trees |
| `masters.py` | The atlas masters, typed in by hand because the game data tables do not list them |
| `item_check.py`, `gems.py`, `worn.py`, `pob/` | Run Path of Building 2's own calculator without a window |
| `lookup.py`, `pob/lookup.lua` | Answers questions about skills and supports from the game data |
| `suggest.py`, `pob/supports.lua` | Which supports to put in a character's skills now, for any build |
| `index.html`, `more.js`, `ask.js` | The page. `ask.js` is the Ask box and its answers |
| `make_sounds.py`, `sounds/` | The drop sounds, made from scratch by code |
| `.claude/skills`, `.agents/skills` | The same skill twice, because agents look in different places. A test keeps them equal |

## Where things come from

| What | Source |
|---|---|
| Build to follow | Plans the game synced (`OnlineBuildPlans`), `.build` files in `BuildPlanner`, or imports |
| Your character | Path of Building 2 saves, or an imported code or `.xml` |
| Filters | `.filter` files and the synced online filters |
| Prices | poe.ninja, refreshed hourly |
| Game data | repoe-fork tables, refreshed every 3 days. The passive tree comes from the installed Path of Building 2 |

## Behaviour worth knowing

- The server restarts when its code changes, and open pages reload. Starting it again replaces the running copy.
- The page rechecks every 8 seconds. `cache/` can be deleted, but that also deletes imported and removed builds, removed filters, answers and atlas ticks.
- **Atlas changes** go to the server one at a time (`{"change": {"take": [id]}}`, or `drop`, `aim`, `unaim`), and whole lists from the page are
  refused, because a tab that was open for hours used to wipe newer ticks. `roe.py atlas --taken` still replaces the whole list. Taking a far
  point takes the way there, and nothing is unticked that would cut off other ticks. Undo lives in the page, so a reload forgets it.
- **Several tabs:** `/api/state` carries a mark for the atlas and the masters, and a tab that is behind draws them again. Only a choice made on
  the page saves the plan, character and goals. A tab that just checks again sends `background` and follows a choice made elsewhere.
- **Swapping characters:** `cache/pairs.json` keeps the build, goals and starting filter each character had last. Picking a character brings
  them back, and a new character gets the newest build for its class. There is still one "Ring of Exiles.filter", so make it again after a swap.
- **Removing** a build or filter moves its file to `cache/removed`, listed in `cache/removed.json`, and it can be put back. Synced files are left
  alone, because they belong to the account. They can only be hidden. The filter the game is using cannot be removed.
- Scores: points lost divided by effort (respec, then gems, then gear). Weights are judgement calls, in `core.py` and `assess.py`.
- **Rolls:** Path of Building saves a roll as a range and a place in it, `{range:0.75}+(41-45)%`. `core.rolled` turns that into the real number. A plan that
  names a range is met by its low end.
- **Quest rewards:** Path of Building's import can leave every campaign reward off, so Spirit, resistances and mana read low. The last save that had
  them is kept in `cache/quests.json` and put back on a working copy. The save itself is never changed.
- **Trade links** only search. Stat ids come from Path of Building's `Data/TradeSiteStats.lua`.
- **Gem damage** treats each skill alone, cast without a break. Combos are not counted.
- **Asking about gems:** `lookup.ask` returns a `kind`, a sentence in `say`, and `data` with the version and date. Path of Building reads its own tables once
  and `cache/gem-lookup.json` keeps them until its files change. A gem's tier is the lowest uncut gem level it is made from. Whether a gem
  "gives" or "uses" something is read from the wording of one sentence, so that sentence must always be shown with it. The support rules copy
  `canGrantedEffectSupportActiveSkill`, and a test compares every pair with the original when Path of Building is installed.
- **Supports for now:** Path of Building tries every support that fits, in every part of every skill, on a copy of the save. The enemy on that copy
  is an ordinary one of the character's own level, because the default is a level 82 boss that a new character mostly misses. The gain adds up the
  parts of a skill, so it ranks supports and is not real damage per second. When the sums show no difference the gain is null, never 0. The number
  of sockets (2) and the highest uncut support level (that of the best support in use) are assumptions, and the answer gives both. One support can
  go in several skills, but not twice in one skill. `pob/gems.lua` still uses the default enemy.
- **Enemy:** below level 65, gem and item sums use an ordinary enemy of the character's level, unless the save names an enemy. From 65 on they use
  Path of Building's own default, a high level boss.
- **Item checks** do not cover charms and jewels. Empty sockets count as empty.
- `pob/HeadlessWrapper.lua` and `_SimpleGraphic.def.lua` come from Path of Building 2 v0.26.0 (see `pob/LICENSE.md`). If an update breaks the
  calculator, fetch both again from the matching release.

## Filter rules

- The first matching rule wins in the game, unless it says `Continue`. The added rules go on top of the player's own.
- Prices become bands at 100, 20, 5 and 1 exalted. An item with less than 2 divines traded cannot reach a sound band on its price alone.
- Sounds use `CustomAlertSoundOptional` after a built-in sound. A plain `CustomAlertSound` with a missing file stops the whole filter loading.

## Do not

- Reuse Path of Building's client id or saved login, or touch `POESESSID`.
- Read listings, click in the game, or fetch pages from sites that block bots.
- Copy guide text into the repo.

Look again when Grinding Gear Games reopens app registration: https://www.pathofexile.com/developer/docs
