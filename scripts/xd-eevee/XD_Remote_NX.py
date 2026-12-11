"""NX Macro Controller v2.13: file-driven remote pad for non-elevated tools.
Requests: %LOCALAPPDATA%\\XD-Eevee\\remote\\cmd-*.json -> res-*.json
  {"op":"press","keys":["A"],"duration":0.1,"wait":0.5}
  {"op":"capture"}  -> remote\\frame.png
  {"op":"stop"}
"""
import json
import os
import time
from pathlib import Path
from Commands.Keys import Button, Hat, Direction, Stick
from Commands.PythonCommands.XD_Story_NX import XD_Story_Auto

KEYS = {'A': Button.A, 'B': Button.B, 'X': Button.X, 'Y': Button.Y, 'L': Button.L, 'R': Button.R,
        'Z': Button.ZR, 'START': Button.PLUS, 'HOME': Button.HOME,
        'ZL': Button.ZL, 'MINUS': Button.MINUS,
        'UP': Hat.TOP, 'DOWN': Hat.BTM, 'LEFT': Hat.LEFT, 'RIGHT': Hat.RIGHT,
        'SUP': Direction.UP, 'SDOWN': Direction.DOWN, 'SLEFT': Direction.LEFT, 'SRIGHT': Direction.RIGHT,
        'SUPRIGHT': Direction.UP_RIGHT, 'SUPLEFT': Direction.UP_LEFT,
        'SDOWNRIGHT': Direction.DOWN_RIGHT, 'SDOWNLEFT': Direction.DOWN_LEFT,
        'SLOWLEFT': Direction(Stick.LEFT, 180, 0.1),
        'SLOWRIGHT': Direction(Stick.LEFT, 0, 0.12),
        'SLOWRIGHT14': Direction(Stick.LEFT, 0, 0.14),
        'SLOWRIGHT16': Direction(Stick.LEFT, 0, 0.16),
        'SLOWRIGHT18': Direction(Stick.LEFT, 0, 0.18),
        'SLOWUP14': Direction(Stick.LEFT, 90, 0.14),
        'SLOWDOWN': Direction(Stick.LEFT, -90, 0.1)}

class RemotePad(XD_Story_Auto):
    NAME = 'XD_Remote_NX'

    def do(self):
        import cv2
        d = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee' / 'remote'
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob('cmd-*.json'):
            old.unlink()
        (d / 'alive').write_text(str(time.time()))
        print('XD_Remote_NX ready', flush=True)
        while True:
            for f in sorted(d.glob('cmd-*.json')):
                res = d / f.name.replace('cmd-', 'res-')
                try:
                    q = json.loads(f.read_text(encoding='utf8'))
                    op = q['op']
                    if op == 'press':
                        b = [KEYS[k] for k in q['keys']]
                        self.press(b[0] if len(b) == 1 else b,
                                   duration=float(q.get('duration', .1)), wait=float(q.get('wait', .3)))
                        out = 'ok'
                    elif op == 'capture':
                        frame = self.camera.readFrame()
                        if frame is None or not frame.size:
                            raise RuntimeError('no frame')
                        cv2.imencode('.png', frame)[1].tofile(str(d / 'frame.png'))
                        out = str(d / 'frame.png')
                    elif op == 'burst':
                        # Grab frames at full camera rate while standing still and save them half-size
                        # as one strip image; analysis happens on the PC side (keeps this process light).
                        import numpy as np
                        frames = []
                        t0 = time.time()
                        while time.time() - t0 < float(q.get('seconds', 3.0)) and len(frames) < 60:
                            f = self.camera.readFrame()
                            if f is not None:
                                frames.append(cv2.resize(f, (640, 360)))
                            time.sleep(0.03)
                        cv2.imencode('.png', np.vstack(frames))[1].tofile(str(d / 'burst.png'))
                        out = {'frames': len(frames), 'path': str(d / 'burst.png')}
                    elif op == 'walkmash':
                        # Same as XD_Story_NX.mashB_run: hold the stick while tapping B concurrently.
                        import asyncio
                        dirs = {'UP': Direction.UP, 'DOWN': Direction.DOWN, 'LEFT': Direction.LEFT, 'RIGHT': Direction.RIGHT}
                        b, t = dirs[q['dir']], float(q['seconds'])
                        async def run():
                            self.hold(b, wait=0.0); await asyncio.sleep(t); self.holdEnd(b)
                        async def mash():
                            s0 = time.perf_counter()
                            while time.perf_counter() - s0 <= t - 0.2:
                                self.press(Button.B, duration=0.01, wait=0.0)
                        async def main():
                            await asyncio.gather(run(), mash())
                        asyncio.run(main())
                        out = 'ok'
                    elif op == 'seq':
                        # Named fixed operation (scripts/xd-eevee/xdops.json) executed here in one call:
                        # ["press", "A+B", duration, wait] / ["hold", "UP", seconds, wait] / ["sleep", seconds]
                        stick = {'UP': 'SUP', 'DOWN': 'SDOWN', 'LEFT': 'SLEFT', 'RIGHT': 'SRIGHT',
                                 'UPLEFT': 'SUPLEFT', 'UPRIGHT': 'SUPRIGHT', 'DOWNLEFT': 'SDOWNLEFT',
                                 'DOWNRIGHT': 'SDOWNRIGHT'}
                        for st in q['steps']:
                            if st[0] == 'press':
                                b = [KEYS[k] for k in st[1].split('+')]
                                self.press(b[0] if len(b) == 1 else b, duration=float(st[2]), wait=float(st[3]))
                            elif st[0] == 'hold':
                                self.press(KEYS[stick[st[1]]], duration=float(st[2]), wait=float(st[3]))
                            elif st[0] == 'sleep':
                                self.wait(float(st[1]))
                            else:
                                raise ValueError(st)
                        out = 'ok'
                    elif op == 'stop':
                        out = 'stopping'
                    else:
                        raise ValueError(op)
                    data = {'ok': True, 'result': out}
                except Exception as e:
                    data = {'ok': False, 'error': repr(e)}
                    op = None
                f.unlink()
                tmp = res.with_suffix('.tmp')
                tmp.write_text(json.dumps(data), encoding='utf8')
                tmp.replace(res)
                if op == 'stop':
                    return
            (d / 'alive').write_text(str(time.time()))
            self.wait(0.03)
