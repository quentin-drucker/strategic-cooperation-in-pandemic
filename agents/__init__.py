"""Our Pandemic agents, one team per (coordination condition, skill tier).

paindemic/ stays unmodified: these agents subclass or wrap its classes, and any engine function we had to change is
copied into this package and changed here. Importing this package puts paindemic/ and verification/ (for the
Blackboard) on sys.path.
"""
import os
import sys

for folder in ('paindemic', 'verification'):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', folder))

from Players import HeuristicPlayer, PlanningPlayer  # noqa: E402
from agents.planners import (CheapTalkPlanner, GoalSharingPlanner, IndependentPlanner, centralized_team,  # noqa: E402
                             decentralized_team, own_hand_chooser)

# (condition, skill tier) -> function that builds a team of n players. Only the coordination differs between the
# conditions of one tier: same engine, same search budget, same seeds.
TEAMS = {
    ('independent', 'rule'): lambda n: [HeuristicPlayer() for _ in range(n)],
    ('independent', 'planning'): lambda n: [IndependentPlanner() for _ in range(n)],
    ('decentralized', 'planning'): decentralized_team,
    ('cheap_talk', 'planning'): lambda n: decentralized_team(n, CheapTalkPlanner),  # talk without commitment
    ('goal_sharing', 'planning'): lambda n: decentralized_team(n, GoalSharingPlanner),  # claims, not moves
    ('centralized', 'planning'): centralized_team,
    ('centralized_own_hand', 'planning'): lambda n: centralized_team(n, own_hand_chooser),  # confound test
    ('implicit', 'planning'): lambda n: [PlanningPlayer() for _ in range(n)],  # stock PAIndemic planner
}


def make_team(condition, tier, n):
    """Return a list of n fresh players for one game of the given condition and skill tier."""
    if (condition, tier) not in TEAMS:
        raise ValueError(f'no team for condition={condition!r}, tier={tier!r}; have {sorted(TEAMS)}')
    return TEAMS[condition, tier](n)
