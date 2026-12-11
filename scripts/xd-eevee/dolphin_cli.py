"""Client for dolphin_remote.py.  python dolphin_cli.py press A [frames] [wait] | wait N | measure N | shot | seed | save N | load N"""
import json, os, sys, time
KEYS = {'START': 'Start', 'UP': 'Up', 'DOWN': 'Down', 'LEFT': 'Left', 'RIGHT': 'Right'}
D = os.path.join(os.environ['LOCALAPPDATA'], 'XD-Eevee', 'dolphin')

def call(q, timeout=600):
    rid = str(time.time_ns())
    tmp = os.path.join(D, 'tmp-' + rid)
    json.dump(q, open(tmp, 'w')); os.replace(tmp, os.path.join(D, f'cmd-{rid}.json'))
    res = os.path.join(D, f'res-{rid}.json'); end = time.time() + timeout
    while time.time() < end:
        if os.path.exists(res):
            time.sleep(.02); data = json.load(open(res)); os.remove(res)
            if not data['ok']: raise RuntimeError(data['error'])
            return data['result']
        time.sleep(.02)
    raise TimeoutError('dolphin_remote not responding')

def shot(small=True):
    r = call({'op': 'shot'})
    from PIL import Image
    raw = open(os.path.join(D, 'shot.raw'), 'rb').read(); w, h = r['w'], r['h']
    bpp = len(raw) // (w * h)
    im = Image.frombuffer({3: 'RGB', 4: 'RGBA'}[bpp], (w, h), raw, 'raw', {3: 'RGB', 4: 'RGBA'}[bpp], 0, 1).convert('RGB')
    if small: im = im.resize((480, 360))
    p = os.path.join(D, 'shot.png'); im.save(p); return p

if __name__ == '__main__':
    op, *a = sys.argv[1:]
    if op == 'press': r = call({'op': 'press', 'keys': [KEYS.get(k, k) for k in a[0].split('+')], 'frames': int(a[1]) if len(a) > 1 else 6, 'wait': int(a[2]) if len(a) > 2 else 30})
    elif op == 'stick': r = call({'op': 'stick', 'x': float(a[0]), 'y': float(a[1]), 'frames': int(a[2]), 'wait': int(a[3]) if len(a) > 3 else 10})
    elif op in ('wait', 'measure'): r = call({'op': op, 'frames': int(a[0])})
    elif op == 'shot': r = shot()
    elif op in ('save', 'load'): r = call({'op': op, 'slot': int(a[0])})
    else: r = call({'op': op})
    print(r)
