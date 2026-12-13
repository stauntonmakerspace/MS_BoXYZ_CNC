# Inkscape to BoXZY

Use Inkscape 1.4 with the BoXZY output extension for vector cutting and line engraving. Inkscape runs the exporter internally. [Repetier-Server](https://github.com/stauntonmakerspace/MS_BoXYZ_CNC/blob/main/docs/Repetier_Server_setup.md) handles USB in ASCII mode. No LightBurn, LaserGRBL, separate Python installation or firmware changes are needed.

## Install once

1. In Inkscape open **Preferences → System → User extensions**. Open the folder shown there.
2. Copy [boxzy_export.inx](boxzy_export.inx) and [boxzy_export.py](boxzy_export.py) into that folder, side by side. If using the ZIP, extract it first.
3. Quit and reopen Inkscape. Look in **File → Save a Copy** for **BoXZY Laser G-code (*.gcode)**. The extension appears as a file format.

## Check the first export

Open [boxzy-test.svg](boxzy-test.svg). Choose **File → Save a Copy**, select **BoXZY Laser G-code**, and save as `rectangle-dry.gcode`. Enter **300 mm/min** and **0%**. Check power every time because Inkscape can remember the last value.

Open the file in a text editor. Expect a 20 × 10 mm rectangle on a 165 mm square page. The first travel goes to X5 Y5. Four G1 moves reach X25 Y5, X25 Y15, X5 Y15 and X5 Y5. All power words must be `L0` for this test. The file starts with `M42 L0`, `G21`, `G90` and ends with `M400`, `M42 L0`. Stop if the output differs.

## Prepare your drawing

- Use a single page up to 165 × 165 mm. The sample doubles as a template. Delete its rectangle before drawing. Save the editable SVG separately.
- The **bottom-left of the page** maps to the job origin. Blank margins count. Seen from the front of BoXZY, the origin is at the back-left, +X points forward and +Y points right. Check available travel from the chosen origin. The exporter can check page bounds but cannot see the physical setup.
- Use paths or basic shapes. Convert text with **Path → Object to Path**, unlink clones, and remove images, masks, clips, filters and dashed lines. Use solid strokes and no fill. Only outlines are traced. There is no raster engraving or fill shading.
- Export includes **all visible layers**, including locked objects, regardless of selection. Hide unused layers, delete overlapping duplicates and check the path order. A fill does not hide paths beneath it. Stroke width does not change the cut width. Each export uses one speed and power for one pass.
- Save a copy at **0%** first. Curves become straight segments. Each new contour starts with unpowered travel. The exporter never homes, sets the origin or moves Z.

## Run through Repetier-Server

Read the [laser precautions and setup procedure](https://github.com/stauntonmakerspace/MS_BoXYZ_CNC/blob/main/docs/Laser_cutting_with_Repetier_Server.md) before operating. Follow [steps 3 and 4](https://github.com/stauntonmakerspace/MS_BoXYZ_CNC/blob/main/docs/Laser_cutting_with_Repetier_Server.md#step-3--fit-the-laser-head-and-focus) to prepare the machine and set the origin. Account for the page margins once. Upload the zero-power copy and verify its path and clearances under supervision. The head ends at the last point.

After checking the path, save a separate copy with the intended settings for the material. Check the feed and `L` values before uploading. Keep the same job origin. Follow [steps 5 and 6](https://github.com/stauntonmakerspace/MS_BoXYZ_CNC/blob/main/docs/Laser_cutting_with_Repetier_Server.md#step-5--upload-and-run) for operation and shutdown. Use the exported file directly. Do not run it through the GRBL converter.
