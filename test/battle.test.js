const test = require('node:test');
const assert = require('node:assert/strict');
const { simulateTrial, chooseBlisseyMove, BLISSEY_MAX_PP } = require('../src/battle');
const { mulberry32 } = require('../src/rng');
const { buildConfig } = require('../src/builds');

function freshAtk(overrides = {}) {
  return {
    hp: 338,
    maxHp: 338,
    subHp: 84, // 開幕(T0)でみがわり済みが標準状態
    pp: { ...BLISSEY_MAX_PP },
    ...overrides
  };
}
function freshDef(overrides = {}) {
  return { confusionTurnsLeft: 0, paralyzed: false, atkRank: 0, hp: 263, maxHp: 263, hasLeftovers: true, ...overrides };
}

test('T1: みがわり健在・相手未こんらんなら いばる', () => {
  const move = chooseBlisseyMove(freshAtk(), freshDef({ confusionTurnsLeft: 0 }));
  assert.equal(move, 'ibaru');
});

test('相手のHPが50以下（ちきゅうなげ1発で確殺可能）なら、みがわり不在でも最優先で決めに行く', () => {
  const move = chooseBlisseyMove(freshAtk({ subHp: 0, hp: 300 }), freshDef({ confusionTurnsLeft: 0, hp: 50, maxHp: 263 }));
  assert.equal(move, 'chikyuunage');
});

test('相手のHPが51以上・みがわり不在なら、確殺圏内ではないため通常優先度どおりみがわり等を優先する', () => {
  const move = chooseBlisseyMove(freshAtk({ subHp: 0, hp: 300 }), freshDef({ confusionTurnsLeft: 0, hp: 51, maxHp: 263 }));
  assert.equal(move, 'migawari');
});

test('相手のHPが84以下・みがわり健在なら、ちきゅうなげ2発確殺を狙って最優先で決めに行く', () => {
  const move = chooseBlisseyMove(freshAtk({ subHp: 84, hp: 300 }), freshDef({ confusionTurnsLeft: 0, hp: 84, maxHp: 263 }));
  assert.equal(move, 'chikyuunage');
});

test('相手のHPが85以上・みがわり健在なら、2発では確殺できないため通常優先度に従う', () => {
  const move = chooseBlisseyMove(freshAtk({ subHp: 84, hp: 300 }), freshDef({ confusionTurnsLeft: 0, hp: 85, maxHp: 263 }));
  assert.equal(move, 'ibaru');
});

test('相手のHPが84以下でも、みがわり不在なら2発確殺の前提が崩れるため通常優先度（みがわり展開）に従う', () => {
  const move = chooseBlisseyMove(freshAtk({ subHp: 0, hp: 300 }), freshDef({ confusionTurnsLeft: 0, hp: 84, maxHp: 263 }));
  assert.equal(move, 'migawari');
});

test('たべのこし非所持の相手はターン間回復が無いため、2発確殺圏内が84ではなく100になる', () => {
  const moveAt100 = chooseBlisseyMove(
    freshAtk({ subHp: 84, hp: 300 }),
    freshDef({ confusionTurnsLeft: 0, hp: 100, maxHp: 255, hasLeftovers: false })
  );
  assert.equal(moveAt100, 'chikyuunage');
  const moveAt101 = chooseBlisseyMove(
    freshAtk({ subHp: 84, hp: 300 }),
    freshDef({ confusionTurnsLeft: 0, hp: 101, maxHp: 255, hasLeftovers: false })
  );
  assert.equal(moveAt101, 'ibaru');
});

test('みがわりが壊れていてHPが1/4超なら、こんらん判定より最優先で張り直す', () => {
  const move = chooseBlisseyMove(freshAtk({ hp: 300, subHp: 0 }), freshDef({ confusionTurnsLeft: 0 }));
  assert.equal(move, 'migawari');
});

test('みがわりが壊れていれば、相手がこんらん中でも最優先で張り直す', () => {
  const move = chooseBlisseyMove(freshAtk({ hp: 300, subHp: 0 }), freshDef({ confusionTurnsLeft: 3 }));
  assert.equal(move, 'migawari');
});

test('T2: みがわり健在・相手まだまひしていなければ でんじは', () => {
  const move = chooseBlisseyMove(freshAtk({ subHp: 84 }), freshDef({ confusionTurnsLeft: 3, paralyzed: false, atkRank: 2 }));
  assert.equal(move, 'denjiha');
});

test('T3以降: みがわり健在・こんらん中・まひ済みなら ちきゅうなげ（A+6優先タイアは撤去済み）', () => {
  const move = chooseBlisseyMove(freshAtk({ subHp: 84 }), freshDef({ confusionTurnsLeft: 3, paralyzed: true, atkRank: 2 }));
  assert.equal(move, 'chikyuunage');
});

