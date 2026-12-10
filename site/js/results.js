// results.js: chapter 6. Every chart and every number in the text come from data/results.json.
// - Text: <b data-v="measure|team|players|format"> and <span data-p="field|team|base|players|format"> are filled in.
// - Figure 8: dot plot with 95% intervals, small multiples by team size, switchable measure, table view.
// - Figure 9: same-deal head-to-head of each pair of teams (diverging bars), by team size.
import { TEAMS, TEAM_ORDER, el, teamIcon, tip } from "./common.js";
import { SIZES, cell, fmt, pair } from "./bind.js";

const teamLegend = (keys) => keys.map((k) => `<li><span class="team">${teamIcon(k)}<span>${TEAMS[k].name}</span></span></li>`).join("");

// ---------- Figure 8: overview ----------
// Axis maximum: the data's largest upper bound, rounded up to a whole tick.
const axisMax = (key, step) => Math.max(step, Math.ceil(Math.max(...TEAM_ORDER.flatMap((t) => SIZES.map((n) => cell(t, n)[key]))) / step - 1e-9) * step);
const ticks = (max, step) => Array.from({ length: Math.round(max / step) + 1 }, (_, i) => +(i * step).toFixed(2));
const METRICS = {
  win_rate: { title: "Win rate", lo: "win_lo", hi: "win_hi", step: 0.2, f: fmt.pct, axis: "games won", note: "Higher is better." },
  cures: { title: "Cures per game", lo: "cures_lo", hi: "cures_hi", max: 4, step: 1, f: fmt.n2, axis: "diseases cured (of 4)", note: "Higher is better. Cures change more smoothly than wins, so they separate teams better." },
  outbreaks: { title: "Outbreaks per game", lo: "outbreaks_lo", hi: "outbreaks_hi", max: 8, step: 2, f: fmt.n2, axis: "outbreaks (8 loses)", note: "Lower is better. Games that end early in a loss stop at 8." },
  action_efficiency: { title: "Action efficiency", lo: "action_efficiency_lo", hi: "action_efficiency_hi", step: 1, f: fmt.n2, axis: "cures per 100 actions", note: "Higher is better: more progress for each action spent." },
  decision_seconds: { title: "Thinking time", step: 0.5, f: fmt.s, axis: "seconds per decision", note: "Rough: measured on one machine with games running in parallel." },
};
for (const m of Object.values(METRICS)) {
  m.max ??= axisMax(m.hi || "decision_seconds", m.step);
  m.ticks = ticks(m.max, m.step);
}
document.getElementById("overview-legend").innerHTML = teamLegend(TEAM_ORDER);

