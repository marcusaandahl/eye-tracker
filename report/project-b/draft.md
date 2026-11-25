# Project B — Making a simulation as wrong as reality

**Problem statement (draft):** Geometric gaze pipelines are often shown with zero error in simulation, parallax included. What has to be wrong inside a simulation before it is as wrong as a real eye tracker, and wrong in the same *shape*? Goal: a list of the things that must be wrong, with sizes, checked against real measurements from Project A.

Status per section: ✅ material exists · 🟡 partly · ❌ missing. F-numbers are in [research/findings.md](../../research/findings.md).

## 1. Introduction (~1.5 pages)
- Simulation in eye tracking: synthetic data, the zero-error claim.
- Why a simulation that is "wrong like reality" is useful: predicting a design's error before building it, and an error budget without hardware.
- Problem statement, contributions, the link to Project A (the real measurements it is checked against).

## 2. Background (~4 pages)
- 2.1 Synthetic eyes and simulators in the literature (e.g. UnityEyes, NVGaze, RIT-Eyes) and what they leave out. ❌
- 2.2 Geometric gaze estimation in short (refers to Project A, or shared text). 🟡
- 2.3 Error sources and their expected shapes: the same table as Project A 2.6, seen as things to put **into** a simulation. ❌

## 3. The simulator (~4 pages)
- 3.1 A virtual copy of the rig: the same `rig.json`, lenses and protocol, and the same session files as a recording. ✅ (`docs/guide/6-simulator-and-analysis.md`)
- 3.2 The perfect eye: exact pupil ellipses and tag corners, with no images (decision 9), and the truth file. ✅
- 3.3 The same processing code as the real pipeline, so differences come from the inputs only. ✅
- 3.4 What it leaves out: images and pupil detection, the cornea (why it runs with refraction off, F2), distortion. ✅

## 4. The null result (~2 pages)
- A perfect simulated session comes out exact at known depth (F11, F14). ✅
- "Assume 1 m" gives pure parallax: 4–10° on this rig, matching the prediction (F14, F18). This is the baseline the other errors are added to. ✅

## 5. Putting errors in (~3 pages)
- The knobs: eyeball offset (before or after the kappa fit), kappa error, scene camera position and tilt; the explorer. ✅ (F15, explorer)
- What each knob looks like over distance: its shape (F15). ✅ for small sizes
- Knobs not built: noise on the pupil ellipse (EllSeg's error), cornea or refraction, uncorrected distortion, slip. ❌ (to agree on 25 Nov)

## 6. How the error grows (~4 pages)
- One knob at a time: error vs knob size vs distance (growth curves). ❌ **next week**
- The budget at realistic sizes (from the literature): each knob's contribution at 1, 2 and 3 m. ❌
- Do the errors add up? Combined runs vs the sum of single ones. ❌

## 7. Matching reality (~4 pages)
- The real error's shape from Project A: size per distance, signed vertical offset, grid pattern. ✅ (F16–F18)
- Which knob sizes make the simulation look like the real runs: fitted, not tuned by hand. ❌ **next week**
- What matches and what doesn't (e.g. can any knob make the constant upward offset?). ❌

## 8. Discussion (~2.5 pages)
- Is "wrong in the same shape" reached? Which sources are needed, which are not?
- Limits: no images, no cornea, one subject's real data, sizes taken from the literature.

## 9. Conclusion and future work (~1 page)

## Appendices
- Knob definitions and sign conventions; commands to reproduce each figure.
