"""The overnight run (#39, #43; Q349-Q351): image runs for every session, then every experiment
on all five people with the final and the original pipeline.

    caffeinate -ims uv run python tools/overnight.py            # the real run
    uv run python tools/overnight.py --status                   # what is done, running, failed
    uv run python tools/overnight.py --smoke S1 S2 ...          # the same on a few sessions, into a scratch folder

Safe to stop and start again: every step is skipped once done (image runs by their files,
experiments by data/overnight/<name>/state.json), so after a crash, a restart or a kill,
running the same command carries on where it stopped. A sleeping Mac pauses the run; it
carries on when the Mac wakes. A failed step does not stop the others; failed experiments
are tried once more at the end; a step that hangs is killed after its time limit.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

# the image runs E2, E3, E4 and E9 need (process-all's settings), by lane: EllSeg on the GPU, the others on the CPU
LANES: dict[str, list[dict[str, object]]] = {
    "ellseg": [dict(undistort=True, eye_crop=True), dict(undistort=False, eye_crop=True),
               dict(undistort=True, eye_crop=False), dict(undistort=True, eye_crop=True, glint_crop=True)],
    "cpu": [dict(undistort=True, eye_crop=True, detector="hough"), dict(undistort=True, eye_crop=True, detector="blob")],
}
PIPELINES = ("final", "original")
# these read image runs other than the default, so they wait for phase 1 (some would otherwise leave
# a session without the run out quietly); the rest start while the image runs are still going
NEEDS_IMAGE_RUNS = {"E2", "E3", "E4", "E7a", "E7b", "E7c", "E7d", "E7a-pccr", "E7b-pccr", "E7c-pccr", "E7d-pccr",
                    "E9", "PYE3D"}
SKIP = {("REMAIN", "original")}  # REMAIN analyses the final pipeline whatever the run's pipeline (decision 407)
EXPERIMENT_LANES = 3
EXPERIMENT_TIMEOUT_S = 4 * 3600  # a hung job (a stuck worker pool) is killed, not waited on forever


_LOG_LOCK = threading.Lock()


def log(msg: str, out: Path) -> None:
    line = f"{datetime.now():%H:%M:%S} {msg}"
    with _LOG_LOCK:
        print(line, flush=True)
        with open(out / "overnight.log", "a") as f:
            f.write(line + "\n")


class State:
    """data/overnight/<name>/state.json: per step, its status, folder and minutes; written after every change."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()  # the experiment lanes are threads sharing this file
        self.d: dict[str, dict[str, object]] = json.loads(path.read_text()) if path.is_file() else {}

    def set(self, key: str, **v: object) -> None:
        with self.lock:
            self.d[key] = {**self.d.get(key, {}), **v, "at": f"{datetime.now():%Y-%m-%d %H:%M}"}
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1))
            tmp.replace(self.path)

    def status(self, key: str) -> object:
        return self.d.get(key, {}).get("status")


# ---- phase 1: image runs ----

def _lock_path(run: Path) -> Path:
    return run.parent / f".{run.name}.lock"


def _take_lock(run: Path) -> bool:
    """A run another live process is making is left to it (a restart while old lanes still run);
    a lock left by a dead process is taken over."""
    lock = _lock_path(run)
    lock.parent.mkdir(parents=True, exist_ok=True)
    if lock.is_file():
        try:
            os.kill(int(lock.read_text().strip()), 0)
            return False  # its owner is alive
        except (ValueError, ProcessLookupError):
            pass
        except PermissionError:
            return False
    lock.write_text(str(os.getpid()))
    return True


def image_lane(lane: str, sessions: list[Path]) -> None:
    """One lane in its own process: every session's missing image runs, one at a time; a failure is
    printed and the lane goes on."""
    from et_core.session import image_stage_done
    from et_real.image_stages import image_run_dir, run_image_stages
    failed = 0
    for folder in sessions:
        for st in LANES[lane]:
            run = image_run_dir(folder, bool(st["undistort"]), bool(st["eye_crop"]), bool(st.get("glint_crop", False)),
                                str(st.get("detector", "ellseg")))
            if image_stage_done(run):
                continue
            if not _take_lock(run):
                print(f"SKIP {folder.name} {run.name}: another live process is making it", flush=True)
                continue
            print(f"START {folder.name} {run.name}", flush=True)
            t0 = time.time()
            try:
                run_image_stages(folder, **st)  # type: ignore[arg-type]
                print(f"DONE {folder.name} {run.name} {(time.time() - t0) / 60:.1f} min", flush=True)
            except Exception as e:
                failed += 1
                print(f"FAILED {folder.name} {run.name}: {type(e).__name__}: {e}", flush=True)
            finally:
                _lock_path(run).unlink(missing_ok=True)
    sys.exit(1 if failed else 0)