function drawOverview(mKey) {
  const m = METRICS[mKey], host = document.getElementById("overview");
  const W = 960, L = 170, gap = 44, fw = (W - L - gap * (SIZES.length - 1) - 8) / SIZES.length, rowH = 34, top = 34;
  const rowY = Object.fromEntries(TEAM_ORDER.map((t, i) => [t, top + i * rowH + rowH / 2]));
  const H = top + TEAM_ORDER.length * rowH + 30;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${m.title} of every team at 2, 3 and 4 players. The table below the chart lists the values.` });
  host.replaceChildren(svg);
  for (const t of TEAM_ORDER) el("text", { x: 0, y: rowY[t] + 4.5, class: "row-label" }, svg).textContent = TEAMS[t].name;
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
      el("circle", { cx: x(c[mKey]), cy: y, r: 6.5, fill: TEAMS[t].color, class: "dot" }, g);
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
// [team, base]: bars right of the middle are deals only `team` won, left of it deals only `base` won.
const PAIRS = [["centralized", "independent"], ["paindemic", "independent"], ["centralized", "paindemic"]];
function drawH2H(n) {
  const host = document.getElementById("h2h"), rows = PAIRS.map(([t, b]) => ({ t, b, p: pair(t, b, n) }));
  const maxDeals = Math.max(10, Math.ceil(Math.max(...rows.flatMap((r) => [r.p.only_team, r.p.only_base])) / 10) * 10);
  const W = 960, L = 250, mid = 470, half = 170, rowH = 44, top = 40, H = top + rows.length * rowH + 12;
  const sx = (v) => (v / maxDeals) * half, colP = 740, colC = 880;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Deals won by only one of two teams, for each pair of teams, ${n} players.` });
  host.replaceChildren(svg);
  el("text", { x: mid - 8, y: 16, "text-anchor": "end", class: "axis-title" }, svg).textContent = "only the second won";
  el("text", { x: mid + 8, y: 16, class: "axis-title" }, svg).textContent = "only the first won";
  el("text", { x: colP, y: 16, "text-anchor": "middle", class: "axis-title" }, svg).textContent = "wins";
  el("text", { x: colC, y: 16, "text-anchor": "middle", class: "axis-title" }, svg).textContent = "cures per deal";
  const grid = el("g", { class: "grid" }, svg);
  for (let v = -maxDeals; v <= maxDeals; v += maxDeals / 2) {
    if (!v) continue;
    el("line", { x1: mid + sx(v), x2: mid + sx(v), y1: top - 8, y2: H - 6 }, grid);
    el("text", { x: mid + sx(v), y: 32, "text-anchor": "middle" }, svg).textContent = Math.abs(v);
  }
  el("line", { x1: mid, x2: mid, y1: top - 10, y2: H - 4, stroke: "#14202A", "stroke-width": 1.5 }, svg);
  rows.forEach(({ t, b, p }, i) => {
    const y = top + i * rowH + rowH / 2, g = el("g", {}, svg);
    el("text", { x: 0, y: y + 4.5, class: "row-label" }, g).textContent = `${TEAMS[t].name} vs ${TEAMS[b].name}`;
    el("rect", { x: mid - sx(p.only_base), y: y - 9, width: sx(p.only_base), height: 18, rx: 2, fill: TEAMS[b].color, class: "bar" }, g);
    el("rect", { x: mid + 1, y: y - 9, width: Math.max(0, sx(p.only_team) - 1), height: 18, rx: 2, fill: TEAMS[t].color, class: "bar" }, g);
    el("text", { x: mid - sx(p.only_base) - 6, y: y + 4.5, "text-anchor": "end", class: "value" }, g).textContent = p.only_base;
    el("text", { x: mid + sx(p.only_team) + 6, y: y + 4.5, class: "value" }, g).textContent = p.only_team;
    el("text", { x: colP, y: y + 4.5, "text-anchor": "middle", class: p.p_wins < 0.05 ? "value" : "" }, g).textContent = fmt.p(p.p_wins);
    el("text", { x: colC, y: y + 4.5, "text-anchor": "middle", class: p.p_cures < 0.05 ? "value" : "" }, g).textContent = `${fmt.diff(p.cure_diff)} (${fmt.p(p.p_cures)})`;
    const hit = el("rect", { x: 0, y: y - rowH / 2, width: W, height: rowH, class: "hit" }, g);
    hit.addEventListener("pointermove", (e) => tip(`<b>${TEAMS[t].name}</b> vs <b>${TEAMS[b].name}</b>, ${n} players<br>Same ${p.deals} deals: ${p.only_team} won only by ${TEAMS[t].name}, ${p.only_base} only by ${TEAMS[b].name} (${fmt.p(p.p_wins)}).<br>Cures: ${fmt.diff(p.cure_diff)} per deal for ${TEAMS[t].name} (${fmt.p(p.p_cures)}).`, e.clientX, e.clientY));
    hit.addEventListener("pointerleave", () => tip(null));
  });
}
const sizeButtons = [...document.querySelectorAll("#size-switch button")];
sizeButtons.forEach((b) => b.addEventListener("click", () => {
  sizeButtons.forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
  drawH2H(+b.dataset.n);
}));
drawH2H(4);
