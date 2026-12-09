"""Play one PAIndemic game step by step, check every step against the official rules, and write an HTML replay.

Usage (from this folder):
    python record_game.py                       # 4 planning agents, seed 1
    python record_game.py --agent talking       # 4 planning agents that post their plans to a shared board
    python record_game.py --agent independent   # planners that ignore teammates (Independent condition)
    python record_game.py --agent decentralized # planners that promise their next moves (Decentralized condition)
    python record_game.py --agent cheap_talk    # planners that announce their next moves but don't commit to them
    python record_game.py --agent goal_sharing  # planners that claim a cure color and a region to cover
    python record_game.py --agent centralized   # one planner moving the whole team (Centralized condition)
    python record_game.py --agent heuristic --players 2 --epidemics 5 --seed 7
Then open the printed replays/*.html file in a browser (arrow keys step, space plays).
"""
import argparse
import json
import os
import time

import repo_path  # noqa: F401  (must come before the PAIndemic imports)
from Game import Game, GameState, TurnPhase  # noqa: E402
from Players import RandomPlayer, HeuristicPlayer, PlanningPlayer  # noqa: E402
from agents.planners import (CheapTalkPlanner, GoalSharingPlanner, IndependentPlanner, centralized_team,  # noqa: E402
                             decentralized_team)
from city_cards import city_cards  # noqa: E402
from rules_check import check_game  # noqa: E402
from talking_agents import Blackboard, TalkingPlanner  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def snapshot(game, kind, event, last_action=None, board=None):
    """Deep copy of the engine's own state export (Game.__call__, also used by its Unity client) plus what just happened.
    Game.__call__ also hands over (and clears) the engine's log lines written since the previous call."""
    s = json.loads(json.dumps(game()))
    del s['actions']  # every legal move; large and not needed for the replay
    s.update(kind=kind, event=event, last_action=last_action, messages=board.take_new() if board else [])
    return s


def play(players, n_epidemics=4, seed=1, roles=None, board=None, max_steps=5000):
    """Run one game one phase at a time (same order as Game.game_turn) and return (snapshots, game).
    Each action/discard snapshot's last_action also records the seconds the agent took to decide."""
    board = board or getattr(players[0], 'board', None)  # agents that message each other carry their board
    game = Game(players, epidemic_cards=n_epidemics, log_game=True)
    game.setup(players_roles=roles, seed=seed)
    snaps = [snapshot(game, 'setup', 'Setup: hands dealt, 9 cities infected, everyone in Atlanta', board=board)]
    rejected = 0  # discards in a row of a card the player does not hold
    while game.game_state == GameState.PLAYING and len(snaps) < max_steps:
        phase, pid = game.turn_phase, game.current_player
        player = game.players[pid]  # fetch fresh every step: the engine replaces Player objects with copies
        role, act = player.playerrole.name, None
        if phase == TurnPhase.NEW:
            game.start_turn()
            kind, event = 'start', f'Turn {game.current_turn}: {role} begins (4 actions)'
        elif phase == TurnPhase.ACTIONS:
            t = time.perf_counter()
            action, kwargs = player.request_action(game)
            t = time.perf_counter() - t
            if not game.do_action(action, kwargs) or game.commons['error_flag']:
                raise RuntimeError(f'{role} chose an illegal action: {action} {kwargs}')
            kind, event, act = 'action', f'{role}: {action} {kwargs}', {'player': pid, 'action': action, 'kwargs': kwargs, 'seconds': t}
        elif phase == TurnPhase.DISCARD:
            t = time.perf_counter()
            card = player.request_discard(game)
            t = time.perf_counter() - t
            if card not in [c.name for c in player.cards]:  # the engine would refuse it; like Game.game_turn, ask again
                rejected += 1
                if rejected > 3:
                    raise RuntimeError(f'{role} keeps discarding cards it does not hold: {card}')
                continue
            rejected = 0
            game.do_discard(card)
            kind, event, act = 'discard', f'{role} discards {card} (over the 7-card hand limit)', {'player': pid, 'action': 'discard', 'kwargs': {'card': card}, 'seconds': t}
        elif phase == TurnPhase.DRAW:
            game.draw_phase()
            kind, event = 'draw', f'{role} draws 2 player cards'
        elif phase == TurnPhase.INFECT:
            rate = game.infection_rate
            game.end_turn()
            kind, event = 'infect', f'Infection step: draw {rate} infection cards (infection rate {rate})'
        else:
            break
        snaps.append(snapshot(game, kind, event, act, board))
    if game.game_state == GameState.PLAYING:
        raise RuntimeError(f'game stuck after {len(snaps)} steps (an agent keeps choosing an invalid move?)')
    return snaps, game


def write_replay(snaps, meta, out):
    data = {'meta': meta, 'steps': snaps,
            'cities': {n: {'color': c['color'], 'connects': c['connects']} for n, c in city_cards.items()}}
    with open(os.path.join(HERE, 'viewer.html'), encoding='utf-8') as f:
        html = f.read().replace('/*REPLAY_DATA*/null', json.dumps(data))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(html)


def main():
    # agent name -> function building a team of n players
    def team(cls):
        return lambda n: [cls() for _ in range(n)]
    agents = {'random': team(RandomPlayer), 'heuristic': team(HeuristicPlayer), 'planning': team(PlanningPlayer),
              'independent': team(IndependentPlanner), 'decentralized': decentralized_team,
              'cheap_talk': lambda n: decentralized_team(n, CheapTalkPlanner),
              'goal_sharing': lambda n: decentralized_team(n, GoalSharingPlanner),
              'centralized': centralized_team, 'talking': None}
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--agent', choices=agents, default='planning')
    ap.add_argument('--players', type=int, choices=[2, 3, 4], default=4)
    ap.add_argument('--epidemics', type=int, choices=[4, 5, 6], default=4)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--out', help='output HTML file (default: replays/<agent>_<players>p_seed<seed>.html)')
    args = ap.parse_args()

    board = Blackboard() if args.agent == 'talking' else None
    players = [TalkingPlanner(board) for _ in range(args.players)] if board else agents[args.agent](args.players)
    t0 = time.time()
    snaps, game = play(players, args.epidemics, args.seed, board=board)
    seconds = time.time() - t0
    problems = check_game(snaps, args.epidemics)

    last = snaps[-1]
    meta = {'agent': args.agent, 'players': args.players, 'epidemics': args.epidemics, 'seed': args.seed,
            'result': last['game_state'], 'turns': last['game_turn'], 'violations': len(problems)}
    out = args.out or os.path.join(HERE, 'replays', f'{args.agent}_{args.players}p_seed{args.seed}.html')
    write_replay(snaps, meta, out)

    print(f'{args.agent} x{args.players}, {args.epidemics} epidemics, seed {args.seed}: {last["game_state"]} on turn {last["game_turn"]}, '
          f'cures {sum(last["cures"].values())}/4, outbreaks {last["outbreaks"]}, {len(snaps)} steps, {seconds:.0f}s')
    print(f'rule violations: {len(problems)}')
    for i, m in problems[:10]:
        print(f'  step {i}: {m}')
    print(f'replay: {out}')


if __name__ == '__main__':
    main()
