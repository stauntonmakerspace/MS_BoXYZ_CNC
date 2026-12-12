# CNC Milling with FreeCAD

FreeCAD is free, open-source CAD software with a built-in CAM workbench. CAM (computer-aided manufacturing) turns a 3D model into toolpaths and then into G-code for the machine. It works on macOS, Windows and Linux. This guide uses FreeCAD 1.0 or newer, where the workbench is called **CAM**. FreeCAD 0.21 and earlier called it **Path**; the steps are the same.

New to FreeCAD CAM? Start with the [test project](#test-project-the-boxzy-test-plate) at the end of this guide. It is a small part that exercises every step and checks the machine's orientation, scale and Z zero.

This repository includes a BoXZY post processor, `tools/freecad/boxzy_post.py`. A post processor is the last step of CAM: it writes the G-code in the dialect a particular machine understands. FreeCAD's built-in post processors are **not safe** for BoXZY:

 * They write comments in parentheses, like `(Tool: 1/4in endmill)`. The BoXZY firmware does not understand them, and it treats `:` as the end of a line, so the rest of such a comment would run as commands.
 * They use drilling cycles (`G81`–`G83`), which the firmware does not have.
 * Some write `G28` (home), which wipes the User Home you set and raises the platform into the bit.
 * FreeCAD makes helical arcs (`G2`/`G3` that also move Z) for Helix holes and for helical ramp entries. The firmware moves arcs in X and Y only and makes the Z move afterwards, so a helix would cut a flat circle at its starting height and then plunge.

The BoXZY post processor avoids all of these: it splits helices into short straight moves. Router on/off becomes a comment, because the router is switched by hand.

To run the program on the machine, follow [CNC milling with Repetier-Server](CNC_milling_with_Repetier_Server.md).

## Step 1 — Install FreeCAD and the BoXZY post processor (once)

 * Install FreeCAD from freecad.org.
 * Find FreeCAD's macro directory: *Edit → Preferences → Python → Macro → Macro path* (on macOS: *FreeCAD → Settings*). Typical locations are:
   * macOS: `~/Library/Application Support/FreeCAD/Macro`
   * Linux: `~/.local/share/FreeCAD/Macro`
   * Windows: `%APPDATA%\FreeCAD\Macro`
   * FreeCAD 1.1 and 26.x keep a folder per version, for example `~/Library/Application Support/FreeCAD/v26-3/Macro` on macOS. After upgrading FreeCAD, install the post again.
 * Copy `tools/freecad/boxzy_post.py` from this repository into that directory. The file name must end in `_post.py`.
   * If you work from a clone of this repository (macOS or Linux), link the file instead, so `git pull` updates the post too: `ln -s "$PWD/tools/freecad/boxzy_post.py" ~/Library/Application\ Support/FreeCAD/v26-3/Macro/`
 * Restart FreeCAD. In *Preferences → CAM → Job Preferences*, select **boxzy** as the default post processor. You can also choose it per Job in step 7.
 * If you open a project before installing the post, FreeCAD clears the Job's *Processor* field. Install the post, reopen the project, and select **boxzy** again in *Job → Output*.

## Step 2 — Understand BoXZY's axis directions

BoXZY's axes are turned 90° from FreeCAD's top view:

 * **X** moves the head **front ↔ back**: +X is toward the front.
 * **Y** moves the head **left ↔ right**: +Y is to the right.
 * Machine Home is the **back-left** corner.

So FreeCAD's top view (X to the right, Y up) shows the part **as seen from the machine's left side**. This is a rotation, not a mirror image, so parts are not reversed. To check on your machine, jog +X 10 mm and +Y 10 mm in Repetier-Server: the head should move toward the front, then to the right.

 * To have the part (for example, engraved text) read correctly from the front of the machine, rotate the model **90° counter-clockwise about Z** in FreeCAD before creating the Job.
 * Either way, the model's minimum-X, minimum-Y corner is where you set User Home: the **back-left corner of the material**, as seen from the front.
 * Consider putting tape arrows on the frame ("+X →" toward the front, "+Y →" to the right) so everyone sets up jobs the same way.

## Step 3 — Model the part

 * Model the part in the Part Design (or Part) workbench. Keep it inside BoXZY's 165 × 165 mm travel, minus clamps.
 * Put the model so the corner you will use as **X0 Y0** (the back-left of the material on the machine) is at FreeCAD's origin, and the **top of the stock is at Z = 0**. That matches how you set User Home on the machine: `G92 X0 Y0` at the corner, and `G92 Z0` with the bit resting on top of the material.

## Step 4 — Create the Job

 * Switch to the **CAM** workbench and choose *Job*. Select the model.
 * **Stock:** set it to your material's real size (for example, *Create Box* with the board dimensions).
 * **Output:** set *Processor* to **boxzy**. Set *Order by* to **Tool** and enable **Split output**, so each tool goes into its own file. BoXZY has no tool changer.
 * Check that the Job's origin and stock top match step 3.

## Step 5 — Set up the tool

Edit the Job's Tool Controller, or add one from the tool library:

| Setting | Value |
|---|---|
| Tool | Flat (square-end) end mill, usually 2 flutes. BoXZY came with a 6.35 mm (1/4") carbide bit; 3–3.175 mm (1/8") bits are common too. Enter the diameter you measure across the cutting edges: the toolpaths are offset by half of it. Check that the flutes are longer than your deepest cut. |
| Spindle speed | Anything. The router's speed is set by hand on its dial, and the post only writes it as a comment. |
| Horizontal feed | Softwood/MDF: 600 mm/min with a 6.35 mm bit, 500 mm/min with a 3 mm bit. Hardwood/plastic: 400 mm/min. **Maximum 2400.** |
| Vertical (plunge) feed | 100–150 mm/min. **Maximum 1200.** |
| Step down | About a third of the diameter in wood: 1.5 mm with a 6.35 mm bit, 1.0 mm with a 3 mm bit. |

These feeds are conservative starting points for a light machine. Test on scrap, and use the air pass every time.

## Step 6 — Add operations

 * **Profile:** cuts around the outside or inside of a shape. For parts cut all the way through, add *Dressup → Tag* (holding tabs) so the part doesn't break free.
 * **Pocket** or **Adaptive:** clears areas. Adaptive keeps a constant load on the tool, which suits BoXZY's light frame.
 * **Helix:** round holes larger than the bit. The bit spirals down around the hole. The post splits the spiral into short straight moves.
 * **Drilling:** holes the same size as the bit (an end mill plunged straight down cuts its own diameter). The post expands the drill cycles into ordinary moves.
 * **Engrave:** follows lines and text.
 * Conservative settings: the step down from step 5, and stepover 40 % in wood. Set **Clearance height** above every clamp, and **Safe height** a few millimeters above the stock.
 * Check the result with the CAM simulator.

## Step 7 — Post process

 * Select the Job and choose *Post Process*. Save the file, for example `part_T1.gcode`. With *Split output* you get one file per tool.
 * Optional post processor arguments (Job → Output → *Arguments*):
   * `--pause-for-router`: inserts a Repetier-Server `@pause` where the program starts the spindle, so you can switch the router on.
   * `--allow-toolchange`: keeps several tools in one file, with an `@pause` at each tool change. While paused, swap the bit, re-zero Z with `G92 Z0`, then resume.
   * `--rapid-feed 1800`: feed used for `G0` moves (default 2400 mm/min).
 * Check the start of the file: it should begin with `G21` and `G90`, and contain no `(`, `G28`, `M3`, `M6` or `T` commands. Warnings, such as feeds above the machine's limits, are listed at the end of the file and in FreeCAD's report view.

## Step 8 — Check the G-code

Run the checker on the file before you upload it. It needs only Python 3:

```
python3 tools/freecad/boxzy_gcode_check.py --stock 100x80x6 part_T1.gcode
```

`--stock` is the board size in mm: X length (front ↔ back) × Y width (left ↔ right) × thickness, with User Home at its back-left top corner. The checker runs the program on paper and reports:

 * commands that the firmware misreads or that disturb User Home: `( )` comments, `:`, `G28`, `G92`, `M84`, tool changes, `M3`/`M5`, drill cycles, inches, lines that are too long
 * `G0` (rapid) moves sideways while the bit is in the material
 * helical arcs, whose Z move the firmware would apply late
 * cuts outside the board, or more than 0.5 mm below it (into the platform; change this with `--spoilboard`)
 * feeds above the machine's limits, and cuts with no feed
 * the job's extents (they must fit in the 165 mm travel) and an estimated run time

It exits with an error if anything would be unsafe. It works on files from any CAM program, including Fusion 360. It doesn't replace the air pass.

## Step 9 — Run it

Upload the file to Repetier-Server and follow [CNC milling with Repetier-Server](CNC_milling_with_Repetier_Server.md), steps 2–7. In short:

 * Mount the material.
 * Set User Home at the same corner and surface as the Job origin: `G92 X0 Y0`, then `G92 Z0` with the bit on the material.
 * Run an air pass, then mill with your hand on the e-stop.

## Test project: the BoXZY test plate

The test plate is a small part that uses every step of this guide. It's quick to cut, and measuring it tells you that the machine, the post and your User Home routine all work. Cut it once before your first real job, and again after changing the firmware, the post processor or FreeCAD.

| Item | Details |
|---|---|
| Board | 100 × 80 mm, 6 mm plywood or MDF, on a spoilboard (scrap MDF or plywood) |
| Part | 80 × 60 mm plate with R5 corners, cut out with 4 holding tabs |
| Pocket | 40 × 20 mm, 2 mm deep, in the middle |
| Holes | 3 × 6.35 mm, through: two on the centre line 60 mm apart, and a **marker hole** 10 mm in from the plate's X0 Y0 corner. Milled with Helix; drilled instead if the bit is 6.35 mm. |
| Tool | One flat end mill. 3.1 mm by default: 500 mm/min, plunge 100 mm/min, 1.0 mm step down. With the 6.35 mm bit: 600 mm/min, 120 mm/min, 1.5 mm. |
| Time | About 9 minutes with a 3.1 mm bit, 4 minutes with a 6.35 mm bit |

The files are in `examples/freecad-test-plate/`. The script `build_test_plate.py` builds the whole project (model, Job, tool and operations) and posts it, so the result is the same on every computer.

A ready-made program for a 3.1 mm bit is in the same folder: `test_plate_3.1mm.gcode`. To cut the plate with that bit, you can skip steps 1 and 2 and upload that file. For any other bit, build your own (step 1).

### 1. Build the project

From the repository folder, give the diameter of your end mill in mm:

```
make freecad-test TOOL=3.1     # a 3.1 mm bit (the default)
make freecad-test TOOL=6.35    # the 1/4" bit supplied with BoXZY
```

This runs FreeCAD without its window (`freecadcmd`), then the G-code checker. It writes two files to `build/freecad-test-plate/`:

 * `test_plate.FCStd`: the FreeCAD project
 * `test_plate.gcode`: the program for BoXZY

On Linux or Windows, if `freecadcmd` isn't on your PATH, pass its location: `make freecad-test FREECADCMD=/path/to/freecadcmd`. With a 3.1 mm bit, expect the checker to end with one warning and *OK*:

```
  cutting   X 8.45 .. 91.55   Y 8.45 .. 71.55   deepest Z -6.30   (bit centre)
  distance  3.60 m cutting, 0.32 m rapid; about 8 min 38 s
  WARNING  the job cuts 0.3 mm below the stock: put a spoilboard under it
  OK - no errors. Still do an air pass.
```

The through cuts go 0.3 mm deeper than the board, so the holes and the outline cut cleanly. That is why it needs a spoilboard.

### 2. Look at it in FreeCAD

Install the post first (step 1), then open `test_plate.FCStd` and switch to the **CAM** workbench. Compare what you see with steps 3–7 of this guide:

 * **Model and stock:** the board's back-left top corner is at the origin and its top is at Z = 0, as in step 3.
 * **Job → Output:** *Processor* is **boxzy**, *Order by* is **Tool**, and *Split output* is on.
 * **Tool controller:** your end mill with the feeds from step 5.
 * **Operations**, in cutting order:
   * **Holes:** Helix, two rings per hole and up to 1 mm of descent per turn. In `test_plate.gcode`, each turn shows as a run of `G1` lines with Z falling a little on each line: that is the post splitting the helix. With `TOOL=6.35` this is a Drilling operation with 1.5 mm pecks instead.
   * **Pocket:** 2 mm deep in two passes.
   * **Tabs:** the outside Profile with a holding-tag dressup. The Profile sits inside the Tabs operation; only Tabs is posted.
 * Run the CAM **Simulator** on the Job. The plate should end up held by four tabs, with the pocket and three holes cut.
 * Select the Job and choose *Post Process*. The new file should match the one `make freecad-test` wrote.

Try changing something, for example the pocket depth or a feed, then post again and run the checker again.

### 3. Cut it

Follow [CNC milling with Repetier-Server](CNC_milling_with_Repetier_Server.md):

 1. Clamp the spoilboard and the board to the platform. Put the board's **100 mm side front-to-back** (BoXZY's X) and the 80 mm side left-to-right (Y). Clamp it from outside its edges: the bit's edge comes within 6.9 mm of every side of the board (3.6 mm with a 6.35 mm bit).
 2. Set User Home at the board's **back-left top corner**: `G92 X0 Y0` with the bit over the corner, then `G92 Z0` with the bit resting on the top surface.
 3. Upload `test_plate.gcode` and run an **air pass** with the bit about 25 mm above the board. The head should stay over the board and go no further toward the front than about 92 mm from User Home, or further right than about 72 mm (the checker's *cutting* line gives the exact numbers).
 4. Return to User Home, lower the bit to Z0, switch the router on, and run the job with your hand on the e-stop.
 5. Cut the tabs with a utility knife or a flush saw and sand them flush.

### 4. Check the part

| Check | Expected | If it's wrong |
|---|---|---|
| Marker hole | At the **back-left** corner of the plate, nearest User Home | The axes are mirrored or rotated. Check the axis directions in step 2 and how the board was mounted. |
| Plate size | 80.0 × 60.0 mm | A few % off in one axis: check that axis's steps/mm in the firmware EEPROM. Off by a constant amount: backlash or a loose bit or collet. |
| Hole spacing | 60.0 mm between centres (the two holes on the centre line) | Same as plate size. This measurement doesn't depend on the bit's diameter. |
| Pocket depth | 2.0 mm | Z0 was set too high or too low, or the head slipped in its clamp during the job. |
| Holes and outline | Cut through cleanly; tabs about 1.5 mm thick | Not through: the board is thicker than 6 mm, or Z0 was set high. Platform marked: there was no spoilboard. |
| Pocket walls and floor | Smooth, square corners rounded to R4 | Chatter: lower the feed, check that the Milling Head clamp and the board are tight. |

If everything matches, the setup is ready for your own parts. Copy `build_test_plate.py` as a starting point, or build parts by hand in the GUI using steps 3–7.

## FreeCAD or Fusion 360?

| | FreeCAD CAM | Fusion 360 CAM |
|---|---|---|
| Cost | Free and open source, for any use | Free *Personal Use* licence for non-commercial hobby use. Business or organization use needs a paid licence (check Autodesk's current terms). |
| Runs on | macOS, Windows, Linux, offline | macOS and Windows; cloud account required |
| BoXZY post processor | `tools/freecad/boxzy_post.py` (this repository) | BoXZY post in Autodesk's post library |
| Strengths | No account or licence management; the post processor is in this repository and can be fixed by the makerspace | More polished CAM: adaptive clearing, 3D finishing, simulation, a large tool library |
