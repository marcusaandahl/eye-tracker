# PRDs

| # | PRD | Experiments | Depends on |
|---|---|---|---|
| 01 | [Shared core](01-shared-core.md) | | — |
| 02 | [Rig, calibration & recording](02-rig-capture.md) | | 01 |
| 03 | [Real pipeline A–Z](03-real-pipeline.md) | | 01, 02 |
| 04 | [Simulator v1 + first error injection](04-simulator-v1.md) | | 01, 03 |
| 05 | [Recording and processing five people](05-five-people.md) | data for all | 06 (batch processing) |
| 06 | [Experiment runner](06-experiment-runner.md) | E1, E2, E5, E8 | 03, 04 |
| 07 | [Finding the eye: glint crop, a simple detector, pye3d on the video](07-finding-the-eye.md) | E3, E4, E9 | 06, 08 (for E9) |
| 08 | [Calibration and mapping: kappa from more targets, polynomial, PCCR](08-calibration-and-mapping.md) | E6, E7 | 06, 07 (glints, for PCCR) |
| 09 | [The error budget in simulation](09-simulated-error-budget.md) | E10, E11 | 06 |

Experiment numbers follow the plan approved by the supervisor ([docs/meetings/2026-11-27-plan.md](../meetings/2026-11-27-plan.md)): E1–E9 Project A, E10–E11 Project B.

**Build order** (decision 158): 06 → 09 → 08 → 07 → 05. Everything before 05 is built and tested on the pilot runs and simulated test people, so recording five people never blocks the reports.

Every PRD here is written. Anything not in one is future work (OVERVIEW).
