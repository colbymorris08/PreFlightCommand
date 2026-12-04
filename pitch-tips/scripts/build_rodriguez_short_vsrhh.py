#!/usr/bin/env python3
"""Short Dereck Rodríguez advance — vs RHH only.

Layout: name/headshot · heat-map paste box · movement plot ·
pitch-shape notes · usage vs RHH (overall / 0-0 / 2-strike).
"""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")

from reportlab.lib.colors import HexColor, white
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "media" / "rodriguez_advance"
DESKTOP = Path.home() / "Desktop"
OUT_PDF = DESKTOP / "Dereck_Rodriguez_Advance.pdf"

_spec = importlib.util.spec_from_file_location(
    "rodriguez_advance", ROOT / "scripts" / "build_rodriguez_advance.py"
)
adv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(adv)

PITCHES = adv.PITCHES
PAGE = (11 * inch, 8.5 * inch)  # landscape letter — compact

NAVY = HexColor("#0B1F33")
SLATE = HexColor("#4A5568")
MUTED = HexColor("#6B7280")
LINE = HexColor("#D6DCE3")
BG = HexColor("#F7F9FB")
CARD = HexColor("#FFFFFF")
NOTE_BG = HexColor("#EEF2F6")
ACCENT = HexColor("#1F6FEB")

PITCH_COLORS = {
    "4S": HexColor("#C0392B"),
    "FC": HexColor("#8E44AD"),
    "SL": HexColor("#2980B9"),
    "CU": HexColor("#16A085"),
    "CH": HexColor("#27AE60"),
}

# Overall vs RHH (omit 2S). Sorted high→low by usage.
USAGE_R = [
    ("4S", 33.4),
    ("SL", 32.9),
    ("CU", 19.0),
    ("FC", 8.1),
    ("CH", 4.6),
]

# From Synergy count splits vs Righty (omit 2S / Split)
USAGE_R_00 = [
    ("SL", 37.3),
    ("4S", 28.4),
    ("CU", 15.7),
    ("FC", 14.7),
    ("CH", 0.0),
]
USAGE_R_2K = [
    ("4S", 41.2),
    ("CU", 25.5),
    ("SL", 17.2),
    ("CH", 10.3),
    ("FC", 4.9),
]

SHAPE_NOTES = [
    "4S — ~89 mph · IVB +13.8″ · HB −4.6″ · ~2256 rpm · ride / glove-side; primary vs RHH.",
    "SL — ~86 mph · IVB +5.5″ · HB +4.5″ · ~2317 rpm · glove-side cutter-slider; #1 0–0 pitch vs R.",
    "CU — ~76 mph · IVB −11.0″ · HB +9.1″ · ~2487 rpm · big drop; jumps in 2-strike mix (~26%).",
    "FC — ~88 mph · IVB +11.3″ · HB +0.8″ · bridges FF→SL; more common first pitch than putaway.",
    "CH — ~82 mph · IVB +8.7″ · HB −6.9″ · low usage vs RHH overall; shows more with 2 strikes.",
]


def register_fonts():
    arial = "/System/Library/Fonts/Supplemental/Arial.ttf"
    arial_bold = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
    if Path(arial).exists():
        pdfmetrics.registerFont(TTFont("GSSans", arial))
        pdfmetrics.registerFont(TTFont("GSSans-Bold", arial_bold))
        return "GSSans", "GSSans-Bold"
    return "Helvetica", "Helvetica-Bold"


FONT, FONT_B = register_fonts()


def card(c, x, y, w, h, fill=CARD):
    c.setFillColor(fill)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.7)
    c.roundRect(x, y, w, h, 5, fill=1, stroke=1)


def usage_table(c, x, y, w, h, title, rows):
    card(c, x, y, w, h)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 9)
    c.drawString(x + 0.1 * inch, y + h - 0.22 * inch, title)
    c.setFont(FONT_B, 7)
    c.setFillColor(MUTED)
    c.drawString(x + 0.12 * inch, y + h - 0.42 * inch, "Pitch")
    c.drawString(x + 0.85 * inch, y + h - 0.42 * inch, "Use%")
    c.setStrokeColor(LINE)
    c.setLineWidth(0.4)
    c.line(x + 0.08 * inch, y + h - 0.48 * inch, x + w - 0.08 * inch, y + h - 0.48 * inch)
    ry = y + h - 0.66 * inch
    for code, pct in rows:
        if pct <= 0:
            continue
        c.setFillColor(PITCH_COLORS[code])
        c.circle(x + 0.18 * inch, ry + 0.04 * inch, 0.055 * inch, fill=1, stroke=0)
        c.setFillColor(NAVY)
        c.setFont(FONT_B, 8)
        c.drawString(x + 0.28 * inch, ry, code)
        # bar
        bar_w = 1.15 * inch
        c.setFillColor(HexColor("#E8EEF4"))
        c.rect(x + 0.85 * inch, ry - 0.02 * inch, bar_w, 0.1 * inch, fill=1, stroke=0)
        c.setFillColor(PITCH_COLORS[code])
        c.rect(x + 0.85 * inch, ry - 0.02 * inch, bar_w * min(pct, 100) / 100.0, 0.1 * inch, fill=1, stroke=0)
        c.setFillColor(SLATE)
        c.setFont(FONT, 8)
        c.drawRightString(x + w - 0.12 * inch, ry, f"{pct:.0f}%")
        ry -= 0.28 * inch


