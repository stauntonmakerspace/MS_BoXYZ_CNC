# BoXZY

The Staunton Makerspace's implementation of the BoXZY 3-in-1 CNC mill, laser cutter/engraver and 3D printer.

- [Building the user manual](#building-the-user-manual)
- [Setting up Repetier-Server](#setting-up-repetier-server)
- [3D printing](#3d-printing)
- [Laser cutting and engraving](#laser-cutting-and-engraving)
- [CNC milling](#cnc-milling)
- [Firmware](#firmware)
- [Repository layout](#repository-layout)

All three modes run from **Repetier-Server** in a web browser. It replaces the discontinued BoXZY Interface, and the machine keeps its stock firmware (`BoXZY_Repetier_0.10`). Set it up once; see [Setting up Repetier-Server](#setting-up-repetier-server).

### Machine axes

BoXZY's axes are turned 90° from what most software assumes:

| Axis | Moves | + direction |
|---|---|---|
| **X** | front ↔ back | toward the **front** (toward you) |
| **Y** | left ↔ right | to the **right** |
| **Z** | the platform | **down**, away from the tool |

- **Machine Home** (`G28`, 0/0/0) is the **back-left** corner, with the platform all the way up.
- Repetier-Server's jog arrows and preview show the machine **as seen from its left side**. From the front, the X buttons move the head toward and away from you.
- **In CAM or laser software** (FreeCAD, Fusion, LightBurn and so on), the design's bottom-left corner lands at the machine's **back-left**. The design's right is the machine's front, and its up is the machine's right. Text reads correctly from the machine's left side. To read it from the front, rotate the design 90° counter-clockwise before exporting.
- **User Home:** set `G92 X0 Y0` at the **back-left corner of your material**, as seen from the front. The job then runs toward the front and to the right.
- This is a rotation, not a mirror image, so parts don't come out backwards.

> **Safety:** keep a hand near the red physical e-stop on the Power Station. It is the only stop that also cuts power to the router. Everyone in the room must wear 445 nm laser safety glasses whenever the laser head is powered.

---

## Building the user manual

The manual is every guide in `docs/` combined into one PDF, with a cover and table of contents.

```sh
make deps      # one-time: installs typst, pandoc, arduino-cli (Homebrew)
make manual    # -> build/boxzy-manual.pdf
```

| Command | Output |
|---|---|
| `make manual` | `build/boxzy-manual.pdf`: the user manual |
| `make datasheet` | `build/boxzy-datasheet.pdf`: 2-page spec sheet and controller pinout |
| `make` | manual, datasheet and firmware |
| `make watch` / `make watch-manual` | rebuild the datasheet / manual on every save |

**Editing the manual**

- Edit the Markdown files in `docs/`, then run `make manual` again.
- To add a chapter, create `docs/<Name>.md` and add `<Name>` to `MANUAL_CHAPTERS` in the `Makefile`. That list also sets the chapter order.
- Links between docs (`[text](Other_doc.md)`) become clickable links in the PDF. Images go in `docs/images/`.
- The PDF layout lives in `manual/manual.typ`. The Markdown conversion rules live in `manual/docs.lua`.
- The datasheet reads its numbers from `datasheet/specs.toml` and from the firmware's `Configuration.h`, so it always matches the firmware in this repo.

---

## Setting up Repetier-Server

Do this once per server. Full walk-through: [docs/Repetier_Server_setup.md](docs/Repetier_Server_setup.md).

1. **Install** Repetier-Server (the free edition is fine) on a Raspberry Pi plugged into BoXZY's USB port, or on a Mac or PC. Open `http://<server-address>:3344`.
2. **Run the wizard.** Click **+ Add new Printer** and enter:

   | Wizard step | Setting |
   |---|---|
   | 1 Naming | `BoXZY` |
   | 2 Connecting printer | Firmware **Repetier-Firmware**, **Serial Connection**, port `/dev/serial/by-id/usb-...` (Pi) or `/dev/cu.usbmodem...` (Mac), baud **115200**, input buffer **127** |
   | 3 Geometry | Cartesian; X, Y and Z each 0–165 mm; home at X min, Y min, Z min |
   | 4 Extruders and bed | 1 extruder, 1.75 mm filament, heated bed **No** (unless upgraded) |
   | 5 Features | Fan **Yes**; software power switching **No** → **Finish Wizard** |

3. **Check the printer settings**, then click **Save Configuration**:
   - protocol **ASCII**, not binary (binary can't carry BoXZY's `L` laser word)
   - extruder max temperature 230 °C
   - manual move speeds XY 2400 mm/min, Z 1200 mm/min
   - **G-Codes → Event Dependent: leave empty.** An automatic `G28` there would wipe the User Home you set for CNC and laser work.
4. **Verify.**
   - Connect, then send `M115` in the console. It should reply `FIRMWARE_NAME:BoXZY_Repetier_0.10`.
   - Open **Printer EEPROM** and check steps/mm (160/160/320) and the 165 mm lengths.
   - Click **Export EEPROM Data** to keep a backup.
   - Send `G28` with no head fitted and check that all three axes home.

---

## 3D printing

**Slicer profile:** [`config/slicer/BoXZY_Slic3r_bundle_2016-06-13.ini`](config/slicer/BoXZY_Slic3r_bundle_2016-06-13.ini). This is the vendor's newest Slic3r bundle, with print, PLA/ABS filament and printer profiles. An older single profile is `config/slicer/BoXZY_Slic3r_2016-01-30.ini`. Details are in [config/README.md](config/README.md).

1. **Import the profile (once).** In PrusaSlicer, choose *File → Import → Import Config Bundle* and pick the `.ini` above. In Slic3r, choose *File → Load Config Bundle*. Then select:
   - Print: **BoXZY**
   - Filament: **BoXZY PLA** (188 °C) or **BoXZY ABS** (230 °C)
   - Printer: **BoXZY**
2. **Slice** your model and export the G-code. The bed is 165 × 165 mm, with a 0.4 mm nozzle and 1.75 mm filament.
3. **Prepare the machine.** Fit the 3D printing head and connect its quick-change cable. Level the Leveling Platform; see [3D printing guide](docs/3D_printing_guide.md), steps 2–3.
4. **Upload** the G-code to Repetier-Server and start the job. The firmware only heats the hotend when it detects the printing head.
5. **Finish.** Let the hotend cool before you remove the head or the print.

The bed is unheated as shipped. If the heated-bed upgrade is installed, set a bed temperature in the filament profile and flash `make firmware HEATED_BED=1`.

---

## Laser cutting and engraving

### Inkscape to BoXZY

1. **Install once.** Download and extract [BoXZY-Inkscape.zip](tools/inkscape/BoXZY-Inkscape.zip). Copy [boxzy_export.inx](tools/inkscape/boxzy_export.inx) and [boxzy_export.py](tools/inkscape/boxzy_export.py) into Inkscape’s **Preferences → System → User extensions** folder and restart Inkscape.
2. **Export.** Open the [test SVG](tools/inkscape/boxzy-test.svg). Choose **File → Save a Copy → BoXZY Laser G-code (*.gcode)**. Set power to **0%** for a dry run. [Check the export and prepare your drawing](docs/Laser_cutting_with_Inkscape.md). Inkscape writes BoXZY commands directly for Repetier-Server. No separate converter is needed.
3. **Home with no head fitted.** Remove any head and send `G28`.
4. **Fit the laser head** (metal ring flush with the top of the mount) and connect the cable. The console should report that the laser head was detected.
5. **Focus.** Measure the material thickness and send `G1 Z<50.7 + thickness>`. For 3 mm material, send `G1 Z53.7`.
6. **Set the origin.** With glasses on, send `M42 L1` to show a low-power aiming dot. Jog to the bottom-left corner of the design, send `M42 L0` to turn the dot off, then send `G92 X0 Y0`.
7. **Run.** Upload the saved G-code to Repetier-Server, make sure everyone has glasses on, start the job, and stay with the machine.

### LightBurn alternative

LightBurn 1.1.04 requires the [GRBL converter](docs/Laser_cutting_with_Repetier_Server.md#optional-conversion-for-other-devices). LightBurn added [Custom GCode](https://docs.lightburnsoftware.com/legacy/CustomGCode) in 1.5. With that feature, use **Devices → Import** to load [BoXZY-LightBurn.lbdev](config/BoXZY-LightBurn.lbdev) and [verify the export](docs/Laser_cutting_with_Repetier_Server.md#step-2--check-the-export).

---

## CNC milling

Full guides: [docs/CNC_milling_with_Repetier_Server.md](docs/CNC_milling_with_Repetier_Server.md) (running the machine) and [docs/CNC_milling_with_FreeCAD.md](docs/CNC_milling_with_FreeCAD.md) (making G-code in FreeCAD). Background: [Setting User Home](docs/Setting_User_Home_for_Milling.md), [CNC terminology](docs/CNC_Terminology.md).

1. **Create the G-code** with either CAM program. Use one file per tool. Feeds are limited to 2400 mm/min for X/Y and 1200 mm/min for Z.
   - **FreeCAD** (free, open source, macOS/Windows/Linux): copy [`tools/freecad/boxzy_post.py`](tools/freecad/boxzy_post.py) into FreeCAD's macro folder and choose **boxzy** as the Job's post processor. Guide: [docs/CNC_milling_with_FreeCAD.md](docs/CNC_milling_with_FreeCAD.md). New to it? `make freecad-test TOOL=<bit diameter in mm>` builds a [test project](docs/CNC_milling_with_FreeCAD.md#test-project-the-boxzy-test-plate), a small plate that checks orientation, scale and Z zero.
   - **Fusion 360** (free for personal use): use the [BoXZY post processor](https://cam.autodesk.com/hsmposts?p=boxzy), with no line numbers.
   - Don't use FreeCAD's built-in posts (grbl, linuxcnc and so on). Their `( … )` comments, drill cycles and `G28` aren't safe on BoXZY's firmware.
   - **Check the file** with any CAM program: `python3 tools/freecad/boxzy_gcode_check.py --stock 100x80x6 part.gcode` (board size in mm). It flags commands the firmware can't run, rapids through the material, cuts outside or below the board, and shows the extents and run time.
2. **Prepare.** Fit a 1/4" bit, keep the router unplugged, remove any head and send `G28`. Lower the platform, then clamp the material with the clamps outside the travel area.
3. **Insert the Milling Head** nearly flush with the bottom of the mount, and raise the platform until the bit is about 1" above the material.
4. **Set User Home.**
   - Jog the bit over your X0/Y0 point and send `G92 X0 Y0`. Send `G1 X0 Y0` to check: the head should not move.
   - Unclamp the head and let the bit rest on the material. Send `G92 Z0`, then clamp it.
   - Don't home again after this, or User Home is lost.
5. **Air pass.** Raise the head about 1" in the mount and run the job. Then send `G1 X0 Y0 Z0`, drop the bit back onto the material, and clamp.
6. **Mill.** Set the router speed dial, switch it on, and release the e-stop. Start the job with your hand on the e-stop. Pausing in Repetier-Server does not stop the router.

---

## Firmware

Stock firmware is in `firmware/BoXZY/`: KinetiGear's fork of Repetier-Firmware 0.92 (GPLv3), recovered from the community archive. [firmware/README.md](firmware/README.md) covers where it came from and what BoXZY changed.

```sh
make firmware                    # -> build/firmware/standard/BoXZY.ino.hex
make firmware HEATED_BED=1       # heated-bed variant
make upload PORT=/dev/cu.usbmodemXXXX   # BoXZY main power OFF, USB connected
```

Disconnect the printer in Repetier-Server before flashing.

---

## Repository layout

| Path | What |
|------|------|
| `docs/` | User guides (Markdown). Imported with history from [mwasilew/boxzy](https://github.com/mwasilew/boxzy), plus the Repetier-Server guides. |
| `manual/` | PDF manual build: `manual.typ` (layout), `docs.lua` (pandoc filter), `lib.typ`. |
| `datasheet/` | Datasheet source: `specs.toml` (specs and their sources), `datasheet.typ` (layout), `assets/`. |
| `config/slicer/` | **Slicer profiles** (Slic3r/PrusaSlicer `.ini`). |
| `config/repetier-host-cura/` | Repetier-Host CuraEngine profiles (`.rcp`/`.rcf`). |
| `tools/inkscape/` | Inkscape laser output extension and sample SVG. |
| `config/BoXZY-LightBurn.lbdev` | LightBurn device for BoXZY laser export. |
| `tools/boxzy_laser.py` | Optional converter for standard GRBL or Marlin files. |
| `tools/freecad/boxzy_post.py` | FreeCAD CAM post processor for BoXZY. `make test` runs the tests for all the tools. |
| `tools/freecad/boxzy_gcode_check.py` | Milling G-code checker: firmware-unsafe commands, extents, depth, run time. |
| `examples/freecad-test-plate/` | FreeCAD CAM test project; `make freecad-test` builds and checks it. |
| `firmware/BoXZY/` | Controller firmware source. |
| `firmware/eeprom/` | Vendor EEPROM settings (`.epr`). |
| `build/` | Build output (git-ignored). |

**Pulling upstream doc changes.** `docs/` is a git subtree of `mwasilew/boxzy` (remote `docs-upstream`). Run `make docs-pull`.

## Licensing

- `firmware/`: GPLv3, inherited from Repetier-Firmware.
- `docs/`, `config/` and `datasheet/assets/`: vendor material, copyright KinetiGear LLC (see `docs/README.md`).
