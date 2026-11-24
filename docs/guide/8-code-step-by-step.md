# 8. The code, step by step

Pages 4 and 5 say *what* each step does. This page shows the **actual code** of each step, in pipeline order, and what it hands to the next one.

To make it concrete, it follows **one eye frame and one scene frame** through the whole pipeline. They come from the 14:05 run on 20 Nov (`2026-11-20_140529_S01_full`), step 2: the top-left target of the 1 m board (tag 9). Every number in a `# →` comment is the real value for that frame.

Snippets are trimmed and lightly simplified: `...` marks lines left out; the links go to the full code. Each heading links to the file and line.

## The whole chain on one picture

```mermaid
flowchart TB
    subgraph R["1 · record-session (et_real)"]
        CT["CameraThread.run<br/>read frame, stamp time"] --> AF["SessionWriter.add_frame<br/>→ eye.mkv + eye_frames.csv"]
        GT["Guide.tick<br/>→ Segment"] --> SS["save_segments<br/>→ segments.csv"]
    end
    subgraph I["2 · run_image_stages (et_real)"]
        UN["Undistorter.image"] --> CE["CroppedEllSeg.__call__"] --> ES["EllSeg.__call__<br/>→ pupil + iris CvEllipse"] --> PM["pupil_measures<br/>→ contrast, size_ratio"] --> EC[("ellipses.csv")]
        UN2["Undistorter.image"] --> DT["detect_tags<br/>→ 4 corners per tag"] --> TC[("tags.csv")]
    end
    subgraph T["3 · track_eye (et_core.gaze), slow, once"]
        TP["tag_position (solvePnP)<br/>median per step → targets"]
        FC["failed_check<br/>→ DropReason or None"] --> EU["EyeModel.update (pye3d)<br/>→ EyeSample"] --> TF["TrackedFrame"]
    end
    subgraph E["4 · evaluate (et_core.gaze), fast, per set of knobs"]
        RG["RigGeometry.eye_to_rig<br/>→ RigSample"] --> KF["Kappa.fit (calibration step)"] --> KA["Kappa.apply<br/>→ line of sight"] --> GP["gaze_point_at_depth<br/>error_at_scene_camera<br/>→ GazeRow"] --> PW["per_window_median<br/>→ ResultRow"]
    end
    AF --> UN
    AF --> UN2
    SS --> TP
    EC --> FC
    TC --> TP
    TF --> RG
    TP --> GP
    PW --> OUT[("results.csv · gaze.csv · eyeball.csv · kappa.json")]
```

The files between the stages are the only things that connect them. Stage 2 never sees the session's video again after writing its CSVs, and stages 3 and 4 never see an image. That is also why the simulator can replace stages 1 and 2: it writes `ellipses.csv` and `tags.csv` itself (see the end of this page).

---

## 1 · Recording: frames, times and steps

