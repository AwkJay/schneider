"""Figures for the idea-round write-up. Numbers from sim/human.py, sim/cap_sweep.py.

Style: IBM Plex (Latin) / IBM Plex Devanagari (Marathi), loaded from explicit font
files (never rcParams family names, since a single family name cannot cover both
scripts and matplotlib's default fallback renders missing glyphs as boxes).
Palette is fixed to the report's ink / grey / red / green / amber set -- no
gradients, no drop shadows, no rounded-thick-border boxes, no in-figure chart
titles (captions live in the document).
"""
import pathlib
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Rectangle, Circle

OUT = pathlib.Path(__file__).resolve().parent / "fig"
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- fonts ----
FDIR = "/usr/share/fonts/truetype/ibm-plex/"
F_REG = FontProperties(fname=FDIR + "IBMPlexSans-Regular.ttf")
F_MED = FontProperties(fname=FDIR + "IBMPlexSans-Medium.ttf")
F_SEMI = FontProperties(fname=FDIR + "IBMPlexSans-SemiBold.ttf")
DEV_REG = FontProperties(fname=FDIR + "IBMPlexSansDevanagari-Regular.ttf")
DEV_SEMI = FontProperties(fname=FDIR + "IBMPlexSansDevanagari-SemiBold.ttf")

# --------------------------------------------------------------- palette ---
INK = "#1b1f24"
MID = "#6b7280"
LGREY = "#d3d7dd"
RULE = "#e5e7eb"
RED = "#b42318"
GREEN = "#1f7a4d"
AMBER = "#b7791f"
PALE = "#f6f7f9"
PALE_RED = "#fdf2f0"
PALE_GREEN = "#eef7f1"
WHITE = "#ffffff"

plt.rcParams.update({
    "figure.facecolor": WHITE,
    "axes.facecolor": WHITE,
    "savefig.facecolor": WHITE,
})


def fontify(texts, fp=F_REG, size=7.5, color=INK):
    for t in texts:
        t.set_fontproperties(fp)
        t.set_fontsize(size)
        t.set_color(color)


def style_axes(ax, grid=True):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(INK)
    ax.spines["bottom"].set_color(INK)
    ax.spines["left"].set_linewidth(0.8)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.tick_params(colors=INK, length=3, width=0.8)
    if grid:
        ax.yaxis.grid(True, color=RULE, lw=0.7, zorder=0)
        ax.set_axisbelow(True)


# =====================================================================
# 1. minutes of dark, four dispatch rules
# =====================================================================
fig, ax = plt.subplots(figsize=(6.6, 3.0), dpi=220)

labels = [
    "No battery",
    "Shared battery,\nnaive greedy",
    "Shared battery,\nrevenue-weighted",
    "Shared battery,\nfairness ledger",
]
t1 = [44, 31, 66, 8]
t4 = [44, 2, 0, 8]
x = list(range(4))
w = 0.34

b1 = ax.bar([i - w / 2 for i in x], t1, w, color=INK, zorder=3, label="Poorest household (T1)")
b4 = ax.bar([i + w / 2 for i in x], t4, w, color=LGREY, zorder=3, label="Richest household (T4)")

for xi, v in zip([i - w / 2 for i in x], t1):
    ax.text(xi, v + 2.2, str(v), ha="center", va="bottom", fontsize=8, fontproperties=F_MED, color=INK, zorder=4)
for xi, v in zip([i + w / 2 for i in x], t4):
    ax.text(xi, v + 2.2, str(v), ha="center", va="bottom", fontsize=8, fontproperties=F_REG, color=MID, zorder=4)

ax.set_xlim(-0.62, 3.9)
ax.set_ylim(0, 84)

ax.axhline(44, color=MID, lw=0.9, ls=(0, (5, 3)), zorder=2)
ax.text(3.86, 45.3, "no battery, 44 min", ha="right", va="bottom", fontsize=8, fontproperties=F_REG, color=MID)

# annotations
ax.text(2 - w / 2, 71, "worse than\nno battery", ha="center", va="bottom", fontsize=8, fontproperties=F_REG, color=RED)
ax.text(3, 21.5, "equal, 36 min returned", ha="center", va="bottom", fontsize=8, fontproperties=F_REG, color=GREEN)

ax.set_xticks(x)
ax.set_xticklabels(labels)
fontify(ax.get_xticklabels(), F_REG, 7.5, INK)
fontify(ax.get_yticklabels(), F_REG, 7.5, INK)

