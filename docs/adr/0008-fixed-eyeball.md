# 0008 — A fixed eyeball on a chin rest

**Status:** accepted, 2026-11-20 (Q109; DECISIONS 150; issue #18)

## Context
pye3d takes each frame's gaze from where the pupil sits on a short-term eyeball model that it keeps re-fitting, to follow a headset that slips. On the first solo 1-2-3 m session that eyeball moved ~10 mm after the subject sat back down for the 2 m board, and the gaze flipped (2 m median error 66°; findings F17). The rig has a chin rest, so the eye barely moves relative to the eye camera.

## Decision
- **The eyeball is fixed at the end of the first warm-up** (`EyeModel.fix_eyeball()`: pye3d's long-term model frozen).
- **From then on the gaze comes from each pupil ellipse's shape** (pye3d's unprojected pupil circle normal), with the fixed eyeball only choosing which of the two possible circles is right; refraction correction as before.
- Switchable: `GazeSettings(fixed_eyeball=False)` / `process-session --no-fixed-eyeball` is pye3d as is; those runs get `_fixed-off` in their folder names.

## Consequences
- No flipped targets on the three 20 Nov sessions; worst target under 7° at 1, 2 and 3 m on the full session.
- ~1° more median error at 1 m on the 1 m sessions, and more frame-to-frame scatter (calibration target ~2.5° instead of ~0.7°).
- A real slip of the head in the chin rest after the warm-up is no longer followed by the eyeball position.
- Uses two pye3d internals (`_extract_observation`, the long-term model's `predict_pupil_circle(use_unprojection=True)`); a pye3d upgrade must keep them.
