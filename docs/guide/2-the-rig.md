# 2. The rig

![The rig from the side](img/rig.svg)

| Part | What it is | Measured in |
|---|---|---|
| eye camera | infrared camera under the eye, tilted 30° up, ~5 cm away | `calibration/eye_camera.json` (lens) |
| scene camera | Logitech C525 webcam above it, fixed, looking forward | `calibration/scene_camera.json` (lens) |
| rigid frame | holds both cameras: the scene camera is 195.7 mm above the eye camera's tilt axis | `calibration/rig.json` |
| chin rest | keeps the head still (so the eye barely moves relative to the cameras) | – |
| boards | 3×3 AprilTags at 1, 2 and 3 m; the tags' printed sizes | `calibration/tags.json` |

A 3D, rotatable version of the rig: [docs/rig.html](../rig.html).

## Three coordinate frames

Every position is in millimetres in one of three frames. The code converts between them (`et_core.rig_geometry`, [ADR 0002](../adr/0002-coordinate-systems.md)).

```mermaid
flowchart LR
    EC["<b>eye camera frame</b><br/>where pye3d gives the eyeball<br/>and its direction"] -- "rig.json:<br/>tilt 30°, lens offset" --> RIG["<b>rig frame</b><br/>level, origin on the eye camera's tilt axis<br/>x right · y down · z forward<br/>(kappa is fitted here)"]
    RIG -- "rig.json:<br/>scene camera offset" --> SC["<b>scene camera frame</b><br/>where the tags are found;<br/>the error is measured here"]
```

## From a pupil to where the person looks

![Ellipse to eye model to kappa](img/kappa.svg)

1. **EllSeg** (a neural network) finds the pupil in each eye image and fits an ellipse.
2. **pye3d** uses many such ellipses: a round pupil seen at an angle looks like an ellipse, so the ellipses' shapes and positions tell where the eyeball is and which way it points (the **optical axis**).
3. **Kappa** turns that into the **visual axis**, where the person actually looks. It is a personal offset of a few degrees, measured once on the calibration target (the centre of the 1 m board).

## Parallax

![Parallax](img/parallax.svg)

The gaze is a *line*, not a point: to put a point on it you need a depth. With the **known depth** (from the tag's size in the scene image) the point lands on the target. If you **assume 1 m**, the point is on the right line but at the wrong place, and the scene camera, which sits `b` above the eye, sees it off to the side. This is the error that "zero-error" simulations usually leave out.
