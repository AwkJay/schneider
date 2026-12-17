"""Shared helpers for the demo scripts: API setup, a visible cursor and smooth clicks."""
import json
import time
import urllib.request

APP = "http://localhost:8000"
CARDS = "http://localhost:8765/cards"
W, H = 1920, 1080

CURSOR_JS = """
(() => {
  const mk = () => {
    if (document.getElementById('__cur')) return;
    const d = document.createElement('div'); d.id = '__cur';
    d.style.cssText = 'position:fixed;z-index:2147483647;width:26px;height:26px;border-radius:50%;border:3px solid #E0A030;background:rgba(224,160,48,.25);pointer-events:none;left:-50px;top:-50px;transform:translate(-50%,-50%)';
    document.documentElement.appendChild(d);
    window.addEventListener('mousemove', e => { d.style.left = e.clientX + 'px'; d.style.top = e.clientY + 'px'; }, true);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mk); else mk();
})();
"""


def api(method, path, body=None):
    req = urllib.request.Request(APP + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def setup(params=None, advance=0):
    """Restart the simulation with params and optionally step forward, before the browser opens."""
    api("POST", "/api/sim/fault", {"active": False})
    s = api("POST", "/api/sim/start", params or {})
    if advance:
        s = api("POST", f"/api/sim/step?n={advance}")
    return s


def step_now():
    return api("GET", "/api/sim/state")["step"]


def new_page(browser, video_dir=None, cursor=True):
    kw = dict(viewport={"width": W, "height": H}, device_scale_factor=1)
    if video_dir:
        kw["record_video_dir"] = str(video_dir)
        kw["record_video_size"] = {"width": W, "height": H}
    ctx = browser.new_context(**kw)
    if cursor:
        ctx.add_init_script(CURSOR_JS)
    page = ctx.new_page()
    page.errors = []
    page.on("console", lambda m: page.errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.t0 = time.time()
    return ctx, page


def hover_click(page, locator, steps=30):
    box = locator.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=steps)
    page.wait_for_timeout(250)
    locator.click()
    page.wait_for_timeout(300)


def tab(page, name):
    hover_click(page, page.locator("nav.tabs button", has_text=name))


def pick(page, label_text, value=None, label=None):
    """Select an option in the labelled <select>, moving the mouse there first."""
    sel = page.locator(f'label.f:has-text("{label_text}") select')
    box = sel.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=25)
    page.wait_for_timeout(300)
    if label is not None:
        sel.select_option(label=label)
    else:
        sel.select_option(value=str(value))
    page.wait_for_timeout(400)


def button(page, text):
    hover_click(page, page.locator("button.btn", has_text=text).first)


def wait_step(page, target, timeout=120):
    t = time.time()
    while time.time() - t < timeout:
        if step_now() >= target:
            return
        page.wait_for_timeout(100)
    raise RuntimeError("timeout waiting for step %s" % target)


def day_step(day, hh, mm=0):
    return (day - 1) * 96 + hh * 4 + mm // 15
