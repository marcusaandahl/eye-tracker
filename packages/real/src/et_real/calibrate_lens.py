"""Calibrate one camera's lens from a live checkerboard feed (issue #2, ADR 0004).

Run from the repo root, one camera at a time, AFTER locking its focus:

    uv run calibrate-lens --name eye_camera   --square-mm 2.9    (camera 0)
    uv run calibrate-lens --name scene_camera --square-mm 24.0   (camera 1)

--square-mm is the square size MEASURED on your print (10 squares / 10).

How to move the board (DECISIONS 82): fill about 1/3-1/2 of the image, tilt it
30-45 deg so each edge in turn points away from the camera, and sweep it into
all four corners. The overlay shows the current tilt and what the checklist
still needs. A view is grabbed automatically when the whole board is found,
sharp and new enough; grabbing goes on until 20 views AND the checklist is done.

Keys:  Space = grab this view anyway
       Enter = finish (warns if the checklist isn't done; press again to finish anyway)
       q / Esc = quit, save nothing

Results: PASS -> calibration/<name>.json (in the repo). FAIL -> the existing
calibration is left alone and the result goes next to the frames. Frames are
saved in data/calibration/<name>/<date>/ (gitignored); re-run on them with
--from-frames <that folder>.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from et_real.calibration import (
    Checkerboard,
    board_tilt,
    calibrate_with_halves,
    cells_covered,
    checklist_missing,
    find_corners,
    look_for_board,
    is_new_view,
    verdict,
)

REPO = Path(__file__).resolve().parents[4]
CAMERAS = {"eye_camera": 0, "scene_camera": 1}  # fixed on this rig (DECISIONS 80)
TARGET_VIEWS = 20
# tried largest first; the first size the camera really delivers is "full resolution"
RESOLUTIONS = [(1920, 1080), (1280, 960), (1280, 720), (800, 600), (640, 480)]
SHARPNESS_FRACTION = 0.5  # a view must be at least this sharp relative to the median kept view
ENTER_CONFIRM_S = 3.0


def sharpness(gray: np.ndarray, corners: np.ndarray) -> float:
    """Variance of the Laplacian inside the board's outline (higher = sharper)."""
    x, y, w, h = cv2.boundingRect(corners.astype(np.float32))
    roi = gray[max(y, 0):y + h, max(x, 0):x + w]
    return float(cv2.Laplacian(roi, cv2.CV_64F).var()) if roi.size else 0.0


def coverage(views: list[np.ndarray], resolution: tuple[int, int]) -> float:
    return float(cells_covered(views, resolution).mean())


def open_full_resolution(index: int) -> tuple[cv2.VideoCapture, tuple[int, int]]:
    """Open the camera at the largest size it really delivers. Asking for an
    unsupported size can silently fall back to the default, so check each."""
    for size in RESOLUTIONS:
        cap = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
        ok, frame = cap.read()
        if ok and (frame.shape[1], frame.shape[0]) == size:
            return cap, size
        cap.release()
    raise SystemExit(
        f"Camera {index} could not be opened at any of {RESOLUTIONS}. Check the index with tools/camview.py, "
        "and that your terminal may use the camera (System Settings > Privacy & Security > Camera)."
    )


def put_lines(img: np.ndarray, lines: list[str]) -> None:
    for i, text in enumerate(lines):
        y = 22 + 20 * i
        cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 4)
        cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)


def grab_live(index: int, board: Checkerboard, frames_dir: Path) -> tuple[list[np.ndarray], tuple[int, int]]:
    cap, resolution = open_full_resolution(index)
    print(f"Camera {index} at {resolution[0]}x{resolution[1]} (full resolution)")
    frames_dir.mkdir(parents=True, exist_ok=True)
    kept: list[np.ndarray] = []
    sharp: list[float] = []
    missing = checklist_missing(kept, board, resolution)
    note, note_until, enter_at = "", 0.0, 0.0
    while len(kept) < TARGET_VIEWS or missing:
        ok, frame = cap.read()
        if not ok:
            continue
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners = look_for_board(gray, board)  # rough, every frame; accurate only when kept
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            cap.release()
            cv2.destroyAllWindows()
            raise SystemExit("Quit: nothing saved.")
        if key in (13, 10):
            if not missing or time.time() - enter_at < ENTER_CONFIRM_S:
                break
            enter_at = time.time()
            note, note_until = "checklist not done - press Enter again to finish anyway", enter_at + ENTER_CONFIRM_S

        shown = frame.copy()
        tilt_text = "tilt: -"
        if corners is not None:
            right, bottom = board_tilt(corners, board, resolution)
            tilt_text = f"tilt: right edge away {right:+.0f} deg, bottom edge away {bottom:+.0f} deg"
            s = sharpness(gray, corners)
            sharp_enough = not sharp or s >= SHARPNESS_FRACTION * float(np.median(sharp))
            new = is_new_view(corners, kept, board, resolution)
            cv2.drawChessboardCorners(shown, board.inner, corners.astype(np.float32).reshape(-1, 1, 2), True)
            accurate = find_corners(gray, board) if key == ord(" ") or (sharp_enough and new) else None
            if accurate is not None:
                kept.append(accurate)
                sharp.append(s)
                cv2.imwrite(str(frames_dir / f"view_{len(kept):02d}.png"), frame)
                missing = checklist_missing(kept, board, resolution)
                note, note_until = f"grabbed view {len(kept)}", time.time() + 0.8
            elif not sharp_enough:
                note, note_until = "too blurry - hold still", time.time() + 0.3
        for v in kept:
            cv2.polylines(shown, [cv2.convexHull(np.round(v).astype(np.int32))], True, (0, 180, 0), 1)
        put_lines(shown, [
            f"views {len(kept)}/{TARGET_VIEWS}   covered {coverage(kept, resolution):.0%}",
            "board: " + ("found" if corners is not None else "not found (whole board must be visible)"),
            tilt_text,
            note if time.time() < note_until else "",
            "still needed:" if missing else "checklist done",
            *missing,
            "Space grab   Enter finish   q quit",
        ])
        cv2.imshow("calibrate-lens", shown)
    cap.release()
    cv2.destroyAllWindows()
    return kept, resolution


