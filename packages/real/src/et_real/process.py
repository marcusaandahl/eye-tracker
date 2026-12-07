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

from et_core.session import image_stage_done
from et_core.gaze import GazeSettings, KNOB_HELP, ResultRow, parse_knobs, process_gaze, split_ellipse_noise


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
    parser.add_argument("--no-eye-crop", action="store_true",
                        help="EllSeg on the whole eye image instead of a crop around the eye (DECISIONS 143)")
    parser.add_argument("--min-confidence", type=float, default=0.8, help="drop EllSeg frames below this")
    parser.add_argument("--no-check-darker", action="store_true",
                        help="keep pupils that are not darker than around them (DECISIONS 145)")
    parser.add_argument("--no-check-size", action="store_true",
                        help="keep pupils more than half as wide as the iris (DECISIONS 145)")
    parser.add_argument("--no-fixed-eyeball", action="store_true",
                        help="pye3d as is: keep re-fitting the eyeball, gaze from where the pupil sits on it")
    parser.add_argument("--pye3d-fit", choices=["free", "fixed", "session", "per-frame", "follow"], default="",
                        help="pye3d's model fitted to EllSeg's whole ellipses, from pye3d free or fixed (issue #46)")
    parser.add_argument("--pye3d-on-ours", choices=["shape", "place"], default="",
                        help="with --pye3d-fit: pye3d computes its gaze with our eyeball (issue #52)")
    parser.add_argument("--pye3d-tilt", choices=["pye3d", "boards", "boards+previous", "previous"], default="pye3d",
                        help="with --pye3d-on-ours: how the pupil's tilt is chosen (issue #52)")
    parser.add_argument("--pye3d-cornea", choices=["pye3d", "49mm"], default="pye3d",
                        help="with --pye3d-on-ours: pye3d's cornea correction as is, or the gaze turn at 49 mm")
    parser.add_argument("--fit-mix", choices=["pye3d-gaze", "pye3d-eye"], default="",
                        help="with --pye3d-fit: our eyeball with pye3d's gaze, or the reverse (issue #50)")
    parser.add_argument("--cornea", action="store_true",
                        help="with --pye3d-fit: the gaze turned by pye3d's cornea correction (issue #49)")
    parser.add_argument("--pupil-from-iris", action="store_true",
                        help="with --pye3d-fit: each frame's pupil size from the iris (issue #47)")
    parser.add_argument("--pye3d-move", action="store_true",
                        help="pye3d never fixed, its eyeball moved onto EllSeg's pupils (issue #46)")
    parser.add_argument("--fresh-per-board", action="store_true",
                        help="a new pye3d at each board's warm-up (fixed after it unless --no-fixed-eyeball)")
    parser.add_argument("--redo-images", action="store_true", help="re-run EllSeg and tag detection")
    parser.add_argument("--no-video", action="store_true", help="skip gaze.mp4")
    parser.add_argument("--knob", action="append", default=[], metavar="NAME=VALUES", help=KNOB_HELP)
    parser.add_argument("--seed", type=int, default=0, help="for the random knobs (ellipse, targetnoise)")
    parser.add_argument("--knob-after-kappa", action="store_true",
                        help="apply the eyeball knob after the kappa fit (the raw error) instead of before it")
    a = parser.parse_args()
    try:
        specs, ellipse_noise = split_ellipse_noise(a.knob)
        knobs = parse_knobs(specs, a.knob_after_kappa, a.seed)
    except ValueError as e:
        parser.error(str(e))
    settings = GazeSettings(refraction=not a.no_refraction, lens_centre_correction=not a.no_lens_centre,
                            square_pixel_correction=not a.no_square_pixels, undistort=not a.no_undistort,
                            eye_crop=not a.no_eye_crop,
                            min_confidence=a.min_confidence, check_darker=not a.no_check_darker,
                            check_size=not a.no_check_size, fixed_eyeball=not a.no_fixed_eyeball,
                            fresh_per_board=a.fresh_per_board, pye3d_move=a.pye3d_move, pye3d_fit=a.pye3d_fit, pupil_from_iris=a.pupil_from_iris, cornea=a.cornea, fit_mix=a.fit_mix, pye3d_on_ours=a.pye3d_on_ours, pye3d_cornea=a.pye3d_cornea, pye3d_tilt=a.pye3d_tilt, ellipse_noise=ellipse_noise,
                            seed=a.seed, knobs=knobs)
    images = image_run_dir(a.folder, settings.undistort, settings.eye_crop)
    if a.redo_images or not image_stage_done(images):
        print(f"Image stages (undistort {'on' if settings.undistort else 'off'}): EllSeg + tags ...")
        run_image_stages(a.folder, settings.undistort, settings.eye_crop)
    result = process_gaze(a.folder, settings)
    print(f"\nRun {settings.run_name}: kappa {result.kappa.horizontal_deg:+.2f}° horizontal, "
          f"{result.kappa.vertical_deg:+.2f}° vertical")
    print(f"{'step':>4} {'tag':>4} {'error known':>12} {'assume 1 m':>11} {'at eye':>8} {'frames':>7} {'dropped':>8} {'tag seen':>9}")
    def dropped(r: ResultRow) -> int:  # every reason; results.csv has them one by one
        return r["dropped_low_confidence"] + r["dropped_not_darker"] + r["dropped_too_big"]

    for r in result.results:
        if r["tag_id"] is None:
            print(f"{r['step']:>4} {'warm':>4} {'':>12} {'':>11} {'':>8} {'':>7} {dropped(r):>4}/{r['eye_frames']:<3}")
            continue
        def f(x: float | None) -> str:
            return "   -" if x is None or x != x else f"{x:6.2f}°"
        print(f"{r['step']:>4} {r['tag_id']:>3}{'*' if r['is_calibration'] else ' '} {f(r['error_known_depth_deg']):>12} "
              f"{f(r['error_assume_1m_deg']):>11} {f(r['error_at_eye_deg']):>8} {r['frames_used']:>7} "
              f"{dropped(r):>4}/{r['eye_frames']:<3} {r['tag_seen_frames']:>4}/{r['scene_frames']:<3}")
    print("  * calibration target: kappa is fitted to its median direction, so what is left is frame-to-frame scatter")
    print(f"  saved {result.folder}")
    if a.no_video or not (a.folder / "eye.mkv").exists():  # simulated sessions have no video (DECISIONS 112)
        return
    video = write_gaze_video(a.folder, result.folder, images, settings.undistort, settings.min_confidence,
                             check_darker=settings.check_darker, check_size=settings.check_size)
    print(f"  wrote {video}")
    if settings == GazeSettings():  # the default run also updates the session's watching copy
        shutil.copyfile(video, a.folder / "side_by_side.mp4")
        print(f"  updated {a.folder / 'side_by_side.mp4'} with the gaze")
