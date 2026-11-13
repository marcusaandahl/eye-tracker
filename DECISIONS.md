# Decisions

Project decisions. Technical decisions go in `docs/adr/`.

## 2026-11-03 — Scoping grill (rounds 1–5)

1. **Project B = error injection, framed around parallax.** Geometric gaze papers report zero parallax error in simulation; B builds a simulation that reproduces real-world, parallax-shaped error, validated against real measurements.
2. **Order of work:** shared core verified by a null test (≈0°) → build rig and record real data → real pipeline end to end → full simulation with error injection. A compromise between supervisor's "real first" and simulation first.
3. **OVERVIEW.md stays in my own words.** Only selected parts of the committed (AI-generated) version are merged in, short.
4. **Fresh start.** No code copied from `~/projects/et2/archive`; it is reference/inspiration only.
5. **Hardware:** 2 loose IR cameras, rig built by me (rigid frame + chin rest, not head-worn). Using two eye cameras and no scene camera is ruled out. Whether IR camera 2 can be the scene camera or a webcam is added is **open — pending camera specs.**
6. **Step ② uses pye3d for both models:** Świrski = pye3d with `apply_refraction_correction=False`, pye3d = refraction on. Error is injected via `sphere_center` / eye radius.
7. **pye3d install:** build from source on Python 3.13 (half-day limit), fall back to Python 3.11. No arm64 wheels exist (0.3.2 ships macOS x86_64 ≤ cp311 only).
8. **Own simulator**, inspired by PyEtSimul but not built on it. v1: eyeball, pupil, kappa, eye camera, scene camera, targets → ellipses + ground truth, **no corneal refraction**. v2 adds refraction.
9. **The simulator visualises (3D sphere, pupil, rays) but never renders eye images.** EllSeg error enters the simulation as ellipse noise.
10. **EllSeg error model from OpenEDS** (annotated pupils). Hand-annotated own frames are the backup. Error depends on gaze angle/occlusion, not uniform noise.
11. **Pupil detectors:** EllSeg (main) + Hough (simplest baseline). RS only if time.
12. **Step ③ in simulation:** uncorrected baseline, known depth, multi-depth calibration, vergence, ray casting. Stereo dropped. CorNN/CalNN parked (maybe later). Mike Land is history, not a component.
13. **Swap one component at a time,** plus a few combined runs (all switches on, a couple of pairs) to check whether errors actually add up. If they don't, that is a finding.
14. **Comparisons run only once everything is built,** one thing at a time. No parallel OpenEDS track.
15. **6 Nov milestone = shared core + null test passing.** Rig is built the weekend of 7–8 Nov.

## 2026-11-07 — Camera round (round 6)

16. **Scene camera: IR camera 2, if it decodes an AprilTag at 0.5, 1, 2 and 3 m** (focused at ~1.5 m). Otherwise buy a USB webcam. Colour score ~4.5 suggests it sees some visible light.
17. **12.5 fps is enough:** the protocol is steady fixations, averaged over frames.
18. **EllSeg's poor performance at long camera–eye distance is accepted and noted.** The rig simulates head-mounted, so the eye camera sits close, like OpenEDS. Cropping around the eye is a backup idea.
19. **Lock focus, then calibrate intrinsics** (checkerboard), for both cameras. Recalibrate only if a lens is touched.
20. **EllSeg error model: both** fully visible OpenEDS pupils (base noise) and artificial eyelid occlusion on those frames (error vs fraction covered).

## 2026-11-07 — Rig round (round 7)

21. **Scene camera offset is adjustable** (2–3 mounting positions, e.g. 2/4/6 cm) so the parallax lever b is an experimental variable.
22. **Eye camera below the eye, angled up ~30°, close (eye fills frame).** Start there; later deviate slightly from it to see how camera pose affects results.
23. **Scene camera above the eye camera, facing the opposite direction, at a known offset to the eye camera** (not necessarily on the forehead line).
24. **Chin rest, monocular, dominant eye.** Non-dominant eye as an extra experiment if time allows.
25. **Eye illumination: the camera's built-in IR LEDs.**
26. **Targets:** 0.5, 1, 2, 3 m × 3×3 grid (~±10°), calibration at 1 m, AprilTag on every target.
27. **Next week:** Tue–Wed build rig, rest of Wed shared core, Fri 13 Nov first real recording A–Z before the 11:00 supervisor meeting, then continue real error-vs-distance measurements.

## 2026-11-07 — Round 8

