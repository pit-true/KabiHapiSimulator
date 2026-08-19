// 各型分のNトライアルバッチを実行し、logs/*.md とresults-<scenario>.jsonを生成する。
// ハピナスAIは単一の確定版ポリシー（src/battle.jsのchooseBlisseyMove）を使う。
// 使い方: node scripts/run-batch.js [trials] [openingScenario]
//   openingScenario: preset（デフォルト。ダメージ0想定でみがわり展開済みから開始） | none（開幕シーケンスなし）

const fs = require('node:fs');
const path = require('node:path');
const { BLISSEY, DEFENDERS } = require('../src/builds');
const { simulateBatch } = require('../src/simulate');

const trials = parseInt(process.argv[2], 10) || 10000;
const openingScenario = process.argv[3] || 'preset';
const logsDir = path.join(__dirname, '..', 'logs');
const resultsPath = path.join(__dirname, '..', `results-${openingScenario}.json`);

function formatCauseLabel(cause) {
  const labels = {
    confusion_self_hit: 'こんらん自傷でカビゴン瀕死',
    chikyuunage_finish: 'ちきゅうなげでカビゴン瀕死',
    struggle_finish: 'わるあがきでカビゴン瀕死',
    unshielded_hit: 'みがわり不在時の被弾でハピナス瀕死',
    unshielded_hit_critical: 'みがわり不在時の急所被弾でハピナス瀕死',
    struggle_recoil: 'わるあがき反動でハピナス瀕死',
    double_ko: '相討ち',
    turn_limit: '500ターン到達（打ち切り）',
    unknown: '不明'
  };
  return labels[cause] || cause;
}

function renderLogFile(defender, result) {
  const lines = [];
  lines.push(`# ${defender.label} 戦闘ログサンプル（開幕: ${openingScenario}）`);
  lines.push('');
  lines.push(`- 対象: ハピナス（いばる/みがわり/でんじは/ちきゅうなげ） vs ${defender.name}（${defender.move.name}固定, ${defender.hasQuickClaw ? 'せんせいのツメ' : 'たべのこし'}）`);
  lines.push(`- 全体${result.trials}試行中のハピナス勝率: ${(result.winRate * 100).toFixed(2)}%（95%信頼区間 ${(result.winRateCI95.lower * 100).toFixed(2)}%〜${(result.winRateCI95.upper * 100).toFixed(2)}%）`);
  lines.push('- 以下は再現可能なseed付きサンプル。まひ付与・急所発動などの分岐が起きたケースを優先的に収録。');
  lines.push('');

  result.sampleLogs.forEach((sample, idx) => {
    const winnerLabel = sample.winner === 'blissey' ? 'ハピナスの勝ち' : sample.winner === 'defender' ? `${defender.name}の勝ち` : sample.winner;
    lines.push(`## サンプル${idx + 1}（trial#${sample.trialIndex}, seed=${sample.seed}） — ${winnerLabel}（${sample.turns}ターン、決着理由: ${formatCauseLabel(sample.causeCategory)}）`);
    lines.push('');
    lines.push('```');
    sample.log.forEach((line) => lines.push(line));
    lines.push('```');
    lines.push('');
  });

  return lines.join('\n');
}

function main() {
  fs.mkdirSync(logsDir, { recursive: true });
  const summary = [];

  DEFENDERS.forEach((defender, i) => {
    console.log(`[${i + 1}/${DEFENDERS.length}] ${defender.label} を${trials}試行（開幕:${openingScenario}）...`);
    const result = simulateBatch({ attacker: BLISSEY, defender }, { trials, seed: 1000 + i, sampleLogCount: 8, openingScenario });

    const mdPath = path.join(logsDir, `${defender.id}-${openingScenario}.md`);
    fs.writeFileSync(mdPath, renderLogFile(defender, result), 'utf8');
    console.log(`  -> ${mdPath}`);
    console.log(`  勝率: ${(result.winRate * 100).toFixed(2)}%  中央値ターン数: ${result.turnStats.median}`);

    summary.push({
      defenderId: defender.id,
      label: defender.label,
      moveUsed: defender.move.name,
      item: defender.hasQuickClaw ? 'せんせいのツメ' : 'たべのこし',
      ...result,
      sampleLogs: undefined // results-*.jsonにはログ本体は含めない（logs/*.mdに分離済み）
    });
  });

  fs.writeFileSync(
    resultsPath,
    JSON.stringify({ trials, openingScenario, generatedFromSeedBase: 1000, summary }, null, 2),
    'utf8'
  );
  console.log(`\n集計結果を ${resultsPath} に保存しました。`);
}

main();
