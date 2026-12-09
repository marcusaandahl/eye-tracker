// Shared by both reports (decision 168). About 0.5 page. One sentence per line.
#import "preamble.typ": *
== Way of working <sec:way-of-working> // LOCKED

The project followed a lightweight AI-driven software-engineering process, kept in the repository next to the code.
Each piece of work started as a product requirements document (PRD) and was cut into issues.
Each issue then contained one or more acceptance criteria, and was built test-first, and closed with a commit.

To remove AI-driven technical and cognitive debt, open choices the model had were put as numbered questions, each with a recommended answer, in "grill rounds" with the researcher.
Every answer became a numbered decision, and technical ones an architecture decision record (ADR).
The objective of the "grill rounds" were to remove any assumptions the model might make, and leave the user to maintain full architectural authority, acting much like a technically adept product owner.

A one-line log entry was then recorded each discussion.
Every result worth reporting became a numbered finding, and every experiment is one command that writes its numbers, its figure and a description of how it was made.

By the end of the project there were more than 9 PRDs, 53 issues, 409 decisions, 8 ADRs, 380 automatic tests and 49 findings between both this and the companion project.
The tests include a null test in which a perfect simulated eye runs through the whole pipeline and must come out within near-zero error.

One example traces how a result came about.
On the first 1-2-3~m session the gaze flipped on eight of the nine 2~m targets -- this was named finding F17.
A grill round asked why and what to do -- those were questions Q107--Q109.
The answer from the user was try and lock in place pye3d's eyeball after the warm-up and read the gaze from the ellipse's shape.
This became decision numbered 150 and architectural/technical decision ADR0008.
Issue \#18 was then built test-first with that decision in mind, and an experiment E5 had the purspose of testing it out.
Two weeks later, when pye3d's eyeball proved misplaced again (F37--F38), the same decision was revisited through issues \#45--\#52, which led to the final pipeline.