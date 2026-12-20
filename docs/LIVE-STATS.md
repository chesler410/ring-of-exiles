# Getting fresher character stats

Researched 2026-12-19 against Path of Building 2 (PoB) v0.26.0. Route 1 is built as `worn.py` and `pob/wear.lua`.

How sure each point is:

- **Proven here**: run on this Windows PC.
- **Read in source**: seen in PoB's installed Lua files or a project's repo, not run.
- **Read about**: from a web page or forum, not checked.

## Short answer

No legitimate route gives hands-free live stats today. GGG's character API is the only source of the whole character, and GGG
is not taking new applications. PoB has no command to re-import, and its maintainers have turned down control by other programs.

**What we do: keep the PoB save as the base, and add "I'm wearing this now".** The player copies an item in game (Ctrl + C),
pastes it, and the tool puts it on a private copy of the save. PoB's own calculator then gives new totals in about 3 seconds.
The save is never changed. The next PoB save that is newer replaces the pasted items.

## Routes, best first

| # | Route | Freshness | What the player does | Risk | Cost | How sure |
|---|---|---|---|---|---|---|
| 1 | Copied items on a working copy | Seconds, gear only | Ctrl + C in game, paste, pick a slot if two fit | Low: the player copies, we read text | Built | **Proven here** |
| 2 | Watch the PoB save | Within 8 seconds of a save | Import and save in PoB | Low | Already built | Already in the tool |
| 3 | Shorter re-import inside PoB | As fresh as GGG's API | One button, then Ctrl + S | None, it is PoB used normally | Instructions only | Read in source |
| 4 | PoB code or pobb.in link from a site or PoB | When the code was made | Copy, paste in the import box | Low, the player fetches it | Already built | Import is already in the tool |
| 5 | poe.ninja profile, its PoB button | Unknown, no interval found | Add the character there, refresh, copy code | Low by hand. Do not automate | Instructions only | Read about |
| 6 | Our own GGG app | On request | Sign in to GGG once | The proper way, but closed now | Medium, after approval | Read about |
| 7 | PoB command-line re-import | On request | Nothing after setup | Needs PoB to add it. Objection raised | Tiny for us | Open request only |
| 8 | Read PoB's leftover API reply file | At each PoB import, no save needed | Import in PoB | Grey, see below | Small | Read in source. File not opened |
| 9 | Click PoB's buttons, patch PoB, or use its login | - | - | **Do not do** | - | - |

### 1. Copied items on a working copy

Test on a copy of a real save, with PoB's calculator running from a scratch folder:

- A ring with changed modifiers went into Ring 2. All 10 totals the item check reports matched its own "after" numbers.
- The result was saved as a new build, loaded again, and all 891 calculated numbers were identical.
- Two rings in one go worked. A ring sent to the helmet slot was refused.
- Quest reward ticks, gems and other items were still in the copy. The original save's checksum did not change.
- `core.parse_pob` read the new copy with the changed ring and the new totals.
- One run took 3.1 seconds.

The ring text came from the save with edits, not straight from the game. Items copied in game already work in the item check,
which uses the same PoB item reader. PoB also reads the game's advanced copy format (read in source: `Classes/Item.lua`).

It does not see level, passives or gems. Those still need an import.

### 3. The shortest re-import in PoB

Read in source (`Classes/ImportTab.lua`), not clicked:

- After one import, with PoB left open, the Import tab keeps the character selected. **Items and Skills** downloads it again each
  time. Then Ctrl + S writes the save with no question if the build already has a file.
- After a restart: Import tab, **Start**, then the same. PoB selects the last imported character itself.
- **Passive Tree and Jewels** is a separate button with a confirm box. Only that one sets the level and resets the quest rewards.
  So after a gear change, **Items and Skills** alone should leave the quest ticks in place.
- PoB has no autosave for normal users (only in developer mode) and no option that re-imports.

Not known: how soon GGG's API shows an item just equipped, and whether a zone change or logout is needed.

### The quest reward bug has a known cause

[Issue 2835](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/issues/2835): since 1.0 the API sends quest rewards as
hidden passives, and PoB still looks for them in the old field. So every quest is unticked on a passive import.
[PR 2970](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/pull/2970) added quest passives to PoB's tree and was merged to
its development branch on 2026-12-20 UTC. It is not in v0.26.0.

**The double count is real.** Tested here with a scratch copy of PoB and its development tree, adding the two 30 Spirit rewards:

| Save | Spirit in v0.26.0 | Spirit with the development tree |
|---|---|---|
| No rewards | 100 | 100 |
| Ticks, as the tool puts back | 160 | 160 |
| Passives, as the game sends them | 100 | 160 |
| Both | 160 | **220, wrong** |

So `core.keep_quests` must leave a save alone when its selected tree already holds a quest passive. v0.26.0 never writes those numbers to a
save, so that is a safe sign. Rewards with a choice may still be missing then, because the game's reply does not say which one was picked
(issue 2835). In PoB, such a choice would have to be picked by hand.

### 5. poe.ninja

