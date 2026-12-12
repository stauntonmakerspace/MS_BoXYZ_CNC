# BoXZY controller firmware

KinetiGear's fork of [Repetier-Firmware](https://github.com/repetier/Repetier-Firmware)
(0.92 series; it reports `BoXZY_Repetier_0.10`) for the BoXZY controller. The
controller is an Arduino Mega 2560 with an Ultimaker v1.5.7 I/O shield
(`MOTHERBOARD 37`). License: GPLv3.

Note: the official "Updating your firmware" guide (`docs/Upgrading_firmware.md`)
links to *upstream* Repetier-Firmware. That code has no BoXZY configuration, no
tool-head detection and no laser support. Flash this tree instead.

## Provenance

The vendor never published a git repo. The firmware went out as zip files from the
boxzy.dozuki.com wiki, and the copies here come from the community archive
[chappy1978/Boxzy-](https://github.com/chappy1978/Boxzy-). Git history in this
directory records each step:

| Commit | Content |
|--------|---------|
| Vendor build 12-21-15 | `12-21 Firmware/BoXZY_update_12-21-15`, unmodified |
| Vendor build 3019 | `BoXZY_update_3019.zip` (2019-01-03), unmodified |
| Link fix | `stepperWait` marked `used` so it links with avr-gcc 7.x LTO |
| Heated-bed flag | `HAVE_HEATED_BED` overridable at build time |

The vendor's `BoXZY_update_3019_Have_heated_Bed.zip` is identical to build 3019
except for `HAVE_HEATED_BED 1` and `HEATED_BED_PID_INTEGRAL_DRIVE_MIN 255`.
`make firmware HEATED_BED=1` reproduces it.

Other archives:

- [chappy1978/BoxzyGrbl](https://github.com/chappy1978/BoxzyGrbl): a community
  port of grbl-Mega-5X (Grbl 1.1f) to the same board. It is an alternative for CNC-only use,
  with no laser raster or 3D printing support.

## BoXZY-specific changes vs. Repetier

- **Tool-head detection** (`Printer::BoXZY_head`): reads the hotend thermistor
  input (A8). The milling head has no sensor and reads ≤ 0 °C. The laser head shorts
  the input and reads ≥ 340 °C. A 500 ms debounce applies, and the laser shuts off
  when its head is removed.
- **Laser raster streaming** (`BoXZYLaser.*`, `gcode.cpp`, `motion.cpp`):
  `L<pct>` words are queued in a 1700-entry ring buffer. The next
  G0(with L)/G1/G2/G3 move consumes them as a virtual Bresenham axis, so power is
  stepped evenly along the move. PWM goes out on D7 (the fan output). D2 (the hotend
  heater) drives the laser's cooling fan at 50 %.
- **Fan/heater compensation**: the extruder dead-time controller raises heater
  drive as the part-cooling fan speeds up.

## Building and flashing

From the repo root:

```sh
make firmware                        # build/firmware/standard/BoXZY.ino.hex
make firmware HEATED_BED=1           # build/firmware/heated-bed/BoXZY.ino.hex
arduino-cli board list               # find the port
make upload PORT=/dev/cu.usbmodemXXXX
```

Flash with BoXZY's **main power off** and USB connected. EEPROM values override
compiled defaults, so after flashing, load or re-check the EEPROM settings
(`firmware/eeprom/*.epr`) in Repetier-Host.
