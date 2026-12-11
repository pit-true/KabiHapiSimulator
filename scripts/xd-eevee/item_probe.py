"""Print {"player":[x,y],"item":[x,y]} for the blinking floor item (NX2 Virtual Camera, ~3 s still burst).
Called by the patched XD_Story_NX (story39) as a separate process so the 32-bit macro stays light."""
import json, sys
import vcam, item_finder
fs = vcam.burst(float(sys.argv[1]) if len(sys.argv) > 1 else 3.0)
p, item, score = item_finder.locate(fs)
print(json.dumps({'player': p, 'item': item, 'score': round(score, 1), 'frames': len(fs)}))
