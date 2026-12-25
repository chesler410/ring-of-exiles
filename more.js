// The parts of the page about the build itself, setup, sounds and credits. Uses the helpers in index.html when it is called.
"use strict";

const GOAL_NAMES = {spirit:"Spirit", mana:"Max mana", regen:"Mana regen", life:"Life", es:"Energy shield", armour:"Armour",
  evasion:"Evasion", chaos:"Chaos resistance", str:"Strength", dex:"Dexterity", int:"Intelligence"};
const SURE = {high:"", told:"you said so", medium:"fairly sure", low:"a guess", none:"not known"};
const BANDS = {jackpot:"100 exalted or more", great:"20 to 100 exalted", good:"5 to 20 exalted", upgrade:"Possible gear upgrade"};

// ---------------------------------------------------------------- small helpers

// One short sentence for screen readers. Whole tables would be read out from top to bottom.
function say(text) { $("say").textContent = text; }

// Runs a job once, with the button saying so. A second press does nothing until it is done.
async function busy(button, text, job) {
  const was = button.textContent, focused = document.activeElement === button;
  button.disabled = true; if (text) button.textContent = text;
  try { await job(); }
  finally {
    button.disabled = false; if (text) button.textContent = was;
    if (focused && [document.body, button].includes(document.activeElement)) button.focus({preventScroll:true});
  }
}

// Redraws without closing what is open, or losing the focus or a half-typed path.
function keepPlace(redraw) {
  const mark = e => e.tagName + (e.ariaLabel || e.labels?.[0]?.firstChild?.textContent || (e.querySelector?.("summary") || e).textContent);
  const a = document.activeElement, was = mark(a), typed = a.type === "text" ? a.value : null, open = [...document.querySelectorAll("details[open]")].map(mark);
  redraw();
  for (const d of document.querySelectorAll("details")) if (!d.open && open.includes(mark(d))) d.open = true;
  if (a === document.body || document.activeElement === a) return;
  const again = a.isConnected ? a : [...document.querySelectorAll(a.tagName)].find(e => mark(e) === was);
  again?.focus({preventScroll:true});
  if (again && typed != null && again.value !== typed) { again.value = typed; again.onblur = () => { again.onblur = null; if (again.value === typed) again.onchange?.(); }; }
}

// ---------------------------------------------------------------- the build

function drawBuild(build) {
  const i = build.identity, box = $("build"), sure = i.confidence, capital = s => s[0].toUpperCase() + s.slice(1);
  const row = (name, value, level) => [name, capital(value || "not known") + (SURE[level] ? ` (${SURE[level]})` : "")];
  const facts = el("dl", null, "facts"), why = el("details"), asks = el("div");
  asks.id = "asks"; asks.append(...build.questions.map(question));
  facts.append(...[row("Class", [i.ascendancy, i.class].filter(Boolean).join(", "), sure.class), row("Where you are", i.stage, sure.stage),
    row("Main skill", i.main_skill, sure.main_skill), row("Deals damage with", [i.style, i.damage_types.join(" and ")].filter(Boolean).join(", "), sure.style),
    row("Stays alive with", i.layers.join(" and ") || i.defence, sure.defence)].map(([name, value]) => { const pair = el("div"); pair.append(el("dt", name), el("dd", value)); return pair; }));
  why.append(el("summary", "Why it thinks so"), ...i.evidence.concat(build.weights.notes).map(x => el("p", capital(x), "dim small")));
  box.replaceChildren(el("h2", "What this build is"), facts, asks, why);
  if (i.answered.length) {
    const undo = el("button", "Ask me again");
    undo.onclick = async () => { for (const id of i.answered) await send(id, null); run(); };
    box.append(undo);
  }
  box.hidden = false;
}

const send = (id, answer) => api("/api/answer", {plan:$("plan").value, character:$("character").value, id, answer});

