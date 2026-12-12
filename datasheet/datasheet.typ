// BoXZY datasheet. Build with `make datasheet` (needs --root at repo top).
// Facts come from specs.toml and the firmware source; this file is layout only.

#let spec = toml("specs.toml")
#let meta = spec.meta

// --- Firmware value lookup ---------------------------------------------------
#let fw-src = (
  read("../firmware/BoXZY/Configuration.h"),
  read("../firmware/BoXZY/Repetier.h"),
).join("\n")

#let fw(name) = {
  let m = fw-src.match(regex("(?m)^\s*#define\s+" + name + "\s+(\"[^\"]*\"|\S+)"))
  assert(m != none, message: "datasheet: #define " + name + " not found in firmware")
  m.captures.at(0).trim("\"")
}

// Replace {NAME} with the firmware #define value.
#let expand(s) = s.replace(regex("\{([A-Z0-9_]+)\}"), m => fw(m.captures.at(0)))

// Inline `code` in values renders as raw text.
#let val(s) = eval(expand(s), mode: "markup")

// --- Source references ---------------------------------------------------------
#let src-keys = spec.sources.keys()
#let ref-no(key) = {
  assert(key in src-keys, message: "datasheet: unknown source '" + key + "'")
  src-keys.position(k => k == key) + 1
}
#let ref-mark(n) = box(baseline: -0.35em, text(size: 5.8pt, fill: rgb("#6e6e73"), str(n)))

// --- Style ------------------------------------------------------------------------
#let accent = rgb("#c8102e")
#let ink = rgb("#1d1d1f")
#let muted = rgb("#6e6e73")
#let rule = rgb("#d2d2d7")
#let band = rgb("#f2f2f4")

#set document(
  title: meta.title + " datasheet",
  author: "BoXZY community",
  keywords: ("BoXZY", "CNC", "laser", "3D printer", "datasheet"),
)
#set text(font: ("Helvetica Neue", "Helvetica", "Arial"), size: 8.2pt, fill: ink)
#set par(justify: false, leading: 0.5em)
#show raw: set text(font: ("Menlo", "DejaVu Sans Mono"), size: 0.95em)

#set page(
  paper: "us-letter",
  margin: (x: 0.6in, top: 0.85in, bottom: 0.7in),
  header: context {
    if counter(page).get().first() > 1 {
      set text(size: 7.5pt, fill: muted)
      grid(columns: (1fr, auto),
        [*#meta.title* #h(0.4em) Datasheet],
        [Rev #meta.revision · #meta.status],
      )
      v(-4pt)
      line(length: 100%, stroke: 0.5pt + rule)
    }
  },
  footer: context {
    set text(size: 7pt, fill: muted)
    line(length: 100%, stroke: 0.5pt + rule)
    v(-4pt)
    grid(columns: (1fr, auto),
      [Not affiliated with #meta.manufacturer. Values are compiled from the sources listed; verify before relying on them.],
      [#counter(page).display("1 / 1", both: true)],
    )
  },
)

#show figure.caption: it => it.body
#set figure(gap: 4pt)

#let section(title) = {
  v(6pt)
  block(below: 5pt, {
    text(size: 10.5pt, weight: "bold", fill: accent, upper(title))
    v(-7pt)
    line(length: 100%, stroke: 1pt + accent)
  })
}

#let spec-table(group) = block(breakable: false, below: 7pt, {
  text(weight: "bold", size: 9pt, group.name)
  v(-4pt)
  table(
    columns: (35%, 1fr, auto),
    stroke: (x, y) => (bottom: 0.4pt + rule),
    inset: (x: 3pt, y: 2.6pt),
    fill: (x, y) => if calc.odd(y) { band },
    ..group.rows.map(r => (
      text(fill: muted, r.k),
      val(r.v),
      ref-mark(ref-no(r.src)),
    )).flatten()
  )
})

// --- Page 1 -------------------------------------------------------------------------
#block(width: 100%, inset: (y: 2pt), {
  grid(columns: (1fr, auto), align: (left + bottom, right + bottom),
    {
      text(size: 30pt, weight: "black", tracking: -0.5pt, meta.title)
      h(8pt)
      text(size: 12pt, fill: muted, "Datasheet")
      linebreak()
      text(size: 10.5pt, meta.subtitle)
    },
    text(size: 7.5pt, fill: muted, align(right)[
      Rev #meta.revision \
      #datetime.today().display("[year]-[month]-[day]") \
      Firmware #fw("REPETIER_VERSION") (build 3019)
    ]),
  )
  v(-2pt)
  line(length: 100%, stroke: 2pt + accent)
})

