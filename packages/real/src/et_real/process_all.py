"""`uv run process-all`: run the image stages every full session is missing, and time them
(issue #20, DECISIONS 184, 186, 189).

    uv run process-all                     undistort on, crop on (the default image run)
    uv run process-all --also-crop-off     ... and the whole-image run (for E2)
    uv run process-all --also-undistort-off   ... and the run without undistortion (for E2)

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

ImageSetting = tuple[bool, bool]  # (undistort, eye_crop)


@dataclass(frozen=True)
class Timed:
    folder: Path
    setting: ImageSetting
    seconds: float


def process_all(data: Path = Path("data"), settings: list[ImageSetting] = [(True, True)]) -> list[Timed]:
    """Run each missing image stage once; returns how long each took."""
    timed = []
    for undistort, crop in settings:
        for folder in full_sessions(data):
            if image_stage_done(image_run_dir(folder, undistort, crop)):
                continue
            print(f"{folder.name}: image stages (undistort {'on' if undistort else 'off'}, "
                  f"crop {'on' if crop else 'off'}) ...", flush=True)
            t0 = time.perf_counter()
            run_image_stages(folder, undistort, crop)
            timed.append(Timed(folder, (undistort, crop), time.perf_counter() - t0))
            print(f"  {timed[-1].seconds / 60:.1f} min", flush=True)
    return timed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--also-crop-off", action="store_true", help="also EllSeg on the whole image (--no-eye-crop)")
    parser.add_argument("--also-undistort-off", action="store_true", help="also without undistortion (--no-undistort)")
    parser.add_argument("--data", type=Path, default=Path("data"))
    a = parser.parse_args()
    settings: list[ImageSetting] = ([(True, True)] + ([(True, False)] if a.also_crop_off else [])
                                     + ([(False, True)] if a.also_undistort_off else []))
    timed = process_all(a.data, settings)
    if not timed:
        print("Nothing to do: every session has its image stages.")
    for t in timed:
        print(f"{t.folder.name}  undistort {'on' if t.setting[0] else 'off'}, crop {'on' if t.setting[1] else 'off'}: "
              f"{t.seconds / 60:.1f} min")
