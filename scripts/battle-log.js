// 対戦を実行するCLIツール。単発（1本だけターンごとのログを表示）とループ（N試行回して
// 勝敗数・勝率をJSだけで集計）の2モードがある。
// カビゴン側は固定型に限らず、任意の実数値・技を直接指定できる（自分の育てた個体でも試せる）。
//
// [単発モード] 記事の検証用に「このseedなら必ずこの試合になる」ことを誰でもその場で確認できる。
//   node scripts/battle-log.js                                        # ランダムなseed・パターンAで1戦
//   node scripts/battle-log.js <seed>                                  # 指定seedで1戦（パターンA固定）
//   node scripts/battle-log.js <seed> <パターン>                        # 型4体から選ぶ場合は下のbuildIdも使える
//   node scripts/battle-log.js <seed> <パターン> <H> <A> <B> <技名> [追加効果発動率]
//
// 例:
//   node scripts/battle-log.js 1 C 256 150 110 のしかかり        # H256/A150/B110ののしかかり使いと対戦
//   node scripts/battle-log.js 1 C 256 150 110 のしかかり 0.3    # 追加効果(まひ付与等)発動率を明示
//   node scripts/battle-log.js random C build2_stoic              # 型IDを直接指定する書き方も可
//
// [ループモード] --trials=N を付けると、1本ずつのログではなくN試行分を回して勝敗数・勝率・
// 95%信頼区間だけをまとめて出力する（記事の表の数値はすべてこのモードで算出している）。
// seed指定は不要（内部でderiveSeedにより0,1,2,...を決定的に展開する。--seed=で起点を変更可）。
//   node scripts/battle-log.js --trials=1000000 <パターン> <H> <A> <B> <技名> [追加効果発動率]
//   node scripts/battle-log.js --trials=1000000 <パターン> <buildId>
//   node scripts/battle-log.js --trials=1000000 --seed=999 <パターン> build3_mao
//
// --csv=<path> を追加すると、集計サマリーとは別に、全試行分の内訳（1行=1試行）をCSVファイルに
// 書き出す（Excel等で自分で集計・グラフ化したい場合用）。列は trial,seed,winner,turns,cause。
//   node scripts/battle-log.js --trials=1000000 --csv=result.csv <パターン> <buildId>
//
// パターン（開幕シナリオ、A〜Gの1文字で指定。省略時A。①〜⑦の番号にそのままA〜Gが対応する）:
//   A = ①  none_t1_ibaru          T0なし・T1いばる（比較用）
//   B = ②  none                    T0なし・T1でんじは（採用形）
//   C = ③  preset                   T0みがわり・T1いばる
//   D = ④  preset_t1_denjiha         T0みがわり・T1でんじは
//   E = ⑤  preset_t0_denjiha          T0でんじは・T1みがわり
//   F = ⑥  preset_t0_denjiha_t1_ibaru  T0でんじは・T1いばる・T2みがわり
//   G = ⑦  preset_t0_ibaru              T0でいばる
//
// カビゴン側の指定方法は2通り:
//   - <H> <A> <B> <技名> [追加効果発動率] を直接指定（プリセットに無い任意の個体を試せる）
//   - build2_stoic / build3_mao / build4_main / build5_aichi のいずれかを1個だけ指定（プリセット型）
//
// 技名は data/pokemon_moves.json に載っている技のみ威力を自動取得できる。追加効果発動率は
// データセットに含まれないため（のしかかり=0.3, おんがえし=0 のみ既知）、それ以外の技を使う場合は
// 末尾に0〜1の数値で明示すること（省略時は0=追加効果なしとして計算する）。

const fs = require('node:fs');
const crypto = require('node:crypto');
const { simulateTrial } = require('../src/battle');
const { mulberry32, deriveSeed } = require('../src/rng');
const { simulateBatch, wilsonInterval } = require('../src/simulate');
const { DEFENDERS, BLISSEY } = require('../src/builds');
const data = require('../src/data');

const PATTERN_MAP = {
  A: 'none_t1_ibaru',
  B: 'none',
  C: 'preset',
  D: 'preset_t1_denjiha',
  E: 'preset_t0_denjiha',
  F: 'preset_t0_denjiha_t1_ibaru',
  G: 'preset_t0_ibaru'
};

