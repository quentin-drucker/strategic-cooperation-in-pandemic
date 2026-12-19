"""Self-checks for the search changes in agents/search.py. Run from the repo root: python agents/test_planners.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import agents  # noqa: E402,F401  (puts paindemic/ on sys.path)
from Game import Game, Player, TurnPhase  # noqa: E402
from Players import PlanningPlayer  # noqa: E402
from agents.search import STOCK_EXPANDED, STOCK_ROLLOUTS, budget, solo_view, team_astar  # noqa: E402


def new_game(n, seed=3):
    """Set up an n-player game from a fixed seed and advance it to the first player's action phase."""
    game = Game([Player() for _ in range(n)], log_game=False)
    game.setup(seed=seed)
    game.game_advance()  # to the first player's ACTIONS phase
    return game


def test_solo_view_skips_teammates():
    """After the agent's 4 actions in a 3-player game, the next state is the agent's own next turn, 3 turns later,
    with teammates where they stood."""
    game = new_game(3)
    me, turn = game.current_player, game.current_turn
    positions = [p.position for p in game.players]
    state = solo_view(game, me)
    for _ in range(4):
        state = state.get_neighbors(skipDraws=True)[0][1]
    assert state.turn_phase == TurnPhase.ACTIONS and state.current_player == me and state.current_turn == turn + 3
    assert all(state.players[p].position == positions[p] for p in range(3) if p != me)


def test_team_astar_keeps_every_players_steps():
    """The survive goal spans two turns, so a centralized plan holds steps for two different players."""
    game = new_game(2)
    heuristic, goal, _ = PlanningPlayer.goal_heuristic_chooser(game)
    path, _, _ = team_astar(game.copy(), goal, heuristic, expanded_limit=3500, skipDraws=False)
    assert {pid for pid, _ in path} == {0, 1}, path


def test_budget_pools_the_seats():
    """One player gets a quarter of the published budget. Four players, pooled, restore it exactly."""
    assert budget(1) == (STOCK_EXPANDED // 4, STOCK_ROLLOUTS // 4)
    assert budget(4) == (STOCK_EXPANDED, STOCK_ROLLOUTS)


if __name__ == '__main__':
    test_solo_view_skips_teammates()
    test_team_astar_keeps_every_players_steps()
    test_budget_pools_the_seats()
    print('agents self-checks passed')
