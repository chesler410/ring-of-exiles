// Draws the passive and atlas trees from what trees.py returns. No libraries. Text only ever goes in through textContent.
(() => {
"use strict";

const LOOK = `
.roe-tree, .roe-trees, .roe-follow { --tint:var(--accent); } .roe-tree { display:grid; grid-template-columns:minmax(0,1fr) 360px; gap:20px; } .roe-tree > * { min-width:0; }
.roe-map { position:relative; isolation:isolate; } .roe-map canvas { display:block; width:100%; height:min(72vh,640px); border:1px solid color-mix(in srgb, var(--tint) 38%, var(--line)); border-radius:8px;
  background:var(--bg); touch-action:none; cursor:grab; } .roe-map canvas.on-point { cursor:pointer; } .roe-map canvas.moving { cursor:grabbing; }
.roe-bar { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px; } .roe-bar button, .roe-info button, .roe-pick button, .roe-note button { padding:4px 10px; font-size:14px; }
.roe-tree button:hover { border-color:var(--tint); } .roe-bar button[aria-pressed=true], .roe-pick button[aria-pressed=true] { color:var(--tint); border-color:var(--tint); }
.roe-gap { flex:1; }
.roe-trees { display:grid; grid-template-columns:repeat(auto-fit,minmax(138px,1fr)); gap:8px; margin:4px 0 14px; }
.roe-trees button { display:grid; grid-template-columns:auto minmax(0,1fr); gap:0 9px; align-items:center; text-align:left; padding:9px 11px 10px; line-height:1.35; border-color:var(--line); }
.roe-trees button:hover { border-color:var(--tint); } .roe-trees svg { width:26px; height:26px; grid-row:span 2; fill:none; stroke:var(--tint); stroke-width:1.5; stroke-linejoin:round; stroke-linecap:round; }
.roe-trees b { font-weight:600; font-size:15px; } .roe-trees span { font-size:13px; color:var(--dim); font-variant-numeric:tabular-nums; }
.roe-trees button[aria-pressed=true] { border-color:var(--tint); box-shadow:inset 0 0 0 1px var(--tint); background:radial-gradient(120% 160% at 0 0, color-mix(in srgb, var(--tint) 14%, var(--raised)), var(--raised) 75%); }
.roe-trees button[aria-pressed=true] b { color:var(--tint); }
.roe-meter { height:4px; border-radius:2px; background:var(--line); overflow:hidden; } .roe-meter i { display:block; height:100%; border-radius:2px; background:var(--tint); }
.roe-trees .roe-meter { grid-column:1 / -1; margin-top:8px; } .roe-sum { margin:0 0 14px; } .roe-sum p { margin:0 0 6px; }
.roe-tip { position:absolute; z-index:2; width:max-content; max-width:min(300px,100%); pointer-events:none; background:var(--panel); border:1px solid var(--tint); border-radius:8px;
  padding:9px 12px 10px; font-size:14px; line-height:1.4; box-shadow:0 6px 24px rgb(0 0 0 / .55); }
.roe-tip p, .roe-info p { margin:4px 0 0; } .roe-info p:only-child { margin:0; } .roe-tip b, .roe-info b { color:var(--tint); font-size:15px; } .roe-kind { display:block; font-size:13px; color:var(--dim); }
.roe-legend { display:flex; flex-wrap:wrap; gap:4px 16px; margin:10px 0 0; padding:0; list-style:none; font-size:14px; color:var(--dim); }
.roe-legend li { display:flex; align-items:center; gap:6px; margin:0; } .roe-legend canvas { width:22px; height:22px; }
.roe-info { border:1px solid var(--line); border-left:3px solid var(--tint); border-radius:8px; padding:11px 14px; margin-top:12px; font-size:15px; min-height:74px; }
.roe-info .roe-bar { margin:10px 0 0; } .roe-tag { display:inline-block; border:1px solid currentColor; border-radius:4px; padding:0 6px; font-size:13px; margin:5px 6px 0 0; color:var(--dim); }
.roe-tag.do { color:var(--tint); } .roe-tag.warn { color:var(--bad); font-weight:600; background:color-mix(in srgb, var(--bad) 14%, transparent); }
.roe-list { max-height:calc(min(72vh,640px) + 150px); overflow-y:auto; padding:2px 14px 2px 2px; overscroll-behavior:contain; scrollbar-width:thin; scrollbar-color:var(--edge) transparent; }
.roe-list h3 { font:600 18px/1.3 var(--head); margin:22px 0 6px; } .roe-list h3:first-child { margin-top:0; }
.roe-list h4 { display:flex; gap:10px; align-items:baseline; justify-content:space-between; font-size:13px; font-weight:600; color:var(--dim); margin:16px 0 0; padding-bottom:4px; border-bottom:1px solid color-mix(in srgb, var(--tint) 45%, var(--line)); }
.roe-list h4 span { flex:none; font-weight:400; } .roe-list ol, .roe-list ul { list-style:none; margin:0; padding:0; }
.roe-list li { display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center; margin:0; padding:8px 0; border-bottom:1px solid var(--line); font-size:14px; line-height:1.4; } .roe-list li:last-child { border-bottom:0; }
.roe-lead { display:flex; gap:9px; align-items:center; margin-right:10px; } .roe-lead input { appearance:none; display:grid; place-items:center; width:20px; height:20px; margin:0; padding:0; flex:none; cursor:pointer; border-radius:5px; }
.roe-lead input:hover { border-color:var(--tint); } .roe-lead input:checked { background:var(--tint); border-color:var(--tint); } .roe-lead input:checked::before { content:""; width:5px; height:10px; margin-top:-3px; border:solid var(--bg); border-width:0 2px 2px 0; transform:rotate(45deg); }
.roe-num { min-width:25px; height:25px; padding:0 5px; border:1px dashed var(--tint); border-radius:13px; color:var(--tint); font-size:13px; font-weight:600; line-height:23px; text-align:center; font-variant-numeric:tabular-nums; }
.roe-num.next { border:1px solid var(--ember); background:var(--ember); color:var(--bg); }
.roe-list li .roe-go { grid-column:2; min-width:0; margin:0; text-align:left; background:none; border:0; padding:2px 0; font-size:15px; } .roe-go:hover { text-decoration:underline; } .roe-go.big { font-weight:600; color:var(--tint); }
.roe-list li > button:not(.roe-go) { margin-left:8px; } .roe-sub { grid-column:2 / -1; color:var(--dim); } .roe-sub:empty { display:none; } .roe-tags { display:block; }
.roe-note { border-left:3px solid var(--mid); padding:2px 0 2px 10px; margin:0 0 12px; font-size:14px; } .roe-note button { margin:2px 6px 4px 0; }
.roe-follow { border-left:3px solid var(--tint); padding:1px 0 1px 12px; margin:0 0 14px; font-size:15px; } .roe-follow p { margin:0; } .roe-follow .roe-note { margin-top:6px; } .roe-follow a, .roe-follow b { color:var(--tint); font-weight:600; }
.roe-list details { margin-top:18px; } .roe-list summary { cursor:pointer; font:600 18px/1.3 var(--head); color:var(--text); } .roe-list summary:hover { color:var(--tint); } .roe-list details > p { margin-top:6px; }
.roe-pick label { margin-top:8px; } .roe-pick input:not([type=checkbox]) { width:100%; margin:4px 0; } .roe-pick button { margin-top:6px; } .roe-pick li button { margin-top:0; }
.roe-modes { display:flex; flex-wrap:wrap; gap:6px; align-items:center; font-size:14px; color:var(--dim); } .roe-bar button[aria-disabled=true] { opacity:.55; cursor:default; }
.roe-said { position:absolute; left:10px; right:10px; bottom:10px; z-index:1; width:fit-content; margin:0; padding:6px 12px; pointer-events:none; background:var(--panel); border:1px solid var(--tint); border-radius:8px; font-size:14px; line-height:1.4; }
.roe-do { color:var(--ember); }
.roe-masters { --tint:var(--accent); } .roe-row { border:0; margin:16px 0 0; padding:0; display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; } .roe-row legend { font:600 18px/1.3 var(--head); padding:0; margin-bottom:6px; }
.roe-card { display:flex; flex-direction:column; border:1px solid var(--line); border-radius:8px; padding:10px 12px; font-size:14px; } .roe-card p { margin:4px 0 0; } .roe-card .roe-bar { margin:auto 0 0; padding-top:10px; }
.roe-card.press { cursor:pointer; } .roe-card.press:hover { background:color-mix(in srgb, var(--tint) 8%, transparent); }
.roe-card.planned { border-color:var(--tint); } .roe-card.taken { border-color:var(--tint); box-shadow:inset 4px 0 0 var(--tint); }
@media (max-width:900px) { .roe-row { grid-template-columns:minmax(0,1fr); } .roe-tree { grid-template-columns:minmax(0,1fr); } .roe-list { max-height:none; padding:0; } .roe-map canvas { height:60vh; } }
@media (max-width:500px) { .roe-modes > span { display:none; } }
@media (pointer:coarse) { .roe-bar button, .roe-info button { min-height:40px; } }`;

// Each atlas tree has its own light and its own sign, so they do not only differ by colour. Anything unknown gets the first one.
const STAR = {tint: "var(--accent)", sign: "M12 2 14.5 9.5 22 12 14.5 14.5 12 22 9.5 14.5 2 12 9.5 9.5Z"};
const THEMES = new Map([
  ["Main atlas", STAR],
  ["Ritual", {tint: "#ff9fd0", sign: "M12 3A9 9 0 1 0 12 21 9 9 0 1 0 12 3M12 7 16.5 15H7.5Z"}],
  ["Breach", {tint: "var(--breach)", sign: "M12 2C4 8 4 16 12 22 20 16 20 8 12 2M12 7C9.5 10 9.5 14 12 17 14.5 14 14.5 10 12 7"}],
  ["Delirium", {tint: "#c3d2ff", sign: "M12 2 20 8 17 20 7 22 4 9ZM12 2 11 12 20 8M11 12 17 20M11 12 4 9M11 12 7 22"}],
  ["Abyss", {tint: "#3fe0b0", sign: "M3 5 8 9 12 22 16 9 21 5M8 3 12 9 16 3"}],
  ["Incursion", {tint: "#cbe35f", sign: "M2 20H22M4 20V16H7V12H10V7H14V12H17V16H20V20"}],
  ["Expedition", {tint: "#7fb4ff", sign: "M6 22V3L19 7 6 12M3 22H10"}],
]);
const theme = name => THEMES.get(name) || STAR;
const still = matchMedia("(prefers-reduced-motion: reduce)");

const SIZE = {small: 20, attribute: 20, notable: 34, socket: 32, keystone: 46, start: 42};
const KIND = {small: "Small point", attribute: "Attribute point", notable: "Notable", socket: "Jewel socket", keystone: "Keystone", start: "Start"};
const STATE = {taken: "Taken", next: "Next", later: "Later", off: "Off plan", rest: "Not planned"};
const ORDER = ["rest", "later", "off", "taken", "next"]; // what is drawn last lies on top
const FONT = '600 13px "Segoe UI", system-ui, sans-serif';
const memory = new WeakMap(); // camera, scroll and search per place on the page, so a redraw does not jump

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function button(text, act, key) {
  const b = el("button", text);
  b.type = "button";
  b.onclick = act;
  if (key) b.dataset.key = key;
  return b;
}
const many = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

function signIcon(path) {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), p = document.createElementNS(ns, "path");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  p.setAttribute("d", path);
  svg.append(p);
  return svg;
}
function meter(part, whole) { // only a picture, the numbers are always written beside it
  const bar = el("div", null, "roe-meter"), fill = el("i");
  bar.setAttribute("aria-hidden", "true");
  fill.style.width = `${whole ? Math.min(100, part / whole * 100) : 0}%`;
  bar.append(fill);
  return bar;
}

// Canvas cannot read var(), so the page's colours are looked up here.
function colours(node) {
  const css = getComputedStyle(node), get = (name, other) => css.getPropertyValue(name).trim() || other;
  return {bg: get("--bg", "#0a0d1c"), text: get("--text", "#eceffb"), dim: get("--dim", "#a6b0d3"), tint: get("--tint", "") || get("--accent", "#7fe3f2"),
          next: get("--ember", "#ffa45c"), breach: get("--breach", "#d57bf2"), bad: get("--bad", "#ff7a86")};
}

// ---------------------------------------------------------------- the night sky, painted once and reused

const glows = new Map(), skies = new Map(), dust = new Map();
const sheet = (w, h) => { const s = el("canvas"); s.width = Math.max(1, Math.round(w)); s.height = Math.max(1, Math.round(h)); return s; };
function glow(colour) { // a soft round light
  if (!glows.has(colour)) {
    const s = sheet(128, 128), g = s.getContext("2d"), fade = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    for (const [at, alpha] of [[0, 1], [0.25, 0.62], [0.5, 0.25], [0.75, 0.06], [1, 0]]) fade.addColorStop(at, `rgb(0 0 0 / ${alpha})`);
    g.fillStyle = colour; g.fillRect(0, 0, 128, 128);
    g.globalCompositeOperation = "destination-in"; g.fillStyle = fade; g.fillRect(0, 0, 128, 128);
    glows.set(colour, s);
  }
  return glows.get(colour);
}
function chance(word) { // the same word always gives the same sky, so a redraw never changes it
  let h = 2166136261;
  for (const x of word) h = Math.imul(h ^ x.codePointAt(0), 16777619);
  return () => { h = Math.imul(h ^ h >>> 15, 2246822507) + 0x6d2b79f5 | 0; return ((h ^ h >>> 13) >>> 0) / 4294967296; };
}
function sky(c, w, h, ratio, name, sign) {
  const key = [name, w, h, ratio, c.bg, c.tint].join();
  if (!skies.has(key)) {
    if (skies.size > 12) skies.clear(); // old window sizes
    const s = sheet(w * ratio, h * ratio), g = s.getContext("2d"), roll = chance(name);
    g.scale(ratio, ratio);
    g.fillStyle = c.bg; g.fillRect(0, 0, w, h);
    const cloud = (colour, x, y, size, alpha) => { g.globalAlpha = alpha; g.drawImage(glow(colour), x - size, y - size * 0.7, size * 2, size * 1.4); };
    const turn = roll() * Math.PI * 2, reach = Math.max(w, h);
    for (let i = 0; i < 7; i++) { // a slanted band of cloud through the middle
      const along = (i / 6 - 0.5) * 1.1, off = (roll() - 0.5) * 0.3;
      cloud(i % 3 === 1 ? c.breach : c.tint, w / 2 + (Math.cos(turn) * along - Math.sin(turn) * off) * w, h / 2 + (Math.sin(turn) * along + Math.cos(turn) * off) * h,
        reach * (0.24 + roll() * 0.22), 0.13 + roll() * 0.09);
    }
    cloud(c.next, w * roll(), h * (roll() < 0.5 ? 0.02 : 0.98), reach * 0.26, 0.07);
    const big = Math.min(w, h) * 0.8 / 24;
    g.globalAlpha = 0.07; g.strokeStyle = c.tint; g.lineWidth = 0.3; g.lineJoin = "round";
    g.translate(w / 2 - 12 * big, h / 2 - 12 * big); g.scale(big, big); g.stroke(new Path2D(sign));
    skies.set(key, s);
  }
  return skies.get(key);
}
const TILE = 512;
function stars(c, ratio) { // one square of small stars that repeats
  const key = [ratio, c.text, c.tint, c.next].join();
  if (!dust.has(key)) {
    const s = sheet(TILE * ratio, TILE * ratio), g = s.getContext("2d"), roll = chance("stars");
    g.scale(ratio, ratio);
    for (let i = 0; i < 95; i++) {
      const r = 0.35 + roll() ** 4 * 0.9, x = 3 + roll() * (TILE - 6), y = 3 + roll() * (TILE - 6);
      g.fillStyle = i % 19 === 0 ? c.next : i % 4 === 0 ? c.tint : c.text;
      g.globalAlpha = 0.2 + roll() * 0.4;
      g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
    }
    dust.set(key, s);
  }
  return dust.get(key);
}

// ---------------------------------------------------------------- shapes

function outline(path, kind, x, y, r) {
  if (kind === "keystone") { path.moveTo(x, y - r); path.lineTo(x + r, y); path.lineTo(x, y + r); path.lineTo(x - r, y); path.closePath(); }
  else if (kind === "socket") path.rect(x - r * 0.85, y - r * 0.85, r * 1.7, r * 1.7);
  else { path.moveTo(x + r, y); path.arc(x, y, r, 0, Math.PI * 2); }
}
// One point in screen pixels. Every state has its own drawing, so it reads without colour too.
function paint(ctx, c, n, x, y, r) {
  const fill = {taken: c.tint, next: c.next}[n.state] || c.bg, line = {taken: c.tint, next: c.next, off: c.bad, later: c.tint, rest: c.dim}[n.state];
  const notable = n.kind === "notable" && r > 7;
  ctx.beginPath();
  outline(ctx, n.kind, x, y, r);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = line;
  ctx.lineWidth = Math.max(1.5, r * 0.13);
  ctx.setLineDash(n.state === "later" && r > 5 ? [r * 0.45, r * 0.3] : []);
  ctx.stroke();
  ctx.setLineDash([]);
  if (n.state === "taken") { // a lit star has a white heart
    const h = r * (notable ? 0.52 : 0.62), q = h * 0.26;
    ctx.beginPath();
    if (r < 6) ctx.arc(x, y, r * 0.45, 0, Math.PI * 2);
    else { ctx.moveTo(x, y - h); for (const [a, b] of [[q, -q], [h, 0], [q, q], [0, h], [-q, q], [-h, 0], [-q, -q]]) ctx.lineTo(x + a, y + b); ctx.closePath(); }
    ctx.fillStyle = c.text;
    ctx.fill();
  }
  if (n.state === "next") { // a second ring around it
    ctx.beginPath();
    outline(ctx, n.kind, x, y, r + 4);
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }
  if (n.state === "off") { // crossed out
    const d = r * 0.6;
    ctx.beginPath();
    ctx.moveTo(x - d, y - d); ctx.lineTo(x + d, y + d); ctx.moveTo(x + d, y - d); ctx.lineTo(x - d, y + d);
    ctx.lineWidth = Math.max(1.5, r * 0.2);
    ctx.stroke();
  }
  if (notable && n.state !== "next") { // notables have an inner ring
    ctx.beginPath();
    ctx.arc(x, y, r * 0.66, 0, Math.PI * 2);
    ctx.strokeStyle = n.state === "taken" ? c.bg : line;
    ctx.lineWidth = Math.max(1, r * 0.08);
    ctx.stroke();
  }
  if (n.n && r > 7 && (n.state === "next" || n.state === "later")) {
    ctx.fillStyle = n.state === "next" ? c.bg : c.tint;
    ctx.font = `700 ${Math.min(16, Math.max(9, r * 0.95))}px "Segoe UI", system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(n.n, x, y + 0.5);
  }
}
function rays(ctx, c, x, y, r) { // four points of light around the one to take first
  const from = r + 6, to = from + Math.max(9, r * 0.55), w = Math.max(2.5, r * 0.14);
  ctx.beginPath();
  for (const [a, b] of [[0, -1], [1, 0], [0, 1], [-1, 0]]) {
    ctx.moveTo(x + a * from + b * w, y + b * from + a * w); ctx.lineTo(x + a * to, y + b * to); ctx.lineTo(x + a * from - b * w, y + b * from - a * w); ctx.closePath();
  }
  ctx.fillStyle = c.next;
  ctx.fill();
}
function alarm(ctx, c, x, y, s) { // "harder monsters": a filled triangle, with an exclamation mark once there is room
  ctx.beginPath(); ctx.moveTo(x, y - s); ctx.lineTo(x + s, y + s * 0.8); ctx.lineTo(x - s, y + s * 0.8); ctx.closePath();
  ctx.lineJoin = "round"; ctx.strokeStyle = c.bg; ctx.lineWidth = 4; ctx.stroke();
  ctx.fillStyle = c.bad; ctx.fill();
  if (s < 7) return;
  ctx.fillStyle = c.bg; ctx.font = `800 ${Math.round(s * 1.3)}px system-ui`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText("!", x, y + s * 0.16);
}

// ---------------------------------------------------------------- the map

function drawMap(map, keep, options) {
  const box = el("div"), canvas = el("canvas"), tip = el("div", null, "roe-tip"), info = el("div", null, "roe-info");
  const ctx = canvas.getContext("2d"), {nodes, links} = map, byId = new Map(nodes.map(n => [n.id, n]));
  const main = nodes.filter(n => !n.ascendancy), side = nodes.filter(n => n.ascendancy), used = list => list.filter(n => n.state !== "rest");
  let width = 0, height = 0, queued = false, hover = null, picked = byId.get(keep.picked) || null, c = null;
  canvas.tabIndex = 0;
  canvas.dataset.key = "map";
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", `${options.label}. Arrow keys move, plus and minus zoom, 0 shows your points.${options.act ? " Enter does to the chosen point what a click does, and Control Z undoes." : ""} Everything is also in the list.`);
  info.setAttribute("aria-live", "polite");
  tip.hidden = true;

  // Links and plain points are built once and reused for every frame. The plain ones, thousands of them, are kept in blocks so only
  // the blocks in view are drawn, and then kept as a picture while the map moves.
  const BLOCK = 3000, lines = {plan: new Path2D(), next: new Path2D(), taken: new Path2D()}, blocks = new Map(), linked = new Set();
  const size = n => SIZE[n.kind] * (options.scale || 1); // atlas points lie further apart, so they are drawn bigger
  const has = n => n.state === "taken" || n.state === "off" || n.kind === "start" && n.state !== "rest";
  const block = (x, y, pad) => {
    const key = `${Math.floor(x / BLOCK)},${Math.floor(y / BLOCK)}`;
    if (!blocks.has(key)) blocks.set(key, {lines: new Path2D(), dots: new Path2D(), box: [x, y, x, y]});
    const b = blocks.get(key), m = b.box;
    b.box = [Math.min(m[0], x - pad), Math.min(m[1], y - pad), Math.max(m[2], x + pad), Math.max(m[3], y + pad)];
    return b;
  };
  for (const [i, j, cx, cy, r] of links) {
    const a = nodes[i], b = nodes[j], quiet = a.state === "rest" || b.state === "rest";
    const path = quiet ? block((a.x + b.x) / 2, (a.y + b.y) / 2, Math.hypot(a.x - b.x, a.y - b.y)).lines
      : lines[has(a) && has(b) ? "taken" : (a.state === "next" || has(a)) && (b.state === "next" || has(b)) ? "next" : "plan"];
    linked.add(a).add(b);
    path.moveTo(a.x, a.y);
    if (r) {
      const from = Math.atan2(a.y - cy, a.x - cx), to = Math.atan2(b.y - cy, b.x - cx);
      path.arc(cx, cy, r, from, to, (to - from + Math.PI * 4) % (Math.PI * 2) > Math.PI);
    } else path.lineTo(b.x, b.y);
  }
  for (const n of nodes) if (n.state === "rest") outline(block(n.x, n.y, size(n)).dots, n.kind, n.x, n.y, size(n));
  const special = used(nodes).sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state));
  const first = special.filter(n => n.state === "next").sort((a, b) => a.n - b.n)[0];
  const big = nodes.filter(n => ["notable", "keystone", "start"].includes(n.kind)), shown = nodes.filter(n => n.harder && n.harder.length);
  // Some points, like quest rewards, hang on nothing and lie far off. They are drawn, but do not decide what the first view shows.
  const mine = used(main).filter(n => linked.has(n)).length > 1 ? used(main).filter(n => linked.has(n)) : used(main);

  const sx = x => (x - keep.x) * keep.zoom + width / 2, sy = y => (y - keep.y) * keep.zoom + height / 2;
  const radius = n => Math.max(size(n) * keep.zoom, n.state === "rest" ? 0 : n.kind === "small" || n.kind === "attribute" ? 2.5 : 4);
  const seen = (n, pad = 60) => { const x = sx(n.x), y = sy(n.y); return x > -pad && y > -pad && x < width + pad && y < height + pad; };

  const EDGE = 220, kept = {sheet: null, zoom: 0, x: 0, y: 0, edge: 0, ratio: 0};
  function plain(ratio) { // unplanned links and points, drawn again only after a zoom or a long drag
    const p = kept, z = keep.zoom, same = p.sheet && p.zoom === z && p.ratio === ratio && p.w === width && p.h === height;
    if (!same || Math.abs(p.x - keep.x) * z > p.edge || Math.abs(p.y - keep.y) * z > p.edge) {
      const edge = same ? EDGE : 0, w = width + edge * 2, h = height + edge * 2;
      if (!p.sheet || p.sheet.width !== Math.round(w * ratio) || p.sheet.height !== Math.round(h * ratio)) p.sheet = sheet(w * ratio, h * ratio);
      Object.assign(p, {zoom: z, x: keep.x, y: keep.y, edge, ratio, w: width, h: height});
      const g = p.sheet.getContext("2d"), halfW = w / 2 / z, halfH = h / 2 / z;
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.clearRect(0, 0, p.sheet.width, p.sheet.height);
      g.setTransform(ratio * z, 0, 0, ratio * z, ratio * (w / 2 - keep.x * z), ratio * (h / 2 - keep.y * z));
      const near = [...blocks.values()].filter(({box: m}) => m[2] > keep.x - halfW && m[0] < keep.x + halfW && m[3] > keep.y - halfH && m[1] < keep.y + halfH);
      g.strokeStyle = c.dim; g.lineWidth = 1 / z; g.globalAlpha = 0.27;
      for (const b of near) g.stroke(b.lines);
      g.fillStyle = c.bg; g.globalAlpha = 1;
      for (const b of near) g.fill(b.dots);
      g.lineWidth = Math.max(0.8, z * 5) / z; g.globalAlpha = 0.6;
      for (const b of near) g.stroke(b.dots);
    }
    ctx.drawImage(p.sheet, Math.round(((p.x - keep.x) * z - p.edge) * ratio), Math.round(((p.y - keep.y) * z - p.edge) * ratio));
  }

  function frame() {
    queued = false;
    if (!width) return;
    const ratio = canvas.width / width, z = keep.zoom;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    ctx.drawImage(sky(c, width, height, ratio, options.label, options.sign), 0, 0);
    const drift = still.matches ? 0 : 0.014, tile = TILE * ratio, from = v => { const d = -v * drift * ratio % tile; return Math.round(d > 0 ? d - tile : d); };
    for (let x = from(keep.x); x < canvas.width; x += tile) for (let y = from(keep.y); y < canvas.height; y += tile) ctx.drawImage(stars(c, ratio), x, y);
    plain(ratio);
    ctx.setTransform(ratio * z, 0, 0, ratio * z, ratio * (width / 2 - keep.x * z), ratio * (height / 2 - keep.y * z));
    const stroke = (path, colour, pixels, alpha, dash) => {
      ctx.globalAlpha = alpha; ctx.strokeStyle = colour; ctx.lineWidth = pixels / z; ctx.setLineDash(dash ? dash.map(d => d / z) : []); ctx.stroke(path);
    };
    ctx.lineCap = "round";
    stroke(lines.plan, c.tint, Math.max(1.5, z * 7), 0.75, [2, 7]);
    stroke(lines.next, c.next, Math.max(2, z * 9), 1, [8, 6]);
    stroke(lines.taken, c.tint, Math.max(9, z * 58), 0.1);
    stroke(lines.taken, c.tint, Math.max(5, z * 30), 0.2);
    stroke(lines.taken, c.tint, Math.max(2, z * 12), 1);
    stroke(lines.taken, c.text, Math.max(0.7, z * 4), 0.75);
    ctx.lineCap = "butt";
    ctx.setLineDash([]);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const near = special.filter(n => seen(n));
    for (const n of near) {
      const light = {taken: [c.tint, 2.3, 5, 0.55], next: [c.next, 2.6, 12, 0.75], off: [c.bad, 2, 4, 0.3]}[n.state];
      if (!light) continue;
      const x = sx(n.x), y = sy(n.y), r = radius(n) * light[1] + light[2];
      ctx.globalAlpha = light[3];
      ctx.drawImage(glow(light[0]), x - r, y - r, r * 2, r * 2);
    }
    ctx.globalAlpha = 1;
    for (const n of near) paint(ctx, c, n, sx(n.x), sy(n.y), radius(n));
    if (first && seen(first)) rays(ctx, c, sx(first.x), sy(first.y), radius(first));
    for (const n of nodes) if (n.target && seen(n)) ring(n, c.text, Math.min(8, 3 + radius(n) * 0.4), [3, 3]);
    names(z);
    for (const n of shown) if (seen(n) && radius(n) > 3) { const [x, y, s] = warning(n); alarm(ctx, c, sx(n.x) + x, sy(n.y) + y, s); }
    const [lit, tone] = options.lit && options.lit(hover || picked, !!hover) || [[]]; // what a click here would take along, or cut off
    for (const id of lit) { const n = byId.get(id); if (n && seen(n)) ring(n, c[tone], 5); }
    if (picked) ring(picked, c.text, 7);
    if (hover && hover !== picked) ring(hover, c.text, 6);
  }
  function ring(n, colour, gap, dash) {
    ctx.beginPath();
    ctx.arc(sx(n.x), sy(n.y), radius(n) + gap, 0, Math.PI * 2);
    ctx.strokeStyle = colour; ctx.lineWidth = 2; ctx.setLineDash(dash || []); ctx.stroke(); ctx.setLineDash([]);
  }
  const warning = n => { const r = radius(n), s = Math.min(10, Math.max(5, r * 0.45)), d = r * 0.72 + (n.target ? 6 : 3); return [d + s * 0.6, -d - s * 0.5, s]; };

  // Names are placed once per zoom level, for the whole map, so they never jump while it is dragged. Planned names choose first,
  // each below, above, right or left of its point, and a name nobody planned is left out when there is no free spot.
  const wide = new Map();
  let placed = {zoom: 0, names: []};
  function place(z) {
    const cells = new Map(), rank = {next: 0, later: 1, off: 2, taken: 3, rest: 4};
    const over = (b, act) => { for (let i = Math.floor(b[0] / 80); i <= Math.floor(b[2] / 80); i++) for (let j = Math.floor(b[1] / 80); j <= Math.floor(b[3] / 80); j++) if (act(i * 100003 + j)) return true; return false; };
    const put = b => { over(b, k => { if (cells.has(k)) cells.get(k).push(b); else cells.set(k, [b]); }); };
    const hit = (b, firm) => over(b, k => (cells.get(k) || []).some(o => (o.firm || !firm) && o[0] < b[2] && o[2] > b[0] && o[1] < b[3] && o[3] > b[1]));
    const room = n => n === first ? radius(n) + 6 + Math.max(9, radius(n) * 0.55) : radius(n) + (n.target ? 10 : n.state === "next" ? 5 : 2);
    for (const n of z > 0.17 ? nodes : special) { const r = radius(n) * 0.85, x = n.x * z, y = n.y * z; put([x - r, y - r, x + r, y + r]); }
    for (const n of shown) if (radius(n) > 3) { const [dx, dy, s] = warning(n), x = n.x * z + dx, y = n.y * z + dy; put(Object.assign([x - s, y - s, x + s, y + s], {firm: true})); }
    const names = [];
    for (const n of big.filter(n => n.state === "next" || z > (n.state === "rest" ? 0.17 : options.scale ? 0.14 : 0.075)).sort((a, b) => rank[a.state] - rank[b.state])) {
      if (!wide.has(n.name)) { ctx.font = FONT; wide.set(n.name, ctx.measureText(n.name).width); }
      const w = wide.get(n.name) / 2 + 3, x = n.x * z, y = n.y * z, r = room(n) + 2, h = 17;
      const spots = [[x, y + r], [x, y - r - h], [x + r + w, y - h / 2], [x - r - w, y - h / 2]].map(([a, b]) => [a - w, b, a + w, b + h]);
      const spot = spots.find(b => !hit(b)) || n.state !== "rest" && spots.find(b => !hit(b, true)) || n.state === "next" && spots[0];
      if (!spot) continue;
      spot.name = n;
      spot.firm = true; // names and warnings are never covered by a later name, points may be
      spot.beside = spots.indexOf(spot) > 1;
      spot.below = y + r + h / 2;
      put(spot);
      names.push(spot);
    }
    return {zoom: z, names};
  }
  function names(z) {
    if (placed.zoom !== z) placed = place(z);
    const left = width / 2 - keep.x * z, top = height / 2 - keep.y * z;
    ctx.font = FONT;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.lineWidth = 4; ctx.lineJoin = "round"; ctx.strokeStyle = c.bg;
    for (const b of placed.names) {
      const n = b.name, half = (b[2] - b[0]) / 2, cut = b[0] + left < 0 || b[2] + left > width, under = cut && b.beside;
      const y = (under ? b.below : (b[1] + b[3]) / 2) + top;
      if (n.state === "rest" && (b[0] + left < -12 || b[2] + left > width + 12)) continue; // sliding far would cover another point
      if (!seen(n, 0) || y < -20 || y > height + 20) continue;
      const x = Math.min(Math.max(under ? sx(n.x) : b[0] + half + left, half + 3), width - half - 3); // near an edge it slides in instead of being cut
      ctx.strokeText(n.name, x, y);
      ctx.fillStyle = {next: c.next, later: c.tint, off: c.bad, taken: c.tint, rest: c.dim}[n.state];
      ctx.fillText(n.name, x, y);
    }
  }
  function draw() { if (!queued) { queued = true; requestAnimationFrame(frame); } }

  const all = (f, list) => list.reduce((m, n) => f(m, n), [Infinity, Infinity, -Infinity, -Infinity]);
  function fit(list, close = 0.6) {
    if (!list.length) return;
    const [x1, y1, x2, y2] = all((m, n) => { const r = size(n); return [Math.min(m[0], n.x - r), Math.min(m[1], n.y - r), Math.max(m[2], n.x + r), Math.max(m[3], n.y + r)]; }, list);
    glide((x1 + x2) / 2, (y1 + y2) / 2,
      Math.min(close, ((width || 800) - Math.min(140, width * 0.2)) / (x2 - x1 + 1), ((height || 600) - 110) / (y2 - y1 + 1)));
  }
  // A short glide to a new view. The end point is kept too, so a redraw halfway lands there instead of stopping short.
  function glide(x, y, z) {
    const a = {x: keep.x, y: keep.y, zoom: keep.zoom}, began = performance.now(), goal = {x, y, zoom: z};
    if (!width || !a.zoom || still.matches) { Object.assign(keep, goal, {goal: null}); return draw(); }
    keep.goal = goal;
    const step = now => {
      if (keep.goal !== goal || !canvas.isConnected) return;
      const t = Math.min(1, Math.max(0, now - began) / 260), e = 1 - (1 - t) ** 3;
      keep.zoom = a.zoom * (goal.zoom / a.zoom) ** e;
      // the middle moves in step with the zoom, so the target does not swing past the edge on the way
      const k = Math.abs(goal.zoom / a.zoom - 1) < 0.01 ? e : (1 / a.zoom - 1 / keep.zoom) / (1 / a.zoom - 1 / goal.zoom);
      keep.x = a.x + (goal.x - a.x) * k;
      keep.y = a.y + (goal.y - a.y) * k;
      if (t === 1) Object.assign(keep, goal, {goal: null});
      frame();
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  function zoom(by, x = width / 2, y = height / 2) {
    keep.goal = null;
    const to = Math.min(2, Math.max(0.012, keep.zoom * by));
    keep.x += (x - width / 2) * (1 / keep.zoom - 1 / to);
    keep.y += (y - height / 2) * (1 / keep.zoom - 1 / to);
    keep.zoom = to;
    tip.hidden = true;
    draw();
  }
  function describe(into, n) {
    const kind = [KIND[n.kind], options.words && options.words[n.state] || STATE[n.state]].concat(n.n ? [`number ${n.n}`] : [], n.target ? ["your target"] : []);
    into.replaceChildren(el("b", n.name), el("span", kind.join(", "), "roe-kind"), ...n.stats.map(s => el("p", s)));
    if (n.bridge) into.append(el("p", "Not on the plan's list. Only here to walk to the next part.", "dim"));
    for (const h of n.harder || []) into.append(el("span", `! ${h}`, "roe-tag warn"));
    if (n.free && n.kind !== "start") into.append(el("p", "The data marks this one as free.", "dim"));
    if (n.away && n.state !== "taken") into.append(el("p", `${many(n.away, "point")} from what you have, this one included.`, "dim"));
  }
  function pick(n, move) {
    picked = n;
    keep.picked = n && n.id;
    if (!n) info.replaceChildren(el("p", options.hint, "dim"));
    else {
      describe(info, n);
      if (options.actions) info.append(options.actions(n));
      if (move) return glide(n.x, n.y, Math.max(keep.goal ? keep.goal.zoom : keep.zoom, 0.3));
    }
    draw();
  }
  function at(event, close = 8) {
    const r = canvas.getBoundingClientRect(), x = event.clientX - r.left, y = event.clientY - r.top;
    let best = null, gap = Infinity;
    for (const n of nodes) {
      const d = Math.hypot(sx(n.x) - x, sy(n.y) - y);
      if (d < gap && d < Math.max(radius(n) + 3, close)) { best = n; gap = d; }
    }
    return {n: best, x, y};
  }

  function point(x, y) {
    const spot = at({clientX: x, clientY: y});
    keep.mouse = [x, y];
    if (spot.n !== hover) { hover = spot.n; canvas.classList.toggle("on-point", !!hover); if (hover) { describe(tip, hover); if (options.does) tip.append(el("p", options.does(hover), "roe-do")); } draw(); }
    tip.hidden = !hover;
    if (!hover) return;
    tip.style.left = Math.max(0, Math.min(spot.x + 16, width - tip.offsetWidth - 4)) + "px";
    tip.style.top = (spot.y + tip.offsetHeight + 24 > height ? Math.max(0, spot.y - tip.offsetHeight - 12) : spot.y + 18) + "px";
  }

  // ---- mouse, touch and keys
  const down = new Map();
  let moved = 0, from = null; // a click is one finger or the left button, that never went far. A drag out and back is no click either.
  const spread = () => { const [a, b] = [...down.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  canvas.onpointerdown = e => {
    canvas.setPointerCapture(e.pointerId);
    down.set(e.pointerId, {x: e.clientX, y: e.clientY});
    if (down.size === 1 && !e.button) { moved = 0; from = {x: e.clientX, y: e.clientY, slack: e.pointerType === "mouse" ? 4 : 10}; }
    else moved = Infinity;
  };
  canvas.onpointermove = e => {
    const last = down.get(e.pointerId);
    if (!last) return point(e.clientX, e.clientY);
    const before = down.size === 2 ? spread() : 0, dx = e.clientX - last.x, dy = e.clientY - last.y;
    down.set(e.pointerId, {x: e.clientX, y: e.clientY});
    if (from) moved = Math.max(moved, Math.hypot(e.clientX - from.x, e.clientY - from.y));
    if (before) { const r = canvas.getBoundingClientRect(), [a, b] = [...down.values()]; zoom(spread() / before, (a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top); }
    if (!from || moved > from.slack) { canvas.classList.add("moving"); tip.hidden = true; keep.goal = null; keep.x -= dx / down.size / keep.zoom; keep.y -= dy / down.size / keep.zoom; draw(); }
  };
  canvas.onpointerup = e => {
    const alone = down.size === 1;
    down.delete(e.pointerId);
    canvas.classList.remove("moving");
    if (!alone || !from || moved > from.slack) return;
    const {n} = at(e, e.pointerType === "mouse" ? 8 : 20), again = n && keep.last && keep.last.id === n.id && e.timeStamp - keep.last.time < 400;
    pick(n);
    keep.last = n && {id: n.id, time: e.timeStamp};
    if (n && options.act && !again) options.act(n); // the second half of a double click does not take it back
  };
  canvas.onpointercancel = e => { down.delete(e.pointerId); canvas.classList.remove("moving"); };
  canvas.onpointerleave = () => { keep.mouse = null; if (!down.size) { hover = null; tip.hidden = true; draw(); } };
  canvas.addEventListener("wheel", e => {
    e.preventDefault();
    const r = canvas.getBoundingClientRect();
    zoom(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0015)), e.clientX - r.left, e.clientY - r.top);
  }, {passive: false});
  canvas.onkeydown = e => {
    const step = {ArrowLeft: [-60, 0], ArrowRight: [60, 0], ArrowUp: [0, -60], ArrowDown: [0, 60]}[e.key];
    if (step) { keep.goal = null; keep.x += step[0] / keep.zoom; keep.y += step[1] / keep.zoom; draw(); }
    else if (e.key === "+" || e.key === "=") zoom(1.3);
    else if (e.key === "-") zoom(1 / 1.3);
    else if (e.key === "0") fit(mine.length > 1 ? mine : main);
    else if (options.act && picked && !e.repeat && (e.key === "Enter" || e.key === " ")) options.act(picked);
    else if (options.undo && (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") options.undo();
    else return;
    e.preventDefault();
  };

  const bar = el("div", null, "roe-bar"), next = main.filter(n => n.state === "next");
  if (next.length) bar.append(button("Next points", () => fit(next, 0.45), "fit-next"));
  if (mine.length > 1) bar.append(button("Your points", () => fit(mine), "fit-used"));
  if (side.length) bar.append(button("Ascendancy", () => fit(side), "fit-side"));
  bar.append(button("Whole tree", () => fit(main), "fit-all"), el("span", null, "roe-gap"), button("Zoom in", () => zoom(1.4), "zoom-in"), button("Zoom out", () => zoom(1 / 1.4), "zoom-out"));

  const legend = el("ul", null, "roe-legend"), samples = [];
  const sample = (text, n, warn) => { const li = el("li"), pic = el("canvas"); li.append(pic, text); legend.append(li); samples.push([pic, n, warn]); };
  for (const s of ["taken", "next", "later", "off", "rest"]) if (options.states.includes(s)) sample(options.words && options.words[s] || STATE[s], {state: s, kind: "small"});
  for (const k of ["notable", "keystone", "socket"]) if (nodes.some(n => n.kind === k)) sample(KIND[k], {state: "rest", kind: k});
  if (shown.length) sample("Harder monsters", null, true);

  new ResizeObserver(() => {
    const ratio = window.devicePixelRatio || 1;
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    if (!width) return; // still on a hidden tab
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    c = colours(box);
    for (const [pic, n, warn] of samples) {
      pic.width = pic.height = 22 * ratio;
      const p = pic.getContext("2d");
      p.scale(ratio, ratio);
      if (n) paint(p, c, n, 11, 11, n.state === "next" ? 5 : n.kind === "small" ? 6.5 : 8);
      else alarm(p, c, 11, 12, 9);
    }
    if (keep.goal && !queued) { Object.assign(keep, keep.goal); keep.goal = null; }
    if (!keep.zoom) fit(mine.length > 1 ? mine : main);
    frame();
    if (keep.mouse) point(...keep.mouse); // the page was redrawn under a resting mouse: keep its note open
  }).observe(canvas);

  const view = el("div", null, "roe-map");
  view.append(canvas, tip);
  if (options.said) { // over the map, so nothing moves under the mouse
    const said = el("p", options.said, "roe-said");
    view.append(said);
    setTimeout(() => said.remove(), 9000);
  }
  box.append(...(options.tools ? [options.tools] : []), bar, view, info, legend);
  pick(picked);
  return {box, state: id => byId.has(id) ? byId.get(id).state : "", go: id => byId.has(id) && pick(byId.get(id), true)};
}

// ---------------------------------------------------------------- the list beside it

// "Pick one:", "- this", "- that" becomes "Pick one: this. that"
const sentence = stats => stats.reduce((all, s) => all + (!all ? "" : /[:.]$/.test(all) ? " " : ". ") + s.replace(/^- /, ""), "");

function row(step, chart, extra = {}) {
  const li = el("li"), lead = el("span", null, "roe-lead"), go = button(step.name, () => chart.go(step.id), `${extra.key || "go"}-${step.id}`);
  go.className = "roe-go" + (["notable", "keystone", "socket"].includes(step.kind) ? " big" : "");
  go.title = "Show it on the map";
  if (extra.first) lead.append(extra.first);
  if (step.n) lead.append(el("span", step.n, "roe-num" + (chart.state(step.id) === "next" ? " next" : "")));
  if (lead.children.length) li.append(lead);
  li.append(go);
  if (extra.last) li.append(extra.last);
  const more = el("span", null, "roe-sub"), tags = [...(extra.tags || [])];
  more.append(sentence(step.stats));
  if (step.choose) tags.push([`Pick ${step.choose}`, "do"]);
  if (step.set) tags.push([`Weapon set ${step.set}`]);
  if (step.bridge) tags.push(["Not on the plan's list"]);
  for (const h of step.harder || []) tags.push([`! ${h}`, "warn"]);
  if (tags.length) { const t = el("span", null, "roe-tags"); t.append(...tags.map(([text, cls]) => el("span", text, "roe-tag " + (cls || "")))); more.append(t); }
  li.append(more);
  return li;
}

// Steps in order, under the notable they lead to.
function steps(list, chart, extra) {
  const out = [];
  let goal = null, ol;
  for (const s of list) {
    if (s.goal !== goal || !ol) {
      goal = s.goal;
      const cost = list.filter(x => x.goal === goal).reduce((sum, x) => sum + x.points, 0);
      ol = el("ol");
      const head = el("h4", goal ? `To ${goal} ` : "The rest ");
      head.append(el("span", many(cost, "point")));
      out.push(head, ol);
    }
    ol.append(row(s, chart, extra ? extra(s) : {}));
  }
  return out;
}
function fold(title, open, key, keep, ...inside) {
  const d = el("details"), s = el("summary", title);
  s.dataset.key = key;
  d.open = keep.open && key in keep.open ? keep.open[key] : open;
  d.ontoggle = () => { keep.open = {...keep.open, [key]: d.open}; };
  d.append(s, ...inside);
  return d;
}
const listing = rows => { const ul = el("ul"); ul.append(...rows); return ul; };

function start(node, name) {
  if (!document.getElementById("roe-look")) { const s = el("style", LOOK); s.id = "roe-look"; document.head.append(s); }
  if (!memory.has(node)) memory.set(node, {});
  const all = memory.get(node);
  return all[name] = all[name] || {};
}
const places = new WeakMap();
// Put the new page in without losing the place: same focus, same caret, same scroll.
function swap(node, list, keep, ...parts) {
  const here = document.activeElement, active = node.contains(here) && here.dataset.key, caret = active && [here.selectionStart, here.selectionEnd], old = node.querySelector(".roe-list");
  if (old) places.get(old).scroll = old.scrollTop; // of the tree it belongs to, which may be another one
  places.set(list, keep);
  node.replaceChildren(...parts);
  list.scrollTop = keep.scroll || 0;
  if (active) { const again = [...node.querySelectorAll("[data-key]")].find(x => x.dataset.key === active); if (again) { again.focus({preventScroll: true}); if (caret[0] != null) again.setSelectionRange(...caret); } }
}

function drawPassive(node, view) {
  const keep = start(node, "passive"), p = view.points, list = el("div", null, "roe-list"), grid = el("div", null, "roe-tree");
  const chart = drawMap(view.map, keep, {
    label: "Passive tree", sign: STAR.sign, states: view.off_plan.length ? ORDER : ORDER.filter(s => s !== "off"),
    hint: "Hover over a point to read it. Click it, or pick one in the list, to keep it here. Drag to move, scroll to zoom. What you have taken comes from your Path of Building save, so a click changes nothing.",
  });
  const summary = el("div", null, "roe-tree roe-sum"), said = el("div"), top = el("p");
  summary.style.display = "block";
  said.append(top, meter(p.used, p.used + p.left));
  summary.append(said);
  top.append(`${many(p.used, "point")} taken, ${p.on_plan} of them on the plan. `, p.left ? `${many(p.left, "point")} still to take.` : "Nothing left to take in this plan.");
  if (p.sets["1"] || p.sets["2"]) top.append(` Weapon set 1 uses ${p.sets["1"]} and weapon set 2 uses ${p.sets["2"]}.`);
  list.append(...view.notes.map(n => el("p", n, "roe-note")));
  for (const s of view.short) {
    const box = el("div", null, "roe-note roe-short");
    box.append(el("b", `${s.missing} ${s.stat} short`), el("p", `You have ${s.have} and your gear and gems need ${s.need}. ${many(s.nodes, "attribute point")} set to ${s.stat} ${s.nodes === 1 ? "fixes" : "fix"} it.`));
    for (const t of s.take) box.append(button(`Show the closest one${t.on_plan ? " on the plan" : ""}, ${many(t.points, "point")} away`, () => chart.go(t.id), `short-${s.stat}-${t.id}`));
    if (s.change.length) {
      box.append(el("p", `Or change ${s.change.length === 1 ? "one" : s.change.length} you already have. You can spare the ${[...new Set(s.change.map(x => x.from))].join(" and ")}.`),
        ...s.change.map(x => button(`Show that ${x.from} point`, () => chart.go(x.id), `swap-${s.stat}-${x.id}`)));
    }
    list.append(box);
  }
  if (view.steps.length) {
    list.append(el("h3", "Next points, in order"), el("p", view.order_note, "dim small"), ...steps(view.steps, chart));
    if (view.steps.some(s => s.kind === "attribute" && !s.choose)) list.append(el("p", "The plan does not say which attribute to pick on attribute points. Take the one your gear and gems need.", "dim small"));
  }
  if (view.ascendancy_steps.length) list.append(el("h3", `${view.ascendancy || "Ascendancy"} points`), el("p", `${p.ascendancy} of ${p.planned_ascendancy} planned points taken. These come from trials, not from levels.`, "dim small"), ...steps(view.ascendancy_steps, chart));
  if (view.off_plan.length) list.append(fold(`Off plan: ${many(view.off_plan.length, "point")}`, view.off_plan.length < 13, "off", keep,
    el("p", "In an order you can refund them.", "dim small"),
    listing(view.off_plan.map(s => row(s, chart, {key: "off", tags: s.loose ? [] : [["Other points hang on this one"]]})))));
  if (view.apart.length) list.append(fold(`Not joined to the plan: ${view.apart.length}`, true, "apart", keep,
    listing(view.apart.map(s => row(s, chart, {key: "apart", tags: [[s.points ? `${many(s.points, "point")} away` : "No path to it"]]})))));
  grid.append(chart.box, list);
  swap(node, list, keep, summary, grid);
}

// What a click does, and a way back. The same bar for the atlas trees and the masters.
const MODES = [["take", "Mark taken"], ["plan", "Plan"], ["look", "Just look"]];
function modeBar(keep, redraw, undo) {
  const bar = el("div", null, "roe-bar"), set = el("div", null, "roe-modes"), last = (keep.undo || []).at(-1), back = button("Undo", undo, "undo");
  set.setAttribute("role", "group");
  set.setAttribute("aria-label", "What a click does");
  set.append(el("span", "A click:"));
  for (const [mode, text] of MODES) {
    const b = button(text, () => { keep.mode = mode; redraw(); }, `mode-${mode}`);
    b.setAttribute("aria-pressed", mode === keep.mode);
    set.append(b);
  }
  back.setAttribute("aria-disabled", !last); // not really disabled, or it would lose the focus with the last undo
  back.title = last ? last.what : "Nothing to undo yet";
  bar.append(set, el("span", null, "roe-gap"), back);
  return bar;
}
function remember(keep, step) { keep.undo = [...(keep.undo || []), step].slice(-50); }
function stepBack(keep, onChange) {
  const step = (keep.undo || []).at(-1);
  if (!step) return;
  keep.undo = keep.undo.slice(0, -1);
  onChange(step.body, () => remember(keep, step)); // still there if it could not be sent
}

// Every change is sent on its own, never as a whole list, so a page that is behind cannot wipe what was ticked elsewhere.
function drawAtlas(node, view, onChange) {
  const shared = start(node, "atlas"), tree = view.trees.find(t => t.id === shared.tree) || view.trees[0], keep = start(node, "atlas-" + tree.id);
  const taken = new Set(view.taken), targets = new Set(view.targets), list = el("div", null, "roe-list"), grid = el("div", null, "roe-tree"), look = theme(tree.name);
  grid.style.setProperty("--tint", look.tint); // before the map, which reads its colours from here
  shared.mode = shared.mode || "take";
  if (view.did && Object.values(view.did).some(x => x.length)) {
    const {take, drop, aim, unaim} = view.did;
    remember(shared, {what: view.said, body: {change: {take: drop, drop: take, aim: unaim, unaim: aim, exact: true}}});
  }
  const said = view.said;
  view.did = view.said = null; // told once, this view may be drawn again
  const change = (kind, ...ids) => onChange({change: {[kind]: ids}}), again = () => drawAtlas(node, view, onChange), undo = () => stepBack(shared, onChange);
  const flip = n => { keep.picked = n.id; change(taken.has(n.id) ? "drop" : "take", n.id); }, turn = n => change(targets.has(n.id) ? "unaim" : "aim", n.id);
  const does = n => {
    if (n.kind === "start" || shared.mode === "look") return "";
    if (shared.mode === "plan") return targets.has(n.id) ? "Click: not a target any more." : "Click: make it a target.";
    if (taken.has(n.id)) return n.holds.length ? `${many(n.holds.length, "point")} you ticked ${n.holds.length === 1 ? "hangs" : "hang"} on this one, so a click leaves it ticked.` : "Click: untick it.";
    return n.on_way.length ? `Click: take it and ${many(n.on_way.length, "point")} on the way.` : "Click: take it.";
  };
  const tick = n => {
    const box = el("input");
    box.type = "checkbox";
    box.checked = taken.has(n.id);
    box.dataset.key = `tick-${n.id}`;
    box.setAttribute("aria-label", `I have ${n.name}`);
    box.onchange = () => flip(n);
    return box;
  };
  const aim = (n, key = "aim") => {
    const b = button(targets.has(n.id) ? "Target" : "Set target", () => turn(n), `${key}-${n.id}`);
    b.setAttribute("aria-pressed", targets.has(n.id));
    b.setAttribute("aria-label", `Target ${n.name}`);
    return b;
  };
  const chart = drawMap(tree.map, keep, {
    scale: 1.7, label: `${tree.name} tree`, sign: look.sign, states: ["taken", "next", "later", "rest"], words: {next: "On the way to the next target", rest: "Not on the path"},
    hint: "Click a point to tick it as taken, and click it again to untick it. Switch to Plan to set targets, or to Just look to only read. Drag to move, scroll to zoom.",
    tools: modeBar(shared, again, undo), said, does, undo,
    act: n => { if (n.kind !== "start" && shared.mode !== "look") shared.mode === "plan" ? turn(n) : flip(n); },
    lit: (n, over) => !n || shared.mode === "plan" ? null : !taken.has(n.id) ? [n.on_way, "next"] : over ? [n.holds, "bad"] : null,
    actions: n => {
      const bar = el("div", null, "roe-bar"), way = n.on_way.length, held = n.holds.length, key = `info-tick-${n.id}`;
      if (n.kind === "start") return bar;
      if (!taken.has(n.id)) bar.append(button(way ? `Take it and ${many(way, "point")} on the way` : "Take it", () => change("take", n.id), key));
      else if (held) bar.append(el("p", `${many(held, "point")} you ticked ${held === 1 ? "hangs" : "hang"} on this one.`), button(`Untick all ${held + 1}`, () => change("drop", n.id, ...n.holds), key));
      else bar.append(button("Untick it", () => change("drop", n.id), key));
      if (taken.has(n.id) && way) bar.append(button(`Join it to the start, ${many(n.away, "point")}`, () => change("take", n.id), `info-join-${n.id}`));
      bar.append(aim(n, "info"));
      return bar;
    },
  });
  const top = el("div", null, "roe-follow");
  top.style.setProperty("--tint", look.tint);
  const follow = () => { // the note about changed targets goes in the list, so the map does not move when a target is set. Which guide or plan this tree follows, in the player's own words
    const p = tree.plan, line = el("p", p ? "Following: " : "Following: nothing named yet", p ? "" : "dim"), out = [line];
    if (p) {
      const name = el(p.link ? "a" : "b", p.name);
      if (p.link) { name.href = p.link; name.target = "_blank"; name.rel = "noopener noreferrer"; }
      line.append(name);
      if (p.note) out.push(el("p", p.note, "dim small"));
      if (p.changed) list.prepend(el("p", "Your targets changed since you named this plan. Save it again if it still fits.", "roe-note"));
    }
    const form = el("form", null, "roe-pick");
    const field = (key, label, size) => {
      const wrap = el("label", label, "small"), input = el("input");
      input.maxLength = size;
      input.value = keep.typed && key in keep.typed ? keep.typed[key] : p ? p[key] : "";
      input.oninput = () => { keep.typed = {...keep.typed, [key]: input.value}; }; // a redraw does not eat a half typed name
      input.dataset.key = `follow-${key}`;
      wrap.append(input);
      form.append(wrap);
      return input;
    };
    const name = field("name", "Name", 80), link = field("link", "Link to the guide, if there is one", 300), note = field("note", "Note", 300);
    const send = plan => { keep.typed = null; keep.open = {...keep.open, follow: false}; onChange({plan: {tree: tree.id, ...plan}}); };
    const save = button("Save", null, "follow-save");
    save.type = "submit";
    name.required = true;
    link.type = "url";
    link.pattern = "https?://.+";
    link.title = "Starts with http:// or https://";
    form.append(save);
    if (p) form.append(" ", button("Remove", () => send({name: ""}), "follow-remove"));
    form.onsubmit = e => { e.preventDefault(); send({name: name.value, link: link.value, note: note.value}); };
    top.append(...out); // above the map, so it shows without scrolling
    return fold(p ? "Change what you follow" : "Name what you follow", false, "follow", keep, form);
  };
  const bar = el("div", null, "roe-trees");
  for (const t of view.trees) {
    const aims = t.map.nodes.filter(n => n.target && n.state !== "taken").length, its = theme(t.name);
    const b = button("", () => { shared.tree = t.id; drawAtlas(node, view, onChange); }, `tree-${t.id}`);
    b.style.setProperty("--tint", its.tint);
    b.setAttribute("aria-label", `${t.name}, ${t.taken} of ${t.total} taken${aims ? `, ${many(aims, "target")} left` : ""}`);
    b.append(signIcon(its.sign), el("b", t.name), el("span", `${t.taken}/${t.total}${aims ? `, ${many(aims, "target")}` : ""}`), meter(t.taken, t.total));
    b.setAttribute("aria-pressed", t === tree);
    bar.append(b);
  }
  list.append(...tree.notes.map(n => el("p", n, "roe-note")), el("h3", "Your path"));
  if (tree.steps.length) list.append(
    el("p", `${many(tree.cost, "point")} to every target. ${tree.exact ? "No path is cheaper." : "With this many targets the path is a good one, but maybe not the cheapest."} Mark each point once you have it in game. A tick also takes the points on the way.`, "dim small"),
    ...steps(tree.steps, chart, s => ({first: tick(s), tags: [...(s.target ? [["Your target", "do"]] : []), ...(s.points ? [] : [["Free"]])]})));
  else list.append(el("p", "Pick a target below, or press Plan above the map and click one, and the cheapest way there shows up here.", "dim"));
  list.append(el("p", view.unlocks, "dim small"), follow());

  const points = tree.map.nodes.filter(n => n.kind !== "start"), have = points.filter(n => taken.has(n.id));
  const search = el("input"), found = el("ul"), box = el("div", null, "roe-pick");
  search.type = "search";
  search.placeholder = "Search by name or effect";
  search.setAttribute("aria-label", "Search points");
  search.dataset.key = "search";
  search.value = keep.search || "";
  const fill = () => {
    const words = (keep.search = search.value).toLowerCase().split(/\s+/).filter(Boolean);
    found.replaceChildren(...points.filter(n => words.length ? words.every(w => `${n.name} ${n.stats.join(" ")}`.toLowerCase().includes(w)) : n.kind !== "small")
      .sort((a, b) => a.name.localeCompare(b.name)).map(n => row({...n, n: 0}, chart, {key: "find", first: tick(n), last: aim(n)})));
    if (!found.children.length) found.append(el("li", "Nothing matches.", "dim"));
  };
  search.oninput = fill;
  fill();
  box.append(search, found);
  list.append(fold("Pick targets", true, "find", keep, el("p", "The tick box means you have it. The marks come from the wording, so read the text too.", "dim small"), box));
  if (have.length) list.append(fold(`Taken: ${have.length}`, false, "have", keep, listing(have.map(n => row({...n, n: 0}, chart, {key: "have", first: tick(n)})))));
  grid.append(chart.box, list);
  swap(node, list, keep, bar, top, grid);
}

// The atlas masters: a button for each, and one planned and one taken passive in each row.
function drawMasters(node, view, onChange) {
  const keep = start(node, "masters"), who = view.masters.find(m => m.name === (keep.who || view.active)) || view.masters[0], on = who.name === view.active;
  const box = el("div", null, "roe-masters roe-list"), bar = el("div", null, "roe-bar"), using = el("div", null, "roe-bar");
  box.style.maxHeight = "none";
  keep.mode = keep.mode || "take";
  // One mark goes on or off. Putting one on takes the other one in its row off, so undo puts that one back.
  const press = (row, p, mark) => {
    const on = !p[mark], old = on && row.find(x => x[mark]), body = {master: who.name, passive: p.name, mark, on};
    const step = {what: `${p.name}: ${mark} ${on ? "on" : "off"}`, body: old ? {...body, passive: old.name} : {...body, on: !on}};
    keep.who = who.name;
    remember(keep, step);
    onChange(body, () => { keep.undo = keep.undo.filter(x => x !== step); });
  };
  const undo = () => { const step = (keep.undo || []).at(-1); if (step) keep.who = step.body.master; stepBack(keep, onChange); };
  for (const m of view.masters) {
    const b = button(m.name + (m.name === view.active ? " (active)" : ""), () => { keep.who = m.name; drawMasters(node, view, onChange); }, `master-${m.name}`);
    b.setAttribute("aria-pressed", m === who);
    bar.append(b);
  }
  const use = button(on ? "Active in game" : `Make ${who.name} active`, () => { keep.who = who.name; onChange({active: on ? "" : who.name}); }, "active");
  use.setAttribute("aria-pressed", on);
  using.append(use);
  box.append(bar, el("p", who.about), using, modeBar(keep, () => drawMasters(node, view, onChange), undo));
  if (view.said) box.append(el("p", view.said, "roe-note"));
  view.said = null;
  who.rows.forEach((row, i) => {
    const set = el("fieldset", null, "roe-row");
    set.append(el("legend", `Row ${i + 1}`));
    for (const p of row) {
      const card = el("div", null, "roe-card" + (p.planned ? " planned" : "") + (p.taken ? " taken" : "")), tags = el("div"), marks = el("div", null, "roe-bar");
      tags.append(...p.harder.map(h => el("span", `! ${h}`, "roe-tag warn")));
      for (const [mark, word] of [["planned", "Plan"], ["taken", "Taken"]]) {
        const b = button(word, () => press(row, p, mark), `${mark}-${p.name}`);
        b.setAttribute("aria-pressed", p[mark]);
        b.setAttribute("aria-label", `${word}: ${p.name}`);
        marks.append(b);
      }
      if (keep.mode !== "look") { // the whole card can be clicked. The buttons do the same for the keyboard
        card.classList.add("press");
        card.onclick = e => { if (e.detail < 2 && !e.target.closest("button") && !String(getSelection())) press(row, p, keep.mode === "plan" ? "planned" : "taken"); };
      }
      card.append(el("b", p.name), el("p", p.effect), tags, marks);
      set.append(card);
    }
    box.append(set);
  });
  const from = el("p", "Names come from ", "dim small"), link = el("a", view.source.name);
  link.href = view.source.link; link.target = "_blank"; link.rel = "noopener noreferrer";
  from.append(link, `, read ${view.source.read}. They are not checked against the game, so trust the game if it says something else.`);
  from.style.marginTop = "14px";
  box.append(from);
  swap(node, box, keep, box);
}

window.RoeTrees = {drawPassive, drawAtlas, drawMasters};
})();
