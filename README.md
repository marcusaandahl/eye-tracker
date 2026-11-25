# eye-tracker


Two MSc projects on gaze-estimation error; see [OVERVIEW.md](OVERVIEW.md).

```sh
brew install eigen@3   # pye3d needs Eigen 3 (docs/adr/0001)
uv sync                # Python 3.13 workspace: packages/{core,real,sim,analysis}
uv run pytest -s       # -s prints the null-test bias
uvx pyright            # type check: should say 0 errors
```

- [docs/guide/](docs/guide/README.md): **start here**: the whole project in pictures
- [docs/components.md](docs/components.md): what each component takes in and gives out
- [docs/null-test.md](docs/null-test.md): the null test and its three cases, explained
- [research/findings.md](research/findings.md): results for the reports

```sh
uv run calibrate-lens --name eye_camera --square-mm <measured>       # issue #2
uv run edit-rig                                                      # issue #12: update calibration/rig.json
uv run record-session --subject S01 --eye right [--skip-rig]         # issue #3
uv run process-session data/sessions/<session>                       # issue #4
uv run simulate-session [--order solo_1m] [--video]                  # issue #9 (#11: --video), then:
uv run process-session data/sim/<session> --no-refraction [--knob kappa=0.5,0]   # issue #10 knobs
uv run null-test                                                     # issue #8: figures/<session>/
uv run view-3d data/sim/<session>                                    # issue #11: figures/<session>/3d_view.html
uv run view-3d data/sessions/<session>                               # real session: the eye as pye3d measured it
uv run explorer [data/sessions/<session>]                            # issues #15-16: live knobs; pick and compare sessions in the page
```