function question(q) {
  const box = el("div", null, "ask"), label = el("label", q.question), pick = el("select");
  pick.append(el("option", "Choose"), ...q.options.map(o => el("option", o)));
  pick.options[0].value = "";
  pick.onchange = async () => {
    if (!pick.value) return;
    try {
      await send(q.id, pick.value); await run();
      if (document.activeElement === document.body) $("build").querySelector(".ask select, button")?.focus({preventScroll:true});  // on to the next question
    } catch (e) { $("message").replaceChildren(notice("That answer was not kept", [e.message], true)); }
  };
  label.append(pick); box.append(label, el("p", q.why, "dim small"));
  return box;
}

// An empty box follows the suggestion. Zero switches a goal off. The boxes are kept between redraws, so tabbing through them works.
const goalBoxes = {};
function goalBox(k) {
  const l = el("label", GOAL_NAMES[k]), i = el("input");
  i.type = "number"; i.min = 0; i.onchange = () => { if (i.value === "") delete goals[k]; else goals[k] = Number(i.value); run(false, true); };
  l.append(i); return i;
}
function drawGoals(suggested) {
  const keys = Object.keys(GOAL_NAMES).filter(k => suggested[k] || goals[k] != null), why = el("details");
  const labels = keys.map(k => {
    const i = goalBoxes[k] ??= goalBox(k), hint = suggested[k]?.value;
    i.placeholder = hint ? Math.round(hint) : "no goal";
    if (i !== document.activeElement) i.value = goals[k] ?? "";
    return i.parentElement;
  });
  if (labels.length !== $("goals").children.length || labels.some((l, n) => l !== $("goals").children[n])) $("goals").replaceChildren(...labels);
  why.append(el("summary", "Where the suggestions come from"), ...keys.filter(k => suggested[k]).map(k =>
    el("p", `${GOAL_NAMES[k]}${suggested[k].value ? ", " + Math.round(suggested[k].value) : ""}: ${suggested[k].why} (${suggested[k].source})`, "dim small")));
  $("goalsWhy").replaceChildren(why);
}

// ---------------------------------------------------------------- setup

let setupInfo = null;

async function loadSetup() {
  try { showSetup(await api("/api/setup")); } catch (e) { $("setupDone").textContent = e.message; }
}

async function checkUpdate(now) {
  try {
    const u = await api("/api/update", {now:!!now});
    if (now) $("updateDone").textContent = u.failed ? "Could not find out. Try again later." : u.newer ? `Version ${u.newest} is out.` : "You have the newest version.";
    $("update").replaceChildren(...(u.newer ? [notice(`Version ${u.newest} is out`, [`You have ${u.version}. Download the new one and open it. Your builds and settings stay.`], false, searchLink(u.url, "Get the new version"))] : []));
  } catch (e) { if (now) $("updateDone").textContent = e.message; }
}

async function keep(changes, where) {
  $(where).textContent = "";
  try { showSetup(await api("/api/setup", changes)); $(where).textContent = "Saved."; shopStale = true; }
  catch (e) { $(where).textContent = e.message; }
}

const budgetUnit = () => { const c = setupInfo?.answers.currency; return !c || c === "any" ? "exalted" : c; };
function showSetup(s) { setupInfo = s; $("budgetUnit").textContent = `Total budget, in ${budgetUnit()}`; keepPlace(() => drawSetup(s)); }

