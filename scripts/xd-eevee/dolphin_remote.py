"""Felk/dolphin scripting: file-driven remote for Pokemon XD (GXXJ01) RNG research.
Requests: %LOCALAPPDATA%\\XD-Eevee\\dolphin\\cmd-*.json -> res-*.json
  {"op":"press","keys":["A"],"frames":6,"wait":30}   hold keys, release, wait frames
  {"op":"stick","x":0.0,"y":-1.0,"frames":10,"wait":10}
  {"op":"wait","frames":60}
  {"op":"measure","frames":600}   RNG advances per frame over N frames (seed polled each frame)
  {"op":"shot"}                   next drawn frame -> dolphin\\shot.bmp
  {"op":"save","slot":1} / {"op":"load","slot":1}
  {"op":"seed"}
The seed lives at 0x804C5B28 (pointer 0x804C5B2C = r13-0x7814, r13 = 0x804CD340).
"""
import json
import os
import struct
import traceback

D = os.path.join(os.path.expanduser('~'), 'AppData', 'Local', 'XD-Eevee', 'dolphin')
os.makedirs(D, exist_ok=True)
open(os.path.join(D, 'started'), 'w').write('ok')
try:
    from dolphin import controller, event, memory, savestate
except Exception:
    open(os.path.join(D, 'error.txt'), 'w').write(traceback.format_exc())
    raise
PTR = 0x804C5B2C
MASK = 0xffffffff
A, B = 214013, 2531011


def distance(s, t):
    d, a, c = 0, A, B
    for i in range(32):
        if (s ^ t) & (1 << i):
            d |= 1 << i
            s = (s * a + c) & MASK
        a, c = a * a & MASK, c * (1 + a) & MASK
    return d


def seed():
    p = memory.read_u32(PTR)
    if not 0x80000000 <= p < 0x81800000:
        p = 0x804C5B28
    return p, memory.read_u32(p)


def write_bmp(path, w, h, data):
    # framedrawn gives RGBA rows top-down; BMP wants BGR bottom-up, rows padded to 4 bytes.
    row = (w * 3 + 3) & ~3
    out = bytearray()
    for y in range(h - 1, -1, -1):
        r = data[y * w * 4:(y + 1) * w * 4]
        line = bytearray(w * 3)
        line[0::3] = r[2::4]
        line[1::3] = r[1::4]
        line[2::3] = r[0::4]
        out += line + b'\0' * (row - w * 3)
    hdr = struct.pack('<2sIHHI', b'BM', 54 + len(out), 0, 0, 54)
    dib = struct.pack('<IiiHHIIiiII', 40, w, h, 1, 24, 0, len(out), 2835, 2835, 0, 0)
    with open(path, 'wb') as f:
        f.write(hdr + dib + out)


def reply(name, data):
    res = os.path.join(D, name.replace('cmd-', 'res-'))
    with open(res + '.tmp', 'w') as f:
        json.dump(data, f)
    os.replace(res + '.tmp', res)


frame = 0
prev = 0
WANT = [False]
GOT = []


def _drawn(w, h, data):
    if WANT[0] and not GOT:
        GOT.append((w, h, bytes(data)))


event.on_framedrawn(_drawn)
NEUTRAL = {'StickX': 0.0, 'StickY': 0.0, 'CStickX': 0.0, 'CStickY': 0.0}
try:
    while True:
        await event.frameadvance()
        frame += 1
        with open(os.path.join(D, 'alive'), 'w') as f:
            f.write(str(frame))
        cmds = sorted(n for n in os.listdir(D) if n.startswith('cmd-') and n.endswith('.json'))
        if not cmds:
            controller.set_gc_buttons(0, dict(NEUTRAL))
            _, prev = seed()
            continue
        name = cmds[0]
        path = os.path.join(D, name)
        try:
            q = json.load(open(path))
            os.remove(path)
            op = q['op']
            out = {}
            if op in ('press', 'stick', 'wait', 'measure'):
                hold = int(q.get('frames', 6)) if op in ('press', 'stick') else 0
                total = hold + int(q.get('wait', 0)) + (int(q.get('frames', 0)) if op in ('wait', 'measure') else 0)
                inputs = dict(NEUTRAL)
                if op == 'press':
                    for k in q['keys']:
                        inputs[k] = True
                if op == 'stick':
                    inputs['StickX'] = float(q.get('x', 0))
                    inputs['StickY'] = float(q.get('y', 0))
                per = []
                _, prev = seed()
                for i in range(total):
                    controller.set_gc_buttons(0, inputs if i < hold else dict(NEUTRAL))
                    await event.frameadvance()
                    frame += 1
                    _, s = seed()
                    per.append(distance(prev, s))
                    prev = s
                out = {'frames': total, 'advances': sum(per), 'max': max(per) if per else 0,
                       'seed': '%08X' % prev}
                if op == 'measure':
                    out['per_frame'] = sum(per) / max(1, len(per))
                    out['hist'] = sorted({v: per.count(v) for v in set(per)}.items(), key=lambda kv: -kv[1])[:8]
            elif op == 'shot':
                got = GOT
                got.clear()
                WANT[0] = True
                for _ in range(120):
                    await event.frameadvance()
                    frame += 1
                    if got:
                        break
                WANT[0] = False
                if not got:
                    raise TimeoutError('no frame drawn')
                w, h, data = got[0]
                open(os.path.join(D, 'shot.raw'), 'wb').write(data)
                out = {'w': w, 'h': h, 'n': len(data)}
            elif op == 'seed':
                p, s = seed()
                out = {'ptr': '%08X' % p, 'seed': '%08X' % s, 'frame': frame}
            elif op == 'save':
                savestate.save_to_slot(int(q['slot']))
            elif op == 'load':
                savestate.load_from_slot(int(q['slot']))
            else:
                raise ValueError(op)
            reply(name, {'ok': True, 'result': out})
        except Exception as e:
            reply(name, {'ok': False, 'error': repr(e)})
except BaseException:
    open(os.path.join(D, 'error.txt'), 'w').write(traceback.format_exc())
    raise
