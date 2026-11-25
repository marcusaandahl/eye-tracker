# 9. The switches: Project A's swappable parts

`uv run process-session <session> [flags]`. Each flag swaps or removes one part of the pipeline. With no flags you get the default, which is the best setting found so far. Each setting is saved in its own folder under `processed/`, so runs never overwrite each other and can be compared.

## Where each switch acts

```mermaid
flowchart LR
    V["eye.mkv"] --> U["undistort<br/><code>--no-undistort</code>"] --> C["crop around the eye<br/><code>--no-eye-crop</code>"] --> E["EllSeg"] --> K["pupil checks<br/><code>--min-confidence</code><br/><code>--no-check-darker</code><br/><code>--no-check-size</code>"] --> P["pye3d<br/><code>--no-refraction</code><br/><code>--no-lens-centre</code><br/><code>--no-square-pixels</code><br/><code>--no-fixed-eyeball</code>"] --> G["gaze point<br/>known depth / assume 1 m<br/>(both always computed)"]
    S["scene.mkv"] --> U2["undistort<br/><code>--no-undistort</code>"] --> T["tags"] --> G
```

The first two (undistortion and crop) change the images, so they re-run EllSeg: about 7 minutes for a full run. All the others act after EllSeg and take seconds.

## The switches, with what each did to the 14:05 run

Median error at known depth on each board's 8 non-calibration targets, 1 / 2 / 3 m. The default is **4.0 / 3.2 / 2.8°** (worst target 13.5°).

| Flag | Part swapped | What changes | Run folder suffix | 14:05 run, 1 / 2 / 3 m |
|---|---|---|---|---|
| `--no-undistort` | lens undistortion (both cameras) | images go in with the lens's bending left in | `_undistort-off` | 3.8 / 2.9 / 3.1°, worst 16.3°; kappa moves ~1.4° to make up for it |
| `--no-eye-crop` | EllSeg's input | EllSeg sees the whole eye image halved, not a 320×240 crop at full resolution | `_crop-off` | **11.6 / 18.7 / 18.1°**, worst 43°; 879 target frames dropped (1 with the crop) |
| `--min-confidence X` | pupil check 1 | drop pupils with EllSeg confidence below X (default 0.8) | none: **writes over the default run's folder** | 0.95: 3.9 / 3.2 / 2.8° (EllSeg is sure on this run) |
| `--no-check-darker` | pupil check 2 | keep pupils that aren't darker than the ring around them | `_darker-off` | 4.0 / 3.3 / 2.8° |
| `--no-check-size` | pupil check 3 | keep pupils more than half as wide as the iris | `_size-off` | 4.1 / 3.3 / 2.9° |
| `--no-refraction` | eye model: pye3d → Świrski | no cornea correction | `swirski_…` instead of `pye3d_…` | 3.7 / 2.8 / 2.5°, but kappa jumps from +0.5° to +6.7° vertical |
| `--no-lens-centre` | pye3d's camera | lens centre assumed at the middle pixel (it is ~55 px off) | `_lenscentre-off` | 4.0 / 3.3 / 2.8° (kappa absorbs it) |
| `--no-square-pixels` | pye3d's camera | fx and fy (0.26 % apart) treated as equal | `_squarepx-off` | 4.1 / 3.3 / 2.9° |
| `--no-fixed-eyeball` | eye model: how gaze is found | pye3d as is: eyeball keeps being re-fitted, gaze from where the pupil sits on it | `_fixed-off` | 3.5 / 6.0 / 4.9°, worst target 24° |
| *(always both)* | gaze point depth | known depth (from the tag) and assume 1 m, side by side in every result | — | assume 1 m: 4.0 / 3.0 / 4.0°; parallax moves the gaze 3.9° / 5.3° down (page 7) |

Other flags that don't swap a part:
- `--redo-images`: run EllSeg and the tag detection again even if their files exist.
- `--no-video`: skip `gaze.mp4`.
- `--knob NAME=VALUES` and `--knob-after-kappa`: *put in* an error on purpose (page 6), instead of swapping a part.

## What this says so far (one run)

- **Big effect:** the crop (here 4× worse without it; F16: 12.5° → 2.5° on the 1 m runs) and the fixed eyeball (F17: no flipped gaze at 2–3 m). Both fix ways the pipeline *failed*, rather than small biases.
- **Small effect (≤ 0.1°):** the lens-centre and square-pixel corrections and the pupil checks. Undistortion is small too (±0.3°), though its worst target gets worse. On this run they barely matter, because the kappa fit at 1 m absorbs most of a constant bias, and EllSeg rarely gives bad pupils once it has the crop.
- **Refraction** lowers the error a little but moves kappa by 6°: without the cornea model, kappa has to make up the difference. A good example of one part hiding another's error.
- For the report, the table should be run on all the good sessions (12:38, 13:55, 14:05, and Wednesday's), so the spread between runs shows which differences are real.

## Running one

```sh
uv run process-session data/sessions/2026-11-20_140529_S01_full --no-refraction
uv run report-figures data/sessions/2026-11-20_140529_S01_full   # default + refraction, lens centre and fixed eyeball flipped
```

In the explorer, a session opens with the default settings; the switches are not in the page.
