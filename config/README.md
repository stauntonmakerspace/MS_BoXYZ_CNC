# BoXZY configuration files

Vendor slicer profiles recovered from the community archive
[chappy1978/Boxzy-](https://github.com/chappy1978/Boxzy-). They are unmodified,
except that line endings were normalised.

## Slic3r / PrusaSlicer (`slicer/`)

| File | Source | Notes |
|------|--------|-------|
| `BoXZY_Slic3r_bundle_2016-06-13.ini` | `BoXZY PLA-ABS.zip` → `BoXZY Update 6-13-2016.ini` | **Newest. Use this one.** Slic3r 1.2.9 config bundle with print profile `BoXZY`, filament profiles `BoXZY`, `BoXZY PLA` (188 °C) and `BoXZY ABS` (230 °C), and printer profiles `BoXZY` (5.5 mm retract) and `BoXZY_K1p` (4 mm retract). |
| `BoXZY_Slic3r_2016-01-30.ini` | `BoXZY Setting/BoXZY_Slic3r.ini` | Older single profile: PLA 183 °C, faster speeds, no supports. |

Shared machine settings: 165 × 165 mm bed, 0.4 mm nozzle, 1.75 mm filament,
`gcode_flavor = reprap`, no heated bed. Start G-code is `G28` then lift Z 5 mm.

**Import:** in Slic3r, use *File → Load Config Bundle*. In PrusaSlicer, use
*File → Import → Import Config Bundle*. PrusaSlicer converts legacy Slic3r
bundles on import; check the printer settings (bed shape, G-code flavor
*RepRap/Sprinter*) after importing. Send the sliced G-code to the machine through
Repetier-Server (see `docs/Repetier_Server_setup.md`).

If the machine has the heated-bed upgrade, set a bed temperature in the
filament profile and flash the firmware with `make firmware HEATED_BED=1`.

## Repetier-Host CuraEngine (`repetier-host-cura/`)

`.rcp` (print) and `.rcf` (filament) profiles for the Cura slicer built into
Repetier-Host and the BoXZY Interface. They are only useful in Repetier-Host.
The `2016-06-13/` set matches the Slic3r bundle above.
