# aura-cli

オーラサーチャー君（https://github.com/pit-true/AuraSearcher）を、コマンドラインから使うためのツールです。
本物の `index.html` と `script.js` を jsdom の中で動かし、画面で操作するのと同じ手順で入力して結果を読みます。ダメージの式はこのツールでは持たず、すべてページ側の計算です。

## インストール

1. AuraSearcher のソースを `%LOCALAPPDATA%\AuraSearcher-src` に置く（別の場所なら環境変数 `AURA_DIR` で指定）。
2. このフォルダで `npm install` を実行する。Node 18 以上が必要です。

## 使い方の例

```
# 1. 与ダメ計算: サンダー(Lv50, ひかえめ, A個体値30) のドリルくちばしをヘラクロス(Lv50)に撃つ
node scripts/aura-cli/aura.js give --me サンダー --atk-from iv=30,ev=0,nature=ひかえめ --move ドリルくちばし --enemy ヘラクロス --level 50

# 2. 被ダメ計算: 相手サンダー(FRLG)のドリルくちばしを受けた。自分ヘラクロスのB95、HP300→100
node scripts/aura-cli/aura.js receive --enemy サンダー --origin FRLG --nature ひかえめ --move ドリルくちばし --me ヘラクロス --b 95 --hit 300:100

# 3. XDのダークサンダー(ダークポケモン)から受けたダメージ。2発分を続けて入れて個体値を絞り込む
node scripts/aura-cli/aura.js receive --enemy サンダー --origin XD --dark --move ダークサンダー --me ヘラクロス --d 100 --hit 300:250 --hit 250:200
```

`--json` を付けると JSON で出力します。結果のテキストに加えて、`parsed` に能力値の範囲と個体値の表示を分けて入れます。

## 一覧

- `--list-pokemon`（`--all` で全ポケモン）
- `--list-moves <ポケモン>`（`--all` で全技）
- `--list-natures`

全オプションは `node scripts/aura-cli/aura.js --help` で見られます。
画面にない入力は `--check <id>` と `--set <id=値>` で、要素のIDを直接指定できます。

## 注意

- 与ダメ計算の防御側は、被ダメ計算セクションの「相手ポケモン」です。`--enemy` `--origin` `--level` `--nature` `--iv` で指定します。
- 防御側のステータスにはページの表示値（努力値0）が使われます。努力値は入力できません。
- 個体値の表示（例 `4↓～(31↓)～15`）はページの表記のままです。↑↓は性格補正の向きです。
