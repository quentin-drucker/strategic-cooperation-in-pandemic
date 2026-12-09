// game.js: the interactive figures of chapter 1.
// - Board explorer: point at (or tab to) a city to light up its routes.
// - Outbreak simulator: seven real cities; add cubes and watch outbreaks chain (one outbreak per city per chain).
// - Epidemic demo: the three steps of an epidemic, played one after another.
import { DISEASE_HEX, drawMap, el, getJSON, reducedMotion, title } from "./common.js";

const board = await getJSON("data/board.json");

// ---------- Board explorer ----------
{
  const svg = document.getElementById("board-map"), panel = document.getElementById("board-panel");
  const map = drawMap(svg, board, { radius: 5 });
  const intro = panel.innerHTML;
  const regionName = { blue: "North America and Europe", yellow: "Latin America and Africa", black: "the Middle East and South Asia", red: "East Asia and Oceania" };
  const label = el("text", { class: "explorer-label", "text-anchor": "middle", style: "font: 700 15px 'Big Shoulders', sans-serif; fill: #fff; paint-order: stroke; stroke: #0C2335; stroke-width: 4px; pointer-events: none" }, map.layers.top);
  const focusCity = (name) => {
    const c = board.cities[name], near = new Set([name, ...c.connects]);
    for (const [n, g] of Object.entries(map.cities)) g.classList.toggle("is-dim", !near.has(n));
    for (const r of map.routeEls) r.els.forEach((e) => e.classList.toggle("is-hot", r.a === name || r.b === name));
    label.setAttribute("x", c.x); label.setAttribute("y", c.y - 12); label.textContent = title(name);
    panel.innerHTML = `<h4>${title(name)}</h4><p><span class="cube cube--${c.color}"></span> ${c.color[0].toUpperCase() + c.color.slice(1)} region: ${regionName[c.color]}.</p>
      <p>${c.connects.length} routes: ${c.connects.map((n) => `<span class="city-card city-card--${board.cities[n].color}" style="color:var(--ink)">${title(n)}</span>`).join(" ")}</p>`;
  };
  const clear = () => {
    for (const g of Object.values(map.cities)) g.classList.remove("is-dim");
    for (const r of map.routeEls) r.els.forEach((e) => e.classList.remove("is-hot"));
    label.textContent = ""; panel.innerHTML = intro;
  };
  for (const [name, g] of Object.entries(map.cities)) {
    g.setAttribute("tabindex", "0"); g.setAttribute("role", "button");
    g.setAttribute("aria-label", `${title(name)}, ${board.cities[name].color} region, ${board.cities[name].connects.length} routes`);
    el("circle", { r: 12, fill: "transparent" }, g); // bigger target than the dot
    g.addEventListener("pointerenter", () => focusCity(name));
    g.addEventListener("focus", () => focusCity(name));
    g.addEventListener("pointerleave", clear);
    g.addEventListener("blur", clear);
  }
}

