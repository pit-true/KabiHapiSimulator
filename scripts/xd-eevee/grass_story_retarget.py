"""Change the stop route of a running「くさ」story run at the next route boundary.

Waits until story-status.json reports a route >= --after (the previous route's report is then saved),
stops the macro, restarts NXMC (so no orphaned macro thread keeps sending input), reconnects,
and resumes from that route with the new stop route.
Usage: python grass_story_retarget.py --after 40 --stop 88
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import nxmc

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
HERE = Path(__file__).parent


def status():
    return json.loads((ROOT / 'story-status.json').read_text(encoding='utf8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--after', type=int, required=True)
    ap.add_argument('--stop', type=int, required=True)
    a = ap.parse_args()
    while status()['route'] < a.after:
        time.sleep(5)
    st = status()
    route, potion = st['route'], st['potion']
    print(time.strftime('%H:%M:%S'), 'boundary', json.dumps(st, ensure_ascii=False), flush=True)
    win, _, run = nxmc.toolbar()
    if run['name'] == '停止':
        x, y, w, h = run['rect']
        nxmc.call({'cmd': 'clickxy', 'x': x + w // 2 - win['rect'][0], 'y': y + h // 2 - win['rect'][1]})
    time.sleep(5)
    # The old watcher would otherwise keep running next to the one grass_story_next starts.
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    "Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'grass_story_watch' } | "
                    "% { Stop-Process -Id $_.ProcessId -Force }"])
    print(nxmc.call({'cmd': 'restart'}, 60), flush=True)
    for _ in range(40):
        try:
            nxmc.toolbar()
            break
        except Exception:
            time.sleep(3)
    print(nxmc.setup(), flush=True)
    subprocess.run([sys.executable, str(HERE / 'grass_story_next.py'), '--start', str(route),
                    '--stop', str(a.stop), '--potion', str(potion)], check=True)


if __name__ == '__main__':
    main()
