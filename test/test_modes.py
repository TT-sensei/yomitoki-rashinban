"""読み解き羅針盤 残り2モードのテスト。
- ホーム：モードの大きなカード3つ＋今日の一文、文章は48本
- しゅるい・もくてき：1文表示（single列）、Q1〜Q3正解ルート
- ようやくえらび：段落見出し（第1段落・第2段落）、Q1〜Q3正解ルート
- スマホ幅390で問いが表示される
使い方: ~/workspace/.venv-shot/bin/python test_modes.py
"""
import json, os, subprocess, sys, time, signal
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MIRROR = BASE / "test" / "mirror"
SHOTS = BASE / "test" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 8934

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

            def state():
                return page.evaluate("""() => ({
                    screen: [...document.querySelectorAll('.screen')].find(s => s.classList.contains('active'))?.id,
                    h: document.documentElement.scrollHeight,
                    guide: document.getElementById('guideLine')?.textContent,
                    fb: document.getElementById('feedback')?.classList.contains('show'),
                    fbRes: document.getElementById('fbRes')?.textContent,
                    score: document.getElementById('resultScore')?.textContent,
                    msg: document.getElementById('resultMsg')?.textContent,
                })""")

            def open_text(kind, idx):
                page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
                page.wait_for_timeout(900)
                page.locator(f'.modecard[data-kind="{kind}"]').evaluate("el => el.click()")
                page.wait_for_timeout(400)
                page.locator(".tcard").nth(idx).evaluate("el => el.click()")
                page.wait_for_timeout(500)

            def next_q():
                page.locator("#fbNext").evaluate("el => el.click()")
                page.wait_for_timeout(450)

            # ---- ホーム：モードの大きなカード3つ＋今日の一文・48本 ----
            page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
            page.wait_for_timeout(900)
            home = page.evaluate("""() => ({
                modes: [...document.querySelectorAll('.modecard h2')].map(e => e.textContent),
                today: !!document.querySelector('.todaycard'),
                todayTitle: document.querySelector('.todaycard h3')?.textContent,
                n: TEXTS.length,
                counts: [...document.querySelectorAll('.modecard .meta')].map(e => e.textContent),
            })""")
            assert home["modes"] == ["くらべ読み", "しゅるい・もくてき", "ようやくえらび"], home
            assert home["today"] and home["todayTitle"], home
            assert home["n"] == 48, home
            assert "20本" in home["counts"][0] and "14本" in home["counts"][1] and "14本" in home["counts"][2], home
            results["home 3 mode cards + today, 48 texts"] = "OK"
            page.screenshot(path=str(SHOTS / "25-home-3modes.png"))

            data = page.evaluate("""() => TEXTS.map(t => ({
                id: t.id, kind: t.kind,
                qs: t.questions.map(q => ({type: q.type, answer: q.answer}))
            }))""")
            assert [d["id"] for d in data] == ["kurabe-koen", "kurabe-graph", "kurabe-shinbun", "kurabe-zanshoku", "kurabe-monogatari", "shurui-annai", "yoyaku-mitsubachi", "shurui-shinbun", "shurui-setsumei", "shurui-iken", "shurui-monogatari", "shurui-tegami", "shurui-kokoku", "shurui-hokoku", "shurui-kansobun", "shurui-monogatari2", "shurui-monogatari3", "shurui-nikki", "shurui-shokai", "shurui-tejun", "yoyaku-dangomushi", "yoyaku-kaaten", "yoyaku-tenji", "yoyaku-mori", "yoyaku-pet", "yoyaku-shokuhin", "yoyaku-universal", "yoyaku-gurando", "yoyaku-hotaru", "yoyaku-jishin", "yoyaku-sekigae", "yoyaku-tokei", "yoyaku-yuki", "g6-asadoku", "g6-shoutengai", "g6-shukudai", "g6-hougen", "g6-gomi", "g6-kaerimichi", "g6-matsuri", "g6-denshi", "g6-joho", "g6-ai", "g6-medaka", "g6-pool", "g6-kotowaza", "g6-anketo", "g6-piano"], data

            # ---- しゅるい・もくてき：1文表示でQ1〜Q6 ----
            open_text("しゅるい・もくてき", 0)
            st = state()
            assert "みどり図書館のことを読んでみよう" in (st["guide"] or ""), st
            page.locator("#toQuiz").evaluate("el => el.click()")
            page.wait_for_timeout(400)
            st = state()
            single = page.evaluate("() => document.getElementById('textsGrid').className")
            assert single == "textsgrid single", single
            assert page.locator(".partcard").count() == 1
            page.screenshot(path=str(SHOTS / "26-shurui-q1.png"))
            for qi in range(6):
                click_choice(data[5]["qs"][qi]["answer"])
                page.wait_for_timeout(350)
                st = state()
                assert st["fbRes"] == "よくできました！", ("shurui", qi, st)
                next_q()
            st = state()
            assert st["screen"] == "screen-result", ("shurui result", st)
            assert st["h"] <= 820, ("shurui result h", st["h"])
            results["shurui-annai full"] = "OK"
            page.evaluate("localStorage.clear()")

            # ---- ようやくえらび：段落見出しでQ1〜Q3 ----
            open_text("ようやくえらび", 0)
            page.locator("#toQuiz").evaluate("el => el.click()")
            page.wait_for_timeout(400)
            labels = page.evaluate("() => [...document.querySelectorAll('.paralabel')].map(e => { const c = e.cloneNode(true); c.querySelectorAll('rt').forEach(r => r.remove()); return c.textContent.trim(); })")
            assert labels == ["第1段落", "第2段落"], labels
            page.screenshot(path=str(SHOTS / "27-yoyaku-q1.png"))
            for qi in range(3):
                click_choice(data[6]["qs"][qi]["answer"])
                page.wait_for_timeout(350)
                st = state()
                assert st["fbRes"] == "よくできました！", ("yoyaku", qi, st)
                next_q()
            st = state()
            assert st["screen"] == "screen-result", ("yoyaku result", st)
            assert st["h"] <= 820, ("yoyaku result h", st["h"])
            results["yoyaku-mitsubachi full"] = "OK"
            page.evaluate("localStorage.clear()")

            # ---- スマホ幅390で問いが表示される ----
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844})
            p2 = ctx2.new_page()
            p2.on("pageerror", lambda e: errors.append("phone: " + str(e)))
            p2.route("**/tt-sensei.github.io/**", route_handler)
            p2.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
            p2.wait_for_timeout(900)
            p2.locator('.modecard[data-kind="しゅるい・もくてき"]').evaluate("el => el.click()")
            p2.wait_for_timeout(400)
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
            results["phone shurui q1"] = f"OK (qText h={m['h']})"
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
