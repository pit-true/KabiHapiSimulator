"""Read NXMC's game video directly from the NX2 Virtual Camera (no macro round trip)."""
import time
import cv2

_cap = None


def cap(index=1):
    global _cap
    if _cap is None:
        _cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        _cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        _cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        _cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return _cap


def frame(fresh=True):
    # DirectShow queues frames; drain for a moment so the returned frame is current, not seconds old.
    c = cap()
    if fresh:
        t0 = time.time()
        while time.time() - t0 < 0.12:
            c.grab()
    ok, f = c.read()
    if not ok:
        raise RuntimeError('NX2 Virtual Camera から映像を取れません')
    return f


def burst(seconds=3.0, interval=1 / 30):
    out, t0 = [], time.time()
    while time.time() - t0 < seconds:
        out.append(frame(fresh=not out))
        time.sleep(interval)
    return out
