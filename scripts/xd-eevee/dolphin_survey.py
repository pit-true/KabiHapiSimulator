"""Survey RNG consumption at the battle command menu for いますぐバトル 2人でバトル さいきょう parties."""
import json, os, sys, time
import dolphin_cli as d
import eevee_io as io

OUT = os.path.join(d.D, 'survey.jsonl')

def names():
    p = d.shot(small=False)
    lines = io.reader('text', p)
    return [io.normalized(l['text']) for l in lines if l['x'] > 60 and l['y'] > 200]

def run(n):
    if os.environ.get('LOAD','1')=='1':
        d.call({'op': 'load', 'slot': 3}); d.call({'op': 'wait', 'frames': 10})
    for i in range(n):
        d.call({'op': 'press', 'keys': ['B'], 'frames': 6, 'wait': 40})
        d.call({'op': 'press', 'keys': ['A'], 'frames': 6, 'wait': 90})
        party = names()
        d.call({'op': 'press', 'keys': ['A'], 'frames': 6, 'wait': 1500})       # はい -> intro
        m = d.call({'op': 'measure', 'frames': 1200}, timeout=900)
        rec = {'party': party, 'per_frame': round(m['advances'] / 1200, 2)}
        open(OUT, 'a', encoding='utf8').write(json.dumps(rec, ensure_ascii=False) + '\n')
        print(rec, flush=True)
        # forfeit: Start, Down, A ; result menu: Down (対戦をやめる), A -> difficulty ; A -> party screen
        d.call({'op': 'press', 'keys': ['Start'], 'frames': 6, 'wait': 60})
        d.call({'op': 'press', 'keys': ['Down'], 'frames': 6, 'wait': 20})
        d.call({'op': 'press', 'keys': ['A'], 'frames': 6, 'wait': 900})
        d.call({'op': 'press', 'keys': ['Down'], 'frames': 6, 'wait': 20})
        d.call({'op': 'press', 'keys': ['A'], 'frames': 6, 'wait': 400})
        d.call({'op': 'press', 'keys': ['A'], 'frames': 6, 'wait': 120})

if __name__ == '__main__':
    run(int(sys.argv[1]))
