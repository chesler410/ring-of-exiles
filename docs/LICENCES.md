# Licences and terms

Checked 2026-12-19 from each project's own repo or page. Not legal advice. Items marked **Owner** need your own read or a decision.
Credits shown to users live in `credits.json`.

## Before going public, settled 2026-12-25

1. **Done.** poe.ninja asks desktop apps not to call it from user machines, so the tool links to it. Only a personal source copy can turn `live_prices` on.
2. **Done. Show the GGG notice** on the page and in the README, with a warning to use the tool at your own risk. The wording is under Grinding Gear Games below.
3. **Done. Send a proper User-Agent** with the version and the repo link. poe.ninja and pobb.in both ask for
   the app name and a contact. Suggested: `ring-of-exiles/<version> (contact: <public repo URL>)`. **Owner** picks the contact. A repo link avoids an email.
4. **Done, league names are typed in by hand. Stop using `data/index-state`** for them. It is not a documented poe.ninja endpoint. `/poe2/api/economy/leagues` is, and it returned
   the same six league names when checked.
5. **Project licence: done.** MIT, in `LICENSE`. The README says that game data and names are not covered.
6. **Do not commit `cache/`.** It holds GGG game data and other people's builds. `.gitignore` covers it already.
7. **Keep NeverSink's name and links** in the filters we write (see below).
8. **Owner accepted the risk on 2026-12-25. GGG's Terms section 7,** with the "unclear" list below.

## What we ship, fetch or build on

| Thing | Licence | How we use it | What it asks | Do we? |
|---|---|---|---|---|
| Path of Building 2 | MIT | Ships `HeadlessWrapper.lua` and `_SimpleGraphic.def.lua` | Keep the copyright and permission notice | Yes, `pob/LICENSE.md` |
| LuaJIT | MIT | Runs from the user's Path of Building install, not shipped | Same, but only if we shipped it | Nothing owed now |
| repoe-fork code | MIT | Not used, only its data | Nothing | Yes |
| repoe-fork data | Owned by GGG | Downloaded to the user's PC | Follow GGG's terms | Unclear, see below |
| poe.ninja | None stated | Linked to. Off by default in a source copy | Usage rules, see below | Yes |
| NeverSink's filter | MIT | Modified copy on the user's own disk | Keep the notice in copies that are shared | Yes for personal use |
| FilterBlade | None found | Reads the synced filter file | Nothing found | Unverified |
| pobb.in | AGPL-3.0 for its code | One `/raw` download per pasted link | User-Agent with contact | Yes |

### Path of Building 2
- Both files match v0.26.0 exactly, and so does `pob/LICENSE.md` (compared, ignoring line endings).
- The licence: "The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software."
  https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/blob/dev/LICENSE.md
- `LICENSE.md` also lists licences for libraries and fonts we do not ship. Keeping the whole file is harmless.
- `pob/start.lua`, `pob/compare.lua` and the rest call Path of Building's code but are ours.
- Data read from the install (`Data/TradeSiteStats.lua`, the tree) stays there. Never copy those files into the repo: the game data in them is GGG's.
- Never use its name in a way that suggests it endorses this tool. Never use its GGG client id or saved token.

### LuaJIT
- MIT, with Lua 5.1 and 5.2 parts under the same terms: https://github.com/LuaJIT/LuaJIT/blob/v2.1/COPYRIGHT
- `pob/host.py` loads `lua51.dll` from the user's install. If a Mac or Linux version ever ships a Lua binary, its COPYRIGHT file must ship too.

### repoe-fork
- Code is MIT. The data is not: "Contents of generated files (all files in the `data` directory) are owned by Grinding Gear Games and shall not be
  used or published without being in accordance with their terms of use." https://github.com/repoe-fork/repoe/blob/master/LICENSE.md
- The separate `poe2` data repo has no licence file. The same ownership should be assumed.
- GGG publishes the PoE2 passive tree itself: https://github.com/grindinggear/poe2-skilltree-export (no licence file). Using that for the passive tree
  would be on firmer ground. GGG lists an atlas export for PoE1 only: https://www.pathofexile.com/developer/docs/data

### poe.ninja
Source for all of this: https://poe.ninja/docs/api
- Allowed: "Public access to the economy endpoints is allowed but incidental." No attribution is asked for. We credit it anyway.
- The problem: "Desktop apps and other clients should proxy these requests through their own backend rather than calling the endpoints directly from
  end-user machines."
- Also asked: "Send a descriptive User-Agent that identifies your app and a contact." No number is given for a rate limit, only "be reasonable".
- Not allowed: the builds and profiles API and every other non-economy endpoint "are internal" and "not available for third-party use".
  So no character import through poe.ninja, however handy it looks.
- "Clients that misbehave against these endpoints, or make excessive use of the economy endpoints, will be blocked."
- We fetch five price lists at most once an hour, which matches how often they say PoE2 data changes. We do not send conditional requests (ETag), which they ask for.
- **Owner, pick one before release:**
  - Ask them on their Discord (linked from their site) if hourly direct calls from a small free tool are fine. Simplest.
  - A scheduled job publishes one small price file that every copy reads. This follows their advice, but needs hosting, and they should still be asked
    about republishing.
  - Ship with prices off until the user turns them on. Reduces calls but does not meet the request.

