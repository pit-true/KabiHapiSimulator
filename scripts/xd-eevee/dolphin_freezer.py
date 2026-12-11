"""Find a 1P フリーザー + 2P ファイヤー matchup and measure 5 one-minute windows at the command menu."""
import dolphin_cli as d
import eevee_io as io

d.call({'op': 'load', 'slot': 3}); d.call({'op': 'wait', 'frames': 10})
for i in range(300):
    d.call({'op': 'press', 'keys': ['B'], 'frames': 6, 'wait': 40})
    d.call({'op': 'press', 'keys': ['A'], 'frames': 6, 'wait': 90})
    lines = io.reader('text', d.shot(small=False))
    left = [io.normalized(l['text']) for l in lines if l['x'] < 320]
    right = [io.normalized(l['text']) for l in lines if l['x'] >= 320]
    if any('フリー' in x for x in left) and any('ファイヤ' in x for x in right):
        print('found at', i, left, right, flush=True)
        d.call({'op': 'save', 'slot': 6})
        d.call({'op': 'press', 'keys': ['A'], 'frames': 6, 'wait': 2400})
        r = [d.call({'op': 'measure', 'frames': 3600}, timeout=900)['advances'] for _ in range(5)]
        print('fire+freezer per minute', r, 'per frame', [round(x / 3600, 2) for x in r],
              'per sec', round(sum(r) / 18000 * 59.94), flush=True)
        break
else:
    print('not found in 300 rerolls')
