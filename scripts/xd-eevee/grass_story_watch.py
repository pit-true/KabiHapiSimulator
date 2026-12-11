"""Stop the current XD story run on repeated recognition failures or resets.

Start before handoff; old status/captures are ignored. No game input is sent.
Log: %LOCALAPPDATA%/XD-Eevee/grass-story-watch.log.
"""
import json
import os
import time
from collections import deque
from pathlib import Path

import nxmc

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
STATUS = ROOT / 'story-status.json'
CAPTURES = ROOT / 'story-captures'
LOG = ROOT / 'grass-story-watch.log'
WINDOW = 15 * 60


def log(message):
    with LOG.open('a', encoding='utf-8') as output:
        print(time.strftime('%Y-%m-%d %H:%M:%S'), message, file=output, flush=True)


def stop(reason):
    window, choices, button = nxmc.toolbar()
    if choices[1]['name'] not in ('XD_Grass_NX', 'XD_Story_NX', 'XD_GrassStory_NX') or button['name'] != '停止':
        log('停止対象が別のマクロか停止済み: ' + reason)
        return
    x, y, w, h = button['rect']
    result = nxmc.call({'cmd': 'clickxy', 'x': x + w // 2 - window['rect'][0],
                        'y': y + h // 2 - window['rect'][1]})
    log('停止を要求: ' + reason + ' ' + json.dumps(result, ensure_ascii=False))


def main():
    started = time.time()
    CAPTURES.mkdir(exist_ok=True)
    known = {p.name for p in CAPTURES.glob('*.png')}
    failures, resets = deque(), deque()
    previous_resets = None
    seen_story = False
    log('見張り開始。開始前の保存画面・状態は対象外')
    while True:
        now = time.time()
        try:
            if STATUS.exists() and STATUS.stat().st_mtime >= started:
                status = json.loads(STATUS.read_text(encoding='utf-8'))
                if not seen_story:
                    seen_story = True
                    log('ストーリー開始を検知: ' + json.dumps(status, ensure_ascii=False))
                count = int(status.get('resets', 0))
                if previous_resets is not None and count > previous_resets:
                    resets.extend([now] * (count - previous_resets))
                previous_resets = count
            for path in CAPTURES.glob('*.png'):
                if path.name in known:
                    continue
                known.add(path.name)
                if path.stem.endswith('timeout'):
                    failures.append((now, path.name))
            while failures and now - failures[0][0] > WINDOW:
                failures.popleft()
            while resets and now - resets[0] > WINDOW:
                resets.popleft()
            if seen_story and len(failures) >= 3:
                stop('15分以内に認識タイムアウト3回: ' + ', '.join(n for _, n in failures))
                return
            if seen_story and len(resets) >= 6:
                stop('15分以内にリセット6回')
                return
            if seen_story:
                _, choices, button = nxmc.toolbar()
                if choices[1]['name'] not in ('XD_Grass_NX', 'XD_Story_NX', 'XD_GrassStory_NX') or button['name'] != '停止':
                    log('ストーリーマクロが終了または切替されたため見張り終了')
                    return
        except Exception as exc:
            log('状態確認失敗: ' + repr(exc))
        time.sleep(20)


if __name__ == '__main__':
    main()
