"""Manual survey helper: send remote-pad moves, log them, and save a frame after each.
Usage: python survey.py walk LEFT 1.0 | python survey.py press A 0.5 | python survey.py shot
Log: %LOCALAPPDATA%/XD-Eevee/survey.log (one JSON line per action)."""
import json, os, shutil, sys, time
from pathlib import Path
import nxmc
ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
LOG = ROOT / 'survey.log'
cmd, *a = sys.argv[1:]
if cmd == 'walk':
    q = {'op': 'walkmash', 'dir': a[0], 'seconds': float(a[1])}
elif cmd == 'hold':   # plain stick hold, no B mashing
    q = {'op': 'press', 'keys': ['S' + a[0]], 'duration': float(a[1]), 'wait': 0.4}
elif cmd == 'press':
    q = {'op': 'press', 'keys': a[0].split('+'), 'duration': 0.1, 'wait': float(a[1]) if len(a) > 1 else 0.5}
else:
    q = None
if q:
    print(nxmc.pad(q, 60))
    with LOG.open('a', encoding='utf8') as f:
        f.write(json.dumps({'t': time.strftime('%H:%M:%S'), **q}) + '\n')
time.sleep(0.6)
print(nxmc.pad({'op': 'capture'}))
