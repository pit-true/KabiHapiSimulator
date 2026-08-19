// いばるみがわりハピナス vs たべのこしカビゴン 専用の対戦AI・ターン進行エンジン。
// 汎用の対戦AIではなく、この技構成専用の意思決定ロジックであることに注意
// （pokemon-builds.md, README.md 参照）。

const { physicalDamage, rollDamage, critRoll } = require('./damage');

const FULL_PARA_CHANCE = 0.25; // まひで行動不能
const CONFUSION_SELF_HIT_CHANCE = 0.5; // こんらんで自傷
// せんせいのツメ（Quick Claw）: 素早さ比較とは無関係に、持ち主が20%で先制する
const QUICK_CLAW_CHANCE = 0.2;
const SWAGGER_ACCURACY = 0.9; // いばる命中率
const THUNDER_WAVE_ACCURACY = 1.0; // でんじは命中率
const BODY_SLAM_PARALYZE_CHANCE = 0.3; // のしかかり追加効果（みがわり不在時のみ判定）
const LEFTOVERS_FRACTION = 1 / 16;
const MAX_SAFETY_TURNS = 500;
const LEVEL = 50;


// 全技PPアップ最大（基本PP + 3回分のPPアップ、切り捨て）
const BLISSEY_MAX_PP = {
  chikyuunage: 32, // 基本20
  ibaru: 24, // 基本15
  migawari: 16, // 基本10
  denjiha: 32 // 基本20
};

function randInt(min, max, rng) {
  return min + Math.floor(rng() * (max - min + 1));
}

function signedRank(rank) {
  return rank > 0 ? `+${rank}` : `${rank}`;
}

function log(list, turn, actor, text) {
  if (list) list.push(`T${turn} ${actor}: ${text}`);
}

function bump(events, key) {
  events[key] = (events[key] || 0) + 1;
}

function makeBlisseyState(attackerConfig) {
  return {
    name: 'ハピナス',
    maxHp: attackerConfig.stats.hp,
    hp: attackerConfig.stats.hp,
    b: attackerConfig.stats.b,
    atkRank: 0,
    paralyzed: false,
    confusionTurnsLeft: 0,
    subHp: 0,
    pp: { ...BLISSEY_MAX_PP },
    faintCause: null
  };
}

function makeDefenderState(defenderConfig) {
  return {
    name: defenderConfig.name,
    maxHp: defenderConfig.stats.hp,
    hp: defenderConfig.stats.hp,
    a: defenderConfig.stats.a,
    b: defenderConfig.stats.b,
    hasLeftovers: !!defenderConfig.hasLeftovers,
    atkRank: 0,
    paralyzed: false,
    confusionTurnsLeft: 0,
    faintCause: null
  };
}

// ハピナスAIの行動優先度（確定版・単一ポリシー）。ダッシュボード等の説明文もここから生成するので、
// 表現を変えたら POLICY_STEPS もあわせて更新すること。
const POLICY_STEPS = [
  '相手のHPが50以下（ちきゅうなげ1発で確殺可能）、または相手のたべのこし回復を差し引いた2発分の圏内（たべのこし持ちなら84以下、非所持なら100以下）かつみがわり健在なら最優先で決めに行く',
  'みがわりが壊れていれば最優先で貼り直す（HPが最大HPの1/4を超え、PPがある場合）',
  '相手のこんらんが解けていれば いばる',
  '相手がまだまひしていなければ でんじは',
  'それ以外は ちきゅうなげ'
];

