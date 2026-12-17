#!/usr/bin/env python3
"""
Build sih-deck.html from deck-src.html.

Everything the deck needs — the Carlito font files, the SIH mark, the
technology logos, the app screenshot — is inlined as a data URI, so the
finished file is a single self-contained HTML document that renders and
prints identically on any machine with no network and no asset folder.
That is deliberate: a deck whose whole argument is "this works offline"
should not itself need a CDN to display.

    python3 build-deck.py            # writes sih-deck.html
    python3 build-deck.py --pdf      # ...and prints it via headless Chrome

Tokens understood in deck-src.html
    /*FONTS*/          -> the four @font-face blocks
    LOGO:<name>        -> a data URI (for src="" / href="")
    SVG:<name>         -> an inline <svg>, filled with the brand colour
    DIAGRAM3           -> the Technical Approach diagram
    SCREENSHOT4        -> the running-app screenshot, or nothing if absent
"""

import base64
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE / "assets"
SRC = HERE / "deck-src.html"
OUT = HERE / "sih-deck.html"
PDF = HERE / "ANTARANG_SIH2026_PS26117.pdf"

# Official brand colours, from each project's own guidelines. Using the real
# colours rather than a flat tint is the point of using real logos at all.
BRAND = {
    "python": "#3776AB",
    "docker": "#1D91E0",
    "fastapi": "#009688",
    "nextdotjs": "#000000",
    "ollama": "#000000",
    "langchain": "#1C3C3C",
    "huggingface": "#E0A800",
    "qwen": "#615CED",
    "microsoftword": "#2B579A",
    "microsoftexcel": "#217346",
    "nvidia": "#76B900",
    "linux": "#000000",
}


def font_faces() -> str:
    """Four @font-face rules with the woff2 payload inlined."""
    out = []
    for weight, style in ((400, "normal"), (700, "normal"),
                          (400, "italic"), (700, "italic")):
        path = ASSETS / "fonts" / f"carlito-latin-{weight}-{style}.woff2"
        if not path.exists():
            print(f"  ! missing {path.name} — falling back to Calibri", file=sys.stderr)
            continue
        b64 = base64.b64encode(path.read_bytes()).decode()
        out.append(
            "@font-face{font-family:Carlito;"
            f"font-weight:{weight};font-style:{style};font-display:block;"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
        )
    return "\n".join(out)


def _logo_source(name: str) -> str:
    """Raw SVG text for a logo, with the brand colour applied to its paths."""
    path = ASSETS / "logos" / f"{name}.svg"
    svg = path.read_text()
    colour = BRAND.get(name)
    if colour:
        # simple-icons ship monochrome paths with no fill, so they inherit
        # black. Set it explicitly rather than relying on currentColor, which
        # does not survive being embedded as an <img> data URI.
        svg = svg.replace("<path ", f'<path fill="{colour}" ')
    return svg


def logo_datauri(name: str) -> str:
    if name == "sih":
        raw = (ASSETS / "sih-mark.png").read_bytes()
        return "data:image/png;base64," + base64.b64encode(raw).decode()
    if name == "plant":
        raw = (ASSETS / "plant.png").read_bytes()
        return "data:image/png;base64," + base64.b64encode(raw).decode()
    if name == "app":
        raw = (ASSETS / "app-shot.png").read_bytes()
        return "data:image/png;base64," + base64.b64encode(raw).decode()
    b64 = base64.b64encode(_logo_source(name).encode()).decode()
    return "data:image/svg+xml;base64," + b64


def icon_datauri(name: str, colour: str, width: float = 2.0) -> str:
    """A Lucide outline icon as a data URI, stroked in the colour we ask for.

    The deck's own logos are brand marks; these are generic pictograms, and
    they exist for one reason: a reader scanning the diagram should be able to
    tell the vision model from the code model without reading either label.
    Same reason the tool cards carry them.
    """
    svg = (ASSETS / "icons" / f"{name}.svg").read_text()
    svg = svg.replace('stroke="currentColor"', f'stroke="{colour}"')
    svg = svg.replace('stroke-width="2"', f'stroke-width="{width}"')
    b64 = base64.b64encode(svg.encode()).decode()
    return "data:image/svg+xml;base64," + b64


