"""Watch the XD story macro for failure loops and wake the AI only when something needs fixing.

Signals (no AI involved while watching):
  * the patched XD_Story_NX saves a frame on every failed check into %LOCALAPPDATA%\\XD-Eevee\\story-captures
    (tags: timeout / status / faint). 3 'timeout' frames within 40 minutes = a failure loop. status/faint frames
    are usually real conditions, so they only count through the 2.5 h stuck rule.
  * Poke-Controller gone for 60 s = the macro stopped (finished, stopped by story_guard, or crashed).
  * story-status.json shows the same route for 2.5 h while resets keep rising = stuck.
Exits with a short report (reason, recent failure frames, status, NXMC log tail) so the caller can fix and restart.
Usage: python loop_watch.py [max_seconds]
"""
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
CAP = ROOT / 'story-captures'
STATUS = ROOT / 'story-status.json'
TAGS = ('timeout',)  # status/faint resets are real conditions (sleep, poison); only the stuck rule covers them
WINDOW, REPEAT = 40 * 60, 3


def running():
    out = subprocess.run(['tasklist'], capture_output=True, text=True, errors='replace').stdout
    return 'Poke-Controller' in out


def status():
    try:
        return json.loads(STATUS.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}


def report(reason, frames):
    sys.stdout.reconfigure(encoding='utf8')
    print('理由:', reason)
    print('失敗した画面:', ', '.join(f.name for f in frames[-6:]) or 'なし')
    print('進み具合:', json.dumps(status(), ensure_ascii=False))
    try:
        import story_guard
        lines = [l for l in story_guard.log_pane_text() if 'capture' not in l and 'tempiate' not in l]
        print('NXMCログ末尾:', ' / '.join(lines[-15:]))
    except Exception as e:
        print('NXMCログを読めません:', e)
    guard = ROOT / 'story_guard.log'
    if guard.exists():
        print('見張り役:', guard.read_text(encoding='utf8').strip().splitlines()[-1])


def main(limit):
    start = time.time()
    CAP.mkdir(parents=True, exist_ok=True)
    seen = {p.name for p in CAP.glob('*.png')}
    hits = defaultdict(list)          # tag -> [(time, path)]
    gone_since = None
    route0 = status().get('route'); route_since = time.time(); resets0 = status().get('resets', 0)
    while time.time() - start < limit:
        for p in sorted(CAP.glob('*.png')):
            if p.name in seen:
                continue
            seen.add(p.name)
            tag = next((t for t in TAGS if p.stem.endswith(t)), None)
            if tag:
                now = time.time()
                hits[tag] = [(t, q) for t, q in hits[tag] if now - t < WINDOW] + [(now, p)]
                if len(hits[tag]) >= REPEAT:
                    report(f'同じ失敗（{tag}）が{WINDOW // 60}分以内に{len(hits[tag])}回', [q for _, q in hits[tag]])
                    return
        if running():
            gone_since = None
        else:
            gone_since = gone_since or time.time()
            if time.time() - gone_since > 60:
                report('ストーリー自動化が止まりました', sorted(CAP.glob('*.png'), key=os.path.getmtime))
                return
        st = status()
        if st.get('route') != route0:
            route0, route_since, resets0 = st.get('route'), time.time(), st.get('resets', 0)
        elif time.time() - route_since > 3600 and st.get('resets', 0) - resets0 >= 10:
            # e.g. a report written with a Pokémon at 1 HP makes every retry lose the same battle
            report(f'ルート{route0}から1時間進まず、リセットが{st.get("resets", 0) - resets0}回', sorted(CAP.glob('*.png'), key=os.path.getmtime))
            return
        time.sleep(120)  # a 3-in-40-minutes pattern does not need finer polling
    print('異常なし（見張りの時間切れ）。進み具合:', json.dumps(status(), ensure_ascii=False))


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 7000)
