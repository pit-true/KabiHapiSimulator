"""Wii menu -> GameCube disc channel -> XD title, driven by XD_Remote_NX (wiimenu-gcn-hack pointer).
Run while XD_Remote_NX is running in NXMC.  python wii_boot.py"""
import time
import cv2
from nxmc import pad, ROOT
import pointer as P

REFS = {name: cv2.imread(str(ROOT / 'refs' / f'{name}.png')) for name in ('menu_gc_tile', 'channel_logo')}
GC_TILE = (255, 140)      # disc drive channel tile on the Wii menu (1280x720 capture)
START_BTN = (840, 580)    # 「はじめる」, aim a little high because the pointer drifts down

def seen(im, name):
    _, v, _, _ = cv2.minMaxLoc(cv2.matchTemplate(im, REFS[name], cv2.TM_CCOEFF_NORMED))
    return v > .8

def screen():
    im = P.frame()
    for name in REFS:
        if seen(im, name):
            return name
    return None

def boot():
    for _ in range(6):
        s = screen()
        print('screen', s, flush=True)
        if s == 'menu_gc_tile':
            P.goto(*GC_TILE, then='A'); time.sleep(3)
        elif s == 'channel_logo':
            P.goto(*START_BTN, then='A'); time.sleep(12)
            pad({'op': 'press', 'keys': ['A'], 'duration': .1, 'wait': 15})  # health & safety screen
            return 'launched'
        else:
            time.sleep(2)
    raise RuntimeError('Wii menu / disc channel not recognised')

if __name__ == '__main__':
    print(boot())
