"""Issue #15 seams (Q88–Q91, DECISIONS 128–131): the explorer's figures come from one pure
function of the eye track and the knobs; Dash only wires sliders to it. Layout and
looks are checked by eye from a screenshot."""

import numpy as np
import pytest
from et_analysis.explorer import FIGURES, explorer_figures
from et_core.gaze import GazeSettings, Knobs, track_eye
from et_sim.simulator import simulate_session

SETTINGS = GazeSettings(refraction=False)


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    folder = simulate_session(tmp_path_factory.mktemp("sim") / "2026-11-18_120000_SIM_full")
    return folder, track_eye(folder, SETTINGS)


def trace(fig, name):
    return next(t for t in fig.data if t.name == name)


def ray_end(fig, tag):
    t = trace(fig, f"gaze {tag}")
    return np.array([t.x[-1], t.y[-1], t.z[-1]])


def curve(fig, name):
    return np.array(trace(fig, name).y, float)


def test_a_knob_moves_the_rays_and_the_curves_and_the_folder_is_unchanged(sim):
    folder, track = sim
    before = {p: p.stat().st_mtime_ns for p in folder.rglob("*")}

    null = explorer_figures(track, Knobs())
    knob = explorer_figures(track, Knobs(scene_camera_offset_mm=(0.0, 5.0, 0.0)))

    assert set(null) == set(FIGURES) == {"view_3d", "error_vs_distance", "per_target", "eye_camera"}
    # null session: every board's median error is ~0; the knob (F15: 0.22° at 0.5 m) lifts it
    assert curve(null["error_vs_distance"], "known depth").max() < 0.01
    k = curve(knob["error_vs_distance"], "known depth")
    assert k[0] == pytest.approx(0.22, abs=0.03) and k[0] > 0.1
    assert np.linalg.norm(ray_end(knob["view_3d"], 4) - ray_end(null["view_3d"], 4)) > 1.0  # mm
    assert {p: p.stat().st_mtime_ns for p in folder.rglob("*")} == before


def test_a_real_session_opens_without_truth_and_compares_with_any_other_session(sim, tmp_path):
    """DECISIONS 125, 133: real sessions open with the same knobs; any session can be
    compared, adding its named curves and rays. 'Real' here is a simulated session with
    truth.csv removed, so the answer is known."""
    _, sim_track = sim
    real_folder = simulate_session(tmp_path / "2026-11-18_120000_S99_solo1m", order="solo_1m")
    (real_folder / "truth.csv").unlink()
    real = track_eye(real_folder, SETTINGS)
    knobs = Knobs(kappa_error_deg=(0.0, 0.5))
    other = sim_track.session.folder.name

    alone = explorer_figures(real, knobs)
    figs = explorer_figures(real, knobs, compare=[sim_track])

    assert {t.name for t in figs["view_3d"].data if t.name.startswith("gaze ")} == {f"gaze {i}" for i in range(9, 18)}
    eye = trace(figs["view_3d"], "eyeball")
    true_eye = trace(explorer_figures(sim_track)["view_3d"], "eyeball")  # same simulated eye
    for axis in "xyz":
        assert abs(np.mean(getattr(eye, axis)) - np.mean(getattr(true_eye, axis))) < 0.01
    err = figs["error_vs_distance"]
    assert list(trace(err, "known depth").x) == [1.0]  # solo 1 m: one board
    compared = trace(err, f"{other}: known depth")
    assert list(compared.x) == [0.5, 1.0, 2.0, 3.0]
    own = curve(explorer_figures(sim_track, knobs)["error_vs_distance"], "known depth")
    assert np.allclose(np.array(compared.y, float), own)  # the compared session has the same knobs
    assert trace(err, f"{other}: assume 1 m")
    assert {t.name for t in figs["view_3d"].data if t.name.startswith(f"{other}: gaze ")} == {
        f"{other}: gaze {i}" for i in range(36)} | {f"{other}: gaze rays"}  # one legend entry for them all
    assert not [t for t in alone["error_vs_distance"].data if t.name.startswith(other)]
    assert not [t for t in alone["view_3d"].data if t.name.startswith(other)]