- Its April 2025 post says an account page lists characters and can refresh them: https://poe.ninja/posts/dawn-of-the-hunt
- PoB can import poe.ninja PoB links (read in source: `Modules/BuildSiteTools.lua`). A poe.ninja post also describes a PoB export button
  next to a `.build` export: https://poe.ninja/posts/poe2-build-planner-prototype
- Its API page covers economy prices and says the API exists to run the site, with no promise of stability: https://poe.ninja/docs/api
- Character addresses are not documented. Other tools use them anyway. We should not.
- These pages refused our page reader (403), so this comes from search results, not from reading the pages.

### 6. Our own GGG application

From https://www.pathofexile.com/developer/docs, read 2026-12-19:

- "We are currently unable to process new applications."
- A **public client** type exists for desktop programs. It needs a registered client id, signs in through a local address
  (PKCE), and gets a 10 hour token and a 7 day refresh token. https://www.pathofexile.com/developer/docs/authorization
- The `account:characters` permission covers PoE2 characters, including PoE2 skills and quest stats.
  https://www.pathofexile.com/developer/docs/reference
- "One product per registered application", and credentials may not be shared. So PoB's client id and login are off limits.

PoB's own headless file already has `loadBuildFromJSON`, which takes this API's character reply (read in source). When registration
reopens, the missing part is only sign-in and one request.

### 7. Asking PoB for a re-import command

- [Issue 2928](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/issues/2928), opened 2026-12-18, asks for exactly
  `--import-character ... --save ... --exit`. A contributor objected that it would make PoB a proxy for other apps, against GGG's rules.
- [PR 2820](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/pull/2820), a local control channel for agents, was closed. A
  member wrote: "we're still not interested in including this upstream."
- [PR 1807](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/pull/1807), open, only opens a saved build from the command line.
- Today PoB's command line takes `pob2://<site>/<id>` links from known build sites, `--no-jit` and `--no-ssl` (read in source:
  `Modules/Main.lua`). A link opens an unsaved build. It cannot import a character.
- PoB's only local server is the 60 second sign-in helper (`LaunchServer.lua`). Nothing can be asked of it.
- PoB asks that people, not AI, write and open pull requests:
  https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/AGENTS.md

### 8. PoB's leftover API reply

After every API call PoB writes the reply body to `poe_api_response.json` in its install folder (read in source: `Classes/PoEAPI.lua`).
Watching it would save the player the Ctrl + S. It was not opened. It is a debug file that may vanish, it can hold the whole character list, and
the objection in issue 2928 (PoB as a proxy for other apps) fits it too. Leave it alone unless PoB or GGG says it is fine.

### 9. Not acceptable

Using PoB's client id or saved token, reading game memory or traffic, asking for POESESSID, clicking PoB's window by script, and
editing PoB's installed files. GGG's terms forbid automated software and reverse engineering:
https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy

### A character export from the game?

None found. GGG's file page covers build plans going **into** the game, and says building or editing them in game is not supported:
https://www.pathofexile.com/developer/docs/game

## Other projects that run PoB without its window

All read about, none run. They hit the same wall: saves, codes or pasted items, not live characters.

| Project | What to learn | Licence |
|---|---|---|
| [pob-verdict](https://github.com/Swih/pob-verdict) | PoE2. Uses the installed PoB and contacts neither GGG nor poe.ninja. Closest to us | MIT |
| [pob2-mcp](https://github.com/zgrummons/pob2-mcp) | PoE2. Watches saves | GPL-3.0 |
| [pob-mcp](https://github.com/ianderse/pob-mcp) | PoE1. Best notes on which LuaJIT works | GPL-3.0 |

Ring of Exiles must not copy GPL code unless it takes that licence. Reading for ideas is fine.

## How "I'm wearing this now" works

`worn.py` has no storage of its own. The server keeps the list, in `cache/worn.json`.

| Call | Does |
|---|---|
| `worn.add(entries, slot, item, when)` | Wears an item. Replaces an earlier one in that slot |
| `worn.remove(entries, slot)`, `worn.remove(entries)` | Undoes one slot, or all |
| `worn.current(entries, saved_at)` | Drops entries that are not newer than the save |
| `worn.apply(save_text, entries)` | `(new build text, totals)`, from one PoB run |

- An entry is `{"slot", "item", "when"}`. Slot names are PoB's: `worn.SLOTS`.
- Weapon 1 goes on first, because it decides what fits in the off hand. A two-handed weapon empties the off hand.
- Apply before storing. If an item is refused, nothing should be saved.
- Give it the text that already has its quest rewards put back. The totals it returns then include them.

**Checked:** an empty made-up Witch in the tests, and a real save by hand. Putting all 14 worn items back on moved no total except the
weapon's Strength and Intelligence requirements (5 lower). The rebuilt item's requirement differs a little from the imported one, cause not found.

**Limits to show the player:** level, gems and passives still come from the last save. Jewels and the second weapon set are not covered.
Pasted armour keeps only the runes the game printed. If the save was made before the swap reached GGG, paste the item again.

**Worth showing too:** next to the age of the save, the short route: "In Path of Building: Import, Items and Skills, then Ctrl + S."
