"""Call fixed XD/NXMC operations by name, like a tool: each call runs one operation and prints the frame path.

Game operations (sequences in xdops.json) run through the XD_Remote_NX macro. When the macro supports the
'seq' op the whole sequence runs inside NXMC; otherwise the steps are sent one by one.
  python xdops.py list                     names and their steps
  python xdops.py <name> [repeat]          run a sequence (repeat times), then capture
  python xdops.py shot                     capture only (remote frame)
Image-checked battle operations (battle_ops.py; reads the screen before every confirm):
  python xdops.py op:hp | op:heal <0|1> | op:autoheal [ratio] | op:ball <up|down> | op:wait | op:move <1-4> <up|down>
NXMC operations:
  python xdops.py nx:remote                switch to Poke-Controller and start XD_Remote_NX (waits until ready)
  python xdops.py nx:xdss                  switch to Default and start XDSeedSorter+ (読込 -> 実行)
  python xdops.py nx:stop                  stop the running macro (remote: padstop; others: 停止 button)
  python xdops.py nx:shot                  NXMC window screenshot (bridge/shot.png)
"""
import json
import sys
import time
from pathlib import Path

import nxmc

HERE = Path(__file__).parent
OPS = json.loads((HERE / 'xdops.json').read_text(encoding='utf8'))
STICK = {'UP': 'SUP', 'DOWN': 'SDOWN', 'LEFT': 'SLEFT', 'RIGHT': 'SRIGHT',
         'UPLEFT': 'SUPLEFT', 'UPRIGHT': 'SUPRIGHT', 'DOWNLEFT': 'SDOWNLEFT', 'DOWNRIGHT': 'SDOWNRIGHT'}


def pad(q, timeout=120):
    return nxmc.pad(q, timeout)


def run_seq(steps):
    try:
        pad({'op': 'seq', 'steps': steps}, 600)
        return
    except RuntimeError as e:          # older XD_Remote_NX without 'seq'
        if 'seq' not in str(e):
            raise
    for s in steps:
        if s[0] == 'press':
            pad({'op': 'press', 'keys': s[1].split('+'), 'duration': s[2], 'wait': s[3]})
        elif s[0] == 'hold':
            pad({'op': 'press', 'keys': [STICK[s[1]]], 'duration': s[2], 'wait': s[3]})
        elif s[0] == 'sleep':
            time.sleep(s[1])
        else:
            raise ValueError(s)


def click_toolbar_run():
    win, _, run = nxmc.toolbar()
    x, y, w, h = run['rect']
    nxmc.call({'cmd': 'clickxy', 'x': x + w // 2 - win['rect'][0], 'y': y + h // 2 - win['rect'][1]})


def nx_op(name):
    if name == 'shot':
        print(nxmc.call({'cmd': 'shot'})['result'])
    elif name == 'stop':
        try:
            print(pad({'op': 'stop'}, 10))
        except Exception:
            win, _, run = nxmc.toolbar()
            if run['name'] == '停止':
                click_toolbar_run()
            else:                      # Default (csx) scripts: the run/stop button sits in the left pane
                nxmc.call({'cmd': 'clickxy', 'x': 60, 'y': 125})
            print('stop requested')
    elif name == 'remote':
        win, c, run = nxmc.toolbar()
        if c[0]['name'] != 'Poke-Controller':
            nxmc.call({'cmd': 'cbselect', 'aid': c[0]['aid'], 'type': 'ComboBox', 'item': 'Poke-Controller'})
            time.sleep(2)
        nxmc.run_macro('XD_Remote_NX')
        for _ in range(40):
            try:
                pad({'op': 'capture'}, 5)
                print('XD_Remote_NX ready')
                return
            except Exception:
                time.sleep(2)
        raise SystemExit('XD_Remote_NX did not answer')
    elif name == 'xdss':
        win, c, run = nxmc.toolbar()
        nxmc.call({'cmd': 'cbselect', 'aid': c[0]['aid'], 'type': 'ComboBox', 'item': 'Default'})
        time.sleep(2)
        win, c, run = nxmc.toolbar()
        nxmc.call({'cmd': 'cbselect', 'aid': c[1]['aid'], 'type': 'ComboBox', 'item': 'XDSeedSorter+ ver1.02'})
        time.sleep(2)
        click_toolbar_run()            # 読込
        time.sleep(4)
        nxmc.call({'cmd': 'clickxy', 'x': 60, 'y': 125})   # 実行 in the left pane (window-local, shot coords)
        print('XDSeedSorter+ started')
    else:
        raise SystemExit(__doc__)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    name = sys.argv[1]
    if name == 'list':
        for k, v in OPS.items():
            if not k.startswith('_'):
                print(k, json.dumps(v, ensure_ascii=False))
        return
    if name.startswith('op:'):
        import battle_ops
        sys.argv = ['battle_ops.py', name[3:]] + sys.argv[2:]
        cmd, *a = sys.argv[1:]
        {'hp': lambda: battle_ops.hp(), 'heal': lambda: battle_ops.heal(int(a[0])),
         'autoheal': lambda: battle_ops.autoheal(float(a[0]) if a else 0.6),
         'ball': lambda: battle_ops.ball(a[0] if a else 'down'),
         'wait': lambda: battle_ops.wait_command(),
         'move': lambda: battle_ops.move(int(a[0]), a[1] if len(a) > 1 else 'up')}[cmd]()
        return
    if name.startswith('nx:'):
        nx_op(name[3:])
        return
    if name != 'shot':
        if name not in OPS:
            raise SystemExit(f'unknown operation: {name}')
        for _ in range(int(sys.argv[2]) if len(sys.argv) > 2 else 1):
            run_seq(OPS[name])
    print(pad({'op': 'capture'}))


if __name__ == '__main__':
    main()