`uv run record-session` → [`record()`](../../packages/real/src/et_real/record_session.py#L222)

### Each camera has its own thread · [`CameraThread.run`](../../packages/real/src/et_real/record_session.py#L79)

```python
def run(self) -> None:
    while not self.stop.is_set():
        ok, frame = self.cap.read()         # blocks until the camera delivers a frame
        t = time.monotonic()                # stamp it on arrival: one clock for both cameras
        ...
        self.writer.add_frame(self.name_, frame, t)
```

### Frame → video + one line of times · [`SessionWriter.add_frame`](../../packages/real/src/et_real/session.py#L30)

```python
def add_frame(self, camera: Camera, frame: Image, t: Seconds) -> None:
    ...
    self._video[camera].write(frame)        # lossless FFV1 into eye.mkv / scene.mkv
    self.add_time(camera, t)                # "frame,t" into eye_frames.csv / scene_frames.csv
```

So **frame N of `eye.mkv` happened at line N of `eye_frames.csv`**. This is how everything later knows *when* a frame was taken.

### The step machine records when each target was looked at · [`Guide.tick`](../../packages/real/src/et_real/guide.py#L65)

The main loop calls `guide.on_space(now, ...)` when you press Space (starts the hold) and `guide.tick(now)` every loop. Once the hold has lasted the step's duration:

```python
self.segments.append(Segment(
    step=self.index, tag_id=t.tag_id if t else None, ...,   # None = warm-up
    is_calibration=step.is_calibration,
    start=start, end=start + step.duration_s,             # same clock as the frames
))
```

At the end `writer.save_segments(guide.segments)` writes them all to `segments.csv`. Our example step:

```
step,tag_id,grid_pos,distance_m,is_calibration,start,end
2,9,0,1.0,False,459051.252,459054.252        # 3 s on tag 9
```

**Handed on:** `eye.mkv`, `scene.mkv`, `eye_frames.csv`, `scene_frames.csv`, `segments.csv`, plus copies of `rig.json`, the two lens files and `tags.json`. [`load_session`](../../packages/core/src/et_core/session.py#L130) reads all of these except the videos into one `Session` object.

---

## 2 · Image stages: pictures → numbers

`uv run process-session <folder>` → [`process.main`](../../packages/real/src/et_real/process.py#L19) → [`run_image_stages`](../../packages/real/src/et_real/image_stages.py#L37) (skipped if `ellipses.csv` already exists).

### The eye loop · [`image_stages.py:54`](../../packages/real/src/et_real/image_stages.py#L54)

```python
for i, (frame, t) in enumerate(zip(frames(s, "eye"), s.timestamps["eye"])):   # video frame + its time
    img = eye_u.image(frame) if eye_u else frame              # a) undistort
    r = detector(img)                                         # b) CroppedEllSeg → EllSegResult
    ...
    e = Ellipse.from_opencv(r.pupil)                          # c) OpenCV's format → ours
    contrast, size_ratio = pupil_measures(gray, r.pupil, r.iris)   # d) numbers for the checks
    w.writerow([i, repr(float(t)), True, *e.center, e.major, e.minor, e.angle, r.pupil_confidence,
                *iris, contrast, size_ratio])
```

**a) Undistort** · [`Undistorter`](../../packages/real/src/et_real/undistort.py#L17). The lookup table is built once from the lens file; then each frame is one `remap`:

```python
self._maps = cv2.initUndistortRectifyMap(self.K, self.dist, None, self.K, (w, h), cv2.CV_32FC1)
...
return cv2.remap(frame, *self._maps, cv2.INTER_LINEAR)   # same size, same K: only the bending is gone
```

**b) Crop, then EllSeg** · [`CroppedEllSeg.__call__`](../../packages/real/src/et_real/eye_crop.py#L70)

```python
if self.centre is None:                          # first frame, or the last one failed
    whole = self.detector(img)                   # EllSeg on the whole image, only to find the eye
    self.centre = (whole.iris or whole.pupil)[0]
crop, x0, y0 = _crop(img, self.centre)           # 320×240 around last frame's iris
r = self.detector(crop)                          # EllSeg at full resolution
ok = r.pupil is not None and failed_check(...) is None
self.centre = (iris centre + (x0, y0)) if ok else None   # follow the eye, or start over next frame
return replace(r, pupil=_shift(r.pupil, x0, y0), ...)    # crop pixels → whole-image pixels
```

Inside, [`EllSeg.__call__`](../../packages/real/src/et_real/ellseg/detector.py#L126) is a neural network that labels every pixel, then an ellipse is fitted to the biggest blob of each label:

```python
canvas, to_canvas = _letterbox(gray)                     # into 320×240 (a crop already is)
logits, _ = self.model(torch.from_numpy(x)[None, None])  # DenseElNet
seg = probs.argmax(0)                                    # per pixel: 0 background, 1 iris, 2 pupil
conf = probs[PUPIL][seg == PUPIL].mean()                 # how sure, on average, over the pupil pixels
pupil = _fit_largest(seg == PUPIL)                       # cv2.fitEllipse on the largest pupil blob
iris  = _fit_largest(seg != BACKGROUND)                  # iris label covers the pupil too
```

**c) One ellipse format** · [`Ellipse`](../../packages/core/src/et_core/ellipse.py#L31). OpenCV gives `((cx, cy), (w, h), angle of w)` with w and h in either order; the project always uses centre, full major, full minor, angle of the major axis.

**d) Measures for the checks** · [`pupil_measures`](../../packages/real/src/et_real/pupil_checks.py#L12): how much darker the ellipse is than a ring around it, and pupil width / iris width. Only measured here; the decision to drop is made later (step 3), so it can be switched without re-running EllSeg.

Our eye frame (number 1596, 1.5 s into step 2) as a row of `ellipses.csv`:

```
frame  t           found  cx      cy      major  minor  angle  confidence  iris_major  contrast  size_ratio
1596   459052.759  True   341.45  199.03  18.58  12.09  10.56  0.994       107.96      55.6      0.17
```

The pupil is an 18.6 × 12.1 px ellipse; its squashed shape is what tells pye3d which way the eye is turned.

### The scene loop · [`image_stages.py:74`](../../packages/real/src/et_real/image_stages.py#L74)

```python
for i, (frame, t) in enumerate(zip(frames(s, "scene"), s.timestamps["scene"])):
    img = scene_u.image(frame) if scene_u else frame
    for tag_id, corners in detect_tags(gray).items():        # every tag in view
        w.writerow([i, repr(float(t)), tag_id, *corners.ravel()])
```

[`detect_tags`](../../packages/real/src/et_real/tags.py#L41) is OpenCV's AprilTag detector with sub-pixel corner refinement on. One scene frame during step 2, tag 9:

```
frame  t           tag_id  x0     y0    x1     y1    x2     y2     x3     y3
...    459051.312  9       332.1  28.0  414.3  28.0  412.9  113.1  330.9  112.9
```

**Handed on:** `processed/images_undistort-on/ellipses.csv` (one row per eye frame) and `tags.csv` (one row per tag per scene frame). Both are in undistorted pixels.

---

## 3 · `track_eye`: numbers → an eye in 3D (slow, once)

[`process_gaze`](../../packages/core/src/et_core/gaze.py#L435) is just `evaluate(track_eye(folder, settings), settings.knobs)` and then writing the files. [`track_eye`](../../packages/core/src/et_core/gaze.py#L285) does two things.

### a) Where each target is · [`gaze.py:299`](../../packages/core/src/et_core/gaze.py#L299)

```python
for seg in s.segments:                                         # each recorded step
    hits = [tag_position(c, s.scene_lens.K, None, s.tag_sizes.measured_mm(tid))
            for t, tid, c in tags if seg.start <= t < seg.end and tid == seg.tag_id]
    targets[seg.step] = np.median(hits, axis=0) if hits else None
```

The tag rows are matched to the step **by time**: a scene frame belongs to step 2 if its `t` lies between the step's `start` and `end`.

[`tag_position`](../../packages/core/src/et_core/tag_geometry.py#L63) turns 4 corners into a 3D point. It knows how big the tag really is (76.8 mm, from `tags.json`) and asks OpenCV where a square of that size must be to look like this:

```python
tag_plane = np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]])   # the real square, mm
ok, _, tvec = cv2.solvePnP(tag_plane, corners, K, distortion, flags=cv2.SOLVEPNP_IPPE)
return tvec.ravel()                    # its centre, scene-camera mm (x right, y down, z forward)
# → one frame:            (-253.4, -252.2, 989.9)
# → median of 45 frames:  (-254.0, -252.9, 992.5)    ← targets[2]: up-left, ~1 m away
```

### b) pye3d on every eye frame, in order · [`gaze.py:314`](../../packages/core/src/et_core/gaze.py#L314)

```python
model = EyeModel(s.eye_lens, refraction=..., lens_centre_correction=..., square_pixel_correction=...)
fix_at = end of the first warm-up step
for r in _read_ellipses(images / "ellipses.csv"):
    if t >= fix_at and not model.eyeball_fixed:
        model.fix_eyeball()                                         # from now on the eyeball stays put
    drop = "low_confidence" if not found else failed_check(confidence, contrast, size_ratio, ...)
    if drop is None:
        e = Ellipse((cx, cy), major, minor, angle)
        est = model.update(e, t)                                    # → pye3d
        sample = EyeSample(est.warmed_up, est.eyeball_centre_mm, est.gaze_direction, e)
    tracked.append(TrackedFrame(frame, t, drop, sample))
```

[`failed_check`](../../packages/core/src/et_core/pupil_checks.py#L26) returns the first reason to drop, or `None`. Our frame: confidence 0.994 ≥ 0.8, contrast 55.6 ≥ 20, size ratio 0.17 ≤ 0.5, so **kept**. (Across the whole session, 1231 of 10 510 eye frames are dropped.)

Order matters here: pye3d learns the eyeball from the frames it has seen so far, so the frames must go in in time order, warm-up first.

### Inside `EyeModel.update` · [`eye_model.py:74`](../../packages/core/src/et_core/eye_model.py#L74)

```python
shifted = ellipse.transformed(self._to_pye3d)          # 1) into pye3d's idealised camera
# → self._to_pye3d = [[1, 0, 33.14], [0, 0.99736, -42.54]]
# → (341.45, 199.03) 18.58×12.09 @10.56°  →  (374.60, 155.97) 18.58×12.06 @10.49°
datum = {"timestamp": t, "confidence": 1.0, "ellipse": shifted.to_pye3d()}
out = self._detector.update_and_detect(datum, frame=None, apply_refraction_correction=...)   # 2) pye3d
normal = out["circle_3d"]["normal"]                    # pye3d's own gaze
if self.eyeball_fixed:                                 # 3) our default since #18
    circle = long_term_model.predict_pupil_circle(observation, use_unprojection=True)
    normal = circle.normal                             # gaze from this ellipse's shape
return EyeEstimate(eyeball_centre_mm=out["sphere"]["center"], gaze_direction=normal, ...)
```

1. pye3d imagines a perfect camera: its lens centre is exactly the middle pixel (320, 240), and its pixels are exactly square. Ours is centred at (286.9, 283.3), and its pixels are 0.26 % wider than tall (fy is 0.26 % bigger than fx). `_to_pye3d` moves each ellipse by (+33.1, −42.5) px and squeezes it by that 0.26 % in y, so it looks the way it would in pye3d's perfect camera. (See EX(1) below for how `transformed` does that exactly.)
2. pye3d updates its eyeball estimate with this ellipse and returns the eyeball centre and a direction.
3. With the fixed eyeball, the direction is recomputed from this ellipse's shape alone (see the `fix_eyeball` answer below).

What comes back for our frame, in **eye-camera mm** (x right in its image, y down, z out of its lens):

```python
EyeSample(warmed_up=True,
          eye_cam=(5.13, -0.71, 51.26),       # eyeball centre: 51 mm in front of the eye camera
          optical_cam=(0.14, -0.79, -0.60),   # optical axis (z < 0: towards the camera's side)
          ellipse=...)
```

`eye_cam` is identical on all 8022 kept frames after the first warm-up: that is the fixed eyeball.

**Handed on:** an `EyeTrack`: the `Session`, every frame as a `TrackedFrame`, and `targets` (one 3D point per step). Nothing has been written to disk yet.

---

## 4 · `evaluate`: eye in 3D → errors (fast, re-run for every knob setting)

[`evaluate`](../../packages/core/src/et_core/gaze.py#L336). This is what the explorer re-runs when you move a slider.

### a) From eye-camera axes to rig axes · [`gaze.py:352`](../../packages/core/src/et_core/gaze.py#L352)

```python
geo = RigGeometry.from_rig(rig)
for f in track.frames:
    if f.eye is not None:
        eye_rig = geo.eye_to_rig(f.eye.eye_cam)                     # a point: rotate, then move
        eye = RigSample(f.eye.warmed_up, eye_rig, eye_rig + offset,  # offset = eyeball knob, 0 by default
                        geo.eye_dir_to_rig(f.eye.optical_cam))      # a direction: rotate only
    frames.append(EvaluatedFrame(f.frame, f.t, f.drop, step_of(f.t), eye))
```

`step_of(t)` again matches by time: which segment's `start ≤ t < end`. Our frame (t = 459052.759) falls in step 2.

[`RigGeometry`](../../packages/core/src/et_core/rig_geometry.py#L38) is built from `rig.json` (tilts and distances) and is just two rotations and two positions:

```python
def eye_to_rig(self, p):   return self.eye_origin + self.eye_R @ p          # eye-camera mm → rig mm
def rig_to_scene(self, p): return self.scene_R.T @ (p - self.scene_origin)  # rig mm → scene-camera mm
# eye_R (eye camera tilted 30°, facing back):   eye_origin = (0, -20.1, -34.9)
#   [[-1,  0,     0   ],                        scene_R    = identity (no tilt)
#    [ 0,  0.87, -0.5 ],                        scene_origin = (0, -195.7, -4.2)
#    [ 0, -0.5,  -0.87]]
# → eye_rig     = (-5.1, -46.4, -78.9)    the eyeball, rig mm
# → optical_rig = (-0.14, -0.38, 0.91)    now pointing forward (+z), up (−y) and left (−x)
```

### b) Kappa, fitted once on the calibration step · [`gaze.py:362`](../../packages/core/src/et_core/gaze.py#L362)

```python
cal = next(g for g in s.segments if g.is_calibration)           # step 1, tag 13
cal_target_rig = geo.scene_origin + geo.scene_R @ targets[cal.step]
cal_eyes = [frames on step 1, warmed up, at least 0.5 s after its start]
fitted = Kappa.fit([e.optical_rig for e in cal_eyes],                  # where the eyeball pointed
                   [cal_target_rig - e.eye_rig for e in cal_eyes])     # where it should have looked
# → Kappa(horizontal_deg=-2.97, vertical_deg=+0.47), from 91 frames
```

[`Kappa`](../../packages/core/src/et_core/kappa.py#L36) works in two angles, "how far right" and "how far up" ([`fick_angles`](../../packages/core/src/et_core/kappa.py#L22)):

```python
def fit(cls, optical_axes, lines_of_sight):
    o = [fick_angles(d) for d in optical_axes]
    v = [fick_angles(d) for d in lines_of_sight]
    return cls(*np.median(v - o, axis=0))           # the typical (right, up) difference

def apply(self, optical_axis):
    h, v = fick_angles(optical_axis)
    return direction(h + self.horizontal_deg, v + self.vertical_deg)
# our frame:  optical (−8.48° right, +22.36° up)  + kappa  →  sight (−11.45°, +22.83°)
```

### c) Every frame on a target: gaze point and error · [`gaze.py:376`](../../packages/core/src/et_core/gaze.py#L376)

```python
for f in frames:
    if not kept or not warmed up or not on a target: continue
    target = targets[seg.step]                                   # (-254.0, -252.9, 992.5)
    eye_s   = geo.rig_to_scene(eye.eye_rig)                       # (-5.1, 149.3, -74.7)
    sight_s = geo.rig_dir_to_scene(kappa.apply(eye.optical_rig))  # (-0.18, -0.39, 0.90)
    p_known = gaze_point_at_depth(eye_s, sight_s, target[2])      # (-221.3, -309.0, 992.5)
    p_1m    = gaze_point_at_depth(eye_s, sight_s, 1000.0)
    gaze_rows.append({..., "error_known_depth_deg": error_at_scene_camera(eye_s, sight_s, target, target[2]), ...})
    # → 3.49°
```

From here on everything is in **scene-camera mm**, because the error is "how far off does it look from the scene camera". In words, for our frame:

- the eye is 149 mm below the scene camera and 75 mm behind it;
- its line of sight is followed forward until it is 992.5 mm in front of the scene camera (the tag's depth);
- it lands at (−221, −309), while the tag is at (−254, −253): 33 mm to the right and 56 mm **above** the target (y is down). This is the constant upward offset on page 7;
- [`error_at_scene_camera`](../../packages/core/src/et_core/error.py#L30) is the angle between those two points as seen from the scene camera (the origin): **3.49°**.

### d) One number per target · [`gaze.py:402`](../../packages/core/src/et_core/gaze.py#L402)

```python
for seg in s.segments:
    row: ResultRow = {"step": seg.step, "tag_id": seg.tag_id, "eye_frames": ..., "dropped_...": ..., ...}
    if seg.tag_id is not None:
        for key in ("error_known_depth_deg", "error_assume_1m_deg", "error_at_eye_deg"):
            vals = [g[key] if g["step"] == seg.step else nan for g in gaze_rows]
            med, n = per_window_median(t_g, vals, {seg.step: (seg.start, seg.end)}, SETTLE_S)[seg.step]
            row[key], row["frames_used"] = med, n
    results.append(row)
# → step 2, tag 9: 112 eye frames, 0 dropped, tag seen in 45/45 scene frames,
#   median 3.84° over the 93 frames after the first 0.5 s
```

**Handed on:** an `Evaluation` (kappa, `gaze_rows`, `results`, `eyeball_rows`). `process_gaze` writes them to `processed/pye3d_lenscentre-on_undistort-on/` as `gaze.csv`, `results.csv`, `eyeball.csv`, `kappa.json`, `settings.json`. The explorer and `report-figures` call `track_eye` once and `evaluate` many times, without writing.

---

## Where the simulator joins

[`simulate_session`](../../packages/sim/src/et_sim/simulator.py#L76) skips stages 1 and 2. It works out, for a perfect eye looking at each target, the exact ellipse the eye camera would see and the exact tag corners the scene camera would see, and writes them in the same format:

```python
e = eye.ellipse(optical_cam, eye_lens)                  # the exact pupil ellipse, no EllSeg
ell.writerow([i, t, True, *e.center, e.major, e.minor, e.angle, 1.0])     # → ellipses.csv
...
px = (scene_lens.K @ (corners / corners[:, 2:]).T).T[:, :2]                # exact tag corners
out.writerow([i, t, tag_id, *px.ravel()])                                  # → tags.csv
```

From `track_eye` on it is exactly the same code, which is why a ~0° null test proves stages 3 and 4 add no error of their own.

---

## Answers to your `# EX` notes

**EX(1) `Ellipse.transformed`: what is the algebra and what is it for?**
An ellipse is a stretched and turned unit circle: every point on it is `c + R·diag(a, b)·u`, where `u` runs round the unit circle, `a` and `b` are the half-axes, `R` turns by the angle, and `c` is the centre. An affine map `p → M·p + t` sends that to `(M·c + t) + (M·R·diag(a, b))·u`: still "a matrix times the unit circle", so still an ellipse, with centre `M·c + t` and matrix `L = M·R·diag(a, b)`. To read its half-axes and angle off `L`, the code uses the SVD `L = U·diag(s1, s2)·Vᵀ`. `Vᵀ·u` is just another point on the unit circle, so the new half-axes are `s1` and `s2`, pointing along `U`'s columns. Its only use in the pipeline is step 3 above: moving each ellipse into pye3d's perfect camera (lens-centre shift and square-pixel squeeze) exactly, with no approximation.

**EX(2) `gaze_point_at_depth`: what formula?**
The line of sight is the ray `p(s) = eye + s·g`. We want the point where its z equals `depth`: `eye_z + s·g_z = depth`, so `s = (depth − eye_z) / g_z`, and the point is `eye + s·g`. That is the whole function. "Depth" means a flat plane at that z in front of the scene camera, not a distance from the eye.

**EX(3) `per_window_median`: what is a window, can `settle_s` be 0, what is it for?**
A window is one step's time span, `(start, end)`, so in practice one target. The function takes the frames inside it, skips the first `settle_s` seconds (the eye is still moving after Space), and returns the median and how many frames it used. `settle_s` is 0 only if a caller passes 0; the gaze stage always passes `SETTLE_S = 0.5`. You're right that it is unclear: it accepts a dict of many windows, but its one caller in the pipeline passes a single window each time. It could be simplified to `median_after_settle(times, values, start, end)`. I haven't changed it; say if you want that.

**EX `fix_eyeball()`: what does it do, in general?**
pye3d can get a gaze direction from one pupil ellipse in two ways:

- **Default (`--no-fixed-eyeball`):** keep re-fitting a short-term eyeball from the last few seconds, find where on that ball the pupil sits, and use centre → pupil. If the re-fitted ball drifts (it moved ~10 mm on 20 Nov), every direction drifts with it.
- **Fixed (our default):** a tilted circle looks like an ellipse, so the ellipse's shape alone gives the pupil's direction, up to a two-way ambiguity: tilted one way or the mirror way. After the first warm-up the eyeball is frozen (the chin rest holds the head still) and only used to pick which of the two is right. In the example above, `eye_cam` is the same on every frame after the warm-up.

**EX `distortion`: what do the 5 numbers mean?**
They are OpenCV's `(k1, k2, p1, p2, k3)`. Take a point at distance `r` from the lens centre (in units of the focal length). `k1, k2, k3` move it in or out by a factor `1 + k1·r² + k2·r⁴ + k3·r⁶`: straight lines bow out or in, more towards the edges. `p1, p2` are a small sideways shift for a lens not quite parallel to the sensor. The eye camera's values are `(−0.43, 0.31, −0.0004, −0.00003, −0.19)`: a strong barrel bend (`k1` negative), and almost no tilt (`p1, p2` ≈ 0). Undistortion undoes exactly this.

**EX `scaled_to`: is the description up to date, and what is the point if both cameras have the same resolution?**
They don't. The eye camera records at 640×480, and the scene camera (C525) at 1280×720. The scene camera was calibrated at 1920×1080, then recording was dropped to 720p because lossless 1080p only saved ~12 fps (DECISIONS 141). `scaled_to` turns the 1080p lens values into 720p ones: [`recording_lens`](../../packages/real/src/et_real/record_session.py#L115) calls it for the scene camera, which is why the session's `scene_camera.json` says 1280×720 while `calibration/scene_camera.json` says 1920×1080. So the description is current.

**EX `cls`: what is it?**
`@classmethod` makes a method you call on the class itself, `LensCalibration.load(path)`, not on an existing object. Python passes the class in as `cls`, so `cls(resolution=..., K=...)` means `LensCalibration(resolution=..., K=...)`. It is the usual way to write a second constructor, here "build one from a JSON file". `Rig.load`, `RigGeometry.from_rig` and `Kappa.fit` are the same pattern.