28. **Target grid ±15° at 0.5–2 m, ±10° at 3 m**, so the refraction pattern (error growing off-centre) is measurable.
29. **Camera-to-camera offset from the mount design, checked with calipers** (≈ ±1 mm, ±1–2°). Mirror calibration dropped. The residual is the "camera not quite where you think" row.
30. **Eye-camera deviation experiment: tilt only, 20° / 30° / 40°**, marked on the mount, after the main pipeline works.
31. **Scene-camera AprilTag test: Tue 10 Nov morning**, before building.
32. **Friday 13 Nov plan:** Wed afternoon = shared types, pye3d build, recording script, synthetic null test written. Fri before 11:00 = run null test, lock focus, calibrate lenses, record raw session. Fri afternoon = process A–Z → first real error-vs-distance figure. No A–Z before the meeting is required.

## 2026-11-10 — Scene camera confirmed

33. **IR camera 2 is the scene camera** (supervisor's recommendation too). No webcam. The AprilTag test is still to do (Thu evening or Fri).
34. **Lower resolution raises frame rate to ~30 fps.** Not adopted yet; a possible later option.
35. **Rig is designed on 10 Nov and printed and built on 11 Nov.**

## 2026-11-11 — Corrections

36. **No fixed b positions.** The scene camera is re-levelled for every subject/session (it depends on the eye and face), and b is measured each time. The error from that adjustment is expected to show up in the results. Replaces the "2–3 mounting positions" part of decision 21.
37. **Lens-centre (principal point) offset: corrected by default, with an on/off switch** so its effect can be measured. pye3d alone assumes the image centre.
38. **A bias pye3d adds even on perfect data is reported**, and becomes the floor of the error budget.
39. **Tag test includes a tape-measure check:** a flat, rigid tag, square to the scene camera, at taped floor marks 0.5/1/2/3 m. Compare the reported distance with the tape. That error is the error of the ground truth itself.
40. **Recording layout: targets come to you.** The rig and head stay put the whole recording. The 3 m grid is on the wall; boards with the 2, 1 and 0.5 m grids go on a stand at their floor marks, one at a time. Board widths ≈ 110, 55, 30 cm; wall grid ≈ 110 cm.
41. **Distances are recorded close to far:** 0.5 → 1 → 2 → 3 m. The calibration target is fixated during the 1 m part; processing finds it there regardless of order.

## 2026-11-12 — PRD 02 review

42. **Focus is locked with the camera's screws. Lens calibration (K + distortion) is done once per camera**, and redone only if focus or lens is touched. Remounting the camera changes only the rig measurements.
43. **Lens calibration uses ~10–20 views** of the checkerboard (minimum 2 per Zhang 2000), covering the image edges. The script grabs frames while the board is moved for a minute or two.
44. **Recording order: warm-up → calibration target (centre of 1 m board) → 1 m grid → 0.5 m → 2 m → 3 m.** Replaces decision 41. Kappa is known first, so live feedback becomes possible.
45. **Tag test is a one-time project test** (can the scene camera read tags at every distance; how accurate is the reported distance). Redo only if the scene camera's lens or calibration changes. Each recording checks automatically that the expected tag is visible.
46. **The recording script gives step-by-step instructions to both subject and helper; space advances to the next step.**
47. **The trial recording is solo, with the 1 m board only (all 9 targets).**
48. **Record and preview at full resolution; frames are downscaled only for EllSeg.**
49. **Instructions are spoken aloud** (macOS `say`) and shown on screen for the helper. **Space** = next step, **Enter** = repeat the current instruction.
50. **Live gaze view gets its own PRD 05** (inside the recording script, reusing PRD 03's code). Not needed for Friday.
51. **PRD 03 computes both depths:** "assume 1 m" (calibrated depth, the main line) and "known depth" from the tag. The gap between them is the parallax effect.
52. **Parked until the current plan is complete:** reducing error in the rig measurements (b, eye-to-eye-camera distance), e.g. glints or mirror calibration.
53. **Tag decoding confirmed** with `tools/camview.py` on the printed PDFs (IDs 0–4 all read). The distance-vs-tape part of the tag test waits for the scene camera's lens calibration.
54. **PRD 04 approved.** All four written PRDs (01–04) are approved; next is a grill on them, then issues.
55. **Tag range:** tags decode reliably up to ~1 m, shakily beyond. Re-test 0.5–3 m on Fri 13 Nov; if 2–3 m is bad, ask the supervisor about a webcam as scene camera.
56. **Rig v1 as built:** eye camera ~5 cm away, tilted ~40° up (±2–3°, at worst 5°), the tilt EllSeg needed. Scene camera may tilt down up to ~10°; fix in rig v2.
57. **Issues are thin end-to-end paths**; issue 1 is the solo 1 m trial from calibration to error.
58. **Friday 13 Nov goal:** both lenses calibrated and a solo 1 m recording processed into an error.
59. **PRD 03 also writes a gaze video:** the scene video with a gaze dot on every frame that has one. PRD 05 stays the *live* view during recording, after kappa is measured; written after Friday.
60. **pye3d is built from source on Python 3.13 (arm64)** against `eigen@3` ([ADR 0001](docs/adr/0001-build-pye3d-from-source.md)).
61. **Gaze video draws two dots:** green = known depth, red = assume 1 m; the expected target is outlined yellow.
62. **Issues live on GitHub** (`marcusaandahl/eye-tracker`); `docs/issues/` removed.
63. **Both camera tilts are measured each session** with a phone inclinometer and saved with the rig measurements.
64. **Eye-camera tilt experiment parked** until after Friday; candidate angles 40° and 50° (10° steps; 30° doesn't work with EllSeg).

## 2026-11-13 — Issue #1 round (Q11–Q15)

65. **Issue #1 is tested at four seams only:** ellipse converters (round trip), angular error (hand-worked angles), lens-calibration and rig files (save → load), and the pye3d wrapper through the null test (refraction off and on, plus a 15 px lens-centre offset). Undistortion is tested in #4, where images first appear.
66. **Null-test geometry:** 640×480, focal length 600 px (placeholder until #2), eyeball centre (0, 0, 50) mm, pupil 10.39 mm from it with 2 mm radius, straight ahead 40° from facing the camera; 5 s warm-up at 30 fps over ±20°, then a 3×3 grid at ±15°. Pass: 0.1° gaze, 0.5 mm eyeball centre.
67. **Error is an angle for now** (at the scene camera main, at the eye secondary; [ADR 0003](docs/adr/0003-angular-error.md)). **Parked, if time:** also report the error of the 3D gaze point itself (where the gaze lands, not just its direction).
68. **Packages live in `packages/{core,real,sim,analysis}` and import as `et_core`, `et_real`, `et_sim`, `et_analysis`** so they don't clash with other libraries.

## 2026-11-13 — Issue #1 round 2 (Q16–Q18)

69. **Refraction on is not a null test yet.** On a cornea-free eye it gives 4–12° and moves the eyeball 9.3 mm (research/findings.md F2), so issue #1 requires: refraction off passes; refraction on runs, and its bias is printed and pinned by a test. A true refraction-on null test waits for simulator v2. The 4–12° goes in the report.
70. **Rig measurements:** `scene_camera_position_mm` is measured **lens tip to lens tip** along the eye camera's axes (the optical-centre offset is a known, accepted error); **b is not stored**, it is computed from pye3d's eyeball centre; tilts are up = positive, written into every `rig.json` ([ADR 0002](docs/adr/0002-coordinate-systems.md)). An easier way to enter them: [#12](https://github.com/marcusaandahl/eye-tracker/issues/12).
71. **Error summary per target and per distance is built in #4**, where real data first exists; #1 keeps only the error functions.
72. **Future: sensors on the cameras** (inclinometers, and TBD sensors for the 3D position) so the rig measures itself: [#13](https://github.com/marcusaandahl/eye-tracker/issues/13). Parked.
73. **Report-worthy findings live in [research/findings.md](research/findings.md)**, numbered F1, F2, …
74. **pye3d's confidence thresholds are open to re-evaluation:** use EllSeg's ellipses as much as is reasonable, rather than accepting pye3d's defaults (0.98 / 0.8 / 0.7; findings F4).

## 2026-11-13 — Issue #2 round (Q20–Q25)

75. **Issue #2 is tested at three seams:** `calibrate` (synthetic views from a known lens), `find_corners` (a drawn, warped checkerboard), `is_new_view` (hand-made poses). The live camera loop is run by hand on the rig.
76. **Eye-camera board:** one A4 page with three 9×6 boards at 2, 3 and 4 mm squares, each with a scale bar; use the one the eye camera sees sharp and whole, glued flat to card or glass.
77. **Grabbing:** automatic when the whole board is found, sharp and new enough; Space forces a grab, Enter finishes; stops at 20 views.
78. **Self-check:** each run calibrates on all views and on each half separately, and prints how far apart the halves' `K` are.
79. **Calibration results live in the repo** (`calibration/<camera>.json`, with date and resolution); the grabbed frames in `data/calibration/<camera>/<date>/` (gitignored), so calibration can be re-run.
80. **Camera index 0 is always the eye camera, 1 the scene camera.** Scripts default to these.
81. **`calibrate-lens` guides tilting:** live tilt readout and a checklist (≥ 3 views tilted ≥ 30° each way: left, right, top, bottom edge away; all four image corners reached); Enter warns if unfinished; the result prints PASS/FAIL (halves gap < 2 % of fx, reprojection < 0.5 px). First calibrations were unstable (findings F6).
82. **Recalibration technique:** board fills about ⅓–½ of the image (eye camera: 4 mm board if sharp, else 3 mm held closer), tilts of 30–45° in every direction, all four corners swept.
83. **An unfinished view checklist means FAIL**, even if the halves agree (Q28). Enter-twice still finishes early, but the result doesn't replace `calibration/`.
