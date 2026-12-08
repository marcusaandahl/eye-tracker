"""Process recorded sessions in the background, so the next recording can start right away (issue #54,
DECISIONS 410-414).

    uv run process-queue            the worker (started by record-session; runs until the queue is empty)
    uv run quick-check --status     what is queued, running and done

After a recording, `record-session` puts the session in the queue (data/queue/) and makes sure a worker runs. The
worker takes one session at a time, in recording order, and runs it as a job in its own process group: the quick
check (written to quick_check.txt in the session folder) and the side-by-side video, then a macOS notification and
the result spoken. Nothing runs while a recording is going on (decision 411): `recording()` marks the recording,
pauses a running job (SIGSTOP to its process group) and resumes it (SIGCONT) when the recording ends; the worker does
not start a new job while a recording is marked.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator

QUEUE = "queue"  # under the data folder
POLL_S = 2.0


def _dir(data: Path) -> Path:
    d = Path(data) / QUEUE
    d.mkdir(parents=True, exist_ok=True)
    return d


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        return False
    return True


def _read_pid(path: Path) -> int | None:
    try:
        pid = int(path.read_text().strip())
    except (FileNotFoundError, ValueError):
        return None
    return pid if _alive(pid) else None


def enqueue(folder: Path, data: Path) -> Path:
    """Put a session in the queue; jobs are taken in the order they were queued."""
    job = _dir(data) / f"{time.time_ns()}.json"
    job.write_text(json.dumps({"folder": str(Path(folder).resolve()), "queued": time.time()}))
    return job


def pending(data: Path) -> list[Path]:
    return sorted((p for p in _dir(data).glob("*.json") if p.stem.isdigit()),  # not running.json
                  key=lambda p: int(p.stem))


def recording_now(data: Path) -> bool:
    return _read_pid(_dir(data) / "recording.pid") is not None


def _signal_job(data: Path, sig: int) -> None:
    pid = _read_pid(_dir(data) / "job.pid")
    if pid is not None:
        try:
            os.killpg(pid, sig)  # the job runs in its own process group (start_new_session)
        except ProcessLookupError:
            pass


@contextmanager
def recording(data: Path) -> Iterator[None]:
    """While a recording runs: a running job is paused, and no new job starts (decision 411)."""
    marker = _dir(data) / "recording.pid"
    marker.write_text(str(os.getpid()))
    _signal_job(data, signal.SIGSTOP)
    try:
        yield
    finally:
        marker.unlink(missing_ok=True)
        _signal_job(data, signal.SIGCONT)


def ensure_worker(data: Path) -> None:
    """Start the worker in the background unless one is running; it outlives the command that starts it."""
    if _read_pid(_dir(data) / "worker.pid") is not None:
        return
    log = open(_dir(data) / "worker.log", "a")
    subprocess.Popen([sys.executable, "-m", "et_real.background", "worker", "--data", str(data)],
                     stdout=log, stderr=subprocess.STDOUT, start_new_session=True, cwd=Path.cwd())


def run_worker(data: Path, run_job: Callable[[Path, Path], None] | None = None, wait: float = POLL_S) -> list[Path]:
    """Take jobs in order until the queue is empty; returns the sessions processed. run_job(folder, data) runs one
    job; by default in its own process group, so that a recording can pause it."""
    d = _dir(data)
    (d / "worker.pid").write_text(str(os.getpid()))
    done: list[Path] = []
    try:
        while True:
            while recording_now(data):
                time.sleep(wait)
            jobs = pending(data)
            if not jobs:
                return done
            job = jobs[0]
            folder = Path(json.loads(job.read_text())["folder"])
            (d / "running.json").write_text(job.read_text())
            job.unlink()
            try:
                (run_job or _run_job_process)(folder, data)
            finally:
                (d / "running.json").unlink(missing_ok=True)
            with open(d / "done.jsonl", "a") as f:
                f.write(json.dumps({"folder": str(folder), "finished": time.time()}) + "\n")
            done.append(folder)
    finally:
        (d / "worker.pid").unlink(missing_ok=True)


def _run_job_process(folder: Path, data: Path) -> None:
    d = _dir(data)
    proc = subprocess.Popen([sys.executable, "-m", "et_real.background", "job", str(folder)], start_new_session=True)
    (d / "job.pid").write_text(str(proc.pid))
    if recording_now(data):  # a recording began between the check and the start
        _signal_job(data, signal.SIGSTOP)
    try:
        proc.wait()
    finally:
        (d / "job.pid").unlink(missing_ok=True)


def run_job(folder: Path) -> str:
    """One session: the quick check (saved), the side-by-side video, a notification and the result spoken."""
    from et_real.export_session import export_side_by_side
    from et_real.quick_check import check, summary, write_report
    folder = Path(folder)
    if not folder.is_dir():  # deleted after it was queued
        short = f"{folder.name}: skipped, the session was deleted"
        notify(short)
        return short
    try:
        report = check(folder)
        write_report(report)
        short = summary(report)
    except Exception as e:  # noqa: BLE001  the researcher must hear about it, whatever it is
        short = f"{folder.name}: the quick check failed ({type(e).__name__}: {e})"
        if folder.is_dir():  # it may have been deleted while it was checked
            (folder / "quick_check.txt").write_text(short + "\n")
    try:
        export_side_by_side(folder)
    except Exception as e:  # noqa: BLE001
        short += f"; the side-by-side video failed ({type(e).__name__})"
    notify(short)
    return short


def notify(text: str) -> None:
    """A macOS notification and the text spoken; silently nothing elsewhere."""
    if os.environ.get("ET_QUIET"):
        return
    msg = text.replace('"', "'")
    subprocess.run(["osascript", "-e", f'display notification "{msg}" with title "Quick check"'], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["say", msg], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def status(data: Path) -> str:
    d = _dir(data)
    lines = []
    if recording_now(data):
        lines.append("recording now: background work paused")
    run = d / "running.json"
    if run.exists():
        lines.append(f"running: {Path(json.loads(run.read_text())['folder']).name}")
    for j in pending(data):
        lines.append(f"queued: {Path(json.loads(j.read_text())['folder']).name}")
    done = (d / "done.jsonl").read_text().splitlines()[-10:] if (d / "done.jsonl").exists() else []
    for line in done:
        folder = Path(json.loads(line)["folder"])
        txt = folder / "quick_check.txt"
        if not folder.is_dir():
            first = f"{folder.name}: (session deleted)"
        elif txt.exists() and txt.read_text().strip():
            first = txt.read_text().splitlines()[0]
        else:
            first = f"{folder.name}: (no report)"
        lines.append(f"done: {first}")
    worker = _read_pid(d / "worker.pid") is not None
    lines.append(f"worker: {'running' if worker else 'not running'}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="?", default="worker", choices=["worker", "job"])
    parser.add_argument("folder", nargs="?", type=Path)
    parser.add_argument("--data", type=Path, default=Path("data"))
    a = parser.parse_args()
    if a.what == "job":
        print(run_job(a.folder), flush=True)
    else:
        run_worker(a.data)


if __name__ == "__main__":
    main()
