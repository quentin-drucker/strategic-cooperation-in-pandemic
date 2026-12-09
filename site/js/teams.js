// teams.js: chapter 3. Fills the team atlas, the dossier of the chosen team, the promise bars and the matrix.
// The text follows the code: agents/planners.py, agents/search.py and paindemic/Players.py.
import { TEAMS, teamIcon } from "./common.js";

const FILES = {
  independent_rule: {
    cell: "rule-none",
    summary: "Each player tries every legal action, scores the position it leads to, and takes the best one. No plan, no messages.",
    picks: "One action at a time, scored with PAIndemic's hand-tuned position score (cubes on the board and how far players are from them, cards toward cures, research stations).",
    ahead: "One action. The cards still to be drawn are ignored.",
    mates: "Not considered.",
    sends: "Nothing.", word: "Nothing to keep.", decides: "Each player alone.",
    why: "The low-skill baseline: what a team gets with almost no individual intelligence. PAIndemic's rule-based player, unchanged.",
    matrix: ["1 action", "Not considered", "Nothing", "-", "Each player"],
  },
  independent: {
    cell: "planning-none",
    summary: "Each player plans its own moves through its next turn, as if its teammates would do nothing.",
    picks: "A* search over sequences of its own actions toward a goal: discover a cure if its own hand already holds the cards, otherwise survive until its next turn. Plans are tested against 100 simulated card draws.",
    ahead: "Until its own next turn, with 3,500 searched positions per plan. It plans again every turn.",
    mates: "Assumed to stand still.",
    sends: "Nothing.", word: "Nothing to keep.", decides: "Each player alone.",
    why: "The high-skill baseline without coordination. All the other new planning teams use this planner and budget; only how they treat teammates changes.",
    matrix: ["Its next turn", "Assumed idle", "Nothing", "-", "Each player"],
  },
  cheap_talk: {
    cell: "planning-talk",
    summary: "Like Independent, but every turn each player posts the moves it intends for its next turn on a shared message board, and teammates plan around those moves.",
    picks: "The same planner. In its planning copy of the game, teammates play the moves they announced.",
    ahead: "Until its own next turn, same budget.",
    mates: "Expected to play the moves they announced.",
    sends: "Its next turn's moves, every turn.",
    word: "No. When its turn comes it plans again from scratch, so only 58% of announced moves are played.",
    decides: "Each player alone, using the board.",
    why: "Communication without commitment, known in game theory as cheap talk.",
    matrix: ["Its next turn", "Announced moves", "Next turn's moves", "No (58% played)", "Each player"],
  },
  decentralized: {
    cell: "planning-talk",
    summary: "Each player promises its next turn's moves on the message board, teammates plan around the promises, and the player keeps its promise when the turn comes.",
    picks: "Plays its promised moves, plans the rest of the turn with teammates playing their promises, then posts its next promise.",
    ahead: "Its promise covers its next turn, a full round ahead. Same budget per plan.",
    mates: "Expected to keep their promises.",
    sends: "A promise of its next turn's moves.",
    word: "Yes. A promise breaks only if a move becomes illegal or a cure comes within reach: 86% of promised moves are played.",
    decides: "Each player alone, bound by its promises.",
    why: "Tests whether commitment is what makes communication useful.",
    matrix: ["Its next turn", "Promised moves", "Promise of next moves", "Yes (86% played)", "Each player"],
  },
  goal_sharing: {
    cell: "planning-talk",
    summary: "Shares goals instead of moves: every turn each player claims one cure color to collect cards for and one disease region to cover.",
    picks: "The Independent planner, but positions are scored by the team's claims: handing a card to a color's claimant pays off, and other players' regions are left to them.",
    ahead: "Until its own next turn, same budget.",
    mates: "Assumed to stand still, but their claims shape the score.",
    sends: "A cure color and a region, every turn.",
    word: "To a division of labor, not to moves. Claims are renewed each turn.",
    decides: "Each player alone, within the team's claims.",
    why: "A coarser and more stable kind of message: who does what. Planned meetings for card hand-offs were not built.",
    matrix: ["Its next turn", "Idle, but claims count", "Cure color and region", "Claims only", "Each player"],
  },
  centralized: {
    cell: "planning-central",
    summary: "One planner decides every player's moves. Players just follow the team plan.",
    picks: "A* search over the whole team's actions, whoever is to move, with the same budget per plan. The team keeps the plan until it breaks: a step becomes illegal, an epidemic or outbreak happens, or a cure becomes possible.",
    ahead: "As far as one plan reaches across players' turns.",
    mates: "Planned for directly.",
    sends: "Nothing; the plan itself is shared.",
    word: "Yes, until the plan breaks and the planner replans.",
    decides: "One planner for the whole team.",
    why: "The strongest form of coordination: a single decision-maker. It chooses goals with PAIndemic's original rule, which also goes for a cure when one card short if a teammate within four moves can hand it over.",
    matrix: ["Across players' turns", "Planned directly", "Nothing (shared plan)", "Yes, until replanning", "One planner"],
  },
  centralized_own_hand: {
    cell: "planning-central",
    summary: "Centralized, with one change: it goes for a cure only when the player to move already holds all the cards, as the Independent planner does.",
    picks: "Same as Centralized.",
    ahead: "Same as Centralized.",
    mates: "Planned for directly.",
    sends: "Nothing; the plan is shared.", word: "Yes, until the plan breaks.", decides: "One planner for the whole team.",
    why: "A control. Centralized and Independent differ in two ways: planning for the team, and the more optimistic cure rule. This team keeps the first and removes the second.",
    matrix: ["Across players' turns", "Planned directly", "Nothing (shared plan)", "Yes, until replanning", "One planner"],
  },
  implicit: {
    cell: "planning-implicit",
    summary: "PAIndemic's original planner, unchanged. Each player searches over the whole team's moves, as if its teammates were part of its plan, but carries out only its own moves and plans again every turn.",
    picks: "A* search with 100 simulated draws, over everyone's actions. Goal: a cure (using the optimistic cure rule above), or surviving the next two turns.",
    ahead: "The next two turns, the whole team's.",
    mates: "Imagined as following its plan. All players run the same planner on the same position, so their imagined plans often agree.",
    sends: "Nothing.", word: "Nothing promised.", decides: "Each player, with an imagined team plan.",
    why: "The published reference point (Sauma-Chacón and Eger, 2020): coordination without any communication.",
    matrix: ["Next two turns, everyone's", "Imagined", "Nothing", "-", "Each player"],
  },
};

