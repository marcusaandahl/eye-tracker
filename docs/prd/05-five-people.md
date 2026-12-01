# PRD 05 — Recording and processing five people

## Problem
All data so far is from one person (S01). The supervisor: one person is not enough; we need **five**, the researcher and four others.

Other people's time is the bottleneck, so this is planned **last** (decision 158): every experiment (PRDs 06–09) is built and tested on the pilot runs and the simulator first. Recording must never block the reports.

## Solution
**Who:** five people, S01 (the researcher) to S05. Right eye for everyone, no glasses. One participant has a very dark iris: their results are reported pooled and also left out (decision 157).

**How much:** 5–6 full 1-2-3 m sessions per person, in one visit, leaving the chin rest between sessions. Each session fits its own kappa. The repeats give the between-run spread E10 needs (PRD 09).

**How:** the existing `record-session` (full 1-2-3 m run), unchanged:
- **Others:** the researcher changes the boards; the participant stays seated, small movements allowed (only fixation frames are measured).
- **The researcher's own runs:** solo as before, getting up to change boards.
- **The rig stays as it is**: not re-aimed, not re-measured.

**Then:** the batch command from PRD 06 processes every new session with every setting the experiments need, and every experiment is re-run on the real sessions.

**Data handling:** only the researcher's own eye video is shown (report, slides, demo). The others' data is used only in results. Whether that needs paperwork is asked of the supervisor (27 Nov). Videos stay on the researcher's machine and out of git (`data/` is ignored).

## User stories
1. As the researcher, I can record a participant's 5–6 sessions with the existing script, the participant ID in the folder name.
2. As the researcher, I can check a participant's first session right away (tags seen, pupil found, the dark-iris "darker inside" check) before recording the rest.
3. As the researcher, I can process all new sessions in one batch run and re-run every experiment on them.
4. As the researcher, I can see per session whether it is excluded for a recording fault and why (decision 156).

## Implementation decisions
- **No new recording code.** Participant IDs are already in the folder name.
- **Exclusion is fixed before recording** (decision 156): only recording faults exclude a session; method failures are results.
- **Every valid session of the researcher counts as real data** (decision 182): the earlier full runs are used to build the experiments (as pilot data) **and** count among S01's sessions in the results, under the same exclusion rule as everyone else (decision 156).
- **Dark iris check first:** on that participant's first session, check EllSeg and the "darker inside" threshold before recording the rest, so a fixable setting is found while they are still there.

## Testing
- A quick check command on a fresh session: steps complete, tags seen per target, pupil found per target (the existing results.csv counts), shown before the participant leaves.

## Out of scope
- More than five people, left eyes, glasses, other rigs.
- Showing other participants' eye videos.

## Open questions
- ~~Does using other participants' data in results need any paperwork?~~ Asked of the supervisor (27 Nov); he approved the plan without commenting on it. Asked again at the next meeting ([docs/meetings/next.md](../meetings/next.md)).
