const fs = require('node:fs');
const path = require('node:path');

const DATA_DIR = path.join(__dirname, '..', 'data');

function loadJson(filename) {
  return JSON.parse(fs.readFileSync(path.join(DATA_DIR, filename), 'utf8'));
}

let _pokemon = null;
let _moves = null;
let _items = null;
let _typeMultiplier = null;

function allPokemon() {
  if (!_pokemon) _pokemon = loadJson('all_pokemon_data.json');
  return _pokemon;
}

function allMoves() {
  if (!_moves) _moves = loadJson('pokemon_moves.json');
  return _moves;
}

function allItems() {
  if (!_items) _items = loadJson('item.json');
  return _items;
}

function typeMultiplierTable() {
  if (!_typeMultiplier) _typeMultiplier = loadJson('type_multiplier.json');
  return _typeMultiplier;
}

function getPokemon(name) {
  return allPokemon().find((p) => p.name === name) || null;
}

function getMove(name) {
  return allMoves().find((m) => m.name === name) || null;
}

function getItem(name) {
  return allItems().find((i) => i.name === name) || null;
}

// 3genDamageCalculator/script.js:4066-4076 の calculateStats を移植（純粋関数）
function calcStats({ base, level, nature = {}, iv = {}, ev = {} }) {
  const stats = {};
  const hpBase = base.hp * 2 + (iv.hp || 0) + Math.floor((ev.hp || 0) / 4);
  stats.hp = Math.floor((hpBase * level) / 100) + level + 10;

  ['a', 'b', 'c', 'd', 's'].forEach((stat) => {
    const b = base[stat] * 2 + (iv[stat] || 0) + Math.floor((ev[stat] || 0) / 4);
    const levelCalc = Math.floor((b * level) / 100);
    const beforeNature = levelCalc + 5;
    stats[stat] = Math.floor(beforeNature * (nature[stat] || 1.0));
  });

  return stats;
}

function typeEffectiveness(moveType, defenderTypes) {
  const table = typeMultiplierTable();
  return (defenderTypes || []).reduce((eff, defType) => {
    const v = table[moveType] && table[moveType][defType];
    return v === undefined ? eff : eff * v;
  }, 1.0);
}

module.exports = {
  allPokemon,
  allMoves,
  allItems,
  typeMultiplierTable,
  getPokemon,
  getMove,
  getItem,
  calcStats,
  typeEffectiveness
};