def test_each_snapshot_is_a_new_folder_with_the_knobs_and_a_png_per_graph(sim, tmp_path):
    """DECISIONS 130: never overwrite, even twice in the same second."""
    import json
    from datetime import datetime

    from et_analysis.explorer import save_snapshot

    folder, track = sim
    knobs = Knobs(eyeball_offset_mm=(2.0, 0.0, 0.0))
    figs = explorer_figures(track, knobs)
    now = datetime(2026, 11, 18, 14, 30, 5)

    first = save_snapshot(tmp_path / "figures", folder.name, knobs, figs, now=now)
    second = save_snapshot(tmp_path / "figures", folder.name, knobs, figs, now=now)

    assert first.parent == tmp_path / "figures" / folder.name / "explorer"
    assert first.name == "2026-11-18_143005" and second.name == "2026-11-18_143005-2"
    for snap in (first, second):
        assert json.loads((snap / "knobs.json").read_text())["eyeball_offset_mm"] == [2.0, 0.0, 0.0]
        for name in FIGURES:
            png = snap / f"{name}.png"
            assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and png.stat().st_size > 5_000


def test_one_knob_update_on_a_full_session_takes_under_a_second_and_a_half(sim):
    """DECISIONS 131: the target is under 1 s; 1.5 s leaves room so the test isn't flaky."""
    import time

    _, track = sim
    explorer_figures(track, Knobs())  # warm: truth read once
    times = []
    for dx in (1.0, 2.0, 3.0):
        t = time.perf_counter()
        explorer_figures(track, Knobs(eyeball_offset_mm=(dx, 0.0, 0.0)))
        times.append(time.perf_counter() - t)
    print(f"knob update: {', '.join(f'{x:.2f}' for x in times)} s")
    assert max(times) < 1.5


