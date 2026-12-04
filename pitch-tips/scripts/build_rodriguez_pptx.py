#!/usr/bin/env python3
"""Build editable Dereck Rodríguez advance PPTX (EN/ES).

PowerPoint uses TOP-LEFT origin (unlike the PDF builder).
Layout is a strict non-overlapping 16:9 grid with a vertical delivery frame.
Font: Arial. Size: 13.333" × 7.5".
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from lxml import etree
from PIL import Image as PILImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "media" / "rodriguez_advance"
DOWNLOADS = Path.home() / "Downloads"

_spec = importlib.util.spec_from_file_location(
    "rodriguez_advance", ROOT / "scripts" / "build_rodriguez_advance.py"
)
adv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(adv)

PITCHES = adv.PITCHES
TOTAL = adv.TOTAL
CAGUAS = adv.CAGUAS
CHIHUAHUA = adv.CHIHUAHUA
COPY = adv.COPY

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
FONT = "Arial"

NAVY = RGBColor(0x0B, 0x1F, 0x33)
SLATE = RGBColor(0x4A, 0x55, 0x68)
MUTED = RGBColor(0x6B, 0x72, 0x80)
LINE = RGBColor(0xD6, 0xDC, 0xE3)
BG = RGBColor(0xF7, 0xF9, 0xFB)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
ACCENT = RGBColor(0x1F, 0x6F, 0xEB)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
NOTE_BG = RGBColor(0xEE, 0xF2, 0xF6)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT = RGBColor(0xB8, 0xC7, 0xDC)

PITCH_RGB = {
    "4S": RGBColor(0xC0, 0x39, 0x2B),
    "FC": RGBColor(0x8E, 0x44, 0xAD),
    "SL": RGBColor(0x29, 0x80, 0xB9),
    "CU": RGBColor(0x16, 0xA0, 0x85),
    "CH": RGBColor(0x27, 0xAE, 0x60),
}


def _fill(shape, color: RGBColor):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color


def _line(shape, color: RGBColor = LINE, pt: float = 0.75):
    shape.line.color.rgb = color
    shape.line.width = Pt(pt)


def _no_line(shape):
    shape.line.fill.background()


def _font(run, *, size=10, bold=False, color=SLATE, name=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", name)


def _set_margins(tf, m=0.04):
    tf.margin_left = Inches(m)
    tf.margin_right = Inches(m)
    tf.margin_top = Inches(m * 0.5)
    tf.margin_bottom = Inches(m * 0.4)
    tf.word_wrap = True


def add_rect(slide, left, top, width, height, fill=CARD, line=LINE, rounded=True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, left, top, width, height)
    _fill(sh, fill)
    if line is None:
        _no_line(sh)
    else:
        _line(sh, line)
    if rounded:
        try:
            sh.adjustments[0] = 0.06
        except Exception:
            pass
    return sh


def add_tb(slide, left, top, width, height, text="", *, size=10, bold=False, color=SLATE, align=PP_ALIGN.LEFT):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    _set_margins(tf, 0.03)
    tf.word_wrap = True
    try:
        tf.vertical_anchor = MSO_ANCHOR.TOP
    except Exception:
        pass
    p = tf.paragraphs[0]
    p.alignment = align
    if text:
        p.text = text
        _font(p.runs[0], size=size, bold=bold, color=color)
    return box, tf


def add_multiline(slide, left, top, width, height, lines, *, size=8, color=SLATE, spacing=3):
    box, tf = add_tb(slide, left, top, width, height, "", size=size, color=color)
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(spacing)
        if p.runs:
            _font(p.runs[0], size=size, color=color)
    return box


def set_cell(cell, text, *, size=8, bold=False, color=SLATE):
    tf = cell.text_frame
    tf.clear()
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = str(text)
    _font(run, size=size, bold=bold, color=color)
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.012)
    tf.margin_bottom = Inches(0.012)


def add_picture_cover(slide, path, left, top, width, height):
    """Fill a rectangle with a picture without stretching (fit + center)."""
    with PILImage.open(path) as im:
        iw, ih = im.size
    aspect = iw / float(ih)
    box_w = float(width)
    box_h = float(height)
    box_aspect = box_w / box_h
    if aspect >= box_aspect:
        w = int(box_w)
        h = int(box_w / aspect)
    else:
        h = int(box_h)
        w = int(box_h * aspect)
    x = int(float(left) + (box_w - w) / 2)
    y = int(float(top) + (box_h - h) / 2)
    return slide.shapes.add_picture(str(path), Emu(x), Emu(y), Emu(w), Emu(h))


def crop_delivery_vertical(src: Path, dest: Path):
    """Portrait crop for the vertical delivery frame."""
    im = PILImage.open(src).convert("RGB")
    w, h = im.size
    # target ~ 3:4 portrait (w/h = 0.75)
    target = 0.75
    cur = w / h
    if cur > target:
        new_w = int(h * target)
        left = (w - new_w) // 2
        im = im.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target)
        top = max(0, int((h - new_h) * 0.12))
        im = im.crop((0, top, w, min(h, top + new_h)))
    im.save(dest, "PNG")


def season_line(s):
    return (
        f"{s['w']}-{s['l']} · {s['era']} ERA · {s['g']} G / {s['gs']} GS · "
        f"{s['ip']} IP · {s['so']} K / {s['bb']} BB · {s['whip']} WHIP · "
        f"{s['h']} H / {s['hr']} HR"
    )


def build_slide(prs: Presentation, lang: str, headshot: Path, arm: Path, movement: Path):
    t = COPY[lang]
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    # Background
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    _fill(bg, BG)
    _no_line(bg)

    # ---- Fixed vertical bands (top → bottom) ----
    m = Inches(0.22)
    header_h = Inches(0.50)
    id_top = header_h + Inches(0.06)          # ~0.56
    id_h = Inches(0.78)
    content_top = id_top + id_h + Inches(0.08)  # ~1.42
    notes_h = Inches(0.58)
    notes_top = SLIDE_H - m - notes_h         # bottom band
    content_bottom = notes_top - Inches(0.08)
    content_h = content_bottom - content_top

    gap = Inches(0.08)
    left_w = Inches(4.05)
    mid_w = Inches(4.25)
    right_w = SLIDE_W - 2 * m - left_w - mid_w - 2 * gap
    lx = m
    mx = lx + left_w + gap
    rx = mx + mid_w + gap

    # ---- Header ----
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, header_h)
    _fill(bar, NAVY)
    _no_line(bar)
    add_tb(slide, m, Inches(0.06), Inches(7.2), Inches(0.24), t["title"], size=15, bold=True, color=WHITE)
    add_tb(slide, m, Inches(0.28), Inches(7.2), Inches(0.18), t["subtitle"], size=8, color=LIGHT)
    add_tb(slide, Inches(9.0), Inches(0.06), Inches(4.1), Inches(0.18), t["tag"], size=8, color=LIGHT, align=PP_ALIGN.RIGHT)
    add_tb(slide, Inches(9.0), Inches(0.26), Inches(4.1), Inches(0.18), t["bio"], size=8, color=LIGHT, align=PP_ALIGN.RIGHT)

    # ---- Identity row ----
    hs = id_h
    add_rect(slide, lx, id_top, hs, hs, fill=CARD, line=LINE, rounded=False)
    slide.shapes.add_picture(str(headshot), lx, id_top, hs, hs)

    chip_x = lx + hs + gap
    chip_w = (SLIDE_W - m - chip_x - gap) / 2
    for i, (title, body) in enumerate(
        [(t["stats_2026"], season_line(CHIHUAHUA)), (t["stats_winter"], season_line(CAGUAS))]
    ):
        x = chip_x + i * (chip_w + gap)
        add_rect(slide, x, id_top, chip_w, id_h)
        add_tb(slide, x + Inches(0.08), id_top + Inches(0.06), chip_w - Inches(0.16), Inches(0.2), title, size=9, bold=True, color=NAVY)
        add_tb(slide, x + Inches(0.08), id_top + Inches(0.28), chip_w - Inches(0.16), id_h - Inches(0.34), body, size=8, color=SLATE)

    # ---- LEFT column ----
    oh = Inches(1.00)
    add_rect(slide, lx, content_top, left_w, oh)
    add_tb(slide, lx + Inches(0.08), content_top + Inches(0.04), left_w - Inches(0.16), Inches(0.18), t["overview"], size=9, bold=True, color=NAVY)
    add_multiline(
        slide,
        lx + Inches(0.08),
        content_top + Inches(0.24),
        left_w - Inches(0.16),
        oh - Inches(0.28),
        [f"• {b}" for b in t["overview_bullets"]],
        size=8,
        color=SLATE,
        spacing=2,
    )

    ay = content_top + oh + gap
    ah = Inches(1.55)
    add_rect(slide, lx, ay, left_w, ah)
    add_tb(slide, lx + Inches(0.08), ay + Inches(0.04), left_w - Inches(0.16), Inches(0.18), t["arsenal"], size=9, bold=True, color=NAVY)
    table = slide.shapes.add_table(1 + len(PITCHES), 6, lx + Inches(0.06), ay + Inches(0.26), left_w - Inches(0.12), ah - Inches(0.34)).table
    for c, h in enumerate([t["col_pitch"], t["col_use"], t["col_vel"], t["col_ivb"], t["col_hb"], t["col_spin"]]):
        set_cell(table.cell(0, c), h, size=7, bold=True, color=MUTED)
    for r, p in enumerate(PITCHES, start=1):
        set_cell(table.cell(r, 0), p["code"], size=8, bold=True, color=PITCH_RGB[p["code"]])
        set_cell(table.cell(r, 1), f"{p['usage']:.0f}%", size=8)
        set_cell(table.cell(r, 2), f"{p['vel']:.0f}", size=8)
        set_cell(table.cell(r, 3), f"{p['ivb']:+.1f}", size=8)
        set_cell(table.cell(r, 4), f"{p['hb']:+.1f}", size=8)
        set_cell(table.cell(r, 5), f"{p['spin']:.0f}", size=8)
    for i, w in enumerate([0.65, 0.55, 0.55, 0.65, 0.65, 0.7]):
        table.columns[i].width = Inches(w)

    dy = ay + ah + gap
    dh = content_bottom - dy
    add_rect(slide, lx, dy, left_w, dh, fill=NOTE_BG)
    add_tb(slide, lx + Inches(0.08), dy + Inches(0.04), left_w - Inches(0.16), Inches(0.18), t["desc"], size=9, bold=True, color=NAVY)
    row_h = (dh - Inches(0.28)) / 5
    for i, p in enumerate(PITCHES):
        add_tb(
            slide,
            lx + Inches(0.08),
            dy + Inches(0.26) + i * row_h,
            left_w - Inches(0.16),
            row_h - Inches(0.02),
            f"{p['code']} — ",
            size=9,
            color=MUTED,
        )

    # ---- MIDDLE column ----
    mh = Inches(2.55)
    add_rect(slide, mx, content_top, mid_w, mh)
    add_tb(slide, mx + Inches(0.08), content_top + Inches(0.04), mid_w - Inches(0.16), Inches(0.18), t["movement"], size=9, bold=True, color=NAVY)
    add_picture_cover(
        slide,
        movement,
        mx + Inches(0.10),
        content_top + Inches(0.26),
        mid_w - Inches(0.20),
        mh - Inches(0.34),
    )

    uy = content_top + mh + gap
    uh = content_bottom - uy
    add_rect(slide, mx, uy, mid_w, uh)
    add_tb(slide, mx + Inches(0.08), uy + Inches(0.04), mid_w - Inches(0.16), Inches(0.18), t["usage"], size=9, bold=True, color=NAVY)

    half = (mid_w - Inches(0.22)) / 2
    for side_i, (lab, key_u, n_key, miss_k, k_k) in enumerate(
        [(t["vs_l"], "usage_l", "n_l", "miss_l", "k_l"), (t["vs_r"], "usage_r", "n_r", "miss_r", "k_r")]
    ):
        sx = mx + Inches(0.08) + side_i * (half + Inches(0.06))
        # order pitches by this hand's usage (high → low)
        side_pitches = sorted(PITCHES, key=lambda p: p[key_u], reverse=True)
        n = sum(p[n_key] for p in side_pitches)
        add_tb(
            slide,
            sx,
            uy + Inches(0.24),
            half,
            Inches(0.18),
            f"{lab} · n={n}",
            size=8,
            bold=True,
            color=ACCENT if side_i == 0 else TEAL,
        )
        tbl = slide.shapes.add_table(1 + len(side_pitches), 4, sx, uy + Inches(0.44), half, Inches(1.35)).table
        for c, h in enumerate([t["col_pitch"], t["col_use"], "Miss%", "K%"]):
            set_cell(tbl.cell(0, c), h, size=7, bold=True, color=MUTED)
        for r, p in enumerate(side_pitches, start=1):
            set_cell(tbl.cell(r, 0), p["code"], size=7, bold=True, color=PITCH_RGB[p["code"]])
            set_cell(tbl.cell(r, 1), f"{p[key_u]:.0f}%", size=7)
            set_cell(tbl.cell(r, 2), f"{p[miss_k]:.0f}", size=7)
            set_cell(tbl.cell(r, 3), f"{p[k_k]:.0f}", size=7)
        for i, w in enumerate([0.42, 0.42, 0.42, 0.38]):
            tbl.columns[i].width = Inches(w)
        tip_top = uy + uh - Inches(0.52)
        add_rect(slide, sx, tip_top, half, Inches(0.44), fill=NOTE_BG, line=None)
        add_tb(slide, sx + Inches(0.04), tip_top + Inches(0.04), half - Inches(0.08), Inches(0.38), t["approach_body"][side_i], size=7, color=SLATE)

    # ---- RIGHT column: vertical (portrait) delivery frame ----
    # Portrait card: taller than wide so the delivery photo has a vertical home
    arm_frame_w = Inches(2.35)
    arm_frame_h = Inches(3.35)
    # left-align portrait frame in right column
    add_rect(slide, rx, content_top, arm_frame_w, arm_frame_h)
    add_tb(slide, rx + Inches(0.05), content_top + Inches(0.04), arm_frame_w - Inches(0.1), Inches(0.16), t["delivery"], size=8, bold=True, color=NAVY)
    img_top = content_top + Inches(0.22)
    img_h = arm_frame_h - Inches(0.40)
    img_pad = Inches(0.06)
    # Fill the vertical rectangle (source is already portrait-cropped)
    slide.shapes.add_picture(
        str(arm),
        rx + img_pad,
        img_top,
        arm_frame_w - 2 * img_pad,
        img_h,
    )
    add_tb(
        slide,
        rx + Inches(0.05),
        content_top + arm_frame_h - Inches(0.18),
        arm_frame_w - Inches(0.1),
        Inches(0.14),
        t["delivery_note"],
        size=5,
        color=MUTED,
    )

    # Stuff + approach stack in remaining right-column width beside/below delivery
    side_x = rx + arm_frame_w + gap
    side_w = right_w - arm_frame_w - gap

    # Approach notes sit beside the delivery frame (uses leftover width)
    add_rect(slide, side_x, content_top, side_w, arm_frame_h)
    add_tb(slide, side_x + Inches(0.06), content_top + Inches(0.04), side_w - Inches(0.12), Inches(0.18), t["approach"], size=9, bold=True, color=NAVY)
    add_multiline(
        slide,
        side_x + Inches(0.06),
        content_top + Inches(0.24),
        side_w - Inches(0.12),
        arm_frame_h - Inches(0.30),
        [f"{i}. {line}" for i, line in enumerate(t["approach_body"], 1)],
        size=7,
        color=SLATE,
        spacing=3,
    )

    # Performance table full width under delivery + approach
    py = content_top + arm_frame_h + gap
    ph = content_bottom - py
    add_rect(slide, rx, py, right_w, ph)
    add_tb(slide, rx + Inches(0.06), py + Inches(0.04), right_w - Inches(0.12), Inches(0.18), t["perf"], size=9, bold=True, color=NAVY)
    tbl = slide.shapes.add_table(1 + len(PITCHES), 9, rx + Inches(0.04), py + Inches(0.24), right_w - Inches(0.08), ph - Inches(0.50)).table
    for c, h in enumerate([t["col_pitch"], "V", "IVB", "HB", "Miss", "K%", "Str%", "Iz%", "GB%"]):
        set_cell(tbl.cell(0, c), h, size=6, bold=True, color=MUTED)
    for r, p in enumerate(PITCHES, start=1):
        n = p["n_l"] + p["n_r"]
        miss = (p["miss_l"] * p["n_l"] + p["miss_r"] * p["n_r"]) / n
        kk = (p["k_l"] * p["n_l"] + p["k_r"] * p["n_r"]) / n
        st = (p["strike_l"] * p["n_l"] + p["strike_r"] * p["n_r"]) / n
        iz = (p["iz_l"] * p["n_l"] + p["iz_r"] * p["n_r"]) / n
        gb = (p["gb_l"] * p["n_l"] + p["gb_r"] * p["n_r"]) / n
        vals = [p["code"], f"{p['vel']:.0f}", f"{p['ivb']:+.1f}", f"{p['hb']:+.1f}", f"{miss:.0f}", f"{kk:.0f}", f"{st:.0f}", f"{iz:.0f}", f"{gb:.0f}"]
        for c, v in enumerate(vals):
            set_cell(tbl.cell(r, c), v, size=7, bold=(c == 0), color=PITCH_RGB[p["code"]] if c == 0 else SLATE)
    for i, w in enumerate([0.38, 0.30, 0.40, 0.40, 0.36, 0.34, 0.36, 0.34, 0.34]):
        tbl.columns[i].width = Inches(w)
    add_rect(slide, rx + Inches(0.06), py + ph - Inches(0.24), right_w - Inches(0.12), Inches(0.18), fill=NOTE_BG, line=None)
    add_tb(
        slide,
        rx + Inches(0.1),
        py + ph - Inches(0.22),
        right_w - Inches(0.2),
        Inches(0.16),
        f"TOTAL  Str {TOTAL['strike']}% · Iz {TOTAL['iz']}% · K {TOTAL['k']}% · BB {TOTAL['bb']}% · Miss {TOTAL['miss']}% · GB {TOTAL['gb']}% · EV {TOTAL['ev']}",
        size=6,
        color=SLATE,
    )

    # ---- Scout notes at BOTTOM (PPT top-left coords) ----
    add_rect(slide, m, notes_top, SLIDE_W - 2 * m, notes_h, fill=NOTE_BG)
    add_tb(slide, m + Inches(0.1), notes_top + Inches(0.05), SLIDE_W - 2 * m - Inches(0.2), Inches(0.18), t["add"], size=9, bold=True, color=NAVY)
    add_tb(slide, m + Inches(0.1), notes_top + Inches(0.26), SLIDE_W - 2 * m - Inches(0.2), notes_h - Inches(0.32), "", size=10, color=MUTED)

    # Footer under notes
    add_tb(slide, m, SLIDE_H - Inches(0.18), SLIDE_W - 2 * m, Inches(0.14), t["footer"], size=6, color=MUTED)

    return slide


def ensure_assets():
    MEDIA.mkdir(parents=True, exist_ok=True)
    headshot = MEDIA / "headshot_crop.png"
    arm = MEDIA / "arm_angle_vertical.png"
    movement = MEDIA / "movement_plot.png"
    adv.crop_headshot(MEDIA / "headshot.png", headshot)
    crop_delivery_vertical(MEDIA / "arm_angle.png", arm)
    # keep a landscape crop too for PDF
    adv.crop_arm(MEDIA / "arm_angle.png", MEDIA / "arm_angle_crop.png")
    adv.build_movement_plot(movement)
    return headshot, arm, movement


def build_pptx(lang: str, out: Path, headshot: Path, arm: Path, movement: Path):
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    build_slide(prs, lang, headshot, arm, movement)
    prs.save(str(out))
    print(f"wrote {out} ({out.stat().st_size:,} bytes)")
    return out


def main():
    headshot, arm, movement = ensure_assets()

    outs = []
    for lang, name in [("en", "Dereck_Rodriguez_Advance_EN.pptx"), ("es", "Dereck_Rodriguez_Advance_ES.pptx")]:
        outs.append(build_pptx(lang, MEDIA / name, headshot, arm, movement))

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    build_slide(prs, "en", headshot, arm, movement)
    build_slide(prs, "es", headshot, arm, movement)
    combo = MEDIA / "Dereck_Rodriguez_Advance.pptx"
    prs.save(str(combo))
    outs.append(combo)
    print(f"wrote {combo}")

    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    for src in outs:
        (DOWNLOADS / src.name).write_bytes(src.read_bytes())
        print(f"copied {DOWNLOADS / src.name}")


if __name__ == "__main__":
    main()
