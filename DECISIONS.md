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

## 2026-11-13 — Issue #3 round (Q29–Q35)

84. **Issue #3 is tested at four seams:** the solo 1 m protocol (order, IDs, spoken text), the step machine (fake keys + clock → segments), the tag check (a drawn tag found by ID, also with its fixation dot), and session save → load → check. Capture, `say` and the window are run by hand.
85. **Targets:** grid positions 0–8 row by row from the subject's top-left (4 = centre); 1 m board = IDs 9–17, **calibration target = ID 13**. One 80 mm tag per A4 page with a label and a **fixation dot at the tag's centre**; tags ~268 mm apart (tan 15° × 1 m), exact placement not needed (positions come from tag pose).
86. **Solo flow:** the voice says which target; Space while looking → tag check → 2 s recorded → tick sound → next. Enter repeats. Tag not seen → warning, target repeated. Warm-up: look slowly at each board corner, ~10 s.
87. **Video:** lossless FFV1 `.mkv` per camera via OpenCV (PNG frames as fallback), with a per-camera CSV of frame arrival times.
88. **Capture:** one thread per camera, frames stamped with the computer clock on arrival; live preview of both side by side.
89. **Rig entry:** the script writes a rig file into the new session folder, pre-filled from the previous session, waits for confirmation that it is filled in, validates it, then starts. Subject and eye are command-line arguments.
90. **Session folder:** `data/sessions/<YYYY-MM-DD_HHMMSS>_<subject>_solo1m/` (start time to the second, so folders never collide) with both videos + frame CSVs, `segments.csv`, `rig.json`, both lens calibrations, `session.json`; playback with labels and a printed check right after recording.
91. **No PNG fallback for video:** FFV1 is checked to round-trip bit for bit with the pinned OpenCV; if the writer ever fails, recording stops with an error ([ADR 0005](docs/adr/0005-session-format.md)). `segments.csv` has no `tag_seen` column: a segment only exists if the tag was seen at Space; visibility during the hold is checked in #4.
92. **Each session records the measured tag size** (`--tag-mm`, saved in `session.json`): the 1 m tags printed at 76.8 mm, not 80 mm, and tag distance scales with size. **1 m board:** if it is ~55 cm wide, tags go ~23 cm apart centre to centre (≈ ±13°) instead of 268 mm; exact angles come from tag pose.

## 2026-11-13 — Rig measurement change, video export trial

