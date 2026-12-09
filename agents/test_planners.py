"""Self-checks for the search changes in agents/search.py. Run from the repo root: python agents/test_planners.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import agents  # noqa: E402,F401  (puts paindemic/ on sys.path)
from Game import Game, Player, TurnPhase  # noqa: E402
from Players import PlanningPlayer  # noqa: E402
from agents.planners import shared_goal_heuristic, split_turn  # noqa: E402
from Heuristics import Heuristic  # noqa: E402
from agents.search import solo_view, team_astar  # noqa: E402


def new_game(n, seed=3):
    game = Game([Player() for _ in range(n)], log_game=False)
    game.setup(seed=seed)
    game.game_advance()  # to the first player's ACTIONS phase
    return game


def test_solo_view_skips_teammates():
    """After the agent's 4 actions in a 3-player game, the next state is the agent's own next turn, 3 turns later."""
    game = new_game(3)
    me, turn = game.current_player, game.current_turn
    state = solo_view(game, me)
    for _ in range(4):
        state = state.get_neighbors(skipDraws=True)[0][1]
    assert state.turn_phase == TurnPhase.ACTIONS and state.current_player == me and state.current_turn == turn + 3


def test_solo_view_plays_announced_moves():
    """A teammate's announced move is played on its turn; an illegal announced move is skipped."""
    game = new_game(2)
    me, turn = game.current_player, game.current_turn
    mate = 1 - me
    target = game.cities['atlanta'].neighbors[0]
    announced = {(mate, turn + 1): [('drive_ferry', {'target': 'tokyo'}), ('drive_ferry', {'target': target})]}
    state = solo_view(game, me, announced)
    for _ in range(4):
        state = state.get_neighbors(skipDraws=True)[0][1]
    assert state.current_player == me and state.current_turn == turn + 2
    assert state.players[mate].position == target, state.players[mate].position


def test_split_turn_counts_moves_not_discards():
    """A turn is 4 moves; a discard in between belongs to the turn but does not use up a move."""
    steps = [('drive_ferry', 1), ('discard', 2), ('treat_disease', 3), ('drive_ferry', 4), ('drive_ferry', 5), ('x', 6)]
    assert split_turn(steps, 4) == (steps[:5], steps[5:])
    assert split_turn(steps[:2], 4) == (steps[:2], [])


def test_shared_goal_heuristic():
    """No claims and every region: the stock heuristic. A cure claim by the player holding fewer cards of that color
    makes the state look worse (cards counted in the wrong hand); leaving a region to a teammate changes the score."""
    game = new_game(2)
    colors = game.commons['colors']
    for flags in ({'find_diseases': True}, {'find_rs': True}):
        assert shared_goal_heuristic(game, 0, {}, colors, **flags) == Heuristic.heuristic(game, **flags)
    c = max(colors, key=lambda c: abs(game.players[0].colors[c] - game.players[1].colors[c]))
    weaker = min((0, 1), key=lambda p: game.players[p].colors[c])
    assert shared_goal_heuristic(game, 0, {c: weaker}, colors) > Heuristic.heuristic(game)
    infected = next(c for c in colors if game.remaining_disease_cubes[c] < game.commons['number_cubes'])
    others = [x for x in colors if x != infected]
    assert shared_goal_heuristic(game, 0, {}, others, find_diseases=True) != Heuristic.heuristic(game, find_diseases=True)


def test_team_astar_keeps_every_players_steps():
    """The survive goal spans two turns, so a centralized plan holds steps for two different players."""
    game = new_game(2)
    heuristic, goal, _ = PlanningPlayer.goal_heuristic_chooser(game)
    path, _, _ = team_astar(game.copy(), goal, heuristic, expanded_limit=3500, skipDraws=False)
    assert {pid for pid, _ in path} == {0, 1}, path


if __name__ == '__main__':
    test_solo_view_skips_teammates()
    test_solo_view_plays_announced_moves()
    test_split_turn_counts_moves_not_discards()
    test_shared_goal_heuristic()
    test_team_astar_keeps_every_players_steps()
    print('agents self-checks passed')
