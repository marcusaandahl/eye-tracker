"""Issue #20 (DECISIONS 183, 188): simulated test people for the experiment tests.
Each is a perfect session in the real 1-2-3 m protocol, with its own subject ID,
eyeball and kappa; SIM3 is marked dark iris."""

import json

from et_core.session import load_session
from et_sim.people import simulate_people
from et_sim.simulator import simulate_session

# the real solo 1-2-3 m run: calibration target, then the 1, 2 and 3 m boards (DECISIONS 139, 147)
SOLO_FULL_TAGS = [13, *range(9, 18), *range(18, 27), *range(27, 36)]


def test_solo_full_order_follows_the_real_protocol(tmp_path):
    s = load_session(simulate_session(tmp_path / "2026-01-01_000000_SIM_full", order="solo_full"))
    assert [g.tag_id for g in s.segments if g.tag_id is not None] == SOLO_FULL_TAGS
    assert sum(g.tag_id is None for g in s.segments) == 3  # a warm-up per board
    assert all(g.end > g.start for g in s.segments)  # board changes are not saved, as in a recording


def test_five_people_with_their_own_ids_eyes_and_kappas(tmp_path):
    folders = simulate_people(tmp_path, n=5)
    assert len(folders) == 5 and all(f.parent == tmp_path for f in folders)
    infos = [load_session(f).info for f in folders]
    assert [i["subject"] for i in infos] == ["SIM1", "SIM2", "SIM3", "SIM4", "SIM5"]
    assert all(f.name.endswith(f"_{i['subject']}_full") for f, i in zip(folders, infos))
    assert len({tuple(i["kappa_deg"]) for i in infos}) == 5
    assert len({tuple(i["eye_in_eye_camera_mm"]) for i in infos}) == 5
    assert json.loads((tmp_path / "participants.json").read_text()) == {"SIM3": {"dark_iris": True}}


def test_the_same_seed_gives_the_same_people(tmp_path):
    a = [load_session(f).info["kappa_deg"] for f in simulate_people(tmp_path / "a", n=2, seed=7)]
    b = [load_session(f).info["kappa_deg"] for f in simulate_people(tmp_path / "b", n=2, seed=7)]
    assert a == b
