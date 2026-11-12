# IR camera + live EllSeg — quick test (2026-11-04)

Tool: `uv run tools/camview.py --camera 0 --ellseg`

## Camera
- Generic module, reports as "VGA USB Camera", USB `05a3:9210`, USB 2.0. No product page found.
- Manual focus (turn the lens). Has to be refocused every session.
- ~12.5 fps (resolution used not noted).
- Colour score 3.5–5.5, usually ~4.5 (score <2 = pure mono). So not a pure IR-only image.

## EllSeg (pretrained)
- `all` weights: good close-up, i.e. when the eye fills the frame like in OpenEDS. Pupil ellipse fairly stable.
- `LPW` weights: worse — often no pupil, only iris.
- Bad at longer camera-eye distances (not in training data).
- Iris ellipse usually off. Not important: only the pupil is used.
- ~16 ms/frame on MPS (Apple GPU).

## Ideas
- Crop the feed around the eye (EllSeg's rough guess gives the position) so the eye fills the 320×240 input like in training. Probably unnecessary if the rig puts the camera close to the eye.

## Caveat for the EllSeg error model
EllSeg predicts the *whole* pupil ellipse, including the part under the eyelid. OpenEDS labels only the *visible* part. On occluded frames the two disagree by definition, so measured "error" would partly be a labelling mismatch.
