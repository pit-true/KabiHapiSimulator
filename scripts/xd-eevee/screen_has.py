"""Exit 0 if any of the given words is on the NX2 Virtual Camera screen (Windows OCR), else 1."""
import os, sys
import cv2
import vcam
from eevee_io import normalized, reader
p = os.path.join(os.environ['LOCALAPPDATA'], 'XD-Eevee', 'screen_has.png')
cv2.imwrite(p, vcam.frame())
t = normalized(''.join(l['text'] for l in reader('text', p)))
print(t[:80])
sys.exit(0 if any(normalized(w) in t for w in sys.argv[1:]) else 1)
