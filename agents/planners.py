"""Planning-tier agents for the three coordination conditions.

All use the stock PlanningPlayer machinery (A* + Monte Carlo rollouts over card draws, same budget) and differ only in
how teammates' upcoming turns are treated while planning:
- Independent: teammates do nothing (SoloView), and the goal chooser counts only the agent's own hand.
- Decentralized: like Independent, but each agent posts its next turn's moves on a shared Blackboard, and the others
  plan with teammates playing those moves.
- Centralized: one shared planner plans everyone's moves and each player follows that team plan.
"""
from functools import partial

from Game import Player, PlayerRole, TurnPhase
from Heuristics import Heuristic
from Players import PlanningPlayer
from agents.search import plan, solo_view, team_astar
from talking_agents import Blackboard


class IndependentPlanner(PlanningPlayer):
    """Plans only its own moves, as if teammates will do nothing; exchanges no messages.
    Like the stock planner's "survive" goal, a plan looks two of the agent's own turns ahead."""

    @staticmethod
    def goal_turn_over(game, turn):
        """Goal test: turn `turn` is over."""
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
        # this turn and the agent's next one, which is len(players) turns later
        return (partial(Heuristic.heuristic, find_diseases=True),
                partial(cls.goal_turn_over, turn=game.current_turn + len(game.players)), 'survive')

    def announced(self, game):
        """Moves teammates will play while this agent plans: none, for an independent agent."""
        return None

    def get_plan_step(self, game):
        """Next (action, kwargs) of the agent's own plan; replans every turn and phase, like the stock planner."""
        if not self.plan or self.last_planning != game.current_turn or self.last_planning_phase != game.turn_phase:
            state = solo_view(game, game.current_player, self.announced(game))
            self.plan, self.my_plan_name = plan(state, self.goal_heuristic_chooser)
            self.last_planning, self.last_planning_phase = game.current_turn, game.turn_phase
        if not self.plan:
            raise RuntimeError(f'{self.playerrole.name} found no plan on turn {game.current_turn}')
        return self.plan.pop(0)


def describe(moves):
    """Moves in plain words for the message board, e.g. 'drive ferry chicago, treat disease blue'."""
    return ', '.join(a.replace('_', ' ') + ' ' + ' '.join(str(v).replace('_', ' ') for v in k.values()
                                                       if not isinstance(v, list)) for a, k in moves) or 'nothing'


class DecentralizedPlanner(IndependentPlanner):
    """Plans its own moves only, but with teammates playing the moves they announced on the shared board.
    At the start of each of its turns it posts its goal and the moves it plans for its next turn."""

    def __init__(self, board):
        super().__init__()
        self.board = board

    def announced(self, game):
        """{(pid, turn): moves} from the board; a later post for the same turn replaces an earlier one."""
        return {(p['pid'], p['for_turn']): p['moves'] for p in self.board.posts if p['for_turn'] > game.current_turn}

    def request_action(self, game):
        """Return (action, kwargs) from the plan; on the turn's first action, also announce the next turn's moves."""
        step = self.get_plan_step(game)
        if game.turn_phase == TurnPhase.ACTIONS and game.actions == 4:  # always a fresh plan at a turn's start
            moves = [s for s in [step] + self.plan if s[0] != self.discard.__name__]
            for_turn = game.current_turn + len(game.players)
            self.board.post(game.current_turn, self.playerrole.name,
                            f'Goal: {self.my_plan_name.replace("_", " ")}. This turn: {describe(moves[:4])}. '
                            f'Next turn (turn {for_turn}): {describe(moves[4:8])}.',
                            pid=game.current_player, for_turn=for_turn, moves=moves[4:8])
        return step


def decentralized_team(n):
    """n DecentralizedPlanners sharing one fresh Blackboard."""
    board = Blackboard()
    return [DecentralizedPlanner(board) for _ in range(n)]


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
