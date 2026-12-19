"""Independent rule checks for recorded PAIndemic games.

A recorded game is a list of snapshots: the dict Game.__call__() returns (the engine's own state export),
plus 'kind' (setup/start/action/discard/draw/infect), 'event' and 'last_action' added by record_game.play().
The checks re-derive what the official rules say must have happened between two snapshots and report any
mismatch, without trusting the engine's own validation.

Run directly to stress-test many games:  python rules_check.py [--games 30] [--planning 0]
"""
import repo_path  # noqa: F401  (must come before the PAIndemic imports)
from city_cards import city_cards  # noqa: E402

CUBES_PER_COLOR = 24
RATE_TRACK = [2, 2, 2, 3, 3, 4, 4]  # infection rate after 0..6 epidemics
MOVES = {'drive_ferry', 'direct_flight', 'charter_flight', 'shuttle_flight', 'special_charter_flight'}


def hands(s):
    """Return the players of snapshot s keyed by integer player id."""
    return {int(pid[1:]): p for pid, p in s['players'].items()}


def cubes(s, city, color):
    """Return the number of `color` cubes in `city` in snapshot s."""
    return s['cities'][city]['disease_cubes'][color]


def board_cubes(s, color):
    """Return the total number of `color` cubes on the board in snapshot s."""
    return sum(c['disease_cubes'][color] for c in s['cities'].values())


def protected(s, city, color):
    """True if the rules forbid placing `color` cubes in `city` in state s."""
    medic_here = any(p['role'] == 'MEDIC' and p['location'] == city for p in s['players'].values())
    return city in s['quarantine_cities'] or s['eradicated'][color] or (medic_here and s['cures'][color])


def check_state(s, n_epidemics):
    """Rules that must hold in every single snapshot."""
    v = []
    colors = list(s['disease_cubes'])
    for c in colors:
        if s['disease_cubes'][c] + board_cubes(s, c) != CUBES_PER_COLOR:
            v.append(f'{c} cubes not conserved: supply {s["disease_cubes"][c]} + board {board_cubes(s, c)} != 24')
        if s['eradicated'][c] and (not s['cures'][c] or board_cubes(s, c)):
            v.append(f'{c} marked eradicated but not cured or cubes still on the board')
    for name, city in s['cities'].items():
        for c, n in city['disease_cubes'].items():
            if not 0 <= n <= 3:
                v.append(f'{name} has {n} {c} cubes (must be 0..3)')
    stations = [n for n, c in s['cities'].items() if c['research_station']]
    if not 1 <= len(stations) <= 6:
        v.append(f'{len(stations)} research stations (must be 1..6)')

    pd = s['player_deck']
    held = [card for p in s['players'].values() for card in p['cards']]
    city_cards_seen = sorted([c for c in pd['deck'] if c != 'Epidemic'] + pd['discard'] + held)
    if city_cards_seen != sorted(city_cards):
        v.append('player city cards not conserved (deck + discard + hands != the 48 city cards)')
    if pd['deck'].count('Epidemic') + s['infections'] != n_epidemics:
        v.append(f'epidemic cards: {pd["deck"].count("Epidemic")} left + {s["infections"]} drawn != {n_epidemics}')
    infection_cards = [c for pile in s['infection_deck']['known_piles'] for c in pile] + s['infection_deck']['discard']
    if sorted(infection_cards) != sorted(city_cards):
        v.append('infection cards not conserved (deck + discard != the 48 cities)')
    if s['infection_rate'] != RATE_TRACK[min(s['infections'], 6)]:
        v.append(f'infection rate {s["infection_rate"]} after {s["infections"]} epidemics, track says {RATE_TRACK[min(s["infections"], 6)]}')

    for pid, p in hands(s).items():
        if s['game_state'] == 'PLAYING' and len(p['cards']) > 7 and not (s['turn_phase'] == 'DISCARD' and pid == s['current_player']):
            v.append(f'{p["role"]} holds {len(p["cards"])} cards (hand limit 7)')
        if p['role'] == 'MEDIC':
            for c in colors:
                if s['cures'][c] and cubes(s, p['location'], c):
                    v.append(f'Medic in {p["location"]} next to cured {c} cubes')
        if p['role'] == 'QUARANTINE_SPECIALIST':
            if set(s['quarantine_cities']) != {p['location'], *city_cards[p['location']]['connects']}:
                v.append('quarantine zone is not the Quarantine Specialist city + its neighbors')

    lost = s['outbreaks'] >= 8 or min(s['disease_cubes'].values()) < 0 or pd['cards_left'] < 0
    if lost != (s['game_state'] == 'LOST'):
        v.append(f'game state {s["game_state"]} but loss condition is {lost}')
    if all(s['cures'].values()) != (s['game_state'] == 'WON'):
        v.append(f'game state {s["game_state"]} but cures are {s["cures"]}')
    return v


