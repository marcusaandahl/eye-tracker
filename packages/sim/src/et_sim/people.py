"""Simulated test people (issue #20, DECISIONS 183, 188).

    uv run simulate-people [--n 5] [--out data/sim]

Perfect, error-free sessions in the real solo 1-2-3 m protocol, one per person, each
with its own subject ID (SIM1, SIM2, ...), eyeball position and kappa. They give the
experiment tests a known right answer (≈ 0° at known depth) and several participants
to group by. SIM3 is marked dark iris in participants.json. Never results: they live
under data/sim/, never data/sessions/.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np

from et_sim.simulator import EYE_IN_EYE_CAMERA_MM, simulate_session

KAPPA_MEAN_DEG = (5.0, 1.5)  # horizontal, vertical (research/2026-12-01-realistic-error-sizes.md: ~5°, ~1.5° up)
KAPPA_SD_DEG = (1.4, 1.0)
EYEBALL_SD_MM = 2.0  # how far each person's eye sits from the default, per axis
DARK_IRIS = "SIM3"


def simulate_people(root: Path, n: int = 5, seed: int = 0, **session_kwargs) -> list[Path]:
    """n simulated people in root/<date_time>_SIM<i>_full, plus root/participants.json."""
    root = Path(root)
    rng = np.random.default_rng(seed)
    folders = []
    for i in range(1, n + 1):
        kh, kv = (round(float(x), 3) for x in rng.normal(KAPPA_MEAN_DEG, KAPPA_SD_DEG))
        ex, ey, ez = (round(float(x), 3) for x in np.add(EYE_IN_EYE_CAMERA_MM, rng.normal(0, EYEBALL_SD_MM, 3)))
        kappa, eye = (kh, kv), (ex, ey, ez)
        folders.append(simulate_session(root / f"2026-01-01_{i:06d}_SIM{i}_full", order="solo_full",
                                        kappa_deg=kappa, eye_centre_mm=eye, seed=seed + i, subject=f"SIM{i}",
                                        **session_kwargs))
    marks = {DARK_IRIS: {"dark_iris": True}} if n >= 3 else {}
    (root / "participants.json").write_text(json.dumps(marks, indent=2))
    return folders


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--n", type=int, default=5)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", type=Path, default=Path("data/sim"))
    a = parser.parse_args()
    root = a.out / f"{datetime.now():%Y-%m-%d_%H%M%S}_people"
    folders = simulate_people(root, a.n, a.seed)
    print(f"wrote {len(folders)} people to {root}\n"
          f"next: uv run experiment E1 {root}/*_full --participants {root / 'participants.json'}")


if __name__ == "__main__":
    main()