const KNOWN_PARALYZE_CHANCE = { のしかかり: 0.3, おんがえし: 0 };

function parseSeed(seedArg) {
  if (!seedArg || seedArg === 'random') return crypto.randomInt(0, 0xffffffff);
  const seed = Number(seedArg);
  if (!Number.isFinite(seed) || seed < 0) {
    throw new Error(`seedは0以上の整数、または"random"を指定してください: "${seedArg}"`);
  }
  return seed >>> 0;
}

function parsePattern(patternArg) {
  const patternKey = (patternArg || 'A').toUpperCase();
  if (!PATTERN_MAP[patternKey]) {
    const keys = Object.keys(PATTERN_MAP).join(' / ');
    throw new Error(`未知のパターン: "${patternArg}"。指定できるのは ${keys} のいずれか`);
  }
  return { patternKey, openingScenario: PATTERN_MAP[patternKey] };
}

// defenderArgs: [a1, a2, a3, a4] 相当（buildId単独 or H/A/B/技名[/追加効果発動率]）
function parseDefender(defenderArgs) {
  const [a1, a2, a3, a4, a5] = defenderArgs;
  if (a1 && DEFENDERS.some((d) => d.id === a1)) {
    return DEFENDERS.find((d) => d.id === a1);
  }
  if (a1 === undefined) return DEFENDERS[0];

  const hp = Number(a1);
  const atk = Number(a2);
  const def = Number(a3);
  const moveName = a4;
  if (!Number.isFinite(hp) || !Number.isFinite(atk) || !Number.isFinite(def) || !moveName) {
    throw new Error(
      'カビゴン側の指定が不正です。"<H> <A> <B> <技名> [追加効果発動率]" または プリセットID(build2_stoic等)を指定してください'
    );
  }
  const move = data.getMove(moveName);
  if (!move) throw new Error(`技が見つかりません: "${moveName}"（data/pokemon_moves.json に無い技名）`);
  const paralyzeChance =
    a5 !== undefined ? Number(a5) : KNOWN_PARALYZE_CHANCE[moveName] !== undefined ? KNOWN_PARALYZE_CHANCE[moveName] : 0;
  if (a5 === undefined && KNOWN_PARALYZE_CHANCE[moveName] === undefined) {
    console.error(
      `注意: "${moveName}"の追加効果発動率はデータセットに無いため0として計算しています。既知なら末尾に数値(0〜1)で指定してください。`
    );
  }
  return {
    id: 'custom',
    label: `カスタム個体（H${hp}/A${atk}/B${def}・${moveName}）`,
    name: 'カビゴン',
    stats: { hp, a: atk, b: def, c: null, d: null, s: null },
    hasLeftovers: true,
    hasQuickClaw: false,
    move: { name: moveName, power: move.power, paralyzeChance }
  };
}

function extractFlags(argv) {
  const flags = {};
  const rest = [];
  for (const arg of argv) {
    const m = /^--([a-zA-Z]+)=(.+)$/.exec(arg);
    if (m) flags[m[1]] = m[2];
    else rest.push(arg);
  }
  return { flags, rest };
}

function runSingle(argv) {
  const [seedArg, patternArg, ...defenderArgs] = argv;
  const seed = parseSeed(seedArg);
  const { patternKey, openingScenario } = parsePattern(patternArg);
  const defender = parseDefender(defenderArgs);

  const config = { attacker: BLISSEY, defender };
  const rng = mulberry32(seed);
  const result = simulateTrial(config, rng, { keepLog: true, openingScenario });

  const winnerLabel =
    result.winner === 'blissey' ? 'ハピナスの勝ち' :
    result.winner === 'defender' ? `${config.defender.name}の勝ち` :
    result.winner;

  console.log(`# seed=${seed}  相手=${config.defender.label}  パターン=${patternKey}`);
  console.log(`# 結果: ${winnerLabel}（${result.turns}ターン、決着理由: ${result.causeCategory}）`);
  console.log('');
  result.log.forEach((line) => console.log(line));
  console.log('');
  const argsForRepro =
    defender.id === 'custom'
      ? `${seed} ${patternKey} ${defender.stats.hp} ${defender.stats.a} ${defender.stats.b} ${defender.move.name}`
      : `${seed} ${patternKey} ${defender.id}`;
  console.log(`# 同じ結果を再現するコマンド: node scripts/battle-log.js ${argsForRepro}`);
}