def check_setup(s, n_players):
    """Check the starting position: hand sizes, locations, initial infections, research station and first player."""
    v = []
    for p in s['players'].values():
        if len(p['cards']) != 6 - n_players:
            v.append(f'{p["role"]} starts with {len(p["cards"])} cards, rules say {6 - n_players}')
        if p['location'] != 'atlanta':
            v.append(f'{p["role"]} does not start in Atlanta')
    totals = sorted(sum(c['disease_cubes'].values()) for c in s['cities'].values() if sum(c['disease_cubes'].values()))
    if totals != [1, 1, 1, 2, 2, 2, 3, 3, 3]:
        v.append(f'initial infection should be 3 cities x3, 3 x2, 3 x1 cubes, got {totals}')
    if [n for n, c in s['cities'].items() if c['research_station']] != ['atlanta']:
        v.append('setup should have exactly one research station, in Atlanta')
    pop = {pid: max(city_cards[c]['pop'] for c in p['cards']) for pid, p in hands(s).items()}
    if pop[s['current_player']] != max(pop.values()):
        v.append('first player should hold the highest-population city card')
    return v


def check_action(prev, cur, act):
    """Check that one player action was legal and had only the effects the rules allow."""
    v = []
    pid, a, k = act['player'], act['action'], act['kwargs']
    P, C = hands(prev), hands(cur)
    me0, me1 = P[pid], C[pid]
    frm, to = me0['location'], me1['location']
    if cur['remaining_actions'] != prev['remaining_actions'] - 1:
        v.append(f'action counter went {prev["remaining_actions"]} -> {cur["remaining_actions"]}')
    if cur['outbreaks'] != prev['outbreaks'] or any(cubes(cur, n, c) > cubes(prev, n, c) for n in cur['cities'] for c in cur['disease_cubes']):
        v.append('disease spread during a player action')
    for q in P:
        if q != pid and P[q]['location'] != C[q]['location'] and a != 'rally_flight':
            v.append(f'{P[q]["role"]} moved during {me0["role"]}\'s action')
    if a not in MOVES and a != 'rally_flight' and frm != to:
        v.append(f'{a} moved the player')

    def spent(card):  # card was in hand before, gone after, now on the player discard pile
        """True if the acting player discarded `card` to pay for this action."""
        return card in me0['cards'] and card not in me1['cards'] and card in cur['player_deck']['discard']

    if a == 'drive_ferry':
        ok = to in city_cards[frm]['connects']
    elif a == 'direct_flight':
        ok = to == k['target'] and spent(k['target'])
    elif a == 'charter_flight':
        ok = to == k['target'] and spent(frm)
    elif a == 'shuttle_flight':
        ok = prev['cities'][frm]['research_station'] and prev['cities'][to]['research_station']
    elif a == 'build_researchstation':
        ok = not prev['cities'][frm]['research_station'] and cur['cities'][frm]['research_station'] and (
            me0['role'] == 'OPERATIONS_EXPERT' or spent(frm))
    elif a == 'treat_disease':
        c, before = k['color'], cubes(prev, frm, k['color'])
        ok = before > 0 and cubes(cur, frm, c) == (0 if me0['role'] == 'MEDIC' or prev['cures'][c] else before - 1)
    elif a in ('give_knowledge', 'receive_knowledge'):
        giver, taker = (pid, k['receiver']) if a == 'give_knowledge' else (k['giver'], pid)
        card = k['target']
        ok = (P[giver]['location'] == P[taker]['location'] and card in P[giver]['cards'] and card in C[taker]['cards']
              and card not in C[giver]['cards'] and (card == P[giver]['location'] or P[giver]['role'] == 'RESEARCHER'))
    elif a == 'discover_cure':
        need = 4 if me0['role'] == 'SCIENTIST' else 5
        chosen = k['chosen_cards']
        ok = (prev['cities'][frm]['research_station'] and len(set(chosen)) == need and not prev['cures'][k['color']]
              and cur['cures'][k['color']] and all(city_cards[c]['color'] == k['color'] and spent(c) for c in chosen))
    else:
        ok = True  # role-specific actions not used by default role pool (dispatcher, operations expert)
    if not ok:
        v.append(f'illegal by the official rules: {me0["role"]} {a} {k} from {frm}')
    return v


