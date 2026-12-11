#!/usr/bin/env node
// Greevil's six uncaught shadow Pokémon. "seen" counts fixed preceding slots.
const { parseArgs } = require('node:util');

const team = ['サイドン', 'ファイヤー', 'ナッシー', 'ケンタロス', 'フリーザー', 'サンダー'];
const natures = 'がんばりや さみしがり ゆうかん いじっぱり やんちゃ ずぶとい すなお のんき わんぱく のうてんき おくびょう せっかち まじめ ようき むじゃき ひかえめ おっとり れいせい てれや うっかりや おだやか おとなしい なまいき しんちょう きまぐれ'.split(' ');
const types = '格闘 飛行 毒 地面 岩 虫 ゴースト 鋼 炎 水 草 電気 エスパー 氷 ドラゴン 悪'.split(' ');
const hex = n => n.toString(16).toUpperCase().padStart(8, '0');
const next = s => (Math.imul(s, 0x343fd) + 0x269ec3) >>> 0;
const prev = s => (Math.imul(s, 0xb9b33155) + 0xa170f641) >>> 0;
function advance(seed, count) {
  const step = count < 0 ? prev : next;
  for (let i = 0; i < Math.abs(count); i++) seed = step(seed);
  return seed;
}
function pidEndingAt(seed) {
  return ((prev(seed) & 0xffff0000) | (seed >>> 16)) >>> 0;
}
function shiny(pid, xor) {
  return ((pid >>> 16) ^ (pid & 65535) ^ xor) < 8;
}
function generate(start, xor) {
  const first = advance(start, 3);
  const hab = first >>> 16;
  const scd = next(first) >>> 16;
  const raw = [hab & 31, hab >> 5 & 31, hab >> 10 & 31, scd & 31, scd >> 5 & 31, scd >> 10 & 31];
  const bits = shift => raw.reduce((sum, iv, i) => sum + (((iv >> shift) & 1) << i), 0);
  let end = advance(first, 4);
  let pid = pidEndingAt(end);
  let skips = 0;
  while (shiny(pid, xor)) {
    end = advance(end, 2);
    pid = pidEndingAt(end);
    skips++;
  }
  const [h, a, b, s, c, d] = raw;
  return { start: hex(start), ivStart: hex(advance(start, 2)), end: hex(end), pid: hex(pid),
    ivs: [h, a, b, c, d, s], nature: natures[pid % 25], skips,
    hiddenPower: types[Math.floor(bits(0) * 15 / 63)] + (30 + Math.floor(bits(1) * 40 / 63)) };
}
function cameraExtra(angle) {
  if (angle === 8) return 5;
  return angle < 5 ? 1 : 2;
}
function replay(seed, seen, xor) {
  const battle = hex(seed);
  let angle;
  do {
    seed = next(seed);
    angle = (seed >>> 16) % 10;
  } while (angle === 3);
  seed = advance(seed, cameraExtra(angle) + 2); // camera parameters and enemy IDs
  const slots = team.map((species, i) => {
    if (i < seen) {
      seed = advance(seed, 5);
      return { species, fixed: true };
    }
    const result = generate(seed, xor);
    seed = parseInt(result.end, 16);
    return { species, ...result };
  });
  return { battle, seen, xor, angle, slots };
}
// Reverse every permitted number of immediately preceding shiny PID rolls.
function* slotStarts(end, xor) {
  if (shiny(pidEndingAt(end), xor)) return;
  let prior = advance(end, -2);
  yield advance(prior, -5);
  while (shiny(pidEndingAt(prior), xor)) {
    prior = advance(prior, -2);
    yield advance(prior, -5);
  }
}
function* battleSeeds(start, seen, xor, slot = 4) {
  if (slot >= 0) {
    const starts = slot < seen ? [advance(start, -5)] : slotStarts(start, xor);
    for (const s of starts) yield* battleSeeds(s, seen, xor, slot - 1);
    return;
  }
  const afterCamera = advance(start, -2);
  for (const extra of [1, 2, 5]) {
    let s = advance(afterCamera, -extra);
    const angle = (s >>> 16) % 10;
    if (angle === 3 || cameraExtra(angle) !== extra) continue;
    s = prev(s);
    yield s;
    while ((s >>> 16) % 10 === 3) {
      s = prev(s);
      yield s;
    }
  }
}
function* ivStarts([h, a, b, c, d, s]) {
  const hab = h | (a << 5) | (b << 10);
  const scd = s | (c << 5) | (d << 10);
  for (let low = 0; low < 65536; low++) {
    const state = ((hab << 16) | low) >>> 0;
    if (((next(state) >>> 16) & 32767) === scd) {
      yield advance(state, -3);
      yield advance((state ^ 0x80000000) >>> 0, -3);
    }
  }
}
function* pidStarts(pid, xor) {
  for (let low = 0; low < 65536; low++) {
    const highState = ((pid & 0xffff0000) | low) >>> 0;
    const end = next(highState);
    if ((end >>> 16) === (pid & 65535)) yield* slotStarts(end, xor);
  }
}
function main(args) {
  const { values, positionals } = parseArgs({ args, allowPositionals: true, options: {
    seen: { type: 'string' }, tid: { type: 'string' }, sid: { type: 'string' },
    help: { type: 'boolean', short: 'h' }
  } });
  if (values.help || !args.length) {
    console.log('node scripts/xd-zapdos.js <pid HEX | ivs H,A,B,C,D,S | replay HEX> [--seen 0|2|3|4|5] [--tid DEC --sid DEC]\nPID/IV search checks all listed encounter states by default. Replay needs --seen. Default example IDs: 0/0.');
    return;
  }
  const [mode, input] = positionals;
  if (!['pid','ivs','replay'].includes(mode) || positionals.length !== 2) throw Error('Expected pid, ivs or replay and one argument.');
  const numeric = (x, max) => /^\d+$/.test(x) && Number(x) <= max;
  if ((values.tid === undefined) !== (values.sid === undefined)) throw Error('Supply both trainer IDs.');
  const tid = values.tid ?? '0', sid = values.sid ?? '0';
  if (![tid,sid].every(x => numeric(x, 65535))) throw Error('IDs must be decimal 0..65535.');
  const xor = Number(tid) ^ Number(sid);
  const groups = [0, 2, 3, 4, 5];
  if (values.seen !== undefined && !groups.map(String).includes(values.seen)) throw Error('Invalid seen prefix.');
  const seen = values.seen === undefined ? groups : [Number(values.seen)];
  let seed;
  if (mode !== 'ivs') {
    if (!/^(?:0x)?[0-9a-f]{1,8}$/i.test(input)) throw Error('Expected hexadecimal uint32.');
    seed = parseInt(input, 16);
  }
  if (mode === 'replay') {
    if (seen.length !== 1) throw Error('Replay needs --seen.');
    return replay(seed, seen[0], xor);
  }
  const ivs = input.split(',');
  if (mode === 'ivs' && (ivs.length !== 6 || !ivs.every(x => numeric(x, 31)))) throw Error('Expected six IVs in H,A,B,C,D,S order.');
  const starts = mode === 'pid' ? pidStarts(seed, xor) : ivStarts(ivs.map(Number));
  return { tid: Number(tid), sid: Number(sid), candidates: Array.from(starts, start => {
    const pokemon = generate(start, xor);
    const routes = seen.map(count => {
      const battles = Array.from(battleSeeds(start, count, xor), battle => {
        const trace = replay(battle, count, xor);
        if (trace.slots[5].start !== pokemon.start) throw Error('Reverse/forward mismatch');
        return hex(battle);
      });
      return { seen: count, battles };
    });
    return { ...pokemon, routes };
  }) };
}
if (require.main === module) {
  try {
    const result = main(process.argv.slice(2));
    if (result) console.log(JSON.stringify(result, null, 2));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
module.exports = { main, battleSeeds, replay, generate };
