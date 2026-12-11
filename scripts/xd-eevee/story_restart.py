"""Restart the XD story macro from its current route (after a fix), and restart story_guard.

Reads %LOCALAPPDATA%\\XD-Eevee\\story-status.json (written by the patched XD_Story_NX.show_status)
for route and potion count; `--route N` / `--potion N` override. The handoff goes through
XD_Eevee_NX (success.json stage=saved), which passes story-start / story-potion to the story dialog.
Usage: python story_restart.py [--route N] [--potion N]
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import nxmc  # noqa: E402

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
HERE = Path(__file__).parent


def running():
    out = subprocess.run(['tasklist'], capture_output=True, text=True, errors='replace').stdout
    return 'Poke-Controller' in out


def guard_exited(timeout=90):
    # story_guard exits by itself within ~15 s once Poke-Controller is gone.
    log = ROOT / 'story_guard.log'
    end = time.time() + timeout
    while time.time() < end:
        if log.exists() and '見張りを終了' in log.read_text(encoding='utf8').strip().splitlines()[-1]:
            return True
        time.sleep(2)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--route', type=int)
    ap.add_argument('--potion', type=int)
    a = ap.parse_args()
    st = json.loads((ROOT / 'story-status.json').read_text(encoding='utf8')) if (ROOT / 'story-status.json').exists() else {}
    route = a.route if a.route is not None else st.get('route')
    potion = a.potion if a.potion is not None else st.get('potion', 0)
    if route is None:
        sys.exit('ルートが分かりません。--route で指定してください')
    if route >= 78:
        sys.exit(f'ルート{route}: レフル戦（78）以降は自動で再開しません')

    # stop the running macro
    win, _, run = nxmc.toolbar()
    if run['name'] == '停止':
        x, y, w, h = run['rect']
        nxmc.call({'cmd': 'clickxy', 'x': x + w // 2 - win['rect'][0], 'y': y + h // 2 - win['rect'][1]})
    for _ in range(60):
        if not running():
            break
        time.sleep(1)
    if not guard_exited():
        print('見張り役の終了を確認できませんでした（二重起動の可能性）')

    (ROOT / 'story-start').write_text(str(route))
    (ROOT / 'story-potion').write_text(str(potion))
    p = ROOT / 'success.json'
    d = json.loads(p.read_text(encoding='utf8'))
    d['stage'] = 'saved'
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding='utf8')
    print(nxmc.run_macro('XD_Eevee_NX'))
    for _ in range(60):
        if running():
            break
        time.sleep(1)

    py = json.loads((ROOT / 'runtime.json').read_text(encoding='utf8'))['python']
    pyw = str(Path(py).with_name('pythonw.exe'))
    subprocess.Popen([pyw, str(HERE / 'story_guard.py')], cwd=HERE,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    print(f'ルート{route}・回復アイテム{potion}で再開しました')


if __name__ == '__main__':
    main()
