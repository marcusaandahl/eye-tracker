// Shared by both reports: the Typst copy of report/latex/shared/preamble.tex.
// Compile from report/typst/:  typst compile --root . project-a/main.typ
// (--root . lets a report reach ../shared/ for this file, the figures and refs.bib.)

// ---- drafting marks (delete before submission) ----
// Status of a section's material: exists / partly / missing. F-numbers: research/findings.md.
#let done = text(fill: rgb("#228b22"))[[done]]
#let partly = text(fill: orange)[[partly]]
#let missing = text(fill: red)[[missing]]
#let planned = text(fill: rgb("#4169e1"))[[planned]]
#let note(body) = text(fill: gray, size: 0.9em, emph(body))
// Claude's suggestions (9 Dec): keep, edit or remove each one.
#let suggest(body) = text(fill: purple, size: 0.9em)[[Suggestion: #body]]
// Claude's results marks (10 Dec): the text from a #todo down to the next heading holds experiment results that
// Claude writes and overwrites when results change. Leave it to Claude; edit around it, or write a #note to Claude.
#let todo(body) = text(fill: rgb("#d2691e"), size: 0.9em)[[Results, written by Claude: #body]]
// Planned content (13 Dec): one idea per mark, to be written into prose and then removed.
#let idea(body) = text(fill: rgb("#1f6f8b"), size: 0.9em)[[Idea: #body]]

// The page, as in the LaTeX version: A4, 2.5 cm margins, 11 pt, numbered sections.
#let report(title: "", author: "", date: "", body) = {
  set document(title: title, author: author)
  set page(paper: "a4", margin: 2.5cm, numbering: "1")
  set text(size: 11pt, lang: "en")
  set par(justify: true)
  set heading(numbering: "1.1")
  show heading.where(level: 4): it => [#text(weight: "bold", it.body). ]
  show figure.where(kind: table): set figure.caption(position: top)
  set table(stroke: none, inset: (x: 5pt, y: 3pt))
  show table: set text(size: 0.9em)
  align(center)[
    #text(size: 17pt, title)
    #v(1em)
    #text(size: 12pt, author)
    #v(0.5em)
    #text(size: 12pt, date)
  ]
  v(1.5em)
  body
}

// An abstract block, like LaTeX's.
#let abstract(body) = {
  align(center, text(weight: "bold")[Abstract])
  pad(x: 2em, text(size: 0.95em, body))
}
