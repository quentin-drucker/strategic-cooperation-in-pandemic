# Slideshow notes: Strategic Cooperation in Pandemic

A 12-slide talk of about 12 to 15 minutes. Each slide has what goes on it, what to say, and where to get the
visual. Every number comes from `experiments/results/results.csv` (2,400 games, 4 Epidemic cards, the same
100 deals for every team and team size). Head-to-head numbers compare two teams on the same 100 deals: "won
only by A / won only by B", with an exact McNemar p-value.

---

## 1. Title

**On the slide**
- Strategic Cooperation in Pandemic
- How much does a team's success depend on skill, and how much on coordination?
- COM 313, Algorithmic Game Theory; your name(s)

**Say**
- Pandemic is a cooperative board game: everyone wins or loses together.
- We built computer teams that play it and asked what makes a team win: smarter players, or better-coordinated
  players.

**Visual**: the world map from the site's home page (`site/index.html`).

---

## 2. Why a cooperative game?

**On the slide**
- Common-payoff (team) game: every player gets the same payoff
- No one has a reason to deviate, yet players still have to guess what teammates will do
- Like the price of anarchy, but with no selfishness: any gap comes from coordination alone

**Say**
- Most of game theory studies conflicting interests. Here there is none, so you might think it is easy.
- It is not. A player collecting cards only helps if someone else holds back the disease meanwhile; a card
  hand-off only works if both players reach the same city.
- In competitive games the price of anarchy measures what selfish play costs. Here nobody is selfish, so any
  gap between a coordinated team and a team of individuals is the cost of not coordinating.

---

## 3. Pandemic in one minute

**On the slide**
- 4 diseases, 48 cities, 2 to 4 players with special roles
- Win: discover all 4 cures (5 same-color cards at a research station)
- Lose: 8 outbreaks, a disease runs out of cubes, or the player deck runs out
- 4 actions per turn; hands are open; the decks are shuffled and unknown

**Say**
- Keep this short. The points that matter for the study: actions are scarce, cards are spread across players
  so they must hand them off, and the future is random.
- We use the base game without event cards and four of the roles: Medic, Scientist, Researcher, Quarantine
  Specialist.

**Visual**: the board diagram on the site's game page (`site/game.html`).

---

## 4. The research question and the design

**On the slide**
- Two dials: individual skill (rule-based vs planning) and coordination (none, messages, imagined team plan,
  one planner)
- Turn one dial at a time

**Say**
- The question: to what extent does collective success depend on individual skill, as opposed to the ability
  to coordinate?
- The sharpest version: can simple players who coordinate beat skilled players who don't? (We'll come back to
  this; it is still in progress.)

**Visual**: Figure 5 on the question page (`site/question.html`), the skill-by-coordination grid.

---

## 5. Two kinds of player

**On the slide**
- Rule-based: try every legal action, score the next position, take the best (one action ahead)
- Planning: pick a goal (cure, or survive to next turn), search action sequences with A*, test plans on 100
  simulated card draws
- Same budget for every planning team: 3,500 searched positions, 100 simulated draws

**Say**
- Both come from PAIndemic (Sauma-Chacón and Eger, 2020), an open-source Python engine and AI player. We use
  its engine unmodified.
- The planner can't see the deck order, so before each search it shuffles the unknown cards into a random
  order consistent with what has been seen, and averages over many such draws (Monte Carlo).

**Visual**: Figure 6 on the teams page (`site/teams.html`).

---

## 6. The planning teams

**On the slide**

| Team | How it handles teammates |
|---|---|
| Independent | Plans only its own moves; assumes teammates do nothing |
| Talk without commitment | Posts its next-turn moves; may change them |
| Decentralized (promises) | Posts its next-turn moves and keeps them unless impossible or a cure opens up |
| Goal sharing | Claims a cure color and a region to cover |
| Centralized | One planner chooses every player's moves |
| Implicit (PAIndemic original) | Each player imagines a team plan, plays only its own part, says nothing |

**Say**
- Every planning team has the same brain and the same budget per plan. Only the way it deals with teammates
  changes.
- The key contrast is talk vs promise. Without commitment, only 58% of announced moves were actually played.
  With promises, 86% were.
- In game-theory terms the announcements are cheap talk: costless and non-binding. Nobody lies, since
  interests are aligned, but a teammate who plans around an announcement relies on a plan that may be dropped.

---

## 7. Method: a fair comparison

**On the slide**
- Same 100 deals (seeds) for every team and team size: same decks, same roles
- Same search budget
- Independent rules checker replays every step against the official rules: 0 violations in 2,400 games
- Compare teams deal by deal: McNemar test for wins, sign-flip permutation test for cures

**Say**
- Because two teams play the identical deal, we can ask "which deals did only one of them win?" instead of
  comparing totals. That removes most of the luck of the draw.
