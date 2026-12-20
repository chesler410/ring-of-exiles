// The parts of the page about the build itself, setup, sounds and credits. Uses the helpers in index.html when it is called.
"use strict";

const GOAL_NAMES = {spirit:"Spirit", mana:"Max mana", regen:"Mana regen", life:"Life", es:"Energy shield", armour:"Armour",
  evasion:"Evasion", chaos:"Chaos resistance", str:"Strength", dex:"Dexterity", int:"Intelligence"};
const SURE = {high:"", told:"you said so", medium:"fairly sure", low:"a guess", none:"not known"};
const BANDS = {jackpot:"100 exalted or more", great:"20 to 100 exalted", good:"5 to 20 exalted", upgrade:"Possible gear upgrade"};

function drawBuild(build) {
  const i = build.identity, box = $("build"), sure = i.confidence, capital = s => s[0].toUpperCase() + s.slice(1);
  const row = (name, value, level) => [name, (value || "not known") + (SURE[level] ? ` (${SURE[level]})` : "")];
  const facts = el("table"), why = el("details"), wrap = el("div", null, "scroll");
  table(facts, ["", ""], [row("Class", [i.ascendancy, i.class].filter(Boolean).join(", "), sure.class), row("Where you are", i.stage, sure.stage),
    row("Main skill", i.main_skill, sure.main_skill), row("Deals damage with", [i.style, i.damage_types.join(" and ")].filter(Boolean).join(", "), sure.style),
    row("Stays alive with", i.layers.join(" and ") || i.defence, sure.defence)]);
  facts.rows[0].remove(); wrap.append(facts);
  why.append(el("summary", "Why it thinks so"), ...i.evidence.concat(build.weights.notes).map(x => el("p", capital(x), "dim small")));
  box.replaceChildren(el("h2", "What this build is"), wrap, ...build.questions.map(question), why);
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
    try { await send(q.id, pick.value); run(); } catch (e) { $("message").replaceChildren(notice("That answer was not kept", [e.message], true)); }
  };
  label.append(pick); box.append(label, el("p", q.why, "dim small"));
  return box;
}

// An empty box follows the suggestion. Zero switches a goal off.
function drawGoals(suggested) {
  const keys = Object.keys(GOAL_NAMES).filter(k => suggested[k] || goals[k] != null), why = el("details");
  $("goals").replaceChildren(...keys.map(k => {
    const l = el("label", GOAL_NAMES[k]), i = el("input"), hint = suggested[k]?.value;
    i.type = "number"; i.min = 0; i.value = goals[k] ?? ""; i.placeholder = hint ? Math.round(hint) : "no goal";
    i.onchange = () => { if (i.value === "") delete goals[k]; else goals[k] = Number(i.value); run(); };
    l.append(i); return l;
  }));
  why.append(el("summary", "Where the suggestions come from"), ...keys.filter(k => suggested[k]).map(k =>
    el("p", `${GOAL_NAMES[k]}${suggested[k].value ? ", " + Math.round(suggested[k].value) : ""}: ${suggested[k].why} (${suggested[k].source})`, "dim small")));
  $("goalsWhy").replaceChildren(why);
}

// ---------------------------------------------------------------- setup

let setupInfo = null;

async function loadSetup() {
  try { drawSetup(setupInfo = await api("/api/setup")); } catch (e) { $("setupDone").textContent = e.message; }
}

async function keep(changes, where) {
  try { drawSetup(setupInfo = await api("/api/setup", changes)); $(where).textContent = "Saved."; prices = null; shopStale = true; }
  catch (e) { $(where).textContent = e.message; }
}

function drawSetup(s) {
  const a = s.answers, choose = (select, list, value) => { select.replaceChildren(...list.map(([v, t]) => { const o = el("option", t); o.value = v; return o; })); select.value = value; };
  choose($("league"), [["", `Current league${s.leagues.length ? `, ${s.leagues[0]}` : ""}`], ...s.leagues.map(x => [x, x])], a.league);
  choose($("currency"), s.currencies.map(c => [c, c === "any" ? "Any, worth up to my budget" : `Only ${c}`]), a.currency);
  $("about").value = a.about; $("about").onchange = () => keep({about:$("about").value.trim()}, "setupDone");
  $("league").onchange = () => keep({league:$("league").value}, "setupDone");
  $("currency").onchange = () => keep({currency:$("currency").value}, "setupDone");
  const folders = where => Object.entries(s.places).map(([name, p]) => {
    const box = el("div"), label = el("label", p.what + (p.found ? ". Found." : ". Not found, paste the folder here.")), i = el("input");
    i.value = p.found ? p.path : ""; i.style.cssText = "display:block;width:100%"; i.spellcheck = false;
    if (!p.found) label.style.color = "var(--bad)";
    i.onchange = async () => { await keep({[name]:i.value.trim()}, where); await refresh(); run(); };
    label.append(i); box.append(label, el("p", p.hint, "dim small")); return box;
  });
  $("folders").replaceChildren(...folders("setupDone"));
  $("where").hidden = a.folders_checked;
  $("whereFolders").replaceChildren(...(a.folders_checked ? [] : folders("whereSaid")));
  $("whereDone").onclick = () => keep({folders_checked:true}, "setupDone");
  $("soundFrom").value = a.sound_from; $("stone").value = a.waystone_tier; $("always").value = a.always_show.join(", ");
  $("soundFrom").onchange = () => keep({sound_from:Number($("soundFrom").value)}, "filterSaved");
  $("stone").onchange = () => keep({waystone_tier:Number($("stone").value)}, "filterSaved");
  $("always").onchange = () => keep({always_show:$("always").value.split(",").map(x => x.trim()).filter(Boolean)}, "filterSaved");
  $("sounds").replaceChildren(...Object.entries(BANDS).map(([band, text]) => {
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
  try { drawWorn((await api("/api/wear", {character:$("character").value, ...change})).worn); $("wear").hidden = true; await run(); }
  catch (e) { $("worn").replaceChildren(el("p", e.message)); }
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

// ---------------------------------------------------------------- trees

async function drawTrees() {
  const plan = $("plan").value, character = $("character").value;
  treesStale = false;
  const failed = (node, e) => { treesStale = true; node.replaceChildren(notice("Could not draw this tree", [e.message], true)); };
  const atlas = async body => {
    try { RoeTrees.drawAtlas($("atlasTree"), await api("/api/atlas", body), atlas); } catch (e) { failed($("atlasTree"), e); }
  };
  if (plan && character) {
    try { RoeTrees.drawPassive($("passiveTree"), await api("/api/tree", {plan, character})); } catch (e) { failed($("passiveTree"), e); }
  } else $("passiveTree").textContent = "Add a build and a character first.";
  await atlas({});
}

// ---------------------------------------------------------------- agent and credits

const AGENT_TEXT = "Use the ring-of-exiles skill in this folder to help with my Path of Exile 2 build. Start by finding out what I am building.";

async function copyAgent() {
  try { await navigator.clipboard.writeText(AGENT_TEXT); $("agentDone").textContent = "Copied."; }
  catch { $("agentDone").textContent = "Could not copy. Select the text above instead."; }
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
