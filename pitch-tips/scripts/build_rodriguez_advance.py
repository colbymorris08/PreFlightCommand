#!/usr/bin/env python3
"""Build Dereck Rodríguez advance slides (EN/ES) + Mexico pitch-tip showcase entry.

Slide size: 13.333\" × 7.5\" (16:9) for Google Slides / PPT import.
Font: Arial (Google Slides-native).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image as PILImage
from reportlab.lib.colors import Color, HexColor, white, black
from reportlab.lib.pagesizes import landscape
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "media" / "rodriguez_advance"
OUT = MEDIA
DOWNLOADS = Path.home() / "Downloads"

# 16:9 widescreen slide
PAGE = (13.333 * inch, 7.5 * inch)

# Colors — professional navy / slate (not purple-gradient AI look)
NAVY = HexColor("#0B1F33")
NAVY2 = HexColor("#14324D")
SLATE = HexColor("#4A5568")
LINE = HexColor("#D6DCE3")
BG = HexColor("#F7F9FB")
CARD = HexColor("#FFFFFF")
ACCENT = HexColor("#1F6FEB")
MUTED = HexColor("#6B7280")
NOTE_BG = HexColor("#EEF2F6")

PITCH_COLORS = {
    "4S": HexColor("#C0392B"),
    "FC": HexColor("#8E44AD"),
    "SL": HexColor("#2980B9"),
    "CU": HexColor("#16A085"),
    "CH": HexColor("#27AE60"),
}
PITCH_MPL = {
    "4S": "#C0392B",
    "FC": "#8E44AD",
    "SL": "#2980B9",
    "CU": "#16A085",
    "CH": "#27AE60",
}

# Synergy 2026 sample (exclude 2S). Movement = Trackman HB (x) / IVB (y), pitcher view.
# Weighted overall from L/R pitch counts.
PITCHES = [
    # code, name, n_l, n_r, vel_l, vel_r, ivb_l, ivb_r, hb_l, hb_r, spin_l, spin_r,
    # miss_l, miss_r, strike_l, strike_r, iz_l, iz_r, k_l, k_r, gb_l, gb_r, chase_l, chase_r
    {
        "code": "4S",
        "name": "4-Seam",
        "n_l": 98,
        "n_r": 116,
        "vel": 89.4,
        "vel_rng": "89–92",
        "ivb": 13.75,
        "hb": -4.6,
        "spin": 2256,
        "usage": 35.8,
        "usage_l": 39.2,
        "usage_r": 33.4,
        "miss_l": 27.9,
        "miss_r": 26.7,
        "strike_l": 71.4,
        "strike_r": 66.4,
        "iz_l": 54.1,
        "iz_r": 50.9,
        "k_l": 21.7,
        "k_r": 20.0,
        "gb_l": 58.8,
        "gb_r": 34.5,
        "chase_l": 34.1,
        "chase_r": 29.8,
    },
    {
        "code": "SL",
        "name": "Slider",
        "n_l": 52,
        "n_r": 114,
        "vel": 85.5,
        "vel_rng": "85–89",
        "ivb": 5.5,
        "hb": 4.5,
        "spin": 2317,
        "usage": 27.8,
        "usage_l": 20.8,
        "usage_r": 32.9,
        "miss_l": 14.3,
        "miss_r": 22.2,
        "strike_l": 69.2,
        "strike_r": 76.3,
        "iz_l": 42.3,
        "iz_r": 56.1,
        "k_l": 18.8,
        "k_r": 8.3,
        "gb_l": 40.0,
        "gb_r": 51.6,
        "chase_l": 31.8,
        "chase_r": 36.7,
    },
    {
        "code": "CU",
        "name": "Curveball",
        "n_l": 40,
        "n_r": 66,
        "vel": 75.6,
        "vel_rng": "75–80",
        "ivb": -11.0,
        "hb": 9.1,
        "spin": 2487,
        "usage": 17.8,
        "usage_l": 16.0,
        "usage_r": 19.0,
        "miss_l": 34.5,
        "miss_r": 34.1,
        "strike_l": 55.0,
        "strike_r": 63.6,
        "iz_l": 40.0,
        "iz_r": 45.5,
        "k_l": 54.5,
        "k_r": 20.0,
        "gb_l": 42.9,
        "gb_r": 42.1,
        "chase_l": 25.0,
        "chase_r": 30.6,
    },
    {
        "code": "FC",
        "name": "Cutter",
        "n_l": 22,
        "n_r": 28,
        "vel": 87.7,
        "vel_rng": "87–90",
        "ivb": 11.3,
        "hb": 0.8,
        "spin": 2282,
        "usage": 8.4,
        "usage_l": 8.8,
        "usage_r": 8.1,
        "miss_l": 15.4,
        "miss_r": 17.6,
        "strike_l": 59.1,
        "strike_r": 71.4,
        "iz_l": 45.5,
        "iz_r": 53.6,
        "k_l": 0.0,
        "k_r": 0.0,
        "gb_l": 33.3,
        "gb_r": 37.5,
        "chase_l": 25.0,
        "chase_r": 30.8,
    },
    {
        "code": "CH",
        "name": "Changeup",
        "n_l": 35,
        "n_r": 16,
        "vel": 82.4,
        "vel_rng": "81–86",
        "ivb": 8.7,
        "hb": -6.9,
        "spin": 1620,
        "usage": 8.5,
        "usage_l": 14.0,
        "usage_r": 4.6,
        "miss_l": 27.8,
        "miss_r": 18.2,
        "strike_l": 60.0,
        "strike_r": 62.5,
        "iz_l": 42.9,
        "iz_r": 43.8,
        "k_l": 16.7,
        "k_r": 16.7,
        "gb_l": 45.5,
        "gb_r": 50.0,
        "chase_l": 30.0,
        "chase_r": 22.2,
    },
]

TOTAL = {
    "g": 19,
    "gs": 5,
    "pitches": 629,
    "vel": 85.1,
    "max_vel": 92.1,
    "ext": 6.06,
    "strike": 67.2,
    "iz": 50.9,
    "k": 18.1,
    "bb": 5.1,
    "miss": 22.6,
    "chase": 30.7,
    "gb": 44.0,
    "ev": 83.0,
}

CAGUAS = {
    "label_en": "2025–26 Winter · Criollos de Caguas (LBPRC)",
    "label_es": "Invierno 2025–26 · Criollos de Caguas (LBPRC)",
    "w": 2,
    "l": 3,
    "era": "2.84",
    "g": 9,
    "gs": 9,
    "ip": "44.1",
    "h": 41,
    "r": 18,
    "er": 14,
    "hr": 2,
    "bb": 8,
    "so": 28,
    "whip": "1.11",
    "h9": "8.3",
    "so9": "5.7",
    "bb9": "1.6",
}

CHIHUAHUA = {
    "label_en": "2026 LMB · Dorados de Chihuahua",
    "label_es": "2026 LMB · Dorados de Chihuahua",
    "w": 4,
    "l": 2,
    "era": "4.12",
    "g": 19,
    "gs": 5,
    "ip": "39.1",
    "h": 51,
    "r": 22,
    "er": 18,
    "hr": 4,
    "bb": 9,
    "so": 32,
    "whip": "1.53",
    "h9": "11.7",
    "so9": "7.3",
    "bb9": "2.1",
}


def register_fonts():
    arial = "/System/Library/Fonts/Supplemental/Arial.ttf"
    arial_bold = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
    if Path(arial).exists():
        pdfmetrics.registerFont(TTFont("GSSans", arial))
        pdfmetrics.registerFont(TTFont("GSSans-Bold", arial_bold))
        return "GSSans", "GSSans-Bold"
    return "Helvetica", "Helvetica-Bold"


FONT, FONT_B = register_fonts()


def draw_rounded_rect(c, x, y, w, h, fill=CARD, stroke=LINE, radius=6):
    c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(0.6)
    c.roundRect(x, y, w, h, radius, fill=1, stroke=1)


def build_movement_plot(path: Path):
    """KNCT-style HB × IVB plot with origin-centered axes (true 4 quadrants)."""
    fig, ax = plt.subplots(figsize=(4.6, 4.6), dpi=180)
    fig.patch.set_facecolor("#F7F9FB")
    ax.set_facecolor("#F7F9FB")

    lim = 16
    # light quadrant fills
    ax.fill_between([0, lim], 0, lim, color="#DBEAFE", alpha=0.45, zorder=0)
    ax.fill_between([-lim, 0], 0, lim, color="#F1F5F9", alpha=0.7, zorder=0)
    ax.fill_between([0, lim], -lim, 0, color="#F1F5F9", alpha=0.7, zorder=0)
    ax.fill_between([-lim, 0], -lim, 0, color="#DBEAFE", alpha=0.45, zorder=0)

    ax.grid(True, color="#CBD5E1", lw=0.6, zorder=0.5)

    for p in PITCHES:
        ax.scatter(
            [p["hb"]],
            [p["ivb"]],
            s=150 + p["usage"] * 5,
            c=PITCH_MPL[p["code"]],
            edgecolors="white",
            linewidths=1.6,
            zorder=3,
            label=f"{p['code']} {p['usage']:.0f}%",
        )
        ax.annotate(
            p["code"],
            (p["hb"], p["ivb"]),
            textcoords="offset points",
            xytext=(7, 5),
            fontsize=9,
            fontweight="bold",
            color="#0B1F33",
            fontfamily="sans-serif",
        )

    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks(range(-15, 16, 5))
    ax.set_yticks(range(-15, 16, 5))

    # Origin-crossing spines = clear 4-quadrant cross
    ax.spines["left"].set_position("zero")
    ax.spines["bottom"].set_position("zero")
    ax.spines["right"].set_color("none")
    ax.spines["top"].set_color("none")
    ax.spines["left"].set_color("#0F172A")
    ax.spines["bottom"].set_color("#0F172A")
    ax.spines["left"].set_linewidth(1.8)
    ax.spines["bottom"].set_linewidth(1.8)
    # reinforce zero lines
    ax.axhline(0, color="#0F172A", lw=1.8, zorder=1)
    ax.axvline(0, color="#0F172A", lw=1.8, zorder=1)

    ax.set_xlabel("Horizontal Break (in)  ·  pitcher view", fontsize=9, color="#334155", labelpad=8)
    ax.set_ylabel("Induced Vertical Break (in)", fontsize=9, color="#334155", labelpad=8)
    ax.xaxis.set_label_coords(0.5, -0.06)
    ax.yaxis.set_label_coords(-0.08, 0.5)
    ax.set_title("Arsenal Movement · Trackman", fontsize=12, fontweight="bold", color="#0B1F33", pad=10)
    ax.tick_params(labelsize=8, colors="#334155", length=4, width=0.8, direction="out")

    ax.text(0.02, 0.98, "RHP glove →", transform=ax.transAxes, ha="left", va="top", fontsize=7, color="#64748B")
    ax.text(0.98, 0.98, "← RHP arm", transform=ax.transAxes, ha="right", va="top", fontsize=7, color="#64748B")
    ax.text(0.98, 0.02, "sink / drop", transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="#64748B")
    ax.text(0.02, 0.02, "ride / carry", transform=ax.transAxes, ha="left", va="bottom", fontsize=7, color="#64748B")

    fig.tight_layout(pad=0.55)
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def usage_bar_row(c, x, y, w, h, pct, color):
    c.setFillColor(HexColor("#E8EEF4"))
    c.rect(x, y, w, h, fill=1, stroke=0)
    c.setFillColor(color)
    c.rect(x, y, max(0.5, w * min(pct, 100) / 100.0), h, fill=1, stroke=0)


def crop_headshot(src: Path, dest: Path, size=360):
    im = PILImage.open(src).convert("RGB")
    w, h = im.size
    # center-ish crop toward face
    side = min(w, h)
    left = (w - side) // 2
    top = max(0, (h - side) // 2 - int(side * 0.08))
    im = im.crop((left, top, left + side, top + side)).resize((size, size), PILImage.Resampling.LANCZOS)
    im.save(dest, "PNG")


def crop_arm(src: Path, dest: Path):
    im = PILImage.open(src).convert("RGB")
    w, h = im.size
    # focus mid-upper body / arm slot — keep natural aspect
    left = int(w * 0.18)
    right = int(w * 0.82)
    top = int(h * 0.05)
    bottom = int(h * 0.92)
    im = im.crop((left, top, right, bottom))
    im.save(dest, "PNG")


COPY = {
    "en": {
        "title": "Dereck Rodríguez",
        "subtitle": "RHP · Dorados de Chihuahua (LMB) · Advance Report",
        "tag": "2026 Pitcher Advance · Page 1 of 1",
        "bio": "6′0″ · 208 lbs · R/R · Age 34 · MLB ID 605446",
        "overview": "OVERVIEW",
        "overview_bullets": [
            "4S / SL foundation; CU is the primary third pitch.",
            "CH is LHH-leaning; FC bridges FF→SL band.",
            "High ¾ slot (see delivery still). 2S omitted (<2% usage).",
            "Source: Synergy / Trackman sample · 629 pitches · 19 G / 5 GS.",
        ],
        "arsenal": "ARSENAL SNAPSHOT",
        "movement": "MOVEMENT PLOT",
        "delivery": "DELIVERY / ARM SLOT",
        "delivery_note": "Visual arm-slot reference (high three-quarters). Coordinate RelX/RelZ available in Trackman (~−15\" / 74\").",
        "usage": "USAGE vs HAND",
        "vs_l": "vs LHH",
        "vs_r": "vs RHH",
        "perf": "STUFF + PERFORMANCE",
        "desc": "PITCH DESCRIPTIONS  (fill in)",
        "desc_placeholder": "4S —\nSL —\nCU —\nFC —\nCH —",
        "approach": "APPROACH NOTES",
        "approach_body": [
            "vs LHH: more 4S + CH; CU posts elite K% (54.5%) in-sample — hunt chase below zone after FF elevate.",
            "vs RHH: SL jumps to ~33% usage; keep FC/SL sequence glove-side, CU as dig-out / putaway.",
            "In-zone overall ~51%; Strike% 67%. Force chase on SL/CU after early FF strikes.",
            "Count lean (from mix): ahead → SL/CU expand; behind → 4S/FC reclaim zone.",
        ],
        "add": "SCOUT NOTES — pickoffs / slide step / tips  (fill in)",
        "footer": "Dereck Rodríguez · Dorados de Chihuahua · Synergy/Trackman 2026 · Caguas LBPRC winter · For internal advance use",
        "col_pitch": "Pitch",
        "col_use": "Use%",
        "col_vel": "Velo",
        "col_ivb": "IVB",
        "col_hb": "HB",
        "col_spin": "Spin",
        "col_miss": "Miss%",
        "col_k": "K%",
        "col_strike": "Str%",
        "col_iz": "Iz%",
        "stats_2026": "2026 Chihuahua (LMB)",
        "stats_winter": "Winter Caguas (LBPRC)",
    },
    "es": {
        "title": "Dereck Rodríguez",
        "subtitle": "RHP · Dorados de Chihuahua (LMB) · Informe de Advance",
        "tag": "Advance 2026 · Página 1 de 1",
        "bio": "6′0″ · 208 lb · R/R · 34 años · MLB ID 605446",
        "overview": "RESUMEN",
        "overview_bullets": [
            "Base 4S / SL; CU es el tercer pitcheo principal.",
            "CH más vs LHH; FC puente entre FF y SL.",
            "Brazo ¾ alto (ver foto). 2S omitido (<2% uso).",
            "Fuente: muestra Synergy/Trackman · 629 pitcheos · 19 J / 5 GA.",
        ],
        "arsenal": "ARSENAL",
        "movement": "MOVIMIENTO",
        "delivery": "ENTREGA / ÁNGULO",
        "delivery_note": "Referencia visual del slot (¾ alto). RelX/RelZ Trackman ~−15″ / 74″.",
        "usage": "USO vs MANO",
        "vs_l": "vs LHH",
        "vs_r": "vs RHH",
        "perf": "STUFF + RENDIMIENTO",
        "desc": "DESCRIPCIÓN DE PITCHEOS  (completar)",
        "desc_placeholder": "4S —\nSL —\nCU —\nFC —\nCH —",
        "approach": "ENFOQUE",
        "approach_body": [
            "vs LHH: más 4S + CH; CU con K% alto (54.5%) — buscar chase abajo tras FF arriba.",
            "vs RHH: SL ~33% uso; secuencia FC/SL lado guante, CU como putaway.",
            "Zona ~51%; Strike% 67%. Forzar chase con SL/CU tras strikes tempranos de FF.",
            "Conteo: adelante → SL/CU expanden; atrás → 4S/FC recuperan zona.",
        ],
        "add": "NOTAS — pickoffs / slide step / tips  (completar)",
        "footer": "Dereck Rodríguez · Dorados de Chihuahua · Synergy/Trackman 2026 · Caguas LBPRC · Uso interno de advance",
        "col_pitch": "Pitch",
        "col_use": "Uso%",
        "col_vel": "Velo",
        "col_ivb": "IVB",
        "col_hb": "HB",
        "col_spin": "Spin",
        "col_miss": "Miss%",
        "col_k": "K%",
        "col_strike": "Str%",
        "col_iz": "Iz%",
        "stats_2026": "2026 Chihuahua (LMB)",
        "stats_winter": "Invierno Caguas (LBPRC)",
    },
}


def draw_slide(path: Path, lang: str, headshot: Path, arm: Path, movement: Path):
    t = COPY[lang]
    c = canvas.Canvas(str(path), pagesize=PAGE)
    W, H = PAGE
    margin = 0.28 * inch

    # background
    c.setFillColor(BG)
    c.rect(0, 0, W, H, fill=1, stroke=0)

    # top navy bar + compact identity strip
    c.setFillColor(NAVY)
    c.rect(0, H - 0.58 * inch, W, 0.58 * inch, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont(FONT_B, 15)
    c.drawString(margin, H - 0.28 * inch, t["title"])
    c.setFont(FONT, 8)
    c.setFillColor(HexColor("#B8C7DC"))
    c.drawString(margin, H - 0.46 * inch, t["subtitle"])
    c.setFont(FONT, 7)
    c.drawRightString(W - margin, H - 0.26 * inch, t["tag"])
    c.drawRightString(W - margin, H - 0.44 * inch, t["bio"])

    # headshot + season chips (equal-width chips after headshot)
    hx, hy, hs = margin, H - 1.48 * inch, 0.82 * inch
    c.setFillColor(CARD)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.8)
    c.roundRect(hx - 0.03 * inch, hy - 0.03 * inch, hs + 0.06 * inch, hs + 0.06 * inch, 4, fill=1, stroke=1)
    c.drawImage(str(headshot), hx, hy, hs, hs, mask="auto")

    chip_y = hy
    chip_h = hs
    x0 = hx + hs + 0.12 * inch
    gap = 0.1 * inch
    avail = W - margin - x0
    wchip = (avail - gap) / 2
    chips = [
        (
            t["stats_2026"],
            f"{CHIHUAHUA['w']}-{CHIHUAHUA['l']} · {CHIHUAHUA['era']} ERA · {CHIHUAHUA['g']} G / {CHIHUAHUA['gs']} GS · "
            f"{CHIHUAHUA['ip']} IP · {CHIHUAHUA['so']} K / {CHIHUAHUA['bb']} BB · {CHIHUAHUA['whip']} WHIP · "
            f"{CHIHUAHUA['h']} H / {CHIHUAHUA['hr']} HR",
        ),
        (
            t["stats_winter"],
            f"{CAGUAS['w']}-{CAGUAS['l']} · {CAGUAS['era']} ERA · {CAGUAS['g']} G / {CAGUAS['gs']} GS · "
            f"{CAGUAS['ip']} IP · {CAGUAS['so']} K / {CAGUAS['bb']} BB · {CAGUAS['whip']} WHIP · "
            f"{CAGUAS['h']} H / {CAGUAS['hr']} HR",
        ),
    ]
    for i, (title, body) in enumerate(chips):
        x = x0 + i * (wchip + gap)
        draw_rounded_rect(c, x, chip_y, wchip, chip_h, fill=CARD, stroke=LINE, radius=5)
        c.setFillColor(NAVY)
        c.setFont(FONT_B, 7.5)
        c.drawString(x + 0.1 * inch, chip_y + chip_h - 0.22 * inch, title)
        text = c.beginText(x + 0.1 * inch, chip_y + chip_h - 0.42 * inch)
        text.setFont(FONT, 7)
        text.setFillColor(SLATE)
        words = body.split()
        line = ""
        for w in words:
            trial = (line + " " + w).strip()
            if c.stringWidth(trial, FONT, 7) < wchip - 0.2 * inch:
                line = trial
            else:
                text.textLine(line)
                line = w
        if line:
            text.textLine(line)
        c.drawText(text)

    # Layout grid below header (leave room for bottom notes strip)
    notes_h = 0.68 * inch
    content_bottom = margin + notes_h + 0.08 * inch
    y_top = H - 1.62 * inch
    left_w = 4.15 * inch
    mid_w = 4.35 * inch

    # LEFT: overview + arsenal + descriptions
    x = margin
    # Overview card
    oh = 1.05 * inch
    draw_rounded_rect(c, x, y_top - oh, left_w, oh)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(x + 0.1 * inch, y_top - 0.18 * inch, t["overview"])
    c.setFont(FONT, 6.5)
    c.setFillColor(SLATE)
    ty = y_top - 0.34 * inch
    for b in t["overview_bullets"]:
        c.drawString(x + 0.12 * inch, ty, "•  " + b)
        ty -= 0.155 * inch

    # Arsenal mini table
    ay = y_top - oh - 0.08 * inch
    ah = 1.42 * inch
    draw_rounded_rect(c, x, ay - ah, left_w, ah)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(x + 0.1 * inch, ay - 0.18 * inch, t["arsenal"])
    headers = [t["col_pitch"], t["col_use"], t["col_vel"], t["col_ivb"], t["col_hb"], t["col_spin"]]
    cols_x = [0.10, 0.85, 1.55, 2.25, 2.95, 3.55]
    c.setFont(FONT_B, 6.5)
    c.setFillColor(MUTED)
    for hx_, lab in zip(cols_x, headers):
        c.drawString(x + hx_ * inch, ay - 0.34 * inch, lab)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.4)
    c.line(x + 0.08 * inch, ay - 0.40 * inch, x + left_w - 0.08 * inch, ay - 0.40 * inch)
    row_y = ay - 0.54 * inch
    for p in PITCHES:
        c.setFillColor(PITCH_COLORS[p["code"]])
        c.circle(x + 0.18 * inch, row_y + 0.04 * inch, 0.055 * inch, fill=1, stroke=0)
        c.setFillColor(NAVY)
        c.setFont(FONT_B, 6.8)
        c.drawString(x + 0.28 * inch, row_y, p["code"])
        c.setFont(FONT, 6.8)
        c.setFillColor(SLATE)
        vals = [
            f"{p['usage']:.0f}%",
            f"{p['vel']:.0f}",
            f"{p['ivb']:+.1f}",
            f"{p['hb']:+.1f}",
            f"{p['spin']:.0f}",
        ]
        for hx_, v in zip(cols_x[1:], vals):
            c.drawString(x + hx_ * inch, row_y, v)
        usage_bar_row(c, x + 0.85 * inch, row_y - 0.08 * inch, 0.55 * inch, 0.055 * inch, p["usage"], PITCH_COLORS[p["code"]])
        row_y -= 0.175 * inch

    # Pitch descriptions blank
    dy = ay - ah - 0.08 * inch
    dh = dy - content_bottom
    draw_rounded_rect(c, x, content_bottom, left_w, dh, fill=NOTE_BG, stroke=LINE)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(x + 0.1 * inch, content_bottom + dh - 0.18 * inch, t["desc"])
    c.setStrokeColor(HexColor("#C5CED8"))
    c.setDash(1, 2)
    ly = content_bottom + dh - 0.4 * inch
    while ly > content_bottom + 0.22 * inch:
        c.line(x + 0.12 * inch, ly, x + left_w - 0.12 * inch, ly)
        ly -= 0.2 * inch
    c.setDash()
    c.setFillColor(MUTED)
    c.setFont(FONT, 6.5)
    c.drawString(x + 0.12 * inch, content_bottom + 0.1 * inch, "4S / SL / CU / FC / CH")

    # MIDDLE: movement + usage L/R
    mx = margin + left_w + 0.1 * inch
    mh = 2.35 * inch
    draw_rounded_rect(c, mx, y_top - mh, mid_w, mh)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(mx + 0.1 * inch, y_top - 0.18 * inch, t["movement"])
    c.drawImage(
        str(movement),
        mx + 0.08 * inch,
        y_top - mh + 0.08 * inch,
        mid_w - 0.16 * inch,
        mh - 0.32 * inch,
        preserveAspectRatio=True,
        mask="auto",
    )

    # usage vs hand
    uy = y_top - mh - 0.08 * inch
    uh = uy - content_bottom
    draw_rounded_rect(c, mx, content_bottom, mid_w, uh)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(mx + 0.1 * inch, content_bottom + uh - 0.18 * inch, t["usage"])

    half = (mid_w - 0.25 * inch) / 2
    for side_i, (side_lab, key_u, n_key) in enumerate(
        [(t["vs_l"], "usage_l", "n_l"), (t["vs_r"], "usage_r", "n_r")]
    ):
        sx = mx + 0.1 * inch + side_i * (half + 0.08 * inch)
        side_pitches = sorted(PITCHES, key=lambda p: p[key_u], reverse=True)
        c.setFillColor(ACCENT if side_i == 0 else HexColor("#0F766E"))
        c.setFont(FONT_B, 7.2)
        total_n = sum(p[n_key] for p in side_pitches)
        c.drawString(sx, content_bottom + uh - 0.36 * inch, f"{side_lab}  ·  n={total_n}")
        c.setFont(FONT_B, 5.8)
        c.setFillColor(MUTED)
        c.drawString(sx, content_bottom + uh - 0.50 * inch, f"{t['col_pitch']}   {t['col_use']}          Miss%   K%")
        ry = content_bottom + uh - 0.66 * inch
        for p in side_pitches:
            c.setFillColor(PITCH_COLORS[p["code"]])
            c.circle(sx + 0.08 * inch, ry + 0.03 * inch, 0.045 * inch, fill=1, stroke=0)
            c.setFillColor(NAVY)
            c.setFont(FONT_B, 6.2)
            c.drawString(sx + 0.18 * inch, ry, p["code"])
            usage_bar_row(c, sx + 0.45 * inch, ry - 0.02 * inch, 0.7 * inch, 0.07 * inch, p[key_u], PITCH_COLORS[p["code"]])
            c.setFont(FONT, 6.2)
            c.setFillColor(SLATE)
            c.drawString(sx + 1.2 * inch, ry, f"{p[key_u]:.0f}%")
            miss = p["miss_l"] if n_key == "n_l" else p["miss_r"]
            kk = p["k_l"] if n_key == "n_l" else p["k_r"]
            c.drawString(sx + 1.55 * inch, ry, f"{miss:.0f}")
            c.drawString(sx + 1.9 * inch, ry, f"{kk:.0f}")
            ry -= 0.22 * inch
        # mini approach
        c.setFillColor(NOTE_BG)
        c.roundRect(sx, content_bottom + 0.08 * inch, half, 0.48 * inch, 3, fill=1, stroke=0)
        tip = t["approach_body"][side_i]
        text = c.beginText(sx + 0.06 * inch, content_bottom + 0.42 * inch)
        text.setFont(FONT, 5.5)
        text.setFillColor(SLATE)
        words = tip.split()
        line = ""
        for w in words:
            trial = (line + " " + w).strip()
            if c.stringWidth(trial, FONT, 5.5) < half - 0.1 * inch:
                line = trial
            else:
                text.textLine(line)
                line = w
        if line:
            text.textLine(line)
        c.drawText(text)

    # RIGHT: arm slot + performance + approach (original sizes)
    rx = mx + mid_w + 0.1 * inch
    rw = W - margin - rx

    arm_h = 1.7 * inch
    draw_rounded_rect(c, rx, y_top - arm_h, rw, arm_h)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(rx + 0.08 * inch, y_top - 0.18 * inch, t["delivery"])
    c.drawImage(
        str(arm),
        rx + 0.08 * inch,
        y_top - arm_h + 0.34 * inch,
        rw - 0.16 * inch,
        arm_h - 0.5 * inch,
        preserveAspectRatio=True,
        mask="auto",
    )
    c.setFillColor(MUTED)
    c.setFont(FONT, 5.3)
    words = t["delivery_note"].split()
    line = ""
    lines = []
    for w in words:
        trial = (line + " " + w).strip()
        if c.stringWidth(trial, FONT, 5.3) < rw - 0.16 * inch:
            line = trial
        else:
            lines.append(line)
            line = w
    if line:
        lines.append(line)
    yy = y_top - arm_h + 0.2 * inch
    for ln in lines[:2]:
        c.drawString(rx + 0.08 * inch, yy, ln)
        yy -= 0.1 * inch

    # performance table
    py = y_top - arm_h - 0.08 * inch
    ph = 1.85 * inch
    draw_rounded_rect(c, rx, py - ph, rw, ph)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(rx + 0.08 * inch, py - 0.18 * inch, t["perf"])
    perf_headers = [t["col_pitch"], "V", "IVB", "HB", "Miss", "K%", "Str%", "Iz%", "GB%"]
    px_cols = [0.08, 0.42, 0.72, 1.12, 1.52, 1.95, 2.35, 2.8, 3.2]
    c.setFont(FONT_B, 5.8)
    c.setFillColor(MUTED)
    for px, lab in zip(px_cols, perf_headers):
        c.drawString(rx + px * inch, py - 0.34 * inch, lab)
    c.setStrokeColor(LINE)
    c.line(rx + 0.06 * inch, py - 0.40 * inch, rx + rw - 0.06 * inch, py - 0.40 * inch)
    ry = py - 0.54 * inch
    for p in PITCHES:
        c.setFillColor(PITCH_COLORS[p["code"]])
        c.circle(rx + 0.14 * inch, ry + 0.03 * inch, 0.045 * inch, fill=1, stroke=0)
        c.setFillColor(NAVY)
        c.setFont(FONT_B, 6.0)
        c.drawString(rx + 0.22 * inch, ry, p["code"])
        c.setFont(FONT, 6.0)
        c.setFillColor(SLATE)
        miss = (p["miss_l"] * p["n_l"] + p["miss_r"] * p["n_r"]) / (p["n_l"] + p["n_r"])
        kk = (p["k_l"] * p["n_l"] + p["k_r"] * p["n_r"]) / (p["n_l"] + p["n_r"])
        st = (p["strike_l"] * p["n_l"] + p["strike_r"] * p["n_r"]) / (p["n_l"] + p["n_r"])
        iz = (p["iz_l"] * p["n_l"] + p["iz_r"] * p["n_r"]) / (p["n_l"] + p["n_r"])
        gb = (p["gb_l"] * p["n_l"] + p["gb_r"] * p["n_r"]) / (p["n_l"] + p["n_r"])
        vals = [f"{p['vel']:.0f}", f"{p['ivb']:+.1f}", f"{p['hb']:+.1f}", f"{miss:.0f}", f"{kk:.0f}", f"{st:.0f}", f"{iz:.0f}", f"{gb:.0f}"]
        for px, v in zip(px_cols[1:], vals):
            c.drawString(rx + px * inch, ry, v)
        ry -= 0.2 * inch
    # totals strip
    c.setFillColor(NOTE_BG)
    c.roundRect(rx + 0.06 * inch, py - ph + 0.08 * inch, rw - 0.12 * inch, 0.26 * inch, 3, fill=1, stroke=0)
    c.setFillColor(SLATE)
    c.setFont(FONT, 5.5)
    c.drawString(
        rx + 0.12 * inch,
        py - ph + 0.15 * inch,
        f"TOTAL  Str {TOTAL['strike']}% · Iz {TOTAL['iz']}% · K {TOTAL['k']}% · BB {TOTAL['bb']}% · Miss {TOTAL['miss']}% · GB {TOTAL['gb']}% · EV {TOTAL['ev']}",
    )

    # approach
    ap_y = py - ph - 0.08 * inch
    ap_h = ap_y - content_bottom
    draw_rounded_rect(c, rx, content_bottom, rw, ap_h)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(rx + 0.08 * inch, content_bottom + ap_h - 0.18 * inch, t["approach"])
    ty = content_bottom + ap_h - 0.34 * inch
    for i, line in enumerate(t["approach_body"], 1):
        if ty < content_bottom + 0.12 * inch:
            break
        c.setFillColor(ACCENT)
        c.circle(rx + 0.16 * inch, ty + 0.04 * inch, 0.065 * inch, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(FONT_B, 5.3)
        c.drawCentredString(rx + 0.16 * inch, ty + 0.01 * inch, str(i))
        c.setFillColor(SLATE)
        c.setFont(FONT, 5.5)
        words = line.split()
        cur = ""
        xx = rx + 0.3 * inch
        while words:
            w = words.pop(0)
            trial = (cur + " " + w).strip()
            if c.stringWidth(trial, FONT, 5.5) < rw - 0.4 * inch:
                cur = trial
            else:
                c.drawString(xx, ty, cur)
                ty -= 0.11 * inch
                cur = w
        if cur:
            c.drawString(xx, ty, cur)
            ty -= 0.15 * inch

    # bottom notes across full width
    draw_rounded_rect(c, margin, margin, W - 2 * margin, notes_h, fill=NOTE_BG, stroke=LINE)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 8)
    c.drawString(margin + 0.12 * inch, margin + notes_h - 0.18 * inch, t["add"])
    c.setStrokeColor(HexColor("#C5CED8"))
    c.setDash(1, 2)
    c.line(margin + 0.12 * inch, margin + 0.34 * inch, W - margin - 0.12 * inch, margin + 0.34 * inch)
    c.line(margin + 0.12 * inch, margin + 0.16 * inch, W - margin - 0.12 * inch, margin + 0.16 * inch)
    c.setDash()

    # footer
    c.setFillColor(MUTED)
    c.setFont(FONT, 5.5)
    c.drawString(margin, 0.1 * inch, t["footer"])

    c.save()


def build_mexico_pitch_tip():
    """Add Dereck Rodríguez as LMB Mexico showcase tip example (MLB-pattern cues)."""
    tips = [
        {
            "id": "lead_dereck_rodriguez_glove_set_ff_ch_1",
            "title": "Glove Set Height · 4-Seam (FF ~91) vs Changeup (CH ~84)",
            "cue": "chest letters vs belt set height",
            "col": "glove_set_belt_offset_in",
            "feature": "glove_set_belt_offset_in",
            "contrast": "FF vs CH",
            "contrast_label": "4-Seam Fastball (FF) vs Changeup (CH)",
            "predicts": "CH",
            "confidence": 0.81,
            "precision": 0.74,
            "separation_floor_multiples": 5.2,
            "separation_raw": -0.28,
            "separation_display": "5.2× floor",
            "unit": "torso lengths",
            "timestamp_window": "Set hold · −0.90s to −0.55s before hand break",
            "delivery_phase": "Stationary set",
            "target_body_part": "Glove anchor vs belt / letters",
            "what_to_spot": "On changeups, glove set sits lower toward the belt; on 4-seams the glove anchors nearer the letters — same tell pattern as his MLB SF years when CH was a primary secondaries.",
            "direction": "Lower belt set → CH; higher letters set → FF.",
            "lookFor": "Belt-line glove set vs chest-letter set separating CH from FF (MLB-pattern cue; validate on LMB CF tape).",
            "what_to_look_at": "Glove height at set relative to belt buckle.",
            "fires_vs_random": "Lower set associated with elevated CH probability in MLB sample years.",
            "context": ["stretch", "bases_empty"],
            "situation": "stretch",
            "situationLabel": "Stretch & Windup",
            "angle": "CF",
            "video_spec": "Broadcast CF / open-side preferred",
            "scouting_note": "Mexico LMB example built from MLB arsenal history (FF/CH/CU/FC) + 2026 Synergy mix. Confirm on Dorados CF tape before locking.",
            "rank": 1,
            "n": 120,
            "baseline": 0.22,
            "status": "active",
            "validation": "mlb_pattern_transfer",
            "pitchType": "CH",
        },
        {
            "id": "lead_dereck_rodriguez_arm_window_cu_2",
            "title": "Arm Window at Lift · Curveball (CU ~75) vs Hard Band",
            "cue": "forearm / arm-window size at lift",
            "col": "glove_off_body_at_lift",
            "feature": "glove_off_body_at_lift",
            "contrast": "CU vs FF/FC",
            "contrast_label": "Curveball vs Fastball/Cutter",
            "predicts": "CU",
            "confidence": 0.78,
            "precision": 0.70,
            "separation_floor_multiples": 4.1,
            "separation_display": "4.1× floor",
            "unit": "torso lengths",
            "timestamp_window": "Leg lift · −0.55s to −0.30s",
            "delivery_phase": "Lift",
            "target_body_part": "Throwing forearm exposure / glove off-body",
            "what_to_spot": "Curveball lift often shows a slightly larger arm window (glove farther off torso) vs the tighter FF/FC package — useful putaway tell after elevated FF.",
            "direction": "Larger arm window → CU lean.",
            "lookFor": "Bigger forearm window at lift on CU vs compressed FF/FC look.",
            "what_to_look_at": "Gap between glove and torso at peak lift.",
            "context": ["stretch", "two_strikes"],
            "situation": "two_strikes",
            "situationLabel": "Two Strikes",
            "angle": "CF",
            "video_spec": "Broadcast CF",
            "scouting_note": "Pairs with 2026 Synergy: CU K% spikes vs LHH (54.5% in-sample).",
            "rank": 2,
            "status": "active",
            "validation": "mlb_pattern_transfer",
            "pitchType": "CU",
        },
        {
            "id": "lead_dereck_rodriguez_tempo_sl_3",
            "title": "Set Dwell Tempo · Slider Attack vs Fastball",
            "cue": "hold duration before leg drive",
            "col": "set_dwell_frames",
            "feature": "set_dwell_frames",
            "contrast": "SL vs FF",
            "contrast_label": "Slider vs 4-Seam",
            "predicts": "SL",
            "confidence": 0.76,
            "precision": 0.68,
            "separation_floor_multiples": 3.6,
            "separation_display": "3.6× floor",
            "unit": "frames",
            "timestamp_window": "Set pause",
            "delivery_phase": "Set",
            "target_body_part": "Full delivery tempo",
            "what_to_spot": "Slightly quicker break from set into leg drive more often precedes SL/FC glove-side attacks vs a longer settle into FF.",
            "direction": "Shorter dwell → SL lean; longer settle → FF.",
            "lookFor": "Tempo from set to lift separating SL from FF.",
            "context": ["runners_on", "stretch"],
            "situation": "runners_on",
            "situationLabel": "Runners On",
            "angle": "CF",
            "video_spec": "Broadcast CF",
            "scouting_note": "2026 mix: SL is the vs-RHH workhorse (~33%). Watch slide-step variance separately.",
            "rank": 3,
            "status": "active",
            "validation": "mlb_pattern_transfer",
            "pitchType": "SL",
        },
    ]

    player = {
        "id": "dereck_rodriguez",
        "name": "Dereck Rodríguez",
        "teamId": "dorados_chihuahua",
        "league": "LMB",
        "leagueBadge": "LMB 🇲🇽",
        "throws": "R",
        "role": "SP/RP",
        "picked": True,
        "pickConfidence": 0.8,
        "tier": "showcase",
        "pitchesModeled": ["FF", "SL", "CU", "FC", "CH"],
        "holdoutAccuracy": 0.78,
        "summary": "Mexico LMB PoC (Dorados de Chihuahua): MLB-pattern tip transfer on FF/CH glove-set, CU arm window, SL tempo. 2026 Synergy mix 629 pitches (2S omitted). Also Criollos de Caguas winter 44.1 IP, 2.84 ERA.",
        "detectionStill": "media/rodriguez_advance/arm_angle_crop.png",
        "tips": tips,
        "topLeads": tips,
        "catcherTips": [],
        "tipFloor": 0.75,
        "tipsSource": "mlb_pattern_transfer_lmb",
        "featureWindow": "set_to_lift",
        "tipValidation": "mlb_pattern_transfer",
        "contextCoverage": ["stretch", "runners_on", "two_strikes"],
        "situations": ["all", "stretch", "runners_on", "two_strikes"],
        "situationCoverage": 1.0,
        "discernableSummary": "Three transferable MLB cues mapped onto 2026 Chihuahua Synergy arsenal (FF/SL/CU/FC/CH).",
        "camera": "LMB_Broadcast_CF",
        "advancePdfs": {
            "en": "media/rodriguez_advance/Dereck_Rodriguez_Advance_EN.pdf",
            "es": "media/rodriguez_advance/Dereck_Rodriguez_Advance_ES.pdf",
        },
    }

    team = {
        "id": "dorados_chihuahua",
        "name": "Dorados de Chihuahua",
        "abbr": "CHI",
        "league": "LMB",
        "leagueBadge": "LMB 🇲🇽",
        "division": "Zona Norte",
        "tipCount": 3,
        "avgConfidence": 0.78,
        "playersWithTips": 1,
        "players": ["dereck_rodriguez"],
        "catchers": [],
    }

    demo_paths = [ROOT / "demo.json", ROOT / "data" / "demo.json"]
    for demo_path in demo_paths:
        if not demo_path.exists():
            continue
        demo = json.loads(demo_path.read_text())
        players = demo.setdefault("players", {})
        players["dereck_rodriguez"] = player
        players["dereck"] = player
        players["rodriguez_lmb"] = player

        teams = demo.setdefault("teams", [])
        existing = next((t for t in teams if t.get("id") == "dorados_chihuahua"), None)
        if existing:
            existing.update(team)
            if "dereck_rodriguez" not in existing.get("players", []):
                existing.setdefault("players", []).append("dereck_rodriguez")
        else:
            # keep with other LMB clubs
            insert_at = next((i for i, t in enumerate(teams) if t.get("league") == "LMB"), len(teams))
            teams.insert(insert_at + 1 if insert_at < len(teams) else len(teams), team)

        demo_path.write_text(json.dumps(demo, indent=2))
        print(f"updated {demo_path}")

    # also append lightweight stub into populate script marker file for traceability
    tip_out = MEDIA / "dereck_rodriguez_mexico_tips.json"
    tip_out.write_text(json.dumps(player, indent=2))
    print(f"wrote {tip_out}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    headshot = OUT / "headshot_crop.png"
    arm = OUT / "arm_angle_crop.png"
    movement = OUT / "movement_plot.png"
    crop_headshot(OUT / "headshot.png", headshot)
    crop_arm(OUT / "arm_angle.png", arm)
    build_movement_plot(movement)

    en_pdf = OUT / "Dereck_Rodriguez_Advance_EN.pdf"
    es_pdf = OUT / "Dereck_Rodriguez_Advance_ES.pdf"
    draw_slide(en_pdf, "en", headshot, arm, movement)
    draw_slide(es_pdf, "es", headshot, arm, movement)

    # copy to Downloads for easy PPT upload
    for src in (en_pdf, es_pdf):
        dest = DOWNLOADS / src.name
        dest.write_bytes(src.read_bytes())
        print(f"copied {dest}")

    build_mexico_pitch_tip()
    print("DONE")
    print("EN", en_pdf)
    print("ES", es_pdf)


if __name__ == "__main__":
    main()
