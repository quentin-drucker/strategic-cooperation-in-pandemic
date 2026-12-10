# Strategic Cooperation in Pandemic

COM 313 (Algorithmic Game Theory) final project.

We study how much a team's success in the cooperative board game *Pandemic* depends on each player's
individual skill versus how well the players coordinate. We compare CPU teams that act independently,
communicate their plans (decentralized), or are directed by one planner (centralized), at increasing levels of
individual skill (rule-based, then Monte Carlo planning).

## Layout

| Folder | What it is |
|---|---|
| `paindemic/` | Game engine: [PAIndemic](https://github.com/BlopaSc/PAIndemic) by Pablo Sauma-Chacón (BSD 3-clause, see `paindemic/LICENSE.txt`), kept unmodified except that its Unity web client (`PandemicWeb/`, for one human playing alongside the AI) was removed; `Server.py` belonged to that client and is unused. Base game without event cards; random roles are drawn from Medic, Scientist, Researcher, Quarantine Specialist. |
| `agents/` | Our agents, one team per coordination condition and skill tier (`agents.TEAMS`). Planning tier: Independent (`IndependentPlanner`), Decentralized (`DecentralizedPlanner`, promises its next turn's moves on a shared board and keeps the promise unless it becomes impossible; `CheapTalkPlanner` announces without committing; `GoalSharingPlanner` instead claims a cure color and a region to cover) and Centralized (`CentralPlanner` + `CentralizedPlayer`); the stock `PlanningPlayer` is the optional Implicit condition. Rule-based tier: `HeuristicPlayer` (Independent) so far. |
| `experiments/` | `run.py` plays the experiment grid in parallel and writes one CSV row per game to `experiments/results/`. |
| `verification/` | Our tools: game recorder, HTML replay viewer, independent rules checker, and a minimal agent-communication example. |
| `site/` | The project website: the game explained, the teams, method, recorded games and results. `site/build_site.py` builds it into `_site/` from the results CSV, the board data and two replays in `site/replays/`; `.github/workflows/pages.yml` publishes it to GitHub Pages. |
| `slides/` | `notes.md`: slide-by-slide outline and speaker notes for the class presentation. |

## Setup

Python 3.10+ with numpy (`pip install numpy`). PAIndemic's own batch test script `FinalTests.py` also needs pandas.

## Website

```
python site/build_site.py                      # standard library only
python -m http.server --directory _site        # then open http://localhost:8000
```

Every number and chart on the site is computed from `experiments/results/results.csv` when the site is built.

## Watch a game

```
cd verification
python record_game.py                     # 4 planning agents, about 30-60 s
python record_game.py --agent talking     # planning agents that post their plans to a shared board
python record_game.py --agent independent --players 4   # Independent condition: planners ignore teammates
python record_game.py --agent decentralized --players 4 # Decentralized: planners promise their next moves to each other
python record_game.py --agent cheap_talk --players 4    # the same, but announcements are not commitments
python record_game.py --agent goal_sharing --players 4  # planners that claim a cure color and a region to cover
python record_game.py --agent centralized --players 4   # Centralized condition: one planner moves the whole team
python record_game.py --agent heuristic --players 2 --epidemics 5 --seed 7   # instant
```

Open the printed `verification/replays/*.html` file in a browser (works offline). Left/right arrows step, up/down jump a
turn, space plays; the timeline marks epidemics, outbreaks and cures and can be clicked. Each step is narrated in plain
English, with the engine's raw log, the board's tracks, every hand and the agents' messages alongside.
For a showcase, `python record_game.py --players 2 --seed 2` records a game the planning agents win.

## Run experiments

```
python experiments/run.py --pilot          # planning tier, 2 players, 4 epidemics, 20 seeds per condition (a few minutes)
python experiments/run.py --conditions independent centralized --players 2 3 4 --epidemics 4 5 6 --seeds 100
python experiments/run.py --summary-only --out experiments/results/pilot.csv
```

Each condition plays the same seeds (so the same decks and roles) with the same search budget. Each CSV row holds win/loss,
cures, outbreaks (capped at 8), turns, actions, action efficiency (cures per 100 actions), mean seconds per decision,
messages and rule violations. Rerunning a command skips games already in its CSV. `python agents/test_planners.py`
runs the agents' self-checks.

## Check the rules

```
cd verification
python rules_check.py --games 30    # plays 540 games and checks every step against the official rules
python test_rules_check.py          # proves the checker catches deliberately broken games
```

Known difference from the printed rules: after the 8th outbreak the engine finishes the current infection step
before declaring the loss, so recorded outbreak counts can exceed 8 (win/loss is unaffected).