// ---------- Outbreak simulator ----------
{
  const svg = document.getElementById("sim-map"), log = document.getElementById("sim-log"), pips = document.getElementById("sim-pips");
  const POS = { new_york: [70, 165], london: [235, 95], madrid: [205, 255], paris: [345, 185], essen: [395, 70], milan: [500, 205], st_petersburg: [570, 75] };
  const START = { new_york: 1, london: 2, madrid: 1, paris: 3, essen: 3, milan: 2, st_petersburg: 2 };
  const names = Object.keys(POS);
  const links = [];
  for (const a of names) for (const b of board.cities[a].connects) if (names.includes(b) && a < b) links.push([a, b]);
  const linkEls = links.map(([a, b]) => ({ a, b, e: el("line", { x1: POS[a][0], y1: POS[a][1], x2: POS[b][0], y2: POS[b][1], class: "sim-link" }, svg) }));
  const fx = el("g", {}, svg);
  const nodes = {};
  for (const n of names) {
    const [x, y] = POS[n];
    const g = el("g", { class: "sim-city", tabindex: 0, role: "button", transform: `translate(${x} ${y})` }, svg);
    el("circle", { r: 26, class: "base" }, g);
    const cubes = el("g", {}, g);
    const t = el("text", { y: 46 }, g); t.textContent = title(n);
    nodes[n] = { g, cubes };
    const add = () => infect(n);
    g.addEventListener("click", add);
    g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); add(); } });
  }
  let cubes, outbreaks, busy = false;
  const wait = (ms) => new Promise((r) => setTimeout(r, reducedMotion() ? 0 : ms));
  function drawCity(n) {
    const box = nodes[n].cubes, k = cubes[n];
    box.replaceChildren();
    for (let i = 0; i < k; i++) el("rect", { x: -17 + i * 12, y: -5, width: 10, height: 10, rx: 2, fill: DISEASE_HEX.blue, stroke: "#9CC0FF", "stroke-width": 0.8 }, box);
    nodes[n].g.setAttribute("aria-label", `${title(n)}: ${k} blue cube${k === 1 ? "" : "s"}. Add a cube.`);
  }
  function setPips() {
    [...pips.children].forEach((p, i) => p.classList.toggle("on", i < outbreaks));
    pips.setAttribute("aria-label", `${outbreaks} of 8 outbreaks`);
  }
  function reset() {
    cubes = { ...START }; outbreaks = 0;
    names.forEach(drawCity); setPips();
    log.textContent = "Paris and Essen each hold three cubes: one more cube in either sets off an outbreak.";
  }
  function burst(n) {
    if (reducedMotion()) return;
    const [x, y] = POS[n];
    const c = el("circle", { cx: x, cy: y, r: 26, class: "sim-burst", style: "transform-box: fill-box; transform-origin: center" }, fx);
    c.animate([{ transform: "scale(1)", opacity: 1 }, { transform: "scale(2.6)", opacity: 0 }], { duration: 900, easing: "ease-out" }).onfinish = () => c.remove();
  }
  async function infect(start) {
    if (busy) return;
    busy = true;
    if (cubes[start] < 3) {
      cubes[start]++; drawCity(start);
      log.textContent = `${title(start)} now has ${cubes[start]} cube${cubes[start] === 1 ? "" : "s"}.${cubes[start] === 3 ? " One more and it breaks out." : ""}`;
      busy = false; return;
    }
    // Outbreak chain: each city breaks out at most once.
    const done = new Set(), queue = [start], story = [];
    while (queue.length) {
      const n = queue.shift();
      if (done.has(n)) continue;
      done.add(n); outbreaks = Math.min(8, outbreaks + 1); setPips(); burst(n);
      story.push(title(n));
      log.textContent = `Outbreak in ${story.join(", then ")}!`;
      for (const l of linkEls) if (l.a === n || l.b === n) l.e.classList.add("is-hit");
      await wait(450);
      for (const m of board.cities[n].connects.filter((m) => names.includes(m))) {
        if (done.has(m)) continue;
        if (cubes[m] === 3) queue.push(m);
        else { cubes[m]++; drawCity(m); }
      }
      await wait(350);
      for (const l of linkEls) l.e.classList.remove("is-hit");
    }
    const more = story.length > 1 ? ` One cube caused ${story.length} outbreaks.` : "";
    log.textContent = outbreaks >= 8 ? `Outbreak in ${story.join(", then ")}. That is the 8th outbreak: the team loses.`
      : `Outbreak in ${story.join(", then ")}.${more} Connected cities each gained a cube.`;
    busy = false;
  }
  document.getElementById("sim-reset").addEventListener("click", reset);
  reset();
}

// ---------- Epidemic demo ----------
{
  const steps = [...document.querySelectorAll(".epidemic__step")];
  const rate = [...document.querySelectorAll("#epi-rate span")];
  const deck = document.getElementById("epi-deck"), button = document.getElementById("epi-play");
  // Five cards in the deck (left), three in the discard pile (right, already infected cities).
  const colors = ["#2F6FDB", "#E9B612", "#D2392E", "#2C3138", "#2F6FDB", "#D2392E", "#E9B612", "#2F6FDB"];
  const cards = colors.map((c) => { const i = document.createElement("i"); i.style.setProperty("--c", c); deck.appendChild(i); return i; });
  // Cards fan out so each color shows: draw pile on the left (card 0 at the bottom, drawn first in an epidemic),
  // discard pile on the right. Stage 2 moves the bottom card to the discard pile; stage 3 puts the discard pile on top.
  const place = (stage) => cards.forEach((card, k) => {
    let x, z = k;
    if (k < 5) x = stage >= 2 && k === 0 ? 150 + 3 * 13 : (k - (stage >= 2 ? 1 : 0)) * 13;
    else x = 150 + (k - 5) * 13;
    if (stage >= 3 && (k >= 5 || k === 0)) { const order = k === 0 ? 3 : k - 5; x = 4 * 13 + order * 13; z = 10 + order; }
    card.style.transform = `translate(${x}px, ${k % 2 ? 3 : 0}px)`;
    card.style.zIndex = z;
    card.style.outline = stage === 2 && k === 0 ? "3px solid #D2392E" : "";
  });
  let running = false;
  const wait = (ms) => new Promise((r) => setTimeout(r, reducedMotion() ? 300 : ms));
  place(0);
  button.addEventListener("click", async () => {
    if (running) return;
    running = true; button.disabled = true;
    place(0); rate.forEach((s, i) => s.classList.toggle("on", i === 0)); steps.forEach((s) => s.classList.remove("is-on"));
    await wait(300);
    steps[0].classList.add("is-on"); rate[0].classList.remove("on"); rate[1].classList.add("on");
    await wait(1400);
    steps[0].classList.remove("is-on"); steps[1].classList.add("is-on"); place(2);
    await wait(1600);
    steps[1].classList.remove("is-on"); steps[2].classList.add("is-on"); place(3);
    await wait(1800);
    steps[2].classList.remove("is-on");
    button.textContent = "Play it again"; button.disabled = false; running = false;
  });
}

// ---------- Cube supply (decoration of the "out of cubes" clock) ----------
{
  const box = document.getElementById("cubes-left");
  box.innerHTML = Array.from({ length: 24 }, (_, i) => `<span class="cube cube--yellow${i < 21 ? " is-gone" : ""}"></span>`).join("");
}
