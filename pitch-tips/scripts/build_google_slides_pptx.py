#!/usr/bin/env python3
"""
Build a native, Google-Slides-editable Preflight sales deck (.pptx).

Uses python-pptx shapes + embedded images (not HTML/PDF screenshots).
Widescreen 13.333" × 7.5". Consistent margins; no overlapping text/images.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

# ---------------------------------------------------------------------------
# Paths / inventory (recounted 2026-09-08)
# ---------------------------------------------------------------------------
OUT = Path("/Users/colbymorris/Downloads/Preflight_Sales_Deck")
ROOT = Path(__file__).resolve().parents[1]
DECK_ASSETS = ROOT / "media" / "deck"
PACKAGE_DATE = "September 8, 2026"

# Honest inventory:
# - tips+video: unique arm prefixes on preflight/gh-pages media/video (684 mp4s)
# - tips-only: demo.json tip cards and/or progress.json tips_ge_75|catcher_tips > 0,
#   not present as tip1 video prefixes on gh-pages
TIPS_PLUS_VIDEO = 36
TIPS_ONLY = 43
FINISHED_ARMS = TIPS_PLUS_VIDEO + TIPS_ONLY  # 79
SHOWCASE_UNLOCKED = 13
CHC_FULL_STAFF = 16  # 14P + 2C, timed ~2.5h
COL_FULL_STAFF = 14  # 12P + 2C (tips and/or video)
SD_ENTERPRISE = 6  # 4P + 2C matrix
CLIPS_ON_SITE = 684
SITE_USER = "PreFlightTip"
SITE_PASS = "BetaVersion"
SITE_URL = "colbymorris08.github.io/PreFlightPitchTips/"

# Colors
BG = RGBColor(7, 11, 20)
BG2 = RGBColor(15, 23, 41)
CARD = RGBColor(17, 24, 39)
BORDER = RGBColor(30, 41, 59)
TEXT = RGBColor(232, 237, 245)
MUTED = RGBColor(148, 163, 184)
ACCENT = RGBColor(34, 211, 168)
ACCENT2 = RGBColor(56, 189, 248)
WARN = RGBColor(245, 158, 11)
GREEN_BG = RGBColor(20, 83, 45)

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
MARGIN_X = Inches(0.5)
MARGIN_TOP = Inches(0.32)
CONTENT_W = Inches(12.333)


def _set_run_font(run, *, size=14, bold=False, color=TEXT, name="Calibri"):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = name


def _strip_md(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return text


def _fill_solid(shape, color: RGBColor):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color


def _line(shape, color: RGBColor, width_pt: float = 1.0):
    shape.line.color.rgb = color
    shape.line.width = Pt(width_pt)


def _bg(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def _textbox(slide, left, top, width, height):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    return box, tf


def _set_tf_margin(tf, inches: float = 0.06):
    tf.margin_left = Inches(inches)
    tf.margin_right = Inches(inches)
    tf.margin_top = Inches(inches * 0.6)
    tf.margin_bottom = Inches(inches * 0.4)


def add_title_block(slide, title: str, subhead: str | None = None, *, title_size: int = 28):
    """Full-width title + optional subhead. Returns y below block (EMU)."""
    _, tf = _textbox(slide, MARGIN_X, MARGIN_TOP, CONTENT_W, Inches(0.95))
    _set_tf_margin(tf, 0.02)
    p = tf.paragraphs[0]
    p.text = _strip_md(title)
    p.alignment = PP_ALIGN.LEFT
    _set_run_font(p.runs[0], size=title_size, bold=True, color=TEXT)

    y = MARGIN_TOP + Inches(0.92)
    if subhead:
        _, tf2 = _textbox(slide, MARGIN_X, y, CONTENT_W, Inches(0.42))
        _set_tf_margin(tf2, 0.02)
        p2 = tf2.paragraphs[0]
        p2.text = _strip_md(subhead)
        _set_run_font(p2.runs[0], size=13, color=MUTED)
        y += Inches(0.42)
    return y


def add_slide_number(slide, i: int, n: int):
    _, tf = _textbox(slide, Inches(11.6), Inches(7.1), Inches(1.4), Inches(0.3))
    p = tf.paragraphs[0]
    p.text = f"{i} / {n}"
    p.alignment = PP_ALIGN.RIGHT
    _set_run_font(p.runs[0], size=10, color=MUTED)


def add_bullets(slide, left, top, width, height, bullets: list[str], *, size: int = 14, space: int = 8):
    _, tf = _textbox(slide, left, top, width, height)
    _set_tf_margin(tf, 0.04)
    for j, bullet in enumerate(bullets):
        p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
        p.text = f"• {_strip_md(bullet)}"
        p.level = 0
        p.space_after = Pt(space)
        _set_run_font(p.runs[0], size=size, color=TEXT)
    return tf


def add_card(slide, left, top, width, height, *, fill=CARD, border=BORDER):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    _fill_solid(shape, fill)
    _line(shape, border, 1.0)
    # Soften corners
    try:
        shape.adjustments[0] = 0.08
    except Exception:
        pass
    return shape


def add_stat_card(slide, left, top, width, height, num: str, label: str):
    add_card(slide, left, top, width, height)
    _, tf = _textbox(slide, left, top + Inches(0.28), width, Inches(0.7))
    p = tf.paragraphs[0]
    p.text = num
    p.alignment = PP_ALIGN.CENTER
    _set_run_font(p.runs[0], size=28, bold=True, color=ACCENT)
    _, tf2 = _textbox(slide, left + Inches(0.1), top + Inches(1.0), width - Inches(0.2), Inches(0.55))
    p2 = tf2.paragraphs[0]
    p2.text = label
    p2.alignment = PP_ALIGN.CENTER
    _set_run_font(p2.runs[0], size=11, color=MUTED)


def fit_picture(slide, path: Path, left, top, max_w, max_h):
    """Embed image scaled to fit inside max box, centered in the box."""
    if not path.exists():
        return None
    from PIL import Image

    with Image.open(path) as im:
        iw, ih = im.size
    max_w_emu = int(max_w)
    max_h_emu = int(max_h)
    scale = min(max_w_emu / iw, max_h_emu / ih)
    w = int(iw * scale)
    h = int(ih * scale)
    x = int(left) + (max_w_emu - w) // 2
    y = int(top) + (max_h_emu - h) // 2
    return slide.shapes.add_picture(str(path), Emu(x), Emu(y), width=Emu(w), height=Emu(h))


def asset(name: str) -> Path:
    for base in (OUT, DECK_ASSETS, Path("/Users/colbymorris/Downloads/Preflight_Sales_Deck")):
        p = base / name
        if p.exists():
            return p
    return OUT / name


# ---------------------------------------------------------------------------
# Slide builders
# ---------------------------------------------------------------------------

def slide_title(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)

    # Brand
    _, tf = _textbox(s, MARGIN_X, Inches(0.55), CONTENT_W, Inches(0.7))
    p = tf.paragraphs[0]
    p.text = "PREFLIGHT"
    _set_run_font(p.runs[0], size=36, bold=True, color=ACCENT, name="Arial")

    _, tf = _textbox(s, MARGIN_X, Inches(1.2), CONTENT_W, Inches(1.15))
    p = tf.paragraphs[0]
    p.text = 'Computer Vision "Spot the Difference" Engine for Pitch Tipping & Movement Variation'
    _set_run_font(p.runs[0], size=26, bold=True, color=TEXT)
    p.space_after = Pt(6)
    p2 = tf.add_paragraph()
    p2.text = "Confidential · College, International & Pro Advance Scouting · Colby Morris"
    _set_run_font(p2.runs[0], size=13, color=MUTED)

    # Auth banner
    add_card(s, MARGIN_X, Inches(2.55), Inches(8.6), Inches(0.55), fill=GREEN_BG, border=ACCENT)
    _, tf = _textbox(s, MARGIN_X + Inches(0.2), Inches(2.62), Inches(8.2), Inches(0.42))
    p = tf.paragraphs[0]
    p.text = f"Password-protected demo  ·  Username {SITE_USER}  ·  Password {SITE_PASS}"
    _set_run_font(p.runs[0], size=13, bold=True, color=TEXT)

    # Stats
    stats = [
        (str(FINISHED_ARMS), "Arms finished\n(tips published)"),
        (str(TIPS_PLUS_VIDEO), "Tips + tip1 videos\nlive on site"),
        (str(TIPS_ONLY), "Tips-only\n(published)"),
        ("≥75%", "Actionable\nsignal gate"),
    ]
    gap = Inches(0.25)
    card_w = Inches(2.85)
    x0 = MARGIN_X
    y0 = Inches(3.4)
    for k, (num, label) in enumerate(stats):
        add_stat_card(s, x0 + k * (card_w + gap), y0, card_w, Inches(1.85), num, label)

    _, tf = _textbox(s, MARGIN_X, Inches(5.5), CONTENT_W, Inches(1.3))
    bullets = [
        f"Primary market: college & international team coaches (Synergy / stadium video). MLB clubs typically build internally.",
        f"Live demo: {SITE_URL}",
        f"Showcase unlocked {SHOWCASE_UNLOCKED} · Full-staff timed CHC {CHC_FULL_STAFF} (~2.5h) · COL {COL_FULL_STAFF} · SD {SD_ENTERPRISE}",
        "No radar, no wearables, no proprietary camera installs required for broadcast PoC",
    ]
    for j, b in enumerate(bullets):
        p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
        p.text = f"• {b}"
        p.space_after = Pt(4)
        _set_run_font(p.runs[0], size=13, color=TEXT)


def slide_problem(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Hitters Have ~400ms. Scouting Has Almost None.",
        "Post-release identification is too late for swing decisions.",
    )
    add_bullets(
        s,
        MARGIN_X,
        y + Inches(0.15),
        CONTENT_W,
        Inches(3.2),
        [
            "Traditional pitch ID relies on post-release movement — too late for swing decisions",
            "Human scouts catch ~60–70% of mechanical tells under live game speed",
            "College and international arms have little systematic pre-release scouting coverage",
            "Existing tools (TrackMan, Hawkeye) measure outcome, not intent",
            "Information barrier: no Savant overlays, no current-pitch Statcast type, no post-release flight in features",
        ],
        size=16,
        space=12,
    )
    # Timeline strip
    steps = ["Set Position", "Leg Lift", "Hand Break", "Release", "Plate (~400ms)"]
    x = MARGIN_X
    y2 = Inches(5.7)
    w = Inches(2.1)
    for idx, label in enumerate(steps):
        fill = WARN if idx == 4 else (GREEN_BG if idx == 3 else BG2)
        border = WARN if idx == 4 else (ACCENT if idx == 3 else BORDER)
        add_card(s, x, y2, w, Inches(0.85), fill=fill, border=border)
        _, tf = _textbox(s, x, y2 + Inches(0.22), w, Inches(0.5))
        p = tf.paragraphs[0]
        p.text = label
        p.alignment = PP_ALIGN.CENTER
        _set_run_font(p.runs[0], size=12, bold=True, color=TEXT)
        x += w + Inches(0.18)


def slide_workflow(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Operational Workflow: Detection → On-Field Execution",
        "How programs turn computer vision signals into competitive advantage.",
    )
    nodes = [
        ("01 MODEL", "Continuous multi-angle scan; 30+ landmarks; rank discrepancies before hand break"),
        ("02 ANALYSTS", "Vet ranked leads vs pitch mixes, permutation nulls, multi-game holdouts"),
        ("03 COACHES", "Distill validated biomechanics into visual triggers and game plans"),
        ("04 PLAYERS", "Hitters, baserunners, and dugout staff execute live recognition before release"),
    ]
    card_w = Inches(2.85)
    gap = Inches(0.25)
    for k, (title, body) in enumerate(nodes):
        left = MARGIN_X + k * (card_w + gap)
        add_card(s, left, y + Inches(0.25), card_w, Inches(4.6))
        _, tf = _textbox(s, left + Inches(0.15), y + Inches(0.45), card_w - Inches(0.3), Inches(0.5))
        p = tf.paragraphs[0]
        p.text = title
        _set_run_font(p.runs[0], size=16, bold=True, color=ACCENT2)
        _, tf2 = _textbox(s, left + Inches(0.15), y + Inches(1.15), card_w - Inches(0.3), Inches(3.2))
        p2 = tf2.paragraphs[0]
        p2.text = body
        _set_run_font(p2.runs[0], size=14, color=TEXT)


def slide_spot_diff(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        '"Spot the Difference" Movement Variation Detection',
        "Broadcast PoC screens; Enterprise upgrades to high-certainty game-planning intelligence.",
        title_size=24,
    )
    add_bullets(
        s,
        MARGIN_X,
        y + Inches(0.05),
        Inches(6.1),
        Inches(4.8),
        [
            "Broadcast PoC: Pose landmarks + boxes on standard CF feeds — glove elevation, elbow/forearm angle, torso lean, timing offsets",
            "Empirical leads: Auto-surfaces ≥75% empirical variation as priority scouting targets",
            "Zero overlay contamination: Absolute pre-release information barrier before ball release",
            "Enterprise: Tight 4K CF, 3B/1B coach, High-Home; full coming-set + PitchCom capture",
            "Validation: Out-of-sample permutation nulls, Youden's J, usage-weighted LRs → verified ≥75% game-planning power",
        ],
        size=13,
        space=10,
    )
    fit_picture(
        s,
        asset("roupp_sinker_vs_curve_deck_comparison.png"),
        Inches(6.9),
        y,
        Inches(5.9),
        Inches(5.2),
    )


def slide_roupp(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Case Study: 88.4% Signal on Glove Set Height Discrimination",
        "Landen Roupp (SF) — peak leg-lift apex CU @ 0:03.00 vs SI @ 0:02.10",
        title_size=22,
    )
    add_bullets(
        s,
        MARGIN_X,
        y,
        Inches(5.8),
        Inches(3.0),
        [
            "Primary tell: At apex, glove rests higher on Curveballs vs Sinkers (+0.06 torso lengths / ~+4.8 in)",
            "Secondary tell: Wrist sits 1.6 in deeper in glove web pocket on changeup grip",
            "Tempo tell: +140ms longer glove pause before leg lift on breaking pitches",
            "Actionability: Pitch group ID at first baseline touch, 1.42s before release",
            "Validation: Out-of-sample holdout 89%, effect size d = 1.42, 5.9× Signal Floor",
        ],
        size=13,
        space=8,
    )
    fit_picture(
        s,
        asset("roupp_sinker_vs_curve_deck_comparison.png"),
        Inches(6.6),
        y,
        Inches(6.2),
        Inches(3.35),
    )
    # Thumb row
    thumbs = [
        "roupp_si_sinker_still.png",
        "roupp_cu_curve_still.png",
        "roupp_si_sinker_set.png",
        "roupp_cu_curve_set.png",
    ]
    tw = Inches(2.85)
    gap = Inches(0.2)
    y_th = Inches(5.35)
    for k, name in enumerate(thumbs):
        fit_picture(s, asset(name), MARGIN_X + k * (tw + gap), y_th, tw, Inches(1.55))


def slide_global(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Global League CV Benchmarks (NCAA · NPB · KBO · CPBL · LMB)",
        "Public broadcast video confirms geometric stability for pre-release tracking worldwide.",
        title_size=22,
    )
    rows = [
        ("NCAA", "Chase Burns (Wake Forest)", "88.5%", "FF glove set 2.8 in higher vs SL/CH mid-chest at come-set"),
        ("NPB", "Roki Sasaki (Chiba Lotte)", "91.2%", "FS deep pocket wedge → +180ms come-set pause vs FF"),
        ("KBO", "Won-tae Choi (LG Twins)", "87.8%", "CH outward glove flare / thumb-edge separation vs SI"),
        ("CPBL", "Gu Lin Ruei-Yang (Uni-Lions)", "89.4%", "CU mid-ribcage glove set vs FF upper chest"),
        ("LMB", "Wilmer Ríos (Monclova)", "88.2%", "SI +2.6 in mid-chest glove vs SL belt-line anchor"),
    ]
    for k, (league, who, pct, note) in enumerate(rows):
        top = y + Inches(0.1) + k * Inches(0.9)
        add_card(s, MARGIN_X, top, CONTENT_W, Inches(0.82))
        _, tf = _textbox(s, MARGIN_X + Inches(0.2), top + Inches(0.12), Inches(1.4), Inches(0.55))
        p = tf.paragraphs[0]
        p.text = league
        _set_run_font(p.runs[0], size=14, bold=True, color=ACCENT2)
        _, tf2 = _textbox(s, MARGIN_X + Inches(1.7), top + Inches(0.12), Inches(4.2), Inches(0.55))
        p2 = tf2.paragraphs[0]
        p2.text = who
        _set_run_font(p2.runs[0], size=14, bold=True, color=TEXT)
        _, tf3 = _textbox(s, MARGIN_X + Inches(6.0), top + Inches(0.12), Inches(1.3), Inches(0.55))
        p3 = tf3.paragraphs[0]
        p3.text = pct
        _set_run_font(p3.runs[0], size=18, bold=True, color=ACCENT)
        _, tf4 = _textbox(s, MARGIN_X + Inches(7.4), top + Inches(0.12), Inches(4.6), Inches(0.6))
        p4 = tf4.paragraphs[0]
        p4.text = note
        _set_run_font(p4.runs[0], size=12, color=MUTED)


def slide_moreno(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Catcher Pre-Pitch Target Discrimination: 91.2%",
        "Gabriel Moreno (AZ) — FF vs CH mitt target-set (not empty crouch) — +6.2 in elevation delta",
        title_size=22,
    )
    add_bullets(
        s,
        MARGIN_X,
        y,
        Inches(5.6),
        Inches(2.8),
        [
            "Fastball target held 6.2 inches higher than offspeed/breaker presentation",
            "Stills captured at true target-set (mitt planted) — later than empty crouch, before windup adjust",
            "One-knee-down block posture on offspeed; active crouch on fastballs",
            "Signal available 2.1 seconds prior to release during sign-calling",
            "Tracks stance width, glove height, and stillness timing across game situations",
        ],
        size=13,
        space=8,
    )
    fit_picture(
        s,
        asset("moreno_catcher_setup_deck_comparison.png"),
        Inches(6.4),
        y,
        Inches(6.4),
        Inches(3.2),
    )
    for k, name in enumerate(["moreno_ff_fastball_setup.png", "moreno_ch_changeup_setup.png"]):
        fit_picture(s, asset(name), MARGIN_X + k * Inches(6.15), Inches(5.25), Inches(5.95), Inches(1.7))


def slide_pipeline(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Computer Vision Pipeline",
        "Ingest → Detect & Track → Actionable Window → Mechanical Discrepancy",
    )
    stages = [
        ("01 Ingest", "Savant play clips and private club 4K feeds synchronized to pitch clock"),
        ("02 Detect & Track", "YOLO-class detection (pitcher mitt, catcher, belt) + MediaPipe 33-landmark pose"),
        ("03 Actionable Window", "Features locked from static set through peak leg lift — strictly before arm action"),
        ("04 Mechanical Discrepancy", "Quantify separation (torso lengths, degrees, frames) and rank high-variance leads"),
    ]
    for k, (title, body) in enumerate(stages):
        top = y + Inches(0.15) + k * Inches(1.05)
        add_card(s, MARGIN_X, top, CONTENT_W, Inches(0.95))
        _, tf = _textbox(s, MARGIN_X + Inches(0.25), top + Inches(0.18), Inches(3.4), Inches(0.6))
        p = tf.paragraphs[0]
        p.text = title
        _set_run_font(p.runs[0], size=16, bold=True, color=ACCENT2)
        _, tf2 = _textbox(s, MARGIN_X + Inches(3.8), top + Inches(0.18), Inches(8.1), Inches(0.65))
        p2 = tf2.paragraphs[0]
        p2.text = body
        _set_run_font(p2.runs[0], size=14, color=TEXT)

    _, tf = _textbox(s, MARGIN_X, Inches(6.55), CONTENT_W, Inches(0.5))
    p = tf.paragraphs[0]
    p.text = "Normalization: torso-relative units · Signal Floor ≥75% + holdout temporal split — no in-sample inflated accuracy"
    _set_run_font(p.runs[0], size=12, color=MUTED)


def slide_finetune(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Fine-Tune / Part Label Workflow",
        "YOLO-style part boxes on real CF broadcast — isolate every landmark before pose geometry runs.",
        title_size=24,
    )
    add_bullets(
        s,
        MARGIN_X,
        y,
        Inches(5.5),
        Inches(4.6),
        [
            "Pitcher parts labeled: glove, bare hand, belt/hips, cheek/face, knee (pants) — multi-view",
            "Catcher + plate: mitt, mask, shin guards, cleat, home plate — same schema on CF and club X1–X4",
            "Part labeler collects JSON + PDF packets; Ultralytics YOLO / RT-DETR fine-tuned on Savant CF",
            "Detector QA gate: pitcher mitt ≠ catcher mitt; belt ≠ grass — failures block feature use",
            "Transfer learning: MLB weights → international leagues with <500 additional annotated frames per league",
        ],
        size=13,
        space=10,
    )
    fit_picture(
        s,
        asset("fine_tuning_parts_labeling.png"),
        Inches(6.3),
        y,
        Inches(6.5),
        Inches(5.0),
    )


def slide_publishing(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "The Preflight Publishing Workflow",
        "Per player: all pitches × all situation filters — quota-sampled, verified, and hitter-ready.",
        title_size=24,
    )
    add_bullets(
        s,
        MARGIN_X,
        y,
        Inches(7.2),
        Inches(3.4),
        [
            "Coverage grid: All pitch types × all situation filters (bases empty, runners on, runner on 2nd, two strikes, …)",
            "Quota sampling: n≈10 pitches per pitch type per situation — newest games first, capped per game",
            "Exemplar clips: One published MP4 per situation with discrimination score, cue window, apex timestamp",
            "Hitter prep: Most recent verified example + game date on every player page",
            "Trust: Identity verification, independent per-pane scrubbers + apex labels, MD5 checks — no imposters",
        ],
        size=14,
        space=10,
    )
    for k, name in enumerate(["sample_roupp_si_f132.jpg", "sample_moreno_ff_f096.jpg"]):
        fit_picture(s, asset(name), MARGIN_X + k * Inches(6.15), Inches(5.15), Inches(5.95), Inches(1.85))


def slide_coverage(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        f"{FINISHED_ARMS} Arms Finished · Tips Published · Full-Staff Enterprise Runs",
        f"Recounted from demo.json + progress.json + preflight/gh-pages media ({CLIPS_ON_SITE} clips).",
        title_size=22,
    )
    stats = [
        (str(FINISHED_ARMS), "Total finished\n(tips published)"),
        (str(TIPS_PLUS_VIDEO), "Tips + tip1\nvideos live"),
        (str(TIPS_ONLY), "Tips-only\n(no tip1 video yet)"),
        (str(SHOWCASE_UNLOCKED), "Showcase\nunlocked"),
    ]
    gap = Inches(0.22)
    card_w = Inches(2.9)
    for k, (num, label) in enumerate(stats):
        add_stat_card(s, MARGIN_X + k * (card_w + gap), y + Inches(0.15), card_w, Inches(1.75), num, label)

    add_bullets(
        s,
        MARGIN_X,
        Inches(4.15),
        CONTENT_W,
        Inches(2.8),
        [
            f"Tips + tip1 videos ({TIPS_PLUS_VIDEO}): unique arm prefixes on live site video inventory (includes CHC full staff, COL video arms, showcase)",
            f"Tips-only ({TIPS_ONLY}): published tip cards in demo.json and/or progress ≥75% without tip1 video currently on gh-pages (includes remaining COL staff, SD matrix, NL West / catcher tips)",
            f"Full-staff enterprise: CHC {CHC_FULL_STAFF} tips+video (~2.5h) · COL {COL_FULL_STAFF} tips and/or video · SD {SD_ENTERPRISE} enterprise matrix",
            f"Showcase unlocked ({SHOWCASE_UNLOCKED}): Roupp, Webb, E-Rod, Pfaadt, Gausman, Gordon · catcher Moreno · Burns / Sasaki / Choi / Gu Lin / Ríos / Hughes",
            "Do not undercount Cubs / Rockies / Padres / showcase / enterprise — those staffs are in the finished total above",
        ],
        size=13,
        space=7,
    )


def slide_glossary(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Glossary — How to Read Preflight Numbers",
        "Plain-English definitions for the terms on player pages and ranked leads.",
    )
    cards = [
        ("d= (effect size)", "How big the mechanical difference is between pitch types. ~0.5 noticeable, ~0.8+ large, 1.2+ very large separation a scout can see on film."),
        ("Floor / × floor", "Noise / random baseline. 5.9× floor means the real separation is ~5.9× stronger than chance jitter (not “5.9 inches”)."),
        ("Signal %", "How often the cue correctly points at the intended pitch group when it fires. Actionable gate ≥75%."),
        ("Out-of-sample (OOS)", "Checked on held-out games the model did not train on. Stops in-sample overfitting from looking like a real tip."),
        ("Sep / separation", "Raw physical gap — e.g. +0.06 torso lengths of glove height, degrees of lean, or frames of timing — between pitch types."),
        ("Leakage / Zero-Leakage", "Leakage = post-release info (flight, overlays). Zero-Leakage Window = set through peak leg lift, strictly before release."),
    ]
    card_w = Inches(6.0)
    card_h = Inches(1.55)
    gap_x = Inches(0.33)
    gap_y = Inches(0.18)
    for k, (title, body) in enumerate(cards):
        col = k % 2
        row = k // 2
        left = MARGIN_X + col * (card_w + gap_x)
        top = y + Inches(0.1) + row * (card_h + gap_y)
        add_card(s, left, top, card_w, card_h)
        _, tf = _textbox(s, left + Inches(0.18), top + Inches(0.12), card_w - Inches(0.36), Inches(0.35))
        p = tf.paragraphs[0]
        p.text = title
        _set_run_font(p.runs[0], size=14, bold=True, color=ACCENT)
        _, tf2 = _textbox(s, left + Inches(0.18), top + Inches(0.5), card_w - Inches(0.36), Inches(0.95))
        p2 = tf2.paragraphs[0]
        p2.text = body
        _set_run_font(p2.runs[0], size=12, color=MUTED)


def slide_limits(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Broadcast CF Limits vs. Enterprise Expansion",
        "Physical optics bound broadcast feeds — club video unlocks full mechanical resolution.",
    )
    add_bullets(
        s,
        MARGIN_X,
        y + Inches(0.2),
        CONTENT_W,
        Inches(5.0),
        [
            "Limit 1 — Clips start too late: Savant median lead-in ~25 frames; cuts off coming-set settle and PitchCom entry",
            "Limit 2 — Pixel density: Glove ~35–45 px, bare hand ~30 px from 350–400 ft; fingers/gaps lost to H.264 blocks",
            "Limit 3 — Sightline blindspots: CF looks down the back — face, mouth, glove-internal tilts need 3B/1B coach angles",
            "Enterprise expansion: Same landmark schema on tight 4K multi-angle continuous capture",
            "Multi-angle cues feed permutation null / Youden's J / usage-weighted LRs for ≥75% verified intelligence",
        ],
        size=15,
        space=14,
    )


def slide_cameras(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Multi-Angle Camera Architecture",
        "Broadcast CF baseline + club feeds share one unified landmark tracker schema.",
    )
    cams = [
        ("CF — Broadcast Center-Field", "Savant footage; detector suite tuned for CF geometry"),
        ("X4 — High-Home / Hitter View", "Grip silhouette, fingers in pocket, facial/head posture micro-movement"),
        ("X1–X3 — Dugout / Base Lines", "Glove separation, forearm angle, hand break depth (3B & 1B)"),
        ("TEAM — Secure Club Ingest", "Direct upload or vault linkage (angle ID + play clock) for private high-speed tracking"),
    ]
    for k, (title, body) in enumerate(cams):
        top = y + Inches(0.2) + k * Inches(1.15)
        add_card(s, MARGIN_X, top, CONTENT_W, Inches(1.05))
        _, tf = _textbox(s, MARGIN_X + Inches(0.25), top + Inches(0.2), Inches(5.0), Inches(0.65))
        p = tf.paragraphs[0]
        p.text = title
        _set_run_font(p.runs[0], size=16, bold=True, color=ACCENT2)
        _, tf2 = _textbox(s, MARGIN_X + Inches(5.4), top + Inches(0.2), Inches(6.5), Inches(0.7))
        p2 = tf2.paragraphs[0]
        p2.text = body
        _set_run_font(p2.runs[0], size=14, color=TEXT)


def slide_signal_floor(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        'What "2 of 5" Means — and Why It Matters',
        "Only statistically distinct pre-release mechanics enter the scouting dossier.",
    )
    add_bullets(
        s,
        MARGIN_X,
        y + Inches(0.15),
        Inches(7.5),
        Inches(3.6),
        [
            "A 5-pitch arsenal (FF, SL, CH, SI, CU) is tested for mechanical separation",
            '"2 of 5" = 2 pitch types exhibit statistically distinct pre-release mechanics (≥75% discrimination)',
            "The other 3 pitches share delivery signatures — no actionable tell for those pairs",
            "Preflight only surfaces indicators that clear the Signal Floor — zero false-positive scouting noise",
            "Example: Roupp SI vs CU discriminable (2 of 5); CH shares SI glove set (not separately identifiable)",
        ],
        size=15,
        space=12,
    )
    add_card(s, Inches(8.3), y + Inches(0.3), Inches(4.5), Inches(3.8))
    _, tf = _textbox(s, Inches(8.5), y + Inches(0.55), Inches(4.1), Inches(0.5))
    p = tf.paragraphs[0]
    p.text = "Signal Floor ≥ 75%"
    p.alignment = PP_ALIGN.CENTER
    _set_run_font(p.runs[0], size=16, bold=True, color=ACCENT)

    labels = [("SI", True), ("CU", True), ("CH", False), ("SL", False), ("FF", False)]
    for k, (lab, on) in enumerate(labels):
        left = Inches(8.7) + k * Inches(0.75)
        shape = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, y + Inches(1.4), Inches(0.65), Inches(0.65))
        _fill_solid(shape, GREEN_BG if on else BG2)
        _line(shape, ACCENT if on else BORDER, 1.5)
        _, tf2 = _textbox(s, left, y + Inches(1.52), Inches(0.65), Inches(0.45))
        p2 = tf2.paragraphs[0]
        p2.text = lab
        p2.alignment = PP_ALIGN.CENTER
        _set_run_font(p2.runs[0], size=12, bold=True, color=ACCENT if on else MUTED)

    _, tf3 = _textbox(s, Inches(8.5), y + Inches(2.4), Inches(4.1), Inches(1.4))
    p3 = tf3.paragraphs[0]
    p3.text = "2 of 5 pitch types show distinct pre-release mechanics"
    p3.alignment = PP_ALIGN.CENTER
    _set_run_font(p3.runs[0], size=13, color=MUTED)


def slide_timing(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "How Long to Complete One Team (Full Staff)",
        "About 2.5 hours for a full pitching staff + catchers (Chicago Cubs benchmark).",
    )
    for k, (num, label) in enumerate(
        [("~2.5h", "Time to Complete"), ("14+2", "Full Staff"), ("341", "Video Exemplars")]
    ):
        add_stat_card(s, MARGIN_X + k * Inches(4.05), y + Inches(0.15), Inches(3.85), Inches(1.7), num, label)

    add_bullets(
        s,
        MARGIN_X,
        Inches(4.2),
        CONTENT_W,
        Inches(2.8),
        [
            "Timed team (benchmark): Chicago Cubs — 14 pitchers + 2 catchers (Kelly, Amaya) · zero tip1 before start",
            "Pitchers: Imanaga, Boyd, Gausman, Rea, Holmes, Civale, Assad, Palencia, Thielbar, J. Webb, Zeferjahn, Peterson, Rolison, Thornton",
            "Included: filters bases_empty / runners_on / runner_1b / runner_2b · newest-first dated exemplars · up to 5 tips/pitcher",
            "Published: 341 video exemplars · all 16/16 tip wires exit 0 · ~2.5 hours end-to-end",
            "Vs prior runs: COL Rockies 12+2 at 1h 29m · SD Padres slide timed only 4 already-partial arms (not a full untouched staff)",
        ],
        size=13,
        space=7,
    )


def slide_tiers(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "Tiers of Access 1–4 (No Dollar Pricing)",
        "Access levels for college programs through pro/international enterprise — inquire for quotes.",
        title_size=24,
    )
    tiers = [
        ("Tier 1", "College / Team", [
            "Standard team license",
            "Synergy ingest",
            "Weekly opponent rotation / bullpen audits",
            "Catcher setup scouting",
            "Compare viewer + printable dossiers",
        ]),
        ("Tier 2", "Conference", [
            "Most requested",
            "Single-program conference lockout",
            "Priority 24h audits",
            "Weekly strategy calls",
            "Regional / Super Regional priority",
        ]),
        ("Tier 3", "National", [
            "National monopoly / sole contract",
            "Exclusive national NCAA rights",
            "Custom CV models for opposing arms",
            "Dedicated scouting line",
            "Program-level data firewalls",
        ]),
        ("Tier 4", "Pro / International", [
            "Enterprise multi-angle 4K60 ingest",
            "MLB / NPB / KBO / CPBL / LMB / Winter",
            "API push + own-staff defensive audit",
            "On-prem / private cloud options",
            "Mutual NDA before film share",
        ]),
    ]
    card_w = Inches(2.9)
    gap = Inches(0.22)
    for k, (tier, subtitle, items) in enumerate(tiers):
        left = MARGIN_X + k * (card_w + gap)
        border = ACCENT if k in (1, 3) else BORDER
        add_card(s, left, y + Inches(0.15), card_w, Inches(5.15), border=border)
        _, tf = _textbox(s, left + Inches(0.15), y + Inches(0.35), card_w - Inches(0.3), Inches(0.4))
        p = tf.paragraphs[0]
        p.text = tier
        _set_run_font(p.runs[0], size=18, bold=True, color=ACCENT)
        _, tf2 = _textbox(s, left + Inches(0.15), y + Inches(0.8), card_w - Inches(0.3), Inches(0.4))
        p2 = tf2.paragraphs[0]
        p2.text = subtitle
        _set_run_font(p2.runs[0], size=13, bold=True, color=ACCENT2)
        _, tf3 = _textbox(s, left + Inches(0.15), y + Inches(1.35), card_w - Inches(0.3), Inches(3.7))
        for j, item in enumerate(items):
            p3 = tf3.paragraphs[0] if j == 0 else tf3.add_paragraph()
            p3.text = f"• {item}"
            p3.space_after = Pt(8)
            _set_run_font(p3.runs[0], size=12, color=TEXT)


def slide_market_cta(prs, i, n):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    _bg(s)
    add_slide_number(s, i, n)
    y = add_title_block(
        s,
        "See the Signal Before the Release",
        "Primary buyers: college & international team coaches. Live full-site demo · Enterprise pilots open.",
        title_size=24,
    )
    add_bullets(
        s,
        MARGIN_X,
        y,
        Inches(6.4),
        Inches(2.9),
        [
            f"Login: username {SITE_USER} · password {SITE_PASS}",
            f"Full platform: {SITE_URL}",
            "Sales narrative: college & international staffs that need opponent tipping intel without building CV in-house",
            "MLB clubs are likely to build internally — Preflight partners where external advance coverage is the gap",
            f"Showcase ({SHOWCASE_UNLOCKED}) unlocked for demo · Contact: colby.morris08@gmail.com · @colbymorris08",
        ],
        size=13,
        space=8,
    )
    fit_picture(
        s,
        asset("roupp_sinker_vs_curve_deck_comparison.png"),
        Inches(7.1),
        y,
        Inches(5.7),
        Inches(2.7),
    )
    fit_picture(
        s,
        asset("moreno_catcher_setup_deck_comparison.png"),
        MARGIN_X,
        Inches(5.15),
        Inches(6.0),
        Inches(1.85),
    )
    # Auth reminder card
    add_card(s, Inches(6.7), Inches(5.15), Inches(6.1), Inches(1.85), fill=GREEN_BG, border=ACCENT)
    _, tf = _textbox(s, Inches(6.9), Inches(5.4), Inches(5.7), Inches(1.4))
    p = tf.paragraphs[0]
    p.text = "Request Pilot / Schedule Audit"
    _set_run_font(p.runs[0], size=18, bold=True, color=TEXT)
    p2 = tf.add_paragraph()
    p2.text = f"{SITE_USER} / {SITE_PASS}"
    _set_run_font(p2.runs[0], size=16, bold=True, color=ACCENT)
    p3 = tf.add_paragraph()
    p3.text = "colby.morris08@gmail.com"
    _set_run_font(p3.runs[0], size=14, color=TEXT)


BUILDERS = [
    slide_title,
    slide_problem,
    slide_workflow,
    slide_spot_diff,
    slide_roupp,
    slide_global,
    slide_moreno,
    slide_pipeline,
    slide_finetune,
    slide_publishing,
    slide_coverage,
    slide_glossary,
    slide_limits,
    slide_cameras,
    slide_signal_floor,
    slide_timing,
    slide_tiers,
    slide_market_cta,
]

SLIDE_TITLES = [
    "Title / Auth / Finished Arms",
    "Problem — 400ms Window",
    "Operational Workflow 01–04",
    "Spot the Difference + Roupp Hero",
    "Roupp Case Study",
    "Global League Benchmarks",
    "Moreno Catcher Setup",
    "CV Pipeline",
    "Fine-Tune Part Labeling",
    "Publishing Workflow",
    "Coverage Inventory (79 Arms)",
    "Glossary",
    "Broadcast Limits vs Enterprise",
    "Multi-Angle Cameras",
    "Signal Floor / 2 of 5",
    "Full-Staff Timing (~2.5h)",
    "Tiers of Access 1–4",
    "Market CTA — College & International",
]


ASSET_FILES = [
    "roupp_sinker_vs_curve_deck_comparison.png",
    "roupp_cu_curve_still.png",
    "roupp_si_sinker_still.png",
    "roupp_cu_curve_set.png",
    "roupp_si_sinker_set.png",
    "moreno_catcher_setup_deck_comparison.png",
    "moreno_ff_fastball_setup.png",
    "moreno_ch_changeup_setup.png",
    "fine_tuning_parts_labeling.png",
    "sample_roupp_si_f132.jpg",
    "sample_moreno_ff_f096.jpg",
    "sample_roupp_cu_f090.jpg",
]


def sync_assets() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sources = [DECK_ASSETS, OUT, Path("/Users/colbymorris/Downloads/Preflight_Sales_Deck")]
    for name in ASSET_FILES:
        if (OUT / name).exists():
            continue
        for base in sources:
            src = base / name
            if src.exists() and src.resolve() != (OUT / name).resolve():
                shutil.copy2(src, OUT / name)
                break


def build_pptx(path: Path | None = None) -> Path:
    sync_assets()
    path = path or (OUT / "Preflight_Sales_Deck.pptx")
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    n = len(BUILDERS)
    for i, builder in enumerate(BUILDERS, 1):
        builder(prs, i, n)
    prs.save(path)
    return path


def main() -> None:
    path = build_pptx()
    size_mb = path.stat().st_size / (1024 * 1024)
    print(f"Wrote {path} ({size_mb:.1f} MB)")
    print(f"Slides: {len(BUILDERS)}")
    print(f"Arm counts: finished={FINISHED_ARMS} tips+video={TIPS_PLUS_VIDEO} tips-only={TIPS_ONLY}")
    print(f"Showcase={SHOWCASE_UNLOCKED} CHC={CHC_FULL_STAFF} COL={COL_FULL_STAFF} SD={SD_ENTERPRISE} clips={CLIPS_ON_SITE}")
    for i, title in enumerate(SLIDE_TITLES, 1):
        print(f"  {i:02d}. {title}")
    # Verify native (has shapes, not just pictures of slides)
    prs = Presentation(str(path))
    shape_counts = [len(s.shapes) for s in prs.slides]
    print(f"Native check: {len(prs.slides)} slides, shapes/slide min={min(shape_counts)} max={max(shape_counts)} avg={sum(shape_counts)/len(shape_counts):.1f}")
    # Open Finder
    try:
        import subprocess

        subprocess.run(["open", "-R", str(path)], check=False)
    except Exception:
        pass


if __name__ == "__main__":
    main()
