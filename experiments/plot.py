"""Chart the experiment results: win rate with 95% intervals by team and team size, at one epidemic level.

Usage (from the repo root):
    python experiments/plot.py                                   # results.csv, 4 epidemics -> win_rate_4ep.png
    python experiments/plot.py --csv experiments/results/results.csv --epidemics 5 --title "..."
Needs matplotlib (pip install matplotlib).
"""
import argparse
import csv
import os
from collections import defaultdict

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

from run import ROOT, wilson  # noqa: E402

# (condition, tier) -> legend name and color; fixed order and colors (colorblind-checked palette), never cycled
TEAMS = [
    (('independent', 'rule'), 'Rule-based, independent', '#257de0'),
    (('independent', 'planning'), 'Planning, independent', '#f47230'),
    (('decentralized', 'planning'), 'Planning, decentralized', '#00b894'),
    (('centralized', 'planning'), 'Planning, centralized', '#f2a600'),
    (('implicit', 'planning'), 'Planning, PAIndemic original', '#ee7fac'),
    (('cheap_talk', 'planning'), 'Planning, talk without commitment', '#008a17'),
    (('goal_sharing', 'planning'), 'Planning, goal sharing', '#6a4ce2'),
]
TEXT, MUTED, GRID = '#191919', '#666666', '#e6e6e6'


def load(path, epidemics):
    """{(condition, tier, players): [won, ...]} for finished games at the given epidemic level."""
    cells = defaultdict(list)
    with open(path, newline='') as f:
        for r in csv.DictReader(f):
            if not r['error'] and int(r['epidemics']) == epidemics:
                cells[r['condition'], r['tier'], int(r['players'])].append(int(r['won']))
    return cells


def plot(cells, out, title, epidemics):
    """Draw win rate (dot) and its 95% Wilson interval (whisker) per team, grouped by team size; save a PNG."""
    sizes = sorted({k[2] for k in cells})
    teams = [t for t in TEAMS if any((*t[0], n) in cells for n in sizes)]
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=200)
    width = 0.8 / len(teams)
    for i, ((cond, tier), name, color) in enumerate(teams):
        for g, n in enumerate(sizes):
            games = cells.get((cond, tier, n))
            if not games:
                continue
            x, rate = g + (i - (len(teams) - 1) / 2) * width, sum(games) / len(games)
            lo, hi = wilson(sum(games), len(games))
            ax.plot([x, x], [lo * 100, hi * 100], color=color, lw=2, solid_capstyle='round', zorder=2)
            ax.scatter([x], [rate * 100], s=70, color=color, edgecolors='white', linewidths=2, zorder=3,
                       label=name if g == 0 else None)
            if n == sizes[-1]:  # direct labels on the largest teams only: the headline group
                ax.annotate(f'{rate:.0%}', (x, hi * 100), xytext=(0, 4), textcoords='offset points',
                            ha='center', va='bottom', fontsize=9, color=TEXT)
    deals = max(len(v) for v in cells.values())
    ax.set_xticks(range(len(sizes)), [f'{n} players' for n in sizes], fontsize=11, color=TEXT)
    ax.set_xlim(-0.5, len(sizes) - 0.5)
    ax.set_ylim(0, 100)
    ax.set_ylabel('Games won (%)', fontsize=11, color=TEXT)
    ax.yaxis.grid(True, color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, length=0)
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.spines['bottom'].set_color(MUTED)
    fig.suptitle(title, x=0.06, ha='left', fontsize=15, fontweight='bold', color=TEXT)
    ax.set_title(f'Same {deals} shuffled deals for every team, {epidemics} epidemic cards. '
                 'Dot: win rate. Line: 95% confidence interval.', loc='left', fontsize=10, color=MUTED, pad=10)
    ax.legend(loc='upper right', frameon=False, fontsize=9.5, labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig(out, facecolor='white')
    print(f'chart: {out}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--csv', default=os.path.join(ROOT, 'experiments', 'results', 'results.csv'))
    ap.add_argument('--epidemics', type=int, default=4)
    ap.add_argument('--title', default='Win rate by team and team size')
    ap.add_argument('--out', help='PNG path (default: next to the CSV, win_rate_<epidemics>ep.png)')
    args = ap.parse_args()
    out = args.out or os.path.join(os.path.dirname(args.csv), f'win_rate_{args.epidemics}ep.png')
    plot(load(args.csv, args.epidemics), out, args.title, args.epidemics)


if __name__ == '__main__':
    main()
