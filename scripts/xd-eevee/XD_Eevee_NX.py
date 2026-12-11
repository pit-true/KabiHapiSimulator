"""NX Macro Controller v2.13 entry point. The child owns planning and timing."""
import json
import os
import subprocess
from pathlib import Path
from Commands.Keys import Button, Hat
from Commands.PythonCommands.XD_Story_NX import XD_Story_Auto

class EeveeAutomation(XD_Story_Auto):
    NAME = 'XD_Eevee_NX'
    def do(self):
        import cv2
        root = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
        runtime = json.loads((root/'runtime.json').read_text(encoding='utf8'))
        child = subprocess.Popen([runtime['python'], '-u', str(root/'eevee_run.py')],
                                 cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 encoding='utf8', creationflags=subprocess.CREATE_NO_WINDOW)
        keys = {'A': Button.A, 'B': Button.B, 'X': Button.X, 'START': Button.PLUS,
                'UP': Hat.TOP, 'DOWN': Hat.BTM, 'LEFT': Hat.LEFT, 'RIGHT': Hat.RIGHT}
        try:
            for line in child.stdout:
                request = json.loads(line)
                op = request['op']
                if op == 'press':
                    buttons = [keys[k] for k in request['keys']]
                    self.press(buttons[0] if len(buttons)==1 else buttons,
                               duration=request['duration'], wait=request['wait'])
                elif op == 'capture':
                    frame = self.camera.readFrame()
                    if frame is None or not frame.size: raise RuntimeError('NXMCから映像を受け取れません')
                    dest = root/'frame.png'
                    cv2.imencode('.png', frame)[1].tofile(str(dest))
                elif op == 'log':
                    print(request['message'], flush=True)
                elif op == 'story':
                    # The verified Eevee was saved at the battle machine.
                    # Use the story macro's own reset/load flow with explicit route options.
                    original = self.dialogue6widget
                    def settings(title, fields):
                        if title == '設定1':
                            start=int((root/'story-start').read_text().strip()) if (root/'story-start').exists() else 1
                            potion=int((root/'story-potion').read_text().strip()) if (root/'story-potion').exists() else 0
                            # Route 77 begins after route 76 is saved. Stop there in the
                            # macro itself, independent of the external polling guard.
                            return [fields[0][2][start],fields[1][2][76],'ころ','ボタン',potion,'XD_Story',False]
                        if title == '設定2':
                            return [field[-1] if field[0]!='Check' else True for field in fields]
                        return original(title, fields)
                    self.dialogue6widget = settings
                    try: super().do()
                    finally: self.dialogue6widget = original
                else: raise ValueError(op)
                child.stdin.write('ok\n')
                child.stdin.flush()
            if child.wait()!=0: raise RuntimeError('イーブイ自動化が途中で止まりました。%LOCALAPPDATA%\\XD-Eevee\\run.log を確認してください')
        finally:
            if child.poll() is None: child.kill()
            child.wait()
