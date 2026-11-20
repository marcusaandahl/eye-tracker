# 0005 — Recording session format

**Status:** accepted, 2026-11-13 (grill Q29–Q35; DECISIONS 84–91)

## Context
Recordings are made once and reprocessed many times as the pipeline improves (PRD 02, PRD 03), so nothing may be lost or processed at recording time, and every session has to carry everything needed to process it.

## Decision
- **One folder per session:** `data/sessions/<YYYY-MM-DD_HHMMSS>_<subject>_<protocol>/` (start time to the second, so folders never collide; the writer refuses an existing folder). `data/` is not in git.
- **Video:** one lossless FFV1 `.mkv` per camera (`eye.mkv`, `scene.mkv`), frames exactly as the camera delivered them (BGR, 640×480); the C525 scene camera at 1280×720, with its 1920×1080 lens calibration scaled by 2/3 in the session's `scene_camera.json`, DECISIONS 141). Checked bit for bit in a test. No PNG fallback: FFV1 works with the pinned OpenCV, and a failure stops the recording with an error instead of silently changing format.
- **Time:** every frame is stamped with `time.monotonic()` on arrival, in its camera's own capture thread (`<camera>_frames.csv`: frame, t). Segments use the same clock. The header frame rate in the `.mkv` is nominal only.
- **Segments** (`segments.csv`): step, tag_id, grid_pos, distance_m, is_calibration, start, end. A segment exists only if the expected tag was visible when Space was pressed; whether it stayed visible is checked in processing (#4).
- **Set-up copied in from `calibration/`:** `rig.json` (the default rig, opened in a text editor and confirmed before recording starts; `--skip-rig` uses it unedited), `eye_camera.json` and `scene_camera.json` (lens calibrations), `tags.json` (**measured tag sizes** per printed batch: tag distance scales with size, and printers shrink pages by a few %; DECISIONS 96). Plus `session.json` (subject, eye, protocol, start time, clock).
- **Check after recording** (`check_session`): frames per camera (video vs timestamps), frame rate, largest gap (warned if > 3× the usual interval), and frames inside each segment (warned if 0).
- **Targets:** tag36h11 with a fixation dot at the centre (white ring 0.4 cells, black core 0.2 cells). Tested to flip no bits even with the decoder's error correction off.

## Consequences
- Commands: `uv run record-session --subject S01 --eye right [--skip-rig]`, `uv run play-session <folder>`, `uv run export-session <folder>`.
- **Watching copy:** `side_by_side.mp4` (lossy H.264, ~18 MB for a 2-minute session), eye | scene time-matched, expected target outlined in yellow (DECISIONS 94). Not an original: always regenerable from the `.mkv` files.
- A few hundred MB per minute of recording.
- The live capture, voice and window are untested until run on the rig.
