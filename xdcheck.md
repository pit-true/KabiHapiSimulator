# XDサンダーの個体検索

**ひかえめ・30-30-30-31-31-31・めざ氷70のサンダーは生成可能。性格値は 9FC0E5EB。** 以下の順序は H-A-B-C-D-S。元の xdcheck v2.0.1 で検索し、公開されている XD の生成手順を使って戦闘開始から順方向にも再現した。実機捕獲やタイトル画面からの初期seed合わせは未検証。

## 手持ちの確認状態と戦闘開始seed

デスゴルド本隊の6体が未スナッチで、サンダーも未登場の状態を想定する。「確認済み」は以前の戦闘で相手が場に出し、個体が固定された枠を指す。表の確認済み枠は、サイドン・ファイヤー・ナッシー・ケンタロス・フリーザーの順に先頭から数える。この順に沿わない交代や、スナッチ後の代替ポケモンを含む編成は計算対象外。

**再現しやすいのは先発2体だけを見る手順。** デスゴルドがサイドンとファイヤーを出した後、控えを出させずに負ける。この状態で再戦し、カメラ抽選直前の乱数状態を 8BF2A47B に合わせる。4体確認ルートでは、ナッシーとケンタロスまで確認し、フリーザーとサンダーが未登場の状態で負ける。一度場に出したダークポケモンの個体が固定される仕様と先発2体は、実機での調整報告にも記録されている。[デスゴルド戦での個体固定](https://note.com/sub_827/n/n001292955de8)

| 確認済み | カメラ抽選直前のseed | 指定PIDかつ指定個体値を生成できるID条件 |
|---|---|---|
| 0体 | 該当なし | 全クラス0件 |
| 2体 | 8BF2A47B | 1398, 2F68, 7A28, D878 以外 |
| 3体 | 8BF2A47B | 8318, CC18 のみ。先行個体の色違い回避が必要 |
| 4体 | D5EA47B6 | 1398, 7A28 以外 |
| 5体 | 該当なし | 全クラス0件 |

表の条件は16進数の **(表ID XOR 裏ID) AND FFF8**。色判定は下位3ビットに依存しないため、8192クラスをすべて検査した。通常の開始時カメラ抽選（履歴なし）を仮定した。各枠について、色違い候補が続く限り逆算し、得られた戦闘開始seedから全6枠を再生成した。2体ルートと4体ルートのカメラ番号はそれぞれ6と4。

## CLI

リポジトリのルートで実行する。1行目はローカルのオリジナル EXE の検索処理を呼び出す。2行目以降は Node.js の独立実装。いずれも JSON を出力する。

~~~powershell
.\scripts\xdcheck-original.ps1 -Seen 2
node scripts/xd-zapdos.js pid 9FC0E5EB --tid 12345 --sid 0
node scripts/xd-zapdos.js ivs 30,30,30,31,31,31 --tid 12345 --sid 0
node scripts/xd-zapdos.js replay 8BF2A47B --seen 2 --tid 12345 --sid 0
~~~

PowerShell 版は Windows と .NET Framework を使い、必要に応じて32ビット版 Windows PowerShell を起動する。既定の EXE は Downloads 以下の指定ファイル。別の場所なら -Exe で渡せる。既定はサンダー、ひかえめ、指定の6個体値。-Species、-Nature、-IVs '30,30,30,31,31,31'、-TID、-SID で変更できる。「個体値から検索」の固定値指定と XD ダークポケモンの登録済み生成順に対応する。-Seen は先頭の何枠を「ダークポケモン」に変えるかを表す。残りの枠は種族プリセットに従う。GUIでもサンダーを選び、生成順6、先頭2枠を「ダークポケモン」、続く3枠を「ダークポケモン初」にすれば2体ルートを検索できる。

Node 版はデスゴルドのサンダー専用。pid は PID 上位16ビットを出力する状態の下位16ビットを全探索し、次の出力と先行する色違い再抽選を検査する。ivs は HAB に対応する乱数状態の未確定17ビットを全探索する。各候補の routes の battles に戦闘開始seedを返す。空配列はその確認状態で到達不能。両IDは10進数で指定する。ID省略時、Node版は表0・裏0の例を計算し、元の EXE はID欄を空にして検索する。

## 元の EXE との照合

指定ファイルは32ビットの .NET アセンブリ。SHA-256 は 12C4AD28CCDE87DB64A48EAF541811D7CD0B270E6108148CDA0895C3C235ADCD。Windows SDK の ILDasm でILを出力し、ILSpyで逆コンパイルした。型名とメソッド名は難読化されている。SDK入りの環境でILを再出力する例は次の通り。

~~~powershell
$exe = "$env:USERPROFILE\Downloads\xdcheck_v201\xdcheck_v201\xdcheck.exe"
& "${env:ProgramFiles(x86)}\Microsoft SDKs\Windows\v10.0A\bin\NETFX 4.8 Tools\ildasm.exe" /utf8 /tokens /text "/out=$env:TEMP\xdcheck-v201.il" $exe
~~~

- 0.4::16 が順方向の乗数 343FD、加数 269EC3、逆方向の乗数 B9B33155、加数 A170F641 を初期化する。0.4::3 が指定回数だけ32ビットLCGを進退する。
- 0.4::2 が個体値、PID、先行個体、カメラを検査する。0.8::4 と 0.8::3 がめざめるパワーのタイプと威力、0.8::5 が色違いを判定する。
- 元の EXE で先頭2体・4体確認時に、開始時シード A5FD8741、終了時シード E5EB7DC4、性格値 9FC0E5EB が出た。開始時シードはサンダーのダミーPIDを消費した直後、最初の個体値乱数を引く直前。サンダーの枠の生成開始はその2消費前の 6FCE6E4F。
- 正確に6個体値を指定すると、色回避前のPID候補は 1FC065EB、9FC0E5EB、C4E10738、44E18738 の4件。ひかえめは 9FC0E5EB のみ。4件とも、本人の最初のPIDを色回避で棄却して得る次のPIDはひかえめ以外で、その次まで同じIDで再抽選は続かない。
- 元の EXE はこの検索行で「31272 以外」と表示する（31272 は 0x7A28）。先行する「ダークポケモン初」のPID再抽選を公開実装と違う条件で処理しており、IDによって誤差が出る。例えば4体確認・表0・裏5016では、元の EXE はヒットするが、順方向計算では直前のフリーザーの PID 7C556FCE が色違いになり再抽選する。手元のセーブデータには Node 版に両IDを渡して判定できる。

生成順、既出枠5消費、未登場枠のPID再抽選は PokemonXDRNGLibrary と照合した。実機での乱数調整では戦闘突入前にもロード・移動などで消費がある。表のseedは最初のカメラ抽選を呼ぶ時点の値。別のプレイヤーによるXDSearchの検索報告にも同じひかえめ個体値が掲載されている。[編成定義](https://github.com/yatsuna827/PokemonXDRNGLibrary/blob/4d8338c9b10b211e15cdc853e12fff30e22e7328/PokemonXDRNGLibrary/Core/XDRNGSystem.cs)・[先行枠の処理](https://github.com/yatsuna827/PokemonXDRNGLibrary/blob/4d8338c9b10b211e15cdc853e12fff30e22e7328/PokemonXDRNGLibrary/CalcBack/PreGenerateSlot.cs)・[カメラ抽選の逆算](https://github.com/yatsuna827/PokemonXDRNGLibrary/blob/4d8338c9b10b211e15cdc853e12fff30e22e7328/PokemonXDRNGLibrary/CalcBack/AngleReverser.cs)・[XDSearchの検索例](https://ameblo.jp/goreamlive2nd/entry-12838942205.html)

## 対戦での実数値

Lv.50、ひかえめ、S252で S31 は実数値152、S30 は151。A30・A無振りでは攻撃99。双方Lv.50、ヘラクロスのH・B個体値31、H252・B補正なし、持ち物・天候・ランク・やけど・壁などの補正なしとした。H187・B95（B無振り）、H187・B96（B4振り）へのドリルくちばしは、いずれも非急所193～228で確定1発。確定に必要なサンダーのA個体値は、A無振りで前者22以上、後者24以上。リポジトリの src/damage.js で算出した。[第3世代のダメージ計算実装](https://github.com/smogon/damage-calc/blob/master/calc/src/mechanics/gen3.ts)
