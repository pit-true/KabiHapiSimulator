"""Closed-loop XD double-battle actions through the XD_Remote_NX pad (Japanese XD).

Every step captures the screen, reads it (Windows OCR + red-arrow / highlight detection) and only
then presses the next key, so the bag pocket, item cursor, party cursor and target cursor can be
anywhere.  Output is a short text summary (no image needed).  Exits 2 with a message when the screen
is not what it expected; nothing is pressed after that.

  python xd_battle.py status                     read the current screen
  python xd_battle.py heal <ポケモン名>           もちもの -> どうぐ -> すごいキズぐすり -> that member
  python xd_battle.py ball <相手名> [ボール名]     もちもの -> ボール -> (default ハイパーボール) -> target
  python xd_battle.py move <技名> [相手名]         たたかう -> move -> target (target only if asked)
  python xd_battle.py advance [max]              press B until a command menu / choice screen
Options: --item <name> for heal (default すごいキズぐすり).  マスターボール is refused.
Every capture is kept in %LOCALAPPDATA%/XD-Eevee/battle-captures (last 200).
"""
import difflib
import json
import os
import sys
import time
import unicodedata
from pathlib import Path

import cv2
import numpy as np

import nxmc

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
READER = ROOT / 'reader' / 'XDReader.exe'
CAP = ROOT / 'battle-captures'
sys.path.insert(0, str(ROOT))
import eevee_io  # noqa: E402  (reader() only)


class Unexpected(Exception):
    pass


# ---------------------------------------------------------------- pad / screen
def press(key, wait=0.8, duration=0.1):
    nxmc.pad({'op': 'press', 'keys': [key], 'duration': duration, 'wait': wait}, 60)


def grab(tag='s'):
    p = nxmc.pad({'op': 'capture'}, 60)
    im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
    CAP.mkdir(exist_ok=True)
    out = CAP / f'{time.strftime("%H%M%S")}-{int(time.time() * 1000) % 1000:03d}-{tag}.png'
    cv2.imencode('.png', im)[1].tofile(str(out))
    old = sorted(CAP.glob('*.png'))
    for f in old[:-200]:
        f.unlink(missing_ok=True)
    return im, out


def norm(t):
    t = unicodedata.normalize('NFKC', t)
    return ''.join(t.split())


def ocr(path):
    lines = eevee_io.reader('text', path, 'ja')
    for l in lines:
        l['text'] = norm(l['text'])
        l['cy'] = (l['y'] + l['bottom']) / 2
    return lines


