#!/usr/bin/env python3
"""Convert standard laser G-code to BoXZY firmware G-code.

The BoXZY firmware (BoXZY_Repetier_0.10) only fires the laser through its own
`L<percent>` word: an `L` on a G1 move sets the laser power for that move, and
the laser switches off when the move ends. M3/M4/M5 are not supported, and
M106 is ignored while the laser head is fitted.

This tool reads G-code from laser CAM software (LightBurn, LaserGRBL,
Inkscape laser plugins, Fusion 360 and so on) and rewrites it:

  * M3/M4 [S] / M5 and M106 [S] / M107 set the laser state; they are removed
  * inline S words on moves (GRBL style) set the power; they are removed
  * cutting moves (G1 with X/Y motion while the laser is on) get L<percent>
  * G2/G3 arcs are linearized, because the firmware only powers the first
    segment of an arc
  * modal lines like "X10 Y5" get an explicit G0/G1 (the firmware rejects
    lines without a G/M command)
  * comments, line numbers and checksums are stripped, keeping lines well
    under the firmware's 96-character limit

Usage:
  boxzy_laser.py input.gcode -o output.gcode [--s-max 1000] [--max-power 100]
"""

from __future__ import annotations

import argparse
import math
import re
import sys

WORD = re.compile(r"([A-Za-z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
MAX_LINE = 80  # firmware MAX_CMD_SIZE is 96; leave room for N/checksum


class ConvertError(Exception):
    pass


def fmt(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def strip_comments(line: str) -> str:
    line = re.sub(r"\([^)]*\)", "", line)
    line = line.split(";", 1)[0]
    line = re.sub(r"\*\d+\s*$", "", line)  # checksum
    return line.strip()


class Converter:
    def __init__(self, s_max: float, max_power: float, seg_mm: float):
        self.s_max = s_max
        self.max_power = max_power
        self.seg_mm = seg_mm
        self.laser_on = False
        self.s = 0.0
        self.motion = 0  # modal G0/G1/G2/G3
        self.absolute = True
        self.inches = False
        self.pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}
        self.out: list[str] = []
        self.stats = {"cuts": 0, "arcs": 0, "dropped": {}}
        self.max_pct = 0.0

    # --- helpers ------------------------------------------------------------
    def pct(self) -> float:
        p = max(0.0, min(100.0, self.s / self.s_max * 100.0))
        return min(p, self.max_power)

    def emit(self, line: str) -> None:
        if len(line) > MAX_LINE:
            raise ConvertError(f"output line too long ({len(line)} chars): {line}")
        self.out.append(line)

    def drop(self, what: str) -> None:
        self.stats["dropped"][what] = self.stats["dropped"].get(what, 0) + 1

    def move(self, g: int, words: dict[str, float], lpct: float | None) -> None:
        parts = [f"G{g}"]
        for ax in "XYZ":
            if ax in words:
                parts.append(f"{ax}{fmt(words[ax])}")
        if "F" in words:
            parts.append(f"F{fmt(words['F'])}")
        if lpct is not None:
            parts.append(f"L{fmt(round(lpct, 1))}")
            self.stats["cuts"] += 1
            self.max_pct = max(self.max_pct, lpct)
        self.emit(" ".join(parts))

    def target(self, words: dict[str, float]) -> dict[str, float]:
        t = dict(self.pos)
        for ax in "XYZ":
            if ax in words:
                t[ax] = words[ax] if self.absolute else self.pos[ax] + words[ax]
        return t

    # --- main ---------------------------------------------------------------
    def line(self, raw: str, lineno: int) -> None:
        text = strip_comments(raw)
        if not text or text.startswith("%"):
            return
        words_list = [(k.upper(), float(v)) for k, v in WORD.findall(text)]
        words_list = [(k, v) for k, v in words_list if k != "N"]
        if not words_list:
            return

        gs = [int(v) for k, v in words_list if k == "G" and v == int(v)]
        ms = [int(v) for k, v in words_list if k == "M" and v == int(v)]
        words = {k: v for k, v in words_list if k not in ("G", "M")}

        # Laser on/off commands.
        for m in ms:
            if m in (3, 4):
                self.laser_on = True
                if "S" in words:
                    self.s = words["S"]
            elif m == 5:
                self.laser_on = False
            elif m == 106:
                self.s = words.get("S", 255.0)
                self.laser_on = self.s > 0
            elif m == 107:
                self.laser_on = False
            elif m in (2, 30, 7, 8, 9):  # program end, air assist/coolant
                self.drop(f"M{m}")
            else:
                self.emit(" ".join([f"M{m}"] + [f"{k}{fmt(v)}" for k, v in words.items()]))
        if ms:
            return

        for g in gs:
            if g in (0, 1, 2, 3):
                self.motion = g
            elif g == 90:
                self.absolute = True
            elif g == 91:
                self.absolute = False
            elif g == 20:
                self.inches = True
            elif g == 21:
                self.inches = False
            elif g == 17:
                pass
            elif g in (18, 19):
                raise ConvertError(f"line {lineno}: only the XY plane (G17) is supported")
        passthrough = [g for g in gs if g not in (0, 1, 2, 3, 17)]
        for g in passthrough:
            if g in (90, 91, 20, 21):
                self.emit(f"G{g}")
            elif g in (28, 92, 4):
                self.emit(" ".join([f"G{g}"] + [f"{k}{fmt(v)}" for k, v in words.items()]))
                if g in (28, 92):
                    for ax in "XYZ":
                        if ax in words:
                            self.pos[ax] = words[ax]
                    if g == 28 and not any(a in words for a in "XYZ"):
                        self.pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}
                return
            else:
                self.drop(f"G{g}")

        has_motion_words = any(a in words for a in "XYZIJR")
        if not has_motion_words:
            if "F" in words:
                self.emit(f"G{1 if self.motion in (1, 2, 3) else self.motion} F{fmt(words['F'])}")
            if "S" in words:
                self.s = words["S"]
            return

        if "S" in words:  # GRBL inline power
            self.s = words["S"]

        tgt = self.target(words)
        firing = self.laser_on and self.s > 0
        moves_xy = tgt["X"] != self.pos["X"] or tgt["Y"] != self.pos["Y"]

        if self.motion in (2, 3):
            self.arc(words, tgt, firing, lineno)
        else:
            lpct = self.pct() if (self.motion == 1 and firing and moves_xy) else None
            if lpct is not None and lpct <= 0:
                lpct = None
            self.move(self.motion, words, lpct)
        self.pos = tgt

    def arc(self, words, tgt, firing, lineno):
        if "R" in words:
            raise ConvertError(f"line {lineno}: R-form arcs are not supported; use I/J output")
        cx = self.pos["X"] + words.get("I", 0.0)
        cy = self.pos["Y"] + words.get("J", 0.0)
        r = math.hypot(self.pos["X"] - cx, self.pos["Y"] - cy)
        a0 = math.atan2(self.pos["Y"] - cy, self.pos["X"] - cx)
        a1 = math.atan2(tgt["Y"] - cy, tgt["X"] - cx)
        sweep = a1 - a0
        if self.motion == 2 and sweep >= 0:
            sweep -= 2 * math.pi
        if self.motion == 3 and sweep <= 0:
            sweep += 2 * math.pi
        seg = self.seg_mm / (25.4 if self.inches else 1.0)
        n = max(1, math.ceil(abs(sweep) * r / seg))
        lpct = self.pct() if firing else None
        if lpct is not None and lpct <= 0:
            lpct = None
        g = 1 if lpct is not None else 0
        z0 = self.pos["Z"]
        for i in range(1, n + 1):
            a = a0 + sweep * i / n
            pt = {
                "X": cx + r * math.cos(a) if i < n else tgt["X"],
                "Y": cy + r * math.sin(a) if i < n else tgt["Y"],
                "Z": z0 + (tgt["Z"] - z0) * i / n,
            }
            w = {"X": pt["X"], "Y": pt["Y"]}
            if tgt["Z"] != z0:
                w["Z"] = pt["Z"]
            if not self.absolute:
                prev = self.pos if i == 1 else last
                w = {k: pt[k] - prev[k] for k in w}
            if i == 1 and "F" in words:
                w["F"] = words["F"]
            self.move(g, w, lpct)
            last = pt
        self.stats["arcs"] += 1


