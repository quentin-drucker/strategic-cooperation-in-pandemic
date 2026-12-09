// bind.js: results data and the text binding shared by chapters 6 and 7.
// <b data-v="measure|team|players|format"> and <span data-p="field|team|base|players|format"> are filled in from
// data/results.json, so numbers in the text always match the data.
import { getJSON } from "./common.js";

export const R = await getJSON("data/results.json");
export const EPI = 4;
export const cell = (team, n) => R.summary.find((s) => s.team === team && s.players === +n && s.epidemics === EPI);
export const SIZES = [...new Set(R.summary.map((s) => s.players))].sort();

// ---------- Formats and text binding ----------
export const fmt = {
  pct: (v) => `${Math.round(v * 100)}%`,
  n2: (v) => v.toFixed(2),
  s: (v) => `${v.toFixed(2)} s`,
  int: (v) => String(v),
  diff: (v) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(2)}`,
  p: (v) => (v < 0.001 ? "p < 0.001" : `p = ${v < 0.01 ? v.toFixed(4) : v.toFixed(2)}`),
};
// Same-deal comparison of team against base; also found when stored the other way round.
export function pair(team, base, n) {
  const hit = R.paired.find((p) => p.team === team && p.base === base && p.players === +n && p.epidemics === EPI);
  if (hit) return hit;
  const rev = R.paired.find((p) => p.team === base && p.base === team && p.players === +n && p.epidemics === EPI);
  if (!rev) throw new Error(`no comparison ${team} vs ${base} at ${n} players`);
  return { ...rev, team, base, only_team: rev.only_base, only_base: rev.only_team, cure_diff: -rev.cure_diff };
}
for (const e of document.querySelectorAll("[data-v]")) {
  const [m, team, n, f] = e.dataset.v.split("|");
  e.textContent = fmt[f](cell(team, n)[m]);
}
for (const e of document.querySelectorAll("[data-p]")) {
  const [field, team, base, n, f] = e.dataset.p.split("|");
  e.textContent = fmt[f](pair(team, base, n)[field]);
}

// <b data-r="measure|team|other|players">: team's value as a share of other's, e.g. "65%".
for (const e of document.querySelectorAll("[data-r]")) {
  const [m, a, b, n] = e.dataset.r.split("|");
  e.textContent = fmt.pct(cell(a, n)[m] / cell(b, n)[m]);
}
