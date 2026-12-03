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
| `verification/` | Our tools: game recorder, HTML replay viewer, independent rules checker, and a minimal agent-communication example. |

## Setup

Python 3.10+ with numpy (`pip install numpy`). PAIndemic's own batch test script `FinalTests.py` also needs pandas.

## Watch a game

```
cd verification
python record_game.py                     # 4 planning agents, about 30-60 s
python record_game.py --agent talking     # planning agents that post their plans to a shared board
python record_game.py --agent heuristic --players 2 --epidemics 5 --seed 7   # instant
```

Open the printed `verification/replays/*.html` file in a browser (works offline). Left/right arrows step, up/down jump a
turn, space plays; the timeline marks epidemics, outbreaks and cures and can be clicked. Each step is narrated in plain
English, with the engine's raw log, the board's tracks, every hand and the agents' messages alongside.
For a showcase, `python record_game.py --players 2 --seed 2` records a game the planning agents win.

## Check the rules

```
cd verification
python rules_check.py --games 30    # plays 540 games and checks every step against the official rules
python test_rules_check.py          # proves the checker catches deliberately broken games
```

Known difference from the printed rules: after the 8th outbreak the engine finishes the current infection step
before declaring the loss, so recorded outbreak counts can exceed 8 (win/loss is unaffected).
