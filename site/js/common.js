// common.js: shared by every page. Team definitions and icons, the world map, the tooltip, and the
// route menu on narrow screens. Pages import what they need: import { TEAMS, drawMap } from "./common.js".

export const NS = "http://www.w3.org/2000/svg";
export const DISEASES = ["blue", "yellow", "black", "red"];
export const DISEASE_HEX = { blue: "#2F6FDB", yellow: "#E9B612", black: "#2C3138", red: "#D2392E" };
// On the dark map the black disease needs a lighter edge to show; cubes keep their real color.
export const DISEASE_EDGE = { blue: "#9CC0FF", yellow: "#FFE58A", black: "#B8C2CC", red: "#FF9C93" };
export const ROLE = {
  MEDIC: { name: "Medic", color: "#F08A24" },
  SCIENTIST: { name: "Scientist", color: "#F2F2F2" },
  RESEARCHER: { name: "Researcher", color: "#9B6A3C" },
  QUARANTINE_SPECIALIST: { name: "Quarantine Specialist", color: "#1F7A4D" },
};

// One entry per team in experiments/results/results.csv (condition, plus "_rule" for the rule-based tier).
// The color and icon of a team are the same on every page and in every chart.
export const TEAMS = {
  independent_rule: { name: "Rule-based, independent", short: "Rule-based", color: "#3057B1", icon: "solo", hollow: true },
  independent: { name: "Planning, independent", short: "Independent", color: "#3057B1", icon: "solo" },
  cheap_talk: { name: "Planning, talk without commitment", short: "Talk, no commitment", color: "#61C8A4", icon: "talk" },
  decentralized: { name: "Planning, decentralized", short: "Decentralized", color: "#566609", icon: "promise" },
  goal_sharing: { name: "Planning, goal sharing", short: "Goal sharing", color: "#BCA1ED", icon: "goals" },
  centralized: { name: "Planning, centralized", short: "Centralized", color: "#A21470", icon: "hub" },
  centralized_own_hand: { name: "Planning, centralized (own-hand cure rule)", short: "Centralized, own-hand rule", color: "#C06A65", icon: "hub-open" },
  implicit: { name: "Planning, PAIndemic original", short: "PAIndemic original", color: "#EB9F2C", icon: "shared" },
};
export const TEAM_ORDER = ["independent_rule", "independent", "cheap_talk", "decentralized", "goal_sharing", "centralized", "centralized_own_hand", "implicit"];

// Team icon: four players as dots; the lines between them show how they coordinate.
//   solo: no links. talk: dashed links (messages, no promise). promise: solid links (kept promises).
//   goals: dotted links, square players (claimed territory). hub: one planner in the middle.
//   hub-open: same planner, hollow (cure rule changed). shared: one imagined team plan (dashed ring).
export function teamIcon(key, size = 24) {
  const t = TEAMS[key], c = t.color;
  const P = [[5, 5], [19, 5], [19, 19], [5, 19]];
  const dot = ([x, y]) => t.hollow ? `<circle cx="${x}" cy="${y}" r="3" fill="none" stroke="${c}" stroke-width="1.8"/>`
    : `<circle cx="${x}" cy="${y}" r="3.3" fill="${c}"/>`;
  const sq = ([x, y]) => `<rect x="${x - 3}" y="${y - 3}" width="6" height="6" rx="1" fill="${c}"/>`;
  const ring = (dash) => `<path d="M5 5H19V19H5Z" fill="none" stroke="${c}" stroke-width="1.6" ${dash ? `stroke-dasharray="${dash}"` : ""}/>`;
  let body;
  switch (t.icon) {
    case "talk": body = ring("2.2 2.2") + P.map(dot).join(""); break;
    case "promise": body = ring() + `<path d="M5 5L19 19M19 5L5 19" stroke="${c}" stroke-width="1.6"/>` + P.map(dot).join(""); break;
    case "goals": body = ring("0.8 2") + P.map(sq).join(""); break;
    case "hub": body = `<path d="M12 12L5 5M12 12L19 5M12 12L19 19M12 12L5 19" stroke="${c}" stroke-width="1.6"/><circle cx="12" cy="12" r="4" fill="${c}"/>` + P.map(dot).join(""); break;
    case "hub-open": body = `<path d="M12 12L5 5M12 12L19 5M12 12L19 19M12 12L5 19" stroke="${c}" stroke-width="1.6"/><circle cx="12" cy="12" r="3.6" fill="#F5F6F1" stroke="${c}" stroke-width="1.8"/>` + P.map(dot).join(""); break;
    case "shared": body = `<circle cx="12" cy="12" r="10.5" fill="none" stroke="${c}" stroke-width="1.4" stroke-dasharray="2.4 2"/>` + P.map(dot).join(""); break;
    default: body = P.map(dot).join("");
  }
  return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" aria-hidden="true">${body}</svg>`;
}

