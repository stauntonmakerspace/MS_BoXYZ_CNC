# CNC Milling with Repetier-Server

This guide covers the same milling workflow as [CNC milling with BoXZY](CNC_milling_with_Boxzy.md) and [Setting User Home for Milling](Setting_User_Home_for_Milling.md), using Repetier-Server instead of the BoXZY Interface. Set up Repetier-Server first: see [Using BoXZY with Repetier-Server](Repetier_Server_setup.md).

Wherever this guide says to send a command, type it into the Repetier-Server console and send it.

## Step 1 — Create the G-code

 * In Fusion 360, use the [BoXZY post processor](https://cam.autodesk.com/hsmposts?p=boxzy) from the Autodesk post library. For free CAM, use FreeCAD with this repository's BoXZY post processor; see [CNC milling with FreeCAD](CNC_milling_with_FreeCAD.md). Post each tool as a separate file. BoXZY has no tool changer, and the Z offset must be reset after every tool change.
 * BoXZY G-code rules (from [CNC Terminology](CNC_Terminology.md)):
   * No line numbers in the file. Turn off sequence numbers in the post options. Repetier-Server adds its own line numbers and checksums while sending; that is fine.
   * Put spaces between words (`G1 X10 Y5`, not `G1X10Y5`).
   * Coordinates are absolute (`G90`) and in millimeters (`G21`) unless the file changes them.
 * The BoXZY post starts the program with `G92 X0 Y0 Z0`. That means the machine must be sitting at your User Home (X0 Y0 Z0) when you start the job.
 * Keep feed rates within the machine's limits: 2400 mm/min for X/Y and 1200 mm/min for Z. The firmware caps faster moves.

## Step 2 — Prepare the machine

 * Mount a 1/4" shank bit in the Milling Head. Keep the Milling Head unplugged and its power switch off.
 * Remove any attachment head and send `G28` to home all axes.
 * Lower the Milling Platform with the manual Z controls (positive Z moves the platform down) to make room. Then fasten your material firmly, with bolts or clamps outside BoXZY's range of travel.

## Step 3 — Insert the Milling Head

 * Insert the Milling Head so its base is nearly flush with the bottom of the Attachment Mount, and clamp it temporarily.
 * Raise the platform until the bit is roughly 1" (25 mm) above the material.

## Step 4 — Set User Home

 * **X and Y:** jog until the center of the bit is over your X0/Y0 point, just above the material. Normally this is the **back-left corner** of the material, as seen from the front: +X runs toward the front and +Y to the right, so the job runs from there toward you and to the right. From the front, the X jog buttons move the head toward and away from you. Send `G92 X0 Y0`. To verify, send `G1 X0 Y0`; the head must not move. If it moves, jog back and send `G92` again.
 * **Z:** unclamp the Attachment Mount and let the Milling Head slide down gently until the bit rests on the material. Send `G92 Z0`, then send `G1 Z0` to verify. Clamp the Milling Head firmly.
 * Do not home (`G28`) after this point, or you will lose User Home.

## Step 5 — Upload and run an air pass

 * Upload your G-code file to Repetier-Server.
 * Unclamp, pull the Milling Head up about 1" in the mount, and re-clamp. The bit is now cutting air.
 * Keep your hand on the physical e-stop and start the job. Watch for wrong location, wrong scale, and paths through your clamps.
 * When it finishes, send `G1 X0 Y0 Z0` to return to User Home. Unclamp, let the bit drop back onto the material (Z0), and re-clamp.

## Step 6 — Mill

 * Plug in the Milling Head, set the spindle speed dial (the original guide uses setting 4 for the test file), and switch it on. Twist the e-stop to release it and power up.
 * Check once more that the machine is at X0 Y0 Z0 with the bit resting on the material.
 * Start the job with your hand on the e-stop. Never reach into BoXZY while the bit is spinning.
 * Pausing the job in Repetier-Server stops motion but **does not stop the router**. In an emergency, use the physical e-stop, which cuts power to the Milling Head and BoXZY.

## Step 7 — Finish

 * Switch off the Milling Head, wait for the bit to stop, and unplug it before removing the material.
 * Vacuum chips out of the frame and the ball screws.
