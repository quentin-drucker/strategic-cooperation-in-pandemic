"""The three teams. All three use PAIndemic's planner unchanged: same goals, same position score, same cure rule.
They differ in whose moves a plan covers, and in how the search budget is divided:

- PAIndemic original: each player plans the whole team's moves, plays only its own, and spends one player's budget.
- Independent: each player plans only its own moves, as if its teammates will do nothing, on one player's budget.
- Centralized: one planner plans the whole team's moves and every player follows that plan. Its one search spends
  every seat's budget, so a team of four searches as wide as PAIndemic's original published settings.
"""
from functools import partial

from Game import Player, PlayerRole
from Heuristics import Heuristic
from Pathfinding import Astar
from Players import PlanningPlayer
from agents.search import is_legal, plan, solo_view, team_astar


class PAIndemicPlayer(PlanningPlayer):
    """Stock PlanningPlayer. The only difference from paindemic/Players.py is the per-player search budget:
    the goal chooser, the search, and the habit of replanning every turn are unchanged."""

    def get_plan_step(self, game):
        """Return the next (action, kwargs) of the player's team plan, replanning at the start of each turn or phase."""
        if not self.plan or self.last_planning != game.current_turn or self.last_planning_phase != game.turn_phase:
            initial_state = game.copy(randomize=True)
            self.plan, self.my_plan_name = plan(initial_state, PlanningPlayer.goal_heuristic_chooser, Astar)
            self.last_planning = game.current_turn
            self.last_planning_phase = game.turn_phase
        if not self.plan:
            print("Error making plan")
            return None
        step = self.plan.pop(0)
        return step[0], step[1]


class IndependentPlayer(PlanningPlayer):
    """Plans only its own moves, with teammates idle. Like the stock "survive" goal, a plan looks ahead to the end of
    the player's own next turn; unlike the stock goal chooser, it goes for a cure only when its own hand holds one."""

    @staticmethod
    def goal_turn_over(game, turn):
        """Goal test for the survive plan: True once the game has moved past the given turn."""
        return game.current_turn > turn

    @classmethod
    def chooser(cls, game):
        """(heuristic, goal test, goal name) for the player to move in `game`."""
        player = game.players[game.current_player]
        required = 4 if player.playerrole == PlayerRole.SCIENTIST else 5
        # As in the stock chooser, an already-cured color still counts.
        if any(n >= required for n in player.colors.values()):
            return (partial(Heuristic.heuristic, find_rs=True),
                    partial(cls.goal_discover_cure, n_cures=sum(game.cures.values()) + 1), 'discover_cure')
        return (partial(Heuristic.heuristic, find_diseases=True),
                partial(cls.goal_turn_over, turn=game.current_turn + len(game.players)), 'survive')

    def get_plan_step(self, game):
        """Next (action, kwargs) of the player's own plan; replans every turn and phase, like the stock planner."""
        if not self.plan or self.last_planning != game.current_turn or self.last_planning_phase != game.turn_phase:
            self.plan, self.my_plan_name = plan(solo_view(game, game.current_player), self.chooser)
            self.last_planning, self.last_planning_phase = game.current_turn, game.turn_phase
        if not self.plan:
            raise RuntimeError(f'{self.playerrole.name} found no plan on turn {game.current_turn}')
        return self.plan.pop(0)


class CentralPlanner:
    """One plan for the whole team, shared by every CentralizedPlayer. (The engine copies Player objects on every
    action, so shared state cannot live on the players.)

    The team follows the plan until it breaks, then the planner replans from the current state. It breaks when:
    - it runs out, or its next step is not for the player to move or is no longer legal;
    - an epidemic or an outbreak has happened since it was made (plans ignore draws and infections);
    - it only aims to survive, but a draw now lets the player to move go for a cure.
    """

    def __init__(self):
        """Start with no plan, so the first request for a step triggers planning."""
        self.plan = []  # [(pid, (action, kwargs)), ...]
        self.goal = None
        self.made_at = None  # (epidemics, outbreaks) when the plan was made

    def broken(self, game):
        """True if the current plan can no longer be followed and the team must replan (see the class docstring)."""
        if not self.plan:
            return True
        pid, step = self.plan[0]
        if pid != game.current_player or not is_legal(game, step):
            return True
        if (game.infection_counter, game.outbreak_counter) != self.made_at:
            return True
        return self.goal == 'survive' and PlanningPlayer.goal_heuristic_chooser(game)[2] == 'discover_cure'

    def next_step(self, game):
        """The (action, kwargs) the player to move should take, replanning first if the plan broke."""
        if self.broken(game):
            self.plan, self.goal = plan(game.copy(randomize=True), PlanningPlayer.goal_heuristic_chooser, team_astar,
                                        seats=len(game.players))
            self.made_at = (game.infection_counter, game.outbreak_counter)
            if not self.plan:
                raise RuntimeError(f'central planner found no plan on turn {game.current_turn}')
        return self.plan.pop(0)[1]


class CentralizedPlayer(Player):
    """Takes its moves from the team's CentralPlanner instead of choosing them itself."""

    def __init__(self, planner):
        """Store the CentralPlanner shared by the whole team."""
        super().__init__()
        self.planner = planner

    def request_action(self, game):
        """Return the next (action, kwargs) from the shared team plan."""
        return self.planner.next_step(game)

    def request_discard(self, game):
        """Return the card the shared plan discards when this player is over the hand limit."""
        return self.planner.next_step(game)[1]['discard']


def centralized_team(n):
    """n CentralizedPlayers sharing one fresh CentralPlanner."""
    planner = CentralPlanner()
    return [CentralizedPlayer(planner) for _ in range(n)]
