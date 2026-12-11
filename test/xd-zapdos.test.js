const test = require('node:test');
const assert = require('node:assert/strict');
const { main, battleSeeds, generate, replay } = require('../scripts/xd-zapdos');

const start = 0x6FCE6E4F;
const pid = '9FC0E5EB';
const ivs = [30, 30, 30, 31, 31, 31];

test('PID inversion and IV inversion agree with the original v2.0.1 search row', () => {
  const rows = main(['ivs', ivs.join(',')]).candidates;
  assert.equal(rows.length, 4);
  const row = rows.find(r => r.nature === 'ひかえめ');
  assert.deepEqual(main(['pid', pid]).candidates, [row]);
  assert.equal(row.ivStart, 'A5FD8741');
  assert.equal(row.end, 'E5EB7DC4');
  assert.equal(row.hiddenPower, '氷70');
  assert.deepEqual(row.routes.map(r => r.battles), [[], ['8BF2A47B'], [], ['D5EA47B6'], []]);
});

test('All trainer shiny classes, including preceding shadow rerolls, replay from battle start', () => {
  const counts = [];
  for (const seen of [0, 2, 3, 4, 5]) {
    let hits = 0;
    for (let xor = 0; xor < 65536; xor += 8) {
      if (generate(start, xor).pid !== pid) continue;
      for (const seed of battleSeeds(start, seen, xor)) {
        const zapdos = replay(seed, seen, xor).slots[5];
        assert.deepEqual(zapdos.ivs, ivs);
        assert.equal(zapdos.pid, pid);
        hits++;
      }
    }
    counts.push(hits);
  }
  assert.deepEqual(counts, [0, 8188, 2, 8190, 0]);
});

test('A rerolled PID can belong to more than one spread', () => {
  const rows = main(['pid', pid, '--tid', '0', '--sid', String(0xebb8)]).candidates;
  assert.deepEqual(rows.map(r => r.skips), [0, 1]);
  assert.deepEqual(rows[1].ivs, [21, 7, 20, 15, 9, 29]);
  assert.deepEqual(main(['pid', pid, '--tid', '0', '--sid', String(0x7a2f)]).candidates, []);
});
