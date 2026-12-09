// 縦中横（tcy）の単体チェック：実際の FURI（22本の文章＋画面の言葉）で R() を動かし、
// 数字・英字の扱いが正しいことを確かめる。
// 使い方: cd ~/workspace/yomitoki-rashinban && node test/check_tcy.js
const fs = require('fs');
const path = require('path');

const TEXTS = [];
const FURI = {};
const EXTRA = {};
const html0 = fs.readFileSync('index.html', 'utf8');
const order = [...html0.matchAll(/<script src="(texts\/[^"]+\.js)"><\/script>/g)].map(m => m[1]);
const win = {};
for (const f of order) {
  const src = fs.readFileSync(f, 'utf8');
  new Function('TEXTS', 'FURI', 'window', src)(TEXTS, FURI, win);
  Object.assign(EXTRA, win.FURI_EXTRA || {}, win.FURI_EXTRA2 || {});
}
if (win.RASHINBAN_TEXTS) TEXTS.push(...win.RASHINBAN_TEXTS);
// index.html の画面の言葉の FURI（Object.assign(FURI, {...}) のブロック）と R() を抜き出す
const html = fs.readFileSync('index.html', 'utf8');
const uiBlock = html.match(/Object\.assign\(FURI, \{[\s\S]*?\n\}\);/)[0];
new Function('FURI', uiBlock)(FURI);
Object.assign(FURI, EXTRA);   // index.html の merge 行と同じ順番（UIのあと）
const rDef = html.match(/const RUBY_TCY_RE[\s\S]*?\n\}/)[0];
eval(rDef);

let fail = 0;
function check(name, input, mustContain, mustNotContain) {
  const out = R(input);
  const ok = mustContain.every(s => out.includes(s)) && (mustNotContain || []).every(s => !out.includes(s));
  console.log((ok ? 'OK  ' : 'FAIL') + ' ' + name + '  =>  ' + out);
  if (!ok) fail++;
}

// 3桁の数字は割れずに upright-num 1つになる（レビュー指摘のバグの再発防止）
check('100キログラム', '100キログラム', ['<span class="upright-num">100</span>'], ['<span class="tcy">10</span>', '<span class="tcy">0</span>']);
// 2桁の数字は tcy 1つになる（辞書の言葉に入っていない場合）
check('30（単独）', '30', ['<span class="tcy">30</span>'], []);
// ふりがなの言葉（30分・12人・2人・1日）が tcy より優先される
check('30分は辞書優先', '30分未満', ['<ruby>30分<rt>さんじゅっぷん</rt></ruby>'], ['<span class="tcy">30</span>']);
check('12人は辞書優先', '12人', ['<ruby>12人<rt>じゅうににん</rt></ruby>'], ['<span class="tcy">12</span>']);
check('2人は辞書優先', '2人', ['<ruby>2人<rt>ふたり</rt></ruby>'], ['<span class="tcy">2</span>']);
check('1日は辞書優先', '1日に', ['<ruby>1日<rt>いちにち</rt></ruby>'], ['<span class="tcy">1</span>']);
// 辞書にない数字＋漢字は数字だけ tcy、漢字はルビ
check('5万冊', '5万冊から7万冊', ['<span class="tcy">5</span>', '<ruby>万<rt>まん</rt></ruby>', '<ruby>冊<rt>さつ</rt></ruby>', '<span class="tcy">7</span>']);
check('20キログラム', '20キログラム', ['<span class="tcy">20</span>']);
check('3番目', '3番目', ['<span class="tcy">3</span>', '<ruby>番目<rt>ばんめ</rt></ruby>']);
check('1時間', '1時間以上', ['<span class="tcy">1</span>', '<ruby>時間<rt>じかん</rt></ruby>']);
// 英字1文字も縦中横（選択肢の「Aさん」「Bさん」）
check('Aさん', 'Aさんの意見・考え', ['<span class="tcy">A</span>']);
// 漢字だけの文は変わらない
check('漢字のみ', 'あきらめないで', ['あきらめないで'], ['<span class="tcy">']);

console.log(fail === 0 ? 'ALL OK' : fail + ' FAILURES');
process.exit(fail === 0 ? 0 : 1);
