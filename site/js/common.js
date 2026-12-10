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

// One entry per team in experiments/results/results.csv. The color and icon of a team are the same on every page
// and in every chart.
export const TEAMS = {
  independent: { name: "Independent", color: "#3057B1", icon: "solo" },
  paindemic: { name: "PAIndemic original", color: "#EB9F2C", icon: "shared" },
  centralized: { name: "Centralized", color: "#A21470", icon: "hub" },
};
export const TEAM_ORDER = ["independent", "paindemic", "centralized"];

// Team icon: four players as dots. solo: no links. shared: one imagined team plan (dashed ring).
// hub: one planner in the middle.
export function teamIcon(key, size = 24) {
  const c = TEAMS[key].color;
  const dots = [[5, 5], [19, 5], [19, 19], [5, 19]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.3" fill="${c}"/>`).join("");
  const links = {
    solo: "",
    shared: `<circle cx="12" cy="12" r="10.5" fill="none" stroke="${c}" stroke-width="1.4" stroke-dasharray="2.4 2"/>`,
    hub: `<path d="M12 12L5 5M12 12L19 5M12 12L19 19M12 12L5 19" stroke="${c}" stroke-width="1.6"/><circle cx="12" cy="12" r="4" fill="${c}"/>`,
  }[TEAMS[key].icon];
  return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" aria-hidden="true">${links}${dots}</svg>`;
}

export const teamTag = (key) => `<span class="team">${teamIcon(key)}<span>${TEAMS[key].name}</span></span>`;
// <span data-team-icon="centralized" data-size="36"></span> anywhere on a page gets that team's icon.
for (const e of document.querySelectorAll("[data-team-icon]")) e.innerHTML = teamIcon(e.dataset.teamIcon, +(e.dataset.size || 24));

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
