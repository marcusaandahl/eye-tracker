# 5. The code

A monorepo: four Python packages under `packages/`, run with `uv run <command>` from the repo root.

This page is the map. For the code itself, step by step with one real frame followed through, see [page 8](8-code-step-by-step.md).

## The four packages and who uses whom

```mermaid
flowchart BT
    CORE["<b>et_core</b> (packages/core)<br/>geometry and the gaze stage<br/>no cameras, no images"]
    REAL["<b>et_real</b> (packages/real)<br/>cameras, video, EllSeg, tags"]
    SIM["<b>et_sim</b> (packages/sim)<br/>the virtual rig"]
    ANA["<b>et_analysis</b> (packages/analysis)<br/>explorer, figures, 3D view"]
    REAL --> CORE
    SIM --> CORE
    ANA --> CORE
    ANA --> SIM
```

The arrows point to what a package imports. `et_core` imports none of the others, which is why real and simulated sessions go through exactly the same gaze stage.

## Commands → where they live

| Command | Does | Module |
|---|---|---|
| `calibrate-lens` | a camera's lens from a live checkerboard | `et_real.calibrate_lens` |
| `edit-rig` | update `calibration/rig.json` | `et_real.record_session` |
| `record-session` | a guided recording | `et_real.record_session` |
| `play-session`, `export-session` | watch a session; write `side_by_side.mp4` | `et_real.record_session`, `et_real.export_session` |
| `process-session` | images → errors (page 4) | `et_real.process` |
| `simulate-session` | a perfect virtual session | `et_sim.simulator` |
| `null-test` | simulate + process, check it comes out perfect | `et_analysis.null_test` |
| `explorer` | the interactive page with knobs | `et_analysis.explorer` |
| `view-3d` | a rotatable 3D view of a session | `et_analysis.view_3d` |
| `report-figures` | the report's figures for a session | `et_analysis.report_figures` |
| `python tools/make_targets.py` | the printable tag PDFs | `tools/` |
| `python tools/camview.py` | look at a camera | `tools/` |

## et_core: the shared core

How `gaze.py` uses the other files, in order (`session.py` reads the folder; `rig.py`, `lens.py` read the calibration copies):

```mermaid
flowchart LR
    E["ellipse.py<br/>one row of<br/>ellipses.csv"] --> PC["pupil_checks.py<br/>keep or drop"] --> EM["eye_model.py<br/>pye3d: eyeball +<br/>optical axis"] --> RG["rig_geometry.py<br/>into the rig frame"] --> K["kappa.py<br/>visual axis"] --> ER["error.py<br/>gaze point, error"]
    TG["tag_geometry.py<br/>target position<br/>from tags.csv"] --> ER
```

| File | In one line |
|---|---|
| `protocol.py` | the steps of a recording: which target, in which order, how long |
| `session.py` | read a session folder (frame times, segments, calibration copies) |
| `rig.py`, `lens.py` | `rig.json` and the lens files |
| `ellipse.py` | the one ellipse format, and converters to OpenCV's and pye3d's |
| `tag_geometry.py` | a tag's 3D position from its 4 corners and printed size |
| `rig_geometry.py` | where each camera is and how it is turned (the frames on page 2) |
| `eye_model.py` | the wrapper round pye3d, with its corrections and the fixed eyeball |
| `kappa.py` | fit kappa; turn an optical axis into a visual axis |
| `error.py` | gaze point at a depth; the error angles; median per target |
| `pupil_checks.py` | which pupils to drop, and why |
| `gaze.py` | **the gaze stage**: all of the above in order; `track_eye` (slow) then `evaluate` (fast) |
| `synthetic.py` | a perfect eye for tests |

## et_real: the real world

| File | In one line |
|---|---|
| `record_session.py` | the recording script: cameras, voice, keys, preview |
| `guide.py` | the step machine behind it (keys + clock in, "say"/"tick" out) |
| `session.py` | write and check the videos |
| `calibrate_lens.py`, `calibration.py` | lens calibration, live and the maths |
| `undistort.py` | remove lens bending |
| `ellseg/` | the EllSeg network and its weights |
| `eye_crop.py` | run EllSeg on a crop that follows the eye |
| `pupil_checks.py` | measure darkness and size for the checks |
| `tags.py` | draw and detect AprilTags |
| `image_stages.py` | stage 1 of processing |
| `process.py` | `process-session`: stage 1 + stage 2 + video |
| `gaze_video.py`, `export_session.py`, `display.py` | the videos |

## Types

Every function says what it takes and gives. Arrays get names that say what they are, from `et_core/named_types.py`:

| Name | What it is |
|---|---|
| `PointMM` | 3 numbers: a position in mm (the variable name says which frame) |
| `Direction` | 3 numbers of length 1: a direction (optical axis, line of sight) |
| `Rotation` | 3×3: a camera's axes in the rig frame |
| `CameraMatrix`, `Distortion` | a lens: K and its 5 distortion numbers |
| `Image`, `GreyImage` | a picture: colour (BGR) or one brightness per pixel |
| `TagCorners`, `PixelPoints` | pixel positions: a tag's 4 corners, or N points |
| `CvEllipse` | OpenCV's ellipse `((cx, cy), (w, h), angle)`; `et_core.ellipse.Ellipse` is the project's own |
| `Seconds`, `Times` | a time, or one per frame, on the recording's clock |
| `Camera` | `"eye"` or `"scene"` |

The gaze stage passes these along (all in `et_core/gaze.py`):

```mermaid
flowchart LR
    CSV[("ellipses.csv<br/>one row per eye frame")] --> TF["<b>TrackedFrame</b><br/>frame, t, drop reason<br/>+ <b>EyeSample</b> (pye3d, eye camera frame)<br/>or None if dropped"]
    TF -- "evaluate:<br/>into the rig frame,<br/>knobs applied" --> EF["<b>EvaluatedFrame</b><br/>+ its Segment<br/>+ <b>RigSample</b>"]
    EF --> GR[("<b>GazeRow</b> → gaze.csv<br/>per frame on a target")]
    EF --> RR[("<b>ResultRow</b> → results.csv<br/>per step")]
    EF --> ER[("<b>EyeballRow</b> → eyeball.csv")]
```

A `DropReason` is one of `"low_confidence"`, `"not_darker"`, `"too_big"`. The types are checked with `uvx pyright` (settings in `pyrightconfig.json`): 0 errors. They are only checked by that command, not while the code runs.

## Tests

`uv run pytest` (about 1.5 minutes). Each package has a `tests/` folder. Most tests run on simulated or drawn data, where the right answer is known; the few that need real eye images skip when `data/` is missing.
