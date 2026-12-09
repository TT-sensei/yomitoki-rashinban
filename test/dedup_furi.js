// texts/*.js のふりがな重複を整理する。
// 読み込み順（index.html の <script src> の並び）で、すでに定義済みのキーと同じ読みなら
// そのファイルの FURI から落とす。読みが違うキー（衝突）があればエラーで止まる。
// 使い方: cd ~/workspace/yomitoki-rashinban && node test/dedup_furi.js
const fs = require('fs');
const path = require('path');

const html = fs.readFileSync('index.html', 'utf8');
const order = [...html.matchAll(/<script src="(texts\/[^"]+\.js)"><\/script>/g)].map(m => m[1]);
console.log('load order:', order.join(', '));

// UIブロック（index.html の Object.assign(FURI, {...})）
const uiSrc = html.match(/Object\.assign\(FURI, \{[\s\S]*?\n\}\);/)[0];
const seen = {};
const conflicts = [];
function note(key, reading, where) {
  if (seen[key] && seen[key].reading !== reading) {
    conflicts.push(`${key}: ${seen[key].reading} (${seen[key].where}) vs ${reading} (${where})`);
  }
  if (!seen[key]) seen[key] = { reading, where };
}
const uiFuri = {};
new Function('FURI', uiSrc)(uiFuri);
Object.entries(uiFuri).forEach(([k, v]) => note(k, v, 'index.html(UI)'));

const files = {};
for (const f of order) {
  const src = fs.readFileSync(f, 'utf8');
  const T = [], F = {};
  const win = {};
  new Function('TEXTS', 'FURI', 'window', src)(T, F, win);
  const extra = Object.assign({}, win.FURI_EXTRA || {}, win.FURI_EXTRA2 || {});
  files[f] = { src, furi: F, extra };
  Object.entries(F).forEach(([k, v]) => note(k, v, f));
  Object.entries(extra).forEach(([k, v]) => note(k, v, f + '（追加辞書）'));
}

if (conflicts.length) {
  console.log('CONFLICTS:');
  conflicts.forEach(c => console.log('  ' + c));
  process.exit(1);
}

// 各ファイルの FURI を「そのファイルで初めて出るキーだけ」に書き直す
const defined = new Set(Object.keys(uiFuri));
for (const f of order) {
  const { src, furi, extra } = files[f];
  if (Object.keys(extra).length) {
    // 追加辞書（window.FURI_EXTRA*）は区切りコメント付きのまま残す。書き換えない。
    // 同読みの重複は実害なし（Object.assign で同じ値が上書きされるだけ）。衝突は上で検出済み。
    for (const k of Object.keys(extra)) defined.add(k);
    console.log(`${f}: 追加辞書 ${Object.keys(extra).length}件（そのまま）`);
    continue;
  }
  const keep = {};
  for (const [k, v] of Object.entries(furi)) {
    if (!defined.has(k)) keep[k] = v;
  }
  for (const k of Object.keys(keep)) defined.add(k);
  const pruned = Object.keys(furi).length - Object.keys(keep).length;
  if (pruned === 0 && Object.keys(furi).length === Object.keys(keep).length) {
    console.log(`${f}: そのまま (${Object.keys(keep).length}件)`);
    continue;
  }
  // FURIブロックを書き換える（長さ降順・あいうえお順で並べる）
  const fmt = o => {
    const keys = Object.keys(o).sort((a, b) => b.length - a.length || a.localeCompare(b, 'ja'));
    return keys.map(k => `  ${JSON.stringify(k)}: ${JSON.stringify(o[k])}`).join(',\n');
  };
  const block = 'Object.assign(FURI, {\n' + fmt(keep) + '});';
  const next = src.replace(/Object\.assign\(FURI, \{[\s\S]*?\n\}\);/, block);
  fs.writeFileSync(f, next);
  console.log(`${f}: ${Object.keys(furi).length}件 -> ${Object.keys(keep).length}件 (${pruned}件を他のファイルと重なるため落とした)`);
}
console.log('merged keys:', Object.keys(seen).length, '| conflicts: 0');
