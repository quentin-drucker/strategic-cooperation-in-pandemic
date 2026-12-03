"""Planning-tier agents for the Independent and Centralized coordination conditions.

Both use the stock PlanningPlayer machinery (A* + Monte Carlo rollouts over card draws, same budget) and differ from
it only in how teammates' upcoming turns are treated while planning:
- Independent: teammates do nothing (SoloView), and the goal chooser counts only the agent's own hand.
- Centralized: one shared planner plans everyone's moves and each player follows that team plan.
"""
from functools import partial

from Game import Player, PlayerRole
from Heuristics import Heuristic
from Players import PlanningPlayer
from agents.search import plan, solo_view, team_astar


class IndependentPlanner(PlanningPlayer):
    """Plans only its own moves, as if teammates will do nothing; exchanges no messages."""

    @staticmethod
    def goal_turn_over(game, turn):
        """Goal test: turn `turn` is over. Teammates' turns are skipped, so this lands on the agent's next turn."""
        return game.current_turn > turn

    @classmethod
    def goal_heuristic_chooser(cls, game):
        """Like PlanningPlayer.goal_heuristic_chooser, but aims for a cure only when the agent's own hand holds one
        (the stock version also counts on a nearby teammate coming over to hand a card).
        Returns (heuristic, goal test, goal name)."""
        player = game.players[game.current_player]
        required = 4 + (player.playerrole != PlayerRole.SCIENTIST)
        # Same as stock: an already-cured color still counts, so all conditions share that quirk.
        if any(n >= required for n in player.colors.values()):
            return (partial(Heuristic.heuristic, find_rs=True),
                    partial(cls.goal_discover_cure, n_cures=sum(game.cures.values()) + 1), 'discover_cure')
        return (partial(Heuristic.heuristic, find_diseases=True),
                partial(cls.goal_turn_over, turn=game.current_turn), 'survive')

    def get_plan_step(self, game):
        """Next (action, kwargs) of the agent's own plan; replans every turn and phase, like the stock planner."""
        if not self.plan or self.last_planning != game.current_turn or self.last_planning_phase != game.turn_phase:
            self.plan, self.my_plan_name = plan(solo_view(game, game.current_player), self.goal_heuristic_chooser)
            self.last_planning, self.last_planning_phase = game.current_turn, game.turn_phase
        if not self.plan:
            raise RuntimeError(f'{self.playerrole.name} found no plan on turn {game.current_turn}')
        return self.plan.pop(0)


class CentralPlanner:
    """Centralized condition: one plan for the whole team, kept here and shared by every CentralizedPlayer.
    (The engine copies Player objects on every action, so shared state cannot live on the players.)

    The team follows the plan until it breaks, then the planner replans from the current state. It breaks when:
    - it runs out, or its next step is not for the player to move or is no longer legal;
    - an epidemic or an outbreak has happened since it was made (plans ignore draws and infections);
    - it only aims to survive, but a draw now lets the player to move go for a cure.
    """

    def __init__(self):
        self.plan = []  # [(pid, (action, kwargs)), ...]
        self.goal = None
        self.made_at = None  # (epidemics, outbreaks) when the plan was made
        self.plans_made = 0

    def broken(self, game):
        """True if the team plan can no longer be followed from `game` (see the class docstring)."""
        if not self.plan:
            return True
        pid, (action, kwargs) = self.plan[0]
        if pid != game.current_player or kwargs not in game.players[pid].available_actions(game).get(action, []):
            return True
        if (game.infection_counter, game.outbreak_counter) != self.made_at:
            return True
        return self.goal == 'survive' and PlanningPlayer.goal_heuristic_chooser(game)[2] == 'discover_cure'

    def next_step(self, game):
        """The (action, kwargs) the player to move should take, replanning first if the plan broke."""
        if self.broken(game):
            self.plan, self.goal = plan(game.copy(randomize=True), PlanningPlayer.goal_heuristic_chooser, team_astar)
            self.made_at = (game.infection_counter, game.outbreak_counter)
            self.plans_made += 1
            if not self.plan:
                raise RuntimeError(f'central planner found no plan on turn {game.current_turn}')
        return self.plan.pop(0)[1]


class CentralizedPlayer(Player):
    """Takes its moves from the team's CentralPlanner instead of choosing them itself."""

    def __init__(self, planner):
        super().__init__()
        self.planner = planner

    def request_action(self, game):
        """Return (action, kwargs) from the team plan."""
        return self.planner.next_step(game)

    def request_discard(self, game):
        """Return the name of the card the team plan discards."""
        return self.planner.next_step(game)[1]['discard']


def centralized_team(n):
    """n CentralizedPlayers sharing one fresh CentralPlanner."""
    planner = CentralPlanner()
    return [CentralizedPlayer(planner) for _ in range(n)]
