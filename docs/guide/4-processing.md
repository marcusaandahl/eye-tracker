# 4. Processing

`uv run process-session data/sessions/<session>` — about 2–3 minutes for a full run.

## Two stages: slow images, then fast geometry

```mermaid
flowchart TB
    subgraph S1["Stage 1: image stages (slow, once) · et_real.image_stages"]
        direction LR
        EV["eye.mkv"] --> U1["undistort<br/>(remove lens bending)"] --> CROP["320×240 crop<br/>around the eye"] --> ES["EllSeg<br/>pupil + iris ellipses"] --> ELL[("ellipses.csv")]
        SV["scene.mkv"] --> U2["undistort"] --> AT["AprilTag<br/>detection"] --> TAGS[("tags.csv")]
    end
    subgraph S2["Stage 2: gaze stage (fast) · et_core.gaze"]
        direction LR
        CHK["drop bad pupils<br/>(checks)"] --> PY["pye3d eye model<br/>eyeball + optical axis"] --> RIG["into the<br/>rig frame"] --> K["kappa<br/>(from the calibration target)"] --> GP["gaze point at<br/>known depth / at 1 m"] --> ERR["error per frame,<br/>median per target"]
        TP["where each target is<br/>(tag corners + size)"] --> GP
    end
    ELL --> CHK
    TAGS --> TP
    ERR --> RES[("results.csv · gaze.csv · kappa.json<br/>gaze.mp4")]
```

## Each step, in one line

| Step | Question it answers | Code |
|---|---|---|
| undistort | what would a perfect pinhole lens have seen? | `et_real.undistort` |
| crop around the eye | EllSeg takes 320×240; halving the whole 640×480 image made the pupil too small to find | `et_real.eye_crop` |
| EllSeg | where is the pupil (and iris) in this frame? | `et_real.ellseg` |
| checks | is this "pupil" plausible? dropped if: EllSeg unsure (< 0.8), not darker than around it, or more than half the iris's width | `et_core.pupil_checks`, `et_real.pupil_checks` |
| AprilTag detection | where are the tags in the scene image? | `et_real.tags` |
| tag position | how far away and where is each target? (from its corners and printed size) | `et_core.tag_geometry` |
| pye3d | where is the eyeball and which way does it point? fixed after the first warm-up (chin rest) | `et_core.eye_model` |
| rig frame | the same, in level rig coordinates | `et_core.rig_geometry` |
| kappa | the personal offset, fitted on the calibration target | `et_core.kappa` |
| gaze point | where the line of sight reaches the target's depth, or 1 m | `et_core.error` |
| error | angle at the scene camera between gaze point and target; per target, the median after 0.5 s | `et_core.error` |

## Switches

Each switch changes one thing, and its name goes into the output folder's name, so runs never overwrite each other. What each one did to a real run, and what that means for Project A: [page 9](9-switches.md).

| Switch | Default | Off with | Folder name when off |
|---|---|---|---|
| refraction (pye3d's cornea correction; off = the Świrski model) | on | `--no-refraction` | `swirski_...` |
| lens centre correction | on | `--no-lens-centre` | `..._lenscentre-off` |
| square pixel correction | on | `--no-square-pixels` | `..._squarepx-off` |
| undistortion | on | `--no-undistort` | `..._undistort-off` |
| crop around the eye | on | `--no-eye-crop` | `..._crop-off` |
| pupil checks (darker, size) | on | `--no-check-darker`, `--no-check-size` | `..._darker-off`, `..._size-off` |
| fixed eyeball | on | `--no-fixed-eyeball` | `..._fixed-off` |
| knobs (errors put in on purpose, page 6) | none | `--knob ...` | `..._knob-...` |

```
processed/
├── images_undistort-on/                 stage 1: ellipses.csv, tags.csv, info.json
└── pye3d_lenscentre-on_undistort-on/    stage 2 (default settings):
    ├── results.csv      one row per target: errors, frames used, frames dropped and why
    ├── gaze.csv         one row per frame on a target
    ├── kappa.json, settings.json, eyeball.csv
    └── gaze.mp4         eye with the pupil ellipse | scene with target and gaze points
```
