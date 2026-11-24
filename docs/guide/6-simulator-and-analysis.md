# 6. Simulator and analysis

## The simulator: the same rig, a perfect eye

```mermaid
flowchart LR
    subgraph real["real session"]
        V["videos"] --> IS["image stages<br/>(EllSeg, AprilTag)"] --> F1[("ellipses.csv<br/>tags.csv")]
    end
    subgraph sim["simulated session (et_sim)"]
        M["a virtual eye on the same rig,<br/>looking at the same targets"] --> F2[("ellipses.csv · tags.csv<br/>exact, no images<br/>+ truth.csv")]
    end
    F1 --> G["the same gaze stage<br/>(et_core.gaze)"]
    F2 --> G
```

The simulator writes the files the image stages would have written, but exact. So:
- **if the pipeline is right, a simulated session comes out at ~0°** (the null test, `uv run null-test`);
- **an error can be put in on purpose** and its effect seen on its own.

Note: the simulator's "full" order still includes the 0.5 m board (dropped from the real recordings).

## Knobs: errors put in on purpose

Knobs act after pye3d, on real or simulated sessions alike, so the same "what if" can be asked of both.

| Knob | What it pretends | `process-session --knob` |
|---|---|---|
| eyeball offset | pye3d's eyeball centre is off by X, Y, Z mm | `eyeball=X,Y,Z` |
| kappa error | the fitted kappa is off by H, V degrees | `kappa=H,V` |
| scene camera offset | the rig measurement is off by X, Y, Z mm | `scenecam=X,Y,Z` |
| scene camera tilt | the scene camera is tilted by more than measured | `scenetilt=DEG` |

## The analysis tools

```mermaid
flowchart LR
    T["a processed session<br/>(real or simulated)"] --> EX["<b>explorer</b><br/>sliders for the knobs,<br/>graphs update live"]
    T --> RF["<b>report-figures</b><br/>saved figures and CSVs<br/>for the report"]
    T --> V3["<b>view-3d</b><br/>rotate the eye, cameras,<br/>targets and rays"]
    EX -- "Save snapshot" --> FIG[("figures/&lt;session&gt;/")]
    RF --> FIG
    V3 --> FIG
```

- **`uv run explorer`** opens a page in the browser: pick a session (and others to compare), move a knob, see the 3D view, the eye camera's view, error vs distance and per-target errors change. Nothing in the session is written.
- **`uv run report-figures <session>`** writes `figures/<session>/report/`: error vs distance with each switch flipped, per target, by grid position (centre / edges / corners), and the parallax check.
- **`uv run view-3d <session>`** a 3D page of one session.

`figures/` is not in git; the figures are made from the data.
