// pokemon-builds.md に記載の対象個体。実数値は既に算出済みのものをそのまま使用する
// （calc_stats経由の再計算はしない）。

const BLISSEY = {
  name: 'ハピナス',
  stats: { hp: 338, a: null, b: 62, c: null, d: 177, s: 94 },
  hasLeftovers: true
};

const DEFENDERS = [
  {
    id: 'build1_suno',
    label: 'アドカレ2025のテンプレのろいカウンターカビゴン',
    name: 'カビゴン',
    stats: { hp: 263, a: 150, b: 110, c: 76, d: 131, s: 55 },
    hasLeftovers: true,
    hasQuickClaw: false,
    move: { name: 'のしかかり', power: 85, paralyzeChance: 0.3 },
    fullMoves: ['のしかかり', 'カウンター', 'のろい', 'かみなり']
  },
  {
    id: 'build2_stoic',
    label: '第一回横浜ダイパオフ優勝カビゴン',
    name: 'カビゴン',
    stats: { hp: 263, a: 150, b: 110, c: null, d: 131, s: 55 },
    hasLeftovers: true,
    hasQuickClaw: false,
    move: { name: 'のしかかり', power: 85, paralyzeChance: 0.3 },
    fullMoves: ['のしかかり', 'カウンター', 'のろい', 'じわれ']
  },
  {
    id: 'build3_mao',
    label: '第二回レトロユニオンオフ優勝カビゴン（せんせいのツメ）',
    name: 'カビゴン',
    stats: { hp: 255, a: 131, b: 117, c: null, d: 156, s: 51 },
    hasLeftovers: false,
    // せんせいのツメ＝Quick Claw（20%で素早さ無関係に先制。急所とは無関係、他型と同じ1/16のまま）
    hasQuickClaw: true,
    move: { name: 'のしかかり', power: 85, paralyzeChance: 0.3 },
    fullMoves: ['のしかかり', 'カウンター', 'じわれ', 'じばく']
  },
  {
    id: 'build5_aichi',
    label: '第三回愛知モンフェスタ優勝カビゴン（せんせいのツメ）',
    name: 'カビゴン',
    stats: { hp: 235, a: 178, b: 85, c: null, d: 162, s: 51 },
    hasLeftovers: false,
    hasQuickClaw: true,
    move: { name: 'のしかかり', power: 85, paralyzeChance: 0.3 },
    fullMoves: ['のしかかり', 'じしん', 'じばく', 'シャドーボール']
  },
  {
    id: 'build4_main',
    label: '第三回ロストジェネレーションオフ優勝カビゴン（おんがえし）',
    name: 'カビゴン',
    stats: { hp: 256, a: 150, b: 110, c: 76, d: 131, s: 62 },
    hasLeftovers: true,
    hasQuickClaw: false,
    move: { name: 'おんがえし', power: 102, paralyzeChance: 0 },
    fullMoves: ['おんがえし', 'じわれ', 'カウンター', 'のろい']
  }
];

function buildConfig(defenderId) {
  const defender = DEFENDERS.find((d) => d.id === defenderId);
  if (!defender) throw new Error(`未知のビルド: ${defenderId}`);
  return { attacker: BLISSEY, defender };
}

module.exports = { BLISSEY, DEFENDERS, buildConfig };
