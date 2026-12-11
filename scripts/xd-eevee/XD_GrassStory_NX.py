"""NX Macro Controller v2.13 entry point: resume the XD story macro for the「くさ」save.

Reads %LOCALAPPDATA%\\XD-Eevee\\grass-story.json:
  {"start": 22, "stop": 22, "potion": 9, "duskull": "捕獲"}
start/stop are story route numbers (the macro saves a report after the stop route).
duskull is the 設定2 choice for ルート22 (捕獲 / 捕獲＆育成 / 捕獲しない); keep 捕獲 after
route 22 so the dark-Pokémon count stays right. Other 設定2 items use the macro defaults.
"""
import json
import os
from pathlib import Path
from Commands.PythonCommands.XD_Story_NX import XD_Story_Auto


class GrassStory(XD_Story_Auto):
    NAME = 'XD_GrassStory_NX'

    def do(self):
        root = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
        conf = json.loads((root / 'grass-story.json').read_text(encoding='utf8'))
        start, stop, potion = int(conf['start']), int(conf['stop']), int(conf['potion'])
        duskull = conf.get('duskull', '捕獲')
        original = self.dialogue6widget

        def settings(title, fields):
            if title == '設定1':
                return [fields[0][2][start], fields[1][2][stop], 'くさ', 'ボタン', potion, 'XD_Story', False]
            if title == '設定2':
                values = [field[-1] if field[0] != 'Check' else True for field in fields]
                values[4] = duskull
                return values
            return original(title, fields)

        print(f'くさのデータでストーリー再開: 開始{start} 停止{stop} 回復{potion} ヨマワル{duskull}', flush=True)
        self.dialogue6widget = settings
        try:
            super().do()
        finally:
            self.dialogue6widget = original
