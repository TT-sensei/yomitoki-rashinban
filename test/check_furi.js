const fs = require('fs');
const html0 = fs.readFileSync('index.html', 'utf8');
const files = [...html0.matchAll(/<script src="texts\/([^"]+)\.js"><\/script>/g)].map(m => m[1]);
const FURI = {};
const EXTRA = {};   // texts/furi-extra*.js の window.FURI_EXTRA / FURI_EXTRA2（UIブロックのあとで足す）
const texts = [];
for (const f of files) {
  const src = fs.readFileSync('texts/' + f + '.js', 'utf8');
  const win = {};
  const ns = new Function('window', 'const TEXTS=[]; const FURI={};' + src + '; return {TEXTS, FURI, RASHINBAN_TEXTS: window.RASHINBAN_TEXTS, FURI_EXTRA: window.FURI_EXTRA, FURI_EXTRA2: window.FURI_EXTRA2};')(win);
  const got = ns.TEXTS.length ? ns.TEXTS : (ns.RASHINBAN_TEXTS || []);
  texts.push(...got);
  Object.assign(FURI, ns.FURI);
  Object.assign(EXTRA, ns.FURI_EXTRA || {}, ns.FURI_EXTRA2 || {});
}
const html = fs.readFileSync('index.html', 'utf8');
const uiMatch = html.match(/Object\.assign\(FURI, \{([\s\S]*?)\n\}\);/);
for (const [, k, v] of uiMatch[1].matchAll(/"([^"]+)":\s*"([^"]+)"/g)) FURI[k] = v;
Object.assign(FURI, EXTRA);   // index.html の merge 行と同じ順番（UIのあと）
console.log('texts:', texts.length, '| extra keys:', Object.keys(EXTRA).length);
console.log('merged FURI keys:', Object.keys(FURI).length);

// rubify を再現して、ルビの外に残る漢字がないか調べる
const keys = Object.keys(FURI).sort((a, b) => b.length - a.length);
const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const re = new RegExp('(' + keys.map(esc).join('|') + ')', 'g');
function rubify(s) { return s.replace(re, (m) => '<ruby>' + m + '<rt>' + FURI[m] + '</rt></ruby>'); }
function collectStrings(t) {
  const s = [t.title, t.form, t.kind];
  for (const p of t.parts) {
    s.push(p.label, p.who);
    s.push(...p.sentences);
    if (p.graph) { s.push(p.graph.title, p.graph.unit); for (const b of p.graph.bars) s.push(b.label); }
  }
  for (const q of t.questions) {
    s.push(q.q, q.explain, q.answer, q.hint);
    if (q.choices) s.push(...q.choices);
    if (q.checks) s.push(...q.checks);
  }
  return s.filter(Boolean);
}
const CJK = /[㐀-鿿豈-﫿]/;
let gaps = 0;
for (const t of texts) {
  for (const s of collectStrings(t)) {
    const r = rubify(s);
    const stripped = r.replace(/<ruby>.*?<\/ruby>/g, '');
    const left = [...stripped].filter(ch => CJK.test(ch));
    if (left.length) { console.log('GAP', t.id, JSON.stringify(s), '->', left.join('')); gaps++; }
  }
}
console.log('gaps:', gaps);
// 証拠の位置と選択肢の整合も機械で確認
for (const t of texts) {
  for (const q of t.questions) {
    if (q.type === 'evidence2') {
      const altSets = q.evidenceAlt ? (Array.isArray(q.evidenceAlt[0]) ? q.evidenceAlt : [q.evidenceAlt]) : [];
      const sets = [q.evidence, ...altSets];
      for (const s of sets) for (const ev of s) {
        if (ev.si < 0 || ev.si >= t.parts[ev.part].sentences.length) console.log('BAD EVIDENCE INDEX', t.id, JSON.stringify(ev));
      }
      console.log(t.id, 'Q2 sets:', JSON.stringify(sets.map(s => s.map(e => t.parts[e.part].sentences[e.si]))));
    }
    if (q.type === 'choice' && !q.choices.includes(q.answer)) console.log('ANSWER NOT IN CHOICES', t.id, q.q);
  }
}