def sim(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0
    if b in a:
        return 1.0
    # compare b against the best same-length window of a
    best = 0
    for i in range(max(1, len(a) - len(b) + 1)):
        best = max(best, difflib.SequenceMatcher(None, a[i:i + len(b)], b).ratio())
    return best


def has(lines, word, th=0.7, box=None):
    for l in lines:
        if box and not (box[0] <= l['x'] <= box[2] and box[1] <= l['cy'] <= box[3]):
            continue
        if sim(l['text'], word) >= th:
            return l
    return None


def red_blobs(im, box):
    x0, y0, x1, y1 = box
    roi = im[y0:y1, x0:x1].astype(int)
    b, g, r = roi[..., 0], roi[..., 1], roi[..., 2]
    m = ((r > 150) & (g < 90) & (b < 90) & (r - g > 90)).astype(np.uint8)
    n, _, st, cen = cv2.connectedComponentsWithStats(m)
    out = [(int(cen[i][0]) + x0, int(cen[i][1]) + y0, int(st[i][4])) for i in range(1, n) if st[i][4] >= 60]
    return sorted(out, key=lambda t: -t[2])


def arrow(im, box):
    bl = red_blobs(im, box)
    return bl[0][:2] if bl else None


# ---------------------------------------------------------------- screen reading
MENU_BOX = (100, 540, 820, 660)        # command / move menu
BAG_ARROW = (95, 195, 175, 650)
USE_ARROW = (745, 390, 820, 490)


def read():
    im, p = grab()
    lines = ocr(p)
    s = {'im': im, 'lines': lines, 'path': str(p), 'kind': 'other', 'text': ' / '.join(l['text'] for l in lines)}
    t = s['text']
    if has(lines, 'いれかえ') or has(lines, 'ソート'):
        s['kind'] = 'bag'
        title = [l for l in lines if l['y'] < 110 and 150 < l['x'] < 650]
        s['pocket'] = title[0]['text'] if title else ''
        if has(lines, 'つかう', box=(780, 390, 1200, 490)) and has(lines, 'やめる', box=(780, 390, 1200, 490)):
            s['kind'] = 'use'
    elif 'どのポケモン' in t or 'えらんでください' in t or has(lines, 'もどる', box=(880, 580, 1150, 640)):
        s['kind'] = 'party'
    elif 'どうする' in t:
        prompt = next(l for l in lines if 'どうする' in l['text'])
        s['actor'] = prompt['text'].split('は')[0]
        s['kind'] = 'moves' if (has(lines, 'PP') or has(lines, 'わざタイプ')) else 'command'
    return s


def summary(s):
    hp = [l['text'] for l in s['lines'] if '/' in l['text'] and any(c.isdigit() for c in l['text'])]
    return {'kind': s['kind'], 'actor': s.get('actor'), 'pocket': s.get('pocket'), 'text': s['text'][:300],
            'hp': hp, 'capture': s['path']}


def expect(s, *kinds):
    if s['kind'] not in kinds:
        raise Unexpected(f'想定 {kinds} / 実際 {s["kind"]}: {s["text"][:200]} ({s["path"]})')


# ---------------------------------------------------------------- 2x2 menus
def cell(pt, xsplit, ysplit):
    return (0 if pt[1] < ysplit else 1, 0 if pt[0] < xsplit else 1)


def go_cell(want, xsplit, ysplit, kind):
    for _ in range(6):
        s = read()
        expect(s, kind)
        a = arrow(s['im'], MENU_BOX)
        if not a:
            raise Unexpected(f'メニューの矢印が見つからない ({s["path"]})')
        r, c = cell(a, xsplit, ysplit)
        if (r, c) == want:
            return s
        press('DOWN' if r < want[0] else 'UP' if r > want[0] else 'RIGHT' if c < want[1] else 'LEFT', 0.7)
    raise Unexpected('メニューのカーソルが目的の位置に来ない')


def to_command(name=None):
    s = read()
    for _ in range(3):
        if s['kind'] == 'command':
            break
        if s['kind'] in ('moves', 'bag', 'use', 'party'):
            press('B', 1.0)
            s = read()
        else:
            break
    expect(s, 'command')
    return s


# ---------------------------------------------------------------- bag
POCKETS = ['たいせつなもの', 'どうぐ', 'モンスターボール', 'わざマシン', 'きのみ', 'コロン']


def open_bag():
    s = to_command()
    go_cell((0, 1), 450, 595, 'command')           # もちもの
    press('A', 2.0)
    s = read()
    expect(s, 'bag')
    return s


def to_pocket(want):
    for _ in range(8):
        s = read()
        expect(s, 'bag')
        if sim(s['pocket'], want) >= 0.6:
            return s
        press('RIGHT', 1.2)
    raise Unexpected(f'ポケット {want} が見つからない')


def pick_item(name):
    """Move the bag cursor onto `name` (rows are read each step)."""
    direction = None
    for _ in range(30):
        s = read()
        expect(s, 'bag')
        a = arrow(s['im'], BAG_ARROW)
        if not a:
            raise Unexpected(f'バッグの矢印が見つからない ({s["path"]})')
        rows = [l for l in s['lines'] if 140 <= l['x'] <= 420 and 200 <= l['cy'] <= 640]
        cur = min(rows, key=lambda l: abs(l['cy'] - a[1])) if rows else None
        if cur and abs(cur['cy'] - a[1]) < 25 and sim(cur['text'], name) >= 0.7:
            return s, cur['text']
        hit = max(rows, key=lambda l: sim(l['text'], name), default=None)
        if hit and sim(hit['text'], name) >= 0.7:
            direction = 'DOWN' if hit['cy'] > a[1] else 'UP'
        elif direction is None:
            direction = 'DOWN'
        press(direction, 0.6)
    raise Unexpected(f'{name} がバッグに見つからない')


def confirm_use():
    press('A', 1.2)
    for _ in range(3):
        s = read()
        expect(s, 'use')
        a = arrow(s['im'], USE_ARROW)
        if a and a[1] < 440:
            press('A', 2.0)
            return
        press('UP', 0.6)
    raise Unexpected('「つかう」を選べない')


# ---------------------------------------------------------------- party screen
CARDS = [(95, 100, 555, 265), (95, 350, 555, 515),
         (570, 75, 1200, 165), (570, 200, 1200, 290), (570, 325, 1200, 415), (570, 450, 1200, 540)]


def party_state(s):
    im = cv2.cvtColor(s['im'], cv2.COLOR_BGR2GRAY).astype(float)
    bright, names = [], []
    for (x0, y0, x1, y1) in CARDS:
        ring = np.concatenate([im[y0:y0 + 6, x0:x1].ravel(), im[y1 - 6:y1, x0:x1].ravel(),
                               im[y0:y1, x0:x0 + 6].ravel(), im[y0:y1, x1 - 6:x1].ravel()])
        bright.append(float(np.percentile(ring, 90)))
        ls = [l for l in s['lines'] if x0 <= l['x'] <= x1 and y0 <= l['cy'] <= y0 + (y1 - y0) * 0.5]
        names.append(min(ls, key=lambda l: l['y'])['text'] if ls else '')
    return int(np.argmax(bright)), names, bright


def pick_member(name):
    for _ in range(10):
        s = read()
        expect(s, 'party')
        sel, names, br = party_state(s)
        want = max(range(6), key=lambda i: sim(names[i], name))
        if sim(names[want], name) < 0.6:
            raise Unexpected(f'手持ちに {name} が読めない: {names}')
        if sel == want:
            return names[want]
        if (sel < 2) != (want < 2):
            press('RIGHT' if sel < 2 else 'LEFT', 0.7)
        else:
            press('DOWN' if want > sel else 'UP', 0.7)
    raise Unexpected('手持ちのカーソルが目的のポケモンに来ない')


# ---------------------------------------------------------------- target selection
FOE_BOXES = [(765, 70, 1180, 155), (790, 168, 1200, 252)]


def foe_target(s):
    """Highlighted opponent box (red/pink frame) and OCR names."""
    scores, names = [], []
    for (x0, y0, x1, y1) in FOE_BOXES:
        ring = s['im'][y0:y1, x0:x1].astype(int)
        b, g, r = ring[..., 0], ring[..., 1], ring[..., 2]
        scores.append(int(((r > 170) & (g < 110) & (r - b > 40)).sum()))
        ls = [l for l in s['lines'] if x0 <= l['x'] <= x1 and y0 <= l['cy'] <= y1]
        names.append(ls[0]['text'] if ls else '')
    return int(np.argmax(scores)), names, scores


def pick_target(name):
    for _ in range(4):
        s = read()
        sel, names, sc = foe_target(s)
        want = max(range(2), key=lambda i: sim(names[i], name))
        if sim(names[want], name) < 0.6:
            raise Unexpected(f'相手に {name} が読めない: {names}')
        if sel == want and sc[sel] > 0:
            press('A', 2.5)
            return names[want]
        press('DOWN' if want > sel else 'UP', 1.0)
    raise Unexpected('対象のカーソルが目的の相手に来ない')


# ---------------------------------------------------------------- actions
def heal(member, item='すごいキズぐすり'):
    actor = to_command()['actor']
    open_bag()
    to_pocket('どうぐ')
    _, got = pick_item(item)
    confirm_use()
    who = pick_member(member)
    press('A', 3.0)
    s = read()
    if s['kind'] not in ('command', 'other'):
        press('B', 1.5)
    return f'{actor}: {got} -> {who}'


def ball(target, kind='ハイパーボール'):
    if 'マスター' in kind:
        raise Unexpected('マスターボールは使わない')
    actor = to_command()['actor']
    open_bag()
    to_pocket('モンスターボール')
    _, got = pick_item(kind)
    if 'マスター' in got:
        raise Unexpected('カーソルがマスターボール')
    confirm_use()
    who = pick_target(target)
    return f'{actor}: {got} -> {who}'


def move(name, target=None):
    actor = to_command()['actor']
    go_cell((0, 0), 450, 595, 'command')
    press('A', 1.2)
    for _ in range(6):
        s = read()
        expect(s, 'moves')
        a = arrow(s['im'], MENU_BOX)
        ms = [l for l in s['lines'] if 540 <= l['cy'] <= 650 and l['x'] < 800]
        cur = min(ms, key=lambda l: abs(l['cy'] - a[1]) + abs(l['x'] - a[0]) * 0.3) if (ms and a) else None
        if cur and sim(cur['text'], name) >= 0.7:
            break
        hit = max(ms, key=lambda l: sim(l['text'], name), default=None)
        if not hit or sim(hit['text'], name) < 0.7 or not a:
            raise Unexpected(f'技 {name} が読めない: {[m["text"] for m in ms]}')
        r0, c0 = cell(a, 440, 595)
        r1, c1 = cell((hit['x'], hit['cy']), 440, 595)
        press('DOWN' if r1 > r0 else 'UP' if r1 < r0 else 'RIGHT' if c1 > c0 else 'LEFT', 0.7)
    else:
        raise Unexpected('技のカーソルが合わない')
    press('A', 1.5)
    if target:
        who = pick_target(target)
    else:
        press('A', 2.5)
        who = '(既定の対象)'
    return f'{actor}: {name} -> {who}'


def advance(n=12):
    for i in range(n):
        s = read()
        if s['kind'] in ('command', 'party') or any(w in s['text'] for w in ('わすれ', 'あきらめ', 'ニックネーム', 'はい')):
            return s
        press('B', 1.4)
    return read()


def main():
    args = sys.argv[1:]
    opts = {}
    if '--item' in args:
        i = args.index('--item'); opts['item'] = args[i + 1]; del args[i:i + 2]
    cmd = args[0] if args else 'status'
    try:
        if cmd == 'status':
            res = None
        elif cmd == 'heal':
            res = heal(args[1], **opts)
        elif cmd == 'ball':
            res = ball(args[1], *(args[2:3]))
        elif cmd == 'move':
            res = move(args[1], args[2] if len(args) > 2 else None)
        elif cmd == 'advance':
            res = None
            s = advance(int(args[1]) if len(args) > 1 else 12)
            print(json.dumps(summary(s), ensure_ascii=False)); return
        else:
            raise SystemExit(__doc__)
        print(json.dumps({'done': res, **summary(read())}, ensure_ascii=False))
    except Unexpected as e:
        print(json.dumps({'error': str(e)}, ensure_ascii=False))
        sys.exit(2)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    main()
