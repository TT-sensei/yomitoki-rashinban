"""読み解き羅針盤 新規くらべ読み15本（g6-01〜15）の運転テスト。
- ホーム：文章は22本（くらべ読み20本＋他モード2本）
- g6-01：Q1→Q4を正解ルートで通して結果画面まで
- g6-06：Q2の根拠さがしで「別解ペア（ア内2文）」を先にタップして正解になること
  （evidenceAltが入れ子配列でも evidenceSets が正しく扱えることの確認）
- g6-11：Q2の根拠2文が両方ア（part 0）の正解ルート、Q3〜Q5も正解
- g6-11：Q2の誤タップで正解の2文（0:0, 0:1）が表示されること
使い方: ~/workspace/.venv-shot/bin/python test_g6.py
"""
import json, os, subprocess, sys, time, signal
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MIRROR = BASE / "test" / "mirror"
SHOTS = BASE / "test" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 8935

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

            def tap_sent(part, si):
                page.locator(f'.sent[data-part="{part}"][data-si="{si}"]').evaluate("el => el.click()")

            def plain_text(sel):
                return page.evaluate("""(sel) => {
                    const el = document.querySelector(sel);
                    if (!el) return '';
                    const c = el.cloneNode(true);
                    c.querySelectorAll('rt').forEach(r => r.remove());
                    return c.textContent.trim();
                }""", sel)

            def state():
                return page.evaluate("""() => ({
                    screen: [...document.querySelectorAll('.screen')].find(s => s.classList.contains('active'))?.id,
                    h: document.documentElement.scrollHeight,
                    guide: document.getElementById('guideLine')?.textContent,
                    qtext: document.getElementById('qText')?.textContent,
                    fb: document.getElementById('feedback')?.classList.contains('show'),
                    fbRes: document.getElementById('fbRes')?.textContent,
                })""")

            def open_text(idx):
                page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
                page.wait_for_timeout(900)
                page.locator(".tcard").nth(idx).evaluate("el => el.click()")
                page.wait_for_timeout(500)
                page.locator("#toQuiz").evaluate("el => el.click()")
                page.wait_for_timeout(400)

            def next_q():
                page.locator("#fbNext").evaluate("el => el.click()")
                page.wait_for_timeout(450)

            def answer_all(t, evidence_override=None):
                """全問正解ルートで進む。evidence_override は {qi: [(part, si), ...]}"""
                for qi, q in enumerate(t["qs"]):
                    if q["type"] == "choice":
                        click_choice(q["answer"])
                        page.wait_for_timeout(350)
                    elif q["type"] == "evidence2":
                        ev = (evidence_override or {}).get(qi)
                        if ev is None:
                            ev = [(e["part"], e["si"]) for e in q["evidence"]]
                        for (p, si) in ev:
                            tap_sent(p, si)
                            page.wait_for_timeout(300)
                    else:
                        raise AssertionError(f"unknown type {q['type']}")
                    st = state()
                    assert st["fbRes"] == "よくできました！", (t["id"], qi, st)
                    next_q()
                st = state()
                assert st["screen"] == "screen-result", (t["id"], st)
                assert st["h"] <= 820, (t["id"], "result h", st["h"])
                return st

            # ---- ホーム：22本 ----
            page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="domcontentloaded")
            page.wait_for_timeout(900)
            home = page.evaluate("""() => ({
                cards: document.querySelectorAll('.tcard').length,
                kurabe: [...document.querySelectorAll('.modesec')].map(s => ({
                    h2: s.querySelector('h2')?.textContent,
                    n: s.querySelectorAll('.tcard').length,
                })),
            })""")
            assert home["cards"] == 22, home
            assert home["kurabe"][0] == {"h2": "くらべ読み", "n": 20}, home
            results["home 22 texts (kurabe 20)"] = "OK"
            page.screenshot(path=str(SHOTS / "30-home-22texts.png"))

            data = page.evaluate("""() => TEXTS.map(t => ({
                id: t.id, title: t.title,
                qs: t.questions.map(q => ({type: q.type, answer: q.answer, evidence: q.evidence, evidenceAlt: q.evidenceAlt || null}))
            }))""")
            assert len(data) == 22, len(data)
            assert [d["id"] for d in data[7:22]] == [f"g6-{n}" for n in
                ["asadoku", "shoutengai", "shukudai", "hougen", "gomi", "kaerimichi", "matsuri",
                 "denshi", "joho", "ai", "medaka", "pool", "kotowaza", "anketo", "piano"]], data
            by_id = {d["id"]: d for d in data}

            # ---- g6-01：Q1スクショ→全問正解→結果 ----
            open_text(5)
            page.screenshot(path=str(SHOTS / "31-g6-01-q1.png"))
            st = state()
            assert st["h"] <= 820, ("g6-01 q1 h", st["h"])
            answer_all(by_id["g6-asadoku"])
            page.screenshot(path=str(SHOTS / "32-g6-01-result.png"))
            results["g6-01 asadoku full (4Q)"] = "OK"
            page.evaluate("localStorage.clear()")

            # ---- g6-06：Q2は別解ペア(0:3, 0:1)を先にタップして正解 ----
            open_text(10)
            click_choice(by_id["g6-kaerimichi"]["qs"][0]["answer"])
            page.wait_for_timeout(350)
            st = state()
            assert st["fbRes"] == "よくできました！", ("g6-06 Q1", st)
            next_q()
            page.screenshot(path=str(SHOTS / "33-g6-06-q2.png"))
            st = state()
            assert st["h"] <= 820, ("g6-06 q2 h", st["h"])
            assert "物語（ア）から2つ" in plain_text("#qText"), plain_text("#qText")
            tap_sent(0, 3)
            page.wait_for_timeout(300)
            tap_sent(0, 1)
            page.wait_for_timeout(350)
            st = state()
            assert st["fbRes"] == "よくできました！", ("g6-06 Q2 alt pair", st)
            next_q()
            for qi in (2, 3):
                click_choice(by_id["g6-kaerimichi"]["qs"][qi]["answer"])
                page.wait_for_timeout(350)
                st = state()
                assert st["fbRes"] == "よくできました！", ("g6-06", qi, st)
                next_q()
            st = state()
            assert st["screen"] == "screen-result", ("g6-06 result", st)
            assert st["h"] <= 820, ("g6-06 result h", st["h"])
            results["g6-06 kaerimichi alt pair first"] = "OK"
            page.evaluate("localStorage.clear()")

            # ---- g6-11：根拠2文ともア（part 0）の正解ルート ----
            open_text(15)
            answer_all(by_id["g6-medaka"])
            results["g6-11 medaka full (5Q, same-part evidence)"] = "OK"
            page.evaluate("localStorage.clear()")

            # ---- g6-11：Q2の誤タップで正解の2文が表示される ----
            open_text(15)
            click_choice(by_id["g6-medaka"]["qs"][0]["answer"])
            page.wait_for_timeout(350)
            next_q()
            tap_sent(0, 2)
            page.wait_for_timeout(350)
            st = state()
            assert st["fbRes"] == "ざんねん、まちがいです", ("g6-11 wrong tap", st)
            shown = page.evaluate("""() => [...document.querySelectorAll('.sent.right')].map(e => e.dataset.part + ':' + e.dataset.si)""")
            assert shown == ["0:0", "0:1"], ("g6-11 reveal", shown)
            results["g6-11 wrong tap reveals 0:0,0:1"] = "OK"
            page.evaluate("localStorage.clear()")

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
