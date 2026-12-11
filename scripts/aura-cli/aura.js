#!/usr/bin/env node
'use strict';
// オーラサーチャー君 CLI
// 本物の index.html + script.js を jsdom で動かし、画面操作と同じ手順で入力して結果を読む。
// ダメージ式は一切再実装しない（ページの関数が計算する）。
const fs = require('fs');
const path = require('path');
const { loadPage, defaultDir, sleep } = require('./page');

// ---------------------------------------------------------------- 引数
const HELP = `使い方: node aura.js <mode> [options]

モード
  receive   被ダメ計算。受けたダメージから相手(敵)の個体値を推定する
  give      与ダメ計算。自分の技のダメージを出す

一覧
  --list-pokemon [--all]     相手ポケモン(出現データ)の一覧。--all で全ポケモン
  --list-moves <ポケモン>     そのポケモンが使う技(出現データ)。--all を付けると全技
  --list-natures              性格一覧

共通
  --enemy <名前>      相手ポケモン(giveでは防御側)。--target も同じ
  --origin <XD|Co|FRLG|...>   出身(同名の別個体の切り替えボタン)
  --level <N>         相手レベル(defLevel)
  --nature <性格>     相手の性格
  --iv a=30,b=31      相手の個体値固定(hp,a,b,c,d,s。繰り返し可)
  --weather <none|sunny|rain|darkness|sandstorm>
  --wall --burn --double-battle --badge --crit   各チェックボックス
  --check <id[=0|1]>  任意のチェックボックスをID指定でON/OFF(繰り返し可)
  --set <id=値>       任意の入力欄/セレクトをID指定で設定(繰り返し可)
  --json              JSONで出力
  --verbose           ページ内のconsole出力を表示

receive
  --move <技名>       相手が使った技
  --multi-hit <2-5>   連続技の受けた回数
  --kick <1|2|3>      トリプルキックの何発目か
  --pinch <最大:現在>  きしかいせい/じたばた用の相手HP
  --atk-rank N --spatk-rank N      相手の攻撃/特攻ランク
  --me <名前>         自分の受けたポケモン  --slot <1|2> 自分①/②
  --max-hp N          被弾前HP(1発だけのとき)  --hp-after N 被弾後HP
  --hit <前:後[:技]>  被弾の記録。繰り返すと絞り込みが累積する
  --b N --d N         自分のB/D実数値
  --def-rank N --spdef-rank N      自分の防御/特防ランク
  --dark --darkness --def-badge --def-double   (ダークポケモン/くらやみ/バッジ補正/ダブル半減)
  --crit2             被ダメ側の急所(Critical2Check)
  --mouka --shinryoku --gekiryuu --mushi --yoga --harikiri   特性発動
  --no-tracking       連続する結果を保持(個体絞り込み)をOFFにする

give
  --me <名前>         自分ポケモン(攻撃側)
  --my-level N        自分レベル
  --atk N             A/C実数値(ページに入力する値)
  --atk-from iv=30,ev=0,nature=ひかえめ   A/C実数値を種族値から計算して入れる(入力補助)
  --move <技名>  --item <持ち物>
  --atk-rank N --def-rank N        自分の攻撃/相手の防御ランク
  --pinch-hp 最大:現在 / --recoil-hp 最大:現在  きしかいせい・すてみタックル用

環境変数: AURA_DIR (AuraSearcherのフォルダ。既定は %LOCALAPPDATA%\\AuraSearcher-src)
`;

function parseArgs(argv) {
  const o = { _: [], iv: [], check: [], set: [], hit: [] };
  const flags = new Set(['all', 'json', 'verbose', 'help', 'wall', 'burn', 'double-battle', 'badge', 'crit', 'dark', 'darkness',
    'def-badge', 'def-double', 'crit2', 'mouka', 'shinryoku', 'gekiryuu', 'mushi', 'yoga', 'harikiri', 'no-tracking',
    'list-pokemon', 'list-natures']);
  const multi = new Set(['iv', 'check', 'set', 'hit']);
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '-h') { o.help = true; continue; }
    if (!a.startsWith('--')) { o._.push(a); continue; }
    const k = a.slice(2);
    if (k === 'list-moves') {
      o['list-moves'] = true;
      if (argv[i + 1] && !argv[i + 1].startsWith('--')) o['list-moves-name'] = argv[++i];
      continue;
    }
    if (flags.has(k)) { o[k] = true; continue; }
    const v = argv[++i];
    if (v === undefined) fail(`オプション --${k} に値がありません。`);
    if (multi.has(k)) o[k].push(v); else o[k] = v;
  }
  if (o.target && !o.enemy) o.enemy = o.target;
  return o;
}

