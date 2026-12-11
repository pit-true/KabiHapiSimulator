'use strict';
// オーラサーチャー君の index.html + script.js を jsdom 上でそのまま動かすローダー。
// ダメージ計算の式にはいっさい触れず、ページ自身の関数・DOM をそのまま使う。
const fs = require('fs');
const path = require('path');
const { JSDOM, ResourceLoader, VirtualConsole } = require('jsdom');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function defaultDir() {
  if (process.env.AURA_DIR) return process.env.AURA_DIR;
  const la = process.env.LOCALAPPDATA || path.join(process.env.USERPROFILE || '', 'AppData', 'Local');
  return path.join(la, 'AuraSearcher-src');
}

// jsdom には innerText が無いので、表示テキストに近い形で補う（script.js が baseStats.innerText を読むため）
function installInnerText(window) {
  const BLOCK = new Set(['DIV', 'P', 'LI', 'UL', 'OL', 'TR', 'TABLE', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'SECTION', 'PRE', 'BR']);
  function walk(node, out) {
    for (const c of node.childNodes) {
      if (c.nodeType === 3) out.push(c.textContent);
      else if (c.nodeType === 1) {
        const tag = c.tagName;
        if (tag === 'SCRIPT' || tag === 'STYLE') continue;
        if (c.style && c.style.display === 'none') continue;
        const blk = BLOCK.has(tag);
        if (blk) out.push('\n');
        if (tag !== 'BR') walk(c, out);
        if (blk) out.push('\n');
      }
    }
  }
  Object.defineProperty(window.HTMLElement.prototype, 'innerText', {
    configurable: true,
    get() {
      const out = [];
      walk(this, out);
      return out.join('').replace(/[ \t]*\n[ \t\n]*/g, '\n').replace(/^\n+|\n+$/g, '');
    },
    set(v) { this.textContent = v; },
  });
}

async function loadPage(dir, { settleMs = 1200 } = {}) {
  const indexPath = path.join(dir, 'index.html');
  if (!fs.existsSync(indexPath)) {
    throw new Error(`AuraSearcher のソースが見つかりません: ${indexPath}\n環境変数 AURA_DIR でフォルダを指定してください。`);
  }
  const html = fs.readFileSync(indexPath, 'utf8');
  const alerts = [];
  const errors = [];

  class LocalLoader extends ResourceLoader {
    fetch(url) {
      const u = new URL(url);
      if (u.hostname !== 'localhost') return Promise.resolve(Buffer.from(''));
      const p = path.join(dir, decodeURIComponent(u.pathname));
      if (!fs.existsSync(p)) return Promise.resolve(Buffer.from(''));
      return Promise.resolve(fs.readFileSync(p));
    }
  }

  const vc = new VirtualConsole();
  vc.on('jsdomError', (e) => { if (!/Not implemented/.test(String(e && e.message))) errors.push(String(e && (e.detail || e.message))); });
  if (process.env.AURA_VERBOSE) vc.sendTo(console);

  const dom = new JSDOM(html, {
    url: 'http://localhost/',
    runScripts: 'dangerously',
    resources: new LocalLoader(),
    pretendToBeVisual: true,
    virtualConsole: vc,
    beforeParse(window) {
      installInnerText(window);
      window.alert = (m) => { alerts.push(String(m)); };
      window.confirm = () => true;
      window.prompt = () => null;
      window.scrollTo = () => {};
      window.Element.prototype.scrollIntoView = function () {};
      window.fetch = async (u) => {
        const p = path.join(dir, String(u).replace(/^\.?\//, ''));
        if (!fs.existsSync(p)) return { ok: false, status: 404, json: async () => { throw new Error('404'); }, text: async () => '' };
        const text = fs.readFileSync(p, 'utf8').replace(/^﻿/, '');
        return { ok: true, status: 200, json: async () => JSON.parse(text), text: async () => text };
      };
    },
  });
  const window = dom.window;
  await new Promise((res) => {
    if (window.document.readyState === 'complete') res();
    else window.addEventListener('load', res);
  });
  // データ読み込み待ち
  const ready = "pokemonData.length>0 && allPokemonData.length>0 && moveData.length>0 && itemData.length>0 && (typeMultiplierData && (Array.isArray(typeMultiplierData) ? typeMultiplierData.length : Object.keys(typeMultiplierData).length)>0)";
  for (let i = 0; i < 100; i++) {
    let ok = false;
    try { ok = window.eval(ready); } catch (e) { ok = false; }
    if (ok) break;
    await sleep(50);
  }
  await sleep(settleMs); // ページ側の setTimeout(500ms) 初期化を待つ
  return { dom, window, alerts, errors, ev: (code) => window.eval(code) };
}

module.exports = { loadPage, defaultDir, sleep };
