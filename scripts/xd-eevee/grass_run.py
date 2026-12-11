from eevee_io import ROOT, capture, log, record
import time
import traceback
from grass_flow import run

try:
    record(capture(), 'wii-before')
    log('自動化を開始しました（開始時の画面は captures に保存）')
    time.sleep(6)
    record(capture(), 'wii-idle')   # compare with wii-before to spot stray input
    run()
except Exception as e:
    try:
        record(capture(), 'stopped')
    except Exception:
        pass  # NXMC may already be gone; keep the original error below
    with (ROOT / 'run.log').open('a', encoding='utf8') as f:
        print(time.strftime('%Y-%m-%d %H:%M:%S'), '停止しました:', e, file=f)
        traceback.print_exc(file=f)
    raise
