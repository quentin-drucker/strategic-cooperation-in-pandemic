"""Assemble the project website into _site/, ready to publish or preview.

Pages, styles, scripts and fonts live in site/. Everything the pages show as data is built here from the
project's own files, so the site never drifts from the experiments:
- experiments/results/results.csv  -> data/results.json  (per-team summaries, Wilson intervals, paired tests)
- paindemic/city_cards.py          -> data/board.json    (48 cities, colors, connections)
- verification/viewer.html         -> data/board.json    (world outline and city coordinates)
- site/replays/*.html              -> data/replay-*.json (per-step board state for the animations)
- the board                        -> img/network.svg    (the faint city network behind chapter openings)
Every page's header (chapter route), footer and next-chapter link are filled in here from CHAPTERS, so they
match on every page: a page marks the spots with <!-- header -->, <!-- footer --> and <!-- next -->.

Used by the deploy workflow (.github/workflows/pages.yml) and for local preview:
    python site/build_site.py                    # or --results other.csv to build from another results file
    python -m http.server --directory _site      # then open http://localhost:8000
Standard library only.
"""
import argparse
import ast
import csv
import json
import math
import random
import re
import shutil
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, OUT = ROOT / 'site', ROOT / '_site'
COLORS = ['blue', 'yellow', 'black', 'red']
RESULTS = ROOT / 'experiments/results/results.csv'
REPLAYS = ['centralized_4p_seed14', 'independent_4p_seed14']  # the same deal played by two teams
REPO = 'https://github.com/quentin-drucker/strategic-cooperation-in-pandemic'
# (file, name on the route, one line for the home page's chapter list), in reading order
CHAPTERS = [
    ('index.html', 'Overview', ''),
    ('game.html', 'The game', 'How Pandemic is played: the board, a turn, how diseases spread, and how teams win or lose.'),
    ('question.html', 'The question', 'Why a cooperative game is a good place to study coordination, and the earlier work we build on.'),
    ('teams.html', 'The teams', 'The three computer teams we compare: the same planner, three ways of dealing with teammates.'),
    ('method.html', 'Method', 'How we made the comparisons fair: same deals, same roles, and a search budget pooled for the central planner.'),
    ('watch.html', 'Watch', 'Two recorded games on the same deal: four independent planners against one team plan.'),
    ('results.html', 'Results', '1,800 games: what each kind of coordination did to win rates, cures and outbreaks.'),
    ('discussion.html', 'Discussion', 'What the results say about the question, the limits of the study, and what comes next.'),
]


