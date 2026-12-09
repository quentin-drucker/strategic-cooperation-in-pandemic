// hero.js: the cover animation. Replays a real recorded game (deal 14, the Centralized team of four, which won on
// turn 23) on the world map: cubes, outbreaks, research stations, pawns and cures, one recorded step at a time.
// Data: data/replay-centralized_4p_seed14.json, made by build_site.py from site/replays/.
import { DISEASES, DISEASE_HEX, DISEASE_EDGE, ROLE, drawMap, el, getJSON, reducedMotion } from "./common.js";

const STEP_MS = 420, HOLD_MS = 5000;
const svg = document.getElementById("hero-map");
const ui = {
  turn: document.getElementById("m-turn"), outbreaks: document.getElementById("m-outbreaks"), cures: document.getElementById("m-cures"),
  cubes: document.getElementById("m-cubes"), event: document.getElementById("m-event"), toggle: document.getElementById("m-toggle"),
};
const PAWN = "M-4.6 0L4.6 0L2.3-6.2A3.4 3.4 0 1 0-2.3-6.2Z";

const [board, game] = await Promise.all([getJSON("data/board.json"), getJSON("data/replay-centralized_4p_seed14.json")]);
const map = drawMap(svg, board, { radius: 3.6 });
const steps = game.steps;

ui.outbreaks.innerHTML = "<i></i>".repeat(8);
ui.cures.innerHTML = DISEASES.map((c) => `<i style="--c:${DISEASE_HEX[c]}" title="${c} cure"></i>`).join("");

// One cube group per city, redrawn only when that city's cubes change.
const cubeGroups = {}, lastCubes = {};
for (const name of Object.keys(board.cities)) cubeGroups[name] = el("g", {}, map.layers.cubes);
const stationLayer = el("g", {}, map.layers.cubes);
const pawns = steps[0].pawns.map(([role]) => {
  const g = el("g", { class: "map-pawn" }, map.layers.pawns);
  el("path", { d: PAWN, fill: ROLE[role].color }, g);
  return g;
});

function drawCubes(name, list) {
  const g = cubeGroups[name], c = board.cities[name];
  g.replaceChildren();
  list.forEach((color, k) => {
    const x = c.x + 5 + (k % 3) * 6.6, y = c.y - 9 + Math.floor(k / 3) * 6.6;
    el("rect", { x, y, width: 5.8, height: 5.8, rx: 1, fill: DISEASE_HEX[color], class: "map-cube", stroke: color === "black" ? DISEASE_EDGE.black : "rgba(0,0,0,.35)" }, g);
  });
}

function pulse(name, color, big) {
  if (reducedMotion()) return;
  const c = board.cities[name];
  const ring = el("circle", { cx: c.x, cy: c.y, r: 4, class: "map-ring", stroke: big ? "#FF5A4E" : DISEASE_EDGE[color], "vector-effect": "non-scaling-stroke",
    style: "transform-box: fill-box; transform-origin: center" }, map.layers.fx);
  ring.animate([{ transform: "scale(1)", opacity: 0.95 }, { transform: `scale(${big ? 7 : 4})`, opacity: 0 }], { duration: big ? 1400 : 900, easing: "cubic-bezier(.2,.7,.2,1)" })
    .onfinish = () => ring.remove();
}

let i = 0, prev = null;
function show(k) {
  const s = steps[k], byCity = {};
  for (const [name, ci, n] of s.cubes) (byCity[name] ??= []).push(...Array(n).fill(DISEASES[ci]));
  let total = 0;
  const outbreak = prev && s.outbreaks > prev.outbreaks;
  for (const name of Object.keys(board.cities)) {
    const list = byCity[name] || [], key = list.join();
    total += list.length;
    if (lastCubes[name] !== key) {
      const grew = list.length > (lastCubes[name] ? lastCubes[name].split(",").filter(Boolean).length : 0);
      drawCubes(name, list);
      if (prev && grew) pulse(name, list[list.length - 1], outbreak);
      lastCubes[name] = key;
    }
  }
  stationLayer.replaceChildren(...s.stations.map((name) => {
    const c = board.cities[name];
    return el("path", { d: `M${c.x - 4.5} ${c.y + 9}h9v-4.5l-4.5-3.5-4.5 3.5z`, class: "map-station" });
  }));
  s.pawns.forEach(([, at], p) => {
    const c = board.cities[at];
    pawns[p].setAttribute("transform", `translate(${c.x - 7 + p * 4.6} ${c.y - 2})`);
  });
  ui.turn.textContent = `${s.turn} of ${steps[steps.length - 1].turn}`;
  [...ui.outbreaks.children].forEach((pip, n) => pip.classList.toggle("on", n < s.outbreaks));
  ui.outbreaks.setAttribute("aria-label", `${s.outbreaks} of 8 outbreaks`);
  [...ui.cures.children].forEach((v, n) => v.classList.toggle("on", s.cures.includes(DISEASES[n])));
  ui.cures.setAttribute("aria-label", `${s.cures.length} of 4 cures`);
  ui.cubes.textContent = total;
  ui.event.textContent = s.state === "WON" ? "All four cures discovered. The team wins." : s.event;
  prev = s;
}

// Playback: pauses when off screen or in a background tab; starts paused with reduced motion.
let playing = !reducedMotion(), visible = true, timer = null;
function tick() {
  timer = null;
  if (!playing || !visible || document.hidden) return;
  if (i >= steps.length - 1) {
    timer = setTimeout(() => { i = 0; prev = null; for (const k in lastCubes) delete lastCubes[k]; show(0); schedule(); }, HOLD_MS);
    return;
  }
  show(++i);
  schedule();
}
const schedule = () => { if (!timer) timer = setTimeout(tick, STEP_MS); };
function setPlaying(on) {
  playing = on;
  ui.toggle.textContent = on ? "Pause" : "Play";
  ui.toggle.setAttribute("aria-pressed", String(!on));
  if (on) schedule();
}
ui.toggle.addEventListener("click", () => setPlaying(!playing));
new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) schedule(); }).observe(svg);
document.addEventListener("visibilitychange", () => { if (!document.hidden) schedule(); });

if (playing) { show(0); schedule(); } else { i = steps.length - 1; show(i); setPlaying(false); }