test('T3以降: みがわり健在・こんらんが解けたら いばる を撒き直す', () => {
  const move = chooseBlisseyMove(freshAtk({ subHp: 84 }), freshDef({ confusionTurnsLeft: 0, paralyzed: true, atkRank: 2 }));
  assert.equal(move, 'ibaru');
});

test('HPが最大HPの1/4以下ならみがわりを選ばない（次点のでんじはへ）', () => {
  const move = chooseBlisseyMove(freshAtk({ hp: 80, maxHp: 338, subHp: 0 }), freshDef({ confusionTurnsLeft: 3, paralyzed: false }));
  assert.equal(move, 'denjiha');
});

test('simulateTrialは決定的なseedで毎回同じ結果を返す（再現性）', () => {
  const config = buildConfig('build1_suno');
  const run = () => simulateTrial(config, mulberry32(42), { keepLog: false });
  const a = run();
  const b = run();
  assert.deepEqual(a, b);
});

test('simulateTrialは必ずどちらかの勝敗（またはdraw/timeout）で終わり、HPが0未満にならない', () => {
  const config = buildConfig('build3_mao');
  for (let seed = 1; seed <= 30; seed += 1) {
    const result = simulateTrial(config, mulberry32(seed), { keepLog: false });
    assert.ok(['blissey', 'defender', 'draw', 'timeout'].includes(result.winner));
    assert.ok(result.finalBlisseyHp >= 0);
    assert.ok(result.finalDefenderHp >= 0);
    assert.ok(result.turns > 0 && result.turns <= 500);
  }
});

test('全型すべてでビルド設定が読み込め、シミュレーションが最後まで走る', () => {
  const { DEFENDERS } = require('../src/builds');
  DEFENDERS.forEach((d) => {
    const config = buildConfig(d.id);
    const result = simulateTrial(config, mulberry32(7), { keepLog: false });
    assert.ok(result.winner);
  });
});

test('開幕シーケンス(T0, preset): ラティオス→カビゴン交代→みがわり展開→たべのこし回復で初期HP275になる', () => {
  const config = buildConfig('build1_suno');
  const result = simulateTrial(config, mulberry32(1), { keepLog: true });
  const opening = result.log.filter((l) => l.startsWith('T0 '));
  assert.equal(opening.length, 3);
  assert.match(opening[0], /^T0 ラティオス: めいそう（ハピナスへのダメージなし）$/);
  assert.match(opening[1], /^T0 ラティオス: カビゴンに交代$/);
  assert.match(opening[2], /^T0 ハピナス: みがわり展開（残HP254\/338, みがわりHP84）→たべのこし回復（残HP275\/338）$/);
});

test('T1のログは必ずいばるから始まる（preset開幕）', () => {
  const config = buildConfig('build1_suno');
  for (let seed = 1; seed <= 20; seed += 1) {
    const result = simulateTrial(config, mulberry32(seed), { keepLog: true });
    const t1 = result.log.find((l) => l.startsWith('T1 ハピナス'));
    assert.match(t1, /いばる/, `seed=${seed}: T1のハピナスの行動がいばるでない: ${t1}`);
  }
});

test('none開幕: T1はでんじはを強制、T2以降は通常優先度（みがわり最優先→いばる→でんじは→ちきゅうなげ）', () => {
  const config = buildConfig('build1_suno');
  for (let seed = 1; seed <= 20; seed += 1) {
    const result = simulateTrial(config, mulberry32(seed), { keepLog: true, openingScenario: 'none' });
    const t1 = result.log.find((l) => l.startsWith('T1 ハピナス'));
    assert.match(t1, /でんじは/, `seed=${seed}: T1が でんじは でない: ${t1}`);
    // T2以降は通常優先度に合流するため固定パターンは無い。ここではT1直後、みがわりが
    // 無い間は最優先でみがわりを選び続けることだけ確認する（張れる限り張り続ける）。
    // ただしT1でのしかかり追加効果によりハピナス自身がまひすることがあり、その場合は
    // T2に「まひで動けない」で行動自体が発生しないので対象外とする（正しい挙動、バグではない）。
    const t2 = result.log.find((l) => l.startsWith('T2 ハピナス'));
    if (t2 && !t2.includes('まひで動けない')) {
      assert.match(t2, /みがわり/, `seed=${seed}: T2が みがわり でない: ${t2}`);
    }
  }
});

test('開幕シーケンス(T0, none): 何も起きずフルHP・みがわりなしからターン1が始まる', () => {
  const config = buildConfig('build1_suno');
  const result = simulateTrial(config, mulberry32(1), { keepLog: true, openingScenario: 'none' });
  const opening = result.log.filter((l) => l.startsWith('T0 '));
  assert.equal(opening.length, 0);
  assert.match(result.log[0], /^T1 /);
});