// openingTurn: 'none'開幕（開幕みがわり未確立）のT1だけ1が渡され、でんじはを強制する
// （でんじはは命中100%なので必ず成功する）。T2以降は上書きなしで通常優先度に合流する——
// みがわりが張れる間は最優先で張り続け（1番）、張れなければ（HP不足等で）こんらん判定に落ちて
// いばるを選ぶ（2番）。'preset'開幕（常にopeningTurn=0）はこの上書きを通らず、T1時点で
// 既にみがわりがあるので通常優先度だけで自然にいばる→でんじはの順になる。
//
// 「確定圏内なら最優先」は検証の結果追加した項目: みがわりを消費HP84・たべのこし回復21で
// 維持し続けるとハピナス自身のHPがいずれ枯渇するため（README「なぜ『みがわり最優先』でも
// 勝率21%止まりなのか」参照）、その場で仕留められるならみがわり温存より確実に決着をつける方が
// 平均勝率が上がることをA/Bで確認した（約21.4%→約24.0%、旧4型平均10000試行。5型平均では約23.2%）。
//
// 「確定圏内」の判定基準は2026-08-19に見直した。一時期「実機のHPバー（赤ゲージ入り＝ドット数<10）
// で視認できる情報のみを使う」基準（hpBarDots）を採用していたが、これは通常のポケモン対戦を想定
// したもの。コロシアム/XDでは双方の正確な残りHP数値がそのまま画面に表示されるため、この作品を
// 前提にする場合は視覚的なHPバー近似を経由する必要がなく、素の数値で判定してよい（赤ゲージ基準
// とHP<=50基準の勝率差はごく僅かで、100万試行で結果が食い違ったのは0.245%のみだった）。
// これに加えて、ちきゅうなげ2発で確殺できる範囲まで踏み込む判定も追加した。みがわりが健在なら
// 1発目のあとの反撃をみがわりが肩代わりするため、反撃を受けずに2発目を撃てる。閾値は
// 「50×2=100から、相手のたべのこし回復1回分（floor(maxHP/16)）を引いた安全圏」で、
// たべのこしを持たない型は回復を差し引く必要がないため単純に100を使う（2026-08-20、型ごとに
// 正確な閾値を計算するよう変更。以前はたべのこし非所持型も一律84で簡略化していた）。
function twoHitKillThreshold(def) {
  return def.hasLeftovers ? 100 - Math.floor(def.maxHp / 16) : 100;
}

function chooseBlisseyMove(atk, def, openingTurn = 0) {
  if (openingTurn === 1 && !def.paralyzed && atk.pp.denjiha > 0) return 'denjiha';
  if (openingTurn === 2 && def.confusionTurnsLeft <= 0 && atk.pp.ibaru > 0) return 'ibaru'; // T0でんじは済み・T1はいばる強制（preset_t0_denjiha_t1_ibaru用）
  if (atk.pp.chikyuunage > 0 && (def.hp <= LEVEL || (def.hp <= twoHitKillThreshold(def) && atk.subHp > 0))) return 'chikyuunage'; // 確殺圏内（1発50確殺、またはみがわり健在で2発確殺）なら最優先

  const canSub = atk.subHp <= 0 && atk.hp > Math.floor(atk.maxHp / 4) && atk.pp.migawari > 0;
  if (canSub) return 'migawari';
  if (def.confusionTurnsLeft <= 0 && atk.pp.ibaru > 0) return 'ibaru';
  if (!def.paralyzed && atk.pp.denjiha > 0) return 'denjiha';
  if (atk.pp.chikyuunage > 0) return 'chikyuunage';
  return 'struggle'; // 全技PP切れ（想定上ほぼ到達しない）
}

function applyConfusionTick(state, rng, logList, turn, events, selfHitKey) {
  // 戻り値: trueなら行動不能（自傷含む）
  if (state.confusionTurnsLeft <= 0) return false;
  state.confusionTurnsLeft -= 1;
  if (state.confusionTurnsLeft === 0) {
    log(logList, turn, state.name, 'こんらんが治った');
    return false;
  }
  if (rng() < CONFUSION_SELF_HIT_CHANCE) {
    bump(events, selfHitKey);
    const range = physicalDamage({
      attack: state.a,
      defense: state.b,
      level: LEVEL,
      power: 40,
      atkRank: state.atkRank,
      defRank: 0,
      isStab: false,
      typeEffectiveness: 1,
      isCritical: false
    });
    const dealt = rollDamage(range.baseDamage, rng);
    state.hp = Math.max(0, state.hp - dealt);
    log(logList, turn, state.name, `こんらん自傷（残り${state.confusionTurnsLeft}ターン） -${dealt} (残HP${state.hp}/${state.maxHp})`);
    if (state.hp === 0) state.faintCause = 'confusion_self_hit';
    return true;
  }
  log(logList, turn, state.name, `こんらん判定を耐えて行動（残り${state.confusionTurnsLeft}ターン）`);
  return false;
}

function applyLeftovers(state, hasLeftovers, logList, turn) {
  if (state.hp <= 0 || !hasLeftovers) return;
  const heal = Math.floor(state.maxHp * LEFTOVERS_FRACTION);
  if (heal <= 0) return;
  const before = state.hp;
  state.hp = Math.min(state.maxHp, state.hp + heal);
  if (state.hp !== before) {
    log(logList, turn, state.name, `たべのこし回復 +${state.hp - before} (残HP${state.hp}/${state.maxHp})`);
  }
}

