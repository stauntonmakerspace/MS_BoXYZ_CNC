# Using BoXZY with Repetier-Server

The BoXZY Interface (the Windows-only, customized Repetier-Host that came with BoXZY) is discontinued, and its download links no longer work. Repetier-Server replaces it. It runs on a small computer next to BoXZY, such as a Raspberry Pi, and you control it from a web browser on any Mac, PC, tablet or phone. It works with the firmware already on your BoXZY (`BoXZY_Repetier_0.10`), so nothing needs to be flashed.

What Repetier-Server covers:

 * 3D printing: slice on your computer, upload, print.
 * CNC milling: upload your CAM G-code, set User Home from the console, run. See [CNC milling with Repetier-Server](CNC_milling_with_Repetier_Server.md).
 * Laser cutting and vector engraving: export directly with the [BoXZY LightBurn device](../config/BoXZY-LightBurn.lbdev), then upload and run. See [Laser cutting with Repetier-Server](Laser_cutting_with_Repetier_Server.md).
 * Not covered: the BoXZY Interface's image-etching tab (photo rastering). Laser G-code that the BoXZY Interface already generated still runs unchanged.

## Step 1 — Install Repetier-Server

 * **Recommended:** a Raspberry Pi left permanently connected to BoXZY's USB port. Download the Raspberry Pi image (or the package for an existing Raspberry Pi OS install) from repetier-server.com. The free edition is enough.
 * **Alternative:** install Repetier-Server for macOS or Windows on the computer that is plugged into BoXZY. The machine can only be used while that computer is on.
 * Plug BoXZY's USB cable into the server and switch BoXZY's main power on.
 * From any computer on the same network, open `http://<server-address>:3344` in a browser. On the Pi itself, use `http://localhost:3344`.

## Step 2 — Add BoXZY with the configuration wizard

Click **+ Add new Printer** to start the configuration wizard. Enter the values below at each step. They come from the BoXZY firmware (`firmware/BoXZY/Configuration.h`). Exact labels can differ slightly between Repetier-Server versions.

**Wizard step 1 — Naming**

 * Name: `BoXZY`

**Wizard step 2 — Connecting printer**

| Field | Value |
|---|---|
| Firmware | **Repetier-Firmware** |
| Connection method | **Serial Connection** |
| Port | Raspberry Pi/Linux: prefer the stable `/dev/serial/by-id/usb-...` entry; otherwise `/dev/ttyACM0` (genuine Arduino) or `/dev/ttyUSB0` (clone). Mac: `/dev/cu.usbmodem...` or `/dev/cu.usbserial-...` |
| Baud rate | **115200**. Autodetect also works, but a fixed value is more reliable. |
| Input buffer size | **127**. The firmware has a 128-byte serial buffer. If the wizard's connection test suggests a lower value, use that. |

 * If the port is not listed, unplug and replug the USB cable, then refresh. On a Pi, `ls /dev/serial/by-id/` lists it.
 * Let the wizard run its connection test. It should detect the firmware.

**Wizard step 3 — Geometry**

| Field | Value |
|---|---|
| Printer type / bed shape | Cartesian, rectangular |
| X min / max | 0 / 165 mm |
| Y min / max | 0 / 165 mm |
| Z min / max | 0 / 165 mm |
| Home position | X min, Y min, Z min (0, 0, 0). BoXZY homes to the back left with the platform all the way up. |

**Wizard step 4 — Extruders and bed**

| Field | Value |
|---|---|
| Number of extruders | 1 |
| Filament diameter | 1.75 mm |
| Heated bed | **No.** Only choose yes (max 120 °C) if the heated-bed upgrade is installed **and** the firmware was built with `make firmware HEATED_BED=1`. |

**Wizard step 5 — Features**

 * Fan installed: **Yes**. This is the 3D printing part-cooling fan. With the laser head fitted, the firmware ignores fan commands.
 * Main power switchable by software: **No**.
 * Click **Finish Wizard**.

## Step 3 — Adjust the printer settings

Open the printer's settings (the gear or *Printer Settings* for BoXZY) and check these, then click **Save Configuration**:

| Setting | Value | Why |
|---|---|---|
| Communication protocol | **ASCII**, not binary (if the option is shown) | The binary protocol cannot carry BoXZY's `L` laser word. |
| Input buffer size | 127 | Matches the firmware's serial buffer. Lower it if you see resends or timeouts. |
| Extruder max temperature | 230 °C | The hotend's rated maximum. The firmware cuts off at 275 °C. |
| Manual move speeds | XY 2400 mm/min, Z 1200 mm/min | The firmware's maximum feedrates (40 and 20 mm/s). Faster jogs are capped anyway. |
| G-Codes → Event Dependent | **Empty.** No commands run on connect, on job start or end, or on pause. | An automatic `G28` (home) would erase the User Home you set for milling and laser work. Put any start or end commands in the job's G-code instead. |

Pausing a job in Repetier-Server stops motion only. It does **not** switch off the router or the hotend, so leave the pause script empty and use the physical e-stop in an emergency.

## Step 4 — Check the connection and back up the EEPROM

 * Connect, open the **Console** and send `M115`. The reply should include `FIRMWARE_NAME:BoXZY_Repetier_0.10`.
 * Open **Printer EEPROM** (available because the firmware is Repetier-Firmware). Check X and Y steps per mm = 160, Z = 320, and a max length of 165 mm on each axis. Reference copies are in `firmware/eeprom/`.
 * Click **Export EEPROM Data** and keep the file (for example in `firmware/eeprom/`), so the machine's current settings can be restored after a firmware flash.
 * Send `G28` with no head fitted and confirm all three axes home to their minimum switches: the head goes to the back-left and the platform all the way up.
 * Jog to check directions: **+X moves the head toward the front** and **+Y moves it to the right**. Repetier-Server's controls draw X left-to-right, so they show the machine as seen from its left side. That is normal for BoXZY, not a wiring fault.
 * Fit an attachment head and connect its quick-change cable. The console log should report the detected head (for example "BoXZY Laser Head detected").

## Step 5 — 3D printing

 * Import the BoXZY slicer profiles from `config/slicer/` into PrusaSlicer or Slic3r. Use `BoXZY_Slic3r_bundle_2016-06-13.ini`, via *File → Import → Import Config Bundle*. See `config/README.md`.
 * Level the Leveling Platform as described in the [3D printing guide](3D_printing_guide.md).
 * Slice, upload the G-code to Repetier-Server and start the job. The firmware only heats the hotend when the 3D printing head is detected.

## Step 6 — Stopping

 * The red physical e-stop on the Power Station is always the primary stop. It is the only stop that cuts power to the Milling Head (router).
 * The emergency-stop button in Repetier-Server sends `M112`. The firmware acts on it as soon as it is received, ahead of queued commands. It stops the motors, turns the heaters off and switches the laser off. You will need to reconnect and home afterwards.

## Step 7 — Flashing firmware

 * Deactivate or disconnect the printer in Repetier-Server before flashing, otherwise it holds the USB port.
 * Build and flash from this repository with `make upload PORT=...`, with BoXZY's main power off. See `firmware/README.md`.