class UserError extends Error {}
function fail(msg) { throw new UserError(msg); }
const int = (v, name) => {
  const n = Number(v);
  if (!Number.isFinite(n)) fail(`${name} には数値を指定してください(指定値: ${v})`);
  return n;
};

// ---------------------------------------------------------------- ページ操作
class Aura {
  constructor(page) {
    this.p = page; this.w = page.window; this.d = page.window.document;
  }
  el(id) { const e = this.d.getElementById(id); if (!e) fail(`ページに要素 #${id} がありません。`); return e; }
  ev(code) { return this.p.ev(code); }
  fire(e, type) { e.dispatchEvent(new this.w.Event(type, { bubbles: true })); }
  setValue(id, v) { const e = this.el(id); e.value = String(v); this.fire(e, 'input'); this.fire(e, 'change'); return e; }
  setCheck(id, on) {
    const e = this.el(id);
    if (e.checked !== !!on) { e.checked = !!on; this.fire(e, 'input'); this.fire(e, 'change'); }
  }
  setSelect(id, v) {
    const e = this.el(id);
    const opt = Array.from(e.options).find((o) => o.value === String(v));
    if (!opt) fail(`#${id} に選択肢 ${v} はありません(選べる値: ${Array.from(e.options).map((o) => o.value).join(', ')})`);
    e.value = String(v); this.fire(e, 'change');
  }
  text(id) { return this.el(id).innerText || ''; }
  alerts() { return this.p.alerts; }
  data(name) { return this.ev(name); }

  // ---- 名前検索
  findEnemy(name) {
    const list = this.data('pokemonData');
    let m = list.filter((p) => p.name === name);
    if (!m.length) m = list.filter((p) => p.hiragana === name);
    if (!m.length) m = list.filter((p) => p.romaji && p.romaji.toLowerCase() === name.toLowerCase());
    if (!m.length) {
      const sug = suggest(list.map((p) => p), name);
      fail(`相手ポケモン「${name}」が見つかりません。` + (sug.length ? `\nもしかして: ${sug.join(', ')}` : '') + `\n一覧: --list-pokemon`);
    }
    return m;
  }
  findMine(name) {
    const list = this.data('allPokemonData');
    let m = list.find((p) => p.name === name) || list.find((p) => p.hiragana === name) ||
      list.find((p) => p.romaji && p.romaji.toLowerCase() === name.toLowerCase());
    if (!m) {
      const sug = suggest(list, name);
      fail(`ポケモン「${name}」が見つかりません。` + (sug.length ? `\nもしかして: ${sug.join(', ')}` : '') + `\n一覧: --list-pokemon --all`);
    }
    return m;
  }
  findMove(name) {
    const list = this.data('moveData');
    const m = list.find((x) => x.name === name);
    if (!m) {
      const sug = [...new Set(list.map((x) => x.name))].filter((n) => n.includes(name) || name.includes(n)).slice(0, 8);
      fail(`技「${name}」が見つかりません。` + (sug.length ? `\nもしかして: ${sug.join(', ')}` : '') + `\n一覧: --list-moves <ポケモン> --all`);
    }
    return m;
  }