def convert(lines, s_max=1000.0, max_power=100.0, seg_mm=0.5, source="input"):
    c = Converter(s_max, max_power, seg_mm)
    c.out.append(f"; BoXZY laser G-code converted from {source} by tools/boxzy_laser.py")
    c.out.append(f"; S max {fmt(s_max)} -> L100; power cap {fmt(max_power)}%")
    for i, raw in enumerate(lines, 1):
        c.line(raw, i)
    c.out.append("M42 L0")  # make sure the laser is off
    return c.out, c


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input", help="laser G-code file (from LightBurn, Inkscape, ...)")
    ap.add_argument("-o", "--output", help="output file (default: <input>.boxzy.gcode)")
    ap.add_argument("--s-max", type=float, default=None,
                    help="S value that means 100%% power (default 1000; 255 if the file uses M106)")
    ap.add_argument("--max-power", type=float, default=100.0,
                    help="cap laser power at this percentage (default 100)")
    ap.add_argument("--segment", type=float, default=0.5,
                    help="arc linearization segment length in mm (default 0.5)")
    a = ap.parse_args(argv)

    with open(a.input, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    s_max = a.s_max
    if s_max is None:
        uses_m106 = any(re.match(r"\s*(N\d+\s+)?M106\b", l, re.I) for l in lines)
        s_max = 255.0 if uses_m106 else 1000.0

    try:
        out, c = convert(lines, s_max, a.max_power, a.segment, source=a.input.rsplit("/", 1)[-1])
    except ConvertError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    dst = a.output or re.sub(r"(\.[^./]+)?$", ".boxzy.gcode", a.input, count=1)
    with open(dst, "w") as f:
        f.write("\n".join(out) + "\n")

    print(f"wrote {dst}: {c.stats['cuts']} laser moves, {c.stats['arcs']} arcs linearized, "
          f"max power {fmt(round(c.max_pct, 1))}% (S max {fmt(s_max)})", file=sys.stderr)
    if c.stats["dropped"]:
        print("dropped: " + ", ".join(f"{k}×{v}" for k, v in c.stats["dropped"].items()),
              file=sys.stderr)
    if c.stats["cuts"] == 0:
        print("warning: no laser moves found. Is the laser turned on with M3/M4/M106 and S > 0?",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
