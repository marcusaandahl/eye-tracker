"""Issue #27 (DECISIONS 213): simulate today's rig (calibration/), the real 1-2-3 m protocol
and S01's measured eye and kappa, by default."""

import json
from pathlib import Path

import pytest

from et_core.gaze import GazeSettings, evaluate, track_eye
from et_core.session import load_session
from et_sim.simulator import S01_EYE_MM, S01_KAPPA_DEG, simulate_current_rig

CALIBRATION = Path(__file__).resolve().parents[3] / "calibration"


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    return simulate_current_rig(tmp_path_factory.mktemp("sim") / "2026-01-01_000001_SIM_full", CALIBRATION)


def test_it_uses_todays_rig_and_lenses(session):
    s = load_session(session)
    rig = json.loads((CALIBRATION / "rig.json").read_text())
    assert s.require_rig().eye_camera_tilt_deg == rig["eye_camera_tilt_deg"]
    assert tuple(s.require_rig().scene_pivot_from_eye_pivot_mm) == tuple(rig["scene_pivot_from_eye_pivot_mm"])
    assert tuple(s.scene_lens.resolution) == (1280, 720)  # recorded at 720p, lens scaled from 1080p (DECISIONS 141)
    assert s.info["protocol"] == "solo_full"
    assert tuple(s.info["eye_in_eye_camera_mm"]) == S01_EYE_MM and tuple(s.info["kappa_deg"]) == S01_KAPPA_DEG


def test_a_perfect_eye_on_todays_rig_comes_out_at_0_deg(session):
    ev = evaluate(track_eye(session, GazeSettings(refraction=False)))
    errors = [r["error_known_depth_deg"] for r in ev.results if r["tag_id"] is not None]
    assert len(errors) == 28 and max(errors) < 0.1


def test_the_default_eye_sits_where_the_iris_puts_it():
    """#43 (decision 428): S01's eye and kappa from the final pipeline (median over S01's five sessions), ~83 mm from
    the eye camera, not pye3d's ~31 mm placement of the pilot runs."""
    import numpy as np
    assert 80.0 <= float(np.linalg.norm(S01_EYE_MM)) <= 100.0
    assert S01_KAPPA_DEG == (-3.61, -0.50)
