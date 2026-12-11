"""Keep a short rolling record of the next route 46 battle for diagnosis."""
import os
import time
from pathlib import Path

import cv2
import vcam

out = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee' / 'remote' / 'zabu-observe'
out.mkdir(parents=True, exist_ok=True)
start = time.monotonic()
index = 0
while time.monotonic() - start < 300:
    image = cv2.resize(vcam.frame(), (640, 360))
    filename = out / f'frame-{index % 60:02}.jpg'
    cv2.imwrite(str(filename), image, [cv2.IMWRITE_JPEG_QUALITY, 75])
    index += 1
    time.sleep(2.5)
print(f'Captured {index} frames; last 60 are in {out}', flush=True)
