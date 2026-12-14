// Condensed version of way-of-working.typ (researcher, 10 Dec): the same content, slightly shorter. Included in project-a/project-report.typ (13 Dec). Counts as of 13 Dec.
// Shares the label <sec:way-of-working>, so it can replace the original but not sit next to it. One sentence per line.
#import "preamble.typ": *
== Way of working <sec:way-of-working>

The project followed a lightweight, AI-driven software-engineering process, kept in the repository next to the code.
Each piece of work started as a product requirements document (PRD), was cut into issues with acceptance criteria, built test-first, and closed with a commit.

To avoid AI-driven technical and cognitive debt, the model's open choices were put to the author as numbered questions, each with a recommended answer, in what was called "grill rounds".
This removed the model's assumptions and left the author with full architectural authority, much like a technically adept product owner.
Every answer became a numbered decision, and technical ones an architecture decision record (ADR).

Each discussion was logged in one line, every result worth reporting became a numbered finding, and every decision was noted for.
By the end, the two projects together had 10 PRDs, 52 issues, 429 decisions, 8 ADRs, 416 automatic tests and 51 findings.

As an example of the workflow, on the first 1-2-3~m recording session, the gaze flipped on eight of the nine 2~m targets. This was then recorded as finding F17.
A grill round then asked why, and what to do (questions Q107--Q109).
The answer and decision was to lock pye3d's eyeball in place after the warm-up (decision 150, ADR 0008).
Issue \#18 was then created and built this test-first.
Two weeks later, when pye3d's eyeball proved misplaced again (F37--F38), the decision was revisited through issues \#45--\#52, which led to the final pipeline.