  // ---- 相手ポケモンの設定 (searchPokemon 〜 性格 〜 個体値)
  setEnemy(o) {
    const variants = this.findEnemy(o.enemy);
    const origins = [...new Set(variants.map((v) => v.origin))];
    let origin = o.origin;
    if (origin && !origins.includes(origin)) {
      fail(`「${variants[0].name}」の出身 ${origin} は存在しません。選べる出身: ${origins.join(', ')}`);
    }
    this.setValue('searchPokemon', variants[0].name);
    this.w.selectPokemon();
    if (origin) {
      const btn = Array.from(this.d.querySelectorAll('#originButtons .origin-btn')).find((b) => b.textContent === origin);
      if (btn) btn.click();
      else if (origins.length > 1) fail(`出身ボタン ${origin} が見つかりません。`);
      else if (variants[0].origin !== origin) fail(`出身 ${origin} は選べません。`);
    }
    this.enemyVariant = origin ? variants.find((v) => v.origin === origin) : variants[0];
    if (o.level !== undefined) { this.setValue('defLevel', int(o.level, '--level')); this.w.updateLevel(); }
    if (o.nature !== undefined) {
      const names = this.data('natureDataList').map((n) => n.name);
      if (!names.includes(o.nature)) fail(`性格「${o.nature}」が見つかりません。性格一覧: ${names.join(', ')}`);
      this.setValue('searchNature', o.nature);
    }
    for (const spec of o.iv) {
      for (const part of spec.split(',')) {
        const [stat, val] = part.split('=');
        if (!['hp', 'a', 'b', 'c', 'd', 's'].includes((stat || '').toLowerCase()) || val === undefined) {
          fail(`--iv の書き方が違います: ${part} (例: a=30,b=31。stat は hp,a,b,c,d,s)`);
        }
        this.setIv(stat.toLowerCase(), int(val, '--iv ' + stat));
      }
    }
  }
  setIv(stat, value) {
    if (value < 0 || value > 31) fail(`個体値は0〜31です(${stat}=${value})`);
    const btn = this.d.querySelector(`#ivButtons .iv-btn[data-stat="${stat}"][data-value="${value}"]`);
    if (btn) { this.w.selectIv(stat, value, btn); return; }
    const other = this.d.querySelector(`#ivButtons .iv-btn.other[data-stat="${stat}"]`);
    this.w.showCustomIv(stat, other);
    const input = this.el('customIv' + (stat === 'hp' ? 'HP' : stat.toUpperCase()));
    input.value = String(value);
    this.w.applyCustomIv(stat, input);
  }

  applyCommonChecks(o) {
    if (o.weather !== undefined) this.setSelect('weatherSelect', o.weather);
    const map = { wall: 'wallCheck', burn: 'burnCheck', 'double-battle': 'doubleCheck', badge: 'badgeBoostCheck', crit: 'CriticalCheck' };
    for (const [k, id] of Object.entries(map)) if (o[k]) this.setCheck(id, true);
    if (o.badge) this.setCheck('defBadgeBoostCheck', true);
    for (const c of o.check) {
      const [id, v] = c.split('=');
      this.setCheck(id, v === undefined ? true : !(v === '0' || v === 'false'));
    }
    for (const s of o.set) {
      const i = s.indexOf('=');
      if (i < 0) fail(`--set は id=値 の形で指定してください: ${s}`);
      this.setValue(s.slice(0, i), s.slice(i + 1));
    }
  }

  // 技リスト(receive)で技を選ぶ
  selectEnemyMove(name) {
    const sel = this.el('movesSelect');
    const opts = Array.from(sel.options);
    if (!opts.length) fail('技リストが空です。相手ポケモンに技が登録されていません。');
    let idx = 0;
    if (name) {
      idx = opts.findIndex((x) => x.textContent === name);
      if (idx < 0) fail(`技「${name}」は ${this.enemyVariant.name}(${this.enemyVariant.origin}) の技リストにありません。\n選べる技: ${opts.map((x) => x.textContent).join(', ')}`);
    }
    sel.selectedIndex = idx; this.fire(sel, 'change');
    return opts[idx].textContent;
  }

  blocks() {
    const ids = ['highlightedResult', 'secondResultBlock', 'estimateResult'];
    const r = {};
    for (const id of ids) {
      const e = this.el(id);
      r[id] = e.innerText.trim();
    }
    return r;
  }
}

function suggest(list, name) {
  const toKata = (s) => s.replace(/[ぁ-ゖ]/g, (m) => String.fromCharCode(m.charCodeAt(0) + 0x60));
  const q = toKata(name.toLowerCase());
  const out = [];
  for (const p of list) {
    const n = p.name;
    if (n.includes(q) || toKata(n).startsWith(q.slice(0, 2)) && !out.includes(n)) out.push(n);
    if (out.length >= 8) break;
  }
  return [...new Set(out)];
}

