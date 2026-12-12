# BoXZY

Documentation, datasheet and controller firmware for the BoXZY 3-in-1 desktop
fabrication machine (CNC mill, laser engraver, 3D printer) from KinetiGear LLC.
This is an unofficial, community-maintained repository with no affiliation to
the manufacturer.

## Layout

| Path | What |
|------|------|
| `docs/` | User guide in Markdown, imported with history from [mwasilew/boxzy](https://github.com/mwasilew/boxzy) (recovered from the defunct boxzy.dozuki.com wiki). |
| `manual/` | User-manual PDF build: `manual.typ` (book layout), `docs.lua` (pandoc filter), `lib.typ`. |
| `datasheet/` | PDF datasheet source: `specs.toml` (facts and sources) and `datasheet.typ` (Typst layout). |
| `firmware/BoXZY/` | Controller firmware: KinetiGear's fork of Repetier-Firmware (GPLv3). See [firmware/README.md](firmware/README.md). |
| `config/` | Vendor slicer profiles (Slic3r/PrusaSlicer `.ini`, Repetier-Host Cura). See [config/README.md](config/README.md). |
| `tools/boxzy_laser.py` | Converts standard laser G-code (M3/M4/S, M106) into BoXZY `L`-word G-code. `make test` runs its tests. |
| `firmware/eeprom/` | Vendor EEPROM settings files (`.epr`, loadable in Repetier-Host). |
| `build/` | Build output (git-ignored). |

## Building

```sh
make deps          # one-time: typst, pandoc, arduino-cli, Arduino AVR core (Homebrew)
make               # datasheet + manual + firmware
make manual        # -> build/boxzy-manual.pdf (all docs/ chapters in one PDF)
make datasheet     # -> build/boxzy-datasheet.pdf
make watch         # rebuild datasheet on save
make firmware      # -> build/firmware/standard/BoXZY.ino.hex
make firmware HEATED_BED=1   # -> build/firmware/heated-bed/BoXZY.ino.hex
make upload PORT=/dev/cu.usbmodemXXXX   # flash: main power OFF, USB connected
```

The datasheet reads its motion and laser numbers straight from
`firmware/BoXZY/Configuration.h`. In `specs.toml`, `{NAME}` stands for
`#define NAME`, so the datasheet always matches the firmware in the repo. Every
spec row cites a source from the `[sources]` table.

### User manual

`make manual` converts each `docs/*.md` file to Typst with pandoc, then
typesets them into one book with a cover, contents and one chapter per doc.
Chapter order is `MANUAL_CHAPTERS` in the `Makefile`; to add a doc to the
manual, add it to that list. The filter (`manual/docs.lua`):

- turns links between docs into links within the PDF
- draws the colour-legend swatches (hosted on via.placeholder.com) as native boxes
- puts a placeholder where a photo is missing or empty upstream (16 photos; most are in Heated Bed Installation)

## Updating the docs from upstream

`docs/` is a git subtree of `mwasilew/boxzy` (remote `docs-upstream`):

```sh
make docs-pull
```

## Licensing

- `firmware/`: GPLv3, inherited from Repetier-Firmware.
- `docs/` and `datasheet/assets/`: material copyright KinetiGear LLC, as noted in `docs/README.md`.
