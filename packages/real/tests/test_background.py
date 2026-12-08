"""Issue #54 (decisions 410-414): sessions processed in the background so the next recording can start at once.
Seams: the queue runs after the command that queued it has exited and writes the report; jobs run one at a time in
recording order; nothing starts while a recording runs, and a running job is paused and resumed; a session with
frames dropped on one target gets a frame-rate warning."""

import csv
import json
import os
import subprocess
import sys
import threading
import time

import pytest
from et_real import background as bg
from et_real import quick_check as qc
from et_sim.simulator import simulate_session


@pytest.fixture
def sim(tmp_path):
    return simulate_session(tmp_path / "sessions" / "2026-01-01_000001_SIM1_full", order="solo_full", subject="SIM1")


def test_a_queued_session_is_checked_after_the_recording_command_has_exited(sim, tmp_path):
    data = tmp_path / "data"
    code = ("from pathlib import Path; from et_real import background as bg; "
            f"bg.enqueue(Path({str(sim)!r}), Path({str(data)!r})); bg.ensure_worker(Path({str(data)!r}))")
    subprocess.run([sys.executable, "-c", code], check=True, env={**os.environ, "ET_QUIET": "1"})  # exits at once
    deadline = time.time() + 600
    while time.time() < deadline and not (data / "queue" / "done.jsonl").exists():
        time.sleep(2)
    assert (data / "queue" / "done.jsonl").exists(), (data / "queue" / "worker.log").read_text()
    report = (sim / "quick_check.txt").read_text()
    assert report.startswith(f"{sim.name}: fine") and "eye camera:" in report
    assert "running: " not in bg.status(data) and "worker: not running" in bg.status(data)


def test_jobs_run_one_at_a_time_in_recording_order(tmp_path):
    data, order, busy = tmp_path / "data", [], []
    folders = [tmp_path / f"s{i}" for i in range(3)]
    for f in folders:
        bg.enqueue(f, data)

    def job(folder, _data):
        busy.append(1)
        assert len(busy) == 1  # never two at once
        order.append(folder.name)
        busy.pop()
    bg.run_worker(data, job, wait=0.01)
    assert order == ["s0", "s1", "s2"] and not bg.pending(data)


def test_nothing_starts_while_recording_and_a_running_job_is_paused(tmp_path):
    data = tmp_path / "data"
    bg.enqueue(tmp_path / "s0", data)
    done = []
    with bg.recording(data):
        t = threading.Thread(target=bg.run_worker, args=(data, lambda f, d: done.append(f), 0.02))
        t.start()
        time.sleep(0.3)
        assert not done  # waits for the recording to end
    t.join(5)
    assert len(done) == 1

    # a job already running is paused (SIGSTOP to its process group) and resumed afterwards
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], start_new_session=True)
    (bg._dir(data) / "job.pid").write_text(str(proc.pid))
    state = lambda: subprocess.run(["ps", "-o", "stat=", "-p", str(proc.pid)],  # noqa: E731
                                   capture_output=True, text=True).stdout.strip()
    try:
        with bg.recording(data):
            time.sleep(0.2)
            assert state().startswith("T")  # stopped
        time.sleep(0.2)
        assert not state().startswith("T")
    finally:
        proc.kill()


def test_a_target_with_dropped_eye_frames_is_flagged(sim):
    seg = next(r for r in csv.DictReader(open(sim / "segments.csv")) if r.get("tag_id") == "15")
    lo, hi = float(seg["start"]), float(seg["end"])
    rows = list(csv.DictReader(open(sim / "eye_frames.csv")))
    keep = [r for i, r in enumerate(rows) if not (lo <= float(r["t"]) < hi) or i % 2 == 0]  # half the frames gone
    with open(sim / "eye_frames.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(keep)
    r = qc.check(sim)
    assert any("tag 15" in w and "fps" in w for w in r.warnings)
    assert not any("fps" in w and "tag 15" not in w for w in r.warnings)
    assert "tag 15" in qc.summary(r) or "warning" in qc.summary(r)


def test_the_summary_is_one_spoken_line():
    r = qc.Report(folder=__import__("pathlib").Path("2026-12-06_152724_S02_full"), verdict="fine", calibration_usable=True)
    assert qc.summary(r) == "Session 15:27: fine"
    r.warnings.append("tag 12: a usable pupil in only 40 % of frames")
    assert qc.summary(r).endswith("1 warning: tag 12: a usable pupil in only 40 % of frames")
    json.dumps(qc.summary(r))


def test_status_works_while_a_job_runs_and_after_a_session_was_deleted(tmp_path):
    """A running job's running.json is not a queued job; a session deleted before or after its check is reported,
    not a crash (the researcher deleted a test session mid-check, 8 Dec)."""
    data = tmp_path / "data"
    gone = tmp_path / "sessions" / "2026-12-08_123451_test_full"  # never created: deleted
    bg.enqueue(tmp_path / "s1", data)
    (bg._dir(data) / "running.json").write_text(json.dumps({"folder": str(gone)}))
    with open(bg._dir(data) / "done.jsonl", "a") as f:
        f.write(json.dumps({"folder": str(gone), "finished": 0}) + "\n")
    assert [p.name for p in bg.pending(data)] == [p.name for p in bg._dir(data).glob("[0-9]*.json")]
    text = bg.status(data)
    assert f"running: {gone.name}" in text and "queued: s1" in text and "deleted" in text


def test_a_job_for_a_deleted_session_is_skipped(tmp_path):
    gone = tmp_path / "2026-12-08_123451_test_full"
    os.environ["ET_QUIET"] = "1"
    assert "deleted" in bg.run_job(gone)
