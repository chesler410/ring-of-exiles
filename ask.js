// The Ask box: skills, supports and keywords from the game data, and what to put in your skills now. Uses the helpers in index.html.
"use strict";

const ASK_TONE = {have:"dim", now:"good", plan:"accent", later:"mid", unknown:"dim"};
const ASK_FIELD = {area:"Area radius in metres", chains:"Chains", projectiles:"Projectiles", duration:"Duration"};
let askTurn = 0, asked = [];  // the questions behind the open answer, so Back works. An empty one is "what to put in now".

const askChip = (text, tone) => { const s = el("span", text, "chip"); s.style.color = `var(--${tone})`; return s; };
const askLink = (name, question = name) => { const b = el("button", name, "link"); b.type = "button"; b.onclick = () => askFor(question); return b; };
const askMarks = list => (list || []).map(s => askChip(s.text, ASK_TONE[s.type] || "dim"));
function askFold(title, ...inside) { const d = el("details"); d.append(el("summary", title), ...inside); return d; }
function askLines(rows) { const u = el("ul", null, "lines"); u.append(...rows); return u; }
function askRow(gem, words = gem.why || gem.text) {
  const li = el("li"), top = el("div", null, "chips");
  top.append(askLink(gem.name), ...askMarks(gem.status)); li.append(top);
  if (words) li.append(el("div", words, "dim small"));
  return li;
}
// A long list opens a part at a time.
function askMore(rows, step = 12) {
  const list = askLines(rows.slice(0, step)), box = el("div"); let shown = step;
  box.append(list);
  if (rows.length > step) {
    const more = el("button", `Show more, ${rows.length - step} left`); more.type = "button";
    more.onclick = () => {
      const next = rows.slice(shown, shown += step); list.append(...next); next[0].querySelector("button")?.focus({preventScroll:true});
      if (shown < rows.length) more.textContent = `Show more, ${rows.length - shown} left`; else more.remove();
    };
    box.append(more);
  }
  return box;
}

// ---------------------------------------------------------------- what to put in your skills now

// Skills the player got since the last save. Kept for this save only, because the next one has them.
const addedKey = () => `added:${$("character").value}`;
const savedAt = () => state?.characters.find(x => x.id === $("character").value)?.modified;
function added() { try { const x = JSON.parse(localStorage.getItem(addedKey())); return x && x.saved === savedAt() ? x.names : []; } catch { return []; } }
function setAdded(names) { localStorage.setItem(addedKey(), JSON.stringify({saved:savedAt(), names})); }

function askPick(gem, place) {
  const box = el("div", null, "pick"), info = el("div"), top = el("div", null, "chips"), pct = Math.round(Math.abs(gem.gain ?? 0) * 100);
  top.append(askLink(gem.name), gem.gain == null ? askChip("Gain not calculated", "dim") : gem.gain > 0 ? askChip(`+${pct}% damage`, "good") : askChip(`${pct}% less damage`, "bad"));
  const facts = [gem.cost ? `Uses ${gem.cost} ${gem.attribute}.` : "", gem.mana.before === gem.mana.after ? "Same mana." : `Mana ${Math.round(gem.mana.before)} to ${Math.round(gem.mana.after)}.`,
    ...Object.entries(gem.changes || {}).map(([k, v]) => `${ASK_FIELD[k] || k[0].toUpperCase() + k.slice(1)}: ${v.before} to ${v.after}.`)];
  info.append(top, el("p", gem.why), el("p", facts.filter(Boolean).join(" "), "dim small"));
  if (gem.note) info.append(el("p", gem.note, "dim small"));
  if (place) box.append(el("b", place)); else box.classList.add("plain");
  box.append(info); return box;
}

