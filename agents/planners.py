"""Planning-tier agents for the three coordination conditions.

All use the stock PlanningPlayer machinery (A* + Monte Carlo rollouts over card draws, same budget) and differ only in
how teammates' upcoming turns are treated while planning:
- Independent: teammates do nothing (SoloView), and the goal chooser counts only the agent's own hand.
- Decentralized: like Independent, but each agent promises its next turn's moves on a shared Blackboard, keeps that
  promise unless it becomes impossible or a cure comes within reach, and the others plan with teammates playing
  those moves. CheapTalkPlanner announces the same way but never commits (talk without commitment).
  GoalSharingPlanner shares goals instead of moves: the cure color it collects and the disease region it covers.
- Centralized: one shared planner plans everyone's moves and each player follows that team plan.
"""
from functools import partial

from Game import Player, PlayerRole, TurnPhase
from Heuristics import Heuristic
from Players import PlanningPlayer
from agents.search import is_legal, plan, play_teammates, solo_view, team_astar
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

    def chooser(self, state):
        """(heuristic, goal test, goal name) to plan with from `state`."""
        return self.goal_heuristic_chooser(state)

    def get_plan_step(self, game):
        """Next (action, kwargs) of the agent's own plan; replans every turn and phase, like the stock planner."""
        if not self.plan or self.last_planning != game.current_turn or self.last_planning_phase != game.turn_phase:
            state = solo_view(game, game.current_player, self.announced(game))
            self.plan, self.my_plan_name = plan(state, self.chooser)
            self.last_planning, self.last_planning_phase = game.current_turn, game.turn_phase
        if not self.plan:
            raise RuntimeError(f'{self.playerrole.name} found no plan on turn {game.current_turn}')
        return self.plan.pop(0)


def describe(moves):
    """Moves in plain words for the message board, e.g. 'drive ferry chicago, treat disease blue'."""
    return ', '.join(a.replace('_', ' ') + ' ' + ' '.join(str(v).replace('_', ' ') for v in k.values()
                                                       if not isinstance(v, list)) for a, k in moves) or 'nothing'


def split_turn(steps, actions):
    """Split planned steps into (this turn's steps, the rest): the turn ends after `actions` moves (discards are
    not moves)."""
    done = 0
    for i, (action, _) in enumerate(steps):
        if action != Player.discard.__name__:
            done += 1
            if done == actions:
                return steps[:i + 1], steps[i + 1:]
    return steps, []


class DecentralizedPlanner(IndependentPlanner):
    """Plans its own moves only, with teammates playing the moves they promised on the shared board.

    At the start of each of its turns it plays the moves it promised for this turn, unless the promise broke: a move
    is no longer legal, or it was a "survive" plan and the agent can now go for a cure. Its planning call then goes to
    its next turn, and it posts that turn's moves as its new promise. Without a standing promise it plans this turn
    and the next, like IndependentPlanner, plays the first and promises the second.

    Unlike CentralPlanner, an epidemic or outbreak does not break a promise: a promise spans a whole round of turns,
    so in 4-player games nearly every promise would break and teammates could rely on none of them.
    """

    keeps_promises = True

    def __init__(self, board):
        super().__init__()
        self.board = board

    def announced(self, game):
        """{(pid, turn): moves} from the board; a later post for the same turn replaces an earlier one."""
        return {(p['pid'], p['for_turn']): p['moves'] for p in self.board.posts if p['for_turn'] >= game.current_turn}

    def kept_promise(self, game, announced):
        """(promised moves, planning copy of the game right after them) if this agent's promise for this turn still
        holds, else ([], None)."""
        me = game.current_player
        if not self.keeps_promises:
            return [], None
        post = next((p for p in reversed(self.board.posts) if p['pid'] == me and p['for_turn'] == game.current_turn), None)
        if not post or not post['moves']:
            return [], None
        if post['goal'] == 'survive' and self.goal_heuristic_chooser(game)[2] == 'discover_cure':
            return [], None
        state = solo_view(game, me, announced)
        for step in post['moves']:
            if state.turn_phase != TurnPhase.ACTIONS or not is_legal(state, step):
                return [], None
            state.do_action(*step)
        return post['moves'], state

    def start_turn(self, game):
        """Settle this turn's moves (the kept promise, topped up by planning) and post the next turn's promise."""
        me, announced = game.current_player, self.announced(game)
        promised, state = self.kept_promise(game, announced)
        if state is None:
            state = solo_view(game, me, announced)
        elif state.turn_phase == TurnPhase.DRAW:  # the promise used the whole turn: plan from my next turn
            play_teammates(state, me, announced)
        path, self.my_plan_name = [], 'survive'
        if state.current_player == me and state.turn_phase == TurnPhase.ACTIONS:
            path, self.my_plan_name = plan(state, self.goal_heuristic_chooser)
        self.plan, rest = split_turn(promised + path, game.actions)
        self.last_planning, self.last_planning_phase = game.current_turn, game.turn_phase
        next_moves = [s for s in rest if s[0] != self.discard.__name__][:4]
        for_turn = game.current_turn + len(game.players)
        self.board.post(game.current_turn, self.playerrole.name,
                        f'{"Keeping my promise" if promised else "New plan"}. Goal: {self.my_plan_name.replace("_", " ")}. '
                        f'This turn: {describe([s for s in self.plan if s[0] != self.discard.__name__])}. '
                        f'I promise for my next turn (turn {for_turn}): {describe(next_moves)}.',
                        pid=me, for_turn=for_turn, moves=next_moves, goal=self.my_plan_name)

    def request_action(self, game):
        """Return (action, kwargs) from this turn's plan, settling the turn and promising the next on its first action."""
        if game.turn_phase == TurnPhase.ACTIONS and game.actions == 4:
            self.start_turn(game)
        elif self.plan and not is_legal(game, self.plan[0]):
            self.plan = []  # e.g. a hand-off forced a discard that took a card I needed: replan the rest of the turn
        return self.get_plan_step(game)


