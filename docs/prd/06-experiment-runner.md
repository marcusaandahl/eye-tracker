# PRD 06 — Experiment runner: one command, one plot per experiment

## Problem
The supervisor's verdict on 25 Nov: we have built a lot but investigated little. The reports need **experiments**: each with a question, a method, and a result that can be shown.

The data from five people will arrive late, and it depends on other people's time. So the analysis must be finished **before** the data exists: once it arrives, the work is only "record, plot, discuss".

## Solution
A command that runs one experiment over a list of sessions and writes its table and plot:

```sh
uv run experiment E1 data/sessions/*_full        # real sessions
uv run experiment E1 data/sim/*_SIMPEOPLE_*      # simulated test people
```

Every experiment in every PRD (05–09) is a function behind this command. Each one writes into `figures/experiments/<E#>/<date_time>/`: the numbers as CSV, the plot as PNG, and a short `about.md` (the question, the sessions used, the settings).

This PRD also holds the four experiments that need **no new pipeline parts**, only what processing already does:

| # | Experiment | Question | Plot |
|---|---|---|---|
| E1 | Total error | How large is the error, per person, distance and grid position? | error vs distance, one line per person, plus the pooled median; error by grid position |
| E2 | Component swaps | How much does each part contribute? | per switch: change in median error at 1 / 2 / 3 m, with the spread between people and runs |
| E5 | Fixed eyeball | Does fixing the eyeball still matter when nobody moves? | error vs distance for pye3d as is, eyeball fixed, fresh pye3d per board |
| E8 | Parallax | Does "assume 1 m" move the gaze as predicted, and why does the error's size hide it? | signed vertical error, known depth vs assume 1 m, against b × \|1/d − 1/1 m\| |

**Which data for what** (decision 183). Experiments are **built and looked at on the researcher's pilot runs**, which are real data and already count as S01's results (decision 182). **Simulated test people** are for the automatic tests only: a command makes 5 simulated people (S01–S05 style IDs, one marked dark iris), each with its own eyeball position and kappa drawn from the literature's typical ranges (kappa ≈ 5°), and **no errors**: exact ellipses and tag corners. They give the tests a known right answer (≈ 0° at known depth, exactly the predicted parallax for "assume 1 m") and several participants, so per-person grouping, the pooled median and the without-dark-iris split can be tested before anyone else is recorded. They are **never** reported as results (decision 154); errors in simulation belong to E10 and E11 (PRD 09).

## User stories
1. As the researcher, I can run any experiment on any set of sessions with one command, and get its CSV, PNG and `about.md` in a new folder that never overwrites an earlier one.
2. As the researcher, each experiment reports results pooled over everyone **and** without the dark-iris participant (decision 157).
3. As the researcher, I can mark a participant as "dark iris" once, and every experiment knows it.
4. As the researcher, I can make a set of 5 error-free simulated test people with one command, for the automatic tests.
5. As the researcher, I can process every session that is not yet processed, with every setting an experiment needs, in one command that I leave running.
6. As the researcher, each experiment's plot shows people and runs separately, so the spread between people and between one person's runs is visible (decision 159).
7. As the researcher, E5 can run pye3d "fresh per board" as well as "as is" and "fixed".

## Implementation decisions
- **Statistics are descriptive** (decision 159): medians per target after settling (as now), then per run, per person, and pooled. No significance tests with five people.
- **The runner reuses** `track_eye` / `evaluate`, `report_figures` and the explorer's graph code. No second copy of the maths.
- **Batch processing** works out which runs each experiment needs (for E2: one per switch) and runs only the missing ones. Image stages (EllSeg, about 7 min per full session) run once per image setting.
- **Participants** are read from the session folder name (`S01`…`S05`); a small file outside git (`data/participants.json`) holds the "dark iris" mark.
- **Exclusion** (decision 156): a session is left out only for a recording fault (incomplete, target tags missing, no pupil found). Method failures, such as flipped gaze or a wrong eyeball, stay in and are counted as a failure rate. The archived 13:35 and 25 Nov 12:07 runs come back.
- **"Fresh pye3d per board"** is a new processing setting (`--fresh-per-board`), switchable like the others.

## Testing
- On simulated test people with no errors: E1 gives ≈ 0° at known depth; E8 gives exactly the predicted parallax.
- Each experiment writes its three files for any number of sessions, including one.
- The runner never overwrites an earlier result folder.
- The pooled / without-dark-iris split is checked on a hand-made participants file.

## Out of scope
- Recording (PRD 05). Simulated errors (PRD 09), mapping (PRD 08), new detectors and crops (PRD 07).
- Statistical significance tests.

## Open questions
- **Idea (researcher, 1 Dec, not decided):** a combined-switch experiment. Turn on together the parts that each *lower* the error in E2, and compare the combined change with the sum of the single ones, to discuss how they interact. Related to E9 (how methods interact) and OVERVIEW's "a few combined runs check that the errors add up".
