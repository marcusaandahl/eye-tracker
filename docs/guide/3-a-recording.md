# 3. A recording

`uv run record-session --subject S01 --eye right` (add `--only-1m` for the 1 m board only). The voice says each step; **Space** = "I'm looking at it, record", **Enter** = repeat.

## The steps of a full run (about 5 minutes)

```mermaid
flowchart LR
    W1["warm-up<br/>10 s<br/>look at the<br/>1 m corners"] --> C["calibration<br/>target<br/>3 s<br/>(1 m centre)"] --> G1["1 m board<br/>9 targets<br/>× 3 s"]
    G1 --> X2["get up,<br/>set up the<br/>2 m board"] --> W2["warm-up<br/>10 s"] --> G2["2 m board<br/>9 targets<br/>× 3 s"]
    G2 --> X3["get up,<br/>set up the<br/>3 m board"] --> W3["warm-up<br/>10 s"] --> G3["3 m board<br/>9 targets<br/>× 3 s"]
    style C fill:#ffe9a8
    style X2 fill:#eeeeee
    style X3 fill:#eeeeee
```

- **Warm-up:** lets pye3d work out where the eyeball is (it needs the eye to move around).
- **Calibration target:** measures kappa. Everything after it is a test.
- **Board change:** nothing is recorded; Space only works once a tag of the new board is seen.
- **Space on a target** only starts if the scene camera sees that target's tag; then 3 s are recorded and a tick sounds.

## What is on screen and what the code does

```mermaid
sequenceDiagram
    participant You
    participant Script as record-session
    participant Cams as two camera threads
    participant Disk
    Script->>You: speaks the step ("look at the top left target...")
    Cams->>Disk: every frame + its time (both cameras, one clock)
    You->>Script: Space
    Script->>Script: is the target's tag in view?
    Script->>Disk: segment: this target, from t to t + 3 s
    Script->>You: tick, next step
```

Recording and labelling are separate: the cameras film continuously, and `segments.csv` says which target was looked at when.

## The session folder

```
data/sessions/2026-11-20_140529_S01_full/      date_time_subject_run
├── eye.mkv, scene.mkv          the two videos (lossless)
├── eye_frames.csv              time of each eye frame
├── scene_frames.csv            time of each scene frame
├── segments.csv                step, tag, distance, start, end (same clock)
├── rig.json                    copies of the calibration files used
├── eye_camera.json, scene_camera.json, tags.json
├── session.json                subject, eye, protocol, start time
├── side_by_side.mp4            for watching (gaze drawn on once processed)
└── processed/                  everything processing writes (page 4)
```

Nothing in a session is ever processed in place, so it can always be processed again with other settings. Eye videos are personal data: `data/` is not in git.
