"""Guided recording of a solo session (issues #3, #6): the 1, 2 and 3 m boards.

    uv run record-session --subject S01 --eye right [--skip-rig] [--only-1m]
    uv run edit-rig                 (only update calibration/rig.json, no recording)

Uses the calibration files: calibration/eye_camera.json, scene_camera.json (lens),
rig.json (default rig, the template for each session) and tags.json (tag sizes
measured on the prints; tag distance scales with size). All are copied into the
session folder.

Default run: warm-up, calibration target, 1 m grid; then for the 2 m and 3 m boards:
get up and set the board up, sit back, Space (once a tag of that board is seen),
a 10 s warm-up and its grid (DECISIONS 147-149). --only-1m stops after the 1 m grid.

1. Creates data/sessions/<YYYY-MM-DD_HHMMSS>_<subject>_full/ (_solo1m with --only-1m), opens the default rig
   file calibration/rig.json in a text editor: check or update it, save, and press
   Enter in the terminal. It's then copied into the session (DECISIONS 89, 96).
   --skip-rig uses the default rig unedited (only if nothing on the rig has moved).
2. Opens both cameras (0 = eye, 1 = scene) and the preview window. Click the
   window so it gets the keys. Instructions are spoken and shown.
     Space = I'm looking at the target, record it     Enter = repeat the instruction
     q / Esc = stop (what was recorded is kept)
3. Saves everything and prints a check, then returns at once: the next recording can start right away. The quick
   check and side_by_side.mp4 run in the background, one session at a time, paused while a recording runs; the
   result is written to quick_check.txt, shown as a notification and spoken (issue #54).
   uv run quick-check --status shows the queue; uv run play-session <folder> plays a session back.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np
from et_core.lens import LensCalibration
from et_core.named_types import Camera, Image, SessionInfo
from et_core.protocol import Step, solo_1m_protocol, solo_protocol
from et_core.rig import CONVENTIONS, Rig
from et_core.session import CAMERAS, load_session
from et_core.tag_geometry import TagSizes

from et_real.display import side_by_side
from et_real.calibrate_lens import open_full_resolution
from et_real.background import enqueue, ensure_worker, recording
from et_real.guide import Guide
from et_real.session import SessionWriter, check_session, frames
from et_real.tags import detect_tags

REPO = Path(__file__).resolve().parents[4]
SESSIONS = REPO / "data" / "sessions"
RIG_TEMPLATE = REPO / "calibration" / "rig.json"  # default rig, the template for each session (DECISIONS 96)
TAG_SIZES = REPO / "calibration" / "tags.json"  # measured tag sizes (DECISIONS 96)
CAMERA_INDEX: dict[Camera, int] = {"eye": 0, "scene": 1}  # DECISIONS 80
# Recorded smaller than calibrated: lossless 1080p saves at only ~12 fps (DECISIONS 141).
# The C525's 720p is its 1080p view scaled by 2/3, so the lens is scaled to match.
RECORD_RESOLUTION: dict[Camera, tuple[int, int] | None] = {"eye": None, "scene": (1280, 720)}  # None = full resolution
TICK_SOUND = "/System/Library/Sounds/Tink.aiff"


class CameraThread(threading.Thread):
    """Reads one camera as fast as it delivers, stamps each frame on arrival
    and hands it to the writer (DECISIONS 88). Keeps the latest frame for the preview."""

    def __init__(self, name: Camera, writer: SessionWriter) -> None:
        super().__init__(daemon=True)
        self.name_: Camera = name
        self.writer = writer
        self.cap, self.resolution = open_camera(CAMERA_INDEX[name], RECORD_RESOLUTION[name])
        self.latest: np.ndarray | None = None
        self.lock = threading.Lock()
        self.stop = threading.Event()

    def run(self) -> None:
        while not self.stop.is_set():
            ok, frame = self.cap.read()
            t = time.monotonic()
            if not ok:
                continue
            self.writer.add_frame(self.name_, frame, t)
            with self.lock:
                self.latest = frame

    def frame(self) -> Image | None:
        with self.lock:
            return None if self.latest is None else self.latest.copy()

    def close(self) -> None:
        self.stop.set()
        self.join(timeout=2)
        self.cap.release()


def open_camera(index: int, size: tuple[int, int] | None) -> tuple[cv2.VideoCapture, tuple[int, int]]:
    """At `size`, or at full resolution if None. Refuses a camera that delivers
    another size: the session's lens values must match the video."""
    if size is None:
        return open_full_resolution(index)
    cap = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
    ok, frame = cap.read()
    if not ok or frame is None or (frame.shape[1], frame.shape[0]) != tuple(size):
        got = "no frame" if frame is None else f"{frame.shape[1]}x{frame.shape[0]}"
        cap.release()
        raise SystemExit(f"Camera {index} gave {got}, not {size[0]}x{size[1]}.")
    return cap, (int(size[0]), int(size[1]))