export const teamTag = (key) => `<span class="team">${teamIcon(key)}<span>${TEAMS[key].name}</span></span>`;

// ---------- Data ----------
const cache = {};
export const getJSON = (url) => (cache[url] ??= fetch(url).then((r) => {
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r.json();
}));
export const title = (s) => s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()).replace("St Petersburg", "St. Petersburg");

// ---------- SVG helpers ----------
export function el(tag, attrs = {}, parent) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}

// Every route between two cities, as line segments. Routes across the Pacific (map seam) leave one edge
// of the map and come back on the other, as on the board.
export function routes(board) {
  const seen = new Set(), out = [];
  for (const [a, A] of Object.entries(board.cities)) {
    for (const b of A.connects) {
      const key = [a, b].sort().join("|");
      if (seen.has(key)) continue;
      seen.add(key);
      const B = board.cities[b];
      if (Math.abs(A.x - B.x) > board.width / 2) {
        const [L, R] = A.x < B.x ? [A, B] : [B, A];
        out.push({ a, b, segs: [[L.x, L.y, R.x - board.width, R.y], [R.x, R.y, L.x + board.width, L.y]] });
      } else out.push({ a, b, segs: [[A.x, A.y, B.x, B.y]] });
    }
  }
  return out;
}

// Draw the world, routes and cities into an <svg>. Returns { cities: {name: <g>}, routeEls: [{a, b, els}], layers }.
export function drawMap(svg, board, { labels = false, radius = 4.2 } = {}) {
  svg.setAttribute("viewBox", `0 0 ${board.width} ${board.height}`);
  const layers = {};
  for (const name of ["land", "routes", "fx", "cities", "cubes", "pawns", "top"]) layers[name] = el("g", { class: `layer-${name}` }, svg);
  el("path", { d: board.land, class: "map-land" }, layers.land);
  const routeEls = routes(board).map((r) => ({ ...r, els: r.segs.map(([x1, y1, x2, y2]) => el("line", { x1, y1, x2, y2, class: "map-route" }, layers.routes)) }));
  const cities = {};
  for (const [name, c] of Object.entries(board.cities)) {
    const g = el("g", { class: "map-city", transform: `translate(${c.x} ${c.y})` }, layers.cities);
    el("circle", { r: radius, class: "core", fill: DISEASE_HEX[c.color], ...(c.color === "black" ? { stroke: DISEASE_EDGE.black } : {}) }, g);
    if (labels) {
      const t = el("text", { x: 0, y: -radius - 4, "text-anchor": "middle" }, g);
      t.textContent = title(name);
    }
    cities[name] = g;
  }
  return { cities, routeEls, layers };
}

// ---------- Tooltip ----------
let tipEl;
export function tip(html, x, y) {
  if (!tipEl) { tipEl = document.createElement("div"); tipEl.className = "tip"; tipEl.setAttribute("role", "status"); document.body.appendChild(tipEl); }
  if (html == null) { tipEl.classList.remove("is-on"); return; }
  tipEl.innerHTML = html;
  const r = tipEl.getBoundingClientRect();
  const left = Math.min(window.innerWidth - r.width - 8, Math.max(8, x + 14));
  const top = y - r.height - 14 < 8 ? y + 18 : y - r.height - 14;
  tipEl.style.left = `${left}px`; tipEl.style.top = `${top}px`;
  tipEl.classList.add("is-on");
}

export const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------- Route menu (narrow screens) ----------
const route = document.querySelector(".route");
if (route) {
  const btn = route.querySelector(".route__toggle");
  btn?.addEventListener("click", () => {
    const open = route.classList.toggle("is-open");
    btn.setAttribute("aria-expanded", open);
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && route.classList.contains("is-open")) { route.classList.remove("is-open"); btn.setAttribute("aria-expanded", false); btn.focus(); } });
  // Mark stops before the current one as visited, so the route reads as progress.
  const items = [...route.querySelectorAll("li")];
  const at = items.findIndex((li) => li.querySelector('[aria-current="page"]'));
  items.forEach((li, i) => li.classList.toggle("is-past", i < at));
}