def required_cards(player):
    """City cards of one color this player needs to discover a cure."""
    return 4 if player.playerrole == PlayerRole.SCIENTIST else 5


def disease_distance(game, player, colors):
    """The player's term of the stock heuristic's disease distance (paindemic/Heuristics.py:46-48), counting only
    cubes of `colors`: cubes where it stands plus distance-weighted cubes everywhere."""
    cities, dist = game.cities, game.distances[player.position]
    return sum(cities[player.position].disease_cubes[c] for c in colors) + sum(
        dist[name] * sum(city.disease_cubes[c] for c in colors) for name, city in cities.items())


def shared_goal_heuristic(game, me, cure_owner, regions, find_diseases=False, find_rs=False):
    """The stock Heuristic.heuristic with two terms changed by the team's claims:
    - cards: a color claimed for a cure counts only its claimant's hand (stock: the best hand of any player);
    - disease distance: player `me` counts only cubes of `regions`, the colors no teammate covers.
    With no claims and every color in `regions`, it equals the stock heuristic."""
    h = Heuristic.heuristic(game, find_diseases=find_diseases, find_rs=find_rs)
    for c, pid in cure_owner.items():
        if not game.cures[c]:
            owner = game.players[pid]
            best = min(abs(required_cards(p) - p.colors[c]) for p in game.players)
            h += Heuristic.wCards * (abs(required_cards(owner) - owner.colors[c]) - best)
    cubes = game.commons['number_cubes'] * len(game.commons['colors']) - sum(game.remaining_disease_cubes.values())
    if find_diseases and cubes > 0:
        player = game.players[me]
        h += Heuristic.wDistancesDiseases * (disease_distance(game, player, regions)
                                             - disease_distance(game, player, game.commons['colors'])) / cubes
    return h