function drawSetup(s) {
  const put = (id, value) => { if ($(id) !== document.activeElement) $(id).value = value; };  // leave a box alone while it is being typed in
  const a = s.answers, choose = (select, list, value) => { select.replaceChildren(...list.map(([v, t]) => { const o = el("option", t); o.value = v; return o; })); select.value = value; };
  $("leagues").replaceChildren(...s.leagues.map(x => { const o = el("option"); o.value = x; return o; }));
  put("league", a.league); $("league").placeholder = s.leagues[0]; $("priceKey").hidden = $("priceSound").hidden = !s.live_prices;
  choose($("currency"), s.currencies.map(c => [c, c === "any" ? "Any, worth up to my budget" : `Only ${c}`]), a.currency);
  put("about", a.about); $("about").onchange = () => keep({about:$("about").value.trim()}, "setupDone");
  $("league").onchange = () => keep({league:$("league").value.trim()}, "setupDone");
  $("currency").onchange = () => keep({currency:$("currency").value}, "setupDone");
  const folders = where => Object.entries(s.places).map(([name, p]) => {
    const box = el("div"), label = el("label", p.what + (p.found ? ". Found." : ". Not found, paste the folder here.")), i = el("input");
    i.value = p.found ? p.path : ""; i.style.cssText = "display:block;width:100%"; i.spellcheck = false;
    if (!p.found) label.style.color = "var(--bad)";
    i.onchange = async () => { await keep({[name]:i.value.trim()}, where); await refresh(); run(); };
    label.append(i); box.append(label, el("p", p.hint, "dim small")); return box;
  });
  $("folders").replaceChildren(...folders("setupDone"));
  $("version").textContent = `You have version ${s.version}. The check sends nothing about you or your builds. GitHub sees your IP address, as any website does.`;
  $("updateCheck").checked = a.update_check; $("agentSource").hidden = !s.packaged;
  $("where").hidden = a.folders_checked;
  $("whereFolders").replaceChildren(...(a.folders_checked ? [] : folders("whereSaid")));
  $("whereDone").onclick = () => keep({folders_checked:true}, "setupDone");
  put("soundFrom", a.sound_from); put("stone", a.waystone_tier); put("always", a.always_show.join(", "));
  $("soundFrom").onchange = () => keep({sound_from:Number($("soundFrom").value)}, "filterSaved");
  $("stone").onchange = () => keep({waystone_tier:Number($("stone").value)}, "filterSaved");
  $("always").onchange = () => keep({always_show:$("always").value.split(",").map(x => x.trim()).filter(Boolean)}, "filterSaved");
  $("sounds").replaceChildren(...Object.entries(BANDS).filter(([band]) => s.live_prices || band === "upgrade").map(([band, text]) => {
    const row = el("div", null, "row"), label = el("label", text), pick = el("select"), play = el("button", "Play"), own = a.sounds[band];
    const ours = [[`roe_${band}.mp3`, "Ring of Exiles, first"], [`roe_${band}2.mp3`, "Ring of Exiles, second"], ["", "The game's own sound"]];
    choose(pick, ours.some(x => x[0] === own) ? ours : [...ours, [own, `Your file, ${own}`]], own);
    const sync = () => { play.disabled = !/^roe_/.test(pick.value); }; sync();
    pick.onchange = () => { sync(); keep({sounds:{...setupInfo.answers.sounds, [band]:pick.value}}, "filterSaved"); };
    play.onclick = () => new Audio("/sounds/" + pick.value).play();
    play.setAttribute("aria-label", `Play the sound for ${text}`);
    label.append(pick); row.append(label, play); return row;
  }));
}

// ---------------------------------------------------------------- items put on since the last save

const WEAR = {Rings:["Ring 1", "Ring 2"], Amulets:["Amulet"], Belts:["Belt"], Helmets:["Helmet"], Gloves:["Gloves"], Boots:["Boots"],
  "Body Armours":["Body Armour"], Shields:["Weapon 2"], Bucklers:["Weapon 2"], Foci:["Weapon 2"], Quivers:["Weapon 2"],
  "Life Flasks":["Flask 1"], "Mana Flasks":["Flask 2"], Charms:["Charm 1", "Charm 2", "Charm 3"]};

function offerWear() {
  const kind = $("item").value.match(/Item Class: *([^\r\n]+)/)?.[1].trim(), slots = WEAR[kind] || ["Weapon 1", "Weapon 2"];
  $("wearSlot").replaceChildren(...slots.map(x => el("option", x)));
  $("wear").hidden = false;
  $("wearIt").onclick = () => wear({slot:$("wearSlot").value, item:$("item").value});
}

