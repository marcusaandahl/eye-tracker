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
