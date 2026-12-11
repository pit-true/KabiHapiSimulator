"""Wii menu pointer (wiimenu-gcn-hack): stick velocity integrates into the pointer, no deadzone.
Closed loop: locate the hand by template, nudge the stick, verify, then press A."""
import os, sys, time
import cv2
from nxmc import pad, REMOTE

TPLS = [cv2.imread(str(REMOTE.parent / n)) for n in ('pointer.png', 'pointer_light.png')]
TPL = TPLS[0]

def frame():
    pad({'op': 'capture'})
    return cv2.imread(str(REMOTE / 'frame.png'))

def locate(im):
    best = (0, None)
    for t in TPLS:  # dark and light backgrounds
        _, v, _, p = cv2.minMaxLoc(cv2.matchTemplate(im, t, cv2.TM_CCOEFF_NORMED))
        best = max(best, (v, p), key=lambda b: b[0])
    v, p = best
    return (p[0] + 12, p[1] + 5) if v > .8 else None  # fingertip

def nudge(key, sec):
    pad({'op': 'press', 'keys': [key], 'duration': sec, 'wait': .15})

def centre():
    # The pointer clamps at the edges (about 0.8 s edge to edge), so park it and come back.
    for key, sec in (('SLEFT', 1.5), ('SRIGHT', .6), ('SUP', 1.0), ('SDOWN', .4)):
        nudge(key, sec)

def goto(tx, ty, tol=25, tries=25, then=None):
    for _ in range(tries):
        p = locate(frame())
        if p is None:
            centre(); continue
        dx, dy = tx - p[0], ty - p[1]
        if abs(dx) <= tol and abs(dy) <= tol:
            if then:  # act at once: the pointer drifts down ~11 px/s with the stick at rest
                pad({'op': 'press', 'keys': [then], 'duration': .1, 'wait': .5})
            return p
        # ~0.05 screen units per frame at full tilt; tune by observing, keep pulses short.
        print('at', p, 'target', (tx, ty), flush=True)
        if abs(dx) > tol: nudge('SRIGHT' if dx > 0 else 'SLEFT', min(.3, max(.02, .7 * abs(dx) / 1370)))
        if abs(dy) > tol: nudge('SDOWN' if dy > 0 else 'SUP', min(.3, max(.02, .7 * abs(dy) / 1300)))
    raise RuntimeError('pointer did not reach target')

if __name__ == '__main__':
    x, y = int(sys.argv[1]), int(sys.argv[2])
    print(goto(x, y, then=sys.argv[3] if len(sys.argv) > 3 else None))
