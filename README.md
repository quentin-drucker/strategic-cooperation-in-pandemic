# Strategic Cooperation in Pandemic

COM 313 (Algorithmic Game Theory) final project.

We study how much a team's success in the cooperative board game *Pandemic* depends on how well the players
coordinate, with individual skill held fixed. Three CPU teams use PAIndemic's planner (A* search with Monte Carlo
rollouts) and the same goals. Each player may search 875 positions and 25 shuffles, one quarter of PAIndemic's
published budget. Centralized spends every seat's quarter in its one search, so four players restore the full
3,500 positions and 100 shuffles. The teams differ in whose moves a plan covers:

| Team | How it plays |
|---|---|
| PAIndemic original (`paindemic`) | PAIndemic's planner, unchanged: each player plans the whole team's moves but plays only its own, and plans again every turn. |
| Independent (`independent`) | Each player plans only its own moves, as if its teammates will do nothing. |
| Centralized (`centralized`) | One planner plans the whole team's moves and every player follows that plan until it breaks. |

## Layout

| Folder | What it is |
|---|---|
| `paindemic/` | Game engine: [PAIndemic](https://github.com/BlopaSc/PAIndemic) by Pablo Sauma-Chacón (BSD 3-clause, see `paindemic/LICENSE.txt`), kept unmodified except that its Unity web client (`PandemicWeb/`, for one human playing alongside the AI) was removed; `Server.py` belonged to that client and is unused. Base game without event cards; random roles are drawn from Medic, Scientist, Researcher, Quarantine Specialist. |
| `agents/` | The three teams (`agents.TEAMS`): `PAIndemicPlayer` (stock planner, per-player budget), `IndependentPlayer`, and `CentralPlanner` + `CentralizedPlayer` (one search spending every seat's budget). |
| `experiments/` | `run.py` plays the experiment grid in parallel and writes one CSV row per game to `experiments/results/`. |
| `verification/` | Our tools: game recorder, HTML replay viewer and independent rules checker. |
| `site/` | The project website: the game explained, the teams, method, recorded games and results. `site/build_site.py` builds it into `_site/` from the results CSV, the board data and two replays in `site/replays/`; `.github/workflows/pages.yml` publishes it to GitHub Pages. |
| `slides/` | `notes.md`: slide-by-slide outline and speaker notes for the class presentation. |

## Setup

Python 3.10+. In a virtual environment:

```
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # numpy, and matplotlib for experiments/plot.py
```

PAIndemic's own batch test script `FinalTests.py` also needs pandas.

## Website

```
python site/build_site.py                      # standard library only
python -m http.server --directory _site        # then open http://localhost:8000
```

Every number and chart on the site is computed from `experiments/results/results.csv` when the site is built.

## Watch a game

```
cd verification
python record_game.py                                  # PAIndemic's planner, 4 players, about 30-60 s
python record_game.py --team independent --players 4   # players that plan only their own moves
python record_game.py --team centralized --players 2 --epidemics 5 --seed 7   # one planner moving the whole team
```

Open the printed `verification/replays/*.html` file in a browser (works offline). Left/right arrows step, up/down jump a
turn, space plays; the timeline marks epidemics, outbreaks and cures and can be clicked. Each step is narrated in plain
English, with the engine's raw log, the board's tracks and every hand alongside.

## Run experiments

```
python experiments/run.py                  # all three teams, 2-4 players, 4 epidemics, 200 seeds: 1,800 games
python experiments/run.py --teams independent centralized --players 4 --epidemics 4 5 6 --seeds 20
python experiments/run.py --summary-only
python experiments/plot.py                 # win-rate chart, experiments/results/win_rate_4ep.png
```

Each team plays the same seeds (so the same decks and roles). PAIndemic and Independent search 875 positions and 25 shuffles per plan; Centralized multiplies that by the number of players. Games run in parallel, one
per CPU core (`--workers` to change), so a run takes roughly the total game time divided by the number of cores. Each
CSV row holds win/loss, cures, outbreaks (capped at 8), turns, actions, action efficiency (cures per 100 actions), mean
seconds per decision and rule violations. Rerunning a command skips games already in its CSV.
`python agents/test_planners.py` runs the agents' self-checks.

## Check the rules

```
cd verification
python rules_check.py --games 30    # plays 540 games and checks every step against the official rules
python test_rules_check.py          # proves the checker catches deliberately broken games
```

Known difference from the printed rules: after the 8th outbreak the engine finishes the current infection step
before declaring the loss, so recorded outbreak counts can exceed 8 (win/loss is unaffected).

## License

Our own work is under the [MIT License](LICENSE), by Quentin Drucker and Emmett Manning. Not covered: `paindemic/` by Pablo Sauma-Chacón (BSD 3-clause, see [its license](paindemic/LICENSE.txt)) and the fonts in `site/fonts/` (SIL OFL 1.1).
