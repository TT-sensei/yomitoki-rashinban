"""読み解き羅針盤 ②③④修正の総ざらいテスト。
- 5本すべてを正解ルートで通す（Q1/Q2/Q3）
- 公園：別解ペア(0:4,1:5)でも正解、まぜた組み合わせ(0:1,1:5)は不正解
- 残食：Q2の誤タップで正解が表示される
- バッジがア/イ、案内文に「AさんとBさん」が出ない
- 旧形式のとっくん記録({textId,qq})が番号形式に移行してとっくんに入れる
- スマホ幅390で問いが表示される
使い方: ~/workspace/.venv-shot/bin/python test_sweep.py
"""
import json, os, subprocess, sys, time, signal
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MIRROR = BASE / "test" / "mirror"
SHOTS = BASE / "test" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 8932

from playwright.sync_api import sync_playwright

CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome")

def start_server():
    p = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(PORT)],
        cwd=str(BASE), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.0)
    return p

def main():
    server = start_server()
    errors = []
    results = {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=CHROME,
                args=["--no-proxy-server", "--use-gl=angle", "--use-angle=swiftshader",
                      "--enable-unsafe-swiftshader"])
            ctx = browser.new_context(viewport={"width": 1180, "height": 820})
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append("console." + m.type + ": " + m.text)
                    if m.type == "error" else None)

            def route_handler(route):
                url = route.request.url
                rel = url.split("tt-sensei.github.io/", 1)[1].split("?")[0]
                f = MIRROR / rel
                if f.is_file():
                    route.fulfill(path=str(f))
                else:
                    route.abort()
            page.route("**/tt-sensei.github.io/**", route_handler)

            def plain_text(sel):
                return page.evaluate("""(sel) => {
                    const el = document.querySelector(sel);
                    if (!el) return '';
                    const c = el.cloneNode(true);
                    c.querySelectorAll('rt').forEach(r => r.remove());
                    return c.textContent.trim();
                }""", sel)

            def click_choice(text):
                page.evaluate("""(target) => {
                    const btns = [...document.querySelectorAll('.choice')];
                    const b = btns.find(x => {
                        const c = x.cloneNode(true);
                        c.querySelectorAll('rt').forEach(r => r.remove());
                        return c.textContent.trim() === target;
                    });
                    if (!b) throw new Error('choice not found: ' + target);
                    b.click();
                }""", text)

            def tap_sent(part, si):
                page.locator(f'.sent[data-part="{part}"][data-si="{si}"]').evaluate("el => el.click()")

            def state():
                return page.evaluate("""() => ({
                    screen: [...document.querySelectorAll('.screen')].find(s => s.classList.contains('active'))?.id,
                    h: document.documentElement.scrollHeight,
                    guide: document.getElementById('guideLine')?.textContent,
                    qtext: document.getElementById('qText')?.textContent,
                    fb: document.getElementById('feedback')?.classList.contains('show'),
                    fbRes: document.getElementById('fbRes')?.textContent,
                    badges: [...document.querySelectorAll('.partcard h3 .who')].map(e => e.textContent),
                    mistakes: JSON.parse(localStorage.getItem('rashinban.mistakes.v1') || '[]'),
                })""")

            def open_text(idx):
                page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
                page.wait_for_timeout(900)
                page.locator('.modecard[data-kind="くらべ読み"]').evaluate("el => el.click()")
                page.locator(".tcard").nth(idx).evaluate("el => el.click()")
                page.wait_for_timeout(500)
                page.locator("#toQuiz").evaluate("el => el.click()")
                page.wait_for_timeout(400)

            def answer_q2(evidence):
                for (p, si) in evidence:
                    tap_sent(p, si)
                    page.wait_for_timeout(300)

            def next_q():
                page.locator("#fbNext").evaluate("el => el.click()")
                page.wait_for_timeout(450)

            # 文章データをページから読む（正解はデータそのものから取る）
            page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
            page.wait_for_timeout(900)
            data = page.evaluate("""() => TEXTS.map(t => ({
                id: t.id, title: t.title,
                qs: t.questions.map(q => ({type: q.type, answer: q.answer, evidence: q.evidence, evidenceAlt: q.evidenceAlt || null}))
            }))""")
            assert len(data) == 22, data

            # ---- くらべ読み5本すべて正解ルート ----
            for idx, t in enumerate(data[:5]):
                open_text(idx)
                st = state()
                assert "AさんとBさん" not in (st["guide"] or ""), (t["id"], st["guide"])
                assert st["badges"] == ["ア", "イ"], (t["id"], st["badges"])
                # Q1
                click_choice(t["qs"][0]["answer"])
                page.wait_for_timeout(350)
                st = state()
                assert st["fbRes"] == "よくできました！", (t["id"], "Q1", st)
                next_q()
                # Q2（正解ペア）
                answer_q2([(e["part"], e["si"]) for e in t["qs"][1]["evidence"]])
                st = state()
                assert st["fbRes"] == "よくできました！", (t["id"], "Q2", st)
                next_q()
                # Q3
                click_choice(t["qs"][2]["answer"])
                page.wait_for_timeout(350)
                st = state()
                assert st["fbRes"] == "よくできました！", (t["id"], "Q3", st)
                next_q()
                st = state()
                assert st["screen"] == "screen-result", (t["id"], st)
                assert st["h"] <= 820, (t["id"], "result h", st["h"])
                results[t["id"] + " full"] = "OK"
                page.evaluate("localStorage.clear()")

            # ---- 公園：別解ペアでも正解 ----
            open_text(0)
            click_choice(data[0]["qs"][0]["answer"])
            page.wait_for_timeout(350)
            next_q()
            answer_q2([(e["part"], e["si"]) for e in data[0]["qs"][1]["evidenceAlt"]])
            st = state()
            assert st["fbRes"] == "よくできました！", ("koen alt", st)
            results["koen alt pair"] = "OK"
            page.evaluate("localStorage.clear()")

            # ---- 公園：まぜた組み合わせは不正解 ----
            open_text(0)
            click_choice(data[0]["qs"][0]["answer"])
            page.wait_for_timeout(350)
            next_q()
            tap_sent(0, 1)
            page.wait_for_timeout(300)
            tap_sent(1, 5)
            page.wait_for_timeout(350)
            st = state()
            assert st["fbRes"] == "ざんねん、まちがいです", ("koen mixed", st)
            results["koen mixed pair"] = "OK (wrong as expected)"
            page.evaluate("localStorage.clear()")

            # ---- 残食：Q2の誤タップで正解が表示される ----
            open_text(3)
            click_choice(data[3]["qs"][0]["answer"])
            page.wait_for_timeout(350)
            next_q()
            tap_sent(0, 0)
            page.wait_for_timeout(350)
            st = state()
            assert st["fbRes"] == "ざんねん、まちがいです", ("zanshoku wrong tap", st)
            shown = page.evaluate("""() => [...document.querySelectorAll('.sent.right')].map(e => e.dataset.part + ':' + e.dataset.si)""")
            assert shown == ["0:4", "1:2"], ("zanshoku reveal", shown)
            results["zanshoku wrong tap reveals 0:4,1:2"] = "OK"
            page.evaluate("localStorage.clear()")

            # ---- 旧形式のとっくん記録が移行する ----
            page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
            page.evaluate("""() => {
                localStorage.setItem('rashinban.mistakes.v1', JSON.stringify([
                    {textId: 'kurabe-zanshoku', qq: '説明文とDさんの意見に共通している考えは、どれでしょう。'}
                ]));
            }""")
            page.reload(wait_until="domcontentloaded")
            page.wait_for_timeout(900)
            st = state()
            assert st["mistakes"] == [{"textId": "kurabe-zanshoku", "qi": 0}], ("migration", st["mistakes"])
            page.locator("#tokkunEntry").evaluate("el => el.click()")
            page.wait_for_timeout(500)
            st = state()
            assert st["screen"] == "screen-play", ("tokkun after migration", st)
            results["tokkun migration old qq -> qi"] = "OK"
            page.evaluate("localStorage.clear()")

            # ---- スマホ幅390で問いが表示される ----
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844})
            p2 = ctx2.new_page()
            p2.on("pageerror", lambda e: errors.append("phone: " + str(e)))
            p2.route("**/tt-sensei.github.io/**", route_handler)
            p2.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
            p2.wait_for_timeout(900)
            p2.locator('.modecard[data-kind="くらべ読み"]').evaluate("el => el.click()")
            p2.locator(".tcard").first.evaluate("el => el.click()")
            p2.wait_for_timeout(500)
            p2.locator("#toQuiz").evaluate("el => el.click()")
            p2.wait_for_timeout(500)
            m = p2.evaluate("""() => {
                const q = document.getElementById('qText');
                const r = q.getBoundingClientRect();
                return {h: r.height, visible: r.height > 0, overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth};
            }""")
            assert m["visible"] and not m["overflowX"], m
            results["phone q1"] = f"OK (qText h={m['h']})"
            p2.screenshot(path=str(SHOTS / "21-phone-q1-after-fix.png"))
            ctx2.close()

            browser.close()
    finally:
        server.send_signal(signal.SIGTERM)

    print("=== pageerror/console error ===")
    print(f"{len(errors)} 件")
    for e in errors:
        print(" -", e)
    print("=== 結果 ===")
    print(json.dumps(results, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
