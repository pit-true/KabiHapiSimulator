# XD 初期イーブイ ID 調整の自動化（Wii 実機 + NX Macro Controller）

Wii で日本版『ポケモンXD』（GXXJ01）を動かし、NX Macro Controller（NXMC）経由で GC コントローラー入力を送る。表ID と色違いの初期イーブイを狙って調整する。2026-12-04 に、表ID 00056・裏ID 37217・色違いイーブイ（のうてんき）の取得に成功した。

## 構成

| ファイル | 役割 |
|---|---|
| `XD_Eevee_NX.py` | NXMC 上のマクロ。子プロセス `eevee_run.py` を起動し、ボタン入力・映像取得・ログ表示を中継する。成功後はストーリー自動化 `XD_Story_NX` を呼ぶ |
| `eevee_run.py` → `eevee_flow.py` | PC 側の判断のすべて。seed 特定、ファイヤー消費、詰め、名前入力、結果判定、レポート |
| `eevee_io.py` | NXMC との入出力、OCR（等倍＋2倍の併用）、表ID・文字色の読み取り |
| `eevee_rng.py` | XD の乱数。名前画面の消費 `name_tick`、初期イーブイ生成 `starter`、いますぐバトル生成 `battle`、目標 `targets` |
| `reader/` | 画像読み取り用の C# ツール（さいきょうパーティ、能力値、Windows OCR。言語は引数で指定） |
| `XD_Remote_NX.py` | 手動操作用の中継マクロ。`python nxmc.py press A 0.3` / `frame` / `padstop` |
| `nxmc.py` + `nxmc_bridge.ps1` | 管理者権限で動く NXMC を、昇格タスク `XD-NXMC-Bridge` 経由で操作する（`run`、`setup`、`shot`、`restart`） |
| `pointer.py` / `wii_boot.py` | Wii メニュー（wiimenu-gcn-hack）のポインタ操作と、XD の起動 |
| `dolphin_*.py` | 調査用。Felk/dolphin（scripting 版）で seed 0x804C5B28 を毎フレーム読み、画面ごとの消費を測る |

実行時の作業フォルダは `%LOCALAPPDATA%\XD-Eevee`。ここに `eevee_*.py`、`reader\`、`XDDB.bin`、`refs\`、`wii-timing.json`（名前確定の補正値と履歴）、`run.log`、`captures\` を置く。マクロ本体は `C:\NX Macro Controller\Macro\Poke-Controller\` に置く。

デスゴルド戦後のサンダーのリライブ手順と、今後の自動化に向けた実機記録は [purification-notes.md](purification-notes.md) を参照。

ID 00000・めざ草70ファイヤーの進行中の計画は [moltres-grass-notes.md](moltres-grass-notes.md) に記録する。

## 流れ（eevee_flow.run）

1. ソフトリセット → 対戦モード → いますぐバトル → コンピュータとバトル → さいきょう。パーティを読み取って XDDB で現在の seed を特定する
2. 目標（TID 00056 で色違いになる初期イーブイ。名前画面から到達できる 8 体）まで 2,000 万消費より遠ければ、ソフトリセットして引き直す
3. 20 万〜2,000 万なら、ファイヤーで消費する。2人でバトル → さいきょうで 2P にファイヤー・ジュカインが出るまで作り直し、コマンド選択で放置する。待ち時間は 1 フレーム 83 消費（上限）で計算するので、行き過ぎない。降参 → 対戦をやめる → COM パーティで seed を測り直す。これを繰り返す
4. 20 万以内になったら、パーティの作り直し（1 回約 740 消費、約 4 秒）で名前画面の範囲まで詰める
5. 新規開始 → 名前「ころ」（X でひらがな、下1・右4・A、右6・A、START）→ 予定時刻に確定
6. 表ID（英語 OCR、読めなければ能力から逆算）・能力・名前の文字色を読み、確定フレームのずれを求める。外れたら補正値を直近の中央値で更新して 1 に戻る
7. 成功したら `success.json` を書き、レポートを書いてストーリー自動化（開始1・停止79）に引き継ぐ

## 運用

- 起動: `python nxmc.py run XD_Eevee_NX`（NXMC 再起動後は `python nxmc.py setup` で映像・COM6・カテゴリを選び直す）
- リハーサル: `%LOCALAPPDATA%\XD-Eevee\rehearsal` に回数を書くと、その回数だけ詰めをせずに名前入力から判定までを通し、ずれを測る
- 判定途中の個体があると `pending-result.json` が残り、再起動しても進まない。結果を確かめてから片付ける
- 平均所要時間: 1 回の試行で約 1 時間〜1 時間半（リセット約 30 分、ファイヤー約 50 分、詰め約 15 分）

## ストーリー自動化の見張りと再開

ストーリー自動化（XD_Story_NX、作者 ジュナリ）は Wii で動かすため、`C:\NX Macro Controller\Macro\Poke-Controller\XD_Story_NX.py` に次の手を入れてある（元のファイルは `%LOCALAPPDATA%\XD-Eevee\XD_Story_NX.backup.py`）。

- 判定に失敗したとき（「〜秒以上検知できませんでした」60か所、状態異常・ひんし）に画面を `story-captures` に保存する
- 進み具合（ルート、回復アイテム、リセット回数）を `story-status.json` に書く
- ドキドキのかおりを使った後はバッグに戻ったままなので、B で抜けてからメインメニューを確かめる

補助スクリプト:

- `story_guard.py`: NXMC のログ欄を OCR し、ルート77（レフル戦の前）で停止する。常駐させる
- `loop_watch.py`: 同じ種類の失敗が40分以内に3回、マクロの停止、同じルートで2時間半進まない、のどれかで終了し、画面とログをまとめて出す（AI を起こす合図）
- `story_restart.py`: `story-status.json` のルートと回復アイテム数で再開し、story_guard も起動し直す

## 実測値と注意

- 名前確定の補正値は 613 フレーム（Wii、59.94fps）。リハーサル 3 回と本番でずれ 0
- ファイヤー放置: 1 分 231,000（3,844/秒）。1P にフリーザーもいると 4,211/秒。開始直後の短い計測窓は高めに出るので、1 分以上で測る
- XD の初期 seed は起動・リセット時の OSGetTime 下位 32bit（`0x800ae6d8`）で、制御できない
- 失敗例: ひらがな文字盤の「ろ」は「こ」から右 6。降参後メニューは文字が小さく OCR が読めないので、画像照合（`refs/quit_menu.png`）を使う。「はい」の矢印は動くので、1 枚で判定しない
- NXMC はキーボードを Wii に送る（H＝左スティック下・HOME）。マクロ実行中は無効