// 開幕想定シーケンス（T0扱い）: 別のポケモン（ラティオス）に受け出ししている場面で、相手は
// めいそう等の積み技を選択した（＝ダメージ0）と仮定して計算を単純化する。そこからカビゴンに
// 交代されたターンにみがわりを展開してから、通常のターンループ（カビゴンの実際の行動）に入る前の
// ハピナスの初期状態を作る（338 → みがわり展開-84 → たべのこし回復+21 = 275）。
// カビゴンはこの間まだ何も行動しない（交代のみのため）。
//
// scenario:
//   'preset'（デフォルト）: 上記の通り。T1は通常優先度に任せる（みがわり健在なので自然にいばるが出る）
//   'none': 開幕シーケンスを行わず、フルHP・みがわりなしからいきなりターン1を始める。
//     T1は通常優先度に任せず、でんじはを強制する（採用形。①〜⑦の②に対応）
//   'none_t1_ibaru': 'none'と同じくフルHP・みがわりなしから開始するが、T1はでんじはの代わりに
//     いばるを強制する（比較用。①〜⑦の①に対応。単純に優先度へ任せると通常優先度どおりいばるが
//     出るだけだが、②との対比を明示するため専用のscenario名にしている）
//   'preset_t1_denjiha': T0は'preset'と同じ（みがわり展開・275HP）だが、T1のいばるを強制的に
//     でんじはに差し替える（比較用。開幕みがわり済みでも最初の1手をでんじはにした場合の検証）
//   'preset_t0_denjiha': T0でみがわりの代わりにでんじはを入れる（フルHP・みがわりなし・
//     カビゴンは1ターン目を迎える前に既にまひ状態、という開幕。比較用）
//   'preset_t0_denjiha_t1_ibaru': T0は'preset_t0_denjiha'と同じ（でんじは・フルHP・みがわりなし）。
//     T1はみがわりの代わりにいばるを強制する（B62でもA+2のA150のしかかり/おんがえしを急所以外は
//     必ず耐えてT2でみがわり展開可能、という前提のパターン。比較用）
//   'preset_t0_ibaru': T0でみがわり・でんじはの代わりにいばるを入れる（フルHP・みがわりなし・
//     まひなし・こんらんのみ付与済み、という開幕）。T1以降は通常優先度に委ねる（比較用）
function applyOpeningSwitchIn(blissey, snorlax, hasDefenderLeftovers, logList, scenario = 'preset', rng = Math.random) {
  if (scenario === 'none' || scenario === 'none_t1_ibaru') return;

  log(logList, 0, 'ラティオス', 'めいそう（ハピナスへのダメージなし）');
  log(logList, 0, 'ラティオス', 'カビゴンに交代');

  if (blissey.hp > 0) {
    if (scenario === 'preset_t0_denjiha' || scenario === 'preset_t0_denjiha_t1_ibaru') {
      snorlax.paralyzed = true;
      const parts = [`でんじは → 命中 → ${snorlax.name}まひ付与`];
      const heal = Math.floor(blissey.maxHp * LEFTOVERS_FRACTION);
      if (heal > 0 && blissey.hp < blissey.maxHp) {
        blissey.hp = Math.min(blissey.maxHp, blissey.hp + heal);
        parts.push(`たべのこし回復（残HP${blissey.hp}/${blissey.maxHp}）`);
      }
      log(logList, 0, 'ハピナス', parts.join('→'));
    } else if (scenario === 'preset_t0_ibaru') {
      const parts = [];
      if (rng() < SWAGGER_ACCURACY) {
        snorlax.atkRank = Math.min(6, snorlax.atkRank + 2);
        snorlax.confusionTurnsLeft = randInt(2, 5, rng);
        parts.push(`いばる → 命中(90%) → ${snorlax.name}A${signedRank(snorlax.atkRank)}, こんらん付与`);
      } else {
        parts.push('いばる → 外れ');
      }
      const heal = Math.floor(blissey.maxHp * LEFTOVERS_FRACTION);
      if (heal > 0 && blissey.hp < blissey.maxHp) {
        blissey.hp = Math.min(blissey.maxHp, blissey.hp + heal);
        parts.push(`たべのこし回復（残HP${blissey.hp}/${blissey.maxHp}）`);
      }
      log(logList, 0, 'ハピナス', parts.join('→'));
    } else {
      const cost = Math.floor(blissey.maxHp / 4);
      const parts = [];
      if (blissey.hp > cost && blissey.pp.migawari > 0) {
        blissey.pp.migawari -= 1;
        blissey.hp -= cost;
        blissey.subHp = cost;
        parts.push(`みがわり展開（残HP${blissey.hp}/${blissey.maxHp}, みがわりHP${blissey.subHp}）`);
      } else {
        parts.push('みがわりは展開せず（HP不足）');
      }
      const heal = Math.floor(blissey.maxHp * LEFTOVERS_FRACTION);
      if (heal > 0 && blissey.hp < blissey.maxHp) {
        blissey.hp = Math.min(blissey.maxHp, blissey.hp + heal);
        parts.push(`たべのこし回復（残HP${blissey.hp}/${blissey.maxHp}）`);
      }
      log(logList, 0, 'ハピナス', parts.join('→'));
    }
  }
  // カビゴンは交代してきただけなので行動していないが、ターン終了時効果（たべのこし）は入る
  applyLeftovers(snorlax, hasDefenderLeftovers, logList, 0);
}

