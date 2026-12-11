"""Client for nxmc_bridge.ps1.  Usage: python nxmc.py <cmd> [key=value ...]
  python nxmc.py tree [text=1]          list NXMC / Poke-Controller UI elements
  python nxmc.py click name=実行        invoke a button (physical=1 for a real click)
  python nxmc.py select aid=comboBox1 item=Poke-Controller
  python nxmc.py get aid=richTextBox1   read a control's text
  python nxmc.py shot                   PrintWindow of NXMC -> bridge/shot.png
  python nxmc.py install                register the elevated task (one UAC prompt)
  python nxmc.py start                  start the bridge task (no prompt)
"""
import json, os, subprocess, sys, time, uuid, shutil
from pathlib import Path

ROOT = Path(os.environ['LOCALAPPDATA']) / 'XD-Eevee'
DIR = ROOT / 'bridge'
TASK = 'XD-NXMC-Bridge'
SCRIPT = ROOT / 'nxmc_bridge.ps1'

def call(q, timeout=20):
    DIR.mkdir(parents=True, exist_ok=True)
    rid = uuid.uuid4().hex[:8]
    tmp = DIR / f'tmp-{rid}'
    tmp.write_text(json.dumps(q, ensure_ascii=False), encoding='utf8')
    tmp.replace(DIR / f'req-{rid}.json')
    res = DIR / f'res-{rid}.json'
    end = time.time() + timeout
    while time.time() < end:
        if res.exists():
            try:
                data = json.loads(res.read_text(encoding='utf-8-sig'))
                res.unlink()
            except (PermissionError, ValueError):
                time.sleep(.05)
                continue
            return data
        time.sleep(.1)
    (DIR / f'req-{rid}.json').unlink(missing_ok=True)
    raise TimeoutError('bridge not responding (python nxmc.py start)')

def install():
    shutil.copy(Path(__file__).with_name('nxmc_bridge.ps1'), SCRIPT)
    reg = ROOT / 'nxmc_install.ps1'
    reg.write_text(
        "$a=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "
        f"'-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File \"{SCRIPT}\"'\n"
        "$p=New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest\n"
        "$s=New-ScheduledTaskSettingsSet -ExecutionTimeLimit 0 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew\n"
        f"Register-ScheduledTask -TaskName '{TASK}' -Action $a -Principal $p -Settings $s -Force\n",
        encoding='utf-8-sig')
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    f"Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"{reg}\"'"],
                   check=True)

def start():
    shutil.copy(Path(__file__).with_name('nxmc_bridge.ps1'), SCRIPT)
    subprocess.run(['schtasks', '/run', '/tn', TASK], check=True)
    for _ in range(50):
        try:
            return call({'cmd': 'ping'}, 2)
        except TimeoutError:
            pass
    raise TimeoutError('bridge did not start')


REMOTE = ROOT / 'remote'

def pad(q, timeout=30):
    """Send one request to the running XD_Remote_NX macro."""
    rid = f'{time.time_ns()}'
    tmp = REMOTE / f'tmp-{rid}'
    tmp.write_text(json.dumps(q), encoding='utf8')
    tmp.replace(REMOTE / f'cmd-{rid}.json')
    res = REMOTE / f'res-{rid}.json'
    end = time.time() + timeout
    while time.time() < end:
        if res.exists():
            try:
                data = json.loads(res.read_text(encoding='utf8'))
                res.unlink()
            except (PermissionError, ValueError):
                time.sleep(.05)  # writer still has the file open
                continue
            if not data['ok']:
                raise RuntimeError(data['error'])
            return data['result']
        time.sleep(.02)
    raise TimeoutError('XD_Remote_NX not running')