#grid(columns: (1.25fr, 1fr), gutter: 14pt,
  {
    section("Overview")
    [BoXZY is a desktop fabrication machine from #meta.manufacturer that
    shares one rigid aluminium gantry between three interchangeable attachment
    heads: a router for CNC milling, a diode laser for engraving, and an
    extruder for 3D printing. Heads slide into a clamped attachment mount, and the
    controller works out which head is fitted from its sensor input.]
    section("Key features")
    set list(marker: text(fill: accent, sym.square.filled), spacing: 5pt)
    for f in meta.features [- #val(f)]
  },
  {
    v(8pt)
    figure(
      image("../docs/images/Unboxing_part5-1.jpg", width: 100%, height: 2.25in, fit: "cover"),
      caption: text(size: 7pt, fill: muted)[BoXZY with the laser head fitted.],
    )
  },
)

#section("Specifications")
#columns(2, gutter: 14pt, {
  for g in spec.group { spec-table(g) }
})

// --- Controller ---------------------------------------------------------------------
#pagebreak(weak: true)
#section("Controller")
#grid(columns: (1fr, 1fr), gutter: 14pt,
  {
    [The controller is an Arduino Mega 2560 with an Ultimaker v1.5.7 I/O
    shield on top. The shield carries four A4988 stepper drivers, the MOSFET
    outputs and the connectors. It runs KinetiGear's fork of Repetier-Firmware,
    which adds tool-head detection and laser raster streaming.]
    v(4pt)
    text(weight: "bold", size: 9pt, "Pin assignment (Arduino Mega numbering)")
    v(-4pt)
    table(
      columns: (1fr, auto),
      stroke: (x, y) => (bottom: 0.4pt + rule),
      inset: (x: 3pt, y: 3.4pt),
      fill: (x, y) => if calc.odd(y) { band },
      ..spec.pin.map(p => (text(fill: muted, p.fn), raw(p.pins))).flatten()
    )
    v(2pt)
    text(weight: "bold", size: 9pt, "Main board connectors")
    v(-4pt)
    table(
      columns: (38%, 1fr),
      stroke: (x, y) => (bottom: 0.4pt + rule),
      inset: (x: 3pt, y: 3.4pt),
      fill: (x, y) => if calc.odd(y) { band },
      ..spec.connector.map(c => (text(fill: muted, c.name), c.desc)).flatten()
    )
  },
  {
    // Crop the wiring diagram out of the vendor guide's first page.
    figure(
      layout(size => {
        // Diagram region as fractions of the source page (US Letter).
        let (x0, x1, y0, y1) = (0.205, 0.80, 0.335, 0.83)
        let w = size.width / (x1 - x0)
        let h = w * 11 / 8.5
        box(width: size.width, height: (y1 - y0) * h, clip: true,
          // Explicit height: otherwise the image fits the clip box and is center-cropped.
          place(top + left, dx: -x0 * w, dy: -y0 * h,
            image("assets/main-board-wiring.pdf", page: 1, width: w, height: h)))
      }),
      caption: text(size: 7pt, fill: muted)[Main board wiring. Source: BoXZY Electronics guide \#122 #ref-mark(ref-no("wire"))],
    )
  },
)

#section("Laser raster protocol")
#grid(columns: (1fr, 1fr), gutter: 14pt,
  [
    The firmware adds an `L` word that carries laser power in percent.
    Lines that contain only `L` words are queued in a #fw("BOXZY_LASER_MAX_L_ELTS")-entry ring buffer.
    The next `G1`/`G2`/`G3` (or a `G0` that has an `L`) consumes the queued values
    and steps through them evenly over the length of the move, so one scan line
    can carry one power value per pixel. `L` data is ignored unless the laser
    head is detected.
  ],
  [
    ```
    L0 L12.5 L40 L40 L100 L100 L40 L0
    G1 X108.0 F1200   ; 8 px over this move
    ```
    #v(2pt)
    #text(size: 7.5pt, fill: muted)[Power maps to PWM duty as `(uint8_t)(pct × 2.55)` on D7. The laser is switched off at the end of each move.
    While the laser is on, the hotend heater output (D2) runs at 50 % to power the
    laser's cooling fan. It shuts off once the raster buffer drains.]
  ],
)

#section("Firmware")
#grid(columns: (1fr, 1fr), gutter: 14pt,
  [
    *Source:* `firmware/BoXZY` in this repository. This is the vendor build
    `BoXZY_update_3019`, a fork of Repetier-Firmware 0.92 under GPLv3, with a
    one-line fix so it links under current avr-gcc.

    *Build:* `make firmware` (Arduino CLI, board `arduino:avr:mega`).
    Add `HEATED_BED=1` for machines with the heated-bed upgrade.
  ],
  [
    *Flashing:* connect USB with main power *off*, then run `make upload PORT=…`.

    *EEPROM:* settings stored in EEPROM override the compiled defaults listed
    above. Reference dumps are in `firmware/eeprom/` and can be loaded with Repetier-Host.
  ],
)

#section("Sources")
#set text(size: 7.5pt)
#for (i, (k, s)) in spec.sources.pairs().enumerate() [
  #ref-mark(i + 1) #s.label#if "url" in s [ — #link(s.url)[#text(fill: muted, s.url)]] \
]