function executeBlisseyMove(move, atk, def, rng, logList, turn, events) {
  switch (move) {
    case 'ibaru': {
      atk.pp.ibaru -= 1;
      if (rng() < SWAGGER_ACCURACY) {
        bump(events, 'swaggerHit');
        def.atkRank = Math.min(6, def.atkRank + 2);
        // 実機仕様: 攻撃ランク上昇は既にこんらん中でも乗るが、こんらん付与自体は
        // 既にこんらん中なら不発（残りターンは上書きされない）
        if (def.confusionTurnsLeft <= 0) {
          // 内部カウンタを2〜5で設定。相手自身の行動時（このターン中の後の番も含む）に1ずつ減り、
          // 0になったターンに治る。カウンタの値＝そのまま「治るまでのターン数」ではない
          // （設定した同じターン内で最初の1減算が起こるため）点に注意。詳細はREADME参照。
          def.confusionTurnsLeft = randInt(2, 5, rng);
          log(logList, turn, 'ハピナス', `いばる → 命中(90%) → ${def.name}A${signedRank(def.atkRank)}, こんらん付与`);
        } else {
          log(logList, turn, 'ハピナス', `いばる → 命中(90%) → ${def.name}A${signedRank(def.atkRank)}（こんらん中のため再付与なし）`);
        }
      } else {
        bump(events, 'swaggerMiss');
        log(logList, turn, 'ハピナス', 'いばる → 外れ');
      }
      break;
    }
    case 'migawari': {
      atk.pp.migawari -= 1;
      const cost = Math.floor(atk.maxHp / 4);
      atk.hp -= cost;
      atk.subHp = cost;
      log(logList, turn, 'ハピナス', `みがわり展開（HP-${cost} → 残HP${atk.hp}/${atk.maxHp}, みがわりHP${atk.subHp}）`);
      break;
    }
    case 'denjiha': {
      atk.pp.denjiha -= 1;
      if (rng() < THUNDER_WAVE_ACCURACY) {
        def.paralyzed = true;
        log(logList, turn, 'ハピナス', `でんじは → 命中 → ${def.name}まひ付与`);
      } else {
        log(logList, turn, 'ハピナス', 'でんじは → 外れ');
      }
      break;
    }
    case 'chikyuunage': {
      atk.pp.chikyuunage -= 1;
      const dealt = LEVEL; // Lv50固定・急所/タイプ相性なし
      def.hp = Math.max(0, def.hp - dealt);
      log(logList, turn, 'ハピナス', `ちきゅうなげ → ${dealt}ダメージ (残HP${def.hp}/${def.maxHp})`);
      if (def.hp === 0) def.faintCause = 'chikyuunage_finish';
      break;
    }
    case 'struggle': {
      const dealt = 25;
      def.hp = Math.max(0, def.hp - dealt);
      const recoil = Math.max(1, Math.floor(atk.maxHp / 4));
      atk.hp = Math.max(0, atk.hp - recoil);
      log(logList, turn, 'ハピナス', `わるあがき → ${dealt}ダメージ（反動${recoil}）`);
      if (def.hp === 0) def.faintCause = 'struggle_finish';
      if (atk.hp === 0) atk.faintCause = 'struggle_recoil';
      break;
    }
    default:
      throw new Error(`未知の技: ${move}`);
  }
}

