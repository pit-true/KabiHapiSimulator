"""Locate a blinking floor item and the player in a burst of frames (no input sent while sampling).
Used by XD_Remote_NX ('item' op) and the patched XD_Story_NX story39."""
import cv2
import numpy as np


def player(f):
    # The player is the only tall dark figure on the bright arena floor.
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    m = (g < 100).astype(np.uint8)
    m[:250, :] = 0; m[600:, :] = 0; m[:, :80] = 0; m[:, -80:] = 0
    n, lab, st, cen = cv2.connectedComponentsWithStats(m)
    best = None
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if 150 < a < 6000 and 30 < h < 200 and w < 110 and h > w:
            if best is None or a > best[4]:
                best = (x, y, w, h, a)
    if not best:
        return None
    x, y, w, h, a = best
    return int(x + w // 2), int(y + h)        # feet


def locate(frames):
    """frames: BGR 1280x720 images taken while standing still. Works at half size in uint8 to keep the
    32-bit Poke-Controller process small; coordinates are returned in full-size pixels."""
    p = player(frames[-1])
    g = np.stack([cv2.cvtColor(cv2.resize(f, (640, 360), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for f in frames])
    d = g.max(0).astype(np.int16) - np.percentile(g, 50, axis=0).astype(np.int16)
    d[:160, :] = 0; d[310:, :] = 0   # floor only: above y=320 (full) is the waterfall
    if p:
        d[max(0, p[1] // 2 - 75):p[1] // 2 + 8, max(0, p[0] // 2 - 25):p[0] // 2 + 25] = 0
    d = cv2.GaussianBlur(d.astype(np.float32), (3, 3), 0)
    y, x = np.unravel_index(np.argmax(d), d.shape)
    item = (int(x * 2), int(y * 2)) if d[y, x] > 10 else None
    return p, item, float(d[y, x])