ax.set_ylabel("Minutes of dark per evening, 18:00 to 23:00", fontsize=8.5, fontproperties=F_REG, color=INK)
style_axes(ax)

leg = ax.legend(loc="upper left", frameon=False, handlelength=1.1, handleheight=1.1, borderaxespad=0.2, bbox_to_anchor=(-0.01, 1.04))
fontify(leg.get_texts(), F_REG, 8, INK)

fig.tight_layout()
fig.savefig(OUT / "fig1_minutes.png")
plt.close(fig)

# =====================================================================
# 2. cap sweep -- poorest household vs DISCOM evening import limit
# =====================================================================
fig, ax = plt.subplots(figsize=(6.6, 3.0), dpi=220)

caps = [14, 20, 25, 30, 40, 50]
pct = [40, 57, 71, 85, 113, 142]
s0 = [45, 33, 24, 17, 5, 0]   # no battery
s2 = [66, 19, 9, 0, 0, 0]     # revenue-weighted
s3 = [10, 0, 0, 0, 0, 0]      # fairness ledger

ax.plot(caps, s0, marker="o", ms=4.2, color=MID, lw=1.6, zorder=3)
ax.plot(caps, s2, marker="s", ms=4.2, color=RED, lw=1.6, zorder=3)
ax.plot(caps, s3, marker="D", ms=4.0, color=GREEN, lw=1.6, zorder=3)

# value labels at the 14 kW column only
ax.text(14, s0[0] + 2.5, str(s0[0]), ha="center", va="bottom", fontsize=8, fontproperties=F_REG, color=MID)
ax.text(14, s2[0] + 2.5, str(s2[0]), ha="center", va="bottom", fontsize=8, fontproperties=F_REG, color=RED)
ax.text(14, s3[0] + 2.5, str(s3[0]), ha="center", va="bottom", fontsize=8, fontproperties=F_REG, color=GREEN)

# direct end labels (legend replacement)
ax.text(50, 3.2, "No battery", ha="right", va="bottom", fontsize=8, fontproperties=F_REG, color=MID)
ax.text(26.3, 14, "Revenue-weighted", ha="left", va="center", fontsize=8, fontproperties=F_REG, color=RED)
ax.text(21.2, s3[1] - 2.2, "Fairness ledger", ha="left", va="top", fontsize=8, fontproperties=F_REG, color=GREEN)

ax.set_xticks(caps)
ax.set_xticklabels([f"{c} kW\n{p}%" for c, p in zip(caps, pct)])
fontify(ax.get_xticklabels(), F_REG, 7.5, INK)
fontify(ax.get_yticklabels(), F_REG, 7.5, INK)

ax.set_xlabel("DISCOM evening feeder-import limit, share of 35 kW evening mean", fontsize=8.5, fontproperties=F_REG, color=INK)
ax.set_ylabel("Poorest household,\nminutes of dark per evening", fontsize=8.5, fontproperties=F_REG, color=INK)

ax.set_ylim(-7, 74)
ax.set_xlim(11, 53)
style_axes(ax)

fig.tight_layout()
fig.savefig(OUT / "fig2_capsweep.png")
plt.close(fig)

# =====================================================================
# 3. architecture -- three-band system diagram, orthogonal arrows
# =====================================================================
fig, ax = plt.subplots(figsize=(6.6, 4.4), dpi=220)
ax.set_xlim(0, 10)
ax.set_ylim(0, 10)
ax.axis("off")
fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)


def draw_box(x, y, w, h, title, detail, fc=WHITE, ec=INK, title_color=INK,
             detail_color=INK, wrap_title=24, wrap_detail=34, title_size=8,
             detail_size=7.5):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, lw=0.8, zorder=2))
    cx = x + w / 2
    ttl = "\n".join(textwrap.wrap(title, wrap_title))
    ax.text(cx, y + h - 0.18, ttl, ha="center", va="top", fontsize=title_size,
            fontproperties=F_SEMI, color=title_color, zorder=3)
    n_ttl = ttl.count("\n") + 1
    if detail:
        det = "\n".join(textwrap.wrap(detail, wrap_detail))
        dy = y + h - 0.18 - n_ttl * 0.30 - 0.10
        ax.text(cx, dy, det, ha="center", va="top", fontsize=detail_size,
                fontproperties=F_REG, color=detail_color, zorder=3)
    return {"x0": x, "x1": x + w, "y0": y, "y1": y + h, "cx": cx, "cy": y + h / 2}


