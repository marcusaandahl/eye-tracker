# eye-tracker

Two MSc projects on **gaze-estimation error** with a head-mounted eye tracker. Both share one rig, one pipeline and one simulator.

- **Project A:** a real pipeline (two IR cameras, a chin rest, AprilTag targets at 1, 2 and 3 m) whose parts can be swapped one at a time. This measures how much error each part adds, giving an error budget.
- **Project B:** research project, a simulator of the same rig. Errors are added to it on purpose to find out what has to be wrong before a simulation is as wrong as the real tracker, and wrong in the same way.

## Setup

```sh
brew install eigen@3   # pye3d needs Eigen 3 (docs/adr/0001)
uv sync                # Python 3.13 uv workspace
uv run pytest -s       # tests; -s prints the null-test bias
uvx pyright            # type check: should say 0 errors
```

## Layout

| Path | What is in it |
|---|---|
| `packages/core/` (`et_core`) | Shared code: session format, rig geometry, lens model, ellipses, eye model and fit, kappa, gaze and angular error, polynomial mapping |
| `packages/real/` (`et_real`) | The real rig: lens calibration, recording, image stages (undistort, EllSeg, glints, simple detectors, AprilTags), quick check, videos |
| `packages/sim/` (`et_sim`) | The simulator: a perfect eye on the same rig, error knobs, simulated people |
| `packages/analysis/` (`et_analysis`) | Experiments (one per question), the explorer, the 3D view, the null test, report figures |
| `tools/` | `make_targets.py` (printable AprilTags and checkerboards, saved to `tools/targets/`), `camview.py` (live camera viewer) |
| `calibration/` | Lens calibrations, the default `rig.json`, tag positions |
| `docs/` | Guide, components, PRDs, ADRs, meeting notes, rig diagram |
| `research/` | Research notes, `findings.md` (the results), `results-summary.md` |
| `report/typst/` | Both reports (`project-a/`, `project-b/`) and the files they share |
| `DECISIONS.md`, `LOG.md` | Project decisions (numbered) and a short log of each discussion |
| `data/`, `figures/` | Recordings and generated output; not in git |

## Commands

Run each one with `uv run <command>` (the two `tools/` scripts as shown); `--help` shows its options.

**Set up the rig (once, or when something moves)**

| Command | What it does |
|---|---|
| `uv run tools/make_targets.py` | Write printable targets to `tools/targets/*.pdf` (print at 100 %, then measure the scale bar) |
| `calibrate-lens --name eye_camera --square-mm <measured>` | Calibrate one camera's lens from live checkerboard views and write `calibration/<camera>.json` |
| `edit-rig` | Check or update the rig measurements in `calibration/rig.json` |
| `uv run tools/camview.py` | Live camera view: fps, sharpness, optional EllSeg and tag overlay |

**Record**

| Command | What it does |
|---|---|
| `record-session --subject S01 --eye right [--skip-rig]` | Guided recording: warm-up, calibration target, then the 1, 2 and 3 m boards. Writes `data/sessions/<date_time>_<subject>_full/` |
| `quick-check data/sessions/<session>` | Check the session before the participant leaves: completeness, usable pupil and tag frames, a verdict. `--all` checks every session |
| `play-session <session>` | Play the eye and scene video side by side |
| `export-session <session>` | Write `side_by_side.mp4`, with gaze once the session is processed |

**Process**

| Command | What it does |
|---|---|
| `process-all` | Run the slow image stages (undistort, EllSeg, tags) on every full session that is missing them. `--also-*` flags add the extra runs that E2–E4 need |
| `process-session <session> [flags]` | Process one session with one setting and write `processed/<run>/` (results and `gaze.mp4`). The flags are explained in [guide page 9](docs/guide/9-switches.md) |

**Results**

| Command | What it does |
|---|---|
| `experiment <name> [sessions] [--pipeline final\|original]` | Run one experiment on every full session and write `figures/experiments/<name>/<date_time>/` (results, figure, about). Names: `CAL`, `E1`–`E11` (with `E7a`–`E7d` and `-pccr` variants), `REMAIN`, `PYE3D`, `SIZES`; a wrong name lists them all |
| `experiment-summary` | Read the newest original and final run of each experiment and write the headline table to `research/results-summary.md` |
| `explorer [session]` | Interactive page: pick sessions, move the error knobs, and see the 3D view and error graphs update |
| `view-3d <session>` | The eye, cameras, targets and gaze rays in 3D, written to `figures/<session>/3d_view.html` |
| `report-figures <session>` | The older per-session figures, written to `figures/<session>/report/` |

**Simulate and check**

| Command | What it does |
|---|---|
| `simulate-session [--order solo_full] [--video]` | Make one perfect simulated session in `data/sim/`. Process it with `process-session data/sim/<session> --no-refraction [--knob kappa=0.5,0]` |
| `simulate-people` | Make five error-free simulated people (`SIM1`–`SIM5`) for the experiment tests |
| `null-test` | Check that a perfect simulated eye gives about 0° error (PASS/FAIL, plus figures) |

Usual order for real data: `record-session` → `quick-check` → `process-all` → `experiment …` → `experiment-summary`.

To build the reports, run this from `report/typst/`: `typst compile --root . project-a/project-report.typ` (and the same for `project-b/research-report.typ`).

## Where to look for more

- [docs/guide/](docs/guide/README.md): **start here**. The whole project in diagrams, about 30 minutes, with a [glossary](docs/guide/glossary.md)
- [docs/components.md](docs/components.md): what each component takes in and gives out
- [docs/null-test.md](docs/null-test.md): the null test and its three cases
- [docs/prd/](docs/prd/README.md) and [GitHub issues](https://github.com/marcusaandahl/eye-tracker/issues): what was planned and built, piece by piece
- [docs/adr/](docs/adr/): technical decisions (coordinate systems, angular error, session format, pipeline, …)
- [DECISIONS.md](DECISIONS.md): every project decision, numbered (the code cites them as "decision N")
- [research/findings.md](research/findings.md): the results (F1–F51), each with the command and output folder that produced it
- [LOG.md](LOG.md): what was discussed and when
