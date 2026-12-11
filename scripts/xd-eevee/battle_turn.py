"""One double-battle turn through the XD_Remote_NX pad (Japanese XD, from the 'エーフィはどうする？' menu).

Actions (one per Pokemon, in order):
  move:<slot>:<target>   slot 1-4 (1 upper-left, 2 upper-right, 3 lower-left, 4 lower-right),
                         target 'up' or 'down' (opponent box; default highlight is the upper one)
  potion:<member>        すごいキズぐすり on party member index (0 = first box)
  ball                   ハイパーボール (bag opens on the last pocket; it must be the ball pocket with the
                         cursor on ハイパーボール) at the lower opponent ('ball:up' for the upper one)
Example: python battle_turn.py move:2:down ball
After the second action it waits and advances messages with B until the next command menu is likely.
"""
import sys
import time

import os
from pathlib import Path

import nxmc

POCKET = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee' / 'bag_pocket.txt'   # last opened pocket: items/balls


def last_pocket():
    return POCKET.read_text().strip() if POCKET.exists() else 'balls'


def P(k, w=0.8):
    nxmc.pad({'op': 'press', 'keys': [k], 'duration': 0.1, 'wait': w}, 60)


def target(where):
    if where == 'down':
        P('DOWN', 1.0)
    P('A', 2.0)


def act(spec):
    kind, *a = spec.split(':')
    if kind == 'move':
        slot, where = int(a[0]), (a[1] if len(a) > 1 else 'up')
        P('A', 1.2)
        if slot in (2, 4): P('RIGHT')
        if slot in (3, 4): P('DOWN')
        P('A', 1.5)
        target(where)
    elif kind == 'potion':
        P('RIGHT'); P('A', 2.0)
        if last_pocket() == 'balls': P('LEFT', 1.2)    # どうぐ pocket (balls are to the right)
        POCKET.write_text('items')
        P('A', 1.2); P('A', 1.5)                       # すごいキズぐすり -> つかう
        for _ in range(int(a[0]) if a else 0): P('DOWN', 0.6)
        P('A', 2.5)
    elif kind == 'ball':
        P('RIGHT'); P('A', 2.0)
        if last_pocket() == 'items': P('RIGHT', 1.2)   # cursor stays on ハイパーボール in the ball pocket
        POCKET.write_text('balls')
        P('A', 1.2); P('A', 2.0)
        target(a[0] if a else 'down')
    else:
        raise SystemExit(__doc__)


def main():
    for spec in sys.argv[1:3]:
        act(spec)
        time.sleep(1.5)
    time.sleep(6)
    for _ in range(8):
        P('B', 1.5)
    print(nxmc.pad({'op': 'capture'}))


if __name__ == '__main__':
    main()
