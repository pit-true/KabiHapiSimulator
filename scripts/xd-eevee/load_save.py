"""From anywhere in the title flow, load the XD save and stop on the field (screen-checked via OCR)."""
import os, time
import cv2
import nxmc
from eevee_io import normalized, reader
R = os.path.join(os.environ['LOCALAPPDATA'], 'XD-Eevee', 'remote')
P = lambda k, w=.8, d=.12: nxmc.pad({'op': 'press', 'keys': k.split('+'), 'duration': d, 'wait': w})
def text():
    nxmc.pad({'op': 'capture'})
    return normalized(' '.join(l['text'] for l in reader('text', os.path.join(R, 'frame.png'))))
for _ in range(40):
    t = text()
    if ('はじめても' in t or 'よろしい' in t) and ('ダーク' in t or 'なまえ' in t):
        P('UP', .6); P('A', 9.0)
        for _ in range(4): P('B', .5)
        print('loaded'); break
    if 'pressstart' in t.replace(' ', '') or ('press' in t and 'start' in t): P('START', 2.0); continue
    if 'レポートした' in t or 'あそぶ' in t:   # title menu: cursor starts on つづきをあそぶ
        P('A', 2.5); continue
    if 'メモリー' in t or 'カード' in t: P('A', 2.0); continue
    P('B', 1.0)
else:
    print('not loaded:', t[:120])