// ---------------------------------------------------------------- 結果の構造化
function parseRanges(text) {
  // ページ表示例: "防:95 ダ:200 A:87～102" / "A個体値:4↓～(31↓)～15"
  const res = {};
  if (!text) return res;
  for (const line of text.split(/\r?\n/)) {
    let m = line.match(/([HABCDS])[:：]\s*(\d+)\s*[~～〜]\s*(\d+)/);
    if (m) res.statRange = Object.assign(res.statRange || {}, { [m[1]]: [Number(m[2]), Number(m[3])] });
    else if ((m = line.match(/([HABCDS])[:：]\s*(\d+)\s*$/))) res.statRange = Object.assign(res.statRange || {}, { [m[1]]: [Number(m[2]), Number(m[2])] });
    m = line.match(/^([HABCDS])?個体値[:：]\s*(.+)$/);
    if (m) {
      res.ivText = m[2].trim();
      // 例 "4↓～(31↓)～15" -> 各要素 {iv, nature(↑/↓/空), mid(括弧=範囲の途中にある31)}
      res.ivParts = m[2].split(/[~～〜]/).map((t) => {
        const mm = t.trim().match(/^(\()?(\d+)([↑↓]?)\)?$/);
        return mm ? { iv: Number(mm[2]), nature: mm[3] || '', paren: !!mm[1] } : { raw: t.trim() };
      });
    }
  }
  return res;
}

// ---------------------------------------------------------------- 各モード
async function modeReceive(a, o) {
  if (!o.enemy) fail('--enemy <相手ポケモン> が必要です。');
  a.setEnemy(o);
  const moveName = a.selectEnemyMove(o.move);
  if (o['multi-hit'] !== undefined) a.setSelect('multiHitCount', int(o['multi-hit'], '--multi-hit'));
  if (o.kick !== undefined) {
    const k = int(o.kick, '--kick'); if (![1, 2, 3].includes(k)) fail('--kick は 1,2,3 のどれかです。');
    const r = a.el('kick' + k); r.checked = true; a.fire(r, 'change'); a.fire(r, 'click');
  }
  if (o.pinch !== undefined) {
    const [mx, cur] = o.pinch.split(':');
    a.setValue('pinchUp2_maxHP', int(mx, '--pinch')); a.setValue('pinchUp2_currentHP', int(cur, '--pinch'));
  }
  if (o['atk-rank'] !== undefined) a.setSelect('atkRank', int(o['atk-rank'], '--atk-rank'));
  if (o['spatk-rank'] !== undefined) a.setSelect('spAtkRank', int(o['spatk-rank'], '--spatk-rank'));

  const slot = o.slot === undefined ? 1 : int(o.slot, '--slot');
  if (![1, 2].includes(slot)) fail('--slot は 1 か 2 です。');
  a.el('targetAllyPick' + slot).checked = true; a.fire(a.el('targetAllyPick' + slot), 'change');
  if (o.me) {
    const mine = a.findMine(o.me);
    const inputId = slot === 2 ? 'searchDefPokemon2' : 'searchDefPokemon';
    a.el(inputId).value = mine.name;
    if (slot === 2) a.w.selectMyPokemonSlot(2); else a.fire(a.el(inputId), 'blur');
  }
  const rank = (id, v, name) => { if (v !== undefined) a.setSelect(id, int(v, name)); };
  rank('defRank' + slot, o['def-rank'], '--def-rank');
  rank('spDefRank' + slot, o['spdef-rank'], '--spdef-rank');
  if (o.b !== undefined) a.setValue('defValueB' + slot, int(o.b, '--b'));
  if (o.d !== undefined) a.setValue('defValueD' + slot, int(o.d, '--d'));

  // チェックボックス類。selectPokemon が一度リセットしているので、ここで設定する。
  const cmap = { dark: 'darkPokemonCheck', darkness: 'darknessCheck', 'def-badge': 'defBadgeBoostCheck', 'def-double': 'defDoubleCheck',
    crit2: 'Critical2Check', mouka: 'moukaCheck', shinryoku: 'shinryokuCheck', gekiryuu: 'gekiryuuCheck', mushi: 'mushiNoShiraseCheck',
    yoga: 'yogaPowerCheck', harikiri: 'harikiriCheck' };
  for (const [k, id] of Object.entries(cmap)) if (o[k]) a.setCheck(id, true);
  a.applyCommonChecks(o);
  if (o['no-tracking']) a.setCheck('trackingCheckbox', false);

  // 被弾リスト
  let hits = o.hit.map((h) => {
    const [b, c, mv] = h.split(':');
    if (c === undefined) fail(`--hit は 前HP:後HP[:技] の形で指定してください: ${h}`);
    return { before: int(b, '--hit'), after: int(c, '--hit'), move: mv };
  });
  if (!hits.length) {
    if (o['max-hp'] === undefined || o['hp-after'] === undefined) fail('--hit 前:後 か、--max-hp と --hp-after が必要です。');
    hits = [{ before: int(o['max-hp'], '--max-hp'), after: int(o['hp-after'], '--hp-after') }];
  }

  const steps = [];
  for (const h of hits) {
    if (h.move) a.selectEnemyMove(h.move);
    a.setValue('maxHP' + slot, h.before); a.setValue('currentHP' + slot, h.after);
    const before = a.alerts().length;
    a.el('estimateIvButton').click();
    await sleep(20);
    const newAlerts = a.alerts().slice(before);
    if (newAlerts.length) fail('ページの警告: ' + newAlerts.join(' / '));
    const b = a.blocks();
    steps.push({ hit: `${h.before}:${h.after}`, damage: h.before - h.after, move: h.move || moveName, blocks: b });
  }
  const last = steps[steps.length - 1];
  const tt = (s) => [s.blocks.highlightedResult, s.blocks.secondResultBlock, s.blocks.estimateResult].filter(Boolean).join('\n');
  return {
    mode: 'receive', enemy: a.enemyVariant.name, origin: a.enemyVariant.origin, move: moveName,
    steps, final: last.blocks, text: steps.length > 1
      ? steps.map((s, i) => `■ ${i + 1}回目 (${s.hit}, ダメージ${s.damage}, ${s.move})\n${tt(s)}`).join('\n\n')
      : tt(last),
    parsed: { highlighted: parseRanges(last.blocks.highlightedResult), second: parseRanges(last.blocks.secondResultBlock), estimate: parseRanges(last.blocks.estimateResult) },
  };
}

