"""Run the experiment grid: coordination condition x skill tier x team size x epidemics x seeds, in parallel.

Writes one CSV row per game as soon as it finishes, so an interrupted run loses nothing: run the same command again
and games already in the CSV are skipped. Every game is also checked against the official rules (column violations).

Usage (from the repo root):
    python experiments/run.py --pilot                       # pilot: planning tier, 2 players, 4 epidemics, 20 seeds
    python experiments/run.py --conditions independent centralized --players 2 3 4 --epidemics 4 5 6 --seeds 100
    python experiments/run.py --summary-only --out experiments/results/pilot.csv
"""
import argparse
import csv
import itertools
import math
import os
import sys
import time
import traceback
from collections import defaultdict
from multiprocessing import Pool

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'verification'))
import repo_path  # noqa: E402,F401  (puts paindemic/ and the repo root on sys.path)
from agents import TEAMS, make_team  # noqa: E402
from record_game import play  # noqa: E402
from rules_check import check_game  # noqa: E402

MAX_OUTBREAKS = 8  # the game is lost at the 8th outbreak; the engine can count past it while finishing a step
FIELDS = ['condition', 'tier', 'players', 'epidemics', 'seed', 'result', 'won', 'cures', 'outbreaks', 'turns',
          'actions', 'action_efficiency', 'decisions', 'mean_decision_seconds', 'messages', 'violations', 'seconds',
          'error']


def action_efficiency(cures, actions):
    """Action efficiency, the project's one definition: cures discovered per 100 player actions
    (moves, treatments, card hand-overs, builds and cures; discards are not actions)."""
    return 100 * cures / actions if actions else 0.0


def play_one(job):
    """Play one game for job = (condition, tier, players, epidemics, seed) and return its CSV row (a dict).
    Errors are caught and reported in the row, so one failing game does not stop the run."""
    condition, tier, n, epidemics, seed = job
    row = dict(zip(FIELDS[:5], job))
    t0 = time.time()
    try:
        snaps, _ = play(make_team(condition, tier, n), epidemics, seed)
        last = snaps[-1]
        decisions = [s['last_action'] for s in snaps if s['last_action']]
        actions = sum(s['kind'] == 'action' for s in snaps)
        cures = sum(last['cures'].values())
        row.update(result=last['game_state'], won=int(last['game_state'] == 'WON'), cures=cures,
                   outbreaks=min(last['outbreaks'], MAX_OUTBREAKS), turns=last['game_turn'], actions=actions,
                   action_efficiency=round(action_efficiency(cures, actions), 3), decisions=len(decisions),
                   mean_decision_seconds=round(sum(d['seconds'] for d in decisions) / max(len(decisions), 1), 4),
                   messages=sum(len(s['messages']) for s in snaps), violations=len(check_game(snaps, epidemics)),
                   error='')
    except Exception:
        row.update(result='ERROR', error=traceback.format_exc().strip().splitlines()[-1])
    row['seconds'] = round(time.time() - t0, 1)
    return row


def wilson(wins, n, z=1.96):
    """95% Wilson score interval (low, high) for a win rate of wins/n."""
    if n == 0:
        return 0.0, 0.0
    p, d = wins / n, 1 + z * z / n
    center, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, center - half), min(1.0, center + half)


def summarize(path):
    """Print win rate (95% CI) and mean metrics per (condition, tier, players, epidemics) cell of a results CSV."""
    cells = defaultdict(list)
    with open(path, newline='') as f:
        for r in csv.DictReader(f):
            cells[r['condition'], r['tier'], r['players'], r['epidemics']].append(r)
    print(f'{"condition":<12} {"tier":<9} {"pl":>2} {"ep":>2} {"games":>5} {"win rate (95% CI)":>21} {"cures":>5} '
          f'{"outbr":>5} {"turns":>5} {"eff":>5} {"s/dec":>6} {"viol":>4} {"err":>3}')
    for key in sorted(cells):
        rows = [r for r in cells[key] if not r['error']]
        n, wins = len(rows), sum(int(r['won']) for r in rows)
        lo, hi = wilson(wins, n)

        def mean(col):
            return sum(float(r[col]) for r in rows) / n if n else float('nan')
        print(f'{key[0]:<12} {key[1]:<9} {key[2]:>2} {key[3]:>2} {n:>5} {f"{wins / max(n, 1):.0%} ({lo:.0%}-{hi:.0%})":>21} '
              f'{mean("cures"):>5.2f} {mean("outbreaks"):>5.2f} {mean("turns"):>5.1f} {mean("action_efficiency"):>5.2f} '
              f'{mean("mean_decision_seconds"):>6.3f} {sum(int(r["violations"]) for r in rows):>4} '
              f'{len(cells[key]) - n:>3}')


def main():
    conditions = sorted({c for c, _ in TEAMS})
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--conditions', nargs='+', choices=conditions, default=conditions)
    ap.add_argument('--tiers', nargs='+', choices=sorted({t for _, t in TEAMS}), default=['planning'])
    ap.add_argument('--players', nargs='+', type=int, choices=[2, 3, 4], default=[2, 3, 4])
    ap.add_argument('--epidemics', nargs='+', type=int, choices=[4, 5, 6], default=[4, 5, 6])
    ap.add_argument('--seeds', type=int, default=100, help='games per cell; seeds 1..N, the same for every condition')
    ap.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--out', default=os.path.join(ROOT, 'experiments', 'results', 'results.csv'))
    ap.add_argument('--pilot', action='store_true', help='planning tier, 2 players, 4 epidemics, 20 seeds, to pilot.csv')
    ap.add_argument('--summary-only', action='store_true', help='only print the summary of --out')
    args = ap.parse_args()
    if args.pilot:
        args.tiers, args.players, args.epidemics, args.seeds = ['planning'], [2], [4], 20
        if '--out' not in sys.argv:
            args.out = os.path.join(ROOT, 'experiments', 'results', 'pilot.csv')

    if not args.summary_only:
        done = set()
        if os.path.exists(args.out):
            with open(args.out, newline='') as f:
                done = {(r['condition'], r['tier'], int(r['players']), int(r['epidemics']), int(r['seed']))
                        for r in csv.DictReader(f) if not r['error']}
        jobs = [j for j in itertools.product(args.conditions, args.tiers, args.players, args.epidemics,
                                             range(1, args.seeds + 1)) if j[:2] in TEAMS and j not in done]
        print(f'{len(jobs)} games to play ({len(done)} already in {args.out}), {args.workers} workers')
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        new_file = not os.path.exists(args.out)
        t0 = time.time()
        with open(args.out, 'a', newline='') as f, Pool(args.workers) as pool:
            out = csv.DictWriter(f, FIELDS)
            if new_file:
                out.writeheader()
            for i, row in enumerate(pool.imap_unordered(play_one, jobs), 1):
                out.writerow(row)
                f.flush()
                print(f'[{i}/{len(jobs)} {time.time() - t0:.0f}s] {row["condition"]} {row["tier"]} {row["players"]}p '
                      f'{row["epidemics"]}ep seed {row["seed"]}: {row["result"]} {row["error"]}', flush=True)
    summarize(args.out)


if __name__ == '__main__':
    main()