93. **The rig is measured from tilt axis to tilt axis**, not lens tip to lens tip (replaces that part of decision 70): the scene camera's tilt axis from the eye camera's (middle of each axis), in the level rig frame (x subject's right, y down, z forward), plus each camera's known tilt-axis-to-lens-tip offset from the mount design, plus both tilts ([ADR 0002](docs/adr/0002-coordinate-systems.md)). Old rig files are refused; their sessions still load and play.
94. **Every session gets a `side_by_side.mp4`** (`uv run export-session`, also run after `record-session`; Q36): eye | scene, time-matched on the shared clock, with the expected target outlined in yellow and its dot marked (where the diagonals cross). The `.mkv` files stay the originals; no single-camera MP4s. The measured gaze points (green = known depth, red = assume 1 m, DECISIONS 61) are added in #4.
95. **Rig mount offsets live in `rig.json`** with the rest (Q37), pre-filled from the last session. The first session's rig is re-measured in the tilt-axis format (Q38). `record-session` keeps opening `rig.json` in a text editor and waiting, with a `--skip-rig` flag that reuses the previous session's rig without asking. #3 closes after the user's push; then #4 (Q39).
96. **Calibration files for the rig and the tags, like the lenses:** `calibration/rig.json` is the default rig and the template for each session's `rig.json` (opened in a text editor before recording; `--skip-rig` uses it unedited), and `calibration/tags.json` holds the measured size of each printed tag batch (replaces `--tag-mm` from decision 92). **Rig v1 measured 2026-11-17:** scene tilt axis at (29.5, −250, 1.684) mm from the eye camera's (level rig frame), tilts eye +40°, scene 0°, tilt axis to end of lens holder 45.75 mm for both cameras; the focus-dependent holder-to-lens distance is still to be added (to recalibrate). 1 m tags: 80 mm printed as 76.8 mm.
97. **Q40–Q41:** the pivot-to-pivot offset is in the level rig frame, measured from the eye camera's tilt axis (tilt-independent); the 45.75 mm pivot-to-lens offsets run straight along each camera's viewing direction, in the camera's own axes, without the tilt: lens positions are computed as pivot + R(tilt) · offset. The 13 Nov session is expected to carry large errors (rig values measured afterwards, lens offset incomplete); it is a pipeline test, and the session is re-recorded on 18 Nov.

## 2026-11-17 — Issue #4 round (Q42–Q48)

98. **The processing is split into stages that save their output** (Q42), with **undistortion as its own explicit first stage** for both cameras: undistort → (eye) EllSeg → `ellipses.csv`; undistort → (scene) tags → `tags.csv`; then ellipses + tags → pye3d, kappa, rig, depths → `gaze.csv`, `results.csv`, `kappa.json`, `gaze.mp4`. Outputs in `<session>/processed/<run>/`. A synthetic session enters after the image stages.
99. **Confidence** (Q44, findings F8): frames with EllSeg confidence < 0.8 are dropped and counted per target; kept frames go to pye3d with confidence 1.0. The 0.8 is a setting.
100. **Kappa** (Q45): two angles (horizontal, vertical) between optical and visual axis in the eye's own frame, fitted on the calibration target (median optical axis vs eye → target). A fixed camera-frame rotation is a later comparison.
101. **Target position** (Q46): median of the tag's 3D position over the segment's scene frames, using the measured tag size (`tags.json`); frames without the tag are counted.
102. **Default run: refraction ON** (full pye3d), lens-centre correction on; flags for the other settings, each a separate run; both depths and both error angles always (Q47). Synthetic (cornea-free) tests run with refraction off (findings F2).
103. **`gaze.mp4`** (Q48): side by side, the eye feed with the pupil ellipse | the scene feed with the gaze dots (green known depth, red assume 1 m) and the expected target in yellow.
104. **Issue #4 is tested at six automatic seams** (Q43): rig transform (hand-worked lens positions), tag position (known 3D tag, real scene lens, within 1 mm), kappa (synthetic eye with known kappa: the visual-axis null test), per-target summary (hand-made table), end to end (synthetic session in the recording format, ≈ 0° at known depth), undistortion (a circle and points through the real eye lens). Real EllSeg frames and the video are checked by eye.
105. **Undistortion is switchable** (Q49): on by default, `--no-undistort` as a separate run; undistorted frames are computed on the fly, not saved.
106. **`EyeModel` corrects for square pixels** (default on, switchable like the lens centre): each ellipse is mapped exactly (affine) into pye3d's one-focal-length camera, stretching y by fx/fy about the lens centre (findings F10).
107. **EllSeg's pupil is checked, not just its confidence** (Q50, [#14](https://github.com/marcusaandahl/eye-tracker/issues/14)): darker inside than around it, inside its iris ellipse, clearly smaller than the iris; failures dropped and counted per target and reason.
108. **`side_by_side.mp4` shows the gaze once a session is processed**: the default run (`process-session` with no flags) also writes its gaze video as the session's `side_by_side.mp4`, and `export-session` draws the gaze when that run exists. Gaze points off the image are drawn as arrows at the edge.
109. **First fix for poor pupil detection: move the eye closer to the eye camera** (Q52), so the pupil is bigger in the image; re-check EllSeg on the new recording before building more. Pupil Labs' 2D pupil detector stays an option to compare against EllSeg ([#14](https://github.com/marcusaandahl/eye-tracker/issues/14)).
110. **Each target is held for 5 s, not 2 s** (Q53, findings F13); the 0.5 s settle stays. From the 18 Nov recording on.
111. **`et_core` holds everything without cameras, video or EllSeg** (Q54, Q60): protocol, `Segment`, tag sizes and tag geometry, the session files (`et_core.session`) and the gaze stage (`et_core.gaze`). `et_real` keeps cameras, recording, the guide, EllSeg, tag detection, undistortion and videos. The simulator (`et_sim`) depends on `et_core` only.
112. **Simulator v1 (#9)** (Q55–Q59): writes perfect tag corners into `tags.csv` so processing is the same code as for a real session, plus `truth.csv` (true eyeball centre, gaze and target per frame); each grid is centred on the scene camera's view, ±15° (±10° at 3 m), in the PRD 02 order; the eye sits where pye3d put it on 13 Nov (~41 mm from the eye camera along its axis) until re-measured; `uv run simulate-session` writes `data/sim/<date_time>_SIM_full/`, processed with `process-session --no-refraction`; tested by the end-to-end null test (≤ 0.1° at every target) and the truth check (eyeball centre ≤ 0.5 mm).
113. **#11 also draws the simulated eye camera's view** (Q61): a drawn eye with the exact pupil ellipse, so simulated sessions get a `gaze.mp4` too.
114. **The 4–10° "assume 1 m" parallax is kept as a real result of this rig** (Q62, findings F14); the scene camera's 250 mm height above the eye camera is to be confirmed at the 18 Nov re-measure, since it drives that error.
115. **#12 is finished as the editor flow** (Q64–Q65): `uv run edit-rig` opens `calibration/rig.json` in a text editor and checks it on Enter, like `record-session`'s rig step, without recording. No typed prompts, no plain-words read-back, no frame conversion (offsets are measured in the level rig frame, DECISIONS 93).
116. **The visual null test is the simulator's null session** (Q66–Q69): `uv run null-test` (packages/analysis, matplotlib) simulates the full recording from `calibration/`, processes it with refraction off, prints PASS/FAIL and saves four step figures (eye-camera ellipses, eyeball fit vs truth, gaze rays side/top, gaze point vs target) into `figures/<session>/`. One automatic test checks the figures are written and the numbers are null; what they show is checked by eye. The gaze stage now also writes `eyeball.csv` (every kept frame, warm-up included).
117. **3D view of a simulated session** (Q71–Q72, #11): an interactive plotly page, `figures/<session>/3d_view.html`, with its own "save as PNG" button set for report quality (no separate static file). It shows the eyeball (12 mm sphere), pupil disc, optical axis and line of sight, both cameras as view pyramids from their K, the 36 targets at tag size, and the median gaze ray per target, with a slider to step through the targets.
118. **`simulate-session --video`** (Q73): also writes a drawn `eye.mkv` (sclera, iris, the exact pupil ellipse) and `scene.mkv` (targets as labelled squares), already undistorted, so `process-session` makes a `gaze.mp4` for simulated sessions too. For watching only: EllSeg is never run on them (DECISIONS 9).
119. **#11 is tested at two seams** (Q74): the 3D page contains 36 targets, 2 cameras, 1 eye and one gaze ray per target (counted by name); in the drawn eye video the pupil's centre is within 1 px of the exact ellipse's. Looks are checked by eye.
120. **`view-3d` also works on real sessions** (Q76): where a simulation uses `truth.csv`, a real session uses what processing measured (pye3d's median eyeball centre, the median line of sight at the calibration target, the optical axis from it minus the measured kappa); default run: refraction on for real, off for simulated; `--run` picks another.
121. **The interactive explorer is a local Dash app** (Q81, [ADR 0007](docs/adr/0007-interactive-explorer.md)): `uv run explorer` opens it in the browser; sliders call the same `et_core` code as `process-session` (no second copy of the maths in JavaScript).
122. **Explorer layout** (Q82): knob panel on the left; the 3D view in the middle; error vs distance beside it (known depth solid, assume 1 m dashed, median of the 9 targets per board with their spread, a ±0.5° reference band); the per-target errors of each board below; and the eye camera's view with the pupil ellipses.
123. **Explorer knobs v1** (Q83): after pye3d, live in under a second: eyeball-centre offset (x, y, z mm), kappa error (horizontal, vertical °), a switch for applying the eyeball offset before or after the kappa fit, and rig measurement errors (scene camera position and tilt). Knobs before pye3d (ellipse noise, simulated eye position) re-run pye3d (~2–5 s) and come after v1.
124. **The explorer never overwrites data** (Q84): knob changes stay in memory and session folders are only read; "Save snapshot" writes the knob values and graphs to a new `figures/<session>/explorer/<date_time>/`; the same knobs are available as `process-session --knob ...` for batch runs.
125. **The explorer opens real sessions too** (Q85): the knobs then show how sensitive the real result is, and simulated curves can be overlaid on real ones (most useful after #6's full recording).
126. **Issues follow the explorer** (Q86): a new issue for the explorer ([#15](https://github.com/marcusaandahl/eye-tracker/issues/15), `fri 20 nov`); #10 becomes the first knobs, live in the explorer and as `--knob`; #7's figures reuse the explorer's graph code; PRD 04 gets the explorer as user stories.
127. **Kappa knob criterion in Fick angles** (Q87): a vertical kappa error of 0.5° gives 0.5° at every target; a horizontal one gives 0.5° × cos(elevation), checked against that formula (findings F15). Issue #10's first criterion is reworded to match.
128. **Explorer lives in `et_analysis`** (Q88): `explorer.py`, `uv run explorer`, with `dash`, and `kaleido` for saving PNGs on the server side.
129. **Explorer seam: one pure function** (Q89): `explorer_figures(track, knobs, overlay=None)` returns the 3D view, error vs distance, per-target errors and eye camera figures from memory; Dash only wires sliders to it. Layout is checked by eye from a headless screenshot. `build_3d_view` builds from the in-memory result; `view-3d` is unchanged.
130. **Snapshots never overwrite** (Q90): `save_snapshot` writes `knobs.json` and one PNG per graph to a new `figures/<session>/explorer/<date_time>/`, adding `-2`, `-3`… when that folder already exists.
131. **Explorer speed and launch tests** (Q91): one knob update on a full simulated session is asserted under 1.5 s (target under 1 s, real time reported); a launch test starts `uv run explorer` and checks the page serves every knob slider.
132. **Explorer follow-ups are two issues** (Q92): #15 closes as built; [#16](https://github.com/marcusaandahl/eye-tracker/issues/16) picks and compares sessions in the page, then [#17](https://github.com/marcusaandahl/eye-tracker/issues/17) polishes the UI; both `fri 20 nov`.
133. **Compare any sessions** (Q93): the page lists real and simulated sessions; one main session plus any number compared, each in its own colour on the error graph and in the 3D view; the knobs apply to all; `uv run explorer` with no folder opens the newest session; `--overlay` is removed.
134. **Session-picker seam** (Q94): a pure function lists the sessions that can be opened; `explorer_figures` takes the main track plus the compared ones; pye3d runs once per session however often it is picked (cached); the launch test covers the page.
135. **UI polish, checked by eye** (Q95): visible slider values and typed values, knobs grouped (eyeball, kappa, rig), a faint "no knobs" baseline, a kappa and per-board median table, the same board colours on every graph, a roomier 3D view, an "updating…" sign; existing tests must still pass.
136. **No simulation runs from the page** (Q96): choosing among existing real and simulated sessions is enough; new simulations stay on `uv run simulate-session`. Knobs before pye3d (DECISIONS 123) are dropped from the explorer.
137. **Explorer panels can be hidden and explained** (added to #16 by the researcher, 18 Nov): each graph is a panel that opens and closes (a closed one gives its room to the others), each graph's legend can be shown or hidden, and every panel and knob group has a "?" that explains on hover what it shows. Checked by eye; the launch test checks every panel has its toggle, legend switch and help text.
138. **#6 is recorded solo, without a helper:** the subject gets out of the chair to change boards between distances. Remaining 27 target tags printable from `tools/make_targets.py` (0.5 m 80 mm, 2 and 3 m 170 mm).
139. **0.5 m dropped** (researcher, 18 Nov: not testable on the rig): a full session is warm-up → calibration target → 1 m → 2 m → 3 m (27 targets + calibration). Tag IDs keep their distance numbers (2 m = 18–26, 3 m = 27–35).
140. **Scene camera is now a fixed Logitech C525 webcam** (camera 1, 1920×1080, 30 fps, colour; the eye camera is unchanged; the PS3 Eye is not used). It doesn't pivot, so the rig file stores its lens position measured from the eye camera's tilt axis as the "scene pivot", with a zero pivot-to-lens offset. Its lens is recalibrated; its autofocus must be locked first (OpenCV can't do it on macOS).
141. **The scene camera records at 1280×720, its lens scaled from the 1920×1080 calibration** (researcher, 20 Nov; replaces the parallel 1080p savers tried on 18 Nov, which were reverted): lossless FFV1 at 1080p saves only ~12 fps (81 ms a frame), 720p ~42 ms. The C525's 720p is its 1080p view scaled by exactly 2/3 (tag centres agree to 0.1 px), so each session stores the scaled lens (`LensCalibration.scaled_to`); the calibration itself stays at 1080p. The targets are placed so all are in the frame at 1, 2 and 3 m.
142. **Targets are held 3 s again instead of 5 s** (researcher, 20 Nov; replaces the hold time in decision 110), and the **eye camera is re-aimed to +30°** so the eye sits in the middle of its image (it was small at the bottom edge at +40°, and EllSeg fitted the iris; LOG 20 Nov).
143. **EllSeg runs on a crop around the eye** (Q100): a first pass on the whole eye image finds the iris; the pupil comes from a second pass on a 320×240 crop centred on that iris, fed to EllSeg at full resolution (the crop is EllSeg's input size; the whole-image pass halves the image). On three frames of the 20 Nov +30° session the whole-image pupil was wrong on two (36×50 and 39×79 px around a ~13 px pupil, confidence 0.87–0.92); cropped, all three sit on the pupil at confidence 0.99–1.00.
144. **The crop follows the eye** (Q101): each frame is cropped around the previous frame's iris; the whole-image pass runs only on the first frame and after a frame fails, so processing stays about as fast as one pass.
145. **#14's three checks stay as a safety net after the crop** (Q102): darker inside, inside the iris, smaller than the iris; built test-first, kept only where they still catch something once the crop is in.
146. **Labelled frames and before/after numbers come from the 20 Nov +30° session** (`2026-11-20_102839_S01_solo1m`, Q103), the rig the final recordings use.
147. **The solo run is 1 m → 2 m → 3 m, with a 10 s warm-up after each board change** (researcher, Q104): the subject leaves the chin rest to set up the next board, so the eye sits a little differently afterwards and the eye model settles on the new board's corners first. Replaces the 0.5 m step of decision 44's order (0.5 m dropped, decision 139).
148. **Kappa is measured once, on the 1 m centre target** (Q105), and used at every distance, as in decision 44.
149. **A board change continues only once a tag of the new board is seen** (Q106); nothing is recorded during it. `record-session` runs 1-2-3 m by default (`_full` folders, protocol `solo_full`); `--only-1m` gives the old 1 m run (`_solo1m`).
150. **On the chin rest, the eyeball is fixed after the first warm-up and the gaze comes from each pupil ellipse's shape** (Q109, issue #18, ADR 0008): on by default, switchable (`--no-fixed-eyeball`, runs named `_fixed-off`). Removes the flipped 2 m board (66° → 5.1°) at ~1° more median error at 1 m (findings F17). #18's criterion becomes "no flips, worst target under 10° at every distance".
151. **#7's report figures come from `uv run report-figures <session>`** into `figures/<session>/report/` (reusing the explorer's graphs, decision 126): error vs distance with each switch flipped once (refraction, lens centre, fixed eyeball), error by grid position (centre / edges / corners), and the parallax check. With 0.5 m dropped, the parallax check reads: the "assume 1 m" gaze point moves by b × |1/d − 1/1 m| at 2 and 3 m, shown both as the move and as signed vertical errors, since parallax adds to an error that is already there.
152. **The explorer's knob ranges are 10× wider** (researcher, 24 Nov): eyeball ±50 mm, kappa ±20°, scene camera ±100 mm and ±30° tilt, with the same step sizes, so large errors can be shown too. The number box still takes exact values.
153. **Report structure** (24 Nov, to discuss on 25 Nov): one draft per project in `report/project-a/main.tex` and `report/project-b/main.tex` (LaTeX). The system chapter (rig, calibration, recording, processing) is shared. Project A ends in the measured error budget compared with the literature; Project B ends in the budget at realistic sizes and the gap to the real error (no fitting tool; 24 Nov rethink).

## 2026-11-25/27 — After the supervisor meeting: experiments and PRDs 05–09 (Q110–Q136)

154. **Every experiment is one question, one command over all sessions, one plot** (Q110), built before the data exists and run on real and simulated sessions where it needs only ellipses and tags. Simulated test people are for building and testing only, never results: everything is re-run once the real sessions are recorded.
155. **The two research questions** (Q111): A: "How large is the error of a physical eye tracker, and how much does each part contribute?" B: "How far is a perfect simulated eye tracker from the real one?"
156. **Only recording faults exclude a session** (Q115): incomplete, target tags missing, no pupil found. Method failures (flipped gaze, wrong eyeball) stay in as a failure rate; the archived 13:35 and 25 Nov 12:07 runs come back.
157. **Five people, 5–6 full sessions each** (Q114, Q122): right eye, no glasses, one visit, leaving the chin rest between sessions, each session with its own kappa; the rig stays as it is. The researcher changes the boards for the others, who stay seated (small movements are fine, only fixation is measured); the researcher's own runs stay solo (Q121, Q121b). One participant has a very dark iris: results are given pooled and without them (Q123). Only the researcher's eye video is shown; others' data is used in results only, no consent form; whether that needs paperwork is asked of the supervisor (Q116).
158. **PRDs 05–09 are all written now, and recording (05) is built last** (Q131, Q132, Q136): order 06 → 09 → 08 → 07 → 05; every other PRD works on pilot runs and simulated test people alone. No "not written yet" PRDs: the old 05 (live gaze view) and the later-PRD list go to future work.
159. **Statistics are descriptive** (Q130): medians per target, run, person and pooled, with the spread between people and between runs; no significance tests with n = 5.
160. **E10's sizes are measured** (Q124): from the between-run spread per person (eyeball, kappa) and frame-to-frame ellipse wobble during fixation, literature values before the data; each error is swept from 0 to beyond that, up to the literature's upper values. **E11 is a Monte Carlo** (Q125): ~200 simulated people with every error drawn at realistic size, compared with the real five.
161. **E7 has three parts** (Q127): (a) polynomial vs geometry fitted and tested at the same distance; (b) a polynomial that also takes distance (from the literature); (c) fitted at one distance, tested at the others, checked against own error + predicted parallax.
162. **Every crop method must stay on the pupil** when the eye moves in the image (Q121b follow-up, Q134); part of E3.
163. **Polynomial from the pupil centre first, then true PCCR** (glint → pupil vector) if possible (Q117); PCCR is real-only.
164. **E9: how methods interact** (Q134): crop × detector × eye model × mapping on the same sessions.
165. **E4: a simple threshold + ellipse-fit pupil detector** next to EllSeg (Q135), also to tell whether the dark iris is EllSeg's problem.
166. **pye3d's eyeball centre and outline are drawn on the eye video** (Q128).
167. **E5: fixed eyeball** (Q112, Q126): pye3d as is, fixed after warm-up, fresh per board, on the seated data. No experiment is cut if time runs short (Q112).
168. **The way of working (PRDs → issues → test-first → ADRs/decisions) is one shared section in both reports' Method chapter** (Q129), with counts and one traced example.
169. **Out of scope** (Q118, Q119): TulipTag, and the video annotation tool for gaze evaluation.
170. **Plan sent for approval** (Q133): [docs/meetings/2026-11-27-plan.md](docs/meetings/2026-11-27-plan.md); PRDs drafted this week, implementation from Mon/Tue 30 Nov–1 Dec, recordings done next week, draft of both reports to the supervisor at the end of next week.
171. **Processing time is measured first** (Q137): each image setting is timed on one pilot run, then each participant's sessions are processed overnight straight after recording. If it is much slower than ~7 min a setting, E9 uses fewer combinations rather than being dropped.
172. **Both report outlines follow the approved plan** (Q138): the problem statements of decision 155, E1–E9 in Project A and E10–E11 in Project B as Method and Results sections with status markers, and the way-of-working section (decision 168) in both.
173. **Background reading in `research/`** (Q139): the distance-aware polynomial (2026-12-01-depth-aware-polynomial.md) and literature values for each error's realistic size (2026-12-01-realistic-error-sizes.md), the stand-in sizes for E10.
174. **Experiments are numbered as in the approved email** (Q140, plan approved by the supervisor): E1 total error, E2 component swaps, E3 glint crop, E4 simple pupil detector, E5 fixed eyeball, E6 kappa from 1–27 targets, E7 polynomial vs geometry, E8 parallax, E9 how methods interact (A); E10 one simulated error at a time, E11 all errors together (B). Decisions 154–170 and PRDs 05–09 use these numbers.
175. **E7(d): Mardanbegi & Hansen 2012's parallax predictions are checked on real and simulated sessions** (researcher, 1 Dec): zero at the fitting distance and faster growth for closer targets; error vectors along epipolar lines, uniform for a sideways/up-down camera offset and varying with a forward one; kappa barely affecting parallax.
176. **E7 polynomials** (researcher, 1 Dec; research/2026-12-01-depth-aware-polynomial.md): 6-term second order is the main one, 7-term (+x²y²) and third order for comparison; third order only where enough targets are pooled (10 terms > 9 targets on one board).
177. **E7(b) is tested two ways** (researcher, 1 Dec): leave one board out (fit on two, test on the third), and n targets per board (fit on n of every board, test on the other 9 − n of every board, n from the smallest that fits to 8).
178. **E7(c) is fitted at 1 m (main) and at 2 m (extra)** (researcher, 1 Dec), so there are targets both farther and closer than the fitting distance. Mardanbegi's ≥6-depth correction (thesis ch. 9) is not run (3 depths); it is summarised for reading in the research note.
179. **Issues are cut per experiment** (Q141): a few shared foundation issues, then one issue per experiment that delivers its plot end to end on pilot or simulated data; each issue gets its own grill round when started. About 20 issues: 06 (runner + batch + simulated test people, E1, E2, E5, E8), 09 (ellipse noise + target knob, realistic sizes, E10, E11), 08 (E6, E7(a, c), E7(b), E7(d)), 07 (glint crop E3, pye3d overlay, E4, E9, PCCR), 05 (quick-check command, recordings checklist).
180. **One deadline only: Sun 6 Dec** (Q142, Q142b): every issue (PRDs, experiments, recordings, the draft of both reports) carries the label `sun 6 dec`; no per-PRD dates. The build order (decision 158) stays.
181. **The researcher commits and pushes PRDs 05–09 first, then asks for the issues** (Q143), so the issues' PRD links work.
182. **Every valid session of the researcher (S01) is real data, not only pilot data** (researcher, 1 Dec; replaces that part of decision 157/PRD 05): the earlier full runs also count in the results, under the same exclusion rule (decision 156).
183. **Pilot runs for building, simulated test people for tests** (Q144): experiments are built and looked at on the researcher's real pilot runs; 5 error-free simulated people (own eyeball and kappa from literature ranges, one marked dark iris) are used only in automatic tests, for a known right answer and several participant IDs. Errors in simulation stay in E10/E11.

## 2026-12-01 — Issue #20 round (Q145–Q150)

184. **Batch processing is split** (Q145): `uv run process-all` (`et_real`) runs the missing image stages for every session and image setting asked for (default: undistort on, crop on); `uv run experiment` (`et_analysis`) computes everything after that in memory, pye3d once per session and setting (cached). No `processed/<run>/` folders are written for experiments.
185. **Recording faults per target** (Q146, refines decision 156): a session is excluded only if incomplete (steps missing); a target whose tag or pupil is never found is left out of that session and counted in `about.md`.
186. **Default sessions: every full 1-2-3 m session in `data/sessions/`** (Q147); the five 1 m-only runs moved to `data/sessions/archive/` (still usable if named); 13:35 and 25 Nov 12:07 moved back (decision 156).
187. **Pooled = each person weighs the same** (Q148): median per target → per board per session → median of a person's sessions → median over people.
188. **Simulated test people** (Q149): made by a function the tests call (temporary folder), subjects `SIM1`–`SIM5` in `session.json`, `SIM3` marked dark iris; `uv run simulate-people` writes them to `data/sim/` for looking at, never `data/sessions/`.
189. **Timing** (Q150): in #20, the two existing image settings (crop on, crop off) are timed on one pilot run and logged; new settings are timed in their own issues.

## 2026-12-01 — Issue #21 round (Q151–Q155)

190. **E1's figure** (Q151): left, error vs distance with one line per person (median of their sessions), each session as faint dots, the pooled median in bold, sessions above 15° shown at the top as ▲ with their value; right, error by grid position (centre / edges / corners) per board, pooled. Known depth only, at the scene camera; every line labelled, with a caption saying how the medians are taken.
191. **Pooled lines** (Q152): everyone solid, without the dark iris dashed (drawn once someone is marked).
192. **A target fails above 10°** (Q153, Q155): counted per person and board, in `results.csv` and the title; the 10° comes from #18 (decision 150) and sits in a gap of the real errors (none between 9.2° and 13.5°); not presented as a literature value.
193. **E1's `results.csv`** (Q154): one row per session × board, person × board and pooled × board (`level`), with median and worst error, targets used, failures and sessions.

## 2026-12-01 — Issue #22 round (Q156–Q159)

194. **E2's eight switches** (Q156): refraction, undistortion, lens centre, square pixels, crop, the "darker" and "size" pupil checks, the fixed eyeball; `--min-confidence` left out (a threshold, not a part).
195. **`process-all --also-undistort-off`** (Q157) for E2's undistortion switch.
196. **E2 measures the signed change vs the default** (Q158), per session → person → pooled, plus the change in kappa and in failures. The researcher's idea of a combined-switch experiment (turning on together the parts that each lower the error) is noted in PRD 06's open questions, not decided.
197. **E2's figure** (Q159): one row per switch, sorted by size; x = change in error (+ = worse without it) with a line at 0; pooled diamonds per board and faint session dots; Δκ beside each label; changes beyond ±15° drawn at the edge with their value.
198. **An image stage is done only when both `ellipses.csv` and `tags.csv` exist** (found in #22: a stage still running looked finished); used by the runner, E2, `process-all` and `process-session`.

## 2026-12-01/02 — Issue #23 round (Q160–Q163)

199. **`fresh_per_board`** (Q160): a new pye3d at each later board's warm-up, fixed after it when `fixed_eyeball` is on; `--fresh-per-board` on `process-session`, run-name suffix `_fresh-per-board`. E5 compares four variants: as is, fixed (default), fresh per board, fresh per board + fixed.
200. **E5 reports pye3d's eyeball distance from the eye camera** per variant and board (Q161), as a diagnostic.
201. **E5's figure has three panels** (Q162, Q161): error vs distance per variant (pooled lines, session dots, ▲ above 15°), failures per variant and board, the eyeball distance per session.
202. **When an experiment changes the default, every experiment is re-run on the new default** (Q163); E2 stays "one part at a time, against the default"; interactions between parts belong to E9. #39 gets a "re-run everything on the final default" box.

## 2026-12-02 — Issue #24 round (Q164–Q166)

203. **E8 measures two things** (Q164, Q164b): the shift ("assume 1 m" vs known-depth gaze point, against the exact prediction and b × |1/d − 1/1 m|) as the check of the geometry, and the signed vertical error (− = above the target) at known depth and assuming 1 m as what the user sees; per session → person → pooled; horizontal in `results.csv` only.
204. **E8 fits the errors by least squares** (Q166, the researcher's idea): "assume 1 m" signed error = c + b × (1/1 m − 1/d) per session, person and pooled; c = offset left at every distance, b = the offset the parallax behaves as if it had, next to the rig's measured b; d_cal fixed at 1 m (fitted only in simulation, where it is known).
205. **E8's figure** (Q165b): shift measured vs predicted with y = x; signed vertical error vs distance (known depth solid, assume 1 m dashed); the fit (sessions grey, pooled red, b and c in the legend); session points beyond ±8° at the edge.
206. **E8's figure explains itself** (researcher, 2 Dec, after Q165b): each panel's title is the question it answers; panel 3's axis shows the boards at 0, 0.5 and 0.67 per metre; the caption says where b × (1/(1 m) − 1/d) comes from (a point at 1 m instead of d, seen from a camera b above the eye).

## 2026-12-02 — Issue #25 round (Q167–Q170)

207. **Ellipse noise** (Q167, Q168): per-frame normal noise on the pupil ellipse's centre (x and y), axes and angle, with chosen SDs; before pye3d, so part of the settings pye3d runs with; `--knob ellipse=CENTRE_SD,AXES_SD,ANGLE_SD`; works on real and simulated sessions.
208. **Target position error** (Q169): a fixed offset (`--knob target=X,Y,Z` mm) added to every target, and random depth noise (`--knob targetnoise=SD` mm) drawn per target; both after pye3d.
209. **One seed for every random knob** (Q170), default 0, saved with the run.

## 2026-12-02 — Issue #26 round (Q171–Q173)

210. **Spread = the SD of a person's sessions, with MAD × 1.48 beside it** (Q171, researcher: "start with the SD and see if it matches"); the median over people.
211. **Sizes measured** (Q172): pye3d's fixed eyeball (x, y, z, eye camera axes) and kappa between sessions; the ellipse's wobble within a target's hold after settling (centre, axes, angle; also per grid group), an upper bound on detection noise. Scene camera position and tilt and target depth come from the literature.
212. **`uv run experiment SIZES`** (Q173): one row per error with measured (per person and pooled), literature value and source, and E10's sweep size = 2 × the larger of measured and literature; bars per unit.

## 2026-12-02 — Issue #27 round (Q174–Q177) and figure fixes

213. **`simulate-session` defaults to today's rig** (Q174, no new command): `calibration/` rig and lenses (scene lens scaled to 720p, as recorded), the real solo 1-2-3 m protocol, and S01's measured eye (5.3, −0.7, 31.4) mm and kappa (−2.26°, −1.96°), the medians of the 7 pilot runs; `simulate_current_rig` does the same for E10. The old order stays as `--order full` (folders `_SIM_oldfull`).
214. **E10 sweeps** (Q175, Q176): eyeball x/y/z (eye camera axes, seen by the kappa fit), kappa h/v, scene camera height and tilt, target vertical offset both ways (−max … +max, 8 steps a side); target depth noise and ellipse centre/axes/angle noise from 0 up (8 steps), 5 seeds per size, median and spread; sizes from SIZES on the same real sessions (target offset borrows target depth's size).
215. **E10's figure** (Q177): one panel per error with its explanation; error per board vs size, signed vertical error dotted (fixed errors), seed spread shaded (random errors), the realistic size shaded green, the real pooled error (E1) as a red dashed line; a "how to read" caption.
216. **Experiment figures are exported at their own size** (found 2 Dec: `_write_png` always used 1200×800, cramping every experiment figure); the explorer's snapshots keep 1200×800. The SIZES figure is redrawn as three stacked panels with an explanation each and values on the bars (researcher: "bigger, with better explanations").

## 2026-12-02 — Issue #28 round (Q178–Q181) and the report skeletons

217. **E11's fake people** (Q178): each of ~200 has its own true eye (eyeball and kappa drawn around S01's measured values with SIZES' spread) and all twelve errors at once: fixed errors drawn N(0, realistic SD) (random sign), random errors at their realistic SD with the person's own seed; one simulated session each, processed like a real one.
218. **E11 compares** (Q179): the fake people's median error per board as a distribution with the real sessions/people as points, the real median's percentile, and the share explained (fake median ÷ real median); also the signed errors, since random draws cannot make a constant offset.
219. **E11 finds the factor k** (Q180) by which every size must grow together for the fake median to meet the real one, per board.
220. **E11's figure** (Q181): error per board (fake people as box plots, real as dots); the same signed; fake median vs k with the real median, the crossing marked; a "how to read" line per panel.
221. **Report skeletons, 15 pages each without appendix and references** (researcher, 2 Dec): every section and subsection with a page budget, status (done / partly / missing / planned), content notes with F-numbers and figure placeholders; both cover everything done and planned. Shared files in `report/shared/`: preamble (drafting marks), the way-of-working section, one bibliography (entries to be checked before submission).
222. **Combined, signed horizontal and signed vertical error everywhere** (Q182): the combined angle stays the main number; signed horizontal (+ = right of the target, subject's view) and signed vertical (+ = below) are reported beside it in every experiment, so the real runs' vertical lean does not hide other errors. Done for E1, E2, E5, E8, E10 in issue #40; E11 and later experiments have it from the start.

## 2026-12-02 — Issue #40 round (Q183–Q185)

223. **E1's bias map** (Q183): one small panel per board drawn like the board: the 9 target positions, each with an arrow from the target to where the gaze lands on average (pooled), at true angular scale.
224. **E10's signed lines** (Q184): two black lines per panel, signed horizontal (dotted) and signed vertical (dashed), averaged over the boards; per-board values in `results.csv`.
225. **#40 before E11** (Q185), so E11 uses the shared signed-error function from the start.

## 2026-12-02 — Issue #28 follow-up (Q186–Q187)

226. **E11's true eye moves little** (Q186, refines decision 217): each simulated person's true eye position is drawn around S01's with the eyeball's left/right spread (1.6 mm) in every direction; pye3d's much larger depth scatter (23 mm) is drawn only as its estimation error, not twice. True kappa keeps its 1.3–1.5° spread.
227. **A simulated person pye3d cannot fit is a failure** (Q187): counted and reported as a failure rate, as for real runs (decision 156); the run does not crash and the person is not silently dropped.

## 2026-12-02 — Issue #29 round (Q188–Q192)

228. **If kappa from more targets does not help, investigate what the error budget is missing** (researcher, 2 Dec): the cornea in the simulator, the top row's vertical stretch, head or eye movement during calibration; issue #41, grilled before building.
229. **E6 picks targets two ways** (Q188): any of the 27 grid targets (N = 1…26, the rest held out) and the 1 m board only (N = 1…9); random picks per N; error on the held-out targets per board.
230. **Kappa from several targets: median per target, then the median over targets** (Q189), so each target counts once; N = 1 at the centre equals today's fit. **To revisit if it does badly** (researcher).
231. **E6 reports** (Q190) per N and board: the held-out error (combined, signed horizontal and vertical), the fitted kappa and their spread over picks, and E8's least-squares offset c, to see whether it shrinks.
232. **"More targets help" if the best N removes at least half of the upward offset (c above −1.2°) or at least 1° of combined error** (Q191); the researcher finds the first part steep: if it is not met, the question is asked again with the results before #41 starts.
233. **Issue #41 holds the candidates** (Q192), blocked by #29; closed as not needed, with the reason, if more targets help.
234. **`evaluate(..., kappa_steps=…)`**: kappa can be fitted on any recorded steps (median per target, then over targets, decision 230); the default (the calibration step) is unchanged.
235. **E6 uses 50 random picks per N** (Q193), 200 in an overnight run before the final report.
236. **#41 is narrowed to "why is the calibration recording different?"** (Q195), tested on existing data: timing within the run, settle time, the eye-model fixing moment, other single targets as calibration with the rest as validation, and progressive recalibration (the researcher's idea: start with one target, update kappa as further targets come in, validate on the rest; literature in `research/2026-12-02-progressive-recalibration.md`). The cornea and the vertical stretch only if still needed.
237. **The default calibration stays until #41 explains the difference** (Q196); a change means re-running every experiment (decision 202).

## 2026-12-02 — Issue #41 round (Q194, Q197, Q198)

238. **E6 in the report** (Q194): "Fitting kappa on more targets helps little (0.36° beyond one target); calibrating on any grid target, the 1 m centre included, instead of the dedicated calibration recording at the start of the run removes the 2.5° upward offset and about 1° of error: the problem is the calibration moment, not the target or the number of targets."
239. **#41's tests and criterion** (Q197): explained = on the calibration step, kappa within 0.5° of the grid targets' kappa and at least half of the offset removed, in at least 5 of 7 runs. Order: (0) pupil size (the pupil-size artefact, research/2026-12-02-progressive-recalibration.md), (1) timing within the calibration step and since target onset, (2) settle time 1 s and 2 s, (3) the eye-model fixing moment, (4) other single targets as calibration with the rest as validation, (5) progressive recalibration, each target scored only with the targets before it.
240. **No second calibration target in the protocol** (Q198, rejected by the researcher): it takes time from looking and adds calibration time; the aim is to *shorten* calibration while improving accuracy, which favours progressive recalibration on the targets people look at anyway.
241. **`evaluate(..., kappa_window=(lo, hi))`** (#41, tests 1–2): the kappa fit uses only frames lo–hi seconds after each step starts (default: after the 0.5 s settle).

## 2026-12-02 — #41 closing round (Q199–Q201)

242. **Only work on issues** (researcher, 2 Dec): anything not yet an issue is made one and grilled first; the report skeleton rewrite gets issue #42 after the fact (Q199).
243. **The default calibration stays for now; improvements are collected and the experiments re-run with them eventually** (Q200): each improvement found (here: kappa from grid targets / progressive recalibration) is a finding of the original method; a later re-run with all improvements gives each experiment a short "with the improvements" result. The re-run is a new issue, grilled first.
244. **#41 closes with the report notes** (Q201); the cornea, the top row's vertical stretch and a pupil-size knob move to future work.

## 2026-12-02 — Re-run issue round (Q202–Q205)

245. **One final re-run with the improvements** (Q202), together with the re-run on all five people (decision 202); issue #43.
246. **An improvement** (Q203) = a change a finished experiment showed to lower the error without adding calibration time, approved by the researcher; listed in #43 as experiments finish (so far: grid-target calibration and progressive recalibration from #41).
247. **Abbreviated results** (Q204): figures stay those of the original method; each experiment gets a short "with the improvements" line in results.csv and the report; only E1 gets a redrawn side-by-side figure.
248. **The improved pipeline calibrates progressively** (Q205): each target scored with kappa from earlier targets only, starting without the calibration recording.

## 2026-12-03 — Issue #30 round (Q206–Q213)

249. **E7's polynomials output the target's direction from the scene camera as two angles** (Q206); the error is the angle between predicted and true direction, the geometric pipeline's metric. The input is still open (centre only vs the whole ellipse, follow-up round).
250. **Same frames as geometry, one fitting point per target** (Q207): the frames that pass the pupil checks, from 0.5 s after the target appears; each target's fitting point is its median input paired with its direction; testing maps every frame and takes the median error per target.
251. **E7(c)'s prediction, as signed vectors per board** (Q211): the fitting board's own median signed error from (a) plus the parallax computed exactly per target (pye3d's median eyeball, the line eye → target crossed with the fitting distance, seen from the scene camera); b × |1/d − 1/d_fit| in results.csv for reference; fitted at 1 m and 2 m.
252. **Perfect simulated session tolerances** (Q212): (a) median below 0.3°, (c) within 0.1° of own error + parallax on every board; the researcher finds them tight: if missed, the numbers are reported back before anything changes.
253. **Two figures** (Q213): E7a (error per board, geometry and polynomials, pooled lines and session dots, signed horizontal and vertical) and E7c (one column per fitting distance, measured vs predicted signed error per board).

## 2026-12-03 — Issue #30 follow-up (Q214–Q217)

254. **Three polynomial inputs** (Q214, researcher: try all): the pupil centre (x, y); the ellipse (x, y and the two stretch numbers s, c = (1 − minor/major)·sin/cos 2θ, which do not jump at 180° and vanish for a round pupil), fitted as 1, x, y, s, c and with x², y² added; and the ellipse plus pupil size (expected to hurt: size changes with light, #41). The raw ellipse angle is not used.
255. **E7(a) is error vs number of fitting targets** (Q215): on each board, each method is fitted on N of its 9 targets (every pick when there are at most 50, else 50 random ones) and scored on the rest of the board; geometry (kappa from the N targets) for N = 1…8, each polynomial from its number of terms to 8; N = 8 is leave one out.
256. **The calibration recording** (Q216): geometry with kappa from it alone (today's default) is its own marker at N = 1; a variant of every polynomial adds it as an extra fitting point on the 1 m board.
257. **Every polynomial from the research note** (Q217): linear (3 terms), Hennessey (4), 6-term second order (main), 7-term (+x²y²), Cerrolaza & Villanueva 2008, Blignaut & Wium 2013 and Blignaut 2013's third order (terms looked up), on the pupil centre; all up to 8 terms, so each fits within a board. Geometry and the 6-term are drawn bold.

## 2026-12-04 — Issue #30, the perfect-eye check (Q218)

258. **E7(a)'s perfect-eye test** (Q218, replaces part (a) of decision 252): geometry ≈ 0°; the 6-term polynomial's leave-one-out stays below 3.5° on every board (today 3.07/2.69/0.83° at 1/2/3 m: the pupil's path in our eye-camera image is too curved for it, even on a perfect eye). The perfect-eye numbers of every polynomial, ellipse inputs included, become a finding.
259. **E7(c)'s prediction stays "own error + exact parallax"** (Q219, keeps decision 251, replaces part (c) of decision 252): tested on the perfect eye with "ellipse + size", the polynomial with the smallest own error (gap within 0.3° on every board, both directions); every polynomial gets a gap column (measured − predicted) in results.csv; the finding states that the gap grows with the polynomial's own error.
260. **All polynomials are presented, not only the best** (researcher, 4 Dec): more terms fit the fitting targets better but can overfit (Blignaut 2013 and "ellipse + size 7-term" are best on their own targets and worse when one is left out), so the figures and findings show every polynomial, fitted-target and leave-one-out side by side.

## 2026-12-04 — Issue #31 round (Q220–Q225)

261. **E7(b)'s distance input** (Q220): d = each target's measured depth from its tag (scene camera), in metres; (1/d)·[1, x, y] added to every polynomial from #30, plus full third order (10 terms) + depth on the pupil centre (13 terms, from n = 5).
262. **E7(c) is the baseline for E7(b)** (Q221, researcher): with the distance terms, fitted across several boards (they cannot be fitted on one), the error on the other boards should be smaller than the polynomial fitted on one board, in **signed horizontal and signed vertical** error and combined, never one direction alone (decision 222). The perfect-eye test checks all three against E7(c) on every left-out board; if missed, the numbers are reported back first.
263. **A per-board offset as a diagnostic** (Q222): in the n-per-board test each polynomial also runs with its own constant per board, to measure how much of the error is the eye moving in the image after re-seating (F31) rather than depth.
264. **An eye-movement-robust polynomial is a new issue** (Q223): #44, grilled before building.
265. **`E7b` has two figures** (Q224): leave one board out (per left-out board, combined and both signed errors, every polynomial + depth, with geometry and E7(c) as references) and error vs n per board (as E7a, geometry alongside, per-board-offset lines).
266. **E7(b)'s picks** (Q225): 50 random picks per n, each choosing n targets on every board independently; n = 9 (scored on its own targets) included.

## 2026-12-04 — Issue #32 round (Q226–Q232)

267. **E7(d)'s mapping in simulation** (Q226): "ellipse + size", the smallest own error on a perfect eye (F29), so its error vectors are mostly parallax; the 6-term in results.csv; fitted at 1 m and 2 m.
268. **E7(d) on real data** (Q227): E7(c)'s error vectors, stated as swamped by re-seating (F31); each board's mean vector is also subtracted and the rest compared with the predicted variation across the board (small on our rig, < ~0.5°), so the real side mainly confirms prediction 1 by sign and size order.
269. **"Along the epipolar line"** (Q228): per target, the angle between its error vector and the line from the epipole through the target in the scene image (median per board), and the error's signed length along and across that line; uniformity = the spread of the vectors over a board's targets, horizontal and vertical.
270. **E7(d)'s simulated sweeps** (Q229): scene camera only up (sideways and forward offsets 0), then forward 0, 10, 25, 50 mm; kappa horizontal 0…8° and vertical −4…4° in 5 steps each, rig as is; a new perfect session per setting; every setting reports combined, signed horizontal and signed vertical parallax per board, the epipolar angle and the spread.
271. **Kappa across real people waits for the five people** (Q230): part of the final re-run (#43) after #39.
272. **E7(d)'s vector drawing** (Q231): scene-camera pixels with the image border; real S01 (fitted at 1 m and 2 m), simulated "only up" and "50 mm forward"; targets as dots, error vectors as arrows ×5 (scale stated), epipolar lines and the epipole (drawn at the edge with an arrow when outside the image; the real eyeball is behind the scene camera); no video frame.
273. **E7(d)'s perfect-eye tests** (Q232): epipole within 1 px of the true eyeball's projection; camera only up → spread over a board below 0.3° horizontal and vertical; forward offset → larger spread; error at the fitting distance below the polynomial's own error (F29); if missed, reported back first.
274. **E7(d)'s perfect-eye tests, geometry and polynomial apart** (Q233, replaces the spread part of decision 273): exact geometry with the camera only above the eye → spread below 0.1 px over every board, 50 mm forward → at least 1 px; the polynomial → angle to the epipolar line below 5° on the test boards (only up and 50 mm forward), and after taking out the board's mean vector, what is left no larger than its own spread on the fitting board + 0.1°, horizontal and vertical. Spreads are reported in pixels and degrees, horizontal and vertical (Mardanbegi's "same vector" is in image pixels).
275. **E7(d)'s variation margin is own spread + 0.15°** (Q234, refines decision 274): on the 2 m board the polynomial's own error is a little larger than on the fitting board (0.32–0.33° horizontal against 0.19–0.20° + 0.1°; the exact predicted spread there is 0.00°); a real parallax pattern (≥ 0.26° at 50 mm forward) is still caught.

## 2026-12-04 — Issue #33 round (Q235–Q240)

276. **The glint cluster** (Q235): saturated spots (≥ 250 grey, 8–40 px area) within 80 px of the last good pupil; "full" = 4 spots in a 2×2 square with sides 6–12 px; "pair" = 2 spots forming one side of it (6–12 px apart, side by side or one above the other), counted as found but marked; a single spot or any other scattered set is not found. Sizes from the labelled frames (dots 16–21 px, ~8 px across and ~9 px down, 12–23 px below the pupil; half of the frames with glints show only a pair).
277. **The glint crop is centred on the cluster's centre** (Q236), a pair's centre for a pair, no offset; the pupil sits within ~25 px and the 320×240 crop leaves ±100 px.
278. **Glint search and fallback** (Q237): near the last good pupil; with none (first frame, or after a failed pupil) the whole image, best candidate = a full square before a pair, ties to the image centre; no cluster → crop around the last good pupil → whole image (decision 162); the EllSeg crop keeps its order (this frame's iris → last good pupil → whole image); each fallback level is counted per frame.
279. **Image runs** (Q238): existing names kept (`images_undistort-on` = EllSeg crop, `_crop-off` = whole image), the new run `images_undistort-on_crop-glint`; it writes `glints.csv` per frame (full / pair / not found, centre, dots) for PCCR (#36).
280. **E3 reports** (Q239), per crop (whole / EllSeg / glint): error per distance (combined, signed horizontal, signed vertical), frames dropped by the pupil checks, how often each fallback level was used; the glint hit rate (full / pair / none) per person and grid position; real data only, the 7 pilot runs.
281. **E3's tests** (Q240): drawn frames (a 2×2 cluster with single, scattered and wrong-size decoys is found; a drawn pair is found as a pair); on the labelled frames the glint crop contains the labelled pupil wherever glints are visible; the fallback order on labelled frames with the glints painted over.
282. **Glints are prioritised, not relied on** (researcher, 4 Dec): on our rig they often show, especially for the bottom 6 targets, but not always; a rig constraint. The glint crop comes first when a cluster is found, and every frame has a fallback.
283. **Glints only count inside the last good iris** (Q242, replaces the whole-image search and the 80 px radius of decisions 276–278; Q241, a darkness test around the cluster, rejected: a light iris can be as bright as skin): every dot of a cluster must lie inside the last good frame's iris ellipse (EllSeg's, enlarged 10%); with no last good pupil and iris there is no glint search (EllSeg on the whole image, whose iris allows the search on the next frame); a good pupil without an iris ellipse → no glint search, the crop around the last pupil. Spot area at the 250 threshold corrected to 4–40 px (the 16–21 px of decision 276 was measured at 200; at 250 the dots are 7–21 px).

## 2026-12-04 — Issue #34 round (Q243–Q246)

284. **pye3d's eyeball on the eye video** (Q243): per frame, a cross at pye3d's eyeball centre and the sphere's exact outline through the eye lens; thin grey before pye3d is warmed up, blue after; over the pupil ellipse, with "eyeball NN mm from the camera" in the label.
285. **The outline is pye3d's own sphere, 10.39 mm** (Q244): what pye3d fits (the pupil lies on it), not the ~12 mm anatomical eyeball.
286. **#34's test** (Q245): a known eyeball through the real eye lens lands on K·p; straight ahead the outline is a circle of radius f·R/√(D² − R²); 17 mm from the camera draws larger than 31 mm.
287. **#34's check by eye** (Q246): videos regenerated for 14:05 and 13:35, with stills (end of warm-up, a 1 m and a 3 m target) shown to the researcher; run after the glint image runs.

## 2026-12-04 — Issue #44 round (Q247–Q252)

288. **The robust polynomial uses no pye3d input** (researcher, 4 Dec): it is an image-only mapping that copes with the eye moving in the image, to compare fairly against pye3d's geometric model; Q247–Q251's pye3d-based inputs (pupil minus pye3d's eyeball, pye3d's gaze angles) are withdrawn.
289. **The robust polynomial is PCCR, built in #36** (Q247 new): the glint → pupil vector; #36 gets E7's full tests (same board, wrong distance, distance terms) on combined, signed horizontal and signed vertical error, compared with the pupil-centre polynomial and geometry, and reports how much of E7(c)'s re-seating gap it closes. Pupil relative to the eye corners is out (too big). #44 is closed as merged into #36.
290. **No drift correction per board** (Q252, dropped): a one-target re-fit after re-seating would add a fixation per re-seat, against decision 240.

## 2026-12-04 — Issue #35 round (Q253–Q257)

291. **E4's simple detector is Hough** (Q253, researcher: non-ML, like Hough; decision 11): blur, OpenCV's Hough circle transform for the darkest circle (radius 5–20 px), then the ellipse from the dark pixels within 1.5× its radius (Otsu threshold on that window) for pye3d; confidence 1 found / 0 not, so the pupil checks filter (darker-than-around; the iris-size check skipped, no iris). A second simple one if small (researcher): threshold + largest round dark blob off the image border, sharing the crop, run and tuning.
292. **Tuning** (Q254): Hough's sensitivity and the blur (and the blob detector's grey level) picked once on the 10 good labelled frames by the smallest median distance to the labelled centres, then fixed for everyone (decision 165); acceptance: within 3 px on the good frames, the 8 bad frames give no pupil or are dropped by the checks.
293. **Its own crop** (Q255): a 320×240 window around its previous good pupil, the whole image when there is none.
294. **Image runs** (Q256): `images_undistort-on_detector-hough` (and `_detector-blob`), `process-all --also-detector-hough`, after the glint runs and the #34 videos.
295. **E4 reports** (Q257) per detector (EllSeg / Hough / blob): error per board (combined, signed horizontal, signed vertical), frames dropped, failures; pupil-centre distance on the labelled frames; per person with the dark iris separately once the five people are recorded (#43).
296. **What the bad labelled frames test** (Q258, corrects decision 292's acceptance): the labels describe EllSeg's output; "eye closed" (20, 23, 54) → no pupil or one dropped by the checks; "not the eye" (181–214, EllSeg on a dark patch beside the eye while the eye is visible) → a pupil found must be more than 20 px from EllSeg's wrong spot (the simple detectors find the real pupil there).

## 2026-12-04 — Issue #36 round (Q259–Q264)

297. **PCCR's input** (Q259): the pupil centre minus the cluster's centre (px), from the glint image run (EllSeg's pupil on the glint crop and its glints.csv), on frames with both a good pupil and a usable cluster; the pupil-centre polynomial is rerun on exactly those frames for a fair comparison; E7's original pupil-centre results and geometry stay as references.
298. **Pairs are resolved against the last full square** (Q260): within the past 1 s, the pair is matched to the side of that square it moved least from (both dots within 3 px after the shift), giving the square's centre; an unresolved pair is dropped (no ½-side guess); reported: shares of full, resolved pair, dropped.
299. **Lost targets** (Q261): a target needs ≥ 5 usable frames after settling, or it is left out (also for the same-frames pupil-centre run); lost targets reported per board; a board with fewer targets than a polynomial's terms refuses that fit.
300. **All 11 polynomials with PCCR** (Q262): x, y become the PCCR vector; the ellipse ones keep their stretch and size; all shown (decision 260).
301. **`E7a-pccr`, `E7b-pccr`, `E7c-pccr`, `E7d-pccr`** (Q263): E7's code with an input switch; each shows PCCR next to the pupil-centre polynomial on the same frames, and geometry; tests on a drawn pupil and square, a pair resolved against a known earlier square, and a perfect simulated session with hand-put glints.
302. **"Closes the re-seating gap"** (Q264): E7(c)'s pooled gap (measured − own error − parallax) for PCCR under half the pupil-centre polynomial's on the same frames, in both signed horizontal and signed vertical error; combined reported next to them.
303. **A horizontal glint pair defaults to the top row** (Q265, refines decision 298): in a session where ≥ 85 % of the resolvable horizontal pairs are the square's top row (5 of 7 runs; the lower lid hides the bottom row), a horizontal pair with no full square in the last 1 s is taken as the top row (centre half a side below it); otherwise resolved or dropped as before; vertical pairs unchanged; the share using the default is reported (wrong ~4.5 px in < 15 % of those cases).
304. **The top row is outside PCCR's reach** (Q266): no glints there (F34), so PCCR fits and scores the middle and bottom rows only (≤ 6 targets a board), and the pupil centre on the same frames and geometry are scored on the same targets; PCCR reports the polynomials that fit in the targets kept, the others marked "not fittable: too few targets"; a rig constraint, stated as such.

## 2026-12-05 — Issue #34 check (Q267–Q268)

305. **#34 closes with its outcome** (Q267, researcher's check: the cross mostly offset, the outline far too big, the label unreadable, the outline nearly always blue): the overlay shows pye3d's eyeball faithfully (projection checked against pye3d's own conventions) and that eyeball is wrong; the label is made readable (a dark band; text kept small at the researcher's request), the two videos regenerated; "blue almost always" is expected (fixed after the first warm-up, decision 150).
306. **A new issue: why pye3d's eyeball does not match the pupil** (Q268): #45, grilled before building, before E9 (#37); candidates: the undistortion and our ellipse adjustments, pye3d's short- vs long-term models, the warm-up's gaze range, the close steep camera view (refraction ruled out).

## 2026-12-05 — Issue #45 round (Q269–Q272)

307. **#45's tests** (Q270, researcher: run them all, causes may compound): (1) a perfect simulated session; (2) which of pye3d's outputs we read (short- vs long-term model, its own 3D pupil circle and projected sphere); (3) our ellipse adjustments (lens centre, square pixels) off one at a time; (4) the warm-up's gaze range, and a refit with the whole run as the warm-up; (5) ellipse quality (Hough's ellipses, smoothed ellipses); every test is run, and the promising ones also together.
308. ~~A fix found in #45 is an improvement for #43~~ **Withdrawn** (researcher, 5 Dec): where a fix goes depends on the cause; asked again once it is known.
309. **#45's measure** (Q269): pye3d's model says where the pupil should appear (on its eyeball's surface, in its gaze direction); the distance in pixels to the pupil EllSeg found, median during the warm-up and after; a test (or combination) has found the cause if it brings the warm-up median below 10 px in ≥ 5 of 7 runs; the eyeball's distance from the camera reported next to it.
310. **`uv run experiment PYE3D`** (Q272): per test and run, that distance (warm-up and after), the eyeball's distance from the camera and pye3d's model confidence; the figure the distance per test and run.
311. **The eye video also draws pye3d's own pupil ellipse** (researcher, 5 Dec): its 3D pupil circle projected into the image, next to EllSeg's ellipse, so the mismatch shows frame by frame.
312. **#45 is built and tested on simulated data now; the real runs (PYE3D, the videos) wait for the researcher's go** (5 Dec, to be done the next day).

## 2026-12-05 — #45 first results (Q273–Q274)

313. **Three more #45 tests** (Q273), after PYE3D's first run (no variant below 10 px in 5 of 7 runs; pye3d's model confidence 0.10 on every real run against 1.0 simulated; the warm-up moves the pupil about half as much as the simulated one; Hough's ellipses roughly halve the miss; the whole run as warm-up is worse, re-seating in it): (a) fit on the first board (warm-up + the 1 m targets, before re-seating), (b) the same with Hough's ellipses, (c) EllSeg's and Hough's ellipse shapes compared on the same frames.
314. **A wider, deliberate warm-up for the five people** (Q274): decided after test (a).
315. **No change to the warm-up for the five people** (Q274): fitting on the first board's ±15° targets did not lower the miss (worse in 6 of 7 runs), so a wider warm-up has no support.
316. **Three more #45 tests** (Q275), after (a)–(c) ruled out the warm-up's gaze range and the ellipse shape (EllSeg and Hough agree within 0.3 px, 0.015 axis ratio, 2.5°): (d) how much the ellipse's shape changes during the warm-up, real vs simulated; (e) the eye camera's focal length × 0.8–1.2; (f) EllSeg's ellipses on only the frames Hough also kept.
317. **Which frames pull pye3d off** (Q276): the frames Hough drops but EllSeg keeps are characterised (EllSeg confidence, roundness, jump from the neighbouring frames, time in the warm-up), and simple filters for the frames fed to pye3d only (EllSeg confidence ≥ 0.9 / 0.95 / 0.98; dropping ellipses that jump from their neighbours) are tested against the 72 px of Hough's frames; the gaze pipeline's checks are unchanged.
318. **#45 variants are scored on one fixed set of frames** (Q276 continued): the miss in (f) was measured on the frames pye3d was fed, so leaving frames out also left them out of the measure; from now on every variant is fitted on what it says and scored on the warm-up frames both EllSeg and Hough kept; (f), the flat-frame and confidence filters are re-checked that way.
319. **The warm-up's gaze pattern, tested in simulation first** (Q277, the researcher's hypothesis: the warm-up never looks straight ahead or at the eye camera): S01's eye and rig, realistic ellipse noise (SIZES/E10), warm-ups near the board's corners (today), corners + centre, corners + the eye camera, a wide ±30° sweep; pye3d's eyeball error and the miss; only if a pattern clearly helps, one test recording with it before re-recording 5–6 sessions. The simulator has no lid and no cornea: it tests the pattern, not the lid covering the pupil when looking up.
320. **Online research on pye3d's eyeball problems** (researcher, 5 Dec): what others report about pye3d's eyeball and model confidence, and what fixed it; into research/.
321. **The eye-to-eye-camera distance is about 5 cm** (Q278, the researcher's estimate away from the rig, not measured): to be measured with a ruler at the rig. It conflicts with the image (an iris of ~100 px at 50 mm needs a focal length ~2× smaller than calibrated), so either the distance or the eye camera's focal length is off.
322. **Three more #45 tests, and a fallback** (Q279): log which of pye3d's model-confidence range checks fails; start pye3d's eyeball at the estimated distance instead of its 35 mm default; fit only on ellipses with axis ratio ≤ 0.8 (Pupil Labs' advice), alone and with the start distance; all scored on the same frames. If the cause is not found, the results are declared as they are (researcher): the geometric pipeline still reaches 3–4°, with the polynomial as the worst case.
323. **The decisive #45 test: pye3d's eyeball fixed at a given distance** (Q280), after Q279 showed the failing check is the 3D pupil's size (pye3d's ~32 mm eyeball makes an ~18 px pupil ~0.7 mm), that pye3d's starting point changes nothing, and that fitting on axis ratio ≤ 0.8 lowers the miss to 97 px: the eyeball is put on the line through where pye3d sees it, at 50, 75 and 100 mm, frozen, and scored on the same frames (miss and pupil size); a distance with a small miss and a 2–5 mm pupil is the real one. If not settled, the results are declared as they are (decision 322).
324. **The eye camera sits 5–10 cm from the eye** (Q281, the researcher: never under 3 cm or over 15 cm). A geometric eye model must find the eyeball from the pupil alone; knowing the distance is not sustainable, so giving pye3d the distance is a diagnostic, not a fix.
325. **Where #45's fix goes** (Q271 asked again): declare it (a finding, no pipeline change); the eye camera is not moved closer (the camera cannot focus closer and it would affect EllSeg); giving pye3d the distance is not proposed.
326. **The camera distance tested in simulation** (Q282): S01's eye at 3, 5, 7.5, 10 and 15 cm from the eye camera, realistic ellipse noise (SIZES), a few seeds, no cornea, pye3d unchanged (no distance given): its eyeball error, the miss and its model confidence; if the error grows sharply with distance, that is the explanation (a limit of pupil-shape-based eye models at this distance).
327. **#45 closes with the finding after Q282** (Q283): pye3d's eyeball is unreliable on this rig, with the reason; the geometric gaze still works (3–4°), PCCR is the robust backup; no pipeline or rig change.

## 2026-12-05 — Issue #37 round (Q284–Q287)

328. **E9's grid** (Q284): 5 image runs (whole image, EllSeg crop, glint crop with EllSeg; Hough and the dark blob on their own crops) × 5 mappings (geometric with the eyeball fixed, re-fitted, or a fresh pye3d per board; the pupil-centre polynomial; PCCR with the glint run's glints matched to the run's pupils by frame) = 25 cells, all from existing runs.
329. **E9's scoring** (Q285): each mapping calibrated once at 1 m: geometric with today's default (kappa from the calibration recording) on every board; the polynomials fitted on the 1 m board and scored there leaving one out, and on 2 and 3 m; table (i) all 9 targets per board without PCCR, table (ii) the middle and bottom rows only with every cell (the main comparison); the linear polynomial for both pupil and PCCR (Hennessey and 6-term in results.csv where they fit); combined, signed horizontal and signed vertical.
330. **"Changes its ranking"** (Q286): for each pair of factors, the levels of one ranked within each level of the other by the pooled combined error (median over boards); a flip counts if both orderings differ by more than 0.3°; every flip reported with its size.
331. **E9 runs on real data when built** (Q287, the researcher: no go needed): ~30–60 min, pye3d tracks in memory.

## 2026-12-05 — Issue #38 round (Q288–Q292)

332. **`uv run quick-check <session>`** (Q288): runs the default image stage if missing (~7 min, needed later anyway), then reports.
333. **What it reports** (Q289): complete or not (the only exclusion, decision 185); per target the share of scene frames with its tag and of eye frames (after settling) with a usable pupil, with the drop reasons; per target the gaze error at known depth, > 10° flagged as a failure (a result, not a fault); a verdict: fine / recording fault: incomplete / fine but N targets left out.
334. **Warnings while the participant is there** (Q290): a target with its tag in < 50 % of frames or a usable pupil in < 50 %; an unusable calibration recording is not fixed now (researcher) but reported with why (tag frames, pupil frames, drop reasons) and, over all sessions, how often it happens, as a setup flaw.
335. **The dark-iris check looks at the targets only** (Q291): for a participant marked dark-iris, on the first session, the "darker inside" contrast on the target frames (median, lowest decile, against the threshold of 20) and the share of target frames it drops; a warning if > 10 % dropped or the median under twice the threshold.
336. **#38's tests** (Q292): a hand-made incomplete simulated session → recording fault; a complete simulated session → fine; a good pilot session → fine where the data is present; the dark-iris warning on a simulated session marked dark-iris with the contrast lowered.

## 2026-12-05 — Issue #46 round (Q293–Q298)

337. **#46 moves pye3d's eyeball only** (Q293, researcher: the ellipses' shapes agree, their place is off because of the eyeball): pye3d runs free (never fixed); per frame its eyeball is moved (3 numbers) so that its pupils (eyeball + 10.39 mm along its gaze) land on EllSeg's pupil centres, by least squares over the frames of the last 2 s; the gaze directions are pye3d's own; the ellipses' size is not used (pye3d's 3D pupil size was set at its wrong depth).
338. **Only frames with EllSeg confidence ≥ 0.95 fit the move** (Q294); every frame uses the move of its window.
339. **#46 is judged on the gaze** (Q295): combined, signed horizontal and signed vertical error per board, kappa fitted after the move, against today's fixed eyeball on the same frames; works well = lower combined error on ≥ 2 of 3 boards, not worse by > 0.3° on any board in combined or either signed direction, and no more failures; the eyeball's distance reported (~8–10 cm expected); before/after reported to the researcher either way.
340. **If it works well it becomes the default geometric pipeline** (Q296), the experiments re-run with it in #43, the original figures kept (decision 247); otherwise reported as a tried method.
341. **The eye video draws pye3d before and after the move** (Q297): sphere blue and pupil magenta before, green and cyan after, next to EllSeg's ellipse; 14:05 first only.
342. **#46's test** (Q298): a simulated session with pye3d's eyeball shifted by a known amount: the move takes it back to within 0.5 mm.
343. **Fit pye3d's model to EllSeg's whole ellipses** (Q300, after the video: the moved pupils sat on EllSeg's but the eyeball became far too small, the real one in between; Q299's (a) and (b) folded in): per board, the eyeball (3 numbers) and the 3D pupil radius (1), and per frame the gaze (2), fitted so that the projected 3D pupil circle matches EllSeg's ellipse (centre, axes, angle) by least squares, alternating the gazes and the shared numbers; only frames with EllSeg confidence ≥ 0.95 fit the shared numbers.
344. **Two starting points** (Q301): pye3d free and pye3d fixed (today's), each fitted as in decision 343.
345. **Judged and shown** (Q302): decision 339's rule against today's fixed eyeball, the before/after reported either way, the eyeball's distance and the fitted pupil size reported (~8–10 cm and ~2–5 mm expected); the 14:05 videos of both starting points shown to the researcher to judge visually.
346. **#46's per-board fit fails** (decision 339): 10.8–39.4° against 4.3–4.6°, 35–59 failures per board; the eyeballs (59–188 mm) and pupils (1.4–3.8 mm) become plausible, but each board gets its own eyeball while kappa is fitted once at 1 m (14:05: 16–22 mm at 1 m, a neat 68 mm at 3 m yet 20° off).
347. **Two more #46 versions** (Q303 (a) and the researcher's "perfectly aligned" pye3d): (a) one eyeball and one pupil size per session (all boards), the gaze per frame, so one kappa fits; (p) the pupil size from (a), then each frame's eyeball and gaze solved exactly so its ellipse matches EllSeg's to a negligible error (5 unknowns for 5 numbers; the two-way tilt settled by the previous frame), the eyeball free to move from frame to frame and its spread reported. Both judged by decision 339, the leftover mismatch (px) reported, 14:05 videos for both.
348. **#46 (a) and (p) on the 7 runs**: (a) one eyeball per session 11.1 / 15.8 / 17.3° (fails; ellipse mismatch 0.9–2.0 px); (p) exact per frame 4.46 / 4.40 / 3.80° against 4.34 / 4.58 / 4.27°, the upward lean gone (vertical −0.1…+0.4° against −1.9…−2.6°), ellipses matched to 0.000 px, but 68 failures against 25 and an eyeball wandering 9–31 mm (fails decision 339 on failures).
349. **#46's next version: (a) with a slowly moving eyeball** (researcher: (a) is closest to what is expected, but its fixed eyeball does not follow the head's small movements): one pupil size per session, the gaze per frame, the eyeball starting at (a)'s and allowed to drift slowly (each frame's ellipse matched, with a penalty on the eyeball moving from the previous frame's); judged first visually on the 14:05 video, second in simulation with small head movements added to the simulator (a known drift the fit must follow).
350. **Other error sources are a later issue** (researcher): once pye3d visibly works well, a new issue for the rig measurements, how the transformed pye3d's output is used, and the targets.
351. **#46 closes with its findings** (researcher, 6 Dec; Q305 (iii)): no steady pye3d eyeball explains the real ellipses; the perfect per-frame fit (p) is the best result (ellipses matched exactly, the upward lean removed, better at 2–3 m, but more failures and an eyeball wandering 9–31 mm); the drifting eyeball (a)+ fails (17.9 / 18.4 / 50.9°). Today's fixed pye3d stays the default. Our fits leave out the cornea (pye3d's refraction), noted as future work.
352. **Follow-up: pupil size** (researcher, 6 Dec, issue #47): pye3d's eyeball grows and shrinks with the pupil (refocusing between distances, light); the pupil is to be rescaled with the iris (EllSeg gives both; the iris does not change size) to a fixed pupil-to-iris ratio before pye3d, from the research or by testing, per person at first; grilled before building. Online research into how others handle pupil-size changes in pye3d-like models.
353. **An optional issue for our own geometric eye model** (researcher, 6 Dec, issue #48): the eye's distance from the iris's size, the gaze through the pupil's and the iris's ellipse centres (cross-checked), the eyeball's sphere if needed for kappa, the gaze out to a gaze line, calibrated with kappa; refraction is the open problem; only if there is time.

## 2026-12-06 — Issue #47 round (Q306–Q310)

354. **Each frame's pupil size from the iris** (Q306, reframed after the research: pye3d's own fit ignores pupil size, #46's fits fixed one size per session): 3D pupil radius = 11.7 mm (Rüfer 2005, for S01 for now, per person later) × pupil width / iris width / 2, in #46's fits.
355. **When the iris is trusted** (Q307): its long axis (side to side; the lids cover top and bottom); frames with EllSeg confidence ≥ 0.95 and an iris width within 15 % of the session median; others take the ratio from the frames around them; the ratio smoothed over 1 s.
356. **The iris as a distance check** (Q308): per frame 11.7 mm × focal length / iris width (px), reported next to pye3d's and each fit's eyeball (today 86–99 mm on the 7 runs).
357. **Re-run** (Q309): #46's exact per-frame fit, one eyeball per session, and the slowly drifting eyeball, with the iris-set pupil size; decision 339's rule and the 14:05 videos.
358. **#47's simulation test** (Q310): the simulator gets an iris (a 5.85 mm circle around the pupil, same plane) and a pupil that changes size; with one fixed pupil size the fitted eyeball wanders, with the iris-set size it stays within 0.5 mm.
359. **#47's results** (7 runs, 14:05 videos): with the iris setting the pupil size the fitted eyeball lands where the iris says (73–110 mm vs 87–101 mm, pupil 2.1–2.4 mm), but the gaze gets worse (per frame 8.0 / 17.0 / 35.4°, one eyeball 6.5 / 26.9 / 30.8°, drifting 14.8 / 55.4 / 64.4°). The researcher, from the videos: per frame too shaky and its eyeball too small; one eyeball per session the right size at 1 m but off later; **the drifting eyeball the best at 1 m**, but turned by ~90° at 2 and 3 m and slightly too small.
360. **The drifting eyeball, improved** (researcher): re-anchored at each board (a steady fit per board, where re-seating happens, then the slow drift within the board) against the ~90° turn; drawn as the anatomical 12 mm eyeball (pye3d's 10.39 mm is the centre-to-pupil distance, the model is unchanged); only the eyeball in use is drawn (pye3d's blue eyeball and magenta pupil hidden when a fit is used).
361. **#47 stays open** (Q312 no, Q313 no): the researcher judges the iris-sized, per-board drifting fit to look much better than pye3d, so the gaze problem is not handed to the other error sources yet; the explorer does not get the fit options.
362. **The cornea in our fit gets its own issue** (researcher, 6 Dec, issue #49): our fit is our own geometric model (pye3d only its start); pye3d's refraction correction was trained for an eyeball 26–49 mm away (ours ~90–115 mm), so it is either borrowed (and checked for extrapolation) or a spherical cornea of our own is put into the projection; grilled first. #48 noted as largely covered by #47's fit.

## 2026-12-06 — Issue #49 round (Q314–Q316)

363. **pye3d's own cornea correction first** (Q314 (1)): applied after our fit, with a check of how far outside its training range (eyeball 26–49 mm away) it goes wrong; our own cornea (2) only if it does not hold up.
364. **Only in the drifting per-board fit** (Q315), the version the researcher judged best.
365. **Judged as before** (Q316): the 14:05 video first, then decision 339's rule against today's fixed pye3d (combined, signed horizontal and vertical); for (2) a simulated eye with a cornea first (eyeball within 0.5 mm).
366. **How pye3d's cornea correction is borrowed** (#49, decision 363's check): probed at 26–120 mm, its gaze turn holds (about 2.5 / 5 / 8° for eyes turned 15 / 30 / 45° from the camera, near-constant from 49 to 90 mm) but its pupil size and eyeball corrections break beyond 60 mm (a negative radius at 90 mm). Only the gaze turn is used, evaluated with the eye moved onto the camera's axis at 49 mm keeping its angle to the camera; our eyeball and iris-set pupil size stay.
367. **#49 closes with finding F42** (researcher, 6 Dec): pye3d's cornea correction does not help (15.3 / 51.3 / 47.7°); the eyeball and ellipse fit look right, the gaze does not; a cornea of our own is future work; today's fixed pye3d stays the default.
368. **#47 and #48 close with finding F42** (Q317): #47 delivered a steady eyeball where the iris says (0.22 mm in simulation); #48 is covered by #47's fit except the cornea (future work).
369. **Next: other error sources** (Q318, issue #50, decision 350): the board grid (the researcher expects inaccuracies there), the rig measurements, how the gaze is carried to the scene camera, and other factors; both baselines to be improved: today's fixed pye3d (4.34 / 4.58 / 4.27°) and our fit (15.20 / 43.70 / 41.30°); grilled first.

## 2026-12-06 — Issue #50 round (Q319–Q323)

370. **Where the eye is vs where it looks** (Q319): the four combinations of eyeball (pye3d's ~32 mm, our fit's ~95 mm) and gaze direction (pye3d's, our fit's) on the 7 runs.
371. **Board and tag measurements** (Q321): each board's depth from its tags against its placed distance, and how much a ±2 % tag-size error moves both baselines; no re-measuring (the researcher cannot measure the targets more precisely).
372. **Rig sweep** (Q322): eye-camera tilt ±5°, scene-camera tilt ±5°, camera-to-camera offset ±10 mm, on both baselines; sensitivity and direction.
373. **What counts as an improvement** (Q323): only a change justified by re-measurement or physics, or fitted on the calibration recording alone; judged by decision 339 (combined, signed horizontal and vertical) on both baselines; sweeps tuned on the test boards are reported as sensitivity only.
374. **Our eyeball's movement as a diagnosis** (Q320, reworded): how far our fitted eyeball moves between targets and distances, set against what a chin rest allows (a few mm), reported as a measure of the model; no compensation (handling movement is the geometric model's job). Kappa is not refitted when the eyeball moves (it is fixed in the eye's own frame).
375. **F43 recorded** (#50, Q319–Q320): the eyeball's position hardly matters (our ~95 mm eyeball with pye3d's gaze: 4.67 / 4.33 / 4.29°, 25 failures); our fit's gaze is what breaks (read from the pupil's place on the eyeball, 1 mm → ~5.5°), and our eyeball moves 4–11 mm per target on a chin rest.
376. **The green version is the one we go with** (researcher, 6 Dec, Q324): our eyeball (iris-set pupil, drifting per board, not fixed: the more realistic) with pye3d's gaze (`--pye3d-fit follow --pupil-from-iris --fit-mix pye3d-gaze`): 4.67 / 4.33 / 4.29°, 25 failures, the same as today's 4.34 / 4.58 / 4.27° within ±0.3°, with less upward lean at 2–3 m. pye3d still runs with its own eyeball fixed underneath (its gaze); Q321–Q322 are run on both today's and the green version.
377. **Q321 result: the tag and board measurements are not an error source** (#50): neighbour spacing 269 / 425 / 535 mm with a run-to-run spread of 0.4 / 0.8 / 1.5 mm; boards at 1.04 / 2.07 / 3.03 m from the scene camera; ±2 % tag size moves both versions ≤ 0.1° (signed ≤ 0.1° on both axes).
378. **F44 recorded** (#50, Q322 result): rig errors of plausible size move both versions ≤ 0.35° and never remove the 1 m upward lean; the tags, boards and rig are ruled out; the remaining known levers are the calibration recording (F27/F28).
379. **S02 recorded** (6 Dec, 5 full sessions 15:27–16:13): wears contact lenses (a lens on the cornea: may move the glints and change the pupil's look, an interesting addition); unsure whether the right (recorded) eye is dominant, may have no clear dominant eye. Noted in data/participants.json (out of git).
380. **#50 (a)** (Q325): the calibration levers on both versions: kappa from the 1 m centre grid target instead of the calibration recording (F27), and progressive recalibration (F28); #50 stays open until the researcher has the summary.
381. **S02's quick-check** (Q326): run on all 5 sessions (image stage included) once #50 (a) has finished.
382. **F45 recorded** (#50 (a)): kappa from the 1 m centre grid target instead of the calibration recording removes the upward lean and gains 0.4–0.7° at every distance on both versions (failures 25 → 26); progressive recalibration is best at 2–3 m (3.15° at 3 m) with 5–6 more failures.
383. **S02's quick-check** (decision 381, today's pipeline): all 5 sessions complete and fine, calibration usable in all, tags seen 100 %, a usable pupil in 91–100 % of frames, no warnings (contact lenses cause no detection trouble). Most targets 2–5°, like S01; 15:41 has 1 failure; 15:27 has 9 (scattered: 12, 13, 15, 16, 24, 25, 33, 34), 16:13 has 5 (bottom-right: 16, 17, 33–35); 16:02 fails every target (9–26°), a whole-session offset, the pattern of a bad calibration recording (F45's lever to be tried on it).
384. **A hypothesis for the remaining ~4°** (researcher, 7 Dec, issue #51): what is noise and what is systematic, its sources and certainty, as a finding, a conclusion and what remains to research; grilled first. Draft: not per-frame noise (medians over ~45 frames), mostly systematic per session (one-recording kappa, pye3d's eyeball from noisy near-circular ellipses), by gaze direction (cornea, top row), and the calibration moment (now removable).
385. **Generalisation caveat** (researcher): S02 will not be re-recorded; what works best on S01 may not for everyone; #43 reports S01 and S02 separately. #50's combined-kappa test (Q327) and S02 15:27's videos are run on both subjects.
386. **Kappa stays on the calibration recording** (#50, Q327 result, F46): the 1 m centre target and the combination both add failures on S02 (+6, +14), which has no upward lean; F45 is reported as an S01 result; the lean is a property of S01's calibration moment.
387. **#50 closes** (Q328) with F43–F46: the green version and today's calibration recording; defaults change in #43, S01 and S02 reported separately. The green version flips alike on S02 15:27 (tags 12 / 13: 72.8° / 59.7°; its drawing hid it); its eyeball stays drawn at the anatomical 12 mm (the eyeball's centre ~10 mm behind the iris fits the fit's 90–115 mm).
388. **Follow-up: gaze flips** (researcher, 7 Dec, issue #52): choose pye3d's pupil tilt with our eyeball, and show the gaze in the green video so a flip is visible; grilled first.
389. **#52 is the priority** (researcher, 7 Dec): choosing the pupil's tilt with our eyeball is "the key"; the eyeball keeps its anatomical 12 mm size.
390. **#52 reframed** (researcher, 7 Dec): pye3d computes its gaze with our green eyeball as its eyeball (tilt choice, pupil on the eyeball, gaze, cornea correction), not only the tilt choice; the impact shown as a table. Q329–Q333 to be re-asked.

## 2026-12-07 — Issue #52 round (Q329–Q332)

391. **pye3d's eyeball set to our green eyeball on every frame** (Q329): pye3d computes the tilt choice, the pupil on the eyeball and the gaze itself, both ways: (A) from the ellipse's shape (its frozen-model way), (B) from the pupil's place on the eyeball (its normal mode).
392. **Cornea** (Q330): (1) pye3d's own correction as is (out of its 26–49 mm range) and (2) the gaze turn only, evaluated at 49 mm (#49's method); no "none" variant.
393. **Video** (Q331): the gaze used drawn as a line out of our pupil; pye3d's own model (its eyeball and pupil) drawn in red at half the line thickness on top of our green one, to check they coincide.
394. **Judged** (Q332): a simulated check first, then a table on S01 and S02 separately (today, green, A/B × 1/2; combined, signed horizontal and vertical, failures; S02 15:27 tags 12–13); videos of the most problematic S01 and S02 recordings.
395. **F47 recorded** (#52): A2 (pye3d on our eyeball, gaze from the ellipse's shape, cornea turn at 49 mm) fixes S02's flips (15:27 tags 12 / 13: 4.5 / 3.5°; 16:02: 25 → 3 failures; S02 40 → 9) and is better at 2–3 m on S01, but adds 19 failures on S01; A1 and B fail. Videos of S01 13:35, S01 25 Nov 12:07 and S02 16:02 for the researcher.
396. **The flips get three cures, tested together** (researcher, 7 Dec, Q334 both + the boards rule): on A2, the eyeball drifting per board or one per session (steady); the pupil's tilt chosen by pye3d's test, by closeness to the previous frame's gaze (same target), or **towards the boards** (the candidate closer to the scene camera's forward direction: prior knowledge of the task, legitimate here, a limitation for general use, to be stated). Green explained: our eyeball drawn, but pye3d's gaze computed with its own eyeball; A2 is pye3d on our model.
397. **The cures on every variant** (researcher, 7 Dec): A1, B1, B2 also get the steady eyeball and the boards / boards-then-previous tilt rules; 'previous' alone is dropped (it cannot undo a flip present from the start; the planted-flip test passes for boards and boards-then-previous).
398. **F48 recorded** (#52): A2 with one steady eyeball per session and the tilt chosen towards the boards meets decision 394 on both people (S01 3.98 / 3.12 / 3.26°, 2 failures vs 25; S02 3.43 / 3.01 / 3.01°, 5 vs 40); boards-then-previous breaks; B fails with any cure. Videos of S01 13:35, S01 25 Nov 12:07, S02 16:02 with it.
399. **The new pipeline** (researcher, 7 Dec, Q335; #52 closes): pye3d computes its gaze on our steady eyeball (one per session, pupil size from the iris), gaze from the ellipse's shape, cornea turn at 49 mm, the pupil's tilt chosen towards the boards (`--pye3d-fit session --pupil-from-iris --pye3d-on-ours shape --pye3d-cornea 49mm --pye3d-tilt boards`); it becomes the default in #43, S01 and S02 reported separately; the boards rule stated as prior knowledge of the task.

## 2026-12-08 — Issue #51 round (Q336–Q341)

400. **#51 delivers** (Q336): finding F49 with an error-budget table (source, size, evidence, noise or systematic, certainty), a short draft conclusion and a "to be researched" list, in research/findings.md and research/2026-12-08-remaining-error.md. **If systematic sources remain, Q322's rig sweep is re-run on the new pipeline** (researcher). **The eye assumptions as a per-person systematic error** (researcher: eyes are unique; the error need not be the same per person but should repeat at the same grid position, e.g. top-left, across boards): tested by whether each person's signed error repeats by grid position across boards and sessions, and differs between S01 and S02.
401. **"Not noise" shown with numbers** (Q337): per target, the frame-to-frame wobble of the gaze during a hold and what survives into the median (wobble / √frames), against the per-target error.
402. **Redone on the new pipeline** (Q338): kappa's and our steady eyeball's spread between sessions; E10/E11 quoted as measured on the old pipeline.
403. **"Depends on the person"** (Q339): S01's upward lean, S02's flips (eye facing the camera more squarely), S02's contact lenses (no detection trouble); 2 people only.
404. **Certainty labels** (Q340): shown, supported, open.
405. **Limitations stated** (Q341): the tilt chosen with knowledge of the task, the cornea correction borrowed at 49 mm, 2 people, a chin rest.
406. **F49 recorded** (#51): on the new pipeline ~85 % of the per-target error is systematic (noise leaves 0.43–0.57° in a median); a per-session offset (kappa ±1.1–1.2°, eyeball ±3–7 mm) and a pattern by gaze direction (22 % / 64 % of the residual; shared shape r = +0.64, personal strength ~3×); the rig re-run moves ≤ 0.3°. Draft conclusion in research/2026-12-08-remaining-error.md.
407. **#51 closes; the pipeline is final** (researcher, 8 Dec, Q342): no more method changes; decision 399's pipeline is the default (switched in at the start of #43). The #51 analysis becomes a reproducible experiment in the repo (not a scratch script), so the report explains the remaining error with concrete, re-runnable analysis; a cornea model of our own is future work.
408. **No storage changes during the project** (researcher, 8 Dec, Q343): 200 GB freed elsewhere; compressing or moving the raw videos (options measured: general compression 0 %, better FFV1 ~10–25 %, lossy copies or an external drive) can wait until after the project.
409. **Both reports written in full** (researcher, 8 Dec): from the skeletons, one sentence per line, an empty line between paragraphs; what #39/#43 add is left marked; storage untouched (decision 408).

## 2026-12-08 — Issue #54 round (Q344–Q348)

410. **Processing moves to a background queue** (Q344): `record-session` saves, prints its summary and returns; the side-by-side video and the quick check go into a queue, one session at a time, in recording order.
411. **Nothing runs while recording** (Q345 (b), researcher: "I'd rather process everything after"): a check running when a recording starts is paused and resumes when it ends; queued checks wait.
412. **Results** (Q346): `quick_check.txt` in the session folder, a macOS notification and the result spoken; `uv run quick-check --status` lists queued, running and done.
413. **The quick check uses the final pipeline** (Q347, decision 399); the other defaults switch in #43.
414. **Tests** (Q348): processed after the recording command has exited; two sessions in order; the result file; a frame-rate warning on a session with frames removed.
415. **S01 keeps its five 20 Nov sessions** (Q349, #39): the two 25 Nov runs (11:49, 12:07) move to `data/sessions/archive/`, so everyone has one sitting of five sessions; chosen by sitting, not by result (decision 156).
416. **Participants' marks** (researcher, #39): S02 contact lenses and long blinks; S04 dark iris; S05 moved their head between sessions 1–2 and 3–5 (`data/participants.json`).
417. **Every experiment runs on both pipelines** (Q350, #39/#43): `uv run experiment <E> --pipeline final|original`, final the default (decision 407); folders end in `_final` / `_original`; simulated sessions keep their own settings.
418. **E2/E3/E4's image runs for everyone** (Q351): undistort off, crop off, glint crop, Hough and blob on all 25 sessions.
419. **The overnight run** (#39): `caffeinate -ims uv run python tools/overnight.py` (image runs, tracks, every experiment × pipeline; restartable, `--status`); tracks kept on disk per session and setting (keyed by settings, image files and code); a half-written `tags.csv` no longer counts as a finished image run.
420. **A degenerate pupil circle is a bad fit, not a crash** (#39 overnight run): E4 on the final pipeline crashed on S02 16:13's blob ellipses (a trial eyeball put the circle's plane through the camera: singular matrix); the projected ellipse is now a huge finite miss there and the fits reject the step; E1 final is identical before and after (only the crash changes); E4 final re-run at the end of the night.
421. **#39 closes on F50** (Q352–Q353): E1 on all five people, final vs original, is the #39 finding; the other experiments' five-person results go into #43's short results lines; the E1 figure's title/legend overlap is fixed in #43's side-by-side redraw.
422. **The headline numbers go in one table** (Q354, #43): one row per experiment, original next to final, in one summary file used by the report; not spread over each experiment's folder.
423. **E1 side by side** (Q355, #43): `uv run experiment E1-both` runs E1 on both pipelines in one go; the figure shows the error vs distance on each (same scale), both pooled in one panel (researcher: "original and final per distance in a single panel") and failures per person on each; sessions above the scale are listed per distance at one ▲; the title sits above the legend (decision 421).
424. **Each experiment's headline** (Q356, #43): the claim its finding already makes (F19–F49), on original and final for all five people, pooled at 1 / 2 / 3 m where it applies; E10 (simulation only) 'same'; REMAIN final only.
425. **E4 per person** (#43, decision 295, researcher: "sure"): person rows per detector and board (sessions used, sessions that could not be calibrated, dark iris marked), a pool without the dark iris, and a per-person panel; E4 title above its legend. Result: the dark iris (S04) works with all three detectors (3.0–3.1°); Hough and the dark blob cannot calibrate any S02 session (contact lenses), the dark blob none of S05 and Hough 2 of 5.
426. **E7(d)'s third prediction across people is skipped** (#43, researcher, 10 Dec; replaces the #32 note, decision 271): simulation already sweeps kappa (F33); on real data the re-seating shift (F31, 18–27°) buries any kappa effect on parallax (3–5°), and five people give five points. Reported as a limitation: prediction (3) shown in simulation only.
427. **The reports' E1–E9 are rewritten to five people** (Q357, #43; replaces decision 247's "figures stay those of the original method"): each experiment's numbers on all five people, original pipeline with a final-pipeline line, figures regenerated from the overnight runs.
428. **The simulator's eye moves to where the iris puts it** (Q358, #43): from pye3d's ~31 mm placement of S01's eye to the iris-based ~90 mm; E10, E11 and the simulated parts re-run; Project B says what changed.
429. **#43 closes** (10 Dec): every experiment on five people and both pipelines (F51, research/results-summary.md); both reports rewritten under #todo marks (the researcher commits report/); E10/E11 on the simulator's eye at 83 mm.
430. **Cleanup after the reports** (#55, researcher, 15 Dec; retires decisions 410-412): `tools/overnight.py` and the background queue (`process-queue`) move to `.archive/code/`; `record-session` prints the quick-check command instead of queuing it. The target generator, the pipeline, the simulator and every experiment stay.
