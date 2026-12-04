# Tip methodology: Roupp vs Ray / Straily / Scolari

**Status (2026-10-05 Mason Miller + top-5 publish):** Roupp remains **pinned showcase golden path** (5 live tips). **FDR / equal-strength “zero survivors” is NOT the publish gate**. Product bar: **eye-visible A/B on film**, with sep / cell-n / holdout≥base as ranking aids. Straily/Scolari/Miller tips are `tipsProtected` so later PoC merges cannot wipe them via the 75% floor.

| Arm | Sample | Contrasts at sep≥3× | Best raw held-out precision | Publish (visual QA) |
| --- | --- | --- | --- | --- |
| **Roupp** (control) | 252 / 8g (board 274) | 16 | 0.769 — `knee_flex_at_set` FC vs FF | **live 5 tips** (hand-built showcase; untouched) |
| **Mason Miller** | **105 primitives / 12g** (CF; runner-on-2nd heavy) | — (FDR 0 survivors) | flare SL vs FF **1.000** from second (sep **2.0×**) | **live 5 tips** — flare/set-depth/forearm from second; stance/hand-gap stretch |
| **Ray** | expanded 2026 Savant | 23 (prior report) | prior windup SI/SL ~0.81 collapsed after expand | **unpublished** (optional; no eye-confirmed tip this pass) |
| **Straily** | **473 / 9g** (2019) | 1 | 0.556 drift CH vs SL (rejected: not eye-readable) | **3 tips** — height/rise/rise-above-elbow CH vs SL (wanted 5; only 3 cleared readable floors) |
| **Scolari** | **441 / 25g** (Synergy) | 12 | 0.640 rise SL vs CH | **5 tips** — set FF vs CU; rise SL vs CH; rise FF vs CH; flare SL vs CH; set CU vs CH |

Scorer (exploratory): `scripts/equal_strength_publish.py` → `runs/equal_strength_publish_report.json`.
Visual publish report: `runs/visual_qa_publish_report.json`.
**Do not** run `equal_strength_board_sync.py` to clear tips — that script still treats FDR survivors as the only clearers.

### Why the previous bar report could not answer the question

`runs/equal_strength_bar_report.json` scored holdout as a **median-threshold balanced accuracy** over pitch-type pairs. **Roupp fails that test on all 4 of his own candidates.** A bar the reference arm cannot clear cannot tell you whether anyone else reaches reference strength — it only shows that the auto mine does not reproduce hand-built showcase cards.

Roupp's live cards report a different quantity. `confidence: 0.886` on tip 1 is the card's own `fires_vs_random`: *"Elevated glove apex yields 88.6% curveball execution (vs 44.5% baseline)"* — **when the cue fires, how often is it right**, which is exactly `publication_eval.evaluate`'s `precision`, fit on discovery games and read on disjoint holdout games. The scorer now uses that metric and includes one-vs-REST contrasts, since Roupp's cards are "CU vs SI/CH" and "SI vs Arsenal" rather than pure pairs.

It also applies the multiplicity guard the pipeline already uses on differences: a one-sided binomial test per cell against its own base rate, then BH-FDR at q=0.10 across that arm's visible family. 400+ cue × contrast cells are scored per arm, so a few landing above 0.75 is what chance alone produces — and that is exactly what the uncorrected pass produced (Ray 2, Roupp 1), all of which vanish under FDR.

### What this says about the sample-size theory

Ray now carries **1175 pitches over 16 games — 4.7× Roupp's sample** — and still produces zero separable tips. More film is therefore **not** the binding constraint for Ray. The constraint is that the CF glove/posture cue family does not carry a held-out, multiplicity-robust signal for these three arms at any sample reached so far. Straily (1 visible contrast from 473 pitches) is the one arm where volume is still plausibly binding.

---

## 1. Side-by-side process comparison

