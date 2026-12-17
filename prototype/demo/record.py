"""Record the demo segments with Playwright. Usage: record.py OUTDIR [segment ...]
Needs the app on :8000. Cards are served on :8765 from this folder (started here)."""
import functools, http.server, json, shutil, sys, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright
import common as c
from common import button, day_step, new_page, pick, setup, tab, wait_step

HERE = Path(__file__).parent
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
META = {}
ERRORS = {}


def serve_cards():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(HERE))
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), h)
    h.log_message = lambda *a, **k: None
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def finish(name, ctx, page):
    ctx.close()
    src = Path(page.video.path())
    shutil.move(src, OUT / f"{name}.webm")
    META[name] = {"lead": round(page.ready - page.t0, 2)}
    ERRORS[name] = page.errors
    (OUT / "meta.json").write_text(json.dumps(META, indent=1))
    (OUT / "errors.json").write_text(json.dumps(ERRORS, indent=1))
    print(name, META[name], page.errors, flush=True)


def card(br, name, url, hold):
    ctx, page = new_page(br, OUT / "tmp", cursor=False)
    page.goto(url); page.wait_for_timeout(300); page.ready = time.time()
    page.wait_for_timeout(int(hold * 1000))
    finish(name, ctx, page)


def app_page(br, params=None, advance=0):
    setup(params, advance)
    ctx, page = new_page(br, OUT / "tmp")
    page.goto(c.APP); page.wait_for_selector(".top"); page.wait_for_timeout(1200)
    page.ready = time.time()
    return ctx, page


def s01(br): card(br, "s01_title", c.CARDS + "/title.html", 10)
def s02(br): card(br, "s02_problem", c.CARDS + "/problem.html", 22)


def s03(br):  # typical evening, battery covers the gap
    ctx, page = app_page(br, {})
    page.wait_for_timeout(2000)
    tab(page, "Co-op operator")
    pick(page, "Speed", 12)
    button(page, "Play")
    wait_step(page, day_step(2, 15)); button(page, "Pause")
    pick(page, "Speed", 1)
    tab(page, "DISCOM view")
    button(page, "Play")
    wait_step(page, day_step(2, 23, 15)); button(page, "Pause")
    page.wait_for_timeout(3500)
    tab(page, "Co-op operator")
    page.wait_for_timeout(6000)
    finish("s03_typical", ctx, page)


def s04(br):  # shortage evening: profit vs fair
    ctx, page = app_page(br, {})
    page.wait_for_timeout(1500)
    tab(page, "Co-op operator")
    pick(page, "Scenario preset", label="Shortage evening (20 kW)")
    pick(page, "Policy", label="Profit-first")
    button(page, "Apply and restart week")
    page.wait_for_timeout(600)
    pick(page, "Speed", 24)
    button(page, "Play")
    wait_step(page, 672)
    page.wait_for_timeout(6000)
    pick(page, "Policy", label="Fair rule")
    button(page, "Apply and restart week")
    page.wait_for_timeout(600)
    button(page, "Play")
    wait_step(page, 672)
    page.wait_for_timeout(5000)
    tab(page, "Compare")
    page.wait_for_selector("table")
    page.wait_for_timeout(8000)
    page.mouse.wheel(0, 700); page.wait_for_timeout(7000)
    finish("s04_shortage", ctx, page)


def s05(br):  # household app
    ctx, page = app_page(br, {"policy": "fair", "evening_cap_kw": 20.0}, advance=408)
    tab(page, "Household app")
    page.wait_for_timeout(6000)
    page.mouse.move(960, 700, steps=15); page.mouse.wheel(0, 600); page.wait_for_timeout(4500)
    page.mouse.wheel(0, -900); page.wait_for_timeout(800)
    hover_click(page, page.locator(".langsw button", has_text="English"))
    page.wait_for_timeout(5500)
    page.mouse.wheel(0, 600); page.wait_for_timeout(4500)
    finish("s05_household", ctx, page)


def s06(br):  # fail-safe
    ctx, page = app_page(br, {}, advance=day_step(2, 17))
    tab(page, "Co-op operator")
    pick(page, "Speed", 1)
    button(page, "Play")
    wait_step(page, day_step(2, 18, 30))
    button(page, "Fail-safe test")
    wait_step(page, day_step(2, 22, 30))
    button(page, "Pause")
    page.wait_for_timeout(5000)
    button(page, "Clear controller fault")
    page.wait_for_timeout(2500)
    finish("s06_failsafe", ctx, page)


def s07(br):  # stress test and cap sweep
    ctx, page = app_page(br, {})
    tab(page, "Co-op operator")
    pick(page, "Scenario preset", label="Stress test (14 kW)")
    button(page, "Apply and restart week")
    page.wait_for_timeout(800)
    tab(page, "Compare")
    page.wait_for_selector("table")
    page.wait_for_timeout(11000)
    page.mouse.wheel(0, 700); page.wait_for_timeout(11000)
    finish("s07_stress", ctx, page)


def s08(br): card(br, "s08_arch", c.CARDS + "/arch.html", 16)
def s09(br): card(br, "s09_tests", c.CARDS + "/terminal.html?dur=17", 21)
def s10(br): card(br, "s10_closing", c.CARDS + "/closing.html", 20)


ALL = [s01, s02, s03, s04, s05, s06, s07, s08, s09, s10]

if __name__ == "__main__":
    want = sys.argv[2:]
    if (OUT / "meta.json").exists():
        META.update(json.loads((OUT / "meta.json").read_text()))
        ERRORS.update(json.loads((OUT / "errors.json").read_text()))
    serve_cards()
    with sync_playwright() as p:
        br = p.chromium.launch(args=["--force-device-scale-factor=1"])
        for fn in ALL:
            if not want or fn.__name__ in want:
                fn(br)
        br.close()