def check_draw(prev, cur):
    """Check the draw phase: two cards drawn, and any epidemic resolved correctly."""
    v = []
    pid = prev['current_player']
    epidemics = cur['infections'] - prev['infections']
    got = len(hands(cur)[pid]['cards']) - len(hands(prev)[pid]['cards'])
    if cur['player_deck']['cards_left'] >= 0:
        if prev['player_deck']['cards_left'] - cur['player_deck']['cards_left'] != 2:
            v.append('draw phase did not take exactly 2 player cards')
        if got != 2 - epidemics:
            v.append(f'hand grew by {got} with {epidemics} epidemic(s) drawn, expected {2 - epidemics}')
    if epidemics == 0:
        if cur['cities'] != prev['cities'] or cur['infection_deck'] != prev['infection_deck']:
            v.append('board or infection deck changed during a draw with no epidemic')
    else:
        if cur['infection_deck']['discard']:
            v.append('epidemic: infection discard pile was not shuffled back on top (intensify)')
        if epidemics == 1:
            new = set(cur['infection_deck']['known_piles'][-1]) - set(prev['infection_deck']['discard'])
            if len(new) != 1:
                v.append(f'epidemic: expected exactly one bottom card added to the intensified pile, got {sorted(new)}')
            else:
                city = new.pop()
                color = city_cards[city]['color']
                if not protected(prev, city, color):
                    if cubes(cur, city, color) != 3:
                        v.append(f'epidemic in {city}: should end with 3 {color} cubes, has {cubes(cur, city, color)}')
                    if cubes(prev, city, color) and cur['outbreaks'] == prev['outbreaks']:
                        v.append(f'epidemic in {city} (already infected) should have caused an outbreak')
    return v


def check_infect(prev, cur):
    """Check the infection step: cards drawn, cubes placed, outbreaks, and the pass to the next player."""
    v = []
    rate = prev['infection_rate']
    before, after = prev['infection_deck']['discard'], cur['infection_deck']['discard']
    if after[:len(before)] != before or len(after) != len(before) + rate:
        v.append(f'infection step should draw exactly {rate} cards (the infection rate)')
    drawn = after[len(before):]
    changed = [n for n in cur['cities'] for c in cur['disease_cubes'] if cubes(cur, n, c) != cubes(prev, n, c)]
    if any(cubes(cur, n, c) < cubes(prev, n, c) for n in cur['cities'] for c in cur['disease_cubes']):
        v.append('cubes removed during the infection step')
    if any(n not in drawn for n in changed) and cur['outbreaks'] == prev['outbreaks']:
        v.append('a city that was not drawn got cubes without any outbreak')
    for city in drawn:
        color = city_cards[city]['color']
        if protected(prev, city, color):
            if cubes(cur, city, color) != cubes(prev, city, color):
                v.append(f'{city} is protected (quarantine/medic/eradicated) but got {color} cubes')
        elif cubes(prev, city, color) == 3:
            if cur['outbreaks'] == prev['outbreaks']:
                v.append(f'{city} had 3 {color} cubes and was drawn: an outbreak should have happened')
        elif cubes(cur, city, color) == cubes(prev, city, color):
            v.append(f'{city} was drawn but did not get a {color} cube')
    if cur['game_state'] == 'PLAYING':
        n = len(cur['players'])
        if cur['current_player'] != (prev['current_player'] + 1) % n or cur['game_turn'] != prev['game_turn'] + 1:
            v.append('turn did not pass to the next player in order')
    return v