def opath(pts, color, lw=1.1, ls="-", head="end", ms=7, z=4):
    n = len(pts)
    for i in range(n - 1):
        p, q = pts[i], pts[i + 1]
        want_end = (i == n - 2) and head in ("end", "both")
        want_start = (i == 0) and head in ("start", "both")
        if want_end and want_start:
            astyle = "<|-|>"
        elif want_end:
            astyle = "-|>"
        elif want_start:
            astyle = "<|-"
        else:
            astyle = None
        if astyle:
            ax.annotate("", xy=q, xytext=p, zorder=z,
                        arrowprops=dict(arrowstyle=astyle, color=color, lw=lw,
                                        linestyle=ls, mutation_scale=ms,
                                        shrinkA=0, shrinkB=0))
        else:
            ax.plot([p[0], q[0]], [p[1], q[1]], color=color, lw=lw, ls=ls,
                    solid_capstyle="butt", zorder=z)


def band_label(x, y, text, wrap=999):
    wrapped = "\n".join(textwrap.wrap(text, wrap))
    ax.text(x, y, wrapped, fontsize=7.5, fontproperties=F_SEMI, color=MID, ha="left", va="bottom")


# ---- band structure ----
# Band labels are wrapped NARROW (short lines) so their horizontal footprint
# stays small and left-hugging; they sit just above each band's own divider.
# Arrow crossings in each gap are kept in a lane comfortably above the
# label's full vertical extent (with real margin, not just a hairline), so no
# arrow's horizontal jog -- and, wherever avoidable, no vertical approach --
# runs through the label text.
SHOW_Y0, SHOW_Y1 = 7.85, 9.35
DECIDE_Y0, DECIDE_Y1 = 4.80, 6.65
SENSE_Y0, SENSE_Y1 = 1.70, 3.80

band_label(0.2, 9.55, "SHOW  apps and analytics", wrap=26)
band_label(0.2, 6.75, "DECIDE  edge control, Raspberry Pi at the distribution transformer", wrap=24)
band_label(0.2, 3.90, "SENSE AND ACT  connected products", wrap=18)

ax.plot([0.2, 9.8], [6.70, 6.70], color=RULE, lw=0.8, zorder=1)
ax.plot([0.2, 9.8], [3.85, 3.85], color=RULE, lw=0.8, zorder=1)

# ---- SHOW boxes ----
discom_view = draw_box(0.2, SHOW_Y0, 2.7, SHOW_Y1 - SHOW_Y0,
                        "DISCOM view",
                        "stress forecast, voltage, loss ledger, DR receipt",
                        wrap_title=20, wrap_detail=28)
resident = draw_box(3.15, SHOW_Y0, 2.85, SHOW_Y1 - SHOW_Y0,
                     "Resident view, Marathi",
                     "own passbook, tonight's plan, why the pump waited",
                     wrap_title=26, wrap_detail=28)
coop = draw_box(6.25, SHOW_Y0, 2.75, SHOW_Y1 - SHOW_Y0,
                 "Cooperative ledger",
                 "monthly fee, solar credit, floor audit",
                 wrap_title=20, wrap_detail=28)

# ---- DECIDE boxes ----
forecaster = draw_box(0.2, DECIDE_Y0, 2.2, DECIDE_Y1 - DECIDE_Y0,
                       "Forecaster",
                       "pvlib clear-sky + smart persistence, 24 h ahead",
                       wrap_title=16, wrap_detail=24)
dispatch = draw_box(2.65, DECIDE_Y0, 3.85, DECIDE_Y1 - DECIDE_Y0,
                     "Dispatch LP",
                     "HiGHS, 0.34 s per solve, re-solved every 6 h; feeder import at or under cap, battery SoC, flexible-load curtailment",
                     wrap_title=28, wrap_detail=40)
ledger = draw_box(6.75, DECIDE_Y0, 2.25, DECIDE_Y1 - DECIDE_Y0,
                   "Fairness ledger",
                   "per-household virtual SoC; 95% critical floor every day, financed from others' flexible load",
                   fc=PALE_GREEN, title_color=INK, wrap_title=18, wrap_detail=24)