| Dimension | **Landen Roupp** (elite) | **Robbie Ray** | **Dan Straily** | **Cal Scolari** |
| --- | --- | --- | --- | --- |
| **Path** | **Pinned showcase golden path** (`populate_showcase_players` + `PINNED_PITCHER_*`) | **Auto weaker PoC** (`run_poc` + Padres completer) | **Auto weaker PoC** (`run_poc` quota/games) | **College Synergy auto** (`run_college_synergy` + discern) |
| **Ingest** | Savant CF, quota mix · Oracle Park 2026 | Savant CF, quota · 2026 Padres | Savant CF · **2019** (last full MLB year) | Synergy Oregon NCAA events API |
| **n (board / run)** | Board **274** pitches / 8 games; run `n_tracked≈250` | **266** / 8 games | Was **192** / 8 games; expand targeting **~18 games / ~1000 pitches** (in flight) | Was **39**; expand → **86 tracked / 120 clips** (pool ≈539) |
| **Feature set** | Rich lift/set vocabulary (elevation, hand depth, settle tempo, pocket flare, drift) + visual copy | Generic PoC cols (`glove_vs_belt_*`, `glove_flare_*`, `wrist_speed_*`) | Same generic PoC cols | Same + college discern one-vs-rest |
| **Tip IDs / schema** | `lead_landen_roupp_*` with `separation_floor_multiples`, `what_to_spot`, anchors, `video_spec` | `auto-*` thin cards; no separation floors | Former `auto-*` (cleared) | Former `college-*` (cleared) |
| **Strata** | Stretch + situation matrix; showcase tips are visually scoped | Thin runner/delivery cells (e.g. 1b n=6–12) | Thin cells; pose-windup×1b artifacts | Few games (was 2; now 3); no game holdout |
| **Holdout** | Showcase validated as `out_of_sample_holdout`; board **pickConfidence 0.882** | Sanity **failed holdout**; `holdout_model_acc=0.192` | Sanity **failed holdout + placement**; holdout 0.125 | Sanity **failed holdout + volume**; no train/test games |
| **Visual QA** | Hand-confirmed A/B (`roupp_cu` vs `roupp_si` / `roupp_ch`); apex anchors; product screenshots | Auto exemplar wiring; tips didn’t read as real tell | Direction/polarity conflicts; CU n tiny | nType 3–5; no Roupp-level A/B confirm |
| **Pin / protect** | **`pinned: true`**, `tipsProtected`; merge skips overwrite | Not pinned | Not pinned | Not pinned |
| **Publish bar applied** | Cleared elite bar → **live 5 tips** | **Below bar → unpublished** | **Below bar → unpublished** | **Below bar → unpublished** |
| **Verdict** | **Roupp golden path** | **Auto weaker path** | **Auto weaker path** | **Auto weaker path** (college) |

---

## 2. Why Roupp looks elite / correct

Specific, not vibes:

1. **Different publishing pipeline.** Live tips are **not** the auto `disc-*` / `auto-*` rows from `runs/landen_roupp_poc/report.json` (that run itself fails the sanity holdout check). Live tips are **hand-built showcase leads** merged via `generate_showcase_players()` and protected by `PINNED_PITCHER_IDS`.
2. **Separation floors.** Tip1–2 at **5.9×** floor; tip4 **4.2×**; tip5 **3.1×** — magnitudes a scout can see on CF video.
3. **Sample per type.** Tip1 `n=274`, `nType=122` (CU); other tips `n` 120–186 with usable `nType` — not 6-pitch cells.
4. **Verifiable copy + video.** Each tip has `what_to_spot` / `direction`, phase timing, A/B anchors (e.g. CU@3.00s vs SI@2.10s), and labeled contrast videos.
5. **Board confidence matches the story.** `holdoutAccuracy` / `pickConfidence` **0.882** on the dossier — not the auto-run’s 0.147 holdout accuracy.
6. **No conflicting polarity.** One coherent mechanical story per contrast (glove elevation, hand depth, tempo, flare, drift).

---

## 3. Why Ray / Straily / Scolari look worse

### Robbie Ray (was published; now unpublished)

- Same Savant ingest scale as Roupp (~266 pitches) but **tips came from auto mine**, not pinned showcase.
- Tip cells **n = 6, 12, 20** — far below Roupp tip1 `nType=122`.
- Sanity: **holdout failed** (`unvalidated` disc tips; train/test game lists empty in split metadata).
- Board `holdout_model_acc = 0.192` while tip cards claimed ~80%+ confidence — classic overfit-to-thin-slice look.
- Schema missing `separation_floor_multiples`, `what_to_spot`, visual anchors — so the UI felt “stat-y” not “scout-able.”
- **Verdict:** treat like Straily — unpublish and only republish after Roupp-aligned rework.