def recording_lens(lens: LensCalibration, cam: Camera) -> LensCalibration:
    """The lens values for the video as recorded (scaled when recorded smaller, DECISIONS 141)."""
    size = RECORD_RESOLUTION[cam]
    return lens if size is None or tuple(size) == tuple(lens.resolution) else lens.scaled_to(size)


class Voice:
    """Speaks instructions (macOS `say`) and plays the tick."""

    def __init__(self) -> None:
        self._proc: subprocess.Popen[bytes] | None = None

    def say(self, text: str) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()  # newest instruction wins
        self._proc = subprocess.Popen(["say", text])

    @staticmethod
    def tick() -> None:
        subprocess.Popen(["afplay", TICK_SOUND])


def _validated(path: Path) -> Rig:
    rig = Rig.load(path)
    values = [*rig.scene_pivot_from_eye_pivot_mm, rig.eye_camera_tilt_deg, rig.scene_camera_tilt_deg,
              *rig.eye_pivot_to_lens_tip_mm, *rig.scene_pivot_to_lens_tip_mm]
    if any(v is None for v in values):
        raise ValueError("some values are still empty (null)")
    print(f"  scene tilt axis at {rig.scene_pivot_from_eye_pivot_mm} mm from the eye tilt axis (level rig "
          f"frame); tilts: eye {rig.eye_camera_tilt_deg:+g}°, scene {rig.scene_camera_tilt_deg:+g}° (up = positive)")
    if rig.eye_camera_tilt_deg < rig.scene_camera_tilt_deg:
        print("  NOTE: the eye camera is tilted up less than the scene camera. In rig v1 the eye camera "
              "looks up ~40° and the scene camera ~0 to -10°: are the tilts swapped?")
    return rig


def edit_rig_file(template: Path = RIG_TEMPLATE) -> Rig:
    """Open the default rig file in a text editor (creating it with empty values if
    missing), wait for Enter, and ask again until it is valid (DECISIONS 96, 115)."""
    template = Path(template)
    if not template.exists():
        template.parent.mkdir(parents=True, exist_ok=True)
        template.write_text(json.dumps({
            "_conventions": CONVENTIONS, "scene_pivot_from_eye_pivot_mm": [None, None, None],
            "eye_camera_tilt_deg": None, "scene_camera_tilt_deg": None,
            "eye_pivot_to_lens_tip_mm": [None, None, None], "scene_pivot_to_lens_tip_mm": [None, None, None],
            "notes": ""}, indent=2))
    subprocess.run(["open", "-t", str(template)], check=False)  # open in the default text editor
    shown = template.relative_to(REPO) if template.is_relative_to(REPO) else template
    while True:
        input(f"\nDefault rig file:\n  {shown}\nCheck or update it (re-measure if anything moved), "
              "SAVE it, then press Enter here... ")
        try:
            return _validated(template)
        except Exception as e:  # noqa: BLE001 - any problem: show it and ask again
            print(f"  rig.json is not valid yet: {e}")


def edit_rig_main() -> None:
    """`uv run edit-rig`: update the default rig file without recording (#12)."""
    argparse.ArgumentParser(description=edit_rig_main.__doc__).parse_args()
    edit_rig_file()
    print(f"saved {RIG_TEMPLATE}; record-session copies it into each session")


def prepare_rig_file(folder: Path, template: Path = RIG_TEMPLATE, skip: bool = False) -> Rig:
    """The default rig file (calibration/rig.json) is the template for every session
    (DECISIONS 96). Normally it is opened in a text editor; when it's saved and Enter is
    pressed it's checked and copied into the session. --skip-rig copies it unedited."""
    template = Path(template)
    if skip:
        if not template.exists():
            raise SystemExit(f"--skip-rig: no default rig file at {template}; run without --skip-rig to create it.")
        try:
            print(f"\nRig: {template.name} used unedited (--skip-rig):")
            rig = _validated(template)
        except ValueError as e:
            raise SystemExit(f"--skip-rig: {template} is not usable ({e}); run without --skip-rig.") from e
    else:
        rig = edit_rig_file(template)
    rig.save(folder / "rig.json")
    return rig


