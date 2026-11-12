# /// script
# requires-python = ">=3.11"
# dependencies = ["opencv-python>=4.10", "numpy>=1.26", "torch>=2.5"]
# ///
"""Live camera viewer for checking a camera's specs.

Run:  uv run tools/camview.py [--camera N] [--ellseg] [--weights all]

Overlay shows resolution, measured FPS, colour vs mono (IR-only cameras give
R≈G≈B), and sharpness (variance of the Laplacian; higher = sharper, use it
while focusing a lens). With --ellseg, EllSeg runs on every frame: pupil ellipse
in red, iris in blue, plus confidence and inference time.

Keys:
  n / p   next / previous camera index
  r       cycle requested resolution
  s       save current frame to captures/
  h       toggle overlay
  e       toggle EllSeg (loads it on first use)
  m       toggle EllSeg segmentation mask
  t       toggle AprilTag (tag36h11) detection
  q, Esc  quit
"""

import argparse
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

RESOLUTIONS = [(320, 240), (640, 480), (800, 600), (1280, 720), (1280, 960), (1920, 1080)]
MAX_INDEX = 6
CAPTURE_DIR = Path(__file__).resolve().parent / "captures"


def open_camera(index: int, size: tuple[int, int] | None) -> cv2.VideoCapture | None:
    cap = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
    if not cap.isOpened():
        cap.release()
        return None
    if size:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
    ok, _ = cap.read()
    if not ok:
        cap.release()
        return None
    return cap


def must_open(index: int, size: tuple[int, int]) -> cv2.VideoCapture:
    cap = open_camera(index, size)
    if cap is None:
        raise SystemExit(f"Camera {index} could not be opened at {size[0]}x{size[1]}.")
    return cap


def supported_resolutions(index: int) -> list[tuple[int, int]]:
    """Request each common resolution and keep the ones the camera actually delivers."""
    found = set()
    for size in RESOLUTIONS:
        cap = open_camera(index, size)
        if cap is None:
            continue
        got = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
        found.add(got)
        cap.release()
    return sorted(found)


def colourfulness(frame: np.ndarray) -> float:
    """Mean absolute difference between channels. ~0 means a mono / IR-only image."""
    f = frame.astype(np.int16)
    b, g, r = f[..., 0], f[..., 1], f[..., 2]
    return float((np.abs(r - g) + np.abs(g - b) + np.abs(r - b)).mean() / 3)


def sharpness(frame: np.ndarray) -> float:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def draw_overlay(frame: np.ndarray, lines: list[str]) -> None:
    y = 22
    for line in lines:
        cv2.putText(frame, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(frame, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 1, cv2.LINE_AA)
        y += 22


SEG_COLOURS = np.array([[0, 0, 0], [75, 180, 60], [25, 225, 255]], np.uint8)  # BGR: bg, iris, pupil


def draw_ellseg(shown: np.ndarray, res, show_mask: bool) -> None:
    if show_mask:
        h, w = shown.shape[:2]
        mask = cv2.warpAffine(SEG_COLOURS[res.seg], res.to_canvas[:2], (w, h),
                              flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP)
        cv2.addWeighted(shown, 0.65, mask, 0.35, 0, dst=shown)
    if res.iris:
        cv2.ellipse(shown, res.iris, (255, 140, 60), 1, cv2.LINE_AA)
    if res.pupil:
        cv2.ellipse(shown, res.pupil, (60, 60, 255), 2, cv2.LINE_AA)
        cx, cy = res.pupil[0]
        cv2.drawMarker(shown, (round(cx), round(cy)), (60, 60, 255), cv2.MARKER_CROSS, 12, 1)


TAG_DETECTOR = cv2.aruco.ArucoDetector(
    cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), cv2.aruco.DetectorParameters())


