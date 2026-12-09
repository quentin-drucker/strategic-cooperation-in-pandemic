// results.js: chapter 6. Every chart and every number in the text come from data/results.json.
// - Text: <b data-v="measure|team|players|format"> and <span data-p="field|team|base|players|format"> are filled in.
// - Figure 8: dot plot with 95% intervals, small multiples by team size, switchable measure, table view.
// - Figure 9: same-deal head-to-head against Independent planners (diverging bars), by team size.
// - Figure 10: cures against thinking time at four players.
import { TEAMS, TEAM_ORDER, el, teamIcon, tip } from "./common.js";
import { SIZES, cell, fmt, pair } from "./bind.js";

// ---------- Shared bits ----------
const groups = [
  { label: "Rule-based", teams: ["independent_rule"] },
  { label: "Planning, each player alone", teams: ["independent", "cheap_talk", "decentralized", "goal_sharing"] },
  { label: "Planning, one planner", teams: ["centralized", "centralized_own_hand"] },
  { label: "Planning, imagined team plan", teams: ["implicit"] },
];
const marker = (parent, key, cx, cy, r = 6.5) => {
  const t = TEAMS[key];
  return el("circle", t.hollow ? { cx, cy, r: r - 1, fill: "#F5F6F1", stroke: t.color, "stroke-width": 2.6 } : { cx, cy, r, fill: t.color, class: "dot" }, parent);
};
const teamLegend = (keys) => keys.map((k) => `<li><span class="team">${teamIcon(k)}<span>${TEAMS[k].short}</span></span></li>`).join("");

// ---------- Figure 8: overview ----------
const METRICS = {
  win_rate: { title: "Win rate", lo: "win_lo", hi: "win_hi", max: 0.6, ticks: [0, 0.2, 0.4, 0.6], f: fmt.pct, axis: "games won", note: "Higher is better." },
  cures: { title: "Cures per game", lo: "cures_lo", hi: "cures_hi", max: 4, ticks: [0, 1, 2, 3, 4], f: fmt.n2, axis: "diseases cured (of 4)", note: "Higher is better. Cures change more smoothly than wins, so they separate weaker teams better." },
  outbreaks: { title: "Outbreaks per game", lo: "outbreaks_lo", hi: "outbreaks_hi", max: 8, ticks: [0, 2, 4, 6, 8], f: fmt.n2, axis: "outbreaks (8 loses)", note: "Lower is better. Games that end early in a loss stop at 8." },
  action_efficiency: { title: "Action efficiency", lo: "action_efficiency_lo", hi: "action_efficiency_hi", max: 5, ticks: [0, 1, 2, 3, 4, 5], f: fmt.n2, axis: "cures per 100 actions", note: "Higher is better: more progress for each action spent." },
  decision_seconds: { title: "Thinking time", max: 2.5, ticks: [0, 0.5, 1, 1.5, 2, 2.5], f: fmt.s, axis: "seconds per decision", note: "Rough: measured on one machine with games running in parallel. Rule-based players decide almost instantly." },
};
document.getElementById("overview-legend").innerHTML = teamLegend(TEAM_ORDER);

