# Components: what goes in, what comes out

An overview of every component in the pipeline, in the order data flows. Keep it up to date when a component is built or changed. **Status** says whether it exists yet.

```mermaid
flowchart LR
    board["Checkerboard"] --> lenscal["Lens calibration<br/>K + distortion, per camera"]

    eyecam["Eye camera"] -->|frames| undE["Undistort"]
    lenscal -->|"eye camera K, distortion"| undE
    undE --> ellseg["EllSeg"]
    ellseg -->|"ellipse + confidence"| conv["Ellipse converter"]
    conv --> eye["EyeModel<br/>(pye3d)"]
    lenscal -->|"focal length, lens centre"| eye
    eye -->|"eyeball centre + optical axis<br/>(eye-camera mm)"| kappa["Kappa"]
    kappa -->|"visual axis"| xform["Eye camera to<br/>scene camera"]
    rig["Rig file"] --> xform

    scenecam["Scene camera"] -->|frames| undS["Undistort"]
    lenscal -->|"scene camera K, distortion"| undS
    undS --> tags["AprilTag detection"]
    tags -->|"calibration target"| kappa
    tags -->|"target position + depth"| err["Error"]
    xform -->|"eye position + gaze<br/>(scene-camera mm)"| err

    classDef built fill:#d4edda,stroke:#2e7d32,color:#000
    classDef todo fill:#fff3cd,stroke:#b8860b,color:#000
    class conv,eye,rig,err,lenscal built
    class undE,undS,ellseg,kappa,xform,tags built
```

Green = built (`packages/core`, `packages/real`); everything in the chain is built as of issue #4.

## The commands, in the order they are used

Every command is `uv run <command>`, from the repo root. Keep this table up to date when a command is added.

**1. Once per rig (or when a camera, lens or mount changes)**

| Command | What it is for |
|---|---|
| `calibrate-lens` | Measure a camera's lens (K + distortion) from checkerboard views → `calibration/<camera>.json`. |
| `edit-rig` | Enter or check the rig measurements (camera positions, tilts) in `calibration/rig.json`. |

**2. Per recording**

| Command | What it is for |
|---|---|
| `record-session` | Record a session: warm-up, calibration target, 1 → 2 → 3 m boards → `data/sessions/<date_time>_<subject>_full/` (`--only-1m` for the old 1 m run). |
| `play-session` | Watch a recorded session's eye and scene video side by side. |
| `export-session` | Write `side_by_side.mp4` (with the gaze, once the session is processed). |

**3. Processing**

| Command | What it is for |
|---|---|
| `process-all` | **The usual one.** Run the slow image stages (undistort, EllSeg, tags) that any full session is missing; times each. `--also-crop-off` adds the whole-image run. Run overnight after recording. |
| `process-session <session> [flags]` | One session, one setting (the switches on guide page 9) → `processed/<run>/` with `results.csv` and `gaze.mp4`. For looking at one run in detail. |

**4. Results**

| Command | What it is for |
|---|---|
| `experiment <E#> [sessions]` | **The report's numbers.** One experiment (E1–E11) on every full session (or those given) → `figures/experiments/<E#>/<date_time>/`. Needs `process-all` first. |
| `report-figures <session>` | The older per-session report figures (error vs distance with switches, grid position, parallax) → `figures/<session>/report/`. |
| `explorer` | Interactive page: pick sessions, move the error knobs, see the 3D view and error graphs live. |
| `view-3d <session>` | A session's eye, cameras, targets and gaze rays in 3D → `figures/<session>/3d_view.html`. |

**5. Simulation and checks**

| Command | What it is for |
|---|---|
| `simulate-session` | One perfect simulated session → `data/sim/` (`--order solo_full` for the real 1-2-3 m run). |
| `simulate-people` | 5 error-free simulated people (`SIM1`–`SIM5`) for the experiment tests; never results. |
| `null-test` | Simulate, process and check that a perfect eye gives ≈ 0° (PASS/FAIL + step figures). |

**Typical flow for the report:** `record-session` (per person) → `process-all` (overnight) → `experiment E1` … `experiment E11`.

## Cameras
*Status: hardware, in use.*
- **In:** nothing (USB). Focus is locked with the camera's screws (DECISIONS 42).
- **Out:** frames at **640×480**, which is full resolution for both cameras (findings F7). Measured while recording both at once (first session, 2026-11-13): eye camera **31.6 fps**, scene camera **20.9 fps**, no gaps. Camera index 0 is the eye camera, 1 the scene camera (DECISIONS 80).