def build():
    MEDIA.mkdir(parents=True, exist_ok=True)
    headshot = MEDIA / "headshot_crop.png"
    movement = MEDIA / "movement_plot.png"
    if not headshot.exists():
        adv.crop_headshot(MEDIA / "headshot.png", headshot)
    adv.build_movement_plot(movement)

    c = canvas.Canvas(str(OUT_PDF), pagesize=PAGE)
    W, H = PAGE
    m = 0.35 * inch

    # background
    c.setFillColor(BG)
    c.rect(0, 0, W, H, fill=1, stroke=0)

    # header
    c.setFillColor(NAVY)
    c.rect(0, H - 0.72 * inch, W, 0.72 * inch, fill=1, stroke=0)
    hs = 0.95 * inch
    hx, hy = m, H - 0.62 * inch - 0.55 * inch
    # headshot overlapping header band
    c.setFillColor(CARD)
    c.roundRect(hx - 0.03 * inch, hy - 0.03 * inch, hs + 0.06 * inch, hs + 0.06 * inch, 4, fill=1, stroke=0)
    c.drawImage(str(headshot), hx, hy, hs, hs, mask="auto")

    c.setFillColor(white)
    c.setFont(FONT_B, 18)
    c.drawString(hx + hs + 0.15 * inch, H - 0.32 * inch, "Dereck Rodríguez")
    c.setFont(FONT, 9)
    c.setFillColor(HexColor("#B8C7DC"))
    c.drawString(hx + hs + 0.15 * inch, H - 0.52 * inch, "RHP · Dorados de Chihuahua (LMB) · Short Advance · vs RHH")
    c.setFont(FONT, 8)
    c.drawRightString(W - m, H - 0.28 * inch, "2026 Synergy / Trackman")
    c.drawRightString(W - m, H - 0.48 * inch, "6′0″ · 208 lbs · R/R · MLB ID 605446")

    # content top below identity
    y_top = hy - 0.14 * inch
    gap = 0.12 * inch
    col_w = (W - 2 * m - 2 * gap) / 3

    # LEFT: square heat-map paste box
    heat = col_w
    card(c, m, y_top - heat, heat, heat, fill=NOTE_BG)
    c.setStrokeColor(HexColor("#94A3B8"))
    c.setDash(2, 2)
    c.setLineWidth(1)
    inset = 0.18 * inch
    c.rect(m + inset, y_top - heat + inset, heat - 2 * inset, heat - 2 * inset, fill=0, stroke=1)
    c.setDash()
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 10)
    c.drawCentredString(m + heat / 2, y_top - 0.28 * inch, "HEAT MAP")
    c.setFillColor(MUTED)
    c.setFont(FONT, 8)
    c.drawCentredString(m + heat / 2, y_top - heat / 2, "Paste square heat map here")
    c.drawCentredString(m + heat / 2, y_top - heat / 2 - 0.18 * inch, "(vs RHH)")

    # MIDDLE: movement plot
    mx = m + heat + gap
    card(c, mx, y_top - heat, col_w, heat)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 9)
    c.drawString(mx + 0.1 * inch, y_top - 0.22 * inch, "MOVEMENT · HB × IVB")
    c.drawImage(
        str(movement),
        mx + 0.1 * inch,
        y_top - heat + 0.1 * inch,
        col_w - 0.2 * inch,
        heat - 0.38 * inch,
        preserveAspectRatio=True,
        mask="auto",
    )

    # RIGHT: pitch shape notes
    rx = mx + col_w + gap
    card(c, rx, y_top - heat, col_w, heat)
    c.setFillColor(NAVY)
    c.setFont(FONT_B, 9)
    c.drawString(rx + 0.1 * inch, y_top - 0.22 * inch, "PITCH SHAPES")
    ty = y_top - 0.42 * inch
    for note in SHAPE_NOTES:
        code = note.split("—")[0].strip()
        c.setFillColor(PITCH_COLORS.get(code, NAVY))
        c.circle(rx + 0.18 * inch, ty + 0.04 * inch, 0.055 * inch, fill=1, stroke=0)
        c.setFillColor(SLATE)
        c.setFont(FONT, 6.5)
        # wrap
        words = note.split()
        line = ""
        xx = rx + 0.3 * inch
        max_w = col_w - 0.42 * inch
        first = True
        for w in words:
            trial = (line + " " + w).strip()
            if c.stringWidth(trial, FONT, 6.5) < max_w:
                line = trial
            else:
                if first:
                    c.setFont(FONT_B, 6.5) if False else None
                c.drawString(xx, ty, line)
                ty -= 0.13 * inch
                line = w
                first = False
        if line:
            c.drawString(xx, ty, line)
            ty -= 0.22 * inch

    # BOTTOM: three usage panels vs RHH
    uy = 0.35 * inch
    uh = y_top - heat - gap - uy
    uw = (W - 2 * m - 2 * gap) / 3
    usage_table(c, m, uy, uw, uh, "USAGE vs RHH · Overall", USAGE_R)
    usage_table(c, m + uw + gap, uy, uw, uh, "USAGE vs RHH · 0–0", USAGE_R_00)
    usage_table(c, m + 2 * (uw + gap), uy, uw, uh, "USAGE vs RHH · 2 Strikes", USAGE_R_2K)

    # footer
    c.setFillColor(MUTED)
    c.setFont(FONT, 6)
    c.drawString(m, 0.14 * inch, "Dereck Rodríguez · vs RHH short advance · 2S omitted · Synergy/Trackman 2026 · paste heat map in left box")

    c.save()
    # also copy into media folder
    media_copy = MEDIA / "Dereck_Rodriguez_Advance_Short_vsRHH.pdf"
    media_copy.write_bytes(OUT_PDF.read_bytes())
    print(f"wrote {OUT_PDF}")
    print(f"wrote {media_copy}")


if __name__ == "__main__":
    build()
