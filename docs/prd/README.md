# PRDs

| # | PRD | Depends on |
|---|---|---|
| 01 | [Shared core](01-shared-core.md) | — |
| 02 | [Rig, calibration & recording](02-rig-capture.md) | 01 (types, rig config) |
| 03 | [Real pipeline A–Z](03-real-pipeline.md) | 01, 02 |
| 04 | [Simulator v1 + first error injection](04-simulator-v1.md) | 01 (and 03 for comparison) |
| 05 | Live gaze view during recording, after kappa is measured (not written yet) | 02, 03 |

```
01 shared core ──┬──> 02 rig & recording ──> 03 real pipeline ──┬──> 05 live gaze view
                 │                                              │
                 └──────────────────────────────────────────────┴──> 04 simulator v1
```

Later PRDs, not written yet: EllSeg error model (OpenEDS + artificial occlusion), simulator v2 (corneal refraction), step ③ methods in simulation, error budget + combined runs.