def put_lines(img: Image, lines: list[str], y0: int = 22) -> None:
    for i, text in enumerate(lines):
        y = y0 + 22 * i
        cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4)
        cv2.putText(img, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1)


def wrap(text: str, width: int = 95) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        if len(line) + len(word) + 1 > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line]


def run_protocol(only_1m: bool) -> tuple[str, str, list[Step]]:
    """(protocol name in session.json, folder suffix, steps): 1-2-3 m unless only_1m."""
    return ("solo_1m", "solo1m", solo_1m_protocol()) if only_1m else ("solo_full", "full", solo_protocol())


def record(subject: str, eye: str, skip_rig: bool = False, only_1m: bool = False) -> Path:
    protocol, suffix, steps = run_protocol(only_1m)
    lenses: dict[Camera, LensCalibration] = {}
    for cam in CAMERAS:
        path = REPO / "calibration" / f"{cam}_camera.json"
        if not path.exists():
            raise SystemExit(f"No lens calibration at {path.relative_to(REPO)}: run calibrate-lens first.")
        lenses[cam] = recording_lens(LensCalibration.load(path), cam)
    if not TAG_SIZES.exists():
        raise SystemExit(f"No tag sizes file at {TAG_SIZES.relative_to(REPO)}: measure the printed tags first.")
    tag_sizes = TagSizes.load(TAG_SIZES)
    missing = [s.target.tag_id for s in steps if s.target and s.target.tag_id not in
               {i for p in tag_sizes.prints for i in p.ids}]
    if missing:
        raise SystemExit(f"Tags {sorted(set(missing))} are not in {TAG_SIZES.relative_to(REPO)}.")

    started = datetime.now()
    folder = SESSIONS / f"{started:%Y-%m-%d_%H%M%S}_{subject}_{suffix}"
    info: SessionInfo = {"subject": subject, "eye": eye, "protocol": protocol, "started": started.isoformat(timespec="seconds"),
            "clock": "time.monotonic() seconds, same for frames and segments"}
    with SessionWriter(folder, info) as writer:
        rig = prepare_rig_file(folder, skip=skip_rig)
        writer.save_setup(rig, eye_lens=lenses["eye"], scene_lens=lenses["scene"], tag_sizes=tag_sizes)
        cams = {name: CameraThread(name, writer) for name in CAMERAS}
        for c in cams.values():
            c.start()
        guide, voice = Guide(steps), Voice()
        events = guide.start()
        stopped = False
        try:
            while not guide.done:
                for kind, text in events:
                    if kind == "say" and text is not None:
                        voice.say(text)
                    elif kind == "tick":
                        voice.tick()
                eye_img, scene_img = cams["eye"].frame(), cams["scene"].frame()
                if eye_img is None or scene_img is None:
                    events = []
                    cv2.waitKey(10)
                    continue
                expected = guide.current.expected_tags
                tags = detect_tags(cv2.cvtColor(scene_img, cv2.COLOR_BGR2GRAY))
                seen_now = bool(expected & tags.keys())
                for tid, corners in tags.items():
                    colour = (0, 255, 0) if tid in expected else (0, 140, 255)
                    cv2.polylines(scene_img, [corners.astype(np.int32)], True, colour, 2)
                    cv2.putText(scene_img, str(tid), tuple(corners[0].astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                                colour, 2)
                shown = side_by_side(eye_img, scene_img)
                change = guide.current.board_change_m
                status = ("RECORDING - keep looking" if guide.holding else
                          "Space when back in the chin rest" if change is not None else "Space when looking at the dot")
                what = (f"{change:g} m board" if change is not None else
                        f"tag {next(iter(expected))}" if expected else None)
                seen = "" if what is None else f"   {what}: {'seen' if seen_now else 'NOT SEEN'}"
                put_lines(shown, [f"step {guide.index + 1}/{len(steps)}   {status}{seen}",
                                  *wrap(guide.current.text), "Space record   Enter repeat   q stop"])
                cv2.imshow("record-session", shown)
                key = cv2.waitKey(1) & 0xFF
                now = time.monotonic()
                events = []
                if key in (ord("q"), 27):
                    stopped = True
                    break
                if key == ord(" "):
                    events += guide.on_space(now, tag_seen=seen_now)
                elif key in (13, 10):
                    events += guide.on_enter()
                events += guide.tick(now)
            for kind, text in events:  # the last tick / "done"
                if kind == "tick":
                    voice.tick()
            if not stopped:
                voice.say("Done. Thank you.")
        finally:
            for c in cams.values():
                c.close()
            cv2.destroyAllWindows()
            writer.save_segments(guide.segments)
            if stopped:
                info["stopped_early_at_step"] = guide.index
                (folder / "session.json").write_text(json.dumps(info, indent=2))
    return folder


def print_check(folder: Path) -> None:
    report = check_session(load_session(folder))
    print(f"\nSession {folder.relative_to(REPO) if folder.is_relative_to(REPO) else folder}")
    for cam in CAMERAS:
        print(f"  {cam:5s}: {report.frames[cam]} frames, {report.fps[cam]:.1f} fps, "
              f"largest gap {report.largest_gap_s[cam]:.2f} s, frames per step {report.frames_per_segment[cam]}")
    print("  " + ("no warnings" if not report.warnings else "WARNINGS:\n    - " + "\n    - ".join(report.warnings)))


def play(folder: Path) -> None:
    """Both videos side by side in recorded time, with the step that was being recorded."""
    s = load_session(folder)
    streams: dict[Camera, Iterator[Image]] = {cam: frames(s, cam) for cam in CAMERAS}
    current: dict[Camera, Image] = {}
    for cam in CAMERAS:
        img = next(streams[cam], None)
        if img is None:
            raise SystemExit(f"{folder}: the {cam} video has no frames")
        current[cam] = img
    idx: dict[Camera, int] = {cam: 0 for cam in CAMERAS}
    t0 = min(s.timestamps["eye"][0], s.timestamps["scene"][0])
    t_end = max(s.timestamps["eye"][-1], s.timestamps["scene"][-1])
    paused, t, wall = False, t0, time.monotonic()
    while t <= t_end:
        for cam in streams:  # advance each camera to the latest frame at time t
            ts = s.timestamps[cam]
            while idx[cam] + 1 < len(ts) and ts[idx[cam] + 1] <= t:
                idx[cam] += 1
                current[cam] = next(streams[cam], current[cam])
        seg = next((g for g in s.segments if g.start <= t < g.end), None)
        label = "between steps" if seg is None else (
            "warm-up" if seg.tag_id is None else
            f"tag {seg.tag_id}{' (calibration)' if seg.is_calibration else ''}, grid {seg.grid_pos}, {seg.distance_m:g} m")
        shown = side_by_side(current["eye"], current["scene"])
        put_lines(shown, [f"t = {t - t0:6.2f} s   {label}", "Space pause   q quit"])
        cv2.imshow("play-session", shown)
        key = cv2.waitKey(15) & 0xFF
        if key in (ord("q"), 27):
            break
        if key == ord(" "):
            paused = not paused
        now = time.monotonic()
        if not paused:
            t += now - wall
        wall = now
    cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--subject", required=True, help="subject ID, e.g. S01")
    parser.add_argument("--eye", required=True, choices=["left", "right"], help="the recorded (dominant) eye")
    parser.add_argument("--skip-rig", action="store_true",
                        help="use the default rig (calibration/rig.json) unedited: no editor, no waiting")
    parser.add_argument("--only-1m", action="store_true",
                        help="only the 1 m board (warm-up, calibration target, 9 targets); default is 1, 2 and 3 m")
    args = parser.parse_args()
    data = Path("data")
    with recording(data):  # background checks pause while recording (decision 411)
        folder = record(args.subject, args.eye, args.skip_rig, args.only_1m)
    print_check(folder)
    enqueue(folder, data)
    ensure_worker(data)
    print("  queued: the quick check and side_by_side.mp4 run in the background (uv run quick-check --status);"
          " you can start the next recording now")


def play_main() -> None:
    parser = argparse.ArgumentParser(description="Check and play back a recorded session.")
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print_check(args.folder)
    play(args.folder)


if __name__ == "__main__":
    main()