async function wear(change) {
  $("wearIt").disabled = true;
  try { drawWorn((await api("/api/wear", {character:$("character").value, ...change})).worn); clearGameBuild(); $("wear").hidden = true; await run(); say("off" in change ? "Taken off." : "Counted as worn."); }
  catch (e) { say(e.message); $("worn").replaceChildren(el("p", e.message)); }
  $("wearIt").disabled = false;
}

function drawWorn(list) {
  $("worn").replaceChildren(...(list.length ? [el("h2", "Counted as worn since your last save")] : []), ...list.map(x => {
    const row = el("p", `${x.slot}: ${x.name} `), off = el("button", "Take off");
    off.setAttribute("aria-label", `Take off ${x.name}`);
    off.onclick = () => wear({off:x.slot}); row.append(off); return row;
  }));
}

function filterSummary(r) {
  const b = r.bands, parts = [`Saved "${r.name}" with ${r.rules} rules.`];
  if (Object.values(b).some(Boolean)) parts.push(`Priced items: ${b.jackpot} worth 100 exalted or more, ${b.great} worth 20 to 100, ${b.good} worth 5 to 20, ${b.visible} worth 1 to 5.`);
  if (r.classes.length) parts.push(`Gear to watch: ${r.classes.join(", ")}.`);
  if (r.skipped.length) parts.push(`Left out, because the filter you started from does not know them: ${r.skipped.join(", ")}.`);
  return [...parts, ...r.notes, "In the game's options, find Item Filter, pick it and reload."].map(x => el("p", x));
}

// ---------------------------------------------------------------- a build for the game's own planner

let buildFor = "", buildTurn = 0;

// A preview is only for the build, character and save it was made from. Without `now` it always goes.
function clearGameBuild(now) {
  if (typeof now === "string") { if (now === buildFor) return; buildFor = now; }
  buildTurn++;
  for (const id of ["downloadBuild", "saveBuild", "buildPreview"]) $(id).hidden = true;
  $("buildSaid").replaceChildren(); $("notesSaid").replaceChildren(); $("dropNotes").hidden = true;
}

// Notes the player wrote in a .build file, kept for the build picked now.
async function ownNotes(change) {
  try {
    const r = await api("/api/notes", {plan:$("plan").value, character:$("character").value, ...change});
    clearGameBuild();
    $("notesSaid").replaceChildren(el("p", r.own ? `Kept ${r.own} of your notes. Press Preview to see them in the build.` : "Your notes for this build are forgotten here. The file they came from is unchanged."));
    $("dropNotes").hidden = !r.own;
  } catch (e) { $("notesSaid").replaceChildren(el("p", e.message)); }
}

async function gameBuild(save) {
  const turn = ++buildTurn;
  try {
    const r = await api("/api/game-build", {plan:$("plan").value, character:$("character").value, goals, stages:$("stages").checked, plain:$("plain").checked, save:!!save});
    if (turn !== buildTurn) return;
    $("dropNotes").hidden = !r.own;
    const how = "To use it, put the file in the BuildPlanner folder inside Documents, My Games, Path of Exile 2. The game watches that folder. You can also upload it to your account on pathofexile2.com.";
    const last = "Which menu opens it, and how each part looks in game, has not been checked.";
    $("buildSaid").replaceChildren(...[...(r.saved ? [`Saved as ${r.saved}. The game watches that folder.`] : [how]), last, ...r.notes].map(x => el("p", x)));
    $("buildPreview").textContent = r.preview; $("buildPreview").hidden = $("downloadBuild").hidden = $("saveBuild").hidden = false;
    $("downloadBuild").onclick = () => {
      const a = el("a"), url = URL.createObjectURL(new Blob([r.text], {type:"application/json"}));
      a.href = url; a.download = r.file; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    };
  } catch (e) { if (turn === buildTurn) $("buildSaid").replaceChildren(el("p", e.message)); }
}