class GoalSharingPlanner(IndependentPlanner):
    """Decentralized by goals: at the start of each turn the agent claims, on the shared board,
    - a cure color it collects cards for: its best uncured color, unless a teammate claimed it and holds at least
      as many of its cards;
    - a disease region (color) it covers: the one with the most cubes near it that no teammate covers.
    It plans its own moves with teammates idle, like IndependentPlanner, but scores states by the team's claims
    (shared_goal_heuristic), so handing cards to a color's claimant pays and teammates' regions are left to them."""

    def __init__(self, board):
        super().__init__()
        self.board = board
        self.cure_owner, self.regions = {}, None

    def claim(self, game):
        """Read teammates' latest claims, post this agent's own, and remember the team's claims for planning."""
        me = game.current_player
        latest = {p['pid']: p for p in self.board.posts}
        others = [p for pid, p in latest.items() if pid != me]
        hand, uncured = game.players[me].colors, [c for c in game.commons['colors'] if not game.cures[c]]
        rival = {p['cure']: game.players[p['pid']].colors[p['cure']] for p in others if p['cure']}
        options = [c for c in uncured if hand[c] > 0 and hand[c] > rival.get(c, -1)]
        cure = max(options, key=lambda c: hand[c]) if options else None
        self.regions = [c for c in game.commons['colors'] if c not in {p['region'] for p in others}]
        dist = game.distances[game.players[me].position]
        region = max(self.regions, key=lambda c: sum(city.disease_cubes[c] / (1 + dist[name])
                                                     for name, city in game.cities.items()))
        self.cure_owner = {p['cure']: p['pid'] for p in others if p['cure'] and p['cure'] != cure}
        if cure:
            self.cure_owner[cure] = me
        self.board.post(game.current_turn, self.playerrole.name,
                        (f'I collect {cure} cards for its cure. ' if cure else 'I am not collecting for a cure. ')
                        + f'I cover the {region} region.', pid=me, cure=cure, region=region)

    def chooser(self, state):
        """IndependentPlanner's goals, scored with the team's claims."""
        heuristic, goal, name = self.goal_heuristic_chooser(state)
        regions = self.regions or state.commons['colors']
        return partial(shared_goal_heuristic, me=state.current_player, cure_owner=self.cure_owner, regions=regions,
                       **heuristic.keywords), goal, name

    def request_action(self, game):
        """Return (action, kwargs) from the plan, posting this turn's claims on the turn's first action."""
        if game.turn_phase == TurnPhase.ACTIONS and game.actions == 4:
            self.claim(game)
        return self.get_plan_step(game)


class CheapTalkPlanner(DecentralizedPlanner):
    """Announces its next turn's moves like DecentralizedPlanner but replans from scratch every turn, so its
    announcements are not commitments (talk without commitment: only about 58% of announced moves get played)."""

    keeps_promises = False


def decentralized_team(n, cls=DecentralizedPlanner):
    """n DecentralizedPlanners (or `cls`) sharing one fresh Blackboard."""
    board = Blackboard()
    return [cls(board) for _ in range(n)]


def own_hand_chooser(game):
    """PlanningPlayer.goal_heuristic_chooser without counting on teammates: it goes for a cure only when the player to
    move already holds one, as IndependentPlanner does; otherwise the stock two-turn "survive" goal. Used to test
    whether Centralized's edge comes from that cure rule rather than from planning for the whole team."""
    heuristic, goal, name = IndependentPlanner.goal_heuristic_chooser(game)
    if name == 'survive':
        heuristic = partial(Heuristic.heuristic, find_diseases=True)
        goal = partial(PlanningPlayer.goal_get_2_next, turn=game.current_turn + 2)
    return heuristic, goal, name


class CentralPlanner:
    """Centralized condition: one plan for the whole team, kept here and shared by every CentralizedPlayer.
    (The engine copies Player objects on every action, so shared state cannot live on the players.)

    The team follows the plan until it breaks, then the planner replans from the current state. It breaks when:
    - it runs out, or its next step is not for the player to move or is no longer legal;
    - an epidemic or an outbreak has happened since it was made (plans ignore draws and infections);
    - it only aims to survive, but a draw now lets the player to move go for a cure.
    """

    def __init__(self, chooser=PlanningPlayer.goal_heuristic_chooser):
        self.chooser = chooser  # (heuristic, goal test, goal name) for a planning state
        self.plan = []  # [(pid, (action, kwargs)), ...]
        self.goal = None
        self.made_at = None  # (epidemics, outbreaks) when the plan was made
        self.plans_made = 0

    def broken(self, game):
        """True if the team plan can no longer be followed from `game` (see the class docstring)."""
        if not self.plan:
            return True
        pid, step = self.plan[0]
        if pid != game.current_player or not is_legal(game, step):
            return True
        if (game.infection_counter, game.outbreak_counter) != self.made_at:
            return True
        return self.goal == 'survive' and self.chooser(game)[2] == 'discover_cure'

    def next_step(self, game):
        """The (action, kwargs) the player to move should take, replanning first if the plan broke."""
        if self.broken(game):
            self.plan, self.goal = plan(game.copy(randomize=True), self.chooser, team_astar)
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


def centralized_team(n, chooser=PlanningPlayer.goal_heuristic_chooser):
    """n CentralizedPlayers sharing one fresh CentralPlanner that picks goals with `chooser`."""
    planner = CentralPlanner(chooser)
    return [CentralizedPlayer(planner) for _ in range(n)]
