"""Use the remaining ドキドキのかおり on slot-2 Pokémon via XD_Remote_NX, verifying each screen by OCR."""
import os, sys, time
import cv2
import nxmc
from eevee_io import normalized, reader

R = os.path.join(os.environ['LOCALAPPDATA'], 'XD-Eevee', 'remote')
P = lambda k, w=.8: nxmc.pad({'op': 'press', 'keys': [k], 'duration': .1, 'wait': w})

def text():
    nxmc.pad({'op': 'capture'})
    p = os.path.join(R, 'frame.png'); im = cv2.imread(p)
    p2 = os.path.join(R, 'frame2.png'); cv2.imwrite(p2, cv2.resize(im, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
    return ' '.join(normalized(l['text']) for l in reader('text', p) + reader('text', p2))

def until(words, key='B', tries=8, wait=.8):
    for _ in range(tries):
        t = text()
        if any(normalized(w) in t for w in words): return t
        P(key, wait)
    raise SystemExit('not reached: ' + '/'.join(words) + ' | ' + t[:200])

def field():
    for _ in range(10):
        t = text()
        if not any(w in t for w in ('ポケモン', 'もちもの', 'たいせつ', 'コロン', 'ヒメグマ', 'マッサージ', 'レポート', 'p★da', 'pda')):
            return
        P('B', .8)

uses = int(sys.argv[1]) if len(sys.argv) > 1 else 1
for n in range(uses):
    field()
    P('START', 1.2)
    t = until(['もちもの'], key='START')
    for _ in range(5):            # move cursor to もちもの by reading the highlighted row is hard; go to top then down 2
        P('UP', .3)
    P('DOWN', .4); P('DOWN', .4); P('A', 1.5)
    until(['たいせつなもの', 'どうぐ', 'ボール', 'きのみ', 'わざマシン'], key='A', tries=2)
    for _ in range(6):
        if 'たいせつなもの' in text(): break
        P('LEFT', .7)
    for _ in range(8): P('UP', .25)
    for _ in range(5): P('DOWN', .3)     # クレインメモ1..5 -> コロンケース
    P('A', 1.2)
    t = until(['どのかおり', 'コロンケース'], key='A', tries=2)
    for _ in range(4): P('UP', .3)
    P('DOWN', .4); P('DOWN', .4); P('A', 1.5)   # ドキドキのかおり
    until(['どのポケモン'], key='A', tries=2)
    P('UP', .4); P('DOWN', .5); P('A', 2.0)     # top slot, then down to slot 2 (ヒメグマ)
    t = text()
    print(n + 1, 'マッサージ' in t, t[:120], flush=True)
    for _ in range(4): P('A', 1.0)
field()