function executeDefenderAttack(state, blissey, defenderConfig, rng, logList, turn, events) {
  // せんせいのツメ（Quick Claw）は急所とは無関係（先制のみ）。急所率は常に段階0=1/16固定。
  const isCritical = critRoll(0, rng);
  bump(events, 'defenderAttackRolls');
  if (isCritical) bump(events, 'defenderCrits');

  const range = physicalDamage({
    attack: state.a,
    defense: blissey.b,
    level: LEVEL,
    power: defenderConfig.move.power,
    atkRank: state.atkRank,
    defRank: 0,
    isStab: true, // カビゴン=ノーマル、のしかかり/おんがえし=ノーマル技
    typeEffectiveness: 1,
    isCritical
  });
  const dealt = rollDamage(range.baseDamage, rng);
  const critNote = isCritical ? '（急所）' : '';

  if (blissey.subHp > 0) {
    const before = blissey.subHp;
    blissey.subHp = Math.max(0, blissey.subHp - dealt);
    if (blissey.subHp === 0) {
      bump(events, 'subBroken');
      log(logList, turn, state.name, `${defenderConfig.move.name}${critNote} → 命中(${dealt}) → みがわり破壊`);
    } else {
      log(logList, turn, state.name, `${defenderConfig.move.name}${critNote} → 命中(${dealt}) → みがわりが受ける (残みがわりHP${blissey.subHp})`);
    }
    return;
  }

  blissey.hp = Math.max(0, blissey.hp - dealt);
  log(logList, turn, state.name, `${defenderConfig.move.name}${critNote} → 命中(${dealt}) → ハピナス被弾 (残HP${blissey.hp}/${blissey.maxHp})`);
  if (blissey.hp === 0) {
    blissey.faintCause = isCritical ? 'unshielded_hit_critical' : 'unshielded_hit';
    return;
  }
  const paralyzeChance = defenderConfig.move.paralyzeChance || 0;
  if (paralyzeChance > 0 && !blissey.paralyzed && rng() < paralyzeChance) {
    bump(events, 'bodySlamParalyzeBlissey');
    blissey.paralyzed = true;
    log(logList, turn, state.name, `${defenderConfig.move.name}追加効果 → ハピナスまひ付与`);
  }
}

function runActorTurn(side, blissey, snorlax, defenderConfig, rng, logList, turn, events, openingTurn) {
  const state = side === 'blissey' ? blissey : snorlax;
  const other = side === 'blissey' ? snorlax : blissey;
  if (state.hp <= 0 || other.hp <= 0) return;

  // こんらん判定→まひ判定の順で1つずつ判定する。こんらんで「自傷した」場合はそこで行動が終わり
  // まひ判定は行わないが、「耐えた」場合・「治った」場合はどちらも同じターン内で続けてまひ判定
  // （25%全休）が行われる。
  if (state.confusionTurnsLeft > 0) {
    const stuck = applyConfusionTick(
      state,
      rng,
      logList,
      turn,
      events,
      side === 'blissey' ? 'blisseyConfusionSelfHit' : 'defenderConfusionSelfHit'
    );
    if (stuck) return;
  }
  if (state.paralyzed) {
    bump(events, side === 'blissey' ? 'blisseyParaRolls' : 'defenderParaRolls');
    if (rng() < FULL_PARA_CHANCE) {
      bump(events, side === 'blissey' ? 'blisseyFullPara' : 'defenderFullPara');
      log(logList, turn, state.name, 'まひで動けない');
      return;
    }
  }

  if (side === 'blissey') {
    const move = chooseBlisseyMove(blissey, snorlax, openingTurn);
    executeBlisseyMove(move, blissey, snorlax, rng, logList, turn, events);
  } else {
    executeDefenderAttack(snorlax, blissey, defenderConfig, rng, logList, turn, events);
  }
}

