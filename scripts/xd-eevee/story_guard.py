"""Stop the XD story macro before route 78 (シャドー戦闘員のレフルと勝負).

レフル is the ダークベロリンガの戦闘員 used for Scyther's n固定 (n=19). If the story macro
beats him, he can no longer be fought. Watches the NXMC log pane (screenshot + Windows OCR,
no AI) and presses 停止 as soon as route 77 / レフル shows up.

Run detached:  pythonw story_guard.py   (log: %LOCALAPPDATA%\\XD-Eevee\\story_guard.log)
"""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cv2  # noqa: E402
import nxmc  # noqa: E402
from eevee_io import normalized, reader  # noqa: E402

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
LOG = ROOT / 'story_guard.log'
WORDS = ('ルート77', 'ルート78', 'レフル', '77:', '78:')


def log(msg):
    with LOG.open('a', encoding='utf8') as f:
        print(time.strftime('%Y-%m-%d %H:%M:%S'), msg, file=f)


def running():
    out = subprocess.run(['tasklist'], capture_output=True, text=True, errors='replace').stdout
    return 'Poke-Controller' in out


def log_pane_text():
    shot = Path(nxmc.call({'cmd': 'shot'})['result'])
    im = cv2.imread(str(shot))
    h, w = im.shape[:2]
    pane = im[int(h * .12):int(h * .96), 0:int(w * .2)]   # left log column of NXMC
    p = ROOT / 'guard_pane.png'
    cv2.imwrite(str(p), cv2.resize(pane, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
    return [normalized(l['text']) for l in reader('text', p)]


def stop_macro():
    win, _, run = nxmc.toolbar()
    if run['name'] == '停止':
        x, y, w, h = run['rect']
        nxmc.call({'cmd': 'clickxy', 'x': x + w // 2 - win['rect'][0], 'y': y + h // 2 - win['rect'][1]})


def status_route():
    """Route from story-status.json (written by the patched macro); None if missing or stale."""
    p = ROOT / 'story-status.json'
    try:
        if time.time() - p.stat().st_mtime > 6 * 3600:
            return None
        import json
        return json.loads(p.read_text(encoding='utf8')).get('route')
    except (OSError, ValueError):
        return None


def main():
    log('見張りを開始しました（ルート77・レフルを検知したら停止）')
    while True:
        if not running():
            log('ストーリー自動化が動いていないので、見張りを終了します')
            return
        route = status_route()
        if route is not None:
            # Cheap path: one small file read per minute, no screenshot or OCR.
            if route >= 77:
                stop_macro()
                log(f'ルート{route}を検知しました。ストーリー自動化を停止しました')
                return
            time.sleep(60)
            continue
        try:
            lines = log_pane_text()   # fallback until the macro writes story-status.json
        except Exception as e:  # bridge hiccup: try again next round
            log(f'ログ欄を読めませんでした: {e}')
            time.sleep(60)
            continue
        hit = [l for l in lines if any(normalized(k) in l for k in WORDS)]
        if hit:
            stop_macro()
            log('検知: ' + ' / '.join(hit[:3]) + '。ストーリー自動化を停止しました')
            return
        time.sleep(60)


if __name__ == '__main__':
    main()