def detect_tags(frame: np.ndarray, shown: np.ndarray) -> str:
    """Draw decoded tags; return a summary line (id: side length in px)."""
    corners, ids, _ = TAG_DETECTOR.detectMarkers(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    if ids is None:
        return "tags: none decoded"
    parts = []
    for c, tid in zip(corners, ids.ravel()):
        pts = c[0]
        side = float(np.mean(np.linalg.norm(pts - np.roll(pts, 1, axis=0), axis=1)))
        cv2.polylines(shown, [pts.astype(np.int32)], True, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(shown, f"id {tid}", tuple(pts[0].astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (0, 255, 255), 2, cv2.LINE_AA)
        parts.append(f"{tid}: {side:.0f}px")
    return "tags: " + "  ".join(parts)


def next_working(index: int, step: int) -> int:
    for k in range(1, MAX_INDEX + 1):
        candidate = (index + step * k) % MAX_INDEX
        cap = open_camera(candidate, None)
        if cap is not None:
            cap.release()
            return candidate
    return index


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--camera", type=int, default=0, help="camera index to start on")
    parser.add_argument("--ellseg", action="store_true", help="run EllSeg on the live feed")
    parser.add_argument("--weights", default="all", help="EllSeg checkpoint: all, openeds, LPW, ... or a path")
    args = parser.parse_args()

    index = args.camera
    print(f"Probing camera {index} ...")
    sizes = supported_resolutions(index)
    if not sizes:
        raise SystemExit(
            f"Camera {index} could not be opened. If macOS blocked it, enable your terminal app under "
            "System Settings > Privacy & Security > Camera and restart the terminal."
        )
    print(f"Camera {index} delivers: {', '.join(f'{w}x{h}' for w, h in sizes)}")
    size_i = len(sizes) - 1
    cap = must_open(index, sizes[size_i])

    stamps: deque[float] = deque(maxlen=30)
    show_overlay = True
    window = "camview"
    detector = None
    use_ellseg, show_mask, use_tags = args.ellseg, False, False

    def load_detector():
        from ellseg import EllSeg  # imported lazily: torch is slow to import

        print(f"Loading EllSeg ({args.weights}) ...")
        det = EllSeg(args.weights)
        print(f"EllSeg on {det.device}")
        return det

    if use_ellseg:
        detector = load_detector()

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Frame grab failed; trying to reopen.")
            cap.release()
            cap = must_open(index, sizes[size_i])
            continue

        stamps.append(time.perf_counter())
        fps = (len(stamps) - 1) / (stamps[-1] - stamps[0]) if len(stamps) > 1 else 0.0
        colour = colourfulness(frame)
        h, w = frame.shape[:2]

        shown = frame.copy()
        lines = [
            f"camera {index}   {w}x{h}   {fps:5.1f} fps",
            f"colour {colour:5.2f}  ({'mono / likely IR-only' if colour < 2 else 'colour'})",
            f"sharpness {sharpness(frame):8.1f}",
        ]
        if use_ellseg and detector is not None:
            res = detector(frame)
            draw_ellseg(shown, res, show_mask)
            pupil = "no pupil" if res.pupil is None else (
                f"pupil ({res.pupil[0][0]:.1f}, {res.pupil[0][1]:.1f})  "
                f"axes {res.pupil[1][0]:.1f}x{res.pupil[1][1]:.1f}")
            lines.append(f"EllSeg {res.ms:5.1f} ms  conf {res.pupil_confidence:.2f}  {pupil}")
        if use_tags:
            lines.append(detect_tags(frame, shown))
        lines.append("n/p cam  r res  e ellseg  m mask  t tags  s save  h overlay  q quit")
        if show_overlay:
            draw_overlay(shown, lines)
        cv2.imshow(window, shown)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break
        if key == ord("h"):
            show_overlay = not show_overlay
        elif key == ord("e"):
            use_ellseg = not use_ellseg
            if use_ellseg and detector is None:
                detector = load_detector()
            stamps.clear()
        elif key == ord("m"):
            show_mask = not show_mask
        elif key == ord("t"):
            use_tags = not use_tags
        elif key == ord("s"):
            CAPTURE_DIR.mkdir(exist_ok=True)
            path = CAPTURE_DIR / f"cam{index}_{w}x{h}_{time.strftime('%Y%m%d-%H%M%S')}.png"
            cv2.imwrite(str(path), frame)
            print(f"Saved {path}")
        elif key == ord("r"):
            size_i = (size_i + 1) % len(sizes)
            cap.release()
            cap = must_open(index, sizes[size_i])
            stamps.clear()
        elif key in (ord("n"), ord("p")):
            cap.release()
            index = next_working(index, 1 if key == ord("n") else -1)
            sizes = supported_resolutions(index)
            print(f"Camera {index} delivers: {', '.join(f'{w}x{h}' for w, h in sizes)}")
            size_i = len(sizes) - 1
            cap = must_open(index, sizes[size_i])
            stamps.clear()

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
