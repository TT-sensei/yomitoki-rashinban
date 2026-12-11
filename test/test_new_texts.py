"""読み解き羅針盤：しゅるい・もくてき／ようやくえらび の全文章テスト。
- ぜんぶの文章を、正解ルートで最後まで通す（問題数は文章ごとに数える）
- 1問まちがえて「とっくん」に入ること
- 4つの画面サイズ（1366x768 / 1180x820 / 1024x768 / スマホ390）で、問題文・選択肢・本文が見切れていないこと
使い方: ~/workspace/.venv-shot/bin/python test/test_new_texts.py   （サイズを1つだけ: SZ=0 python test/test_new_texts.py）
"""
import json, os, subprocess, sys, time, signal
from pathlib import Path
BASE = Path(__file__).resolve().parent.parent
PORT = 8936
from playwright.sync_api import sync_playwright
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")
MODES = ("しゅるい・もくてき", "ようやくえらび")
ALL_SIZES = [(1366, 768), (1180, 820), (1024, 768), (390, 844)]
# 全部を通すと10分ほどかかる。SZ=0〜3 を付けると、そのサイズだけ（1つ約2分）。
SIZES = [ALL_SIZES[int(os.environ["SZ"])]] if os.environ.get("SZ") else ALL_SIZES

CLIP_JS = """() => {
  const out = [];
  const chk = (el, name, isText) => { if (!el || el.offsetParent === null) return;
    // 縦書き：文字の進む向き(縦)で切れていたら見切れ。本文は列が横にあふれても見切れ。
    if (el.scrollHeight > el.clientHeight + 2) out.push(name + ':縦で切れ ' + el.scrollHeight + '>' + el.clientHeight);
    if (isText && el.scrollWidth > el.clientWidth + 2) out.push(name + ':横にあふれ');
  };
  chk(document.getElementById('qText'), 'qText', false);
  document.querySelectorAll('#qChoices .choice').forEach((b, i) => chk(b, 'choice' + i, false));
  document.querySelectorAll('#textsGrid .vtext').forEach((b, i) => chk(b, 'vtext' + i, true));
  return out;
}"""

def main():
    server = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)], cwd=str(BASE),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.0)
    problems, errors, passed = [], [], 0
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=CHROME,
                args=["--no-proxy-server", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            for (w, h) in SIZES:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                page = ctx.new_page()
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.route("**/tt-sensei.github.io/**", lambda r: r.abort())
                page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
                page.wait_for_timeout(900)
                texts = page.evaluate("() => TEXTS.filter(t => %s.includes(t.kind)).map(t => ({id: t.id, title: t.title, n: t.questions.length, kind: t.kind}))" % json.dumps(MODES, ensure_ascii=False))
                for t in texts:
                    page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
                    page.wait_for_timeout(500)
                    page.locator(f'.modecard[data-kind="{t["kind"]}"]').evaluate("el => el.click()")
                    page.wait_for_timeout(400)
                    page.evaluate("(id) => { const i = TEXTS.findIndex(x => x.id === id); const plain = el => { const x = el.cloneNode(true); x.querySelectorAll('rt').forEach(r => r.remove()); return x.textContent; }; const c = [...document.querySelectorAll('.tcard')].find(c => plain(c.querySelector('h3')).trim() === TEXTS[i].title); c.click(); }", t["id"])
                    page.wait_for_timeout(250)
                    page.locator("#toQuiz").evaluate("el => el.click()")
                    page.wait_for_timeout(300)
                    for qi in range(t["n"]):
                        page.wait_for_timeout(200)
                        clip = page.evaluate(CLIP_JS)
                        if clip: problems.append(f"{w}x{h} {t['id']} Q{qi+1}: {clip}")
                        ans = page.evaluate("() => session.items[session.idx].q.answer")
                        # 最初の1問だけ、まず不正解を選んで「とっくん」に入るか確かめる（最初のサイズのとき）
                        if (w, h) == SIZES[0] and qi == 0:
                            page.evaluate("""(a) => { const b = [...document.querySelectorAll('.choice')].find(x => { const c = x.cloneNode(true); c.querySelectorAll('rt').forEach(r => r.remove()); return c.textContent.trim() !== a; }); b.click(); }""", ans)
                            page.wait_for_timeout(250)
                            fb = page.evaluate("() => document.getElementById('fbRes').textContent")
                            if fb != "ざんねん、まちがいです": problems.append(f"{t['id']} Q1 不正解の表示がおかしい: {fb}")
                            mk = page.evaluate("() => JSON.parse(localStorage.getItem('rashinban.mistakes.v1') || '[]').length")
                            if mk < 1: problems.append(f"{t['id']} まちがいが記録されていない")
                        else:
                            page.evaluate("""(a) => { const b = [...document.querySelectorAll('.choice')].find(x => { const c = x.cloneNode(true); c.querySelectorAll('rt').forEach(r => r.remove()); return c.textContent.trim() === a; }); b.click(); }""", ans)
                            page.wait_for_timeout(250)
                            fb = page.evaluate("() => document.getElementById('fbRes').textContent")
                            if fb != "よくできました！": problems.append(f"{w}x{h} {t['id']} Q{qi+1} 正解なのに: {fb}")
                        page.locator("#fbNext").evaluate("el => el.click()")
                    screen = page.evaluate("() => [...document.querySelectorAll('.screen')].find(s => s.classList.contains('active'))?.id")
                    if screen != "screen-result": problems.append(f"{w}x{h} {t['id']} 結果画面に行かない: {screen}")
                    else: passed += 1
                    page.evaluate("localStorage.clear()")
                ctx.close()
            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)
    print(f"通過: {passed} 本×サイズ（{len(SIZES)}サイズ）/ pageerror: {len(errors)} 件")
    for e in errors: print(" -", e)
    print("=== 問題 ===" if problems else "問題なし")
    for p in problems: print(" -", p)
    sys.exit(1 if problems else 0)

if __name__ == "__main__":
    main()
