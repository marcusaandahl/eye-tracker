"""Issue #11 seam 2 (DECISIONS 118-119): `simulate-session --video` draws an eye video
for watching; its pupil must sit where the exact ellipse (the one processed) is."""

import csv

import cv2
import numpy as np

from et_sim.simulator import simulate_session

DARK = 60  # the drawn pupil is the only thing this dark


def test_drawn_pupil_centre_is_within_1px_of_the_exact_ellipse(tmp_path):
    folder = simulate_session(tmp_path / "2026-11-17_120000_SIM_solo1m", order="solo_1m", video=True)
    with open(folder / "processed" / "images_undistort-on" / "ellipses.csv", newline="") as f:
        ellipses = list(csv.DictReader(f))

    cap = cv2.VideoCapture(str(folder / "eye.mkv"))
    frames = []
    while True:
        ok, img = cap.read()
        if not ok:
            break
        frames.append(img)
    assert len(frames) == len(ellipses)
    assert (folder / "scene.mkv").exists()

    checked = 0
    for i in range(0, len(frames), 97):  # spread over warm-up and targets
        e = ellipses[i]
        if e["found"] != "True":
            continue
        ys, xs = np.nonzero(cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY) < DARK)
        centroid = np.array([xs.mean(), ys.mean()])
        assert np.linalg.norm(centroid - [float(e["cx"]), float(e["cy"])]) < 1.0, i
        checked += 1
    assert checked >= 10