// config: { attacker: {stats, hasQuickClaw?}, defender: {name, stats, hasQuickClaw, hasLeftovers, move:{name,power,class}} }
// options.openingScenario: 'preset'（デフォルト。ラティオス受け出し・ダメージ0想定からみがわり）
//                        | 'none'（開幕シーケンスなし。フルHP・みがわりなしから即ターン1、比較用）
//                        | 'preset_t1_denjiha'（T0はpresetと同じ、T1のいばるをでんじはに差し替え、比較用）
//                        | 'preset_t0_denjiha'（T0でみがわりの代わりにでんじは、比較用）
//                        | 'preset_t0_denjiha_t1_ibaru'（T0はpreset_t0_denjihaと同じ、T1はいばる強制、比較用）
function simulateTrial(config, rng, { keepLog = false, openingScenario = 'preset' } = {}) {
  const logList = keepLog ? [] : null;
  const blissey = makeBlisseyState(config.attacker);
  const snorlax = makeDefenderState(config.defender);
  const events = {};
  let turn = 0;

  applyOpeningSwitchIn(blissey, snorlax, !!config.defender.hasLeftovers, logList, openingScenario, rng);

  while (blissey.hp > 0 && snorlax.hp > 0 && turn < MAX_SAFETY_TURNS) {
    turn += 1;
    // 'none'開幕（開幕みがわり未確立）と'preset_t1_denjiha'（T1をでんじはに差し替え）のT1だけ、
    // でんじは強制の固定オープニングを使う。'preset_t0_denjiha_t1_ibaru'と'none_t1_ibaru'のT1だけは
    // いばるを強制する
    const forceOpeningDenjiha =
      (openingScenario === 'none' || openingScenario === 'preset_t1_denjiha') && turn === 1;
    const forceOpeningIbaru =
      (openingScenario === 'preset_t0_denjiha_t1_ibaru' || openingScenario === 'none_t1_ibaru') && turn === 1;
    const openingTurn = forceOpeningDenjiha ? 1 : forceOpeningIbaru ? 2 : 0;
    const blisseyBaseSpeed = blissey.paralyzed ? Math.floor(config.attacker.stats.s / 4) : config.attacker.stats.s;
    const snorlaxBaseSpeed = snorlax.paralyzed ? Math.floor(config.defender.stats.s / 4) : config.defender.stats.s;

    // せんせいのツメ（Quick Claw）判定は素早さの上下とは独立に毎ターム行う
    let blisseyQuickClaw = false;
    if (config.attacker.hasQuickClaw) {
      bump(events, 'blisseyQuickClawRolls');
      blisseyQuickClaw = rng() < QUICK_CLAW_CHANCE;
      if (blisseyQuickClaw) bump(events, 'blisseyQuickClawActivations');
    }
    let snorlaxQuickClaw = false;
    if (config.defender.hasQuickClaw) {
      bump(events, 'defenderQuickClawRolls');
      snorlaxQuickClaw = rng() < QUICK_CLAW_CHANCE;
      if (snorlaxQuickClaw) bump(events, 'defenderQuickClawActivations');
    }

    const blisseySpeed = blisseyQuickClaw ? Infinity : blisseyBaseSpeed;
    const snorlaxSpeed = snorlaxQuickClaw ? Infinity : snorlaxBaseSpeed;

    let order;
    if (blisseySpeed > snorlaxSpeed) order = ['blissey', 'defender'];
    else if (snorlaxSpeed > blisseySpeed) order = ['defender', 'blissey'];
    else order = rng() < 0.5 ? ['blissey', 'defender'] : ['defender', 'blissey'];

    for (const side of order) {
      if (blissey.hp <= 0 || snorlax.hp <= 0) break;
      runActorTurn(side === 'blissey' ? 'blissey' : 'defender', blissey, snorlax, config.defender, rng, logList, turn, events, openingTurn);
    }

    if (blissey.hp > 0) applyLeftovers(blissey, !!config.attacker.hasLeftovers, logList, turn);
    if (snorlax.hp > 0) applyLeftovers(snorlax, !!config.defender.hasLeftovers, logList, turn);
  }

  let winner;
  let causeCategory;
  if (blissey.hp <= 0 && snorlax.hp <= 0) {
    winner = 'draw';
    causeCategory = 'double_ko';
  } else if (snorlax.hp <= 0) {
    winner = 'blissey';
    causeCategory = snorlax.faintCause || 'unknown';
  } else if (blissey.hp <= 0) {
    winner = 'defender';
    causeCategory = blissey.faintCause || 'unknown';
  } else {
    winner = 'timeout';
    causeCategory = 'turn_limit';
  }

  return {
    winner,
    turns: turn,
    causeCategory,
    log: logList,
    events,
    finalBlisseyHp: blissey.hp,
    finalDefenderHp: snorlax.hp
  };
}

module.exports = { simulateTrial, chooseBlisseyMove, BLISSEY_MAX_PP, BODY_SLAM_PARALYZE_CHANCE, POLICY_STEPS };