def test_uv_run_explorer_with_no_folder_serves_the_newest_session_the_picker_and_every_knob(tmp_path):
    """DECISIONS 131, 133: the command starts on the newest session, and the page has the
    session picker, every knob and the snapshot button; no session folder is written."""
    import json
    import socket
    import subprocess
    import time
    import urllib.request

    from et_analysis.explorer import KNOB_SLIDERS

    data = tmp_path / "data"
    simulate_session(data / "sim" / "2026-11-17_090000_SIM_solo1m", order="solo_1m")
    newest = simulate_session(data / "sim" / "2026-11-18_090000_SIM_solo1m", order="solo_1m")
    before = {p: p.stat().st_mtime_ns for p in data.rglob("*")}
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    proc = subprocess.Popen(["uv", "run", "explorer", "--data", str(data), "--port", str(port), "--no-browser"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        layout = None
        for _ in range(120):
            try:
                layout = urllib.request.urlopen(f"http://127.0.0.1:{port}/_dash-layout", timeout=2).read().decode()
                break
            except OSError:
                assert proc.poll() is None, proc.stdout.read().decode()[-2000:]
                time.sleep(0.5)
        assert layout is not None
        ids, values, helps = set(), {}, {}

        def walk(node):
            if isinstance(node, dict):
                if isinstance(node.get("id"), str):
                    ids.add(node["id"])
                    values[node["id"]] = node.get("value")
                    if node.get("data-help"):
                        helps[node["id"]] = node["data-help"]
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(json.loads(layout))
        assert set(KNOB_SLIDERS) == {"eyeball_x", "eyeball_y", "eyeball_z", "kappa_h", "kappa_v",
                                     "scenecam_x", "scenecam_y", "scenecam_z", "scenetilt"}
        assert set(KNOB_SLIDERS) | {"eyeball_after_kappa", "snapshot", "main_session", "compare_sessions"} \
            | set(FIGURES) <= ids
        assert values["main_session"] == str(newest)
        # DECISIONS 137: every graph is a panel that closes, with a legend switch and a "?"
        for name in FIGURES:
            assert {f"{name}_panel", f"{name}_legend"} <= ids, name
            assert len(helps.get(f"{name}_help", "")) > 80, name
        for group in ("sessions", "eyeball", "kappa", "rig"):
            assert len(helps.get(f"{group}_help", "")) > 80, group
        assert {p: p.stat().st_mtime_ns for p in data.rglob("*")} == before
    finally:
        proc.terminate()
        proc.wait(timeout=10)


# ---- #16: pick and compare sessions in the page (DECISIONS 133–134) ----

def test_the_session_list_holds_real_and_simulated_sessions_with_image_output_newest_first(tmp_path):
    import shutil

    from et_analysis.explorer import list_sessions

    data = tmp_path / "data"
    old_sim = simulate_session(data / "sim" / "2026-11-17_120000_SIM_solo1m", order="solo_1m")
    new_sim = simulate_session(data / "sim" / "2026-11-18_090000_SIM_solo1m", order="solo_1m")
    real = data / "sessions" / "2026-11-13_141208_S01_solo1m"
    shutil.copytree(old_sim, real)
    (real / "truth.csv").unlink()
    not_processed = data / "sessions" / "2026-11-19_100000_S02_full"
    not_processed.mkdir(parents=True)
    (data / "sim" / "notes.txt").write_text("not a session")

    assert list_sessions(data) == [new_sim, old_sim, real]


def test_picking_a_session_again_does_not_run_pye3d_again(tmp_path):
    import time

    from et_analysis.explorer import Tracks

    folder = simulate_session(tmp_path / "data" / "sim" / "2026-11-18_090000_SIM_solo1m", order="solo_1m")
    tracks = Tracks()
    first = tracks.get(folder)
    t = time.perf_counter()
    again = tracks.get(folder)
    assert again is first and time.perf_counter() - t < 0.01
    assert first.settings.refraction is False  # simulated: no cornea (the default run, as view-3d)


# ---- #17: UI polish (DECISIONS 135); layout is checked from screenshots ----

def test_a_faint_no_knobs_curve_shows_only_while_a_knob_is_set(sim):
    _, track = sim
    knob = explorer_figures(track, Knobs(scene_camera_offset_mm=(0.0, 5.0, 0.0)))["error_vs_distance"]
    null = explorer_figures(track, Knobs())["error_vs_distance"]

    np.testing.assert_allclose(curve(knob, "no knobs: known depth"), curve(null, "known depth"))
    assert "no knobs: known depth" not in {t.name for t in null.data}


def test_the_headline_table_has_kappa_and_each_boards_median_errors(sim):
    from et_analysis.explorer import headline
    from et_core.gaze import evaluate

    _, track = sim
    knobs = Knobs(kappa_error_deg=(0.5, 0.0))
    ev = evaluate(track, knobs)

    h = headline(ev)

    assert (h["kappa_h_deg"], h["kappa_v_deg"]) == (ev.kappa.horizontal_deg, ev.kappa.vertical_deg)
    assert [b["distance_m"] for b in h["boards"]] == [0.5, 1.0, 2.0, 3.0]
    for b in h["boards"]:
        rows = [r for r in ev.results if r["distance_m"] == b["distance_m"] and r["tag_id"] is not None
                and not r["is_calibration"]]
        assert b["known_deg"] == pytest.approx(np.median([r["error_known_depth_deg"] for r in rows]))
        assert b["assume_1m_deg"] == pytest.approx(np.median([r["error_assume_1m_deg"] for r in rows]))


def test_every_graph_colours_each_board_the_same(sim):
    from et_analysis.view_3d import BOARD_COLOURS

    _, track = sim
    figs = explorer_figures(track, Knobs())
    dots = trace(figs["error_vs_distance"], "known depth")
    assert list(dots.marker.color) == [BOARD_COLOURS[d] for d in (0.5, 1.0, 2.0, 3.0)]
    assert trace(figs["per_target"], "2 m known depth").marker.color == BOARD_COLOURS[2.0]
    assert trace(figs["eye_camera"], "pupil centres, 3 m").marker.color == BOARD_COLOURS[3.0]