function drawOverview(mKey) {
  const m = METRICS[mKey], host = document.getElementById("overview");
  const W = 960, L = 200, gap = 44, fw = (W - L - gap * (SIZES.length - 1) - 8) / SIZES.length, rowH = 28, groupGap = 22, top = 34;
  let yy = top; const rowY = {}, groupY = [];
  for (const g of groups) { groupY.push([g.label, yy + 10]); yy += 18; for (const t of g.teams) { rowY[t] = yy + rowH / 2; yy += rowH; } yy += groupGap - 8; }
  const H = yy + 30;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${m.title} of every team at 2, 3 and 4 players. The table below the chart lists the values.` });
  host.replaceChildren(svg);
  for (const [label, y] of groupY) el("text", { x: 0, y, class: "group-label" }, svg).textContent = label;
  for (const t of TEAM_ORDER) el("text", { x: 14, y: rowY[t] + 4.5, class: "row-label" }, svg).textContent = TEAMS[t].short;
  SIZES.forEach((n, fi) => {
    const x0 = L + fi * (fw + gap), x = (v) => x0 + (Math.min(v, m.max) / m.max) * fw;
    el("text", { x: x0, y: 16, class: "facet-title" }, svg).textContent = `${n} players`;
    const grid = el("g", { class: "grid" }, svg);
    for (const t of m.ticks) {
      el("line", { x1: x(t), x2: x(t), y1: top - 6, y2: H - 26, class: t === 0 ? "zero" : "" }, grid);
      el("text", { x: x(t), y: H - 8, "text-anchor": "middle" }, svg).textContent = mKey === "win_rate" ? fmt.pct(t) : t;
    }
    for (const t of TEAM_ORDER) {
      const c = cell(t, n), y = rowY[t], g = el("g", {}, svg);
      if (m.lo) el("line", { x1: x(c[m.lo]), x2: x(c[m.hi]), y1: y, y2: y, class: "ci", stroke: TEAMS[t].color, opacity: 0.55 }, g);
      marker(g, t, x(c[mKey]), y);
      const hit = el("rect", { x: x0 - 4, y: y - rowH / 2, width: fw + 8, height: rowH, class: "hit" }, g);
      hit.addEventListener("pointermove", (e) => tip(`<b>${TEAMS[t].name}</b><br>${n} players: ${m.f(c[mKey])}${m.lo ? ` (95% interval ${m.f(c[m.lo])} to ${m.f(c[m.hi])})` : ""}<br>${c.games} deals${mKey === "win_rate" ? `, ${c.wins} won` : ""}`, e.clientX, e.clientY));
      hit.addEventListener("pointerleave", () => tip(null));
    }
  });
  document.getElementById("overview-title").textContent = m.title;
  document.getElementById("overview-note").textContent = `${m.note} Axis: ${m.axis}.`;
  document.getElementById("overview-table").innerHTML = `<table class="data-table"><thead><tr><th scope="col">Team</th>${SIZES.map((n) => `<th scope="col" class="n">${n} players</th>`).join("")}</tr></thead><tbody>${
    TEAM_ORDER.map((t) => `<tr><th scope="row">${TEAMS[t].name}</th>${SIZES.map((n) => { const c = cell(t, n); return `<td class="n">${m.f(c[mKey])}${m.lo ? ` <span class="chart-note">(${m.f(c[m.lo])} to ${m.f(c[m.hi])})</span>` : ""}</td>`; }).join("")}</tr>`).join("")}</tbody></table>`;
}
const metricButtons = [...document.querySelectorAll("#metric-switch button")];
metricButtons.forEach((b) => b.addEventListener("click", () => {
  metricButtons.forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
  drawOverview(b.dataset.m);
}));
drawOverview("win_rate");

// ---------- Figure 9: head to head ----------
function drawH2H(n) {
  const host = document.getElementById("h2h"), teams = TEAM_ORDER.filter((t) => t !== "independent");
  const W = 960, L = 200, mid = 430, half = 200, maxDeals = 30, rowH = 34, top = 40, H = top + teams.length * rowH + 12;
  const sx = (v) => (v / maxDeals) * half, colP = 700, colC = 860;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Deals won by only one of two teams, each team against Independent planners, ${n} players.` });
  host.replaceChildren(svg);
  el("text", { x: mid - 8, y: 16, "text-anchor": "end", class: "axis-title" }, svg).textContent = "only Independent won";
  el("text", { x: mid + 8, y: 16, class: "axis-title" }, svg).textContent = "only this team won";
  el("text", { x: colP, y: 16, "text-anchor": "middle", class: "axis-title" }, svg).textContent = "wins";
  el("text", { x: colC, y: 16, "text-anchor": "middle", class: "axis-title" }, svg).textContent = "cures per deal";
  const grid = el("g", { class: "grid" }, svg);
  for (const v of [-30, -20, -10, 10, 20, 30]) {
    el("line", { x1: mid + sx(v), x2: mid + sx(v), y1: top - 8, y2: H - 6 }, grid);
    el("text", { x: mid + sx(v), y: 32, "text-anchor": "middle" }, svg).textContent = Math.abs(v);
  }
  el("line", { x1: mid, x2: mid, y1: top - 10, y2: H - 4, stroke: "#14202A", "stroke-width": 1.5 }, svg);
  teams.forEach((t, i) => {
    const p = pair(t, "independent", n), y = top + i * rowH + rowH / 2, col = TEAMS[t].color;
    const g = el("g", {}, svg);
    el("text", { x: 0, y: y + 4.5, class: "row-label" }, g).textContent = TEAMS[t].short;
    el("rect", { x: mid - sx(p.only_base), y: y - 8, width: sx(p.only_base), height: 16, rx: 2, fill: TEAMS.independent.color, class: "bar" }, g);
    el("rect", { x: mid + 1, y: y - 8, width: Math.max(0, sx(p.only_team) - 1), height: 16, rx: 2, class: "bar",
      ...(TEAMS[t].hollow ? { fill: "#F5F6F1", stroke: col, "stroke-width": 2 } : { fill: col }) }, g);
    el("text", { x: mid - sx(p.only_base) - 6, y: y + 4.5, "text-anchor": "end", class: "value" }, g).textContent = p.only_base;
    el("text", { x: mid + sx(p.only_team) + 6, y: y + 4.5, class: "value" }, g).textContent = p.only_team;
    const strong = p.p_wins < 0.05;
    el("text", { x: colP, y: y + 4.5, "text-anchor": "middle", class: strong ? "value" : "" }, g).textContent = fmt.p(p.p_wins);
    el("text", { x: colC, y: y + 4.5, "text-anchor": "middle", class: p.p_cures < 0.05 ? "value" : "" }, g).textContent = `${fmt.diff(p.cure_diff)} (${fmt.p(p.p_cures)})`;
    const hit = el("rect", { x: 0, y: y - rowH / 2, width: W, height: rowH, class: "hit" }, g);
    hit.addEventListener("pointermove", (e) => tip(`<b>${TEAMS[t].name}</b> vs Independent, ${n} players<br>Same ${p.deals} deals: ${p.only_team} won only by this team, ${p.only_base} only by Independent (${fmt.p(p.p_wins)}).<br>Cures: ${fmt.diff(p.cure_diff)} per deal (${fmt.p(p.p_cures)}).`, e.clientX, e.clientY));
    hit.addEventListener("pointerleave", () => tip(null));
  });
}
const sizeButtons = [...document.querySelectorAll("#size-switch button")];
sizeButtons.forEach((b) => b.addEventListener("click", () => {
  sizeButtons.forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
  drawH2H(+b.dataset.n);
}));
drawH2H(4);

