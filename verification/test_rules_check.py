"""Proves rules_check catches rule breaks: corrupt a clean recorded game and expect violations.
Run: python test_rules_check.py"""
import copy

import repo_path  # noqa: F401
from Players import HeuristicPlayer  # noqa: E402
from record_game import play  # noqa: E402
from rules_check import check_game  # noqa: E402


def first(snaps, pred):
    """Return the index of the first snapshot that satisfies pred."""
    return next(i for i, s in enumerate(snaps) if pred(s))


def corrupted(snaps, i, mutate):
    """Apply `mutate` to snapshot i of a copy of the game and return the violations the checker finds."""
    bad = copy.deepcopy(snaps)
    mutate(bad[i])
    return check_game(bad, 4)


snaps, _ = play([HeuristicPlayer() for _ in range(4)], 4, seed=3)
assert check_game(snaps, 4) == [], 'clean game should pass'

drive = first(snaps, lambda s: s['last_action'] and s['last_action']['action'] == 'drive_ferry')
infect = first(snaps, lambda s: s['kind'] == 'infect')
draw = first(snaps, lambda s: s['kind'] == 'draw')
cases = {
    'cube appears from nowhere': (infect, lambda s: s['cities']['lima']['disease_cubes'].update(yellow=3)),
    'pawn teleports on a drive': (drive, lambda s: s['players']['p%d' % s['last_action']['player']].update(location='sydney')),
    'infection rate ignores the track': (infect, lambda s: s.update(infection_rate=4)),
    'player keeps an extra card': (draw, lambda s: s['players']['p%d' % s['current_player']]['cards'].append('lima')),
    'outbreak count not a loss': (infect, lambda s: s.update(outbreaks=8)),
}
for name, (i, mutate) in cases.items():
    assert corrupted(snaps, i, mutate), f'checker missed: {name}'
print(f'ok: clean game passes, all {len(cases)} corrupted versions are caught')
