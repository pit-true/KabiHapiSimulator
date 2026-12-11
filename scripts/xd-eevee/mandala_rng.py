"""Eldes's Shadow Salamence (Citadark Isle dome 1F) RNG, driven through the XD_Remote_NX pad.

Save point: route 88 end (report in front of the dome-1F elevator). Every run uses the same key
sequence and waits so the consumption between the identified seed and the battle stays the same.

  python mandala_rng.py identify   soft reset -> quick battle (さいきょう) -> identify the seed
  python mandala_rng.py load       party screen -> title -> つづきから -> walk to Eldes (battle starts)
  python mandala_rng.py match H A B C D S   find the generation seed of a snagged Salamence after
                                   the last identified seed (gives the offset to plan the next run)
State: %LOCALAPPDATA%/XD-Eevee/mandala.json
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import nxmc
import eevee_io

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
STATE = ROOT / 'mandala.json'
TSV = 0 ^ 58209


def nx(op, **kw):
    if op == 'press':
        nxmc.pad({'op': 'press', 'keys': kw['keys'], 'duration': kw['duration'], 'wait': kw['wait']}, 60)
    elif op == 'capture':
        shutil.copy(nxmc.pad({'op': 'capture'}, 60), eevee_io.FRAME)
    elif op == 'log':
        print(kw['message'], flush=True)
    else:
        raise ValueError(op)


eevee_io.nx = nx
import grass_flow  # noqa: E402  (after the transport patch)
grass_flow.nx = nx
from grass_rng import SeedDB  # noqa: E402


def load_state():
    return json.loads(STATE.read_text(encoding='utf8')) if STATE.exists() else {'runs': []}


def save_state(st):
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding='utf8')


def identify():
    db = SeedDB(ROOT / 'XDDB.bin')
    grass_flow.to_party()
    seed = grass_flow.relocate(db, grass_flow.party())
    st = load_state()
    st['runs'].append({'identified': f'{seed:08X}', 'time': time.strftime('%Y-%m-%d %H:%M:%S')})
    save_state(st)
    print(f'現在のseed: {seed:08X}')


def P(key, wait=0.8, duration=0.1):
    nxmc.pad({'op': 'press', 'keys': key.split('+'), 'duration': duration, 'wait': wait}, 60)


def hold(d, t, wait=0.4):
    nxmc.pad({'op': 'press', 'keys': ['S' + d], 'duration': t, 'wait': wait}, 60)


def load():
    # Party screen -> 対戦モード menu -> title. Fixed presses and waits every run.
    for _ in range(4):
        P('B', 1.2)
    time.sleep(1.0)
    sel = grass_flow.title_cursor(grass_flow.capture())
    if sel != 'battle':
        raise SystemExit(f'タイトルメニューの位置が想定と違います（選択中: {sel}）')
    P('LEFT', 0.8)
    P('A', 3.0)          # つづきをあそぶ -> file summary with はい/いいえ (cursor on いいえ)
    P('UP', 0.6)
    P('A', 7.0)          # load
    # Route 89 walk to Eldes (plain stick; the macro used B-mashing walks of the same length).
    hold('LEFT', 1.1)
    hold('UP', 0.8, 1.0)
    hold('UP', 0.6)
    for _ in range(3):
        P('A', 1.0)
    print(nxmc.pad({'op': 'capture'}))


def match(stats):
    st = load_state()
    s0 = int(st['runs'][-1]['identified'], 16)
    exe = ROOT / 'mandala_match.ps1'
    out = subprocess.run(['powershell', '-NoProfile', '-File', str(exe), f'{s0:08X}', ','.join(map(str, stats)),
                          str(TSV)], capture_output=True, text=True, encoding='utf8',
                         env={**os.environ, 'PSModulePath': os.path.expandvars(r'%SystemRoot%\System32\WindowsPowerShell\v1.0\Modules')})
    print(out.stdout, out.stderr)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'identify':
        identify()
    elif cmd == 'load':
        load()
    elif cmd == 'match':
        match([int(x) for x in sys.argv[2:8]])
    else:
        raise SystemExit(__doc__)
