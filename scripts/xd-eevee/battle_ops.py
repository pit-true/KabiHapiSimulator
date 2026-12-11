"""Image-checked battle operations for XD on the Wii (through XD_Remote_NX). Every step reads the screen
(Windows OCR via eevee_io, plus simple pixel checks) before pressing A, so a wrong cursor is never confirmed.

  python battle_ops.py hp                  HP of the two active Pokemon on the command screen
  python battle_ops.py heal <0|1>          すごいキズぐすり on active slot 0 (upper) / 1 (lower)
  python battle_ops.py autoheal [ratio]    heal the first active Pokemon below ratio (default 0.6)
  python battle_ops.py ball <up|down>      ハイパーボール at the upper/lower opponent (never the Master Ball)
  python battle_ops.py move <1-4> <up|down>  たたかう -> move -> checked target, confirmed
  python battle_ops.py wait                B until the command menu or a party prompt; prints HP and foes
All commands start on the 'XXはどうする？' menu with the cursor on たたかう.
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

import cv2
import numpy as np

import eevee_io
import nxmc

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
SHOTS = ROOT / 'battle-ops'
POCKETS = ['どうぐ', 'モンスターボール', 'わざマシン', 'きのみ', 'たいせつなもの']


def press(key, wait=0.8, duration=0.1):
    nxmc.pad({'op': 'press', 'keys': key.split('+'), 'duration': duration, 'wait': wait}, 60)


def frame():
    p = Path(nxmc.pad({'op': 'capture'}, 60))
    im = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
    lines = eevee_io.ocr_lines(im, str(p))
    return im, lines


def keep(im, tag):
    SHOTS.mkdir(exist_ok=True)
    cv2.imencode('.png', im)[1].tofile(str(SHOTS / (time.strftime('%m%d-%H%M%S-') + tag + '.png')))


def fail(im, msg):
    keep(im, 'fail')
    raise SystemExit(msg)


def has(lines, *words):
    return any(any(eevee_io.normalized(w) in l['text'] for w in words) for l in lines)


# ---- screens ----
HP_BOXES = [(110, 112, 310, 148), (110, 210, 310, 246)]   # HP digits of the upper/lower active Pokemon


def active_hp(im):
    """[(cur, max), ...] for the active Pokemon, read from cropped, upscaled, binarised HP digits."""
    out = []
    tmp = ROOT / 'hpcrop.png'
    for x0, y0, x1, y1 in HP_BOXES:
        g = cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
        g = cv2.resize(g, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        _, b = cv2.threshold(g, 150, 255, cv2.THRESH_BINARY_INV)
        b = cv2.copyMakeBorder(b, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        cv2.imencode('.png', b)[1].tofile(str(tmp))
        text = ''.join(l['text'] for l in eevee_io.reader('text', tmp)).replace(' ', '')
        nums = re.findall(r'\d+', text)
        if len(nums) == 2 and int(nums[0]) <= int(nums[1]):
            out.append((int(nums[0]), int(nums[1])))
        else:
            out.append(None)
    return out


POCKET_KEYS = {'どうぐ': ('どうぐ', 'とうぐ'), 'モンスターボール': ('モンスタ', 'ンスター', 'ボール'),
               'わざマシン': ('わざ', 'マシン'), 'きのみ': ('きのみ',), 'たいせつなもの': ('たいせつ', 'せつな')}


def pocket(lines):
    for l in lines:
        if l['y'] < 110 and 150 < l['x'] < 650:
            for p in POCKETS:
                if any(eevee_io.normalized(k) in l['text'] for k in POCKET_KEYS[p]):
                    return p
    return None


ROWS = [226 + 45 * i for i in range(9)]   # bag list row centres (1280x720 frame)


def cursor_row(im):
    """Index of the bag list row with the red cursor arrow (x 100-150), or None."""
    best, score = None, 0.0
    for i, cy in enumerate(ROWS):
        region = im[cy - 18:cy + 18, 100:150].astype(int)
        red = ((region[:, :, 2] > 110) & (region[:, :, 1] < 60) & (region[:, :, 0] < 60)).mean()
        if red > score:
            best, score = i, red
    return best if score > 0.03 else None


def row_text(im, i):
    """OCR of one bag row, cropped and upscaled (the full-frame OCR reads the list as columns)."""
    cy = ROWS[i]
    crop = cv2.resize(im[cy - 22:cy + 22, 140:690], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    tmp = ROOT / 'rowcrop.png'
    cv2.imencode('.png', crop)[1].tofile(str(tmp))
    return ''.join(l['text'] for l in eevee_io.reader('text', tmp)).replace(' ', '')


def cursor_on(im, lines, label):
    i = cursor_row(im)
    return i is not None and eevee_io.normalized(label) in eevee_io.normalized(row_text(im, i))


PARTY = {0: (100, 550, 100), 1: (100, 550, 352)}          # active slots: (x0, x1, top y)
FOES = {'up': (775, 1165, 76), 'down': (800, 1190, 176)}  # opponent HP boxes


PARTY_MID = {0: 180, 1: 430}   # vertical middle of the left (active) party panels


def party_selected(im, slot):
    """Left party panels are silver even when not selected; the selected one has an extra outline just
    outside its left edge (x~90-95)."""
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    y = PARTY_MID[slot]
    return int(g[y - 20:y + 20, 89:96].max(axis=1).mean()) > 90


def foe_selected(im, where):
    """Opponent HP boxes glow red/pink when targeted."""
    x0, x1, y0 = FOES[where]
    band = im[max(y0 - 8, 0):y0 + 8, x0 + 40:x1 - 40].astype(int)
    red = (band[:, :, 2] > 170) & (band[:, :, 2] - band[:, :, 1] > 50)
    return float(red.any(axis=0).mean()) > 0.5


def lit(im, x0, x1, y0):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    band = g[max(y0 - 6, 0):y0 + 6, x0 + 40:x1 - 40]
    return float((band.max(axis=0) > 120).mean())


# ---- operations ----
def open_bag_to(target):
    im, lines = frame()
    if not has(lines, 'どうする'):
        fail(im, 'コマンド選択の画面ではありません')
    press('RIGHT'); press('A', 2.0)
    for _ in range(6):
        im, lines = frame()
        p = pocket(lines)
        if p == target:
            return im, lines
        if p is None:
            fail(im, '袋の見出しを読めません')
        diff = (POCKETS.index(target) - POCKETS.index(p)) % len(POCKETS)
        press('RIGHT' if diff <= len(POCKETS) // 2 else 'LEFT', 1.2)
    fail(im, f'「{target}」の欄に移れません')


def put_cursor(row, label, forbid=None):
    """Move the bag cursor to list row `row`, then confirm the row text contains `label`."""
    for _ in range(12):
        im, lines = frame()
        i = cursor_row(im)
        if i is None:
            fail(im, 'カーソルの位置が分かりません')
        if i == row:
            text = eevee_io.normalized(row_text(im, i))
            if forbid and eevee_io.normalized(forbid) in text:
                fail(im, f'「{forbid}」の行なので中止')
            labels = label if isinstance(label, tuple) else (label,)
            if not any(eevee_io.normalized(k) in text for k in labels):
                fail(im, f'{row + 1}行目が「{label}」ではありません（{text}）')
            return im, lines
        press('DOWN' if i < row else 'UP', 0.6)
    fail(im, f'カーソルを「{label}」に合わせられません')


def heal(slot):
    open_bag_to('どうぐ')
    put_cursor(0, ('すごいキ', 'いキズ', 'いキス', 'キスぐ', 'キズぐ'))
    press('A', 1.2); press('A', 2.0)                       # つかう -> party screen
    for _ in range(4):
        im, lines = frame()
        if not has(lines, 'どのポケモン'):
            fail(im, '回復する相手を選ぶ画面になりません')
        if party_selected(im, slot) and not party_selected(im, 1 - slot):
            break
        press('DOWN' if slot == 1 else 'UP', 0.8)
    else:
        fail(im, f'手持ちの{slot}番目を選べません')
    press('A', 2.5)
    im, lines = frame()
    keep(im, f'heal{slot}')
    press('A', 2.5)                                        # close 「〜回復した！」
    print(json.dumps({'healed': slot, 'msg': [l['text'] for l in lines if 'かいふく' in l['text'] or '回復' in l['text']]},
                     ensure_ascii=False))


def target(where):
    """On the target screen: move to the upper/lower opponent and confirm only when it glows."""
    for _ in range(3):
        im, _ = frame()
        if foe_selected(im, where):
            press('A', 2.5)
            print(json.dumps({'target': where}))
            return
        press('DOWN' if where == 'down' else 'UP', 1.0)
    fail(im, '狙う相手を選べません')


def move(slot, where):
    """たたかう -> move slot (1-4) -> target, checked."""
    im, lines = frame()
    if not has(lines, 'どうする'):
        fail(im, 'コマンド選択の画面ではありません')
    press('A', 1.2)
    if slot in (2, 4): press('RIGHT')
    if slot in (3, 4): press('DOWN')
    press('A', 1.5)
    target(where)


def ball(where):
    open_bag_to('モンスターボール')
    put_cursor(3, ('ハイパー', 'イパー', 'イ/弋ー', '/、イ'), forbid='マスタ')
    im, lines = frame()
    if cursor_row(im) != 3:
        fail(im, 'ハイパーボールの行から動いたので中止')
    press('A', 1.2); press('A', 2.0)                       # つかう -> target
    for _ in range(3):
        im, _ = frame()
        if foe_selected(im, where):
            break
        press('DOWN' if where == 'down' else 'UP', 1.0)
    else:
        fail(im, '投げる相手を選べません')
    keep(im, f'ball-{where}')
    press('A', 3.0)
    print(json.dumps({'ball': where}))


def hp():
    im, lines = frame()
    print(json.dumps({'command': has(lines, 'どうする'), 'hp': active_hp(im)}, ensure_ascii=False))
    return im, lines


def wait_command(limit=35):
    """Press B until the command menu ('どうする') or a party prompt ('えらんで') shows; report the state."""
    for i in range(limit):
        im, lines = frame()
        if has(lines, 'どうする') or has(lines, 'えらんでください'):
            state = 'command' if has(lines, 'どうする') else 'party'
            foes = [l['text'] for l in lines if l['x'] > 760 and l['y'] < 110 or (l['x'] > 760 and 170 < l['y'] < 210)]
            print(json.dumps({'state': state, 'hp': active_hp(im) if state == 'command' else None,
                              'foes': foes}, ensure_ascii=False))
            return state
        if has(lines, 'スナッチした'):
            keep(im, 'snagged')
        press('B', 1.5)
    keep(im, 'wait-timeout')
    print(json.dumps({'state': 'unknown'}))
    return None


def autoheal(ratio):
    im, lines = frame()
    for slot, v in enumerate(active_hp(im)):
        if v and 0 < v[0] < v[1] * ratio:
            heal(slot)
            return
    print(json.dumps({'healed': None, 'hp': active_hp(im)}))


if __name__ == '__main__':
    cmd, *a = sys.argv[1:] or ['hp']
    if cmd == 'hp': hp()
    elif cmd == 'heal': heal(int(a[0]))
    elif cmd == 'autoheal': autoheal(float(a[0]) if a else 0.6)
    elif cmd == 'wait': wait_command()
    elif cmd == 'move': move(int(a[0]), a[1] if len(a) > 1 else 'up')
    elif cmd == 'ball': ball(a[0] if a else 'down')
    else: raise SystemExit(__doc__)