// ---------------------------------------------------------------- trees

// The atlas parts. Changes go out one after the other, so an older answer is never drawn over a newer one.
const ATLAS_PARTS = {atlasTree: ["atlas", (...x) => RoeTrees.drawAtlas(...x)], atlasMasters: ["masters", (...x) => RoeTrees.drawMasters(...x)]};
const atlasShown = {};
let atlasTurn = Promise.resolve();
const treeFailed = (node, e) => { treesStale = true; node.replaceChildren(notice("Could not draw this tree", [e.message], true)); };
function sendAtlas(id, body, back) {
  const [name, draw] = ATLAS_PARTS[id];
  return atlasTurn = atlasTurn.then(async () => {
    try { atlasShown[id] = await api(`/api/${name}`, body); }
    catch (e) {
      if (!atlasShown[id]) return treeFailed($(id), e);
      treesStale = true; back?.();
      atlasShown[id] = {...atlasShown[id], did: null, said: `That was not saved. ${e.message}`};
    }
    if (atlasShown[id].said) say(atlasShown[id].said);
    draw($(id), atlasShown[id], (change, failed) => sendAtlas(id, change, failed));
  }).catch(e => treeFailed($(id), e));
}
// Something was ticked in another tab or by an agent: show it here too.
function catchUp(marks) {
  for (const [id, [name]] of Object.entries(ATLAS_PARTS)) if (atlasShown[id] && atlasShown[id].marks !== marks[name]) { if (tab === "Trees") sendAtlas(id, {}); else treesStale = true; }
}

async function drawTrees() {
  const plan = $("plan").value, character = $("character").value;
  treesStale = false;
  for (const id of ["passiveTree", "atlasTree"]) if (!$(id).children.length) $(id).textContent = "Loading the tree";

  if (plan && character) {
    try { RoeTrees.drawPassive($("passiveTree"), await api("/api/tree", {plan, character})); } catch (e) { treeFailed($("passiveTree"), e); }
  } else $("passiveTree").textContent = "Add a build and a character first.";
  for (const id of Object.keys(ATLAS_PARTS)) await sendAtlas(id, {});
}

// ---------------------------------------------------------------- agent and credits

const AGENT_TEXT = "Use the ring-of-exiles skill in this folder to help with my Path of Exile 2 build. Start by finding out what I am building.";

async function copyAgent() {
  try { await navigator.clipboard.writeText(AGENT_TEXT); $("agentDone").textContent = "Copied. Paste it into your agent."; }
  catch { $("agentDone").textContent = "Could not copy. Select the text above instead."; }
}

async function loadFellowship() {
  if ($("fellowship").children.length) return;
  try {
    $("fellowship").append(...(await api("/api/fellowship")).map(g => {
      const box = el("section"); box.append(el("h2", g.need));
      box.append(...g.links.map(x => {
        const row = el("div", null, "buy"), info = el("div"), go = searchLink(x.url, "Open"); go.setAttribute("aria-label", `Open ${x.name}`);
        row.style.padding = "8px 0"; info.append(el("b", x.name), el("div", x.what, "dim")); row.append(info, go); return row; }));
      return box; }));
  } catch (e) { $("fellowship").replaceChildren(el("p", e.message)); }
}

async function loadCredits() {
  if ($("credits").children.length) return;
  try {
    const link = (url, text) => { const a = el("a", text, "tag"); a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; return a; };
    $("credits").append(...(await api("/api/credits")).map(c => {
      const li = el("li"); li.append(el("b", c.name), link(c.url, "Website"));
      if (c.source && c.source !== c.url) li.append(link(c.source, "Source code"));
      if (c.support) li.append(link(c.support, "Support them"));
      li.append(el("div", `${c.used_for} Licence: ${c.licence}`, "dim")); return li;
    }));
  } catch (e) { $("credits").replaceChildren(el("li", e.message)); }
}
