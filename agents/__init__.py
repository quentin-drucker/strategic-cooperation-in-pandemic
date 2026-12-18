"""Our Pandemic agents: the three teams we compare.

paindemic/ stays unmodified: these agents subclass or wrap its classes, and any engine function we had to change is
copied into this package and changed here. Importing this package puts paindemic/ on sys.path.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'paindemic'))

from agents.planners import IndependentPlayer, PAIndemicPlayer, centralized_team  # noqa: E402

# team -> function that builds a team of n players. Same engine and seeds. Each player gets one quarter of
# PAIndemic's published search; Centralized spends all n quarters in its one search.
TEAMS = {
    'paindemic': lambda n: [PAIndemicPlayer() for _ in range(n)],
    'independent': lambda n: [IndependentPlayer() for _ in range(n)],
    'centralized': centralized_team,
}


def make_team(team, n):
    """Return a list of n fresh players for one game of the given team."""
    if team not in TEAMS:
        raise ValueError(f'no team {team!r}; have {sorted(TEAMS)}')
    return TEAMS[team](n)
