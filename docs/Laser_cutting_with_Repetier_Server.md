# Laser Cutting with Repetier-Server

This guide covers laser cutting and vector (line) engraving with Repetier-Server. Set up Repetier-Server first: see [Using BoXZY with Repetier-Server](Repetier_Server_setup.md). For laser safety and the original test procedure, read the [Laser etching guide](Laser_etching_guide.md).

**How BoXZY controls the laser.** The BoXZY firmware does not use the usual laser commands (`M3`/`M4`/`M5`, or `M106` while the laser head is fitted). Laser power is set with BoXZY's own `L` word, in percent:

 * `G1 X50 Y20 F300 L80`: move to X50 Y20 with the laser at 80 %. The laser switches off automatically at the end of the move.
 * `G0 ...` or a `G1` without `L`: move with the laser off.
 * `M42 L1`: turn the laser on and hold it at 1 %, as a low-power aiming dot. `M42 L0` turns it off.
 * Arcs (`G2`/`G3`) only fire the laser on their first segment, so they must be converted to straight lines.

`tools/boxzy_laser.py` converts G-code from standard laser software into this form.

**Laser safety.** BoXZY's laser is a 2 W, 445 nm (blue) Class 4 diode. Everyone within sight of the machine must wear laser safety glasses rated for 445 nm whenever the laser is on, even at 1 %. Never put your hands in BoXZY while the laser is on. Never leave a cut unattended. Cutting starts fires; keep an extinguisher nearby and ventilate the fumes. Never laser PVC or vinyl.

## Step 1 — Design and generate G-code

 * Use any laser software that outputs GRBL- or Marlin-style G-code: LightBurn (GRBL device), LaserGRBL, Inkscape with a laser plugin, Fusion 360 with a laser post, and so on.
 * Set the job origin to the bottom-left of the design, with absolute coordinates in millimeters.
 * **Orientation:** BoXZY's X axis runs front ↔ back (+X toward the front) and Y runs left ↔ right (+Y to the right). The design's bottom-left lands at the back-left corner of your origin. The design's right side points to the machine's front, and its top points to the machine's right, so it reads correctly from the machine's left side. To read it from the front, rotate the design 90° counter-clockwise in the laser software before exporting.
 * Turn off arc output if the software has that option. The converter linearizes arcs anyway.
 * Use cutting (line) operations. Image or raster engraving is supported by the converter but produces very large files.
 * Starting points on a 2 W diode: 100 % power, 200–400 mm/min, multiple passes for thicker material. Test on scrap first. Clear acrylic and other clear or blue materials do not absorb 445 nm light.

## Step 2 — Convert the G-code

On a computer with this repository checked out:

```sh
python3 tools/boxzy_laser.py design.gcode -o design.boxzy.gcode
```

 * The converter reports how many laser moves it wrote and the maximum power used. A warning of "no laser moves" means the file never switches the laser on.
 * `--s-max` sets the S value that means 100 % power. The default is 1000 (GRBL/LightBurn), or 255 if the file uses `M106`.
 * `--max-power 60` caps the laser at 60 %, which is useful for engraving material that would otherwise cut through.
 * Air assist (`M7`/`M8`/`M9`) and program end (`M2`/`M30`) are removed, because BoXZY has neither.

## Step 3 — Fit the laser head and focus

 * Remove any attachment head and send `G28` to home all axes.
 * Insert the Laser Head so its metal ring is flush with the top of the Attachment Mount, lock it, and connect the quick-change cable. The console should report that the laser head was detected.
 * Place your material on the Leveling Platform and measure its thickness in millimeters.
 * Send `G1 Z<50.7 + thickness>`. For 3 mm plywood, send `G1 Z53.7`. 50.7 mm is the laser head's focal distance. Adjust in 0.1 mm steps for the sharpest line.

## Step 4 — Set the job origin

 * Put on laser safety glasses. Send `M42 L1` to turn on the aiming dot (use `L2` or `L3` if you can't see it).
 * Jog X and Y until the dot sits on the **back-left** corner of where the design should go, as seen from the front. From the front, the X jog buttons move the head toward and away from you.
 * Send `M42 L0` to turn the dot off, then send `G92 X0 Y0` to make this point the origin.

## Step 5 — Upload and run

 * Upload `design.boxzy.gcode` to Repetier-Server.
 * Optional dry run: make a copy of the file with the `L` words removed (for example `sed 's/ L[0-9.]*//' design.boxzy.gcode > dry.gcode`). Run it to check the path without firing the laser, then send `G1 X0 Y0` to return to the origin.
 * Everyone in the room puts on laser safety glasses. Start the job and stay with the machine.
 * To stop: use the physical e-stop, or Repetier-Server's emergency stop (`M112`), which turns the laser off immediately.

## Step 6 — Finish

 * The converted file ends with `M42 L0`, so the laser is off when the job ends.
 * Let the material cool and the smoke clear before opening up. Wipe carbon residue off with a dry cloth.
 * Remove the Laser Head before fitting another attachment or homing with material in the machine.
