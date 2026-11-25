# Project A — Seeing the error: a physical gaze-estimation pipeline with swappable parts

**Problem statement (draft):** The literature tells us where a geometric eye tracker's error comes from, and roughly what shape each part has. Can a physical pipeline with swappable components make each error source visible and measurable, so that an error budget can be built and compared with what the literature predicts?

Status per section: ✅ material exists · 🟡 partly · ❌ missing. F-numbers are in [research/findings.md](../../research/findings.md).

## 1. Introduction (~1.5 pages)
- Why gaze error matters: head-mounted trackers, the 0.5–1° claims vs real use.
- Known sources of error, and the gap: they are rarely shown separately, on one rig.
- Problem statement, contributions, and the relation to Project B (same rig and code).

## 2. Background (~5 pages)
- 2.1 The eye: optical axis vs visual axis (kappa); pupil, iris, cornea; refraction. 🟡
- 2.2 Camera geometry: pinhole model, K, lens distortion, calibration (Zhang; Hartley & Zisserman). 🟡
- 2.3 Pupil detection: classic (Hough, ellipse fit) vs learned (EllSeg). 🟡
- 2.4 Geometric eye models: Świrski 2013 (ellipse → 3D circle → eyeball), pye3d with refraction correction. 🟡
- 2.5 From gaze direction to a gaze point: depth, calibration distance, parallax in head-mounted trackers. 🟡
- 2.6 Error sources from the literature, with their expected **shape** (constant, shrinks with distance, grows off-centre, random): the table that the results are checked against. ❌ (needs the literature per row)

## 3. System (~6 pages) — shared with Project B
- 3.1 The rig: chin rest, IR eye camera at 30° below the eye, C525 scene camera above; measured offsets. ✅ (`docs/guide/2-the-rig.md`, `img/rig.svg`)
- 3.2 Calibration: lenses (F6, F7), tag sizes and corner refinement (F9), rig measurements. ✅
- 3.3 Recording protocol: warm-up, calibration target, 3×3 boards at 1, 2 and 3 m, timestamps. ✅
- 3.4 Processing: undistort → crop → EllSeg → pupil checks → pye3d (lens-centre and square-pixel corrections, fixed eyeball) → rig frame → kappa → gaze point → error. One figure of the chain. ✅
- 3.5 Error metric: angle at the scene camera; known depth vs "assume 1 m"; median per target after settling (ADR 0003). ✅
- 3.6 Swappable components and switches (the table of what can be turned on or off). ✅

## 4. Validating the pipeline (~2 pages)
- Null test: a perfect synthetic eye comes out at 0.0002° (F1, F11, F14), so any error seen later comes from the world, not the code. ✅
- Pitfalls found on the way, and how they were solved: pye3d's symmetric-ellipse failure (F3), confidence thresholds (F4, F8), square pixels (F10). ✅

## 5. Experiments (~1.5 pages)
- Sessions: subject, number of runs, distances, frames used and dropped. 🟡 (final recordings 25 Nov)
- Component swaps: refraction, lens centre, square pixels, undistortion, crop, pupil checks, fixed eyeball; known depth vs assume 1 m. ✅

## 6. Results (~6 pages)
- 6.1 The error per target and per distance: 3–5° median at 1–3 m, spread between runs. ✅ (`report-figures`)
- 6.2 What each component changes (one table: switch → change at 1 / 2 / 3 m). 🟡 (F16–F18; needs all runs)
- 6.3 Parallax: the shift matches the prediction (b × |1/d − 1/1 m|), and why the error's size hides it (signed errors). ✅ (F18)
- 6.4 Error by grid position (centre / edges / corners). ✅
- 6.5 Where the big errors came from: wrong blob (F12), pupil jumps (F13), drifting eyeball (F17). ✅
- 6.6 **The error budget**: contributions per source vs the literature's table (2.6). ❌ (needs the growth curves from the simulator: see Project B, and the meeting on 25 Nov)

## 7. Discussion (~3 pages)
- Does the budget match the literature in size and shape?
- The unexplained constant upward offset (2–3.6°) and pye3d's varying eyeball depth.
- Limitations: one subject, chin rest, three distances, one eye, the rig measured by hand.

## 8. Conclusion and future work (~1 page)
- Components not swapped (Hough, multi-depth calibration), more subjects, a head-mounted version.

## Appendices
- Reproducing: commands, session list, software versions (OpenCV 4.x pin, F5).
- Decision log summary (DECISIONS.md, ADRs).