- One control that does not hold: thinking time. Centralized searches for every player, so at 4 players it
  spends about 2.0 s per decision against 0.5 s for Independent. Slide 10 deals with that.

**Visual**: the five-stage pipeline (deal, team, play, check, record) on the method page (`site/method.html`).

---

## 8. Result 1: skill sets the floor

**On the slide**
- Rule-based team wins 2%, 1%, 0% (2, 3, 4 players)
- Independent planners win 26%, 12%, 3%
- Cures per game at 2 players: 0.92 vs 2.71
- Same deals, 2 players: planners won 25 that rule-based lost; rule-based won only 1 that planners lost
  (p < 0.001)

**Say**
- Without planning a team barely cures one disease, whatever the players do. No coordination scheme can be
  expected to rescue players who can't plan a cure.

**Visual**: `experiments/results/win_rate_4ep.png`, or Figure 8 on the results page.

---

## 9. Result 2: one shared plan helps, most in big teams

**On the slide**
- Independent planners collapse as teams grow: 26% to 12% to 3%
- Centralized holds up: 35%, 16%, 18%
- 4 players, same deals: Centralized won 17 that Independent lost, lost 2 that Independent won (p < 0.001);
  +0.82 cures per game
- Implicit (PAIndemic original) matches Centralized: 39%, 16%, 15%; indistinguishable on the same deals at
  every team size

**Say**
- An independent planner assumes its teammates stand still. With one teammate that is wrong about one player;
  with three, it is wrong about three.
- At 2 and 3 players the Centralized gain is smaller and could be chance (p = 0.09 and 0.50).
- The surprise: PAIndemic's original planner never sends a message, but every player plans as if for the whole
  team, from the same public position, so they tend to reach the same plan. That is Schelling's focal point
  idea: coordination without words.

**Visual**: Figure 9 on the results page (head-to-head bars against Independent).

---

## 10. Is it really coordination?

**On the slide**
- Centralized differs from Independent in two other ways: an optimistic cure rule (counts on a teammate
  bringing the last card) and more thinking time
- Control: Centralized with the own-hand cure rule
- 4 players: own-hand wins 11% vs Independent's 3%, +0.66 cures per game (p < 0.001), at about the same
  thinking time (0.58 s vs 0.50 s per decision)

**Say**
- Removing the optimistic cure rule also removed most of the extra thinking time, and most of the gain
  remained. So planning for the team is the main driver; the cure rule adds a smaller amount that 100 deals
  can't pin down.

**Visual**: Figure 10 on the results page (cures against thinking time, 4 players).

---

## 11. Result 3: talking did not help

**On the slide**
- All three messaging teams won less than Independent planners
- 4 players, cures per game: Independent 1.49, promises 0.99, talk without commitment 0.96, goal sharing 1.28
- Promises vs no promises: indistinguishable on the same deals (2 players: 10 vs 14 deals won only by one,
  p = 0.54)
- Centralized beat Decentralized at every team size (4 players: 17 to 0, p < 0.001)

**Say**: our explanations, consistent with the data but not separately tested:
- Announcements are unreliable: only 58% were played, and planning around a move that never happens can be
  worse than expecting nothing.
- Promises go stale: a promise covers a turn a whole round away, after three teammates have moved and new
  cities have been infected.
- One turn is too short a view: a move list says what happens next turn, not where the plan is heading, such
  as a hand-off two turns later.
- Claims are too coarse: goal sharing says who collects which cure, not when or where to meet.

---

## 12. Takeaways, limitations, next steps

**On the slide**
- Skill sets the floor. A shared plan raises the ceiling. Messages on their own did not.
- Limitations: one difficulty (4 Epidemics); 100 deals per cell (win rates known to about plus or minus 5 to
  10 points); unequal thinking time; inherited position scoring; our message designs are not the only ones
  possible
- Next: coordinated rule-based teams (can simple coordinated players beat skilled independent ones?), harder
  games at 5 and 6 Epidemics, arranged hand-off meetings for goal sharing

**Say**
- Back to game theory: team games are not easy games. Planning separately for a shared goal is far harder
  than planning centrally (Bernstein et al., 2002), even with fully shared information.
- Cheap talk is usually about trust (Crawford and Sobel, 1982). Here trust was never the problem; timing and
  reliability were.
- Commitment usually helps by making future actions credible (Schelling, 1960). Here credibility was never in
  doubt, and committing to old plans cost about as much as it gained.
- Closing line: the best-coordinated teams were not the ones that talked the most, but the ones whose players
  worked from the same plan.

---

## Backup slides (for questions)

- **A recorded game**: the replay viewer, `site/replays/centralized_4p_seed14.html` next to
  `independent_4p_seed14.html` (the same deal, two teams).
- **Full results table**: `python experiments/run.py --summary-only --out experiments/results/results.csv`.
- **Rules checker**: `python verification/rules_check.py`, and `verification/test_rules_check.py`, which shows
  the checker catches deliberately broken games.