# ---- SENSE AND ACT boxes ----
metering = draw_box(0.2, SENSE_Y0, 1.85, SENSE_Y1 - SENSE_Y0,
                     "Feeder-head CT metering",
                     "15 min, Modbus RTU",
                     wrap_title=15, wrap_detail=20)
pcs = draw_box(2.3, SENSE_Y0, 2.95, SENSE_Y1 - SENSE_Y0,
               "60 kWp solar + 20 kWh / 10 kW pack",
               "hybrid PCS, Modbus TCP",
               wrap_title=20, wrap_detail=22)
ctrl = draw_box(5.5, SENSE_Y0, 2.35, SENSE_Y1 - SENSE_Y0,
                "150 household controllers",
                "ESP32 + PZEM-004T, two relays (flexible circuit), MQTT over TLS",
                wrap_title=16, wrap_detail=24)
drsig = draw_box(8.1, SENSE_Y0, 1.5, SENSE_Y1 - SENSE_Y0,
                  "DISCOM DR signal",
                  "evening import limit, HTTPS",
                  fc=PALE_RED, wrap_title=12, wrap_detail=14)

# ---- arrows ----
# Each gap between bands carries: [own band's label, near the divider] then,
# well clear above the label's vertical extent, one or more arrow "lanes"
# (parallel horizontal jog levels) close to the band above. A vertical
# approach segment may still pass behind the label text at a single x -- an
# unavoidable, minor crossing -- but no arrow's horizontal jog runs along the
# label's own text line.

# 1. metering -> forecaster (data, ink, up) -- straight vertical at x=1.9,
# clear of the SENSE AND ACT label (which, wrapped narrow, only spans to ~1.75)
opath([(1.9, SENSE_Y1), (1.9, DECIDE_Y0)], INK)

# 2. forecaster -> dispatch (data, ink, same band)
opath([(forecaster["x1"], forecaster["cy"]), (dispatch["x0"], dispatch["cy"])], INK)

# 3/4. dispatch -> pcs, dispatch -> ctrl (setpoints, amber, down)
mid_amber = 4.55
opath([(3.9, DECIDE_Y0), (3.9, mid_amber), (pcs["cx"], mid_amber), (pcs["cx"], SENSE_Y1)], AMBER)
opath([(5.9, DECIDE_Y0), (5.9, mid_amber), (ctrl["cx"] + 0.25, mid_amber), (ctrl["cx"] + 0.25, SENSE_Y1)], AMBER)

# 5/6. pcs -> dispatch, ctrl -> dispatch (data, ink, up, offset lanes)
mid_ink = 4.65
opath([(pcs["cx"] - 0.3, SENSE_Y1), (pcs["cx"] - 0.3, mid_ink), (3.2, mid_ink), (3.2, DECIDE_Y0)], INK)
opath([(ctrl["cx"] - 0.25, SENSE_Y1), (ctrl["cx"] - 0.25, mid_ink), (5.6, mid_ink), (5.6, DECIDE_Y0)], INK)

# 7. dispatch <-> fairness ledger (double-headed ink)
opath([(dispatch["x1"], dispatch["cy"]), (ledger["x0"], ledger["cy"])], INK, head="both")

# 8. DISCOM DR signal -> dispatch (red)
opath([(drsig["cx"], SENSE_Y1), (drsig["cx"], 4.75), (4.6, 4.75), (4.6, DECIDE_Y0)], RED)

# 9. ledger -> cooperative ledger view (money, green dashed)
mid2 = 7.68
opath([(ledger["cx"], DECIDE_Y1), (ledger["cx"], mid2), (coop["cx"], mid2), (coop["cx"], SHOW_Y0)], GREEN, ls="--")

# 10/11. dispatch -> DISCOM view, dispatch -> resident view (data, ink)
mid3 = 7.76
opath([(3.5, DECIDE_Y1), (3.5, mid3), (discom_view["cx"], mid3), (discom_view["cx"], SHOW_Y0)], INK)
opath([(4.9, DECIDE_Y1), (4.9, mid3), (resident["cx"], mid3), (resident["cx"], SHOW_Y0)], INK)

# 12. DISCOM view -> DISCOM DR signal ("DR receipt", red, thin) -- right-edge lane
opath([(2.7, SHOW_Y0), (2.7, 7.80), (9.5, 7.80), (9.5, 4.35), (drsig["cx"], 4.35), (drsig["cx"], SENSE_Y1)], RED, lw=0.8)
ax.text(9.65, 6.30, "DR receipt", fontsize=7.5, fontproperties=F_REG, color=RED, ha="center", va="center", rotation=90)