def wilson(wins, n, z=1.96):
    """95% Wilson score interval for a win rate (same formula as experiments/run.py)."""
    if not n:
        return 0.0, 0.0
    p = wins / n
    center, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, center - half), min(1.0, center + half)


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value: b, c = deals only the first / only the second team won."""
    n = b + c
    if not n:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def paired_permutation(diffs, rounds=10000, seed=1):
    """Two-sided sign-flip permutation p-value for the mean of paired differences (fixed seed: reproducible)."""
    diffs = [d for d in diffs if d]
    if not diffs:
        return 1.0
    observed, rng, hits = abs(sum(diffs)), random.Random(seed), 0
    for _ in range(rounds):
        if abs(sum(d if rng.random() < 0.5 else -d for d in diffs)) >= observed - 1e-9:
            hits += 1
    return (hits + 1) / (rounds + 1)


def mean_ci(values):
    """Mean and normal-approximation 95% interval."""
    n = len(values)
    m = sum(values) / n
    sd = math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1)) if n > 1 else 0.0
    return m, m - 1.96 * sd / math.sqrt(n), m + 1.96 * sd / math.sqrt(n)


def results(path=RESULTS):
    """Summaries of every (team, players, epidemics) cell plus same-deal comparisons between the teams."""
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    cells = defaultdict(dict)
    for r in rows:
        cells[r['team'], int(r['players']), int(r['epidemics'])][int(r['seed'])] = r
    summary = []
    for (team, players, epi), games in sorted(cells.items()):
        g = list(games.values())
        wins = sum(int(r['won']) for r in g)
        lo, hi = wilson(wins, len(g))
        stat = {k: mean_ci([float(r[k]) for r in g]) for k in ('cures', 'outbreaks', 'turns', 'action_efficiency', 'seconds')}
        summary.append(dict(team=team, players=players, epidemics=epi, games=len(g), wins=wins, win_rate=wins / len(g),
                            win_lo=lo, win_hi=hi, violations=sum(int(r['violations']) for r in g),
                            errors=sum(bool(r['error']) for r in g),
                            decision_seconds=sum(float(r['mean_decision_seconds']) for r in g) / len(g),
                            **{k: v[0] for k, v in stat.items()}, **{k + '_lo': v[1] for k, v in stat.items()},
                            **{k + '_hi': v[2] for k, v in stat.items()}))
    pairs = [('centralized', 'independent'), ('paindemic', 'independent'), ('centralized', 'paindemic')]
    paired = []
    for team, base_team in pairs:
        for players, epi in sorted({k[1:] for k in cells}):
            games, base = cells.get((team, players, epi)), cells.get((base_team, players, epi))
            if not games or not base:
                continue
            seeds = sorted(set(games) & set(base))
            only_team = sum(int(games[s]['won']) and not int(base[s]['won']) for s in seeds)
            only_base = sum(int(base[s]['won']) and not int(games[s]['won']) for s in seeds)
            diffs = [int(games[s]['cures']) - int(base[s]['cures']) for s in seeds]
            paired.append(dict(team=team, base=base_team, players=players, epidemics=epi, deals=len(seeds),
                               only_team=only_team, only_base=only_base, p_wins=mcnemar_exact(only_team, only_base),
                               cure_diff=sum(diffs) / len(diffs), p_cures=paired_permutation(diffs)))
    return dict(games=len(rows), violations=sum(int(r['violations']) for r in rows), summary=summary, paired=paired)


def board():
    """Cities (color, connections, map position) and the world outline, as the replay viewer draws them."""
    cards = ast.literal_eval(re.search(r'city_cards\s*=\s*(\{.*\})', (ROOT / 'paindemic/city_cards.py').read_text(encoding='utf-8'), re.S).group(1))
    viewer = (ROOT / 'verification/viewer.html').read_text(encoding='utf-8')
    land = re.search(r'const LAND = "([^"]+)"', viewer).group(1)
    latlon = dict(re.findall(r'(\w+):\[([-\d.]+,[-\d.]+)\]', re.search(r'const LATLON = \{(.*?)\};', viewer, re.S).group(1)))
    w, h, lon0, top, bottom = 1000, 560, -168, 75, -58  # must match xy() in viewer.html
    cities = {}
    for name, card in cards.items():
        lat, lon = map(float, latlon[name].split(','))
        cities[name] = dict(color=card['color'], connects=card['connects'],
                            x=round(((lon - lon0) % 360) / 360 * w, 1), y=round((top - lat) / (top - bottom) * h, 1))
    return dict(width=w, height=h, land=land, cities=cities)


def nice(name):
    """'st_petersburg' -> 'St. Petersburg', 'QUARANTINE_SPECIALIST' -> 'Quarantine Specialist'."""
    return name.replace('_', ' ').title().replace('St Petersburg', 'St. Petersburg')


def narrate(s, prev):
    """One plain-English line for a recorded step (the recorder's own event text is engine shorthand)."""
    roles = {pid: p['role'] for pid, p in s['players'].items()}
    if s['game_state'] == 'WON':
        return 'All four cures discovered. The team wins.'
    if s['game_state'] == 'LOST':
        return 'The team loses: the 8th outbreak.' if s['outbreaks'] >= 8 else 'The team loses.'
    if prev and s['infections'] > prev['infections']:
        return 'Epidemic! A new city gets three cubes, and recently infected cities will be hit again soon.'
    if prev and s['outbreaks'] > prev['outbreaks']:
        n = s['outbreaks'] - prev['outbreaks']
        return f'Outbreak{"s" if n > 1 else ""}! Disease spills into every connected city ({s["outbreaks"]} of 8).'
    a = s['last_action']
    if s['kind'] in ('action', 'discard') and a:
        who, k, act = nice(roles['p%d' % a['player']]), a['kwargs'], a['action']
        at = nice(prev['players']['p%d' % a['player']]['location']) if prev else ''
        text = {
            'drive_ferry': lambda: f'{who} travels to {nice(k["target"])}.',
            'direct_flight': lambda: f'{who} flies to {nice(k["target"])} with its city card.',
            'charter_flight': lambda: f'{who} charters a flight to {nice(k["target"])}.',
            'shuttle_flight': lambda: f'{who} takes a shuttle flight to {nice(k["target"])}.',
            'treat_disease': lambda: f'{who} treats {k["color"]} disease in {at}.',
            'build_researchstation': lambda: f'{who} builds a research station in {at}.',
            'give_knowledge': lambda: f'{who} hands the {nice(k["target"])} card to the {nice(roles["p%d" % k["receiver"]])}.',
            'receive_knowledge': lambda: f'{who} takes the {nice(k["target"])} card from the {nice(roles["p%d" % k["giver"]])}.',
            'discover_cure': lambda: f'{who} discovers the cure for the {k["color"]} disease.',
            'discard': lambda: f'{who} is over the hand limit and discards {nice(k["card"])}.',
        }.get(act)
        return text() if text else f'{who}: {act.replace("_", " ")}.'
    if s['kind'] == 'start':
        return f'Turn {s["game_turn"]}: the {nice(roles["p%d" % s["current_player"]])} plays four actions.'
    if s['kind'] == 'draw':
        return 'Two player cards are drawn.'
    if s['kind'] == 'infect':
        return f'{s["infection_rate"]} cities are infected.'
    return s['event']


def replay(name):
    """Compact per-step state of one recorded game: cubes, cures, outbreaks, stations, pawns, the narrated event."""
    html = (SITE / 'replays' / f'{name}.html').read_text(encoding='utf-8')
    data = json.JSONDecoder().raw_decode(html, html.index('const DATA = ') + len('const DATA = '))[0]
    steps, prev = [], None
    for s in data['steps']:
        cubes = [[c, COLORS.index(col), n] for c, city in s['cities'].items() for col, n in city['disease_cubes'].items() if n]
        steps.append(dict(turn=s['game_turn'], kind=s['kind'], event=narrate(s, prev), outbreaks=s['outbreaks'],
                          rate=s['infection_rate'], cures=[c for c in COLORS if s['cures'][c]], cubes=cubes,
                          stations=[c for c, city in s['cities'].items() if city['research_station']],
                          pawns=[[p['role'], p['location'], len(p['cards'])] for p in s['players'].values()],
                          deck=s['player_deck'].get('cards_left'), state=s['game_state']))
        prev = s
    return dict(meta=data['meta'], steps=steps)


def network_svg(b):
    """The 48 cities and their routes as a standalone SVG (decoration behind chapter openings)."""
    lines, seen = [], set()
    for a, A in b['cities'].items():
        for n in A['connects']:
            if (n, a) in seen:
                continue
            seen.add((a, n))
            B = b['cities'][n]
            if abs(A['x'] - B['x']) > b['width'] / 2:
                L, R = sorted((A, B), key=lambda c: c['x'])
                segs = [(L['x'], L['y'], R['x'] - b['width'], R['y']), (R['x'], R['y'], L['x'] + b['width'], L['y'])]
            else:
                segs = [(A['x'], A['y'], B['x'], B['y'])]
            lines += [f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>' for x1, y1, x2, y2 in segs]
    hexes = {'blue': '#5B92F0', 'yellow': '#F2C94C', 'black': '#AEB8C2', 'red': '#F0645A'}
    dots = [f'<circle cx="{c["x"]}" cy="{c["y"]}" r="3.4" fill="{hexes[c["color"]]}"/>' for c in b['cities'].values()]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {b["width"]} {b["height"]}">'
            f'<path d="{b["land"]}" fill="#173852"/>'
            f'<g stroke="#8FB4D0" stroke-opacity="0.35" stroke-width="1">{"".join(lines)}</g>{"".join(dots)}</svg>')


def header(page):
    """Site header: brand + the chapter route, with the current page marked."""
    stops = ''.join(f'<li><a href="{f}"{" aria-current=\"page\"" if f == page else ""}>{name}</a></li>' for f, name, _ in CHAPTERS)
    mark = ('<svg class="brand__mark" viewBox="0 0 26 26" aria-hidden="true">'
            '<rect x="1" y="1" width="11" height="11" rx="2" fill="#2F6FDB"/><rect x="14" y="1" width="11" height="11" rx="2" fill="#E9B612"/>'
            '<rect x="1" y="14" width="11" height="11" rx="2" fill="#2C3138"/><rect x="14" y="14" width="11" height="11" rx="2" fill="#D2392E"/></svg>')
    now = next(name for f, name, _ in CHAPTERS if f == page)
    return (f'<a class="skip-link" href="#main">Skip to content</a>\n<header class="site-header"><div class="site-header__inner">'
            f'<a class="brand" href="index.html">{mark}<span>Strategic Cooperation in Pandemic<small>COM 313 final project</small></span></a>'
            f'<nav class="route" aria-label="Chapters"><button class="route__toggle" type="button" aria-expanded="false">'
            f'<span class="sr-only">Chapters, now on </span>{now}</button><ol>{stops}</ol></nav></div></header>')


def footer():
    """Site footer."""
    return ('<footer class="site-footer"><div class="site-footer__inner">'
            '<p>A final project for COM 313, Algorithmic Game Theory</p>'
            f'<p><a href="{REPO}">Source code on GitHub</a></p>'
            '<p>Unofficial student research, not affiliated with the publisher of Pandemic. All board art was drawn for this site.</p>'
            '</div></footer>')


def next_link(page):
    """Link to the following chapter (none after the last)."""
    i = [f for f, _, _ in CHAPTERS].index(page)
    if i + 1 >= len(CHAPTERS):
        return ''
    f, name, desc = CHAPTERS[i + 1]
    return (f'<nav class="next-chapter" aria-label="Next chapter"><a href="{f}"><div><span>Next chapter</span><strong>{name}</strong>'
            f'<span>{desc}</span></div><svg viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="22" fill="none" stroke="currentColor" stroke-width="2"/>'
            '<path d="M16 24h15M25 17l7 7-7 7" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg></a></nav>')


def chapter_list():
    """The home page's chapter list."""
    return ''.join(f'<li><a href="{f}"><span class="stop">{i}</span><b>{name}</b><span class="desc">{desc}</span></a></li>'
                   for i, (f, name, desc) in enumerate(CHAPTERS) if i)


def self_check():
    """Known answers for the statistics above; the build stops if one is wrong."""
    assert abs(mcnemar_exact(17, 2) - 0.000725) < 1e-5            # 2 * (1 + 19 + 171) / 2**19
    assert mcnemar_exact(0, 0) == 1.0 and mcnemar_exact(5, 5) == 1.0
    lo, hi = wilson(18, 100)
    assert abs(lo - 0.1171) < 1e-3 and abs(hi - 0.2668) < 1e-3
    assert wilson(0, 100)[0] == 0.0
    assert paired_permutation([1] * 20) < 0.001 and paired_permutation([1, -1] * 10) == 1.0


def build(results_csv=RESULTS):
    """Rebuild _site/ from scratch and return its path."""
    self_check()
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(SITE, OUT, ignore=shutil.ignore_patterns('build_site.py', '__pycache__'))
    for f, _, _ in CHAPTERS:
        page = OUT / f
        html = page.read_text(encoding='utf-8')
        for mark, text in (('<!-- header -->', header(f)), ('<!-- footer -->', footer()), ('<!-- next -->', next_link(f)),
                           ('<!-- chapters -->', chapter_list())):
            html = html.replace(mark, text)
        page.write_text(html, encoding='utf-8')
    (OUT / 'data').mkdir()
    (OUT / 'img').mkdir(exist_ok=True)
    b = board()
    (OUT / 'data/results.json').write_text(json.dumps(results(results_csv)), encoding='utf-8')
    (OUT / 'data/board.json').write_text(json.dumps(b), encoding='utf-8')
    (OUT / 'img/network.svg').write_text(network_svg(b), encoding='utf-8')
    for name in REPLAYS:
        (OUT / f'data/replay-{name}.json').write_text(json.dumps(replay(name)), encoding='utf-8')
    return OUT


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--results', type=Path, default=RESULTS, help='results CSV (default: experiments/results/results.csv)')
    print(f'Built {build(ap.parse_args().results)}')