def check_transition(prev, cur):
    """Check the step from snapshot prev to cur with the rules for that kind of step."""
    kind = cur['kind']
    if kind == 'start':
        return [] if cur['remaining_actions'] == 4 else [f'turn started with {cur["remaining_actions"]} actions']
    if kind == 'action':
        return check_action(prev, cur, cur['last_action'])
    if kind == 'discard':
        pid, card = cur['last_action']['player'], cur['last_action']['kwargs']['card']
        ok = card in hands(prev)[pid]['cards'] and card not in hands(cur)[pid]['cards'] and cur['player_deck']['discard'][-1:] == [card]
        return [] if ok else [f'discard of {card} not applied correctly']
    if kind == 'draw':
        return check_draw(prev, cur)
    if kind == 'infect':
        return check_infect(prev, cur)
    return [f'unknown step kind {kind}']


def check_game(snaps, n_epidemics):
    """Check every snapshot and transition; stores each step's violations in snap['violations'] and returns
    a flat list of (step index, message)."""
    n_players = len(snaps[0]['players'])
    problems = []
    actions_this_turn = None
    for i, s in enumerate(snaps):
        v = check_state(s, n_epidemics) + (check_setup(s, n_players) if i == 0 else check_transition(snaps[i - 1], s))
        if s['kind'] == 'start':
            actions_this_turn = 0
        elif s['kind'] == 'action':
            actions_this_turn += 1
        elif s['kind'] == 'draw' and actions_this_turn != 4:
            v.append(f'turn had {actions_this_turn} actions before drawing, rules say 4')
        s['violations'] = v
        problems += [(i, m) for m in v]
    return problems


if __name__ == '__main__':
    import argparse
    import itertools
    import time
    from collections import Counter
    from record_game import play
    from Players import RandomPlayer, HeuristicPlayer, PlanningPlayer

    ap = argparse.ArgumentParser(description='Play many games and check every step against the official rules.')
    ap.add_argument('--games', type=int, default=30, help='games per (agent, players, epidemics) combination')
    ap.add_argument('--planning', type=int, default=0, help='also run this many slow planning-agent games (4 players)')
    args = ap.parse_args()

    configs = list(itertools.product([RandomPlayer, HeuristicPlayer], [2, 3, 4], [4, 5, 6], range(args.games)))
    configs += [(PlanningPlayer, 4, 4, g) for g in range(args.planning)]
    seen, results, all_problems, steps = Counter(), Counter(), [], 0
    t0 = time.time()
    for cls, n, e, g in configs:
        snaps, game = play([cls() for _ in range(n)], e, seed=1000 + g)
        problems = check_game(snaps, e)
        steps += len(snaps)
        results[game.game_state.name] += 1
        all_problems += [(cls.__name__, n, e, 1000 + g, i, m) for i, m in problems]
        for prev, s in zip(snaps, snaps[1:]):
            seen[s['last_action']['action'] if s['last_action'] else s['kind']] += 1
            seen['epidemic'] += s['infections'] - prev['infections']
            seen['outbreak'] += s['outbreaks'] - prev['outbreaks']
    print(f'{len(configs)} games, {steps} steps checked in {time.time() - t0:.0f}s; results: {dict(results)}')
    print('rule situations exercised:', dict(seen.most_common()))
    print(f'{len(all_problems)} rule violations')
    for p in all_problems[:20]:
        print('  ', p)