function calcStat(base, iv, ev, level, natMod, isHp) {
  // 入力補助専用の一般的な実数値式(ダメージ式ではない)
  const core = Math.floor(((base * 2 + iv + Math.floor(ev / 4)) * level) / 100);
  return isHp ? core + level + 10 : Math.floor((core + 5) * natMod);
}

async function modeGive(a, o) {
  if (!o.enemy) fail('--enemy <防御側ポケモン> が必要です(与ダメ計算は被ダメ側セクションの相手を対象にします)。');
  if (!o.me) fail('--me <自分ポケモン> が必要です。');
  if (!o.move) fail('--move <技名> が必要です。');
  a.setEnemy(o);
  const mine = a.findMine(o.me);
  const mv = a.findMove(o.move);
  a.setValue('searchMyPokemon', mine.name); a.w.selectMyPokemon();
  a.setValue('level', o['my-level'] !== undefined ? int(o['my-level'], '--my-level') : 50);
  let atk = o.atk !== undefined ? int(o.atk, '--atk') : undefined;
  let atkNote;
  if (o['atk-from']) {
    const sp = Object.fromEntries(o['atk-from'].split(',').map((x) => x.split('=')));
    const lv = o['my-level'] !== undefined ? int(o['my-level'], '--my-level') : 50;
    const nat = a.data('natureDataList').find((n) => n.name === (sp.nature || 'まじめ'));
    if (!nat) fail(`性格「${sp.nature}」が見つかりません。--list-natures`);
    const special = mv.category === 'Special';
    const base = mine.basestats[special ? 3 : 1];
    const mod = nat[special ? 'c' : 'a'] || 1.0;
    atk = calcStat(base, sp.iv === undefined ? 31 : int(sp.iv, 'iv'), sp.ev === undefined ? 0 : int(sp.ev, 'ev'), lv, mod, false);
    atkNote = `${special ? 'C' : 'A'}実数値 ${atk} (種族値${base} IV${sp.iv === undefined ? 31 : sp.iv} EV${sp.ev || 0} ${sp.nature || 'まじめ'} Lv${lv})`;
  }
  if (atk === undefined) fail('--atk <実数値> か --atk-from iv=..,ev=..,nature=.. が必要です。');
  a.setValue('atk', atk);
  a.setValue('searchMyMove', mv.name);
  if (o.item) {
    const items = a.data('itemData');
    if (!items.find((i) => i.name === o.item)) fail(`持ち物「${o.item}」が見つかりません。候補: ${items.map((i) => i.name).slice(0, 30).join(', ')} ...`);
    a.setValue('searchItem', o.item);
  }
  if (o['atk-rank'] !== undefined) a.setSelect('selfAtkRank', int(o['atk-rank'], '--atk-rank'));
  if (o['def-rank'] !== undefined) a.setSelect('targetDefRank', int(o['def-rank'], '--def-rank'));
  a.applyCommonChecks(o);
  for (const [k, pre] of [['pinch-hp', 'pinchUp_'], ['recoil-hp', 'sutemiTackle_']]) {
    if (o[k] !== undefined) {
      const [mx, cur] = o[k].split(':');
      a.setValue(pre + 'maxHP', int(mx, '--' + k)); a.setValue(pre + 'currentHP', int(cur, '--' + k));
    }
  }
  const before = a.alerts().length;
  a.el('giveDamageButton').click();
  await sleep(20);
  const al = a.alerts().slice(before);
  if (al.length) fail('ページの警告: ' + al.join(' / '));
  let text = a.text('resultSection').replace(/^計算結果\n?/, '').replace(/\nダメージ結果を保持する\s*$/, '').trim();
  const m = text.match(/ダメージ[:：]\s*(\d+)\s*[～~]\s*(\d+)/);
  const pct = text.match(/割合[:：]\s*([\d.]+)%\s*[～~]\s*([\d.]+)%/);
  const kn = text.match(/回数[:：]\s*(.+)/);
  return {
    mode: 'give', attacker: mine.name, defender: a.enemyVariant.name, origin: a.enemyVariant.origin, move: mv.name,
    attackStatNote: atkNote, text,
    parsed: m ? { minDamage: Number(m[1]), maxDamage: Number(m[2]), percent: pct ? [Number(pct[1]), Number(pct[2])] : undefined, hits: kn ? kn[1].trim() : undefined } : {},
  };
}