## Lens calibration (OpenCV `calibrateCamera`)
*Status: built and run (issue #2); both cameras PASS (findings F7). `uv run calibrate-lens`; method in [ADR 0004](adr/0004-lens-calibration.md).*
- **In:** 20 live views of a checkerboard, grabbed automatically when the whole board is sharp and new (moved, resized or tilted), covering the image edges; plus the square size **measured** on the print. Boards: 25 mm for the scene camera, 2/3/4 mm for the eye camera (`tools/make_targets.py`).
- **Out**, saved as JSON per camera:
  - `K`: the camera matrix. **fx, fy = focal length in pixels** (how strongly the lens magnifies); **cx, cy = lens centre**, the pixel the middle of the lens points at;
  - `distortion` (k1, k2, p1, p2, k3): how much the lens bows straight lines;
  - `resolution` it was calibrated at; `reprojection_error_px` (how well it fits; aim < 0.5 px);
  - `_info`: date, board, number of views, image coverage, and how far the two halves' `K` differ.
  - Saved to `calibration/<camera>.json`; the frames to `data/calibration/<camera>/<date>/`.

## Recording (`uv run record-session`)
*Status: built (issue #3), not yet run on the rig. Format: [ADR 0005](adr/0005-session-format.md).*
- **In:** both cameras (0 = eye, 1 = scene); the calibration files in `calibration/`: both lens calibrations, the default rig `rig.json` (opened for checking before each session, `--skip-rig` to use it unedited) and `tags.json` (measured tag sizes); subject and eye; the targets with fixation dots (`tools/targets/targets_1m_ids9-17_80mm.pdf`).
- **Out:** a session folder: lossless video + per-frame times for each camera, `segments.csv` (which target, from when to when), copies of the rig and lens files. Then a printed check, `side_by_side.mp4` (time-matched, expected target in yellow; once processed, also the pupil ellipse and gaze points, decision 108; `uv run export-session`) and playback (`uv run play-session <folder>`).

## Undistortion (OpenCV)
*Status: built (issue #4), `et_real.undistort`; switchable (`--no-undistort`).*
- **In:** a frame, plus that camera's `K` and `distortion`.
- **Out:** the frame with straight lines made straight again. Done **always**, before EllSeg and tag detection, because pye3d has no distortion model.

## EllSeg (pupil detector)
*Status: `et_real.ellseg` (moved from `tools/ellseg` in issue #4), run by `et_real.image_stages`. Can fit a dark iris patch instead of the pupil with high confidence (findings F12).*
- **In:** one eye image, grayscale or colour, any size. Internally it is letterboxed to **320×240** (the network's fixed input) and the result is mapped back.
- **Out:**
  - `pupil`: the pupil ellipse in the original image's pixels, in OpenCV format `((cx, cy), (w, h), angle)`. It is the **full** ellipse, including the part under the eyelid;
  - `iris`: the iris ellipse, same format;
  - `pupil_confidence` (0–1): the network's mean "this is pupil" probability over the pupil pixels;
  - `seg`: the per-pixel labels (background / iris / pupil); `ms`: time taken.
- Weights: pretrained `all`, downloaded once to `~/.cache/eye-tracker/ellseg/`.

## Ellipse converter (`et_core.ellipse.Ellipse`)
*Status: built (issue #1).*
- **In:** an ellipse from OpenCV/EllSeg (`from_opencv`) or pye3d (`from_pye3d`).
- **Out:** our one format: centre (x, y) px, full `major` and `minor` axis lengths, `angle` = direction of the major axis in degrees. `to_pye3d()` converts back (minor axis first).

## Eye model: pye3d (`et_core.eye_model.EyeModel`)
*Status: built (issue #1).*
- **Set-up, once:**
  - **focal length** in pixels: pye3d needs it to turn the ellipse's shape into a 3D tilt (we pass the mean of fx and fy from `K`);
  - **image resolution** (width, height);
  - **lens centre** (cx, cy from `K`): pye3d itself ignores it and assumes the middle pixel; our wrapper shifts each ellipse to make up for it (`lens_centre_correction`, on by default);
  - **refraction** on/off: off = Świrski model, on = pye3d's cornea correction.
- **In, per frame:** the pupil ellipse (from an **undistorted** image), its **confidence** 0–1 (EllSeg's `pupil_confidence`) and a **timestamp** in seconds. pye3d's confidence cut-offs: ≥ 0.98 builds the eyeball model, ≥ 0.8 is used for gaze, < 0.7 makes pye3d search the image itself, which needs the frame (not passed yet). The thresholds are open to change (DECISIONS 74, findings F4).
- **Out, per frame:** `eyeball_centre_mm` and `gaze_direction` (unit **optical** axis, pointing out of the eye), both in eye-camera mm (ADR 0002); `confidence`, `model_confidence`; `warmed_up` (true after 5 s; pye3d needs varied gaze before its eyeball centre is trustworthy).
- **Fixed inside pye3d:** the pupil centre sits **10.39 mm** from the eyeball centre.

## Kappa (optical axis → visual axis)
*Status: built (issue #4), `et_core.kappa`.*
- **In:** the optical axes (rig frame) while the person looks at the calibration target (centre of the 1 m board) and the eye → target directions.
- **Out:** two Fick angles (horizontal, vertical) per person, added to every later optical axis (DECISIONS 100); saved as `kappa.json`.

## Rig file (`et_core.rig.Rig`)
*Status: built (issue #1). Entered by editing `calibration/rig.json` in a text editor: `uv run edit-rig`, or the first step of `record-session` (#3, #12).*
- **In:** measured by hand each session: the scene camera's tilt axis from the eye camera's tilt axis (calipers, level rig frame) and both camera tilts (phone inclinometer, up = positive); plus each camera's tilt-axis-to-lens-tip offset, known from the mount design. Details in ADR 0002.
- **Out:** the default `calibration/rig.json`, copied into each session. The eye-camera → scene-camera transform is built from it in #4.

## Tag sizes (`et_core.tag_geometry.TagSizes`)
*Status: built. File: `calibration/tags.json`.*
- **In:** each printed batch of tags: IDs, nominal size, size measured on the paper (1 m board: 80 mm printed as 76.8 mm).
- **Out:** a tag's real size by ID, for tag pose (distance) in #4. Copied into each session.

## AprilTag detection (OpenCV ArUco, family tag36h11)
*Status: built (issues #3, #4): detection in `et_real.tags` (AprilTag corner refinement, findings F9); centre and 3D position in `et_core.tag_geometry`.*
- **In:** an undistorted scene-camera frame, the scene camera's `K`, and each tag's printed size.
- **Out:** each visible tag's ID (which target) and its position in scene-camera mm (so its depth).

## Error (`et_core.error`)
*Status: built (issues #1, #4): `et_core.error`, per-target median after 0.5 s.*
- **In:** the eye position and gaze direction, the target position and a depth (assume 1 m or known depth), all in scene-camera mm.
- **Out:** angles in degrees. `error_at_scene_camera` is the main metric, `error_at_eye` the secondary (ADR 0003).

## Processing (`uv run process-session`)
*Status: built (issue #4), [ADR 0006](adr/0006-processing-pipeline.md). The gaze stage is `et_core.gaze`, shared with the simulator (DECISIONS 111), split into `track_eye` (pye3d, once) and `evaluate` (knobs onwards, ~350 ms, in memory; issue #10). Knobs: `--knob` (findings F15).*
- **In:** a session folder.
- **Out:** `processed/<run>/`: `gaze.csv`, `results.csv`, `kappa.json`, `settings.json`, `eyeball.csv` (pye3d's eyeball centre on every kept frame), `gaze.mp4`; the image stages' `ellipses.csv` and `tags.csv`.

## Simulator (`uv run simulate-session`, `et_sim.simulator`)
*Status: v1 built (issue #9, DECISIONS 112): no cornea; error knobs after pye3d in #10 (`process-session --knob`, the explorer). Depends on `et_core` only.*
- **In:** the rig and lens files (default: `calibration/`), the eyeball centre in eye-camera mm, a kappa, the recording order (full or solo 1 m).
- **Out:** a session folder in `data/sim/`, with no video unless `--video` (drawn eye and scene videos for watching, so `process-session` also makes a `gaze.mp4`; DECISIONS 118): the session files, the image stages' `ellipses.csv` and `tags.csv` (exact), and `truth.csv` (true eyeball centre, optical axis, line of sight and target per eye frame, scene-camera mm). Processed by `process-session --no-refraction`.

## 3D view (`uv run view-3d`, `et_analysis.view_3d`)
*Status: built (issue #11, DECISIONS 117). Also written by `null-test`.*
- **In:** a processed session. Simulated: the true eye from `truth.csv`. Real (Q76): pye3d's median eyeball centre (`eyeball.csv`), the line of sight at the calibration target (`gaze.csv`) and the optical axis from it minus kappa (`kappa.json`). Plus rig, lenses, tag sizes.
- **Out:** `figures/<session>/3d_view.html`: interactive (rotate, zoom, a dropdown to highlight one target's ray); the toolbar's camera icon saves a report-quality PNG.

## Explorer (`uv run explorer`, `et_analysis.explorer`)
*Status: built (issues #15–16, ADR 0007, DECISIONS 121–134).*
- **In:** every session in `data/sessions/` and `data/sim/` whose image stage has run; the page opens the newest (or the folder given). One main session plus any others to compare; pye3d runs once per session, the first time it is picked (`Tracks`).
- **Out:** a local page (Dash, http://127.0.0.1:8050): a session picker and knob sliders; the 3D view (compared sessions' rays in their own colour), the eye camera's pupil centres and eyeball centre, error vs distance (known depth; assume 1 m; compared sessions' curves) and per-target errors. Each knob move re-runs `evaluate` in memory (about 0.5 s simulated, 0.7 s real) and writes nothing. "Save snapshot" writes `knobs.json` and four PNGs to a new `figures/<session>/explorer/<date_time>/`. Since #16/#17 (DECISIONS 135, 137): each graph is a panel that closes, with a legend switch and a "?" help; each knob has a box showing its value where an exact one can be typed; a headline table (fitted kappa, each board's median error) sits above the knobs; a faint "no knobs" curve shows while a knob is set; boards keep one colour on every graph; "Updating…" shows while a change is worked out.

## Report figures (`uv run report-figures <session>...`, `et_analysis.report_figures`)
*Status: built (issue #7, DECISIONS 126, 151).*
- **In:** processed sessions (image stage run).
- **Out:** `figures/<session>/report/`: error vs distance with each switch flipped (refraction, lens centre, fixed eyeball; the explorer's graph), per-target errors, error by grid position (centre / edges / corners), the parallax check (how far "assume 1 m" moves the gaze point vs b × |1/d − 1/1 m|, and the signed vertical errors); `summary.csv`, `grid_position.csv`, `parallax.csv`. Overwritten each run.

## Batch image stages (`uv run process-all`, `et_real.process_all`)
*Status: built (issue #20, DECISIONS 184, 189).*
- **In:** every full 1-2-3 m session in `data/sessions/` (not the archive).
- **Out:** the missing image stages (`processed/images_…/ellipses.csv`, `tags.csv`): crop on by default, `--also-crop-off` for the whole-image run; the time each one took.

## Experiment runner (`uv run experiment <E#>`, `et_analysis.experiments`)
*Status: built (issue #20, PRD 06, DECISIONS 154–159, 183–188); experiments are added by #21 onwards.*
- **In:** sessions (default: every full session in `data/sessions/`), `data/participants.json` (outside git: the dark-iris mark).
- **Out:** a new `figures/experiments/<E#>/<date_time>/`: `results.csv`, `figure.png`, `about.md` (question, sessions, participants, what was left out and why). Everything after the image stage in memory, pye3d once per session and setting. Incomplete sessions are excluded; a target whose tag or pupil is never found is left out on its own. Pooled = each person weighs the same, also without the dark iris.

## Simulated test people (`uv run simulate-people`, `et_sim.people`)
*Status: built (issue #20, DECISIONS 183, 188).*
- **In:** how many (default 5), a seed.
- **Out:** error-free sessions in the real 1-2-3 m protocol (`simulate-session --order solo_full`), subjects `SIM1`… with their own eyeball and kappa, and a `participants.json` marking `SIM3` dark iris, in `data/sim/<date_time>_people/`. For the automatic tests; never results.

## Visual null test (`uv run null-test`, `et_analysis.null_test`)
*Status: built (issue #8, DECISIONS 116). See [null-test.md](null-test.md).*
- **In:** the rig and lens files (default: `calibration/`), the recording order.
- **Out:** a simulated, processed session in `data/sim/`, PASS/FAIL, and four step figures in `figures/<session>/`.

## Synthetic eye (`et_core.synthetic`)
*Status: built (issue #1); reused by the simulator (PRD 04).*
- **In:** eyeball centre (mm), gaze direction, a `LensCalibration`; pupil 10.39 mm from the centre, radius 2 mm.
- **Out:** the exact pupil ellipse a perfect camera would see (no noise, no cornea, no distortion).
