# The game's .build files

Checked 2026-12-22. `builds.py` writes them, `core.py` reads them.

Each fact is marked:
- **Documented**: on GGG's page, https://www.pathofexile.com/developer/docs/game, under Build Planner. The format is "Version: 1 (Experimental)", so it can change.
- **Seen**: in the 10 plans one player's game had synced. Four came from guide sites' own builders, others from uploads.
- **Reported**: one third-party guide says so. Not checked here.
- **Unknown**: nobody has checked. Do not state it as fact, in the tool or in advice.

## Getting one into the game

| Fact | Mark |
|---|---|
| The game reads `*.build` files, one JSON object each, from `Documents/My Games/Path of Exile 2/BuildPlanner` | Documented |
| It watches that folder for changes | Documented |
| On SteamOS the folder is inside the game's compatdata folder | Documented |
| Builds you subscribe to on pathofexile2.com load by themselves, and you can upload your own there | Documented |
| Builds cannot be made or edited in the game | Documented |
| Synced builds land in `OnlineBuildPlans` as JSON with the build under `build`, `content` | Seen |
| Open the passive tree with P, then the Build Planner icon at the top left, and pick a build from a list | Reported, https://allthings.how/path-of-exile-2-build-planner-importing-build-files-in-patch-0-5/ |
| A new file may need a game restart | Reported, same page |

## Fields

All documented. `?` means optional. "Used before" is what the hand-made plans had, before `builds.py`.

| Where | Field | Type | Used before | `builds.py` |
|---|---|---|---|---|
| Build | `name` | text | yes | yes |
| | `author`? | text | no | yes, to know its own files |
| | `link`? | text | yes | the plan's |
| | `description`? | text | yes | yes, no markup |
| | `ascendancy`? | text, such as `Warrior1` | yes | yes |
| | `passives`?, `skills`?, `inventory_slots`? | lists | yes | yes |
| Passive | `id` | PassiveSkills id. An entry can be just the id | yes | yes |
| | `level_interval`? | one level, or `[from, to]` | no | only if asked |
| | `weapon_set`? | 0, 1 or 2 | no | the plan's |
| | `additional_text`? | text, shown on hover | yes | yes |
| Skill | `id` | BaseItemTypes id. An entry can be just the id | yes | yes |
| | `level_interval`? | as above | no | the plan's |
| | `additional_text`? | text, shown on hover in the gem crafting window | yes | yes |
| | `support_skills`? | list | yes | yes |
| Support | `id` | BaseItemTypes id. An entry can be just the id | yes | yes |
| | `level_interval`? | as above | no | the plan's |
| | `additional_text`? | text, shown on hover in the gem crafting window | no | yes |
| Slot | `inventory_id` | Inventories id, such as `Weapon1` | yes | yes |
| | `slot_x`?, `slot_y`? | whole numbers, 0 if left out | no | yes, for flasks and charms |
| | `level_interval`? | as above | no | the plan's |
| | `unique_name`? | a name from the Words table | once | when the plan wants a unique |
| | `additional_text`? | text, shown on hover over the slot's marker | yes | yes |

- **Meta gems "are currently not supported"** as skills. Documented. Guide builders list Blasphemy anyway. Seen. What the game then does is unknown, so
  `builds.py` keeps them and repeats their changes in the description.
- The documentation's example uses `Items/Gems/` and `Items/Gem/` in the same file. Compare gems on the last part of the id, and write back the full id as found.
- Ids seen for slots: Weapon1, Weapon2, Offhand1, Helm1, BodyArmour1, Gloves1, Boots1, Amulet1, Belt1, Ring1, Ring2, Flask1 (life at `slot_x` 0, mana at 1) and
  Charm1 (`slot_x` 0 to 2). Offhand2 was not seen. It is allowed because Path of Building's second swap slot maps to it.
- Real files put level ranges on skills, supports and slots, such as `[6, 100]` and `[14, 100]`. None put them on passives. Seen.
- **Leaving `level_interval` out is not the same as `[1, 100]`.** Tested in the live game on 2026-05-29 (version 0.5.0) for poe2-build-forge: gear hints
  without one did not show at all, and each gem showed only at its own unlock level. `builds.py` always writes one on gems and slots. Not tested again since 1.0.
- A file made by poe2-build-forge loaded in the 0.5.0 planner: it was in the list by name, and drew the passive path. Seen.
- Guide sites list some passives two or three times, also once per weapon set, and the game took those files. Seen. The plain file has a point once per weapon set.
- There is no field for flags, stages, tabs, order or a checklist. Several files are the only way to have several stages, apart from level ranges.

## Markup

Documented for `additional_text` only. It nests, as in `<m>{<red>{text}}`.

- **Fonts:** `<r>` regular, `<b>` bold, `<i>` italic, `<u>` underline, `<s>` small, `<m>` medium, `<l>` large.
- **Colours:** red, orange, yellow, green, blue, indigo, violet, black, white, grey, bronze, silver, gold, unique, and `<rgb(255, 255, 255)>`.

Only `b`, `m`, `r`, `i` and `rgb` were seen in synced plans. The hand-made plans put `<b>` in descriptions too, which is not documented.

## Unknown

- Any limit on text length. The longest note in a synced plan was 297 characters. `builds.py` stays near 430 at most on the plans tried.
- Any limit on the name. The longest seen was 40 characters, and those looked cut off, so `builds.py` stops at 40.
- Where the game shows `description`, and if it shows it at all.
- Which level `level_interval` means, and if an entry outside it is hidden, dimmed or unchanged. The numbers seen match character levels.
- If the order of passives matters. One guide reports lines that show the points in sequence.
- How notes are opened with a controller.
- What happens with an unknown id.

## The build as it is, and your own notes

Both came from poe2-build-forge on 2026-12-23.

- **As it is** (`roe.py build --plain`): turns a Path of Building save, code or `.build` file into a game file with no advice. What the data does not know is said.
- **Your own notes** (`roe.py notes FILE`): takes the notes out of a `.build` file you wrote in and keeps them in `cache/notes.json`, one set per build. They go
  above the advice, or replace the text in a plain file. A note whose passive, gem or slot is gone is kept and mentioned.
- **Left behind on purpose:** level ranges guessed from Path of Building's tree stages. Not brought over: the build editor, share links and the hosted page.

## What `builds.py` decides

- **Do next** follows the tool's own ranking. The next passive always gets a line.
- **Levels** on passives assume one point a level and none saved up. They go in the text. As level ranges they are a choice on the page, `--stages` in `roe.py`.
- **A replacement needs at least** is what the worn item gives, less what is over the resistance cap or free. Chaos resistance is not in it, and attribute
  bonuses in percent are not counted.
- **The plan's own words** stay, except on points already taken, on kept items when the words only list modifiers, and step numbers that no longer fit.
- **Gem figures** come from Path of Building, for each skill alone. A support that lowers that figure gets no number, because wider or longer is not counted.
- `builds.problems` checks each file before it leaves. `unique_name` cannot be checked, because no list of those names is read.
- The file is `Ring of Exiles.build`. A file with that name and another author is never replaced. Our own file is not offered as a build to follow.
