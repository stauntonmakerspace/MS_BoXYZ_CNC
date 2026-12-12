// BoXZY user manual: all docs/*.md chapters in one PDF.
// Build with `make manual`. Chapters are converted by pandoc (manual/docs.lua)
// into build/manual/, and the chapter order lives in the Makefile (MANUAL_CHAPTERS).

#let accent = rgb("#c8102e")
#let ink = rgb("#1d1d1f")
#let muted = rgb("#6e6e73")
#let rule = rgb("#d2d2d7")

#import "lib.typ": photos

#set document(title: "BoXZY User Manual", author: "BoXZY community")
#set text(font: ("Helvetica Neue", "Helvetica", "Arial"), size: 9.5pt, fill: ink)
#set par(leading: 0.6em, spacing: 0.9em)
#show raw: set text(font: ("Menlo", "DejaVu Sans Mono"), size: 0.92em)
#show link: it => if type(it.dest) == str { text(fill: accent, it) } else { it }
// Markdown tables (pandoc wraps them in a centered figure).
#show figure.where(kind: table): set align(left)
#set table(
  stroke: (x, y) => (bottom: 0.4pt + rule, top: if y == 0 { 0.8pt + rule }),
  inset: (x: 5pt, y: 4pt),
  fill: (x, y) => if y == 0 { rgb("#f2f2f4") },
)
#show table: set align(left)
#show table.cell.where(y: 0): set text(weight: "bold")
#show table.hline: none
#set list(spacing: 0.75em, marker: (text(fill: accent, sym.bullet), text(fill: muted, sym.dash.en)))

// Chapter (H1) and step (H2) headings.
#set heading(numbering: (..n) => if n.pos().len() == 1 { str(n.pos().first()) })
#show heading.where(level: 1): it => {
  pagebreak(weak: true)
  v(0.4in)
  block(below: 18pt, {
    if it.outlined {
      text(size: 11pt, fill: accent, weight: "bold")[Chapter #counter(heading).display("1")]
    }
    v(-4pt)
    text(size: 22pt, weight: "bold", it.body)
    v(-8pt)
    line(length: 100%, stroke: 1.5pt + accent)
  })
}
#show heading.where(level: 2): it => block(above: 16pt, below: 8pt, sticky: true, {
  text(size: 11.5pt, weight: "bold", it.body)
  v(-6pt)
  line(length: 100%, stroke: 0.5pt + rule)
})
#show heading.where(level: 3): set text(size: 10pt)

// --- Cover --------------------------------------------------------------------------
#page(margin: 0.75in, {
  v(0.6in)
  text(size: 40pt, weight: "black", tracking: -0.5pt)[BoXZY]
  linebreak()
  text(size: 18pt, fill: muted)[User Manual]
  v(-4pt)
  line(length: 100%, stroke: 2.5pt + accent)
  v(0.25in)
  image("/docs/images/Unboxing_part5-1.jpg", width: 100%)
  v(1fr)
  set text(size: 8.5pt, fill: muted)
  [*Unofficial.* This guide was recovered from the web.archive.org copy of the
  original wiki at boxzy.dozuki.com, which has been shut down. It is incomplete,
  because not all of the wiki was archived, and it may be out of date. *Use at your
  own risk.* Not affiliated with KinetiGear LLC; all material is copyright
  KinetiGear LLC.

  Compiled #datetime.today().display("[year]-[month]-[day]") from
  #link("https://github.com/mwasilew/boxzy")[github.com/mwasilew/boxzy].]
})

// --- Body ---------------------------------------------------------------------------
#set page(
  paper: "us-letter",
  margin: (x: 0.8in, top: 0.9in, bottom: 0.8in),
  header: context {
    let here-page = here().page()
    // No header on a chapter's opening page.
    if query(heading.where(level: 1)).any(h => h.location().page() == here-page) { return }
    let prev = query(heading.where(level: 1).before(here()))
    set text(size: 7.5pt, fill: muted)
    grid(columns: (1fr, auto),
      [*BoXZY* User Manual],
      if prev.len() > 0 { prev.last().body },
    )
    v(-4pt)
    line(length: 100%, stroke: 0.5pt + rule)
  },
  footer: context {
    set text(size: 7.5pt, fill: muted)
    align(center, counter(page).display("1"))
  },
)
#counter(page).update(1)

#outline(title: [Contents], depth: 1, indent: auto)

#include "../build/manual/chapters.typ"
