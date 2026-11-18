"""`uv run process-session <session>`: process a recorded session into an error per
target (issue #4, PRD 03, DECISIONS 98-105).

Stages (each saves its output in <session>/processed/):
  1. images: undistort -> EllSeg (eye) -> ellipses.csv; undistort -> tags (scene) -> tags.csv
     in processed/images_undistort-<on|off>/            (et_real.image_stages)
  2. gaze:   ellipses + tags -> pye3d -> kappa -> rig -> both depths -> errors
     in processed/<run>/                                (et_core.gaze)
"""

from __future__ import annotations

import shutil
from pathlib import Path

from et_core.gaze import KNOB_HELP, GazeSettings, parse_knobs, process_gaze


def main() -> None:
    import argparse

    from et_real.gaze_video import write_gaze_video
    from et_real.image_stages import image_run_dir, run_image_stages

    parser = argparse.ArgumentParser(description="Process a recorded session into an error per target (issue #4).")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--no-refraction", action="store_true", help="Świrski model (default: pye3d with refraction)")
    parser.add_argument("--no-lens-centre", action="store_true", help="turn off the lens-centre correction")
    parser.add_argument("--no-square-pixels", action="store_true", help="turn off the square-pixel correction")
    parser.add_argument("--no-undistort", action="store_true", help="skip lens undistortion")
    parser.add_argument("--min-confidence", type=float, default=0.8, help="drop EllSeg frames below this")
    parser.add_argument("--redo-images", action="store_true", help="re-run EllSeg and tag detection")
    parser.add_argument("--no-video", action="store_true", help="skip gaze.mp4")
    parser.add_argument("--knob", action="append", default=[], metavar="NAME=VALUES", help=KNOB_HELP)
    parser.add_argument("--knob-after-kappa", action="store_true",
                        help="apply the eyeball knob after the kappa fit (the raw error) instead of before it")
    a = parser.parse_args()
    try:
        knobs = parse_knobs(a.knob, a.knob_after_kappa)
    except ValueError as e:
        parser.error(str(e))
    settings = GazeSettings(refraction=not a.no_refraction, lens_centre_correction=not a.no_lens_centre,
                            square_pixel_correction=not a.no_square_pixels, undistort=not a.no_undistort,
                            min_confidence=a.min_confidence, knobs=knobs)
    images = image_run_dir(a.folder, settings.undistort)
    if a.redo_images or not (images / "ellipses.csv").exists():
        print(f"Image stages (undistort {'on' if settings.undistort else 'off'}): EllSeg + tags ...")
        run_image_stages(a.folder, settings.undistort)
    result = process_gaze(a.folder, settings)
    print(f"\nRun {settings.run_name}: kappa {result.kappa.horizontal_deg:+.2f}° horizontal, "
          f"{result.kappa.vertical_deg:+.2f}° vertical")
    print(f"{'step':>4} {'tag':>4} {'error known':>12} {'assume 1 m':>11} {'at eye':>8} {'frames':>7} {'dropped':>8} {'tag seen':>9}")
    for r in result.results:
        if r["tag_id"] is None:
            print(f"{r['step']:>4} {'warm':>4} {'':>12} {'':>11} {'':>8} {'':>7} {r['dropped_low_confidence']:>4}/{r['eye_frames']:<3}")
            continue
        def f(x):
            return "   -" if x is None or x != x else f"{x:6.2f}°"
        print(f"{r['step']:>4} {r['tag_id']:>3}{'*' if r['is_calibration'] else ' '} {f(r['error_known_depth_deg']):>12} "
              f"{f(r['error_assume_1m_deg']):>11} {f(r['error_at_eye_deg']):>8} {r['frames_used']:>7} "
              f"{r['dropped_low_confidence']:>4}/{r['eye_frames']:<3} {r['tag_seen_frames']:>4}/{r['scene_frames']:<3}")
    print("  * calibration target: kappa is fitted to its median direction, so what is left is frame-to-frame scatter")
    print(f"  saved {result.folder}")
    if a.no_video or not (a.folder / "eye.mkv").exists():  # simulated sessions have no video (DECISIONS 112)
        return
    video = write_gaze_video(a.folder, result.folder, images, settings.undistort, settings.min_confidence)
    print(f"  wrote {video}")
    if settings == GazeSettings():  # the default run also updates the session's watching copy
        shutil.copyfile(video, a.folder / "side_by_side.mp4")
        print(f"  updated {a.folder / 'side_by_side.mp4'} with the gaze")