def toolbar():
    """Locate NXMC's toolbar controls from the UIA tree (positions change with window size)."""
    t = call({'cmd': 'tree'}, 60)['result']
    win = next(e for e in t if e['type'] == 'Window' and e['name'].startswith('NX Macro'))
    combos = sorted((e for e in t if e['type'] == 'ComboBox' and e['rect'] and e['win'] == win['name']),
                    key=lambda e: (e['rect'][1], e['rect'][0]))
    top = [c for c in combos if abs(c['rect'][1] - combos[0]['rect'][1]) < 5]
    run = min((e for e in t if e['type'] == 'Pane' and e['name'] in ('実行', '停止', '読込') and e['rect']),
              key=lambda e: e['rect'][1])
    return win, top, run

def run_macro(name):
    win, (cat, macro, port), run = toolbar()
    if run['name'] == '停止':
        raise RuntimeError('a macro is already running')
    if cat['name'] != 'Poke-Controller':
        call({'cmd': 'cbselect', 'name': cat['name'], 'type': 'ComboBox', 'item': 'Poke-Controller'})
        time.sleep(1.5); win, (cat, macro, port), run = toolbar()
    if macro['name'] != name:
        r = call({'cmd': 'cbselect', 'aid': macro['aid'], 'type': 'ComboBox', 'item': name})
        if not r['ok']: raise RuntimeError(r['error'])
        time.sleep(.5)
    for _ in range(3):
        win, _, run = toolbar()
        wx, wy = win['rect'][:2]; x, y, w, h = run['rect']
        call({'cmd': 'clickxy', 'x': x + w // 2 - wx, 'y': y + h // 2 - wy})
        time.sleep(2.5)
        if toolbar()[2]['name'] == '停止':
            return '停止'
    raise RuntimeError('run button did not start the macro')

def setup(port='COM6'):
    """After an NXMC launch: connect video, connect the pad port, choose Poke-Controller."""
    def click(e, win):
        x, y, w, h = e['rect']
        call({'cmd': 'clickxy', 'x': x + w // 2 - win['rect'][0], 'y': y + h // 2 - win['rect'][1]})
    t = call({'cmd': 'tree'}, 60)['result']
    win = next(e for e in t if e['type'] == 'Window' and e['name'].startswith('NX Macro'))
    conns = sorted((e for e in t if e['type'] == 'Pane' and e['name'] == '接続' and e['rect']), key=lambda e: e['rect'][1])
    status = ' '.join(e['name'] for e in t if e['type'] == 'ComboBox')
    if '接続中' not in status:
        click(conns[-1], win); time.sleep(3)          # video
    win, (cat, macro, portcb), run = toolbar()
    if portcb['name'] != port:
        call({'cmd': 'cbselect', 'name': portcb['name'], 'type': 'ComboBox', 'item': port}); time.sleep(.5)
        click(conns[0], win); time.sleep(3)          # pad port
    if cat['name'] != 'Poke-Controller':
        call({'cmd': 'cbselect', 'name': cat['name'], 'type': 'ComboBox', 'item': 'Poke-Controller'}); time.sleep(1.5)
    return [c['name'] for c in toolbar()[1]]

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf8')
    cmd, *rest = sys.argv[1:] or ['ping']
    if cmd == 'install': install(); print('installed'); sys.exit()
    if cmd == 'start': print(start()); sys.exit()
    if cmd == 'press':  # python nxmc.py press A [wait] [duration]
        keys = rest[0].split('+'); wait = float(rest[1]) if len(rest) > 1 else .3
        print(pad({'op': 'press', 'keys': keys, 'wait': wait, 'duration': float(rest[2]) if len(rest) > 2 else .1})); sys.exit()
    if cmd == 'setup': print(setup()); sys.exit()
    if cmd == 'run': print(run_macro(rest[0])); sys.exit()
    if cmd == 'frame': print(pad({'op': 'capture'})); sys.exit()
    if cmd == 'padstop': print(pad({'op': 'stop'})); sys.exit()
    q = {'cmd': cmd}
    for kv in rest:
        k, v = kv.split('=', 1)
        q[k] = v
    print(json.dumps(call(q, 60), ensure_ascii=False, indent=1))
