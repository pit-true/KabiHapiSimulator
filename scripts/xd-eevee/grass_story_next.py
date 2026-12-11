"""Resume the XD story macro for the「くさ」save and restart the failure watcher.

Run only while no macro is running (the story macro stops itself after its stop route).
The potion count comes from story-status.json unless --potion is given.
Usage: python grass_story_next.py --start 22 --stop 22 [--potion N] [--duskull 捕獲]
"""
import argparse
import json
import os
import subprocess
import time
from pathlib import Path

import nxmc

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
HERE = Path(__file__).parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--start', type=int, required=True)
    ap.add_argument('--stop', type=int, required=True)
    ap.add_argument('--potion', type=int)
    ap.add_argument('--duskull', default='捕獲', choices=['捕獲', '捕獲＆育成', '捕獲しない'])
    a = ap.parse_args()
    if a.stop < a.start or a.stop > 90:
        raise SystemExit('停止ルートは開始以上・90以下にする（91はデスゴルド戦）')
    status = json.loads((ROOT / 'story-status.json').read_text(encoding='utf8'))
    potion = a.potion if a.potion is not None else int(status['potion'])
    conf = {'start': a.start, 'stop': a.stop, 'potion': potion, 'duskull': a.duskull}
    (ROOT / 'grass-story.json').write_text(json.dumps(conf, ensure_ascii=False), encoding='utf8')
    py = json.loads((ROOT / 'runtime.json').read_text(encoding='utf8'))['python']
    pyw = str(Path(py).with_name('pythonw.exe'))
    print(nxmc.run_macro('XD_GrassStory_NX'))
    time.sleep(5)
    subprocess.Popen([pyw, str(HERE / 'grass_story_watch.py')], cwd=HERE,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    print('再開:', json.dumps(conf, ensure_ascii=False))


if __name__ == '__main__':
    main()