const dossier = document.getElementById("dossier");
const chips = {};
function choose(key) {
  const t = TEAMS[key], f = FILES[key];
  for (const [k, c] of Object.entries(chips)) c.setAttribute("aria-pressed", String(k === key));
  dossier.style.setProperty("--c", t.color);
  dossier.innerHTML = `<h3>${teamIcon(key, 36)}<span>${t.name}</span></h3>
    <p class="dossier__summary">${f.summary}</p>
    <dl>
      <dt>Picks moves by</dt><dd>${f.picks}</dd>
      <dt>Looks ahead</dt><dd>${f.ahead}</dd>
      <dt>Teammates</dt><dd>${f.mates}</dd>
      <dt>Tells teammates</dt><dd>${f.sends}</dd>
      <dt>Keeps its word</dt><dd>${f.word}</dd>
      <dt>Who decides</dt><dd>${f.decides}</dd>
      <dt>Why it is here</dt><dd>${f.why}</dd>
    </dl>`;
}
for (const key of Object.keys(FILES)) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "team-chip"; b.style.setProperty("--c", TEAMS[key].color);
  b.innerHTML = `${teamIcon(key)}<span>${TEAMS[key].name.replace("Planning, ", "").replace(/^\w/, (c) => c.toUpperCase())}</span>`;
  b.addEventListener("click", () => choose(key));
  document.querySelector(`[data-cell="${FILES[key].cell}"]`).appendChild(b);
  chips[key] = b;
}
choose("independent");

// Promise bars fill when the two cases scroll into view.
document.getElementById("cheap-title").innerHTML = `${teamIcon("cheap_talk")} Talk without commitment`;
document.getElementById("promise-title").innerHTML = `${teamIcon("decentralized")} Decentralized: promises`;
const bars = document.querySelectorAll(".kept__bar i");
new IntersectionObserver((entries, obs) => {
  if (!entries.some((e) => e.isIntersecting)) return;
  bars.forEach((b) => { b.style.width = `${b.dataset.w}%`; });
  obs.disconnect();
}, { threshold: 0.4 }).observe(document.getElementById("promise"));

// Matrix
document.querySelector("#matrix tbody").innerHTML = Object.keys(FILES).map((key) =>
  `<tr><th scope="row"><span class="team">${teamIcon(key)}<span>${TEAMS[key].name}</span></span></th>${FILES[key].matrix.map((v) => `<td>${v}</td>`).join("")}</tr>`).join("");