function runBatch(argv, trials, baseSeed, csvPath) {
  const [patternArg, ...defenderArgs] = argv;
  const { patternKey, openingScenario } = parsePattern(patternArg);
  const defender = parseDefender(defenderArgs);
  const config = { attacker: BLISSEY, defender };

  if (!csvPath) {
    const result = simulateBatch(config, { trials, seed: baseSeed, openingScenario, sampleLogCount: 0 });
    console.log(`# 相手=${defender.label}  パターン=${patternKey}  試行数=${trials}  seed起点=${baseSeed}`);
    console.log(`ハピナス勝ち: ${result.blisseyWins}`);
    console.log(`${defender.name}勝ち: ${result.defenderWins}`);
    if (result.draws) console.log(`相討ち: ${result.draws}`);
    if (result.timeouts) console.log(`打ち切り: ${result.timeouts}`);
    console.log(`ハピナス勝率: ${(result.winRate * 100).toFixed(2)}%（95%信頼区間 ${(result.winRateCI95.lower * 100).toFixed(2)}%〜${(result.winRateCI95.upper * 100).toFixed(2)}%）`);
    console.log(`中央値ターン数: ${result.turnStats.median}`);
    return;
  }

  // --csv指定時は全試行を自前ループし、1行=1試行でCSVに書き出しながら集計する
  let blisseyWins = 0;
  let defenderWins = 0;
  let draws = 0;
  let timeouts = 0;
  const turnsList = [];
  const csvStream = fs.createWriteStream(csvPath, { encoding: 'utf8' });
  csvStream.write('trial,seed,winner,turns,cause\n');

  for (let i = 0; i < trials; i += 1) {
    const seed = deriveSeed(baseSeed, i);
    const result = simulateTrial(config, mulberry32(seed), { keepLog: false, openingScenario });
    if (result.winner === 'blissey') blisseyWins += 1;
    else if (result.winner === 'defender') defenderWins += 1;
    else if (result.winner === 'draw') draws += 1;
    else if (result.winner === 'timeout') timeouts += 1;
    turnsList.push(result.turns);
    csvStream.write(`${i},${seed},${result.winner},${result.turns},${result.causeCategory}\n`);
  }
  csvStream.end();

  turnsList.sort((a, b) => a - b);
  const median = turnsList[Math.floor(turnsList.length / 2)] || 0;
  const ci = wilsonInterval(blisseyWins, trials);

  console.log(`# 相手=${defender.label}  パターン=${patternKey}  試行数=${trials}  seed起点=${baseSeed}`);
  console.log(`ハピナス勝ち: ${blisseyWins}`);
  console.log(`${defender.name}勝ち: ${defenderWins}`);
  if (draws) console.log(`相討ち: ${draws}`);
  if (timeouts) console.log(`打ち切り: ${timeouts}`);
  console.log(`ハピナス勝率: ${((blisseyWins / trials) * 100).toFixed(2)}%（95%信頼区間 ${(ci.lower * 100).toFixed(2)}%〜${(ci.upper * 100).toFixed(2)}%）`);
  console.log(`中央値ターン数: ${median}`);
  console.log(`CSV書き出し: ${csvPath}`);
}

function main() {
  const { flags, rest } = extractFlags(process.argv.slice(2));
  try {
    if (flags.trials !== undefined) {
      const trials = Number(flags.trials);
      if (!Number.isFinite(trials) || trials <= 0) throw new Error(`--trials は正の整数で指定してください: "${flags.trials}"`);
      const baseSeed = flags.seed !== undefined ? Number(flags.seed) : 12345;
      runBatch(rest, trials, baseSeed, flags.csv);
    } else {
      runSingle(rest);
    }
  } catch (err) {
    console.error('エラー: ' + err.message);
    process.exit(1);
  }
}

main();