test('開幕シーケンス(preset_t1_denjiha): T0はpresetと同じ（HP275・みがわり済み）だが、T1はでんじはになる', () => {
  const config = buildConfig('build1_suno');
  const result = simulateTrial(config, mulberry32(1), { keepLog: true, openingScenario: 'preset_t1_denjiha' });
  const opening = result.log.filter((l) => l.startsWith('T0 '));
  assert.equal(opening.length, 3);
  assert.match(opening[2], /^T0 ハピナス: みがわり展開（残HP254\/338, みがわりHP84）→たべのこし回復（残HP275\/338）$/);
  const t1 = result.log.find((l) => l.startsWith('T1 ハピナス'));
  assert.match(t1, /でんじは/, `T1が でんじは でない: ${t1}`);
});

test('開幕シーケンス(preset_t0_denjiha): T0でみがわりの代わりにでんじはを入れ、フルHP・みがわりなし・カビゴンまひ状態でT1を迎える', () => {
  const config = buildConfig('build1_suno');
  const result = simulateTrial(config, mulberry32(1), { keepLog: true, openingScenario: 'preset_t0_denjiha' });
  const opening = result.log.filter((l) => l.startsWith('T0 '));
  assert.equal(opening.length, 3);
  assert.match(opening[2], /^T0 ハピナス: でんじは → 命中 → カビゴンまひ付与$/);
  // T1開始時点でハピナスはフルHP・みがわりなし、カビゴンは既にまひ済みのはず
  const t1Blissey = result.log.find((l) => l.startsWith('T1 ハピナス'));
  assert.ok(t1Blissey, 'T1にハピナスの行動ログが無い');
});

test('開幕シーケンス(preset_t0_denjiha_t1_ibaru): T0はpreset_t0_denjihaと同じ、T1はいばるになる', () => {
  const config = buildConfig('build1_suno');
  const result = simulateTrial(config, mulberry32(1), { keepLog: true, openingScenario: 'preset_t0_denjiha_t1_ibaru' });
  const opening = result.log.filter((l) => l.startsWith('T0 '));
  assert.equal(opening.length, 3);
  assert.match(opening[2], /^T0 ハピナス: でんじは → 命中 → カビゴンまひ付与$/);
  const t1 = result.log.find((l) => l.startsWith('T1 ハピナス'));
  assert.match(t1, /いばる/, `T1が いばる でない: ${t1}`);
});

test('せんせいのツメ保持型(build3・build5)はhasQuickClaw、他はfalse', () => {
  const { DEFENDERS } = require('../src/builds');
  const flags = DEFENDERS.map((d) => [d.id, !!d.hasQuickClaw]);
  assert.deepEqual(flags, [
    ['build1_suno', false],
    ['build2_stoic', false],
    ['build3_mao', true],
    ['build5_aichi', true],
    ['build4_main', false]
  ]);
});

test("開幕シーケンス(none_t1_ibaru): 開幕シーケンスなし・T1はいばるが強制される", () => {
  const config = buildConfig('build1_suno');
  const rng = mulberry32(1);
  const result = simulateTrial(config, rng, { keepLog: true, openingScenario: 'none_t1_ibaru' });
  assert.equal(result.log.some((l) => l.startsWith('T0')), false, 'T0の開幕シーケンスが入っていない');
  const t1 = result.log.find((l) => l.startsWith('T1 ハピナス'));
  assert.match(t1, /いばる/, `T1が いばる でない: ${t1}`);
});

test('こんらんを耐えた（自傷しなかった）ターンは、続けてまひ判定も行われうる（同一ターン内で連続する）', () => {
  const config = buildConfig('build1_suno');
  let found = null;
  for (let seed = 1; seed <= 500 && !found; seed += 1) {
    const result = simulateTrial(config, mulberry32(seed), { keepLog: true });
    for (let i = 0; i < result.log.length - 1; i += 1) {
      const turnOf = (line) => line.split(' ')[0];
      if (
        result.log[i].includes('こんらん判定を耐えて行動') &&
        result.log[i + 1] &&
        result.log[i + 1].includes('まひで動けない') &&
        turnOf(result.log[i]) === turnOf(result.log[i + 1])
      ) {
        found = [result.log[i], result.log[i + 1]];
      }
    }
  }
  assert.ok(found, '500seed以内に「こんらん耐え→同ターンでまひ全休」の組み合わせが見つからなかった');
});

test('せんせいのツメは急所率に影響しない（型を問わず段階0=1/16のまま）', () => {
  const config = buildConfig('build3_mao');
  let sawCrit = false;
  for (let seed = 1; seed <= 200 && !sawCrit; seed += 1) {
    const result = simulateTrial(config, mulberry32(seed), { keepLog: true });
    if (result.log.some((l) => l.includes('（急所/せんせいのツメ発動）'))) sawCrit = true;
  }
  assert.equal(sawCrit, false, 'せんせいのツメ発動が急所として誤ってログに出ている');
});
