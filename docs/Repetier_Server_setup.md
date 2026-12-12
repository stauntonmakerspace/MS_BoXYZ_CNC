# Using BoXZY with Repetier-Server

The BoXZY Interface (the Windows-only, customized Repetier-Host that came with BoXZY) is discontinued, and its download links no longer work. Repetier-Server replaces it. It runs on a small computer next to BoXZY, such as a Raspberry Pi, and you control it from a web browser on any Mac, PC, tablet or phone. It works with the firmware already on your BoXZY (`BoXZY_Repetier_0.10`), so nothing needs to be flashed.

What Repetier-Server covers:

 * 3D printing: slice on your computer, upload, print.
 * CNC milling: upload your CAM G-code, set User Home from the console, run. See [CNC milling with Repetier-Server](CNC_milling_with_Repetier_Server.md).
 * Laser cutting and vector engraving: convert the laser G-code with `tools/boxzy_laser.py`, then upload and run. See [Laser cutting with Repetier-Server](Laser_cutting_with_Repetier_Server.md).
 * Not covered: the BoXZY Interface's image-etching tab (photo rastering). Laser G-code that the BoXZY Interface already generated still runs unchanged.

## Step 1 — Install Repetier-Server

 * Recommended: a Raspberry Pi permanently connected to BoXZY's USB port. Install Repetier-Server (the free edition is enough) using the Raspberry Pi image or package from repetier-server.com.
 * Alternatively, install Repetier-Server directly on the Mac or PC that is connected to BoXZY.
 * Open a browser at `http://<server-address>:3344`.

## Step 2 — Add BoXZY as a printer

Create a new printer and enter these settings. The values come from the BoXZY firmware (`firmware/BoXZY/Configuration.h`).

| Setting | Value |
|---|---|
| Name | BoXZY |
| Firmware | Repetier-Firmware |
| Connection | Serial |
| Port | Raspberry Pi/Linux: `/dev/ttyACM0`, or better the stable `/dev/serial/by-id/...` path. Mac: `/dev/cu.usbmodem...` |
| Baud rate | 115200 |
| Protocol | ASCII. Do not use binary: the binary protocol cannot carry BoXZY's `L` laser word. |
| Receive cache size | 127 (the firmware has a 128-byte serial buffer). Lower it if you see communication errors. |
| Printer type | Cartesian |
| X / Y / Z range | X 0–165, Y 0–165, Z 0–165 mm |
| Home position | X min, Y min, Z min (0, 0, 0). BoXZY homes to the back left with the platform all the way up. |
| Extruders | 1; filament 1.75 mm; max temperature 230 °C |
| Heated bed | None. Only if the heated-bed upgrade is installed: yes, max 120 °C, with firmware built using `make firmware HEATED_BED=1`. |
| Manual move speed | XY 2400 mm/min, Z 1200 mm/min (the firmware maximums are 40 and 20 mm/s) |

 * Open the printer's G-code scripts and make sure nothing runs automatically at the start of a job, at its end, or on pause. An automatic `G28` (home) would erase the User Home you set for milling and laser work. Put any start or end commands in the G-code file instead.

## Step 3 — Check the connection

 * Connect the printer, open the console and send `M115`. The reply should include `FIRMWARE_NAME:BoXZY_Repetier_0.10`.
 * Send `M205` to list the EEPROM settings, or open the server's EEPROM editor. Check X/Y steps per mm = 160, Z = 320, and a travel length of 165 mm on each axis. Reference copies are in `firmware/eeprom/`.
 * Fit an attachment head and connect its quick-change cable. The firmware reports the head it detects (for example "BoXZY Laser Head detected") in the console log.

## Step 4 — 3D printing

 * Import the BoXZY slicer profiles from `config/slicer/` into PrusaSlicer or Slic3r. Use `BoXZY_Slic3r_bundle_2016-06-13.ini`, via *File → Import → Import Config Bundle*. See `config/README.md`.
 * Level the Leveling Platform as described in the [3D printing guide](3D_printing_guide.md).
 * Slice, upload the G-code to Repetier-Server and start the job. The firmware only heats the hotend when the 3D printing head is detected.

## Step 5 — Stopping

 * The red physical e-stop on the Power Station is always the primary stop. It is the only stop that cuts power to the Milling Head (router).
 * The emergency-stop button in Repetier-Server sends `M112`. The firmware acts on it as soon as it is received, ahead of queued commands. It stops the motors, turns the heaters off and switches the laser off. You will need to reconnect and home afterwards.

## Step 6 — Flashing firmware

 * Deactivate or disconnect the printer in Repetier-Server before flashing, otherwise it holds the USB port.
 * Build and flash from this repository with `make upload PORT=...`, with BoXZY's main power off. See `firmware/README.md`.
