const test = require('node:test');
const assert = require('node:assert/strict');
const { physicalDamage, applyRank, critRoll, rollDamage } = require('../src/damage');

test('applyRankはgen3のランク補正テーブル通りに計算する', () => {
  assert.equal(applyRank(100, 0), 100);
  assert.equal(applyRank(100, 2), 200); // +2 = 20/10
  assert.equal(applyRank(100, 6), 400); // +6 = 40/10
  assert.equal(applyRank(100, -2), 50); // -2 = 10/20
});

test('physicalDamageは基本ダメージ式(floor(floor(A*P)*(floor(2L/5)+2)/D/50)+2)に従う', () => {
  // A=150, D=62, L=50, P=85 (のしかかり, STABあり, 急所なし)
  // param1 = floor(150*85) = 12750
  // param2 = floor(50*2/5)+2 = 20+2 = 22
  // proc = floor(12750*22/62/50) = floor(280500/62/50) = floor(4524.19.../50) = floor(90.48)=90
  // +2 = 92, STAB: floor(92*1.5)=138
  const { minDamage, maxDamage } = physicalDamage({
    attack: 150,
    defense: 62,
    level: 50,
    power: 85,
    atkRank: 0,
    defRank: 0,
    isStab: true,
    typeEffectiveness: 1,
    isCritical: false
  });
  assert.equal(maxDamage, 138);
  assert.equal(minDamage, Math.floor(138 * 0.85));
});

test('急所は最終乗算の前段でダメージを2倍にする', () => {
  const normal = physicalDamage({ attack: 150, defense: 62, level: 50, power: 85, isStab: true, isCritical: false });
  const crit = physicalDamage({ attack: 150, defense: 62, level: 50, power: 85, isStab: true, isCritical: true });
  assert.ok(crit.maxDamage > normal.maxDamage);
});

test('rollDamageはbaseDamageに85〜100%の16段階の乱数のみを掛ける', () => {
  // baseDamage=270なら real machine上の16通りの値は 229,232,234,237,240,243,245,248,251,253,256,259,261,264,267,270
  // となり、min(229)〜max(270)の間には出現し得ない整数（230,231,233...）がある。
  // 連続一様分布でmin〜maxを埋める実装だとそれらも出てしまうため、観測値が16通りの集合に
  // 完全に収まっていることを大量試行で確認する。
  const expected = new Set([229, 232, 234, 237, 240, 243, 245, 248, 251, 253, 256, 259, 261, 264, 267, 270]);
  let x = 42;
  const rng = () => {
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    return ((x >>> 0) % 1000000) / 1000000;
  };
  const observed = new Set();
  for (let i = 0; i < 5000; i += 1) {
    const dealt = rollDamage(270, rng);
    assert.ok(expected.has(dealt), `270の乱数幅として出現し得ない値: ${dealt}`);
    observed.add(dealt);
  }
  assert.equal(observed.size, 16, `16段階すべてが出現していない（観測: ${observed.size}種）`);
});

test('critRollは段階に応じた確率で急所になる（大数試行での近似確認）', () => {
  let hits = 0;
  const n = 20000;
  let x = 88675123;
  const rng = () => {
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    return ((x >>> 0) % 1000000) / 1000000;
  };
  for (let i = 0; i < n; i += 1) {
    if (critRoll(0, rng)) hits += 1;
  }
  const rate = hits / n;
  assert.ok(rate > 0.04 && rate < 0.09, `観測急所率が理論値1/16から乖離: ${rate}`);
});
