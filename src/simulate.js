const { simulateTrial } = require('./battle');
const { mulberry32, deriveSeed } = require('./rng');

function wilsonInterval(successes, n, z = 1.96) {
  if (n === 0) return { lower: 0, upper: 1 };
  const p = successes / n;
  const denom = 1 + (z * z) / n;
  const center = p + (z * z) / (2 * n);
  const margin = z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n));
  return {
    lower: Math.max(0, (center - margin) / denom),
    upper: Math.min(1, (center + margin) / denom)
  };
}

function percentile(sortedArr, p) {
  if (sortedArr.length === 0) return 0;
  const idx = Math.min(sortedArr.length - 1, Math.floor(p * sortedArr.length));
  return sortedArr[idx];
}

// config: { attacker, defender } (builds.jsのbuildConfig()の戻り値)
// options: { trials, seed, sampleLogCount, openingScenario }
function simulateBatch(config, options = {}) {
  const trials = options.trials || 10000;
  const baseSeed = options.seed ?? 12345;
  const sampleLogCount = options.sampleLogCount ?? 8;
  const openingScenario = options.openingScenario || 'preset';

  let blisseyWins = 0;
  let defenderWins = 0;
  let draws = 0;
  let timeouts = 0;
  const turnsList = [];
  const causeCounts = {};
  const events = {};
  const sampleLogs = [];
  // ログは全トライアルでは保持しない（メモリ節約のため代表候補のみ）。
  // 先頭に偏らないよう、試行全体に均等な間隔で候補を拾う。seedは決定的なので
  // 後からkeepLog:trueで同一seedを再実行すれば任意のトライアルを再現できる。
  const candidatePoolSize = Math.max(sampleLogCount * 20, 100);
  const logStride = Math.max(1, Math.floor(trials / candidatePoolSize));

  for (let i = 0; i < trials; i += 1) {
    const seed = deriveSeed(baseSeed, i);
    const rng = mulberry32(seed);
    const wantLog = i % logStride === 0;
    const result = simulateTrial(config, rng, { keepLog: wantLog, openingScenario });

    if (result.winner === 'blissey') blisseyWins += 1;
    else if (result.winner === 'defender') defenderWins += 1;
    else if (result.winner === 'draw') draws += 1;
    else if (result.winner === 'timeout') timeouts += 1;

    turnsList.push(result.turns);
    causeCounts[result.causeCategory] = (causeCounts[result.causeCategory] || 0) + 1;

    Object.entries(result.events).forEach(([k, v]) => {
      events[k] = (events[k] || 0) + v;
    });

    if (wantLog) {
      sampleLogs.push({ trialIndex: i, seed, ...result });
    }
  }

  turnsList.sort((a, b) => a - b);

  // サンプルログの選別：勝ち/負けそれぞれから、まひ付与やせんせいのツメ発動など
  // 分岐が起きたケースを優先し、無ければ短いトライアルから採用する
  function pickSamples(winnerKey, count) {
    const candidates = sampleLogs.filter((r) => r.winner === winnerKey);
    const interesting = candidates.filter(
      (r) =>
        (r.events.bodySlamParalyzeBlissey || 0) > 0 ||
        (r.events.defenderCrits || 0) > 0 ||
        (r.events.blisseyFullPara || 0) > 0 ||
        (r.events.defenderFullPara || 0) > 0
    );
    const rest = candidates.filter((r) => !interesting.includes(r));
    return interesting.concat(rest).slice(0, count);
  }

  const chosenBlissey = pickSamples('blissey', Math.ceil(sampleLogCount / 2));
  const chosenDefender = pickSamples('defender', Math.floor(sampleLogCount / 2));

  const winRate = blisseyWins / trials;
  const ci = wilsonInterval(blisseyWins, trials);

  return {
    trials,
    blisseyWins,
    defenderWins,
    draws,
    timeouts,
    winRate,
    winRateCI95: ci,
    turnStats: {
      min: turnsList[0] || 0,
      max: turnsList[turnsList.length - 1] || 0,
      median: percentile(turnsList, 0.5),
      p90: percentile(turnsList, 0.9),
      p99: percentile(turnsList, 0.99)
    },
    causeCounts,
    events,
    // 観測頻度 vs 理論値（内部整合性チェック）
    checks: {
      swaggerHitRateObserved:
        (events.swaggerHit || 0) / Math.max(1, (events.swaggerHit || 0) + (events.swaggerMiss || 0)),
      swaggerHitRateExpected: 0.9,
      defenderCritRateObserved: (events.defenderCrits || 0) / Math.max(1, events.defenderAttackRolls || 0),
      defenderCritRateExpected: 1 / 16, // せんせいのツメ(Quick Claw)は急所と無関係なので型を問わず常に段階0
      fullParaRateObserved:
        ((events.blisseyFullPara || 0) + (events.defenderFullPara || 0)) /
        Math.max(1, (events.blisseyParaRolls || 0) + (events.defenderParaRolls || 0)),
      fullParaRateExpected: 0.25,
      defenderQuickClawRateObserved: config.defender.hasQuickClaw
        ? (events.defenderQuickClawActivations || 0) / Math.max(1, events.defenderQuickClawRolls || 0)
        : null,
      defenderQuickClawRateExpected: config.defender.hasQuickClaw ? 0.2 : null
    },
    sampleLogs: chosenBlissey.concat(chosenDefender)
  };
}

function simulateBuildsBatch(attacker, defenders, options = {}) {
  return defenders.map((defender) => ({
    defenderId: defender.id,
    label: defender.label,
    result: simulateBatch({ attacker, defender }, options)
  }));
}

module.exports = { simulateBatch, simulateBuildsBatch, wilsonInterval };