// ---------- Figure 10: cures against thinking time ----------
{
  const n = 4, host = document.getElementById("cost");
  const W = 960, H = 400, M = { l: 60, r: 30, t: 20, b: 50 }, xMax = 2.2, yMax = 3;
  const x = (v) => M.l + (v / xMax) * (W - M.l - M.r), y = (v) => M.t + (1 - v / yMax) * (H - M.t - M.b);
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Scatter plot at four players of cures per game against seconds per decision for every team. Centralized cures most but thinks longest; its own-hand version cures nearly as many while thinking about as long as Independent." });
  host.appendChild(svg);
  const grid = el("g", { class: "grid" }, svg);
  for (let v = 0; v <= yMax; v += 0.5) { el("line", { x1: M.l, x2: W - M.r, y1: y(v), y2: y(v), class: v === 0 ? "zero" : "" }, grid); el("text", { x: M.l - 10, y: y(v) + 4, "text-anchor": "end" }, svg).textContent = v; }
  for (let v = 0; v <= xMax + 1e-9; v += 0.5) { el("line", { x1: x(v), x2: x(v), y1: M.t, y2: H - M.b, class: v === 0 ? "zero" : "" }, grid); el("text", { x: x(v), y: H - M.b + 20, "text-anchor": "middle" }, svg).textContent = v; }
  el("text", { x: (M.l + W - M.r) / 2, y: H - 6, "text-anchor": "middle", class: "axis-title" }, svg).textContent = "Seconds per decision";
  el("text", { x: 16, y: (M.t + H - M.b) / 2, "text-anchor": "middle", class: "axis-title", transform: `rotate(-90 16 ${(M.t + H - M.b) / 2})` }, svg).textContent = "Cures per game";
  // label offsets chosen so the names do not collide at four players
  const OFF = { independent_rule: [12, 4], independent: [12, 4], cheap_talk: [0, 26, "middle"], decentralized: [12, -6], goal_sharing: [12, 4], centralized: [-12, -12, "end"], centralized_own_hand: [-12, -12, "end"], implicit: [12, 18] };
  for (const t of TEAM_ORDER) {
    const c = cell(t, n), cx = x(c.decision_seconds), cy = y(c.cures), g = el("g", {}, svg);
    el("line", { x1: cx, x2: cx, y1: y(c.cures_lo), y2: y(c.cures_hi), stroke: TEAMS[t].color, "stroke-width": 2, opacity: 0.5 }, g);
    marker(g, t, cx, cy, 7.5);
    const [dx, dy, anchor] = OFF[t];
    el("text", { x: cx + dx, y: cy + dy, "text-anchor": anchor || "start", class: "value" }, g).textContent = TEAMS[t].short;
    const hit = el("circle", { cx, cy, r: 16, class: "hit" }, g);
    hit.addEventListener("pointermove", (e) => tip(`<b>${TEAMS[t].name}</b><br>${fmt.n2(c.cures)} cures per game (${fmt.n2(c.cures_lo)} to ${fmt.n2(c.cures_hi)})<br>${fmt.s(c.decision_seconds)} per decision`, e.clientX, e.clientY));
    hit.addEventListener("pointerleave", () => tip(null));
  }
}