// ---------------------------------------------------------------- 一覧
function lists(a, o) {
  const out = [];
  if (o['list-pokemon']) {
    if (o.all) for (const p of a.data('allPokemonData')) out.push(`${p.name}\t${(p.type || []).join('/')}\t${(p.basestats || []).join('-')}`);
    else for (const p of a.data('pokemonData')) out.push(`${p.name}\t${p.origin || ''}\tLv${p.level ?? ''}\t${(p.moves || []).join(', ')}`);
  }
  if (o['list-natures']) {
    const lab = { a: 'A', b: 'B', c: 'C', d: 'D', s: 'S' };
    for (const n of a.data('natureDataList')) {
      const up = Object.keys(lab).filter((k) => n[k] > 1.0).map((k) => lab[k]).join('');
      const dn = Object.keys(lab).filter((k) => n[k] < 1.0).map((k) => lab[k]).join('');
      out.push(`${n.name}\t${up || '-'}↑ ${dn || '-'}↓`);
    }
  }
  if (o['list-moves']) {
    const name = o['list-moves-name'];
    if (o.all || !name) {
      for (const m of a.data('moveData')) out.push(`${m.name}\t${m.type || ''}\t${m.category || ''}\t威力${m.power ?? ''}`);
    }
    if (name) {
      const variants = a.findEnemy(name);
      for (const v of variants) out.push(`${v.name} (${v.origin} Lv${v.level ?? ''}): ${(v.moves || []).join(', ')}`);
    }
  }
  return out;
}

// ---------------------------------------------------------------- main
async function main() {
  const o = parseArgs(process.argv.slice(2));
  const mode = o._[0];
  const anyList = o['list-pokemon'] || o['list-moves'] || o['list-natures'];
  if (o.help || (!mode && !anyList)) { process.stdout.write(HELP); return; }
  if (o.verbose) process.env.AURA_VERBOSE = '1';
  const dir = defaultDir();
  const page = await loadPage(dir, { settleMs: anyList ? 0 : 1200 });
  const a = new Aura(page);
  if (anyList) {
    const lines = lists(a, o);
    if (o.json) console.log(JSON.stringify(lines, null, 2)); else console.log(lines.join('\n'));
    return;
  }
  if (!['receive', 'give'].includes(mode)) fail(`モード「${mode}」は未対応です。receive か give を指定してください。`);
  const res = mode === 'receive' ? await modeReceive(a, o) : await modeGive(a, o);
  if (o.json) console.log(JSON.stringify(res, null, 2)); else console.log(res.attackStatNote ? `[入力] ${res.attackStatNote}\n${res.text}` : res.text);
}

main().then(() => process.exit(0), (e) => {
  if (e instanceof UserError) { console.error('エラー: ' + e.message); process.exit(2); }
  console.error(e && e.stack || e); process.exit(1);
});