### Dan Straily

- Season constraint: Savant has **2016–2019** (plus thin **2022**); current PoC used **2019** only.
- Former Tip1: FF vs SL glove_vs_belt on **pose-windup × 1b, n=6** → delivery_type artifact.
- Former Tip2: SL vs CU with **tiny CU** and **opposite glove polarity** vs Tip1 for SL.
- Sanity: **holdout + placement** failed (median gap to delivery too large on older CF).
- **Expand status:** 2019 `--games 18` re-pull running (~966 pitches); tips stay cleared until bar passes.

### Cal Scolari

- College Synergy path: discern **one-vs-rest**, historically **no game holdout**.
- Was **n_tracked=39** (failed volume min 40); former tips `nType` **3–5**, one tip precision **0.571**.
- **Expand status:** re-pull `--max-clips 120` → **86 tracked / 120 clips**, `n_pool≈539` available for further growth. Tips remain unpublished.

---

## 4. Elite / verifiable bar (Roupp-aligned)

A tip may publish only if **all** of the following hold. Otherwise leave `tips=[]` and keep `unpublished_audit`.

| Gate | Requirement (match Roupp intent) |
| --- | --- |
| **Volume** | Pitcher `n_tracked ≥ 150` (college: prefer ≥120 with ≥4 distinct games) |
| **Per-type** | Tip `nType ≥ 25` (hard floor); prefer ≥40 like Roupp CH tip |
| **Cell n** | Contrast cell `n ≥ 60` (reject n≤20 auto tips) |
| **Separation** | `separation_floor_multiples ≥ 3.0` (Roupp tip5 floor); prefer ≥4 for tip1–2 |
| **Holdout** | Game-level train/test disjoint; tip confidence = **held-out** accuracy ≥ **0.75**; sanity `holdout` check passes |
| **Visual A/B** | Human confirms tell on CF A/B at locked anchors; copy matches polarity |
| **Polarity** | No two published tips that reverse the same feature’s direction for the same pitch type |
| **Schema** | Showcase-grade fields: `what_to_spot`, `direction`, `separation_*`, anchors, labeled `videoA`/`videoB` |
| **Pin rule** | Only pin after visual QA; Roupp stays pinned and must not be overwritten by remine/merge |

Auto `auto-*` / thin `college-*` tips that only clear a 75% in-sample floor are **exploratory**, not publishable.

---

## 5. Apply the bar + re-run plan

### Applied 2026-10-04

| Arm | Action |
| --- | --- |
| **Roupp** | **Untouched / pinned** (5 tips) |
| **Ray** | **Unpublished** — sample is large enough; **holdout precision 0.721** is the blocker |
| **Straily** | **Unpublished** — CU still nType=14; only precision hit is a majority FF posture-lean with **no visual A/B** |
| **Scolari** | **Unpublished** — volume ok (441/25g); **holdout precision 0.696** is the blocker |

### What would still be needed (do not publish around these)

1. **Ray** — Finish remaining 2026 catalog only if a contrast actually crosses 0.75 **and** A/B confirms. Extra n has not moved holdout much (0.62–0.72).
2. **Straily** — 2016–2018+2022 video + keep clips for visual QA. Do not publish FF-vs-CH lean on +5pp over a 77% fastball prior.
3. **Scolari** — New features or a real one-vs-rest tell; current sep≥3× cells do not hold out.

### Publish rule for merge / Pages

- `merge_demo` must not reintroduce Ray/Straily/Scolari tips while `unpublished_audit` is set or sanity fails.
- Push Pages when board tip lists change (unpublish or elite republish). Do **not** force-publish weak auto tips to “fill” the team.

---

## Quick reference: golden vs weak

```
Roupp live tips  = showcase golden path (pinned, separation floors, visual QA)
Roupp auto run   = also fails sanity holdout — do not confuse with live tips
Ray / Straily    = Savant auto PoC (weak cells / holdout) → unpublished
Scolari          = Synergy college auto (volume / holdout) → unpublished
```
