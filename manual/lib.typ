// Helpers used by the pandoc-generated chapters (imported by each fragment).

#let rule = rgb("#d2d2d7")

// A run of step photos laid out in a row.
#let photos(..paths) = {
  let ps = paths.pos()
  let n = calc.min(ps.len(), 3)
  block(breakable: false, above: 8pt, below: 10pt, align(center,
    grid(
      columns: if ps.len() == 1 { (62%,) } else { (1fr,) * n },
      gutter: 6pt,
      ..ps.map(p => if p == none {
        box(width: 100%, height: 1.6in, fill: luma(245), stroke: 0.5pt + rule,
          align(center + horizon, text(size: 8pt, fill: luma(140))[Image not archived]))
      } else {
        box(stroke: 0.5pt + rule, image(p, width: 100%))
      }),
    )))
}
