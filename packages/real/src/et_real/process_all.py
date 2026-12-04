"""`uv run process-all`: run the image stages every full session is missing, and time them
(issue #20, DECISIONS 184, 186, 189).

    uv run process-all                     undistort on, crop on (the default image run)
    uv run process-all --also-crop-off     ... and the whole-image run (for E2)
    uv run process-all --also-undistort-off   ... and the run without undistortion (for E2)
    uv run process-all --also-crop-glint   ... and the crop centred on the glints (for E3)
    uv run process-all --also-detector-hough --also-detector-blob   ... and the non-ML detectors (for E4)

Only the image stages (undistort, EllSeg, tags: ~7 min a full session) are run here;
everything after them is computed in memory by `uv run experiment` (et_analysis).
Sessions: every full 1-2-3 m session in data/sessions/ (not the archive).
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from pathlib import Path

from et_core.session import full_sessions, image_stage_done

from et_real.image_stages import image_run_dir, run_image_stages

ImageSetting = tuple  # (undistort, eye_crop[, glint_crop[, detector]])


def _unpack(setting: ImageSetting) -> tuple[bool, bool, bool, str]:
    return (bool(setting[0]), bool(setting[1]), bool(setting[2]) if len(setting) > 2 else False,
            str(setting[3]) if len(setting) > 3 else "ellseg")


@dataclass(frozen=True)
class Timed:
    folder: Path
    setting: ImageSetting
    seconds: float


def process_all(data: Path = Path("data"), settings: list[ImageSetting] = [(True, True)]) -> list[Timed]:
    """Run each missing image stage once; returns how long each took."""
    timed = []
    for setting in settings:
        undistort, crop, glint, detector = _unpack(setting)
        for folder in full_sessions(data):
            if image_stage_done(image_run_dir(folder, undistort, crop, glint, detector)):
                continue
            print(f"{folder.name}: image stages (undistort {'on' if undistort else 'off'}, "
                  f"crop {'glint' if glint else 'on' if crop else 'off'}, detector {detector}) ...", flush=True)
            t0 = time.perf_counter()
            if detector != "ellseg":
                run_image_stages(folder, undistort, crop, detector=detector)
            elif glint:
                run_image_stages(folder, undistort, crop, glint_crop=True)
            else:
                run_image_stages(folder, undistort, crop)
            timed.append(Timed(folder, setting, time.perf_counter() - t0))
            print(f"  {timed[-1].seconds / 60:.1f} min", flush=True)
    return timed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--also-crop-off", action="store_true", help="also EllSeg on the whole image (--no-eye-crop)")
    parser.add_argument("--also-undistort-off", action="store_true", help="also without undistortion (--no-undistort)")
    parser.add_argument("--also-crop-glint", action="store_true", help="also the crop centred on the glints (E3)")
    parser.add_argument("--also-detector-hough", action="store_true", help="also the Hough detector (E4)")
    parser.add_argument("--also-detector-blob", action="store_true", help="also the dark-blob detector (E4)")
    parser.add_argument("--data", type=Path, default=Path("data"))
    a = parser.parse_args()
    settings: list[ImageSetting] = ([(True, True)] + ([(True, False)] if a.also_crop_off else [])
                                     + ([(False, True)] if a.also_undistort_off else [])
                                     + ([(True, True, True)] if a.also_crop_glint else [])
                                     + ([(True, True, False, "hough")] if a.also_detector_hough else [])
                                     + ([(True, True, False, "blob")] if a.also_detector_blob else []))
    timed = process_all(a.data, settings)
    if not timed:
        print("Nothing to do: every session has its image stages.")
    for t in timed:
        u, c, g, d = _unpack(t.setting)
        print(f"{t.folder.name}  undistort {'on' if u else 'off'}, crop {'glint' if g else 'on' if c else 'off'}, "
              f"detector {d}: "
              f"{t.seconds / 60:.1f} min")