function askNow(r) {
  const skills = el("div", null, "split"), out = [skills];
  // A high level character has most sockets full. Those skills go in one closed part, below the ones with something to do.
  const isFull = s => !s.added && !s.free_sockets && !s.picks.length, full = el("div", null, "split");
  const draw = s => {
    const box = el("div"), head = el("h3", null, "chips"); head.append(askLink(s.name)); box.append(head);
    if (s.added) {
      const off = el("button", "Take off", "link"); off.type = "button"; off.setAttribute("aria-label", `Take off ${s.name}`);
      off.onclick = () => { setAdded(added().filter(x => x.toLowerCase() !== s.name.toLowerCase())); askFor("", true); };
      head.append(el("span", "added by you", "tag"), off);
    }
    if (s.has.length) box.append(el("p", `In it now: ${s.has.join(", ")}.`, "dim small"));
    box.append(...s.picks.map((g, i) => askPick(g, ["First", "Second", "Third", "Fourth", "Fifth"][i])));
    if (!s.picks.length) box.append(el("p", s.free_sockets ? "Nothing with a gain that can be calculated fits here now." : "No free socket.", "dim"));
    if (s.more.length) box.append(askFold(`More for ${s.name}`, askMore(s.more.map(g => { const li = el("li"); li.append(askPick(g)); return li; }), 6)));
    return box;
  };
  skills.append(...r.skills.filter(s => !isFull(s)).map(draw)); full.append(...r.skills.filter(isFull).map(draw));
  if (full.children.length) {
    if (!skills.children.length) skills.replaceWith(out[0] = el("p", "Every support socket is full, so there is nothing to add now."));
    out.push(askFold(`Skills with no free socket, ${full.children.length}`, full));
  }
  const names = {str:"Strength", dex:"Dexterity", int:"Intelligence"}, used = r.attributes.used, have = r.attributes.have;
  if (r.skills.some(s => s.picks.length)) out.push(el("p", `All picks fit together. Supports then use ${Object.keys(names).map(k => `${names[k]} ${used[k]} of ${have[k]}`).join(", ")}.`));
  if (r.combos.length) out.push(el("h3", "Use them together"), askLines(r.combos.map(c => {
    const li = el("li"); li.append(el("b", `${c.steps[0]}, then ${c.steps[1]}`), " through ", askLink(c.through), el("div", c.why, "dim small")); return li;
  })));
  const form = el("form", null, "row"), label = el("label", "Got a new skill since your last save?"), box = el("input"), go = el("button", "Add it"), said = el("span");
  box.setAttribute("aria-label", "Name of the new skill"); box.placeholder = "Charged Slash"; box.style.display = "block"; said.setAttribute("role", "status");
  label.append(box); form.append(label, go, said);
  form.onsubmit = async e => {
    e.preventDefault(); const name = box.value.trim(); if (!name) return;
    const before = added(); setAdded([...before.filter(x => x.toLowerCase() !== name.toLowerCase()), name]);
    const wrong = await askFor("", true, true); if (wrong) { setAdded(before); said.textContent = wrong; }
  };
  const tier = el("label", "Best uncut support gem you have"), pick = el("select");
  pick.append(...[1, 2, 3, 4, 5].map(n => { const o = el("option", `Level ${n}`); o.value = n; o.selected = n === r.support_level; return o; }));
  pick.onchange = () => { askTier = Number(pick.value); askFor("", true); }; tier.append(pick); form.append(tier);
  out.push(form, el("p", `Each gain is Path of Building's sum of a skill's parts against a level ${r.enemy_level} enemy. It is good for ranking, not real damage per second. This assumes ${r.sockets_assumed} support sockets in each skill, unless yours has more in it.`, "dim small"));
  return out;
}
let askTier = null;

// ---------------------------------------------------------------- answers

function askSkill(r) {
  const out = [el("p", r.text)], facts = [r.tags && `${r.tags}.`, r.weapon && `Weapon: ${r.weapon}.`, r.spirit && `Reserves ${r.spirit} Spirit.`, r.from_level > 1 && `From level ${r.from_level}.`, r.how_text && r.tier && `${r.how_text} of level ${r.tier} or higher.`];
  if (r.status.length) { const p = el("p", null, "chips"); p.append(...askMarks(r.status)); out.unshift(p); }
  out.push(el("p", facts.filter(Boolean).join(" "), "dim small"));
  if (r.kind === "skill" && r.effects?.length) out.push(askLines(r.effects.slice(0, 8).map(x => el("li", x))));
  const parts = (r.parts || []).filter(p => p.first?.length || p.last?.length), list = lines => askLines(lines.map(x => el("li", x)));
  if (parts.length) out.push(askFold("Numbers at the lowest and highest gem level", ...parts.flatMap(p => [el("h3", p.label), el("p", "Lowest", "dim small"), list(p.first), el("p", "Highest", "dim small"), list(p.last)])));
  if (r.kind === "skill" && r.type !== "Support") { const p = el("p"); p.append(askLink(`Supports for ${r.name}`)); out.push(p); }
  return out;
}

function askSupports(r) {
  const out = [], p = el("p", null, "chips"); p.append(askLink(r.skill.name), ...askMarks(r.skill.status)); out.push(p);
  if (r.in_plan.length) {
    const need = (r.attribute_total || []).map(a => `${a.needs} ${a.attribute}${a.have == null ? "" : `, and you have ${Math.round(a.have)}`}`).join("; ");
    out.push(el("h3", "In your plan"), el("p", need && `Together they need ${need}.`, "dim small"), askLines(r.in_plan.map(g => askRow(g, g.text))));
  }
  const by = Object.fromEntries(r.others.map(g => [g.id, g])), box = el("div"), buttons = el("div", null, "chips");
  const kinds = [...r.groups.map(g => [g.name, g.ids.map(id => by[id]).filter(Boolean)]).filter(g => g[1].length), ["all", r.others]];
  buttons.append(...kinds.map(([name, gems]) => {
    const b = el("button", `${name[0].toUpperCase() + name.slice(1)} (${gems.length})`); b.type = "button"; b.setAttribute("aria-pressed", false);
    b.onclick = () => { for (const x of buttons.children) x.setAttribute("aria-pressed", x === b); box.replaceChildren(askMore(gems.map(g => askRow(g, g.text)))); };
    return b;
  }));
  if (r.others.length) out.push(askFold(`${r.in_plan.length ? "Other supports" : "Supports"} that fit, ${r.others_count}`, el("p", "Pick what you want more of. The groups come from the words in each gem.", "dim small"), buttons, box));
  if (!r.in_plan.length && out.at(-1).tagName === "DETAILS") out.at(-1).open = true;
  return out;
}