# ---- key row ----
def key_item(x, y, color, label, ls="-"):
    ax.plot([x, x + 0.45], [y, y], color=color, lw=1.4, ls=ls, solid_capstyle="butt", zorder=3)
    ax.text(x + 0.55, y, label, fontsize=7.5, fontproperties=F_REG, color=INK, va="center", ha="left")


key_item(0.2, 0.55, INK, "data")
key_item(2.5, 0.55, AMBER, "setpoints")
key_item(4.9, 0.55, GREEN, "money, monthly", ls="--")
key_item(7.6, 0.55, RED, "DISCOM signal")

fig.savefig(OUT / "fig3_architecture.png")
plt.close(fig)

# =====================================================================
# 4. wireframes -- resident phone view (Marathi) + DISCOM web view
# =====================================================================
fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.6, 3.7), dpi=220,
                              gridspec_kw={"width_ratios": [1, 1.9], "wspace": 0.06})
for a in (a1, a2):
    a.axis("off")
fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)


def card(ax_, x, y, w, h, fc=PALE, ec=RULE, lw=0.8):
    ax_.add_patch(Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, lw=lw, zorder=2))


def battery_bar(ax_, x, y, filled=4, total=5, cell=0.22, gap=0.06):
    for i in range(total):
        fc_ = INK if i < filled else WHITE
        ax_.add_patch(Rectangle((x + i * (cell + gap), y), cell, cell * 1.6,
                                 facecolor=fc_, edgecolor=INK, lw=0.8, zorder=4))


# ---------------- a1: resident phone (Marathi) ----------------
a1.set_xlim(0, 4)
a1.set_ylim(0, 10)
a1.add_patch(Rectangle((0.15, 0.2), 3.7, 9.6, facecolor=WHITE, edgecolor=INK, lw=0.8, zorder=1))

a1.text(2.0, 9.35, "माझी वीज", ha="right", va="center", fontsize=9, fontproperties=DEV_SEMI, color=INK)
a1.text(2.05, 9.35, "· Feeder Flex", ha="left", va="center", fontsize=8.5, fontproperties=F_SEMI, color=INK)