def start_images(sessions: list[Path], out: Path) -> list[subprocess.Popen]:
    log("phase 1: image runs (two lanes, in the background)", out)
    return [subprocess.Popen([sys.executable, __file__, "--image-lane", lane, *map(str, sessions)],
                             stdout=open(out / f"images-{lane}.log", "a"), stderr=subprocess.STDOUT, cwd=ROOT)
            for lane in LANES]


def finish_images(procs: list[subprocess.Popen], sessions: list[Path], out: Path) -> list[str]:
    for p in procs:
        p.wait()
    from et_core.session import image_stage_done
    from et_real.image_stages import image_run_dir
    missing = [f"{f.name} {image_run_dir(f, bool(st['undistort']), bool(st['eye_crop']), bool(st.get('glint_crop', False)), str(st.get('detector', 'ellseg'))).name}"
               for f in sessions for lane in LANES for st in LANES[lane]
               if not image_stage_done(image_run_dir(f, bool(st["undistort"]), bool(st["eye_crop"]),
                                                     bool(st.get("glint_crop", False)), str(st.get("detector", "ellseg"))))]
    log(f"phase 1 done: {'all image runs there' if not missing else f'{len(missing)} image runs missing (see images-*.log)'}", out)
    return missing


# ---- phase 2: every session's track for each pipeline, once, kept on disk ----

def _warm_one(args: tuple[str, str]) -> str:
    folder, pipeline = args
    from et_analysis import experiments as ex
    try:
        ex.track(Path(folder), ex.default_settings(Path(folder), pipeline))
        return ""
    except BaseException as e:  # SystemExit from a missing image run too
        return f"{Path(folder).name} {pipeline}: {type(e).__name__}: {e}"


def phase_warm(sessions: list[Path], out: Path) -> None:
    from concurrent.futures import ProcessPoolExecutor
    log("phase 2: tracks for both pipelines (kept on disk for the experiments)", out)
    jobs = [(str(f), p) for p in PIPELINES for f in sessions]
    with ProcessPoolExecutor(max_workers=6) as pool:
        problems = [p for p in pool.map(_warm_one, jobs) if p]
    for p in problems:
        log(f"  track failed: {p}", out)
    log(f"phase 2 done ({len(jobs) - len(problems)}/{len(jobs)} tracks)", out)


# ---- phase 3: the experiments ----

def experiment_names() -> list[str]:
    from et_analysis import experiments as ex
    ex.load_experiments()
    return list(ex.EXPERIMENTS)


def run_job(name: str, pipeline: str, sessions: list[Path] | None, figures: Path, out: Path, state: State) -> None:
    key = f"{name} {pipeline}"
    cmd = ["uv", "run", "experiment", name, "--pipeline", pipeline, "--figures", str(figures)]
    cmd += [str(s) for s in sessions or []]
    state.set(key, status="running")
    log(f"start {key}", out)
    t0 = time.time()
    logfile = out / "logs" / f"{name}_{pipeline}.log"
    with open(logfile, "a") as f:
        f.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} {' '.join(cmd)}\n")
        f.flush()
        try:
            p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT, timeout=EXPERIMENT_TIMEOUT_S)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = "timeout"
    minutes = round((time.time() - t0) / 60, 1)
    tail = logfile.read_text().strip().splitlines()
    wrote = next((ln.split("wrote ", 1)[1] for ln in reversed(tail) if ln.startswith("wrote ")), None)
    if code == 0 and wrote:
        state.set(key, status="done", folder=wrote, minutes=minutes)
        log(f"done  {key} ({minutes} min) -> {wrote}", out)
    else:
        state.set(key, status="failed", minutes=minutes, error=f"exit {code}: " + " | ".join(tail[-3:]))
        log(f"FAILED {key} ({minutes} min, exit {code}); see {logfile}", out)


