# How it works: the rig, the pipeline and the code

This file explains the whole project, from the rig to the experiments, in the order the data flows. The [README](../README.md) gives the overview and the list of commands. The results are in [research/findings.md](../research/findings.md). Decisions are cited as "decision N" ([DECISIONS.md](../DECISIONS.md)); technical choices are in [adr/](adr/).

**Contents:** [1 The idea](#1-the-idea) · [2 The rig](#2-the-rig) · [3 A recording](#3-a-recording) · [4 Processing](#4-processing) · [5 The two pipelines](#5-the-two-pipelines-original-and-final) · [6 Switches and knobs](#6-switches-and-knobs) · [7 The simulator](#7-the-simulator) · [8 Experiments and analysis](#8-experiments-and-analysis) · [9 The code](#9-the-code) · [10 Glossary](#10-glossary)

```mermaid
flowchart LR
    subgraph REAL["Real world (et_real)"]
        REC["record-session<br/>subject looks at 27 targets"] --> SES[("session folder<br/>eye.mkv · scene.mkv<br/>segments.csv · rig.json")]
        SES --> IMG["image stages (process-all)<br/>pupil ellipse per eye frame<br/>tag corners per scene frame"]
    end
    subgraph SIM["Simulator (et_sim)"]
        SIMREC["simulate-session<br/>a perfect eye, the same rig"] --> SIMSES[("sim session<br/>exact ellipses + tags<br/>truth.csv")]
    end
    IMG --> GAZE
    SIMSES --> GAZE
    subgraph CORE["Shared core (et_core)"]
        GAZE["gaze stage<br/>eye model → kappa →<br/>gaze point → error"]
    end
    GAZE --> ANA["et_analysis<br/>experiments · explorer · 3D view"]
```

In one sentence: one camera films the eye and another films what the eye looks at. The code works out where the eye looks, compares that with the target it really looked at (a tag with a dot), and gives the difference in degrees. The simulator does the same with a perfect virtual eye, so errors can be switched on one at a time.

---

## 1. The idea

```mermaid
flowchart TB
    CORE["Shared core<br/>one pipeline for real and simulated sessions"]
    A["<b>Project A</b><br/>Measure the error of a real eye tracker,<br/>swapping one part at a time<br/>→ an <b>error budget</b>"]
    B["<b>Project B</b><br/>Make a simulation go wrong in the same way<br/>as the real tracker<br/>→ a <b>list of what must be wrong</b>, with sizes"]
    CORE --> A
    CORE --> B
    A -- "real errors to match" --> B
```

- **Project A** asks where the error comes from. It swaps one part at a time (the pupil detector, the eye model, the depth, a correction on or off) and sees how the error changes.
- **Project B** asks what has to be wrong inside a simulation before it is as wrong as a real eye tracker, and wrong in the same shape. Simulations usually come out perfect, but real trackers don't.

**Error** means the angle, seen from the scene camera, between the target and where the tracker says the eye looks. There is one number per target, in degrees, and it is always reported three ways: combined, signed horizontal (+ = right) and signed vertical (+ = below). 1° is about a thumbnail's width at arm's length.

Each source of error has its own **shape**, meaning how it changes with distance or with where the eye looks. That is what lets a measured curve be split into "this much from here, this much from there":

| What is wrong | Its shape |
|---|---|
| eyeball centre in the wrong place | shrinks with distance |
| kappa (the eye's personal aim offset) wrong | the same at every distance |
| the cornea's bending of light mismodelled | grows towards the edges |
| a camera not quite where it is thought to be | part of each of the above |
| lens distortion not corrected | grows towards the image edge |
| pupil detection noisy, eyelids | random, but not evenly |
| the wrong depth (parallax) | zero at 1 m, grows beyond ([§2](#parallax)) |

The measured sizes are in `research/findings.md` (experiment `SIZES`, F-numbers).

## 2. The rig

![The rig from the side](img/rig.svg)

| Part | What it is | Measured in |
|---|---|---|
| eye camera | infrared camera (built-in IR LEDs) under the eye, tilted 30° up, ~5 cm away, 640×480 | `calibration/eye_camera.json` (lens) |
| scene camera | a fixed Logitech C525 webcam above it, looking forward, 1920×1080 (decision 140) | `calibration/scene_camera.json` (lens) |
| rigid frame | holds both cameras; the scene camera is 195.7 mm above the eye camera's tilt axis | `calibration/rig.json` |
| chin rest | keeps the head still, so the eye barely moves relative to the cameras | – |
| boards | a 3×3 grid of AprilTags at 1, 2 and 3 m, each with a fixation dot | `calibration/tags.json` (printed sizes) |

The targets are printed with `uv run tools/make_targets.py`. Tag ID = distance number × 9 + grid position (1 m: 9–17, 2 m: 18–26, 3 m: 27–35; grid positions run row by row from the top left, 4 = centre).

### Three coordinate frames

Every position is in millimetres in one of three frames. `et_core.rig_geometry` converts between them ([ADR 0002](adr/0002-coordinate-systems.md)).

```mermaid
flowchart LR
    EC["<b>eye camera frame</b><br/>where the eye model gives<br/>the eyeball and its direction"] -- "rig.json:<br/>tilt 30°, lens offset" --> RIG["<b>rig frame</b><br/>level, origin on the eye camera's tilt axis<br/>x right · y down · z forward<br/>(kappa is fitted here)"]
    RIG -- "rig.json:<br/>scene camera offset" --> SC["<b>scene camera frame</b><br/>where the tags are found;<br/>the error is measured here"]
```

### From a pupil to where the person looks

![Ellipse to eye model to kappa](img/kappa.svg)

1. **A pupil detector** (EllSeg, a neural network) finds the pupil in each eye image and fits an ellipse to it.
2. **The eye model** uses many such ellipses. A round pupil seen at an angle looks like an ellipse, so the ellipses' shapes and positions tell where the eyeball is and which way it points (the **optical axis**).
3. **Kappa** turns that into the **visual axis**, where the person actually looks. It is a personal offset of a few degrees, measured once on the calibration target (the centre of the 1 m board).

### Parallax

![Parallax](img/parallax.svg)

The gaze is a line, not a point, so placing a point on it needs a depth. With the **known depth** (from the tag's size in the scene image), the point lands on the target. If the tracker **assumes 1 m**, the point is on the right line but in the wrong place. The scene camera sits `b` above the eye, so it sees that point off to the side. "Zero-error" simulations usually leave this error out. Both depths are always computed.

## 3. A recording

`uv run record-session --subject S01 --eye right [--skip-rig]`. The rig file opens for checking first (`--skip-rig` uses it unedited). The voice says each step. **Space** = "I'm looking at it, record", **Enter** = repeat the instruction, **q** = stop (what was recorded is kept).

```mermaid
flowchart LR
    W1["warm-up<br/>10 s<br/>look at the<br/>1 m corners"] --> C["calibration<br/>target<br/>(1 m centre)"] --> G1["1 m board<br/>9 targets<br/>× 3 s"]
    G1 --> X2["set up the<br/>2 m board"] --> W2["warm-up<br/>10 s"] --> G2["2 m board<br/>9 targets<br/>× 3 s"]
    G2 --> X3["set up the<br/>3 m board"] --> W3["warm-up<br/>10 s"] --> G3["3 m board<br/>9 targets<br/>× 3 s"]
    style C fill:#ffe9a8
    style X2 fill:#eeeeee
    style X3 fill:#eeeeee
```

- **Warm-up** lets the eye model work out where the eyeball is (the eye needs to move around).
- **Calibration target** is where kappa is measured. Everything after it is a test.
- **Space on a target** only starts if the scene camera sees that target's tag. Then 3 s are recorded and a tick sounds.
- The cameras film continuously in their own threads, stamping each frame on one shared clock. `segments.csv` records which target was looked at, and when.

Afterwards `record-session` prints a check. Then `uv run quick-check data/sessions/<session>` should be run before the participant leaves. It runs the image stages if needed (~7 min), then reports whether the session is complete, the share of frames with a tag and a usable pupil per target, an error per target on the final pipeline, and a verdict. It warns about an unusable calibration recording or dropped frames. `--dark-iris` adds the dark-iris check, and `--all` checks how often the calibration recording is unusable across every session.

### The session folder

```
data/sessions/2026-12-09_191949_S05_full/      date_time_subject_run
├── eye.mkv, scene.mkv          the two videos (lossless)
├── eye_frames.csv              time of each eye frame
├── scene_frames.csv            time of each scene frame
├── segments.csv                step, tag, distance, start, end (same clock)
├── rig.json, eye_camera.json, scene_camera.json, tags.json   copies of the calibration files used
├── session.json                subject, eye, protocol, start time
├── side_by_side.mp4            for watching (uv run export-session; gaze drawn on once processed)
└── processed/                  everything processing writes (§4)
```

Nothing in a session is changed by processing, so it can always be processed again with other settings. The videos are personal data, so `data/` is not in git. `uv run play-session <session>` plays a session back.

## 4. Processing

Processing has two stages. The slow image stage reads the videos once, and the fast gaze stage runs on its CSV files and never sees an image.

```mermaid
flowchart TB
    subgraph S1["Stage 1: image stage (slow, ~7 min, once) · et_real.image_stages"]
        direction LR
        EV["eye.mkv"] --> U1["undistort"] --> CROP["320×240 crop<br/>around the eye"] --> ES["pupil detector<br/>(EllSeg: pupil + iris)"] --> ELL[("ellipses.csv")]
        SV["scene.mkv"] --> U2["undistort"] --> AT["AprilTag<br/>detection"] --> TAGS[("tags.csv")]
    end
    subgraph S2["Stage 2: gaze stage (fast) · et_core.gaze"]
        direction LR
        CHK["drop bad pupils<br/>(checks)"] --> PY["eye model<br/>eyeball + optical axis"] --> RIG["into the<br/>rig frame"] --> K["kappa<br/>(calibration target)"] --> GP["gaze point at<br/>known depth / at 1 m"] --> ERR["error per frame,<br/>median per target"]
        TP["where each target is<br/>(tag corners + size)"] --> GP
    end
    ELL --> CHK
    TAGS --> TP
```

The gaze stage is split in two: `track_eye` runs the eye model once (slow), and `evaluate` does everything from kappa onwards in memory (fast). That split lets the explorer and the experiments re-run the error for many settings without writing anything (decision 123).

| Step | What it answers | Code |
|---|---|---|
| undistort | what would a perfect pinhole lens have seen? | `et_real.undistort` |
| crop around the eye | EllSeg takes 320×240. Halving the whole 640×480 image made the pupil too small to find (F16) | `et_real.eye_crop`; centred on the LEDs' glints instead: `et_real.glints` |
| pupil detector | where are the pupil and iris in this frame? EllSeg by default; Hough or a dark blob as non-ML baselines (E4) | `et_real.ellseg`, `et_real.simple_detectors` |
| pupil checks | is this "pupil" plausible? It is dropped if EllSeg is unsure (< 0.8), it is not darker than the ring around it, or it is more than half the iris's width | `et_core.pupil_checks`, `et_real.pupil_checks` |
| AprilTag detection | where are the tags in the scene image? | `et_real.tags` |
| tag position | how far away is each target, and where? (from its corners and printed size) | `et_core.tag_geometry` |
| eye model | where is the eyeball, and which way does it point? (§5) | `et_core.eye_model` (pye3d), `et_core.eye_fit` |
| rig frame | the same, in level rig coordinates | `et_core.rig_geometry` |
| kappa | the personal offset, fitted on the calibration target | `et_core.kappa` |
| gaze point and error | where the line of sight reaches the target's depth (or 1 m), and the angle to the target. One error per target: the median after the first 0.5 s | `et_core.error` |

**Two ways to run it:**
- `uv run process-all` is the usual one. It runs stage 1 on every full session that is missing it, and the `--also-*` flags add the extra image runs that E2–E4 need (crop off, undistortion off, glint crop, Hough, blob). The experiments do stage 2 themselves.
- `uv run process-session <session> [flags]` runs one session with one setting, both stages, and writes the results and a video. Use it to look at one run in detail.

```
processed/
├── images_undistort-on/            stage 1: ellipses.csv, tags.csv, info.json
├── images_undistort-on_crop-off/   …one folder per image setting (process-all --also-*)
├── tracks/                         the experiments' cached eye-model runs
└── <run name>/                     stage 2, one folder per setting (process-session):
    ├── results.csv      one row per target: errors, frames used, frames dropped and why
    ├── gaze.csv         one row per frame on a target
    ├── kappa.json, settings.json, eyeball.csv
    └── gaze.mp4         eye with the pupil ellipse and eyeball | scene with target and gaze points
```

## 5. The two pipelines: original and final

The eye model changed during the project. Both versions are kept, so every experiment can be run on either one (`experiment … --pipeline final|original`).

| | Original | Final (decision 399, default since #43) |
|---|---|---|
| eyeball | pye3d's own, fixed after the first warm-up | **ours**: one steady eyeball per session, fitted to EllSeg's whole pupil ellipses (`et_core.eye_fit`), with the pupil's size taken from the iris |
| gaze | pye3d, from each ellipse's shape | pye3d computes it on our eyeball, from the ellipse's shape |
| cornea | pye3d's correction | pye3d's gaze turn, evaluated at 49 mm |
| the pupil's tilt (an ellipse fits two tilts) | pye3d's own test | the candidate pointing towards the boards |
| run folder | `pye3d_lenscentre-on_undistort-on` | `…_pye3d-fit-session_iris-pupil_pye3d-on-ours-shape-cornea49-tilt-boards` |

Why: pye3d's eyeball did not match the pupils it saw (`PYE3D`, F37), and some sessions flipped (F47). The final pipeline fixes both (F48). Its limits are stated in the reports: the tilt uses knowledge of the task, the cornea correction is borrowed, and the head is held by a chin rest.

**Which commands use which pipeline:**
- `experiment` and `quick-check` default to the final pipeline.
- `process-session` and the explorer start from the original. For the final one, `process-session` needs `--pye3d-fit session --pupil-from-iris --pye3d-on-ours shape --pye3d-cornea 49mm --pye3d-tilt boards`.

## 6. Switches and knobs

**Switches** swap or remove one part of the pipeline (Project A). Each one changes the run folder's name, so runs never overwrite each other. Their measured effect on five people is experiment `E2` (and `E3`–`E5`), in `research/findings.md`.

| `process-session` flag | Part swapped |
|---|---|
| `--no-undistort` | lens undistortion, both cameras (re-runs the image stage) |
| `--no-eye-crop` | EllSeg sees the whole image, halved, instead of a crop (re-runs the image stage) |
| `--min-confidence X` | the confidence cut-off (default 0.8). Note: this does not change the folder name |
| `--no-check-darker`, `--no-check-size` | the two pupil checks |
| `--no-refraction` | eye model without the cornea correction (the Świrski model) |
| `--no-lens-centre`, `--no-square-pixels` | pye3d's camera corrections |
| `--no-fixed-eyeball` | pye3d as is: the eyeball keeps being re-fitted |
| `--fresh-per-board` | a new pye3d at each board's warm-up |
| `--pye3d-fit`, `--pupil-from-iris`, `--pye3d-on-ours`, `--pye3d-cornea`, `--pye3d-tilt` | the parts of the final pipeline (§5); `--fit-mix`, `--cornea`, `--pye3d-move` are variants tried on the way |
| `--redo-images`, `--no-video` | redo the image stage, skip `gaze.mp4` |

**Knobs** put an error in on purpose (Project B), on real or simulated sessions alike: `--knob NAME=VALUES`, repeatable.

| Knob | What it pretends |
|---|---|
| `eyeball=X,Y,Z` | the eyeball centre is off by X, Y, Z mm (level rig frame); `--knob-after-kappa` applies it after the kappa fit |
| `kappa=H,V` | the fitted kappa is off by H, V degrees |
| `scenecam=X,Y,Z` | the scene camera is not where the rig file says |
| `scenetilt=DEG`, `eyetilt=DEG` | a camera is tilted more than measured |
| `target=X,Y,Z`, `targetnoise=SD` | every target is shifted, or each target's depth is off at random |
| `ellipse=CENTRE,AXES,ANGLE` | noise on the pupil ellipse, before the eye model (random knobs use `--seed`) |

## 7. The simulator

```mermaid
flowchart LR
    subgraph real["real session"]
        V["videos"] --> IS["image stage<br/>(EllSeg, AprilTag)"] --> F1[("ellipses.csv<br/>tags.csv")]
    end
    subgraph sim["simulated session (et_sim)"]
        M["a virtual eye on the same rig,<br/>looking at the same targets"] --> F2[("ellipses.csv · tags.csv<br/>exact, no images<br/>+ truth.csv")]
    end
    F1 --> G["the same gaze stage<br/>(et_core.gaze)"]
    F2 --> G
```

`uv run simulate-session [--order full|solo_1m|solo_full] [--video]` writes the files the image stage would have written, but exact, plus `truth.csv` (the true eyeball, axes and target for every eye frame). It has no cornea, so it is processed with `--no-refraction`. By default the eye sits where S01's iris puts it, with S01's kappa (decision 428). `--video` also draws the two videos, for watching only. The default order, `solo_full`, matches the real 1-2-3 m recording; `solo_1m` is the 1 m board alone, and `full` still includes a 0.5 m board, which was dropped from the real recordings.

What this gives:
- **The null test** (below): a perfect simulated eye must come out at about 0°.
- **Errors one at a time**: the knobs (§6) on a simulated session show each error's effect alone (`E10`), and all of them together against the real people (`E11`).
- **Test people**: `uv run simulate-people` writes five error-free people (`SIM1`–`SIM5`, `SIM3` marked dark iris) for the experiment tests. They are never used as results.

### The null test

When the real tracker comes out wrong, the question is whether that is a bug in the code or real physics. The null test feeds the pipeline perfect data where the right answer is known, so any error left over comes from the code or from pye3d itself, not from the world. It has two levels.

**The eye model alone** (`packages/core/tests/test_null.py`; `uv run pytest -s packages/core/tests/test_null.py` prints the numbers). A synthetic eye 50 mm from a perfect pinhole camera (no image, no EllSeg, no distortion) looks around for a 150-frame warm-up and then at a 3×3 grid at ±15°. The exact pupil ellipses go into the pye3d wrapper, and the optical axis and eyeball centre it gives back are compared with the truth:

| Case | Lens centre in `K` | Refraction | Lens-centre correction | Result (F1–F2) |
|---|---|---|---|---|
| 1. perfect eye, perfect camera | the middle pixel | off | on (nothing to shift) | passes: worst 0.0002° / 0.0005 mm |
| 2. refraction on | the middle pixel | on | on | 4–12°, eyeball 9.3 mm too deep: pye3d corrects for a cornea the synthetic eye does not have |
| 3a. off-centre lens, corrected | 15 px right | off | on | passes, like case 1 |
| 3b. off-centre lens, not corrected | 15 px right | off | off | 1.0° / 1.2 mm |

Case 1 is pye3d's own bias on perfect data, the floor of the error budget. Case 2 is why the simulator is processed with `--no-refraction`. Case 3 is why the lens-centre correction exists: pye3d assumes the lens centre is the middle pixel, so a 15 px offset at a 600 px focal length turns every ray by atan(15/600) ≈ 1.4°.

**The whole chain** (`uv run null-test`, issue #8). A perfect simulated session goes through the rig, the scene camera and the targets. The test prints PASS or FAIL (limits 0.1° and 0.5 mm) and writes four step figures to `figures/<session>/` (the eye camera's ellipses, pye3d's eyeball against the truth, the gaze rays from the side and from above, and gaze against target in the scene image), plus `3d_view.html`. On 17 Nov it gave 0.00° at every target, with the eyeball centre within 7 × 10⁻⁶ mm (F14).

## 8. Experiments and analysis

`uv run experiment <name> [sessions…] [--pipeline final|original]`. One experiment answers one question, with one function and one plot. It runs on every full session in `data/sessions/` (or the ones given), skips sessions with a recording fault, and writes a new `figures/experiments/<name>/<date_time>_<pipeline>/` holding `results.csv`, `figure.png` and `about.md` (the question, the sessions, and what was left out and why). It never overwrites. It needs `process-all` first. Pooled numbers weigh each person the same, also without the dark-iris participant (`data/participants.json`).

| Name | Question |
|---|---|
| `E1` (`E1-both`) | How large is the error, per person, distance and grid position? |
| `E2` | How much does each part of the pipeline add? |
| `E3` | Whole image, the eye crop, or a crop centred on the glints? |
| `E4` | Does a simple non-ML pupil detector do as well as EllSeg? |
| `E5` | Does fixing the eyeball matter; is re-seating between boards the cause? |
| `E6` | Does fitting kappa on more targets lower the error? |
| `E7a`, `E7c` | A fitted polynomial against geometry, at the same and at the wrong distance (`et_core.mapping`) |
| `E7b` | Does giving the polynomial the target's distance help? |
| `E7d` | Does parallax behave as Mardanbegi & Hansen 2012 predict? |
| `E7a-pccr` … `E7d-pccr` | The same with PCCR, the glint → pupil vector, as the input |
| `E8` | Does assuming 1 m move the gaze as parallax predicts? |
| `E9` | Do the methods interact? |
| `E10` | How much error does each error cause, alone, at realistic sizes? (simulated) |
| `E11` | How close is a simulation with every measured error to the real eye? |
| `SIZES` | How big is each error, measured from repeat sessions? |
| `CAL` | Why is the calibration recording different? |
| `PYE3D` | Why does pye3d's eyeball not match the pupil it sees? |
| `REMAIN` | Why does ~3–3.5° remain on the final pipeline? |

`uv run experiment-summary` reads the newest original and final run of each experiment and writes the headline table to `research/results-summary.md`.

**Looking at sessions:**
- `uv run explorer [session]` opens a local page (http://127.0.0.1:8050). Pick a session and others to compare, move the knobs, and the 3D view, the eye camera's view, error against distance and the per-target errors update in about 0.5 s. Nothing is written until "Save snapshot" ([ADR 0007](adr/0007-interactive-explorer.md)).
- `uv run view-3d <session>` writes `figures/<session>/3d_view.html`: the eye, cameras, targets and gaze rays, rotatable.
- `uv run report-figures <session>` writes the older per-session figures to `figures/<session>/report/`.
- `gaze.mp4` (from `process-session`) and `side_by_side.mp4` (from `export-session`) show the pupil ellipse, the eyeball and the gaze points on the videos.

`figures/` is not in git: everything in it is made from the data.

## 9. The code

A monorepo of four Python packages under `packages/`, run with `uv run <command>` from the repo root.

```mermaid
flowchart BT
    CORE["<b>et_core</b> (packages/core)<br/>geometry and the gaze stage<br/>no cameras, no images"]
    REAL["<b>et_real</b> (packages/real)<br/>cameras, video, detectors, tags"]
    SIM["<b>et_sim</b> (packages/sim)<br/>the virtual rig"]
    ANA["<b>et_analysis</b> (packages/analysis)<br/>experiments, explorer, figures"]
    REAL --> CORE
    SIM --> CORE
    ANA --> CORE
    ANA --> SIM
```

Arrows point to what a package imports. `et_core` imports none of the others, which is why real and simulated sessions go through exactly the same gaze stage. Each module starts with a docstring saying what it does and which issue and decisions it comes from.

**et_core**

| File | In one line |
|---|---|
| `protocol.py` | the steps of a recording: which target, in which order, for how long |
| `session.py` | read a session folder: frame times, segments, calibration copies |
| `rig.py`, `lens.py` | `rig.json` and the lens files |
| `rig_geometry.py` | where each camera is and how it is turned (the frames in §2) |
| `tag_geometry.py` | a tag's 3D position from its four corners and printed size |
| `ellipse.py` | the one ellipse format, with converters to OpenCV's and pye3d's |
| `pupil_checks.py` | which pupils to drop, and why |
| `eye_model.py` | the wrapper round pye3d, with its corrections and the fixed eyeball |
| `eye_fit.py` | our eyeball, fitted to the whole pupil ellipses (the final pipeline) |
| `eye_move.py`, `pupil_miss.py` | pye3d's eyeball moved onto the pupils; how far pye3d's pupil lands from the detected one |
| `kappa.py` | fit kappa; turn an optical axis into a visual axis |
| `error.py` | the gaze point at a depth; the error angles; the median per target |
| `gaze.py` | **the gaze stage**: all of the above in order. `GazeSettings`, `final_settings`, `track_eye` (slow), `evaluate` (fast), the knobs |
| `mapping.py` | the fitted polynomial mappings, the alternative to geometry (E7) |
| `synthetic.py` | a perfect eye for the simulator and tests |
| `named_types.py` | names for arrays (`PointMM`, `Direction`, `CvEllipse`, `Seconds`, …), so each signature says what a value is |

**et_real**

| File | In one line |
|---|---|
| `record_session.py` | `record-session`, `edit-rig`, `play-session`: cameras, voice, keys, preview |
| `guide.py` | the step machine behind a recording (keys and clock in, "say" and "tick" out) |
| `session.py` | write and check the videos |
| `calibrate_lens.py`, `calibration.py` | `calibrate-lens` ([ADR 0004](adr/0004-lens-calibration.md)) |
| `undistort.py` | remove the lens's bending |
| `eye_crop.py`, `glints.py` | the crop that follows the eye; the LEDs' glints and the crop centred on them |
| `ellseg/` | the EllSeg network (weights downloaded once to `~/.cache/eye-tracker/ellseg/`) |
| `simple_detectors.py` | Hough and dark-blob pupil detectors |
| `pupil_checks.py` | measure darkness and size for the checks |
| `tags.py` | draw and detect AprilTags |
| `image_stages.py` | stage 1 of processing |
| `process.py`, `process_all.py` | `process-session`, `process-all` |
| `quick_check.py` | `quick-check` |
| `gaze_video.py`, `export_session.py`, `display.py` | the videos |

**et_sim:** `simulator.py` (`simulate-session`), `people.py` (`simulate-people`), `drawing.py` (the `--video` images).

**et_analysis:** `experiments.py` (the runner) and one module per experiment (`e1.py` … `e11.py`, `e7b.py`, `e7d.py`, `e7_pccr.py`, `pccr.py`, `cal.py`, `sizes.py`, `pye3d_check.py`, `remaining.py`); `summary.py` (`experiment-summary`); `explorer.py`, `view_3d.py`, `null_test.py`, `report_figures.py`.

**tools/:** `make_targets.py` (the printable targets in `tools/targets/`) and `camview.py` (a live camera viewer: fps, sharpness, EllSeg and tag overlays).

**Checks:**
- `uv run pytest` runs the tests (about 15 minutes, in each package's `tests/`). Most run on simulated or drawn data, where the right answer is known, and the few that need real eye images skip when `data/` is missing.
- `uvx pyright` checks the types (0 errors expected).

**Formats:** the session format is in [ADR 0005](adr/0005-session-format.md), the processing pipeline in [ADR 0006](adr/0006-processing-pipeline.md), and the fixed eyeball in [ADR 0008](adr/0008-fixed-eyeball.md). pye3d is built from source ([ADR 0001](adr/0001-build-pye3d-from-source.md)).

## 10. Glossary

| Term | Meaning |
|---|---|
| **AprilTag** | a printed black-and-white square code. The scene camera finds its ID and corners and, from its size, its distance. The targets are tag36h11 tags with a dot in the middle |
| **assume 1 m** | putting the gaze point at 1 m, the calibration distance, instead of at the target's real depth |
| **b** | the distance from the eye to the scene camera, across the line of sight. It sets the size of the parallax error |
| **board** | a 3×3 grid of targets at one distance (1, 2 or 3 m) |
| **calibration target** | the centre of the 1 m board (tag 13), looked at first. Kappa is fitted on it |
| **crop** | the 320×240 piece of the eye image that EllSeg sees |
| **distortion** | how a lens bows straight lines. **Undistortion** removes it |
| **EllSeg** | a neural network that finds the pupil and iris in an eye image and fits ellipses to them |
| **error** | the angle, seen from the scene camera, between the gaze point and the target; combined, signed horizontal and signed vertical |
| **error budget** | how much of the total error each cause adds (Project A's goal) |
| **final / original pipeline** | the eye model after and before decision 399 (§5) |
| **fixed eyeball** | pye3d's eyeball stops moving after the first warm-up (the original pipeline's default) |
| **frame** (image) | one picture from a camera |
| **frame** (coordinates) | a set of x, y, z axes: eye camera, rig or scene camera |
| **gaze point** | where the line of sight reaches a chosen depth |
| **glints** | the reflections of the eye camera's four IR LEDs on the cornea |
| **K** | a camera's lens numbers: focal length in pixels (fx, fy) and the lens centre (cx, cy) |
| **kappa (κ)** | the personal angle between the optical axis and the visual axis, a few degrees |
| **knob** | an error put in on purpose (§6) |
| **known depth** | the target's real distance, measured from its tag |
| **null test** | a perfect simulated session must come out at about 0° |
| **optical axis** | the eyeball's own axis, through the pupil centre |
| **parallax** | the error from the wrong depth: the gaze point is on the right line, but the scene camera sees it from the side |
| **PCCR** | pupil centre – corneal reflection: the vector from the glints to the pupil, used as a polynomial's input |
| **pooled** | the median over people, each person weighing the same |
| **pye3d** | the open-source 3D eye model (Pupil Labs) that turns pupil ellipses into an eyeball and a direction |
| **refraction** | the cornea bends light, so the pupil looks bigger and shifted. With it off, pye3d is the **Świrski model** |
| **segment** | one recorded step: which target, from when to when |
| **session / run** | one recording, in one folder under `data/sessions/` |
| **settle** | the first 0.5 s of each target is skipped, because the eye is still moving |
| **switch** | a part of the pipeline swapped or removed (§6) |
| **visual axis / line of sight** | where the person actually looks |
| **warm-up** | 10 s of looking at the board's corners, so the eye model can find the eyeball |