def _png_size(raw: bytes) -> tuple:
    """Width and height straight out of the PNG IHDR, so the build stays
    dependency-free — the icons are pre-cut, nothing here has to decode them."""
    return (int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big"))


def ric(name: str, cx: float, y: float, h: float) -> str:
    """One of the illustrated diagram icons, centred on cx and h units tall.

    These are cut from a single generated reference sheet rather than pulled
    from an icon set, and that is the point: one hand, one lighting, one line
    weight. A page of mixed-provenance icons always looks assembled.
    """
    raw = (ASSETS / "icons" / "ref" / f"{name}.png").read_bytes()
    iw, ih = _png_size(raw)
    w = h * iw / ih
    uri = "data:image/png;base64," + base64.b64encode(raw).decode()
    return f'<image href="{uri}" x="{cx - w / 2:.1f}" y="{y}" width="{w:.1f}" height="{h}"/>'


def logo_inline(name: str) -> str:
    """An <svg> element, sized by the surrounding CSS."""
    svg = _logo_source(name)
    # drop the <title>, which would otherwise show as a browser tooltip
    return re.sub(r"<title>.*?</title>", "", svg)


# --------------------------------------------------------------------------
# The Technical Approach diagram.
#
# Drawn by hand rather than generated, because the one thing it has to do is
# make the boundary read instantly: everything sits inside the plant, one
# arrow tries to leave, and it is struck out. A generic flowchart tool draws
# the boxes but not that.
# --------------------------------------------------------------------------
def diagram3() -> str:
    """
    The Technical Approach diagram.

    Five numbered bands, drawn by hand. A flowchart tool will place the boxes
    but it will not make the one thing that matters read instantly: everything
    lives inside the plant boundary, one arrow tries to leave, and it is struck
    out. The boundary is the argument, so it is drawn first and heaviest.

    The illustrated icons are cut from a single reference sheet rather than
    assembled from an icon set, so the whole page is drawn by one hand.
    """
    N, G, R, O = "#1F3864", "#1D7A44", "#C0261B", "#D9761F"
    return f'''
<svg viewBox="0 0 1200 458" width="100%" style="display:block;"
     font-family="Carlito, Calibri, sans-serif">
  <defs>
    <marker id="a" viewBox="0 0 10 10" refX="9" refY="5"
            markerWidth="5" markerHeight="5" orient="auto">
      <path d="M0 0 L10 5 L0 10 z" fill="#334155"/>
    </marker>
    <filter id="sh" x="-6%" y="-12%" width="112%" height="130%">
      <feDropShadow dx="0" dy="1.5" stdDeviation="2.5" flood-color="#0F1E33" flood-opacity=".13"/>
    </filter>
  </defs>

  <!-- the plant boundary -->
  <rect x="3" y="26" width="944" height="426" rx="20"
        fill="#FCFDFC" stroke="{G}" stroke-width="3" stroke-dasharray="12 7"/>
  <rect x="28" y="9" width="590" height="34" rx="17" fill="{G}" filter="url(#sh)"/>
  <text x="50" y="32" font-size="18.5" font-weight="700" fill="#fff" letter-spacing=".3">
    ON-PREMISE &#183; INSIDE THE PLANT&#8217;S OWN SERVER &#183; NO INTERNET
  </text>

  <!-- ============ 1 · inputs ============ -->
  <rect x="24" y="54" width="900" height="78" rx="12" fill="#E9F1FB" stroke="#B9CEEA" stroke-width="1.5"/>
  <text x="42" y="80" font-size="16.5" font-weight="700" fill="{N}">1. INPUTS</text>
  <text x="42" y="98" font-size="11.5" fill="#55606E">Documents and data</text>
  <text x="42" y="112" font-size="11.5" fill="#55606E">from the plant.</text>
  <g stroke="#C6D8EE"><path d="M368 64 L368 124"/><path d="M506 64 L506 124"/><path d="M644 64 L644 124"/></g>
  <rect x="784" y="57" width="134" height="70" rx="10" fill="#FDF6E8" stroke="{O}" stroke-width="1.4" stroke-dasharray="5 4"/>
  <rect x="799" y="44" width="104" height="15" rx="7.5" fill="{O}"/>
  <text x="851" y="55" text-anchor="middle" font-size="8.6" font-weight="700" fill="#fff" letter-spacing=".6">CAN CONNECT &#183; MCP</text>
  <g text-anchor="middle">
    {ric('in-reports', 299, 60, 33)}
    <text x="299" y="110" font-size="11.5" font-weight="700" fill="#1A1E24">Inspection reports</text>
    <text x="299" y="123" font-size="9.5" fill="#55606E">PDFs and image scans</text>
    {ric('in-drawings', 437, 60, 33)}
    <text x="437" y="110" font-size="11.5" font-weight="700" fill="#1A1E24">Engineering drawings</text>
    <text x="437" y="123" font-size="9.5" fill="#55606E">layouts and schematics</text>
    {ric('in-binders', 575, 60, 33)}
    <text x="575" y="110" font-size="11.5" font-weight="700" fill="#1A1E24">Procedures and manuals</text>
    <text x="575" y="123" font-size="9.5" fill="#55606E">standards, past reports</text>
    {ric('in-photos', 713, 60, 33)}
    <text x="713" y="110" font-size="11.5" font-weight="700" fill="#1A1E24">Plant photographs</text>
    <text x="713" y="123" font-size="9.5" fill="#55606E">equipment and site photos</text>
    {ric('rt-router', 851, 60, 33)}
    <text x="851" y="110" font-size="11.5" font-weight="700" fill="#A85B12">Live plant systems</text>
    <text x="851" y="123" font-size="9.5" fill="#55606E">sensors, live data, apps</text>
  </g>

  <!-- ============ 2 · task router ============ -->
  <rect x="24" y="137" width="900" height="92" rx="12" fill="#FDF6E8" stroke="#EBC98A" stroke-width="1.5"/>
  <text x="42" y="163" font-size="16.5" font-weight="700" fill="{N}">2. TASK ROUTER</text>
  <text x="42" y="181" font-size="11.5" fill="#55606E">Reads the job and picks</text>
  <text x="42" y="195" font-size="11.5" fill="#55606E">the local model that fits it.</text>
  <g text-anchor="middle">
    <rect x="240" y="144" width="216" height="78" rx="12" fill="#EDF7F1" stroke="#B9DCC8" stroke-width="1.5"/>
    {ric('rt-brain', 348, 149, 28)}
    <text x="348" y="193" font-size="13" font-weight="700" fill="#1A1E24">Reasoning model</text>
    <text x="348" y="206" font-size="11" fill="#55606E">analysis, planning,</text>
    <text x="348" y="217" font-size="11" fill="#55606E">writing the answer</text>

    <rect x="466" y="144" width="216" height="78" rx="12" fill="#F4EDFB" stroke="#D3BDE9" stroke-width="1.5"/>
    {ric('rt-eye', 574, 149, 28)}
    <text x="574" y="193" font-size="13" font-weight="700" fill="#1A1E24">Vision model</text>
    <text x="574" y="206" font-size="11" fill="#55606E">reads scans, drawings</text>
    <text x="574" y="217" font-size="11" fill="#55606E">and site photographs</text>

    <rect x="692" y="144" width="216" height="78" rx="12" fill="#EBF2FC" stroke="#B9CEEA" stroke-width="1.5"/>
    {ric('rt-code', 800, 149, 28)}
    <text x="800" y="193" font-size="13" font-weight="700" fill="#1A1E24">Code model</text>
    <text x="800" y="206" font-size="11" fill="#55606E">writes and runs code</text>
    <text x="800" y="217" font-size="11" fill="#55606E">to build the output</text>
  </g>

  <!-- ============ 3 · agent loop ============ -->
  <rect x="24" y="234" width="900" height="80" rx="12" fill="#FDECEC" stroke="#F1BDBD" stroke-width="1.5"/>
  <text x="42" y="260" font-size="16.5" font-weight="700" fill="{N}">3. AGENT LOOP</text>
  <text x="42" y="278" font-size="11.5" fill="#55606E">It works in a cycle until</text>
  <text x="42" y="292" font-size="11.5" fill="#55606E">the output is correct.</text>
  <g>
    <rect x="240" y="240" width="208" height="46" rx="12" fill="#fff" stroke="#F1BDBD" stroke-width="1.5"/>
    {ric('ag-plan', 272, 247, 32)}
    <text x="298" y="262" font-size="13.5" font-weight="700" fill="#1A1E24">PLAN</text>
    <text x="298" y="277" font-size="10.5" fill="#55606E">break the job into steps</text>

    <rect x="468" y="240" width="208" height="46" rx="12" fill="#fff" stroke="#F1BDBD" stroke-width="1.5"/>
    {ric('ag-act', 500, 247, 32)}
    <text x="526" y="262" font-size="13.5" font-weight="700" fill="#1A1E24">ACT</text>
    <text x="526" y="277" font-size="10.5" fill="#55606E">run the right tool for each</text>

    <rect x="696" y="240" width="208" height="46" rx="12" fill="#fff" stroke="#F1BDBD" stroke-width="1.5"/>
    {ric('ag-verify', 728, 247, 32)}
    <text x="754" y="262" font-size="13.5" font-weight="700" fill="#1A1E24">VERIFY</text>
    <text x="754" y="277" font-size="10.5" fill="#55606E">check it before it ships</text>
  </g>
  <path d="M452 263 L462 263" stroke="#334155" stroke-width="2.5" marker-end="url(#a)"/>
  <path d="M680 263 L690 263" stroke="#334155" stroke-width="2.5" marker-end="url(#a)"/>
  <g stroke="#334155" stroke-width="2.5" fill="none" stroke-linecap="round">
    <path d="M800 288 L800 293 Q800 301 792 301 L648 301"/>
    <path d="M496 301 L352 301 Q344 301 344 293 L344 290" marker-end="url(#a)"/>
  </g>
  <text x="572" y="305" text-anchor="middle" font-size="11.5" fill="#334155">if it is not correct, plan again</text>

  <!-- ============ 4 · local tools ============ -->
  <rect x="24" y="319" width="900" height="74" rx="12" fill="#EAF6EE" stroke="#A9D4BC" stroke-width="1.5"/>
  <text x="42" y="345" font-size="16.5" font-weight="700" fill="{N}">4. LOCAL TOOLS</text>
  <text x="42" y="363" font-size="11.5" fill="#55606E">Every one of them runs</text>
  <text x="42" y="377" font-size="11.5" fill="#55606E">on that same server.</text>
  <g stroke="#BFDECD"><path d="M344 326 L344 386"/><path d="M458 326 L458 386"/>
     <path d="M572 326 L572 386"/><path d="M686 326 L686 386"/><path d="M800 326 L800 386"/></g>
  <rect x="802" y="322" width="112" height="68" rx="10" fill="#FDF6E8" stroke="{O}" stroke-width="1.4" stroke-dasharray="5 4"/>
  <g text-anchor="middle">
    {ric('tl-ocr', 287, 325, 26)}
    <text x="287" y="368" font-size="10.5" font-weight="700" fill="#1A1E24">On&#8209;device OCR</text>
    <text x="287" y="380" font-size="9" fill="#55606E">reads scans locally</text>
    {ric('tl-search', 401, 325, 26)}
    <text x="401" y="368" font-size="10.5" font-weight="700" fill="#1A1E24">Plant knowledge &#183; RAG</text>
    <text x="401" y="380" font-size="9" fill="#55606E">vector search, its own files</text>
    {ric('tl-container', 515, 325, 26)}
    <text x="515" y="368" font-size="10.5" font-weight="700" fill="#1A1E24">Isolated code runner</text>
    <text x="515" y="380" font-size="9" fill="#55606E">container, no network</text>
    {ric('tl-write', 629, 325, 26)}
    <text x="629" y="368" font-size="10.5" font-weight="700" fill="#1A1E24">Output writer</text>
    <text x="629" y="380" font-size="9" fill="#55606E">.docx &#183; .xlsx &#183; .pptx</text>
    {ric('tl-monitor', 743, 325, 26)}
    <text x="743" y="368" font-size="10.5" font-weight="700" fill="{R}">Network monitor</text>
    <text x="743" y="380" font-size="9" fill="#55606E">live outbound socket scan</text>
    {ric('rt-router', 858, 325, 26)}
    <text x="858" y="368" font-size="10.5" font-weight="700" fill="#A85B12">MCP connectors</text>
    <text x="858" y="380" font-size="9" fill="#55606E">sensors, live data, apps</text>
  </g>

  <!-- ============ 5 · outputs ============ -->
  <rect x="24" y="398" width="900" height="48" rx="12" fill="#E9F1FB" stroke="#B9CEEA" stroke-width="1.5"/>
  <text x="42" y="421" font-size="16.5" font-weight="700" fill="{N}">5. OUTPUTS</text>
  <text x="42" y="438" font-size="11" fill="#55606E">Result and audit record.</text>
  {ric('ou-doc', 268, 403, 36)}
  <text x="294" y="421" font-size="13" font-weight="700" fill="#1A1E24">A finished document</text>
  <text x="294" y="438" font-size="11" fill="#55606E">approval note, report or spreadsheet &#183; every claim cited</text>
  {ric('ou-ledger', 640, 403, 36)}
  <text x="672" y="421" font-size="13" font-weight="700" fill="#1A1E24">A signed audit ledger</text>
  <text x="672" y="438" font-size="11" fill="#55606E">every prompt, model, tool and file &#183; checkable offline</text>

  <!-- the flow between bands, down a clear channel to the left of the items -->
  <g stroke="#334155" stroke-width="2.5" fill="none" stroke-linecap="round">
    <path d="M214 122 L214 145" marker-end="url(#a)"/>
    <path d="M214 219 L214 242" marker-end="url(#a)"/>
    <path d="M214 304 L214 327" marker-end="url(#a)"/>
    <path d="M214 383 L214 406" marker-end="url(#a)"/>
  </g>

  <!-- ============ outside the premises ============ -->
  <text x="1097" y="48" text-anchor="middle" font-size="13" font-weight="700" fill="{N}" letter-spacing=".4">OUTSIDE THE PREMISES</text>
  <rect x="1002" y="58" width="190" height="190" rx="16"
        fill="#FDF0EF" stroke="{R}" stroke-width="2.5" stroke-dasharray="9 6"/>
  {ric('cloud', 1097, 68, 66)}
  <text x="1097" y="164" text-anchor="middle" font-size="15" font-weight="700" fill="{N}">CLOUD AI SERVICE</text>
  <text x="1097" y="183" text-anchor="middle" font-size="11.5" fill="#8E2A22">any hosted model,</text>
  <text x="1097" y="197" text-anchor="middle" font-size="11.5" fill="#8E2A22">any outside service</text>
  <text x="1097" y="228" text-anchor="middle" font-size="18" font-weight="700" fill="{R}">NEVER CALLED</text>

  <path d="M946 152 L1000 152" stroke="{R}" stroke-width="2.5" stroke-dasharray="7 5"/>
  <g stroke="{R}" stroke-width="6.5" stroke-linecap="round">
    <path d="M960 138 L988 166"/><path d="M988 138 L960 166"/>
  </g>

  <rect x="1002" y="260" width="190" height="188" rx="16" fill="#FFF8F1" stroke="{O}" stroke-width="2.5"/>
  <text x="1097" y="348" text-anchor="middle" font-size="80" font-weight="700" fill="{O}">0</text>
  <text x="1097" y="376" text-anchor="middle" font-size="16" font-weight="700" fill="{O}">EXTERNAL</text>
  <text x="1097" y="395" text-anchor="middle" font-size="16" font-weight="700" fill="{O}">CONNECTIONS</text>
  <text x="1097" y="419" text-anchor="middle" font-size="11.5" fill="#8A5216">All connections blocked.</text>
  <text x="1097" y="434" text-anchor="middle" font-size="11.5" fill="#8A5216">Counted live, on screen.</text>
</svg>'''


def stack3() -> str:
    """The stack, grouped by the layer each technology belongs to."""
    groups = [
        ("Frontend", "1fr", [("nextdotjs", "Next.js")]),
        ("Backend", "1.35fr", [("fastapi", "FastAPI"), ("python", "Python")]),
        ("Gen&#8209;AI layer", "2.4fr", [("ollama", "Ollama"), ("qwen", "Qwen 2.5"),
                                        ("langchain", "LangGraph"), ("huggingface", "Open weights")]),
        ("Sandbox &amp; output", "1.9fr", [("docker", "Docker"), ("microsoftword", "python&#8209;docx"),
                                           ("microsoftexcel", "openpyxl")]),
    ]
    cols = " ".join(g[1] for g in groups)
    cards = []
    for title, _, items in groups:
        chips = "".join(
            f'<div class="i">{logo_inline(n)}<span>{label}</span></div>' for n, label in items)
        cards.append(f'<div class="sk"><div class="t">{title}</div><div class="row">{chips}</div></div>')
    return (f'<div class="stack" style="grid-template-columns:{cols};">'
            + "".join(cards) + "</div>")


def screenshot4() -> str:
    shot = ASSETS / "app-shot.png"
    if not shot.exists():
        print("  ! assets/app-shot.png missing — slide 4 will omit it", file=sys.stderr)
        return ""
    return (
        '<div style="margin-top:8px; border:2px solid #0F1E33; border-radius:12px; '
        'overflow:hidden; background:#0F1E33;">'
        f'<img src="{logo_datauri("app")}" style="width:100%; display:block;">'
        "</div>"
        '<div style="margin-top:7px; font-size:15px; font-style:italic; color:#55606E; '
        'text-align:center;">The workbench running today on a local server computer: every turn measured on this server, '
        "the model registry as loaded, and live token and speed figures.</div>"
    )


def main() -> None:
    html = SRC.read_text()
    html = html.replace("/*FONTS*/", font_faces())
    html = html.replace("DIAGRAM3", diagram3())
    html = html.replace("STACK3", stack3())
    html = html.replace("SCREENSHOT4", screenshot4())
    html = re.sub(r"LOGO:(\w+)", lambda m: logo_datauri(m.group(1)), html)
    html = re.sub(r"SVG:(\w+)", lambda m: logo_inline(m.group(1)), html)
    OUT.write_text(html)
    print(f"wrote {OUT.name}  ({OUT.stat().st_size/1024:.0f} KB, self-contained)")

    if "--pdf" in sys.argv:
        chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser")
                       if shutil.which(c)), None)
        if not chrome:
            sys.exit("no Chrome/Chromium found to print with")
        subprocess.run([chrome, "--headless", "--disable-gpu", "--no-sandbox",
                        "--no-pdf-header-footer", f"--print-to-pdf={PDF}",
                        OUT.as_uri()], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"wrote {PDF.name}  ({PDF.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
