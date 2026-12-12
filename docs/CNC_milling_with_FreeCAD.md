# CNC Milling with FreeCAD

FreeCAD is free, open-source CAD software with a built-in CAM workbench. CAM (computer-aided manufacturing) turns a 3D model into toolpaths and then into G-code for the machine. It works on macOS, Windows and Linux. This guide uses FreeCAD 1.0 or newer, where the workbench is called **CAM**. FreeCAD 0.21 and earlier called it **Path**; the steps are the same.

This repository includes a BoXZY post processor, `tools/freecad/boxzy_post.py`. A post processor is the last step of CAM: it writes the G-code in the dialect a particular machine understands. FreeCAD's built-in post processors are **not safe** for BoXZY:

 * They write comments in parentheses, like `(Tool: 1/4in endmill)`. The BoXZY firmware does not understand them, and it treats `:` as the end of a line, so the rest of such a comment would run as commands.
 * They use drilling cycles (`G81`–`G83`), which the firmware does not have.
 * Some write `G28` (home), which wipes the User Home you set and raises the platform into the bit.

The BoXZY post processor avoids all of these. Router on/off becomes a comment, because the router is switched by hand.

To run the program on the machine, follow [CNC milling with Repetier-Server](CNC_milling_with_Repetier_Server.md).

## Step 1 — Install FreeCAD and the BoXZY post processor (once)

 * Install FreeCAD from freecad.org.
 * Find FreeCAD's macro directory: *Edit → Preferences → Python → Macro → Macro path* (on macOS: *FreeCAD → Settings*). Typical locations are:
   * macOS: `~/Library/Application Support/FreeCAD/Macro`
   * Linux: `~/.local/share/FreeCAD/Macro`
   * Windows: `%APPDATA%\FreeCAD\Macro`
 * Copy `tools/freecad/boxzy_post.py` from this repository into that directory. The file name must end in `_post.py`.
 * Restart FreeCAD. In *Preferences → CAM → Job Preferences*, select **boxzy** as the default post processor. You can also choose it per Job in step 7.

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
| Tool | Endmill, 6.35 mm (1/4") diameter, 2 flutes. This is the carbide bit supplied with BoXZY. |
| Spindle speed | Anything. The router's speed is set by hand on its dial, and the post only writes it as a comment. |
| Horizontal feed | Softwood/MDF: 600 mm/min. Hardwood/plastic: 400 mm/min. **Maximum 2400.** |
| Vertical (plunge) feed | 100–150 mm/min. **Maximum 1200.** |

These feeds are conservative starting points for a light machine. Test on scrap, and use the air pass every time.

## Step 6 — Add operations

 * **Profile:** cuts around the outside or inside of a shape. For parts cut all the way through, add *Dressup → Tag* (holding tabs) so the part doesn't break free.
 * **Pocket** or **Adaptive:** clears areas. Adaptive keeps a constant load on the tool, which suits BoXZY's light frame.
 * **Drilling:** holes. The post expands the drill cycles into ordinary moves.
 * **Engrave:** follows lines and text.
 * Conservative settings: step down 1–1.5 mm and stepover 40 % in wood. Set **Clearance height** above every clamp, and **Safe height** a few millimeters above the stock.
 * Check the result with the CAM simulator.

## Step 7 — Post process

 * Select the Job and choose *Post Process*. Save the file, for example `part_T1.gcode`. With *Split output* you get one file per tool.
 * Optional post processor arguments (Job → Output → *Arguments*):
   * `--pause-for-router`: inserts a Repetier-Server `@pause` where the program starts the spindle, so you can switch the router on.
   * `--allow-toolchange`: keeps several tools in one file, with an `@pause` at each tool change. While paused, swap the bit, re-zero Z with `G92 Z0`, then resume.
   * `--rapid-feed 1800`: feed used for `G0` moves (default 2400 mm/min).
 * Check the start of the file: it should begin with `G21` and `G90`, and contain no `(`, `G28`, `M3`, `M6` or `T` commands. Warnings, such as feeds above the machine's limits, are listed at the end of the file and in FreeCAD's report view.

## Step 8 — Run it

Upload the file to Repetier-Server and follow [CNC milling with Repetier-Server](CNC_milling_with_Repetier_Server.md), steps 2–7. In short:

 * Mount the material.
 * Set User Home at the same corner and surface as the Job origin: `G92 X0 Y0`, then `G92 Z0` with the bit on the material.
 * Run an air pass, then mill with your hand on the e-stop.

## FreeCAD or Fusion 360?

| | FreeCAD CAM | Fusion 360 CAM |
|---|---|---|
| Cost | Free and open source, for any use | Free *Personal Use* licence for non-commercial hobby use. Business or organization use needs a paid licence (check Autodesk's current terms). |
| Runs on | macOS, Windows, Linux, offline | macOS and Windows; cloud account required |
| BoXZY post processor | `tools/freecad/boxzy_post.py` (this repository) | BoXZY post in Autodesk's post library |
| Strengths | No account or licence management; the post processor is in this repository and can be fixed by the makerspace | More polished CAM: adaptive clearing, 3D finishing, simulation, a large tool library |
