# 0007 — The interactive explorer is a local Python app (Dash)

**Status:** accepted, 2026-11-17 (grill Q81–Q86; DECISIONS 121–126)

## Context
The simulator should be explored visually: run a simulation, see it in a web page (3D view, eye camera, error graphs), and move knobs that change the gaze and the error graphs in place, without overwriting any data (PRD 04, "Direction"). pye3d is Python with a C++ core, so it can't run inside a web page.

## Options
- **Static HTML with results calculated in advance** for a grid of knob values: one file, shareable, but only the pre-computed values, and every new knob multiplies the grid.
- **Static HTML with the after-pye3d maths rewritten in JavaScript:** live and shareable, but the maths would exist twice and could drift apart from `et_core`.
- **A local Python app** that calls `et_core` when a slider moves: live, one copy of the maths, but it needs Python running and is not a single file.

## Decision
A local **Dash** app (`uv run explorer`, opens in the browser). Dash is plotly's app framework, so the 3D view and graphs we already build (issue #11) carry over. Sliders call the same `et_core` code as `process-session`.

- **Knobs after pye3d** (eyeball-centre offset, kappa error, before/after the kappa fit, rig measurement errors) reuse pye3d's saved output and update in well under a second.
- **Knobs before pye3d** (ellipse noise, where the simulated eye sits) re-run the simulation and pye3d (~2–5 s) with a "working" indicator; they come after v1.
- **Read-only:** the explorer never writes into a session folder. "Save snapshot" writes the knob values (JSON) and the graphs (PNG) to a new folder `figures/<session>/explorer/<date_time>/`.
- The same knobs are available as `process-session --knob ...` for batch runs, through the same code.

## Consequences
- Not a single shareable file: report figures come from snapshots and the plotly PNG export.
- The gaze stage must be split so that everything after pye3d can run in memory, quickly and repeatedly, from saved pye3d output.
- Real sessions open in the same app: the knobs then show how sensitive a real result is (e.g. the rig 5 mm off), and simulated curves can be overlaid on real ones.

## As built (issue #15, DECISIONS 128–131)
- `et_analysis.explorer.explorer_figures(track, knobs, overlay)` makes all four figures in memory; Dash only wires the sliders to it. A knob move takes about 0.45 s on a full simulated session and 0.65 s on the real 13 Nov session.
- PNGs are saved with kaleido (headless Chrome). MathJax is switched off, and one kaleido Chrome is kept running and restarted if its first page load races (a kaleido 1.5 bug).
- Sessions are picked in the page (issue #16, DECISIONS 133–134): any real or simulated session can be compared, and the knobs apply to all of them; `--overlay` is gone.