# card 1: your share (battery)
card(a1, 0.4, 7.55, 3.2, 1.30, fc=PALE_GREEN, ec=GREEN)
a1.text(0.6, 8.62, "तुमचा साठा", fontsize=7.5, fontproperties=DEV_REG, color=INK, va="center")
a1.text(1.85, 8.62, "· your share", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")
a1.text(0.6, 8.05, "0.9 kWh", fontsize=9.5, fontproperties=F_SEMI, color=INK, va="center")
battery_bar(a1, 2.2, 7.87, filled=4, total=5)

# card 2: tonight
card(a1, 0.4, 5.50, 3.2, 1.90)
a1.text(0.6, 7.15, "आज संध्याकाळी", fontsize=7.5, fontproperties=DEV_REG, color=INK, va="center")
a1.text(2.25, 7.15, "· tonight", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")
a1.text(0.6, 6.68, "दिवे  पंखा  फ्रिज", fontsize=7.5, fontproperties=DEV_REG, color=INK, va="center")
a1.text(2.35, 6.68, "guaranteed", fontsize=7.5, fontproperties=F_REG, color=GREEN, va="center")
a1.text(0.6, 6.15, "पंप", fontsize=7.5, fontproperties=DEV_REG, color=INK, va="center")
a1.text(1.15, 6.15, "19:40–22:10, waits", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")

# card 3: why
card(a1, 0.4, 3.65, 3.2, 1.70)
a1.text(0.6, 5.10, "का?", fontsize=7.5, fontproperties=DEV_REG, color=INK, va="center")
a1.text(1.05, 5.10, "· why", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")
a1.text(0.6, 4.60, "MSEDCL limit 14 kW till 23:00.", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")
a1.text(0.6, 4.15, "Pump moved so 3 homes keep lights.", fontsize=7.5, fontproperties=F_REG, color=AMBER, va="center")

# card 4: this month
card(a1, 0.4, 1.90, 3.2, 1.60)
a1.text(0.6, 3.20, "या महिन्याचे बिल", fontsize=7.5, fontproperties=DEV_REG, color=INK, va="center")
a1.text(2.3, 3.20, "· this month", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")
a1.text(0.6, 2.72, "fee ₹241  −  solar credit ₹141", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")
a1.text(0.6, 2.25, "= ₹100  [", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")
a1.text(1.55, 2.25, "आक्षेप", fontsize=7.5, fontproperties=DEV_REG, color=INK, va="center")
a1.text(2.05, 2.25, "· dispute ]", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")

a1.text(2.0, 0.55, "illustrative values", fontsize=7, fontproperties=F_REG, color=MID, ha="center")

# ---------------- a2: DISCOM web view ----------------
a2.set_xlim(0, 10)
a2.set_ylim(0, 10)
a2.add_patch(Rectangle((0.1, 0.1), 9.8, 9.8, facecolor=WHITE, edgecolor=INK, lw=0.8, zorder=1))

a2.text(0.35, 9.35, "Feeder 11 kV F-07 · Velhe · DISCOM view", fontsize=8.5, fontproperties=F_SEMI, color=INK, va="center")
a2.add_patch(Circle((8.55, 9.35), 0.08, facecolor=GREEN, edgecolor="none", zorder=4))
a2.text(8.68, 9.35, "online", fontsize=7.5, fontproperties=F_REG, color=GREEN, va="center")

tiles = [
    ("Peak import tonight", "13.8/14 kW", GREEN),
    ("Tail voltage, min", "0.94 pu", AMBER),
    ("Loss vs baseline", "−19.1%", GREEN),
    ("Floor met", "150 of 150 today", GREEN),
]
for i, (lab, val, col) in enumerate(tiles):
    card(a2, 0.35 + i * 2.4, 7.35, 2.2, 1.55)
    a2.text(0.5 + i * 2.4, 8.55, lab, fontsize=7.5, fontproperties=F_REG, color=MID, va="center")
    if len(val) > 12:
        val_disp = "\n".join(textwrap.wrap(val, 10))
        a2.text(0.5 + i * 2.4, 7.80, val_disp, fontsize=8.5, fontproperties=F_SEMI, color=col, va="center")
    else:
        a2.text(0.5 + i * 2.4, 7.85, val, fontsize=9.5, fontproperties=F_SEMI, color=col, va="center")

# forecast panel
card(a2, 0.35, 3.00, 5.85, 4.05, fc=WHITE)
a2.text(0.55, 6.65, "Forecast vs cap, next 24 h", fontsize=7.5, fontproperties=F_REG, color=MID, va="center")
hx = np.linspace(0.75, 5.95, 96)
hy = 3.55 + 1.6 * np.exp(-((hx - 4.9) ** 2) / 0.35) + 0.5 * np.exp(-((hx - 1.6) ** 2) / 0.2) + 0.4
a2.plot(hx, hy, color=INK, lw=1.1, zorder=3)
a2.plot([0.75, 5.95], [4.35, 4.35], color=RED, lw=0.9, ls=(0, (5, 3)), zorder=3)
a2.fill_between(hx, 4.35, hy, where=hy > 4.35, color=RED, alpha=0.12, zorder=2)
a2.text(4.55, 5.85, "gap: covered by\nbattery + flex", fontsize=7, fontproperties=F_REG, color=RED, ha="center", va="center")

# DR actions panel
card(a2, 6.45, 3.00, 3.20, 4.05, fc=WHITE)
a2.text(6.65, 6.65, "DR actions recommended", fontsize=7.5, fontproperties=F_REG, color=MID, va="center")
actions = ["19:30 shift 12 pumps", "20:15 discharge 9 kW", "21:00 hold cap 14 kW", "22:30 restore flex"]
for j, t in enumerate(actions):
    a2.text(6.65, 6.05 - j * 0.62, "– " + t, fontsize=7.5, fontproperties=F_REG, color=INK, va="center")

# loss ledger bar
card(a2, 0.35, 1.35, 9.30, 1.30)
a2.text(0.55, 2.30, "Technical-loss ledger (month)", fontsize=7.5, fontproperties=F_REG, color=MID, va="center")
a2.text(0.55, 1.72, "Baseline 1,410 kWh · with dispatch 1,141 kWh · saved 269 kWh · export CSV", fontsize=7.5, fontproperties=F_REG, color=INK, va="center")

a2.text(5.25, 0.65, "illustrative values", fontsize=7, fontproperties=F_REG, color=MID, ha="center")

fig.savefig(OUT / "fig4_wireframes.png")
plt.close(fig)

print("figures written to", OUT)
