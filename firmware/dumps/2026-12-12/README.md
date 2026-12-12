# Controller dump, 2026-12-12

Read off our BoXZY's Arduino Mega 2560 over USB through its stk500v2
bootloader. This is the firmware that was actually on the machine; it reports
`FIRMWARE_NAME:BoXZY_Repetier_0.10`.

| File | Contents |
|------|----------|
| `flash.bin` | Full flash, raw (application + bootloader at 0x3E000). avrdude drops trailing `0xFF`, so it is 261,406 bytes, not 262,144. |
| `flash.hex` | Same flash, Intel hex. |
| `eeprom.bin` | Full 4 KB EEPROM (Repetier settings, binary layout). |

Fuses: lfuse `0xFF`, hfuse `0xD8`, efuse `0xFD` (stock Mega 2560). Lock: `0xFF`.

SHA-256:

```
be8a8e05e3a0c77e2b8e9e89480607f3f1ed5c3ea7117f4b8dde8933da9990bf  flash.bin
e14f7c87bb6a3cb3eaef0bd07b8e980b5adbad3d05fcf73bb9245767d6ff1bba  eeprom.bin
```

Read with:

```sh
avrdude -p atmega2560 -c wiring -b 115200 -P /dev/cu.usbmodemXXXX \
  -U flash:r:flash.bin:r -U flash:r:flash.hex:i -U eeprom:r:eeprom.bin:r
```

Restore (main power off, USB connected):

```sh
avrdude -p atmega2560 -c wiring -b 115200 -P /dev/cu.usbmodemXXXX \
  -D -U flash:w:flash.hex:i -U eeprom:w:eeprom.bin:r
```
