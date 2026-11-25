# The project in pictures

Start here. Each page is mostly diagrams; read them in order, about 30 minutes in all.

| # | Page | What you get from it |
|---|---|---|
| 1 | [The idea](1-the-idea.md) | What the two projects ask and what "error" means |
| 2 | [The rig](2-the-rig.md) | The hardware, the coordinate frames, kappa and parallax |
| 3 | [A recording](3-a-recording.md) | What happens in a session, and what lands on disk |
| 4 | [Processing](4-processing.md) | From two videos to one error per target, step by step |
| 5 | [The code](5-the-code.md) | Which package and file does what, and which command runs it |
| 6 | [Simulator and analysis](6-simulator-and-analysis.md) | The virtual rig, the knobs, the explorer and the report figures |
| 7 | [Results so far](7-results-so-far.md) | What the real recordings show, and what is still open |
| 8 | [The code, step by step](8-code-step-by-step.md) | The real code of each step, following one frame from camera to error |
| 9 | [The switches](9-switches.md) | Every `process-session` flag: which part it swaps, and what it did to a real run (Project A) |
| – | [Glossary](glossary.md) | Every term in one line |

## The whole project on one picture

```mermaid
flowchart LR
    subgraph REAL["Real world (et_real)"]
        REC["record-session<br/>subject looks at 27 targets"] --> SES[("session folder<br/>eye.mkv · scene.mkv<br/>segments.csv · rig.json")]
        SES --> IMG["image stages<br/>pupil ellipse per eye frame (EllSeg)<br/>tag corners per scene frame (AprilTag)"]
    end
    subgraph SIM["Simulator (et_sim)"]
        SIMREC["simulate-session<br/>a perfect eye, the same rig"] --> SIMSES[("sim session<br/>exact ellipses + tags<br/>truth.csv")]
    end
    IMG --> GAZE
    SIMSES --> GAZE
    subgraph CORE["Shared core (et_core)"]
        GAZE["gaze stage<br/>pye3d eye model → kappa →<br/>gaze point → error"]
    end
    GAZE --> OUT[("results.csv<br/>one error per target")]
    OUT --> ANA["analysis (et_analysis)<br/>explorer · report figures · 3D view"]
```

**In one sentence:** a camera films the eye and another films what the eye looks at; the code works out where the eye looks, compares that with where it really looked (a tag with a dot), and reports the difference in degrees. The simulator does the same with a perfect virtual eye, so errors can be switched on one at a time.