def safe_job(name: str, pipeline: str, sessions: list[Path] | None, figures: Path, out: Path, state: State) -> None:
    """A fault in the driver itself marks the job failed (and logged), never loses it."""
    try:
        run_job(name, pipeline, sessions, figures, out, state)
    except Exception as e:
        state.set(f"{name} {pipeline}", status="failed", error=f"driver: {type(e).__name__}: {e}")
        log(f"FAILED {name} {pipeline} (driver): {traceback.format_exc(limit=3)}", out)


def phase_experiments_once(names: list[str], sessions: list[Path] | None, figures: Path, out: Path, state: State,
                           label: str, retry: bool = True) -> None:
    order = [(n, p) for p in PIPELINES for n in names if (n, p) not in SKIP]  # every final result first
    for attempt in ((1, 2) if retry else (1,)):  # failures are tried once more at the end
        todo = [(n, p) for n, p in order if state.status(f"{n} {p}") != "done"]
        if not todo:
            break
        log(f"phase 3{label}{'' if attempt == 1 else ' (retrying failures)'}: {len(todo)} experiment runs, "
            f"{EXPERIMENT_LANES} at a time", out)
        with ThreadPoolExecutor(EXPERIMENT_LANES) as pool:
            list(pool.map(lambda j: safe_job(j[0], j[1], sessions, figures, out, state), todo))


def summary(state: State, missing_images: list[str], out: Path, started: datetime) -> str:
    done = {k: v for k, v in state.d.items() if v.get("status") == "done"}
    failed = {k: v for k, v in state.d.items() if v.get("status") != "done"}
    lines = [f"# Overnight run, started {started:%Y-%m-%d %H:%M}, finished {datetime.now():%Y-%m-%d %H:%M}", "",
             f"{len(done)} experiment runs done, {len(failed)} not done; "
             f"image runs missing: {len(missing_images)}.", ""]
    if failed:
        lines += ["## Not done", ""] + [f"- **{k}**: {v.get('status')}: {v.get('error', '')}" for k, v in failed.items()] + [""]
    if missing_images:
        lines += ["## Image runs missing", ""] + [f"- {m}" for m in missing_images] + [""]
    lines += ["## Done", ""] + [f"- {k} ({v.get('minutes')} min): `{v.get('folder')}`" for k, v in done.items()]
    text = "\n".join(lines) + "\n"
    (out / "SUMMARY.md").write_text(text)
    return f"{len(done)} done, {len(failed)} not done, {len(missing_images)} image runs missing"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sessions", nargs="*", type=Path)
    parser.add_argument("--image-lane", choices=list(LANES))
    parser.add_argument("--smoke", action="store_true", help="the given sessions only, into data/overnight/smoke/")
    parser.add_argument("--only", nargs="*", help="these experiments only")
    parser.add_argument("--status", action="store_true")
    a = parser.parse_args()
    from et_core.session import full_sessions

    if a.image_lane:
        return image_lane(a.image_lane, [Path(s) for s in a.sessions])
    name = "smoke" if a.smoke else "run"
    out = DATA / "overnight" / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)
    state = State(out / "state.json")
    if a.status:
        for k, v in state.d.items():
            print(f"{v.get('status'):8} {k:20} {v.get('minutes', '')!s:>6} min  {v.get('folder') or v.get('error', '')}")
        return
    sessions = [s.resolve() for s in a.sessions] if a.sessions else full_sessions(DATA)
    figures = out / "figures" if a.smoke else ROOT / "figures"
    started = datetime.now()
    log(f"=== {name}: {len(sessions)} sessions, pid {os.getpid()}", out)
    images = start_images(sessions, out)
    phase_warm(sessions, out)  # the default image run is there for every session already
    names = a.only or experiment_names()
    chosen = sessions if a.smoke or a.sessions else None
    phase_experiments_once([n for n in names if n not in NEEDS_IMAGE_RUNS], chosen, figures, out, state,
                           " (a: no extra image runs needed)", retry=False)
    log("waiting for the image runs", out)
    missing = finish_images(images, sessions, out)
    phase_experiments_once([n for n in names if n in NEEDS_IMAGE_RUNS], chosen, figures, out, state,
                           " (b: on the extra image runs)", retry=False)
    phase_experiments_once(names, chosen, figures, out, state, " (retry)", retry=False)  # failures once more
    result = summary(state, missing, out, started)
    log(f"=== finished: {result}; {out / 'SUMMARY.md'}", out)
    subprocess.run(["osascript", "-e", f'display notification "{result}" with title "Eye tracker: overnight run"'],
                   check=False)


if __name__ == "__main__":
    main()
