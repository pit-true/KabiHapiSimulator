"""Notify the current Orca chat when NXMC accepts a seed, then 30 s before its ETA.
Start immediately before the sorter. Reads the NXMC text log; never sends game input.
"""
import argparse
from datetime import datetime
import os
import re
import subprocess
import time

import nxmc


def notify(message):
    subprocess.run([
        os.environ["ORCA_CLI_COMMAND"], "agent", "send",
        "orca_session_id:" + os.environ["ORCA_AGENT_SESSION_ID"],
        "【実機ログ自動通知】" + message, "--json",
    ], check=True)


def start_battle():
    def tree():
        return nxmc.call({"cmd": "tree"})["result"]

    def window(entries):
        return next(e for e in entries if e["type"] == "Window" and e["name"].startswith("NX Macro Controller"))

    def click(entries, name):
        button = next(e for e in entries if e["type"] == "Pane" and e["name"] == name)
        x, y, width, height = button["rect"]
        left, top = window(entries)["rect"][:2]
        result = nxmc.call({"cmd": "clickxy", "x": x + width//2 - left, "y": y + height//2 - top})
        if not result["ok"]:
            raise RuntimeError(result.get("error"))

    for _ in range(30):
        entries = tree()
        if "XDSeedSorter+" not in window(entries)["name"]:
            raise RuntimeError("NXMCの選択が切り替わっています")
        if any(e["name"] == "実行" for e in entries):
            break
        time.sleep(2)
    else:
        raise RuntimeError("Seed到達後も調整マクロが実行中です")
    macro = next(e for e in entries if e["type"] == "ComboBox" and e["name"].startswith("XDSeedSorter+"))
    result = nxmc.call({"cmd": "cbselect", "aid": macro["aid"], "item": "XD_Greevil"})
    if not result["ok"]:
        raise RuntimeError(result.get("error"))
    time.sleep(1)
    click(tree(), "読込")
    time.sleep(2)
    entries = tree()
    if "XD_Greevil.nxc" not in window(entries)["name"]:
        raise RuntimeError("XD_Greevilの読み込みを確認できません")
    directory = nxmc.ROOT / "greevil"
    previous = set(directory.glob("*/end.png"))
    click(entries, "実行")
    for _ in range(120):
        time.sleep(10)
        ended = set(directory.glob("*/end.png")) - previous
        if ended:
            notify(f"実機の本番戦マクロが画面を記録しました。{max(ended)} を確認して同じ戦闘を続けてください。")
            return
        if not any(e["name"] == "停止" for e in tree()):
            break
    raise RuntimeError("戦闘の画面記録を確認してください")


def watch(target, continue_battle=False):
    tree = nxmc.call({"cmd": "tree"})["result"]
    log = next(e for e in tree if e["type"] == "Pane" and "初期Seed" in e["name"] and "EDIT" in e["cls"].upper())
    previous = log["name"].replace("\r", "")
    buffer = ""
    last_check = time.monotonic()
    pattern = re.compile(r"初期Seed[：:]([A-F0-9]{8}) -> 目標Seed[：:]" + target +
                         r"\s+消費終了予定時刻[：:](\d{4}/\d\d/\d\d \d\d:\d\d:\d\d)")
    print("armed", flush=True)
    while True:
        time.sleep(10)
        result = nxmc.call({"cmd": "get", "aid": log["aid"]})
        if not result["ok"]:
            raise RuntimeError(result.get("error"))
        current = result["result"]["name"].replace("\r", "")
        if current == previous:
            if continue_battle and time.monotonic() - last_check > 120:
                last_check = time.monotonic()
                entries = nxmc.call({"cmd": "tree"})["result"]
                if not any(e["name"] == "停止" for e in entries):
                    raise RuntimeError("目標Seedの到達記録より前にマクロが停止しました")
            continue
        # The text box may trim old lines when its buffer fills.
        marker = previous[-160:]
        pos = current.rfind(marker) if marker else -1
        fresh = current[pos+len(marker):] if pos >= 0 else current
        previous = current
        buffer = (buffer + fresh)[-5000:]
        match = pattern.search(buffer)
        if match:
            seed, end = match.groups()
            eta = datetime.strptime(end, "%Y/%m/%d %H:%M:%S").timestamp()
            if eta < time.time()-60:
                buffer = buffer[match.end():]
                continue
            notify(f"採用Seed {seed}。目標 {target}、高速消費終了予定 {end}（日本時間）。次は終了30秒前に自動通知します。")
            time.sleep(max(0, eta-time.time()-30))
            notify(f"{target} の高速消費終了予定 {end} の約30秒前です。実機の消費完了を確認してサンダー捕獲を続けてください。")
            if not continue_battle:
                return
            buffer = buffer[match.end():]
        if "現在のSeed：" + target in buffer:
            if continue_battle:
                start_battle()
            else:
                notify(f"端数消費が完了し、目標 {target} に到達しました。本番戦を続けてください。")
            return


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target")
    parser.add_argument("--continue-battle", action="store_true")
    args = parser.parse_args()
    target = args.target.upper()
    if not re.fullmatch("[0-9A-F]{8}", target):
        parser.error("target must be an eight-digit hexadecimal seed")
    try:
        watch(target, args.continue_battle)
    except Exception as error:
        notify(f"初期Seed監視のログ取得が停止しました。{error}")
        raise
