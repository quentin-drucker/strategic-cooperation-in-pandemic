// method.js: chapter 4. The size-of-the-run figures, read from data/results.json so they match the data.
import { getJSON } from "./common.js";

const r = await getJSON("data/results.json");
const teams = new Set(r.summary.map((s) => s.team)).size;
const deals = Math.max(...r.summary.map((s) => s.games));
const stats = [
  [r.games.toLocaleString("en-US"), "games played and checked"],
  [teams, "teams"],
  [deals, "deals per team and team size"],
  [r.violations, "rule violations found"],
];
document.getElementById("method-stats").innerHTML = stats.map(([v, l]) => `<div class="stat"><b>${v}</b><span>${l}</span></div>`).join("");