### NeverSink's filter
- MIT: https://github.com/NeverSinkDev/NeverSink-Filter-for-PoE2/blob/main/LICENSE
- Changing a copy on your own disk is allowed and owes nothing more. The notice is needed when copies are passed on.
- The filter's own header names the author and links, and our output keeps it. The header does not contain the MIT text.
- If a user shares their generated filter, they should send NeverSink's licence with it. Worth one line in the generated file's header.
- Never commit a generated or synced filter. A test fixture with more than a few NeverSink lines needs the licence beside it.

### FilterBlade
- No terms or licence for the website were found. Its About and Terms addresses only returned the page footer, so treat this as unverified.
- We read files the game synced to the PC and make no requests to the site. Never overwrite a synced filter.
- https://github.com/NeverSinkDev/FilterBlade-Public-Assets is MIT, and holds item descriptions. We use none of it.

### pobb.in
- The README offers `/:id/raw` "for third-party integrations" and says: "Please always include a `User-Agent` which identifies your application and
  includes contact info". https://github.com/Dav1dde/pasteofexile
- Its `robots.txt` blocks `/raw` for crawlers. One download per link a person pastes is not crawling. Never loop over links.
- AGPL covers the site's code. We copy none of it, so it places nothing on this project.

### Guide sites
- Mobalytics, Maxroll and PoE Vault: no scraping, no copied guide text. Plans the game synced are read on the user's PC and never shipped.

## Grinding Gear Games

Docs: https://www.pathofexile.com/developer/docs
Terms: https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy

### The notice
"Every public or widely available application should include some form of the following statement in a visible location:"

> This product isn't affiliated with or endorsed by Grinding Gear Games in any way.

### Looks fine
- **Writing a `.filter` file, and reading and writing `.build` files.** GGG documents both formats for this: "Some features of the game can use files that can be
  created manually or by tools." Builds: "Designed for players to import builds from third-party sources".
  https://www.pathofexile.com/developer/docs/game
- **A free tool.** The limit is commercial: "we cannot allow our Intellectual Property to be used to generate commercial revenue." No ads, no paid tier.
- **Running beside the game.** "Ordinarily we only allow the creation of applications that run completely separate from the game."
- **Pasted item text.** The rule is for apps that read the clipboard: "You may only read this information as long as the user is aware of what you are
  doing with that data", and reading "may only be performed once per manual key press". We never read the clipboard. The user pastes. Never add a clipboard watcher.
- **Trade links.** We build an address and the user opens it. Clause 24 says a link to their site may not use a GGG "logo, trade mark or other
  proprietary graphic" without approval. So use plain text links and no game art or logos.

### Unclear, needs the owner's read
- **"Executable apps that interact with the game or game files"** are "strictly against our Terms of Use (sections 7b, 7c, 7i)", and using one can end an
  account. Clause 7b bars tools that "Modify or adapt ... the game client or its data". We change neither, and filters are documented, but the
  heading is broad. The kinder category is "Executable apps that run independently from the game": "While not encouraged, these are permitted."
- **Reading `poe2_production_Config.ini`** to see which filter is selected. It is a settings file we only read. No GGG page found mentions it either way.
  Dropping it would cost only the "in use" label. Safest change if you want no doubt.
- **Reading `OnlineBuildPlans`**, the folder of synced plans. GGG documents `BuildPlanner`, and says subscribed builds load automatically.
  The docs read here do not name `OnlineBuildPlans`.
- **Game data from repoe-fork.** "We do not officially provide access to any in-game data outside of our supported APIs", except the passive trees.
  https://www.pathofexile.com/developer/docs/data Many community tools use such data, but that is custom, not permission.
  Clause 7i also bars working out the "internal structure and workings" of their services, and game file extracts may come close to that.
- **Search links with a query inside.** Clause 7c bars "any automated software or 'bots' in relation to your access or use of the Website, Materials
  or Services". A person opening a link is not automation as we read it. The trade search address format is not in the developer docs.
- **The name.** "You may not present your project or tool in a way that could be construed as it being developed or officially authorised" by them.
  "Ring of Exiles" echoes the game's name. Keep the notice near it.

### Do not do
- Call the trade site's internal API, sign in for the user, or ask for POESESSID. "It is against our Terms of Use (section 7i) to reverse-engineer
  endpoints outside of this documentation."
- Automate key presses, write to any game file except our own `.filter` and `.build`, or read game memory.
- Use GGG's character API until registered. Today: "We are currently unable to process new applications."

## Not verified
- GGG's quotes were checked against the page text on 2026-12-19. Only the parts named here were studied, not the whole Terms. The Terms show no date.
- The trade site and Mobalytics refused every automated request (403). Their pages and terms were not read.
- Terms for FilterBlade, Maxroll and PoE Vault were not reviewed. We request nothing from them.
- No donation link was found for Path of Building, repoe-fork, poe.ninja, Mobalytics, Maxroll or PoE Vault. That is not proof there is none.
- Exiled Exchange 2's repo lists only `awakened_poe_trade` on Patreon, which is named after the project it was forked from.
