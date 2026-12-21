// Draws the passive and atlas trees from what trees.py returns. No libraries. Text only ever goes in through textContent.
(() => {
"use strict";

const LOOK = `
.roe-tree { display:grid; grid-template-columns:minmax(0,1fr) 360px; gap:16px; } .roe-tree > * { min-width:0; }
.roe-map { position:relative; } .roe-map canvas { display:block; width:100%; height:min(72vh,640px); border:1px solid var(--line); border-radius:8px;
  background:var(--bg); touch-action:none; cursor:grab; } .roe-map canvas.on-point { cursor:pointer; } .roe-map canvas.moving { cursor:grabbing; }
.roe-bar { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px; } .roe-bar button, .roe-info button, .roe-pick button { padding:4px 10px; font-size:14px; }
.roe-bar button[aria-pressed=true], .roe-pick button[aria-pressed=true] { color:var(--accent); border-color:var(--accent); }
.roe-tip { position:absolute; z-index:2; max-width:300px; pointer-events:none; background:var(--panel); border:1px solid var(--accent); border-radius:6px;
  padding:8px 10px; font-size:14px; line-height:1.4; } .roe-tip p, .roe-info p { margin:2px 0 0; } .roe-tip b { color:var(--accent); }
.roe-legend { display:flex; flex-wrap:wrap; gap:4px 16px; margin:8px 0 0; padding:0; list-style:none; font-size:14px; color:var(--dim); }
.roe-legend li { display:flex; align-items:center; gap:6px; margin:0; } .roe-legend canvas { width:22px; height:22px; }
.roe-info { border:1px solid var(--line); border-radius:8px; padding:10px 12px; margin-top:10px; font-size:15px; min-height:74px; }
.roe-info .roe-bar { margin:8px 0 0; }
.roe-list { max-height:calc(min(72vh,640px) + 150px); overflow-y:auto; padding-right:8px; overscroll-behavior:contain; }
.roe-list h3 { font:600 17px/1.3 Georgia,serif; margin:18px 0 6px; } .roe-list h3:first-child { margin-top:0; } .roe-list h4 { font-size:14px; font-weight:600; color:var(--accent); margin:14px 0 4px; }
.roe-list ol, .roe-list ul { list-style:none; margin:0; padding:0; } .roe-list li { margin:0; padding:5px 0; border-bottom:1px solid var(--line); font-size:14px; line-height:1.4; }
.roe-row { display:flex; gap:8px; align-items:baseline; width:100%; } .roe-num { min-width:26px; color:var(--accent); font-variant-numeric:tabular-nums; }
.roe-go { flex:1; min-width:0; text-align:left; background:none; border:0; padding:2px 0; font-size:15px; } .roe-go:hover { text-decoration:underline; }
.roe-go.big { font-weight:600; color:var(--accent); } .roe-sub { display:block; color:var(--dim); margin-left:34px; } .roe-warn { color:var(--bad); } .roe-row input[type=checkbox] { width:18px; height:18px; flex:none; align-self:center; }
.roe-tag { display:inline-block; border:1px solid currentColor; border-radius:4px; padding:0 6px; font-size:13px; margin:2px 6px 0 0; color:var(--dim); } .roe-tag.warn { color:var(--bad); } .roe-tag.do { color:var(--accent); }
.roe-note { border-left:3px solid var(--mid); padding:2px 0 2px 10px; margin:0 0 10px; font-size:14px; }
.roe-follow { margin:0 0 4px; font-size:15px; } .roe-follow a, .roe-follow b { color:var(--accent); font-weight:600; }
.roe-list details { margin-top:14px; } .roe-list summary { cursor:pointer; font:600 17px/1.3 Georgia,serif; } .roe-pick input { width:100%; margin:8px 0 4px; }
@media (max-width:900px) { .roe-tree { grid-template-columns:minmax(0,1fr); } .roe-list { max-height:none; } .roe-map canvas { height:60vh; } }`;

const SIZE = {small: 20, attribute: 20, notable: 34, socket: 32, keystone: 46, start: 42};
const KIND = {small: "Small point", attribute: "Attribute point", notable: "Notable", socket: "Jewel socket", keystone: "Keystone", start: "Start"};
const STATE = {taken: "Taken", next: "Next", later: "Later", off: "Off plan", rest: "Not planned"};
const ORDER = ["rest", "later", "off", "taken", "next"]; // what is drawn last lies on top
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

function colours(node) {
  const css = getComputedStyle(node), get = (name, other) => css.getPropertyValue(name).trim() || other;
  return {bg: get("--bg", "#14110f"), text: get("--text", "#ece3d6"), dim: get("--dim", "#ab9c8a"), gold: get("--accent", "#e0a94a"),
          good: get("--good", "#6fbf8b"), bad: get("--bad", "#e2694f")};
}

// ---------------------------------------------------------------- shapes

function outline(path, kind, x, y, r) {
  if (kind === "keystone") { path.moveTo(x, y - r); path.lineTo(x + r, y); path.lineTo(x, y + r); path.lineTo(x - r, y); path.closePath(); }
  else if (kind === "socket") path.rect(x - r * 0.85, y - r * 0.85, r * 1.7, r * 1.7);
  else { path.moveTo(x + r, y); path.arc(x, y, r, 0, Math.PI * 2); }
}
// One point in screen pixels. Every state has its own drawing, so it reads without colour too.
function paint(ctx, c, n, x, y, r) {
  const fill = {taken: c.good, next: c.gold, off: c.bg, later: c.bg, rest: c.bg}[n.state];
  const line = {taken: c.good, next: c.gold, off: c.bad, later: c.gold, rest: c.dim}[n.state];
  ctx.beginPath();
  outline(ctx, n.kind, x, y, r);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = line;
  ctx.lineWidth = Math.max(1.5, r * 0.16);
  ctx.setLineDash(n.state === "later" && r > 5 ? [r * 0.45, r * 0.3] : []);
  ctx.stroke();
  ctx.setLineDash([]);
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
  if (n.kind === "notable" && n.state !== "next" && r > 7) { // notables have an inner ring
    ctx.beginPath();
    ctx.arc(x, y, r * 0.62, 0, Math.PI * 2);
    ctx.strokeStyle = n.state === "taken" ? c.bg : line;
    ctx.lineWidth = Math.max(1, r * 0.08);
    ctx.stroke();
  }
  if (n.n && r > 7 && (n.state === "next" || n.state === "later")) {
    ctx.fillStyle = n.state === "next" ? "var(--on-accent)" : c.gold;
    ctx.font = `700 ${Math.min(15, Math.max(9, r * 0.95))}px "Segoe UI", system-ui, sans-serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(n.n, x, y + 0.5);
  }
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
  canvas.setAttribute("aria-label", `${options.label}. Arrow keys move, plus and minus zoom, 0 shows your points. Everything is also in the list.`);
  info.setAttribute("aria-live", "polite");
  tip.hidden = true;

  // Links and plain points are built once and reused for every frame. That keeps the full tree smooth.
  const lines = {rest: new Path2D(), plan: new Path2D(), taken: new Path2D()}, dots = new Path2D();
  const size = n => SIZE[n.kind] * (options.scale || 1); // atlas points lie further apart, so they are drawn bigger
  const has = n => n.state === "taken" || n.state === "off" || n.kind === "start" && n.state !== "rest";
  for (const [i, j, cx, cy, r] of links) {
    const a = nodes[i], b = nodes[j], path = lines[has(a) && has(b) ? "taken" : a.state !== "rest" && b.state !== "rest" ? "plan" : "rest"];
    path.moveTo(a.x, a.y);
    if (r) {
      const from = Math.atan2(a.y - cy, a.x - cx), to = Math.atan2(b.y - cy, b.x - cx);
      path.arc(cx, cy, r, from, to, (to - from + Math.PI * 4) % (Math.PI * 2) > Math.PI);
    } else path.lineTo(b.x, b.y);
  }
  for (const n of nodes) if (n.state === "rest") outline(dots, n.kind, n.x, n.y, size(n));
  const special = used(nodes).sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state));
  const big = nodes.filter(n => ["notable", "keystone", "start"].includes(n.kind)), shown = nodes.filter(n => n.harder && n.harder.length);

  const sx = x => (x - keep.x) * keep.zoom + width / 2, sy = y => (y - keep.y) * keep.zoom + height / 2;
  const radius = n => Math.max(size(n) * keep.zoom, n.state === "rest" ? 0 : n.kind === "small" || n.kind === "attribute" ? 2.5 : 4);
  const seen = (n, pad = 40) => { const x = sx(n.x), y = sy(n.y); return x > -pad && y > -pad && x < width + pad && y < height + pad; };

  function frame() {
    queued = false;
    if (!width) return;
    const ratio = canvas.width / width, z = keep.zoom;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);
    ctx.setTransform(ratio * z, 0, 0, ratio * z, ratio * (width / 2 - keep.x * z), ratio * (height / 2 - keep.y * z));
    const stroke = (path, colour, pixels, alpha, dash) => {
      ctx.globalAlpha = alpha; ctx.strokeStyle = colour; ctx.lineWidth = pixels / z; ctx.setLineDash(dash ? dash.map(d => d / z) : []); ctx.stroke(path);
    };
    stroke(lines.rest, c.dim, 1, 0.3);
    ctx.globalAlpha = 1; ctx.fillStyle = c.bg; ctx.fill(dots);
    stroke(dots, c.dim, Math.max(0.8, z * 5), 0.6);
    stroke(lines.plan, c.gold, Math.max(1.5, z * 9), 0.9, [6, 4]);
    stroke(lines.taken, c.good, Math.max(2, z * 13), 1);
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    for (const n of special) if (seen(n)) paint(ctx, c, n, sx(n.x), sy(n.y), radius(n));
    for (const n of shown) if (seen(n) && radius(n) > 5) mark(n);
    for (const n of nodes) if (n.target && seen(n)) ring(n, c.text, 9, [3, 3]);
    if (picked) ring(picked, c.text, 7);
    if (hover && hover !== picked) ring(hover, c.text, 6);
    names(z);
  }
  function ring(n, colour, gap, dash) {
    ctx.beginPath();
    ctx.arc(sx(n.x), sy(n.y), radius(n) + gap, 0, Math.PI * 2);
    ctx.strokeStyle = colour; ctx.lineWidth = 2; ctx.setLineDash(dash || []); ctx.stroke(); ctx.setLineDash([]);
  }
  function mark(n) { // a small triangle with an exclamation mark for "harder monsters"
    const r = radius(n), x = sx(n.x) + r + 6, y = sy(n.y) - r - 2, s = 8;
    ctx.beginPath(); ctx.moveTo(x, y - s); ctx.lineTo(x + s, y + s * 0.8); ctx.lineTo(x - s, y + s * 0.8); ctx.closePath();
    ctx.fillStyle = c.bg; ctx.fill(); ctx.strokeStyle = c.bad; ctx.lineWidth = 1.5; ctx.stroke();
    ctx.fillStyle = c.bad; ctx.font = "700 10px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText("!", x, y + 1);
  }
  function names(z) { // planned names first, then the others while there is room
    const spots = [], rank = {next: 0, later: 1, off: 2, taken: 3, rest: 4};
    ctx.font = '600 13px "Segoe UI", system-ui, sans-serif';
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (const n of big.filter(n => seen(n, 0) && (n.state === "next" || z > (n.state === "rest" ? 0.17 : 0.075))).sort((a, b) => rank[a.state] - rank[b.state])) {
      const w = ctx.measureText(n.name).width / 2 + 4, x = sx(n.x), y = sy(n.y) + radius(n) + 6;
      if (spots.some(s => Math.abs(s.x - x) < s.w + w && Math.abs(s.y - y) < 17)) continue;
      spots.push({x, y, w});
      ctx.strokeStyle = c.bg; ctx.lineWidth = 4; ctx.lineJoin = "round"; ctx.strokeText(n.name, x, y);
      ctx.fillStyle = {next: c.gold, later: c.gold, off: c.bad, taken: c.good, rest: c.dim}[n.state];
      ctx.fillText(n.name, x, y);
    }
  }
  function draw() { if (!queued) { queued = true; requestAnimationFrame(frame); } }

  const all = (f, list) => list.reduce((m, n) => f(m, n), [Infinity, Infinity, -Infinity, -Infinity]);
  function fit(list, close = 0.9) {
    if (!list.length) return;
    const [x1, y1, x2, y2] = all((m, n) => [Math.min(m[0], n.x), Math.min(m[1], n.y), Math.max(m[2], n.x), Math.max(m[3], n.y)], list);
    keep.x = (x1 + x2) / 2;
    keep.y = (y1 + y2) / 2;
    keep.zoom = Math.min(close, ((width || 800) - Math.min(160, width * 0.2)) / (x2 - x1 + 1), ((height || 600) - 90) / (y2 - y1 + 1));
    draw();
  }
  function zoom(by, x = width / 2, y = height / 2) {
    const to = Math.min(2, Math.max(0.012, keep.zoom * by));
    keep.x += (x - width / 2) * (1 / keep.zoom - 1 / to);
    keep.y += (y - height / 2) * (1 / keep.zoom - 1 / to);
    keep.zoom = to;
    tip.hidden = true;
    draw();
  }
  function describe(into, n) {
    const head = el("b", n.name), kind = [KIND[n.kind], options.words && options.words[n.state] || STATE[n.state]].concat(n.n ? [`number ${n.n}`] : [], n.target ? ["your target"] : []);
    into.replaceChildren(head, el("span", `  ${kind.join(", ")}`, "dim"), ...n.stats.map(s => el("p", s)));
    if (n.bridge) into.append(el("p", "Not on the plan's list. Only here to walk to the next part.", "dim"));
    for (const h of n.harder || []) into.append(el("span", `! ${h}`, "roe-tag warn"));
    if (n.free && n.kind !== "start") into.append(el("p", "The data marks this one as free.", "dim"));
  }
  function pick(n, move) {
    picked = n;
    keep.picked = n && n.id;
    if (!n) info.replaceChildren(el("p", options.hint, "dim"));
    else {
      describe(info, n);
      if (options.actions) info.append(options.actions(n));
      if (move) { keep.x = n.x; keep.y = n.y; keep.zoom = Math.max(keep.zoom, 0.3); }
    }
    draw();
  }
  function at(event) {
    const r = canvas.getBoundingClientRect(), x = event.clientX - r.left, y = event.clientY - r.top;
    let best = null, gap = Infinity;
    for (const n of nodes) {
      const d = Math.hypot(sx(n.x) - x, sy(n.y) - y);
      if (d < gap && d < Math.max(radius(n) + 3, 8)) { best = n; gap = d; }
    }
    return {n: best, x, y};
  }

  // ---- mouse, touch and keys
  const down = new Map();
  let moved = 0;
  const spread = () => { const [a, b] = [...down.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  canvas.onpointerdown = e => { canvas.setPointerCapture(e.pointerId); down.set(e.pointerId, {x: e.clientX, y: e.clientY}); if (down.size === 1) moved = 0; };
  canvas.onpointermove = e => {
    const last = down.get(e.pointerId);
    if (!last) {
      const spot = at(e);
      if (spot.n !== hover) { hover = spot.n; canvas.classList.toggle("on-point", !!hover); if (hover) describe(tip, hover); draw(); }
      tip.hidden = !hover;
      if (hover) {
        tip.style.left = Math.max(0, Math.min(spot.x + 16, width - tip.offsetWidth - 4)) + "px";
        tip.style.top = (spot.y + tip.offsetHeight + 24 > height ? Math.max(0, spot.y - tip.offsetHeight - 12) : spot.y + 18) + "px";
      }
      return;
    }
    const before = down.size === 2 ? spread() : 0, dx = e.clientX - last.x, dy = e.clientY - last.y;
    down.set(e.pointerId, {x: e.clientX, y: e.clientY});
    moved += Math.abs(dx) + Math.abs(dy);
    if (before) { const r = canvas.getBoundingClientRect(), [a, b] = [...down.values()]; zoom(spread() / before, (a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top); }
    if (moved > 4) { canvas.classList.add("moving"); tip.hidden = true; keep.x -= dx / down.size / keep.zoom; keep.y -= dy / down.size / keep.zoom; draw(); }
  };
  canvas.onpointerup = e => {
    const alone = down.size === 1;
    down.delete(e.pointerId);
    canvas.classList.remove("moving");
    if (alone && moved <= 4) pick(at(e).n);
  };
  canvas.onpointercancel = e => { down.delete(e.pointerId); canvas.classList.remove("moving"); };
  canvas.onpointerleave = () => { if (!down.size) { hover = null; tip.hidden = true; draw(); } };
  canvas.addEventListener("wheel", e => {
    e.preventDefault();
    const r = canvas.getBoundingClientRect();
    zoom(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0015)), e.clientX - r.left, e.clientY - r.top);
  }, {passive: false});
  canvas.onkeydown = e => {
    const step = {ArrowLeft: [-60, 0], ArrowRight: [60, 0], ArrowUp: [0, -60], ArrowDown: [0, 60]}[e.key];
    if (step) { keep.x += step[0] / keep.zoom; keep.y += step[1] / keep.zoom; draw(); }
    else if (e.key === "+" || e.key === "=") zoom(1.3);
    else if (e.key === "-") zoom(1 / 1.3);
    else if (e.key === "0") fit(used(main).length > 1 ? used(main) : main);
    else return;
    e.preventDefault();
  };

  const bar = el("div", null, "roe-bar"), next = main.filter(n => n.state === "next");
  if (next.length) bar.append(button("Next points", () => fit(next, 0.45), "fit-next"));
  if (used(main).length > 1) bar.append(button("Your points", () => fit(used(main)), "fit-used"));
  if (side.length) bar.append(button("Ascendancy", () => fit(side), "fit-side"));
  bar.append(button("Whole tree", () => fit(main), "fit-all"), button("Zoom in", () => zoom(1.4), "zoom-in"), button("Zoom out", () => zoom(1 / 1.4), "zoom-out"));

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
      else { p.fillStyle = p.strokeStyle = c.bad; p.lineWidth = 1.5; p.beginPath(); p.moveTo(11, 3); p.lineTo(19, 18); p.lineTo(3, 18); p.closePath(); p.stroke(); p.font = "700 11px system-ui"; p.textAlign = "center"; p.fillText("!", 11, 16); }
    }
    if (!keep.zoom) { if (used(main).length > 1) fit(used(main)); else fit(main); }
    frame();
  }).observe(canvas);

  const view = el("div", null, "roe-map");
  view.append(canvas, tip);
  box.append(bar, view, legend, info);
  pick(picked);
  return {box, go: id => byId.has(id) && pick(byId.get(id), true)};
}

// ---------------------------------------------------------------- the list beside it

function row(step, chart, extra = {}) {
  const li = el("li"), line = el("div", null, "roe-row"), go = button(step.name, () => chart.go(step.id), `${extra.key || "go"}-${step.id}`);
  go.className = "roe-go" + (["notable", "keystone", "socket"].includes(step.kind) ? " big" : "");
  go.title = "Show it on the map";
  if (extra.first) line.append(extra.first);
  if (step.n) line.append(el("span", step.n, "roe-num"));
  line.append(go);
  if (extra.last) line.append(extra.last);
  li.append(line);
  const more = el("span", null, "roe-sub"), tags = [...(extra.tags || [])];
  more.append(step.stats.join(". "));
  if (step.choose) tags.push([`Pick ${step.choose}`, "do"]);
  if (step.set) tags.push([`Weapon set ${step.set}`]);
  if (step.bridge) tags.push(["Not on the plan's list"]);
  for (const h of step.harder || []) tags.push([`! ${h}`, "warn"]);
  if (tags.length) { const t = el("span"); t.style.display = "block"; t.append(...tags.map(([text, cls]) => el("span", text, "roe-tag " + (cls || "")))); more.append(t); }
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
      out.push(el("h4", goal ? `To ${goal}: ${many(cost, "point")}` : `The rest: ${many(cost, "point")}`), ol);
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
// Put the new page in without losing the place: same focus, same scroll.
function swap(node, list, keep, ...parts) {
  const active = node.contains(document.activeElement) && document.activeElement.dataset.key, old = node.querySelector(".roe-list");
  if (old && keep.drawn) keep.scroll = old.scrollTop;
  keep.drawn = true;
  node.replaceChildren(...parts);
  list.scrollTop = keep.scroll || 0;
  if (active) { const again = [...node.querySelectorAll("[data-key]")].find(x => x.dataset.key === active); if (again) again.focus({preventScroll: true}); }
}

function drawPassive(node, view) {
  const keep = start(node, "passive"), p = view.points, list = el("div", null, "roe-list"), grid = el("div", null, "roe-tree");
  const chart = drawMap(view.map, keep, {
    label: "Passive tree", states: view.off_plan.length ? ORDER : ORDER.filter(s => s !== "off"),
    hint: "Hover over a point to read it. Click it, or pick one in the list, to keep it here. Drag to move, scroll to zoom.",
  });
  const top = el("p");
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
  swap(node, list, keep, top, grid);
}

function drawAtlas(node, view, onChange) {
  const shared = start(node, "atlas"), tree = view.trees.find(t => t.id === shared.tree) || view.trees[0], keep = start(node, "atlas-" + tree.id);
  const taken = new Set(view.taken), targets = new Set(view.targets), list = el("div", null, "roe-list"), grid = el("div", null, "roe-tree");
  const change = (set, id) => { set.has(id) ? set.delete(id) : set.add(id); onChange({taken: [...taken], targets: [...targets]}); };
  const tick = n => {
    const box = el("input");
    box.type = "checkbox";
    box.checked = taken.has(n.id);
    box.dataset.key = `tick-${n.id}`;
    box.setAttribute("aria-label", `I have ${n.name}`);
    box.onchange = () => change(taken, n.id);
    return box;
  };
  const aim = (n, key = "aim") => {
    const b = button(targets.has(n.id) ? "Target" : "Set target", () => change(targets, n.id), `${key}-${n.id}`);
    b.setAttribute("aria-pressed", targets.has(n.id));
    b.setAttribute("aria-label", `Target ${n.name}`);
    return b;
  };
  const chart = drawMap(tree.map, keep, {
    scale: 1.7, label: `${tree.name} tree`, states: ["taken", "next", "later", "rest"], words: {next: "On the way to the next target", rest: "Not on the path"},
    hint: "Click a point to make it a target or tick it as taken. Drag to move, scroll to zoom.",
    actions: n => {
      const bar = el("div", null, "roe-bar");
      if (n.kind !== "start") bar.append(aim(n, "info"), button(taken.has(n.id) ? "Untick, I do not have it" : "Tick, I have it", () => change(taken, n.id), `info-tick-${n.id}`));
      return bar;
    },
  });
  const top = el("div");
  const follow = () => { // which guide or plan this tree follows, in the player's own words
    const p = tree.plan, line = el("p", p ? "Following: " : "Following: nothing named yet", p ? "roe-follow" : "roe-follow dim"), out = [line];
    if (p) {
      const name = el(p.link ? "a" : "b", p.name);
      if (p.link) { name.href = p.link; name.target = "_blank"; name.rel = "noopener noreferrer"; }
      line.append(name);
      if (p.note) out.push(el("p", p.note, "dim small"));
      if (p.changed) out.push(el("p", "Your targets changed since you named this plan. Save it again if it still fits.", "roe-note"));
    }
    const form = el("form", null, "roe-pick");
    const field = (key, label, size) => {
      const wrap = el("label", label, "small"), input = el("input");
      input.maxLength = size;
      input.value = p ? p[key] : "";
      input.dataset.key = `follow-${key}`;
      wrap.append(input);
      form.append(wrap);
      return input;
    };
    const name = field("name", "Name", 80), link = field("link", "Link to the guide, if there is one", 300), note = field("note", "Note", 300);
    const send = plan => { keep.open = {...keep.open, follow: false}; onChange({plan: {tree: tree.id, ...plan}}); };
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
  const bar = el("div", null, "roe-bar");
  for (const t of view.trees) {
    const aims = t.map.nodes.filter(n => n.target && n.state !== "taken").length;
    const b = button(`${t.name} ${t.taken}/${t.total}${aims ? `, ${many(aims, "target")}` : ""}`, () => { shared.tree = t.id; drawAtlas(node, view, onChange); }, `tree-${t.id}`);
    b.setAttribute("aria-pressed", t === tree);
    bar.append(b);
  }
  list.append(...tree.notes.map(n => el("p", n, "roe-note")), el("h3", "Your path"));
  if (tree.steps.length) list.append(
    el("p", `${many(tree.cost, "point")} to every target. ${tree.exact ? "No path is cheaper." : "With this many targets the path is a good one, but maybe not the cheapest."} Tick each point once you have it in game.`, "dim small"),
    ...steps(tree.steps, chart, s => ({first: tick(s), tags: [...(s.target ? [["Your target", "do"]] : []), ...(s.points ? [] : [["Free"]])]})));
  else list.append(el("p", "Pick a target below or on the map, and the cheapest way there shows up here.", "dim"));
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

window.RoeTrees = {drawPassive, drawAtlas};
})();
