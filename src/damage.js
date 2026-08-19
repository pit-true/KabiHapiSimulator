// 第3世代の物理ダメージ式（3genDamageCalculator/script.js の calculateDamage を
// 単純なマッチアップ向けに移植したもの。天候・特性・バッジ等の補正は今回のシミュレーションでは
// 使用しないため含めていない）。

const RANK_TABLE = {
  '-6': [10, 40], '-5': [10, 35], '-4': [10, 30], '-3': [10, 25],
  '-2': [10, 20], '-1': [10, 15], 0: [10, 10],
  1: [15, 10], 2: [20, 10], 3: [25, 10], 4: [30, 10], 5: [35, 10], 6: [40, 10]
};

const CRIT_STAGE_RATE = [1 / 16, 1 / 8, 1 / 4, 1 / 3];

function applyRank(stat, stage) {
  const [num, den] = RANK_TABLE[stage] || RANK_TABLE[0];
  return Math.floor((stat * num) / den);
}

// script.js:5997-6124 のロジックのうち、今回のマッチアップに関係する項のみ移植
function physicalDamage({
  attack,
  defense,
  level,
  power,
  atkRank = 0,
  defRank = 0,
  isStab = false,
  typeEffectiveness = 1,
  isCritical = false
}) {
  const finalAttack = applyRank(attack, atkRank);
  const finalDefense = applyRank(defense, defRank);

  const param1 = Math.floor(finalAttack * power);
  const param2 = Math.floor((level * 2) / 5) + 2;
  let proc = Math.floor(param1 * param2);
  proc = Math.floor(proc / finalDefense);
  proc = Math.floor(proc / 50);
  proc += 2;

  if (isCritical) proc = Math.floor(proc * 2);
  if (isStab) proc = Math.floor((proc * 15) / 10);
  proc = Math.floor(proc * typeEffectiveness);

  const baseDamage = Math.max(1, proc);
  const minDamage = Math.max(1, Math.floor((baseDamage * 85) / 100));
  const maxDamage = baseDamage;
  return { baseDamage, minDamage, maxDamage };
}

// 実機のダメージ乱数は「85〜100の整数を1つ等確率で選び、baseDamageに乗算してfloorする」という
// 16段階の離散ロールであり、minDamage〜maxDamageの間の整数を一様に選ぶ連続一様分布ではない
// （baseDamageが大きいほど、16個の候補値の間に本来出現しない整数の隙間ができる）。
function rollDamage(baseDamage, rng) {
  const percent = 85 + Math.floor(rng() * 16); // 85..100（16通り）
  return Math.max(1, Math.floor((baseDamage * percent) / 100));
}

function critRoll(stage, rng) {
  const rate = CRIT_STAGE_RATE[Math.min(Math.max(stage, 0), 3)];
  return rng() < rate;
}

module.exports = { applyRank, physicalDamage, rollDamage, critRoll, CRIT_STAGE_RATE };