function askKeyword(r) {
  const out = r.meaning ? [el("p", r.meaning)] : [];
  if (r.loose) out.push(el("p", "No gem uses these exact words, so these are near matches.", "dim"));
  const split = el("div", null, "split");
  for (const [title, gems] of [["Gives it", r.enters], ["Uses it", r.stronger]]) if (gems.length) { const d = el("div"); d.append(el("h3", title), askMore(gems.map(g => askRow(g)), 6)); split.append(d); }
  if (split.children.length) out.push(split);
  if (r.supports.length) out.push(askFold(`Supports, ${r.supports.length}`, askMore(r.supports.map(g => askRow(g)))));
  if (r.mentions?.length) out.push(askFold(`Others that mention it, ${r.mentions.length}`, askMore(r.mentions.map(g => askRow(g)))));
  return out;
}

const ASK_DRAW = {now:askNow, skill:askSkill, supports:askSupports, keyword:askKeyword,
  list:r => [askMore(r.gems.map(g => askRow(g)))],
  fit:r => [el("p", r.say), askLines([r.support, r.skill].map(g => askRow(g, g.text)))],
  none:r => { const p = el("p", "Did you mean "); (r.suggestions || []).forEach((x, i) => p.append(i ? ", " : "", askLink(x))); p.append("?");
    return [...(r.suggestions?.length ? [p] : []), el("p", "This knows skills, supports and the words in them. It does not know quests, bosses, items or prices.", "dim")]; }};

// `again` redraws the same question. Returns what went wrong, if `quiet` keeps the old answer open.
async function askFor(question, again, quiet) {
  const turn = ++askTurn, box = $("answer"), plan = $("plan").value, character = $("character").value;
  if (!again && asked.at(-1) !== question) asked.push(question);
  $("ask").value = question; box.hidden = false; box.setAttribute("aria-busy", true);
  const wait = question ? "Looking" : "Trying supports in Path of Building. A new character takes seconds, a high level one about half a minute.";
  if (!question || !box.children.length) { if (!quiet) box.replaceChildren(el("p", wait, "dim")); say(wait); }
  try {
    if (!question && !character) throw new Error("Add your character first. The Add build tab has the steps. You can still ask about any skill.");
    const r = question ? await api("/api/ask", {question, plan, character}) : await api("/api/supports", {plan, character, add:added(), tier:askTier});
    if (turn !== askTurn) return;
    const bar = el("div", null, "askBar"), title = el("h2", r.title), end = el("button", "Close", "link"), back = el("button", "Back", "link");
    title.tabIndex = -1; end.type = back.type = "button"; end.onclick = closeAsk; back.onclick = () => { asked.pop(); askFor(asked.at(-1), true); };
    if (asked.length > 1) bar.append(back); bar.append(end);
    const save = r.character?.saved ? ` Your character: level ${r.character.level}, saved ${new Date(r.character.saved * 1000).toLocaleString([], {month:"short", day:"numeric", hour:"numeric", minute:"2-digit"})}.` : "";
    box.replaceChildren(bar, title, ...ASK_DRAW[r.kind](r), el("p", `Game data: ${r.data.name} ${r.data.version.split("-")[0]}, files from ${r.data.date}.${save} A newer game patch may have changed things.`, "fresh"));
    title.focus({preventScroll:true}); say(r.say);
    if (box.getBoundingClientRect().top < 0 || box.getBoundingClientRect().top > innerHeight / 2) box.scrollIntoView();
  } catch (e) {
    if (turn !== askTurn) return;
    say(e.message); if (quiet) return e.message;
    const end = el("button", "Close"); end.type = "button"; end.onclick = closeAsk;
    box.replaceChildren(el("h2", "That did not work"), el("p", e.message), end);
  } finally { if (turn === askTurn) box.removeAttribute("aria-busy"); }
}
function closeAsk() { askTurn++; asked = []; $("answer").hidden = true; $("answer").replaceChildren(); $("ask").value = ""; $("ask").focus({preventScroll:true}); }

$("askForm").onsubmit = e => { e.preventDefault(); asked = []; askFor($("ask").value.trim()); };
// An answer belongs to the character and the build it was made for.
for (const id of ["plan", "character"]) $(id).addEventListener("change", () => { askTier = null; if (!$("answer").hidden) { askTurn++; asked = []; $("answer").hidden = true; $("answer").replaceChildren(); $("ask").value = ""; } });
document.addEventListener("keydown", e => {
  if (e.key === "/" && !e.ctrlKey && !e.altKey && !e.metaKey && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); $("ask").focus(); }
  if (e.key === "Escape" && !$("answer").hidden && (document.activeElement === $("ask") || $("answer").contains(document.activeElement))) closeAsk();
});
