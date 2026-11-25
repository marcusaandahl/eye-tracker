# 7. Results so far

Details and every number: [research/findings.md](../../research/findings.md) (F-numbers below).

## How the error came down

```mermaid
flowchart TB
    P1["<b>13–20 Nov:</b> 1 m board, median 12.5°, worst 32°"] -->|"EllSeg fitted the wrong dark blob<br/>(F12); the whole image was halved<br/>so the pupil was ~6 px"| F1["<b>fix:</b> EllSeg on a 320×240 crop<br/>that follows the eye (F16)"]
    F1 --> P2["1 m board: median <b>2.5°</b>, worst 5°"]
    P2 -->|"first 1-2-3 m run: 2 m board at 66°;<br/>pye3d's short-term eyeball drifted ~10 mm<br/>after sitting back down (F17)"| F2["<b>fix:</b> eyeball fixed after the first warm-up,<br/>gaze from each ellipse's shape (F17)"]
    F2 --> P3["1-2-3 m runs: median <b>3–5°</b> at every distance,<br/>worst under 7° (1 m cost: about +1°)"]
```

## The full runs (20 Nov, current defaults)

Median error per board (worst target in brackets), known depth:

| Run | 1 m | 2 m | 3 m | Note |
|---|---|---|---|---|
| 12:38 | 4.3° (6.5°) | 5.1° (6.8°) | 4.3° (6.6°) | |
| 13:35 | 9.2° (88°) | 65° (92°) | 63° (84°) | pye3d put the eyeball 17 mm from the camera: not usable yet |
| 13:55 | 5.1° (29°) | 4.4° (7.2°) | 4.7° (7.1°) | tag 17 not found (at the image edge) |
| 14:05 | 4.0° (13.5°) | 3.2° (5.5°) | 2.8° (5.5°) | tag 17 not found |

## Parallax shows, but as a shift (F18)

```mermaid
flowchart LR
    K["known depth:<br/>gaze ~2–3.6° <b>above</b> the target<br/>at every distance"] --> PA["assume 1 m:<br/>parallax moves it <b>down</b><br/>~4° at 2 m, ~5.5° at 3 m<br/>(as predicted)"] --> R["result: the offset is cancelled,<br/>then overshot; the error's <b>size</b><br/>hardly changes"]
```

So the report must show errors with their direction (above / below), not only their size.

## Open questions

- **The constant upward offset** of 2–3.6° at every distance: kappa is fitted at 1 m, so why is the 1 m board still off? Looks like a direction error, not an eyeball-position error.
- **pye3d's eyeball depth** varies a lot between runs (17–58 mm from the camera) although the chin rest barely moves; one run (13:35) fails because of it.
- **The remaining 3–5°** at every distance: not broken down yet; that is the error budget's job.
- The final recordings (Wed 25 Nov) add more runs, so the spread between runs can be measured.