def load_frames(folder: Path, board: Checkerboard) -> tuple[list[np.ndarray], tuple[int, int]]:
    views, resolution = [], None
    for path in sorted(folder.glob("view_*.png")):
        # same grey conversion as the live run (IMREAD_GRAYSCALE differs slightly)
        colour = cv2.imread(str(path))
        if colour is None:
            raise SystemExit(f"Could not read {path}")
        img = cv2.cvtColor(colour, cv2.COLOR_BGR2GRAY)
        resolution = (img.shape[1], img.shape[0])
        corners = find_corners(img, board)
        if corners is None:
            print(f"  {path.name}: board not found, skipped")
        else:
            views.append(corners)
    if resolution is None:
        raise SystemExit(f"No view_*.png frames in {folder}")
    return views, resolution


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, choices=sorted(CAMERAS), help="which camera")
    parser.add_argument("--square-mm", type=float, required=True, help="square size MEASURED on the print")
    parser.add_argument("--camera", type=int, help="camera index (default: eye_camera 0, scene_camera 1)")
    parser.add_argument("--inner", type=int, nargs=2, default=(9, 6), help="inner corners: columns rows")
    parser.add_argument("--from-frames", type=Path, help="re-run on frames saved by an earlier run")
    args = parser.parse_args()

    board = Checkerboard(inner=tuple(args.inner), square_mm=args.square_mm)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    if args.from_frames:
        frames_dir = args.from_frames
        views, resolution = load_frames(frames_dir, board)
    else:
        frames_dir = REPO / "data" / "calibration" / args.name / stamp
        index = CAMERAS[args.name] if args.camera is None else args.camera
        views, resolution = grab_live(index, board, frames_dir)

    if len(views) < 4:
        raise SystemExit(f"Only {len(views)} views: need at least 4 (2 per half). Nothing saved.")
    check = calibrate_with_halves(views, board, resolution)
    missing = checklist_missing(views, board, resolution)
    passed, reasons = verdict(check, missing)
    lens = check.all
    fx, fy, cx, cy = lens.K[0, 0], lens.K[1, 1], lens.K[0, 2], lens.K[1, 2]
    print(f"\n{args.name}: {len(views)} views at {resolution[0]}x{resolution[1]}, "
          f"covering {coverage(views, resolution):.0%} of the image")
    print(f"  focal length fx {fx:.1f} px, fy {fy:.1f} px; lens centre ({cx:.1f}, {cy:.1f}) "
          f"= {cx - resolution[0] / 2:+.1f}, {cy - resolution[1] / 2:+.1f} px from the middle pixel")
    print(f"  distortion {np.round(lens.distortion, 4).tolist()}")
    print(f"  reprojection error {lens.reprojection_error_px:.3f} px (limit 0.5)")
    print(f"  halves agree on K within {check.halves_K_difference_px:.2f} px (limit {0.02 * fx:.1f} px = 2% of fx)")
    print("  PASS" if passed else "  FAIL:\n" + "\n".join(f"    - {r}" for r in reasons))

    out = REPO / "calibration" / f"{args.name}.json" if passed else frames_dir / "calibration_FAILED.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    lens.save(out)
    info = json.loads(out.read_text())
    info["_info"] = {
        "camera": args.name,
        "date": stamp,
        "verdict": "PASS" if passed else "FAIL",
        "board": {"inner": list(board.inner), "square_mm": board.square_mm},
        "views": len(views),
        "coverage": round(coverage(views, resolution), 3),
        "halves_K_difference_px": round(check.halves_K_difference_px, 3),
        "frames": str(frames_dir.relative_to(REPO)) if frames_dir.is_relative_to(REPO) else str(frames_dir),
    }
    out.write_text(json.dumps(info, indent=2))
    where = out.relative_to(REPO) if out.is_relative_to(REPO) else out
    print(f"  saved {where}" + ("" if passed else "  (calibration/ left unchanged)"))


if __name__ == "__main__":
    main()
