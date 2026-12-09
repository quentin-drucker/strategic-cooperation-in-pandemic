"""Search pieces shared by our planning agents.

- plan(): one planning call with the stock PlanningPlayer budget, so every condition searches equally hard.
- SoloView: a planning copy of the game in which teammates play only the moves they announced: none at all in the
  Independent condition, their posted plans in the Decentralized condition.
- team_astar(): PAIndemic's A* (paindemic/Pathfinding.py) copied, changed to keep every player's steps (Centralized).
"""
import time

from Game import Game, TurnPhase
from MCTSModeling import MCTSModeling
from Pathfinding import Astar, default_heuristic, default_mcts

# Stock PlanningPlayer budget per planning call (paindemic/Players.py:97-99); every condition uses the same.
EXPANDED_LIMIT = 3500
ROLLOUTS = 100


def plan(state, chooser, astar=Astar):
    """Search from `state` toward the goal `chooser` picks; returns (path, goal name).

    chooser(state) -> (heuristic, goal test, goal name), like PlanningPlayer.goal_heuristic_chooser.
    Plans ignore card draws (skipDraws=True); the Monte Carlo rollouts estimate their effect instead.
    """
    mcts = MCTSModeling(initial_state=state, rollouts=ROLLOUTS)
    heuristic, goal, name = chooser(state)
    path, _, _ = astar(state, heuristic=heuristic, is_goal=goal, mcts_evaluation=mcts.predict,
                       timeout=None, expanded_limit=EXPANDED_LIMIT, skipDraws=True)
    return path, name


class SoloView(Game):
    """A game copy in which only player `self.me` searches over moves. On a teammate's turn, that teammate plays the
    moves announced for it, `self.announced[(pid, turn)]`, skipping any that are no longer legal, and the rest of the
    turn passes (draws and infections are skipped anyway while planning). Copies made by the search keep this class."""

    def get_neighbors(self, skipDraws=False):
        """Like Game.get_neighbors, but a state that lands on a teammate's turn plays it out and moves on, so the
        search only ever branches on `me`'s moves."""
        assert skipDraws, 'teammates are skipped without their draws and infections, so ours must be skipped too'
        result = super().get_neighbors(skipDraws)
        for _, g, _ in result:
            if g.current_player != self.me:
                play_teammates(g, self.me, self.announced)
        return result


def is_legal(game, step):
    """True if step = (action, kwargs) is a legal move for the player to move in `game`."""
    action, kwargs = step
    return kwargs in game.players[game.current_player].available_actions(game).get(action, [])


def play_teammates(g, me, announced):
    """Advance planning copy `g` (at a teammate's turn, or at the end of `me`'s turn) to `me`'s next turn: each
    teammate on the way plays the moves `announced` for it, skipping any no longer legal, and the rest of its turn
    passes without draws or infections. Stops early if the game ends or someone must discard."""
    while g.turn_phase in (TurnPhase.ACTIONS, TurnPhase.DRAW) and not (
            g.current_player == me and g.turn_phase == TurnPhase.ACTIONS):
        if g.turn_phase == TurnPhase.ACTIONS:
            for step in announced.get((g.current_player, g.current_turn), ()):
                if g.turn_phase != TurnPhase.ACTIONS:
                    break
                if is_legal(g, step):
                    g.do_action(*step)
            if g.turn_phase not in (TurnPhase.ACTIONS, TurnPhase.DRAW):
                break  # the game was won, or someone must discard: a decision the search makes
        g.current_player = (g.current_player + 1) % len(g.players)
        g.current_turn += 1
        g.turn_phase = TurnPhase.NEW
        g.start_turn()
    g.id = hash(g.get_id())


def solo_view(game, me, announced=None):
    """Planning copy of `game` (unknown decks reshuffled, as the stock planner does) where only player `me` chooses
    moves and teammates play `announced` = {(pid, turn): [(action, kwargs), ...]} (nothing if None)."""
    state = game.copy(randomize=True)
    state.__class__, state.me, state.announced = SoloView, me, announced or {}
    return state


def team_astar(start_state, is_goal, heuristic=default_heuristic, mcts_evaluation=default_mcts, timeout=20,
               expanded_limit=None, skipDraws=True):
    """PAIndemic's Astar (paindemic/Pathfinding.py:16), unchanged except for one thing: the returned path keeps
    every player's steps as (pid, (action, kwargs)), where the stock version drops teammates' steps (its line 78).
    See the stock docstring for the arguments and the (path, distance, counters) result."""
    if timeout is None:
        timeout = 115516800
    if expanded_limit is None:
        expanded_limit = 1401946112
    visited_cnt = 0
    expanded_cnt = 0
    duplicated_cnt = 0
    improved_cnt = 0
    visited = set()
    visited_goals = set()
    item = [start_state, 0, 0, []]
    frontier = [item]
    frontier_dic = {start_state.id: item}
    minimum_found = 999999999
    default_path = []
    previous_goal = 0
    start_time = time.time()
    while frontier and (time.time() - start_time) < timeout and expanded_cnt < expanded_limit:
        current_state, current_dist, h, path = frontier[0]
        if is_goal(current_state):
            if not skipDraws or current_state.id in visited_goals or start_state.turn_phase == TurnPhase.DISCARD:
                return path, current_dist, (visited_cnt, expanded_cnt, duplicated_cnt, improved_cnt)
            else:
                draws_h = mcts_evaluation(current_state)
                item = frontier_dic[current_state.id]
                item[2] = h + draws_h
                if not visited_goals or item[2] < previous_goal:
                    default_path = path
                    previous_goal = item[2]
                visited_goals.add(current_state.id)
                frontier.sort(key=lambda x: x[1] + x[2])
                continue
        else:
            del frontier_dic[current_state.id]
            frontier = frontier[1:]
        neighbors = current_state.get_neighbors(skipDraws)
        visited.add(current_state.id)
        expanded_cnt += 1
        for neighbor in neighbors:
            new_state = neighbor[1]
            nid = new_state.id
            new_path = path + [(current_state.current_player, neighbor[0])]  # the change: keep everyone's steps
            if nid not in visited:
                visited_cnt += 1
                h = heuristic(new_state)
                cost = current_dist + neighbor[2]
                item = frontier_dic.get(nid)
                if item is not None:
                    old_cost = item[1] + item[2]
                    duplicated_cnt += 1
                    if old_cost > cost + h:
                        item[0], item[1], item[2], item[3] = new_state, cost, h, new_path
                        improved_cnt += 1
                else:
                    item = [new_state, cost, h, new_path]
                    frontier.append(item)
                    frontier_dic[new_state.id] = item
                if (cost + h) < minimum_found:
                    minimum_found = cost + h
        if frontier and minimum_found <= (frontier[0][1] + frontier[0][2]):
            frontier.sort(key=lambda x: x[1] + x[2])
            minimum_found = 9999999999
        if frontier and not visited_goals and len(frontier[0][3]) > len(default_path):
            _, _, _, default_path = frontier[0]
    return default_path, None, (visited_cnt, expanded_cnt, duplicated_cnt, improved_cnt)
