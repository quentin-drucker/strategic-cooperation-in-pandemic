"""Smallest proof that PAIndemic agents can talk to each other.

The engine only ever calls request_action(game) / request_discard(game) on the player whose turn it is, so any
object handed to every agent's constructor works as a communication channel. Here that object is a Blackboard.

TalkingPlanner = PAIndemic's PlanningPlayer + communication: at the start of its turn it reads what teammates
posted since its own last turn, then posts its goal and planned moves. It does NOT yet change its decisions
based on what it reads; making it do so (claiming a cure color, arranging a card hand-off) is the research.

Gotcha: the engine shallow-copies Player objects on every action (copy.copy in Game.do_action), so keep shared
state in an object all agents reference (like this board), never in a list of the original player objects.
"""
from Players import PlanningPlayer


class Blackboard:
    """Append-only message list every agent can read."""

    def __init__(self):
        self.posts = []
        self._shown = 0  # how many posts the replay recorder has already collected

    def post(self, turn, role, text, **data):
        """Add a message; `data` holds machine-readable extras (e.g. planned moves) next to the text."""
        self.posts.append({'turn': turn, 'role': role, 'text': text, **data})

    def take_new(self):
        """Posts made since the last call; used by the replay recorder, not by agents."""
        new, self._shown = self.posts[self._shown:], len(self.posts)
        return new


class TalkingPlanner(PlanningPlayer):
    def __init__(self, board):
        super().__init__()
        self.board = board
        self.read_upto = 0

    def request_action(self, game):
        action, kwargs = super().request_action(game)
        if game.actions == 4:  # first action of my turn: read, then announce
            news = [p for p in self.board.posts[self.read_upto:] if p['role'] != self.playerrole.name]
            self.read_upto = len(self.board.posts)
            upcoming = [(action, kwargs)] + self.plan[:3]
            moves = ', '.join(a.replace('_', ' ') + ' ' + ' '.join(str(v).replace('_', ' ') for v in k.values() if not isinstance(v, list))
                              for a, k in upcoming)
            self.board.post(game.current_turn, self.playerrole.name,
                            f'Read {len(news)} teammate message(s). Goal: {self.my_plan_name.replace("_", " ")}. Plan this turn: {moves}.')
        return action, kwargs
