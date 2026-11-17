# The null test, explained

**Why:** when the real tracker comes out wrong, we need to know whether that is a bug in our code or real physics. The null test feeds pye3d perfect data where the right answer is known. Any error left over comes from our code or from pye3d itself, not from the world.

Code: [`packages/core/tests/test_null.py`](../packages/core/tests/test_null.py). Run it with `uv run pytest -s packages/core/tests/test_null.py` to print the numbers. Results: [findings F1–F2](../research/findings.md).

## The set-up
Everything is maths: there is no real camera, no image and no EllSeg.

```
                         eye looks "north" (straight ahead) ──►
          ┌─────────┐
          │ eyeball │   eyeball centre 50 mm from the camera lens
          │    ●────┼──o  pupil: a disc of 2 mm radius, 10.39 mm from the
          └─────────┘     eyeball centre, facing where the eye looks
              ▲
              │ 50 mm, camera aimed at the eye
              │ "north" is 40° away from looking into the camera (like rig v1)
          [camera]  640×480 px, focal length 600 px, no distortion
```

Only the camera's view of the eye is modelled: the 50 mm distance and the 40° angle. There is no "up" in the room, no scene camera and no targets on a wall.

## What happens on each frame
1. Choose a gaze direction, e.g. "15° left, 15° up" from north.
2. Turn the eyeball so the pupil disc faces that way.
3. Take 360 points round the pupil's rim and work out exactly which pixel each lands on (a perfect pinhole camera, using `K`).
4. Fit an ellipse to those pixels: this is a "perfect pupil detection".
5. Give the ellipse to our pye3d wrapper (`EyeModel`).
6. Read back pye3d's eyeball centre and gaze direction, and compare them with the truth from step 1.

## The sequence
- **Warm-up:** 150 frames (5 s at 30 fps) of random gaze within ±20° of north. pye3d needs the eye to look around before it can work out where the eyeball centre is.
- **Measurement:** a 3×3 grid at ±15° around north. Each target is held for 15 frames (0.5 s), and the error is read on the last frame of each target.

## What is measured
- **Gaze error (°):** the one total angle between the true and the estimated **optical** axis (the eyeball's own axis, not where the person "sees"; there is no kappa yet). It is not split into a yaw and a pitch part: yaw and pitch only name which target the eye was on.
- **Eyeball-centre error (mm):** the distance between where pye3d thinks the eyeball centre is and where it really is. **No depth is involved**: "assume 1 m" and "known depth" only exist once the scene camera is added (issue #4).

## The three tests
`K` has two parts that matter here:
- **focal length** (600 px), which pye3d always uses;
- **lens centre** (cx, cy), the pixel the middle of the lens points at. pye3d ignores it and assumes the middle pixel (320, 240). Our wrapper corrects for that by shifting each ellipse.

### Perfect camera vs a 15 px lens-centre offset
Seen from above. In a **perfect camera** the lens sits exactly over the middle of the sensor, so a point straight ahead of the lens lands on the middle pixel, as pye3d assumes:

```
                    ★  point straight ahead of the lens
                    │
                    │  lens axis
                  ══╪══  lens
                    │
     sensor  ├──────┼──────┤
             0     320    640   ← lands on 320, the middle pixel ✓
```

With a **15 px offset** the sensor sits very slightly off-centre under the lens (common on cheap cameras). The same point lands 15 px right of the middle:

```
                    ★  same point, still straight ahead of the lens
                    │
                    │  lens axis
                  ══╪══  lens
                    │
     sensor  ├────┼─┼────────┤
             0   320 335    640  ← lands on 335, not the middle
                  ▲
                  pye3d thinks "straight ahead" is here
```

pye3d still believes straight ahead lands on 320, so it reads the point as turned atan(15/600) ≈ **1.4°** to the side. The point hasn't moved; pye3d misreads where the camera points. In the image:

```
 ┌───────────────────────────────┐ 640 × 480
 │                               │
 │              + ×              │   + = middle pixel (320, 240): what pye3d assumes
 │                               │   × = real lens centre (335, 240): from K
 │                               │
 └───────────────────────────────┘
```

Every pupil ellipse is then judged against the wrong centre (test 3b). With the correction on (test 3a), the wrapper reads cx = 335 from `K` and moves every ellipse 15 px left before pye3d sees it, so the straight-ahead point lands on 320 again.

| Test | Lens centre in `K` | Refraction | Lens-centre correction | Result |
|---|---|---|---|---|
| **1. Perfect eye, perfect camera** | (320, 240), exactly the middle | off | on, but nothing to shift | **passes**: worst 0.0002° / 0.0005 mm |
| **2. Refraction on** | (320, 240) | **on** | on | **4–12°**, eyeball 9.3 mm too deep; pinned, not pass/fail |
| **3a. Off-centre lens, corrected** | (335, 240), 15 px right | off | **on** | **passes**, like test 1 |
| **3b. Off-centre lens, not corrected** | (335, 240), 15 px right | off | **off** | **1.0° / 1.2 mm** |

- **Test 1** is the baseline: the camera happens to be exactly what pye3d assumes, so the error is pye3d's own bias on perfect data.
- **Test 2** fails because the synthetic eye has no cornea yet, so pye3d "corrects" for a bending of light that never happened. A true refraction-on null test needs simulator v2 (DECISIONS 69).
- **Test 3** asks what happens when pye3d's middle-pixel assumption is wrong. With our correction (3a), the error disappears. Without it (3b), the 15 px costs about 1°. Why that size: 15 px at a 600 px focal length turns every ray by atan(15/600) ≈ 1.4°, and at 50 mm that is a sideways shift of about 1.25 mm. The measured 1.2 mm matches; the gaze error is 1.0° rather than 1.4°, apparently because pye3d absorbs part of it by moving the eyeball (not checked in detail). The 15 px was picked for the test; issue #2 measures the real lens centres.

## What the null test leaves out, on purpose
Real images, EllSeg, noise, lens distortion (all zero here; tested in #4), the cornea, kappa, and the scene camera. They are added back one at a time in later tests. Next: a null test with a known kappa that must recover the **visual** axis (noted on issue #4).

## The visual null test (issue #8)
The test above checks the eye camera alone. The **visual** null test runs the whole chain on a perfect simulated session (the simulator, #9): eye camera, rig, scene camera, targets at 0.5–3 m. It saves one figure per step, so a failure can be seen, not just read.

```sh
uv run null-test                 # all 36 targets; --order solo_1m for the 1 m board only
```

It uses the rig and lens files in `calibration/`, prints PASS/FAIL (limits 0.1°, 0.5 mm), and writes `figures/<session>/`:
1. `1_eye_camera.png`: the exact pupil ellipse for each target, per board, over a sketch of the eyeball.
2. `2_eyeball_fit.png`: pye3d's eyeball centre against the truth on every frame, with the warm-up marked.
3. `3_gaze_rays.png`: eye, both cameras, the targets and the gaze rays, from the side and from above (level rig frame).
4. `4_gaze_vs_target.png`: each target and its gaze points in the scene camera's image: known depth on the target, "assume 1 m" off it by the parallax.

It also writes `3d_view.html`, the interactive 3D view (#11): rotate and zoom in the browser, and save a PNG with the camera icon.

Result on 17 Nov: 0.00° at every target and an eyeball centre within 7 × 10⁻⁶ mm once the model is ready ([findings F14](../research/findings.md)).

