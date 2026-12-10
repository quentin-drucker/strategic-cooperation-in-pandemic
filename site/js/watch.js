// watch.js: chapter 5. The outbreaks-over-time chart of the two recorded games, and the tabs that switch the replay.
import { DISEASE_HEX, TEAMS, el, getJSON, teamIcon, tip } from "./common.js";

const GAMES = [
  { key: "independent", file: "data/replay-independent_4p_seed14.json", tab: "tab-ind" },
  { key: "centralized", file: "data/replay-centralized_4p_seed14.json", tab: "tab-cen" },
];
const data = await Promise.all(GAMES.map((g) => getJSON(g.file)));

// Per turn: outbreaks and cures at the end of that turn; cure turns with their colors.
const series = data.map((d) => {
  const byTurn = new Map(), cureTurns = [];
  let cures = [];
  for (const s of d.steps) {
    byTurn.set(s.turn, { outbreaks: s.outbreaks, cures: s.cures.length });
    for (const c of s.cures) if (!cures.includes(c)) cureTurns.push({ turn: s.turn, color: c });
    cures = s.cures;
  }
  return { meta: d.meta, points: [...byTurn].map(([turn, v]) => ({ turn, ...v })), cureTurns };
});

// Tabs
for (const [i, g] of GAMES.entries()) {
  const m = series[i].meta, t = TEAMS[g.key], end = series[i].points.at(-1);
  const cures = ["no cures", "1 cure", "2 cures", "3 cures"][end.cures];
  document.getElementById(g.tab).innerHTML = `<b>${teamIcon(g.key)}${t.name} team</b><span>${m.result === "WON" ? "Won" : "Lost"} on turn ${m.turns}, ${m.result === "WON" ? "all four cures" : `${Math.min(end.outbreaks, 8)} outbreaks, ${cures}`}</span>`;
}
const frame = document.getElementById("replay"), open = document.getElementById("replay-open");
const tabs = GAMES.map((g) => document.getElementById(g.tab));
tabs.forEach((tab, i) => {
  tab.addEventListener("click", () => {
    tabs.forEach((t) => t.setAttribute("aria-selected", String(t === tab)));
    frame.src = tab.dataset.src; open.href = tab.dataset.src;
    frame.title = `Replay of deal ${series[i].meta.seed} by the ${TEAMS[GAMES[i].key].name} team`;
  });
  tab.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    next.focus(); next.click();
  });
});

// Legend (two series: a legend plus direct labels at the line ends)
document.getElementById("race-legend").innerHTML = GAMES.map((g) => `<li>${teamIcon(g.key)} <span class="team">${TEAMS[g.key].name}</span></li>`).join("");

// Chart
const W = 900, H = 320, M = { l: 48, r: 190, t: 16, b: 44 };
const maxTurn = Math.max(...series.map((s) => s.meta.turns));
const x = (t) => M.l + ((t - 1) / (maxTurn - 1)) * (W - M.l - M.r);
const y = (o) => M.t + (1 - o / 8) * (H - M.t - M.b);
const outcome = (s, i) => {
  const end = s.points.at(-1), outbreaks = Math.min(end.outbreaks, 8), name = TEAMS[GAMES[i].key].name;
  if (s.meta.result === "WON") return `${name}: ${outbreaks} outbreaks, cures all four diseases and wins on turn ${s.meta.turns}.`;
  return `${name}: ${outbreaks >= 8 ? "reaches 8 outbreaks" : `${outbreaks} outbreaks and ${end.cures} of 4 cures`}, loses on turn ${s.meta.turns}.`;
};
const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Outbreaks per turn. ${series.map(outcome).join(" ")}` });
document.getElementById("race").appendChild(svg);
const grid = el("g", { class: "grid" }, svg);
for (let o = 0; o <= 8; o += 2) {
  el("line", { x1: M.l, x2: W - M.r, y1: y(o), y2: y(o), class: o === 0 ? "zero" : "" }, grid);
  el("text", { x: M.l - 10, y: y(o) + 4, "text-anchor": "end" }, svg).textContent = o;
}
el("line", { x1: M.l, x2: W - M.r, y1: y(8), y2: y(8), stroke: "#D2392E", "stroke-width": 1.5, "stroke-dasharray": "5 4" }, svg);
el("text", { x: M.l + 4, y: y(8) - 6, fill: "#B3261E", style: "font-weight:700" }, svg).textContent = "8 outbreaks: the team loses";
for (let t = 1; t <= maxTurn; t += t < 5 ? 1 : 2) el("text", { x: x(t), y: H - M.b + 20, "text-anchor": "middle" }, svg).textContent = t;
el("text", { x: (M.l + W - M.r) / 2, y: H - 4, "text-anchor": "middle", class: "axis-title" }, svg).textContent = "Turn";
el("text", { x: 12, y: M.t + (H - M.t - M.b) / 2, "text-anchor": "middle", class: "axis-title", transform: `rotate(-90 12 ${M.t + (H - M.t - M.b) / 2})` }, svg).textContent = "Outbreaks";

series.forEach((s, i) => {
  const c = TEAMS[GAMES[i].key].color, pts = s.points;
  const d = pts.map((p, k) => (k ? `H${x(p.turn)}V${y(p.outbreaks)}` : `M${x(p.turn)} ${y(p.outbreaks)}`)).join("");
  el("path", { d, fill: "none", stroke: c, "stroke-width": 2.5, "stroke-linejoin": "round" }, svg);
  const last = pts[pts.length - 1];
  el("circle", { cx: x(last.turn), cy: y(last.outbreaks), r: 5.5, fill: c, stroke: "#F5F6F1", "stroke-width": 2 }, svg);
  const label = el("text", { x: x(last.turn) + 10, y: y(last.outbreaks) + (i ? 4 : -8), class: "value" }, svg);
  label.textContent = `${TEAMS[GAMES[i].key].name}: ${s.meta.result === "WON" ? "won" : "lost"}, turn ${s.meta.turns}`;
  for (const cure of s.cureTurns) {
    const p = pts.find((q) => q.turn === cure.turn) || last, cx = x(cure.turn), cy = y(p.outbreaks) + 16;
    el("path", { d: `M${cx - 4} ${cy - 6}h8v4l3 7a2 2 0 0 1-2 3h-10a2 2 0 0 1-2-3l3-7z`, fill: DISEASE_HEX[cure.color], stroke: "#14202A", "stroke-width": 1 }, svg);
  }
});

// Hover: one column per turn shows both games at that turn.
const cross = el("line", { y1: M.t, y2: H - M.b, stroke: "#14202A", "stroke-width": 1, opacity: 0 }, svg);
for (let t = 1; t <= maxTurn; t++) {
  const w = (W - M.l - M.r) / (maxTurn - 1);
  const hit = el("rect", { x: x(t) - w / 2, y: M.t, width: w, height: H - M.t - M.b, class: "hit" }, svg);
  hit.addEventListener("pointermove", (e) => {
    cross.setAttribute("x1", x(t)); cross.setAttribute("x2", x(t)); cross.setAttribute("opacity", 0.35);
    tip(`<b>Turn ${t}</b><br>` + series.map((s, i) => {
      const p = s.points.find((q) => q.turn === t);
      return `${TEAMS[GAMES[i].key].name}: ${p ? `${p.outbreaks} outbreaks, ${p.cures} cures` : "game over"}`;
    }).join("<br>"), e.clientX, e.clientY);
  });
  hit.addEventListener("pointerleave", () => { cross.setAttribute("opacity", 0); tip(null); });
}
