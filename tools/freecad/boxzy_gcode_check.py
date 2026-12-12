#!/usr/bin/env python3
"""Check a BoXZY milling G-code file before you run it.

    python3 tools/freecad/boxzy_gcode_check.py part.gcode
    python3 tools/freecad/boxzy_gcode_check.py --stock 100x80x6 part.gcode

Runs the program on paper, from User Home (X0 Y0 Z0 = the job origin), and
reports:

  * what the BoXZY firmware (Repetier 0.92) would misread or that would undo
    the User Home: '(...)' comments, ':' outside a ';' comment, over-long
    lines, G28/G92/M84, tool changes, M3/M4/M5, canned drill cycles, inches
  * rapid (G0) moves sideways while the bit is below the stock top (Z < 0)
  * helical arcs (G2/G3 with a Z move): the firmware ignores their Z
  * feeds above the machine's limits, cutting moves with no feed
  * with --stock L x W x T: cuts outside the board, or deeper than the board
    plus --spoilboard (default 0.5 mm)
  * the extents of the job, which must fit in BoXZY's 165 mm travel, and a
    rough run time (feeds only; no acceleration)

Exit status: 0 = no errors (warnings may still be printed), 1 = errors,
2 = usage / file error.

Works on any BoXZY milling file (FreeCAD's boxzy post, Fusion 360's BoXZY
post, hand-written). It is a sanity check, not a simulator: always do an air
pass too.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from dataclasses import dataclass, field

TRAVEL = 165.0          # mm, X/Y/Z, firmware X_MAX_LENGTH etc.
FEED_LIMIT_XY = 2400.0  # mm/min (MAX_FEEDRATE_X/Y = 40 mm/s)
FEED_LIMIT_Z = 1200.0   # mm/min (MAX_FEEDRATE_Z = 20 mm/s)
MAX_LINE = 90           # firmware MAX_CMD_SIZE 96, minus line number / checksum
RAPID_CLEARANCE = 0.5   # warn about sideways rapids lower than this above Z0
EPS = 1e-6

WORD = re.compile(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")

# Commands the firmware runs (or that are harmless) in a milling program.
OK_G = {0, 1, 2, 3, 4, 21, 90, 91}
FORBIDDEN = {
    ("G", 28): "homes the machine: the User Home is lost and Z drives the platform up",
    ("G", 92): "resets the User Home in the middle of the program",
    ("G", 20): "inches: the firmware only does mm (G21)",
    ("M", 84): "turns the motors off: the position is lost",
    ("M", 18): "turns the motors off: the position is lost",
    ("M", 3): "the router is switched by hand; on a laser head M3 fires the laser",
    ("M", 4): "the router is switched by hand; on a laser head M4 fires the laser",
    ("M", 5): "the router is switched by hand",
    ("M", 6): "BoXZY has no tool changer: post one file per tool",
}
for _g in (81, 82, 83, 73, 80):
    FORBIDDEN[("G", _g)] = "canned drilling cycles are not in the firmware: use the boxzy post"


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    lines: int = 0
    moves: int = 0
    bbox_all: list[float] | None = None   # xmin, xmax, ymin, ymax, zmin, zmax
    bbox_cut: list[float] | None = None   # moves with the bit below Z0
    cut_mm: float = 0.0
    rapid_mm: float = 0.0
    seconds: float = 0.0
    _seen: set = field(default_factory=set)

    def error(self, n: int, msg: str) -> None:
        self._add(self.errors, n, msg)

    def warn(self, n: int, msg: str) -> None:
        self._add(self.warnings, n, msg)

    def _add(self, bucket, n, msg):
        # Report each kind of problem a few times, not on every line.
        count = sum(1 for k in self._seen if k[0] == msg)
        self._seen.add((msg, n))
        if count < 3:
            bucket.append(f"line {n}: {msg}" if n else msg)
        elif count == 3:
            bucket.append(f"... more lines like this: {msg}")


def _grow(box, p):
    if box is None:
        return [p[0], p[0], p[1], p[1], p[2], p[2]]
    for i, v in enumerate(p):
        box[2 * i] = min(box[2 * i], v)
        box[2 * i + 1] = max(box[2 * i + 1], v)
    return box


def _arc_points(start, end, i, j, clockwise, step=1.0):
    """Points along an XY arc (with linear Z), excluding the start."""
    cx, cy = start[0] + i, start[1] + j
    r = math.hypot(start[0] - cx, start[1] - cy)
    a0 = math.atan2(start[1] - cy, start[0] - cx)
    a1 = math.atan2(end[1] - cy, end[0] - cx)
    sweep = a1 - a0
    if clockwise and sweep >= -EPS:
        sweep -= 2 * math.pi
    elif not clockwise and sweep <= EPS:
        sweep += 2 * math.pi
    length = abs(sweep) * r
    n = max(4, int(length / step))
    pts = []
    for k in range(1, n + 1):
        a = a0 + sweep * k / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a),
                    start[2] + (end[2] - start[2]) * k / n))
    return pts, math.hypot(length, end[2] - start[2])


def _radius_to_center(start, end, r, clockwise):
    """I, J for an R-format arc."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    d = math.hypot(dx, dy)
    if d < EPS or abs(r) < d / 2 - 1e-4:
        return None
    h = math.sqrt(max(r * r - d * d / 4, 0))
    # Short arc for positive R; the sign picks the side.
    sign = -1 if clockwise else 1
    if r < 0:
        sign = -sign
    mx, my = start[0] + dx / 2, start[1] + dy / 2
    cx = mx - sign * h * dy / d
    cy = my + sign * h * dx / d
    return cx - start[0], cy - start[1]


def check(text: str, stock=None, spoilboard=0.5) -> Report:
    rep = Report()
    pos = [0.0, 0.0, 0.0]
    absolute = True
    feed = None          # current firmware feed, mm/min

    for n, raw in enumerate(text.splitlines(), 1):
        rep.lines += 1
        line = raw.strip()
        if not line:
            continue
        if line.startswith("@"):
            continue  # Repetier-Server host command (@pause)
        code = line.split(";", 1)[0].strip()
        if len(raw) > MAX_LINE:
            rep.error(n, f"line is {len(raw)} characters; the firmware takes {MAX_LINE}")
        if "(" in code:
            rep.error(n, "'(...)' comment: the firmware does not understand it; use ';'")
        elif ":" in code:
            rep.error(n, "':' ends the line in the firmware; the rest would be lost")
        if not code:
            continue
        code = code.upper()
        words = WORD.findall(code)
        leftovers = WORD.sub("", code).strip()
        if leftovers and "(" not in code:
            rep.warn(n, f"unrecognised text '{leftovers}'")
        if not words:
            continue
        p = {}
        cmds = []
        for letter, value in words:
            v = float(value)
            if letter in "GMT":
                cmds.append((letter, v))
            else:
                p[letter] = v

        motion = None
        for letter, v in cmds:
            key = (letter, int(v)) if v == int(v) else (letter, v)
            if key in FORBIDDEN:
                rep.error(n, f"{letter}{value_str(v)}: {FORBIDDEN[key]}")
            elif letter == "T":
                rep.error(n, f"T{value_str(v)}: {FORBIDDEN[('M', 6)]}")
            elif letter == "G" and key[1] in (0, 1, 2, 3):
                motion = key[1]
            elif letter == "G" and key[1] == 90:
                absolute = True
            elif letter == "G" and key[1] == 91:
                absolute = False
            elif letter == "G" and key[1] in OK_G:
                pass
            elif letter == "G" and key[1] in (17, 40, 49, 54, 94, 98, 99):
                rep.warn(n, f"G{value_str(v)} is not in the firmware; it is ignored")
            elif letter == "M" and key[1] in (0, 1, 2, 30, 117):
                pass
            else:
                rep.warn(n, f"{letter}{value_str(v)}: not a milling command the firmware knows")

        if "F" in p:
            if p["F"] <= 0:
                rep.error(n, "feed F must be positive")
            else:
                feed = p["F"]
        if motion is None:
            if any(k in p for k in "XYZ") and not cmds:
                rep.warn(n, "coordinates without a G command")
            continue

        target = list(pos)
        for i, ax in enumerate("XYZ"):
            if ax in p:
                target[i] = p[ax] if absolute else pos[i] + p[ax]
        moved_xy = abs(target[0] - pos[0]) > EPS or abs(target[1] - pos[1]) > EPS
        moved_z = abs(target[2] - pos[2]) > EPS
        if not moved_xy and not moved_z:
            continue
        rep.moves += 1

        if motion == 0:
            if moved_xy and min(pos[2], target[2]) < -EPS:
                rep.error(n, f"rapid G0 sideways with the bit in the material (Z{value_str(min(pos[2], target[2]))})")
            elif moved_xy and min(pos[2], target[2]) < RAPID_CLEARANCE - EPS:
                rep.warn(n, f"rapid G0 sideways only {value_str(min(pos[2], target[2]))} mm above the stock")
            pts = [tuple(target)]
            length = math.dist(pos, target)
            rep.rapid_mm += length
        else:
            if feed is None:
                rep.error(n, f"G{motion} with no feed rate (F) set")
            if motion in (2, 3):
                if moved_z:
                    rep.error(n, f"G{motion} arc also moves Z: the firmware moves arcs in X/Y only and "
                                 "makes the Z move afterwards (use the boxzy post, which splits helices)")
                if "R" in p:
                    ij = _radius_to_center(pos, target, p["R"], motion == 2)
                    if ij is None:
                        rep.error(n, "arc radius R is too small for the endpoints")
                        ij = (0.0, 0.0)
                else:
                    ij = (p.get("I", 0.0), p.get("J", 0.0))
                    r0 = math.hypot(*ij)
                    r1 = math.hypot(target[0] - pos[0] - ij[0], target[1] - pos[1] - ij[1])
                    if abs(r0 - r1) > max(0.01, 0.002 * r0):
                        rep.error(n, f"arc end is not on the circle (radius {r0:.3f} vs {r1:.3f})")
                if not moved_xy:
                    # full circle
                    pts, length = _arc_points(pos, [pos[0] + 2 * ij[0], pos[1] + 2 * ij[1], target[2]],
                                              ij[0], ij[1], motion == 2)
                    more, l2 = _arc_points(pts[-1], target, -ij[0], -ij[1], motion == 2)
                    pts += more
                    length += l2
                else:
                    pts, length = _arc_points(pos, target, ij[0], ij[1], motion == 2)
            else:
                pts = [tuple(target)]
                length = math.dist(pos, target)
            if feed:
                z_part = abs(target[2] - pos[2]) / length if length else 0
                if moved_z and feed > FEED_LIMIT_Z + EPS and z_part > 0.5:
                    rep.warn(n, f"feed F{value_str(feed)} on a mostly-Z move is above the Z limit "
                                f"{value_str(FEED_LIMIT_Z)}; the firmware will slow it down")
                elif feed > FEED_LIMIT_XY + EPS:
                    rep.warn(n, f"feed F{value_str(feed)} is above the XY limit {value_str(FEED_LIMIT_XY)}; "
                                "the firmware will slow it down")
                rep.seconds += length / feed * 60.0
            rep.cut_mm += length

        prev = tuple(pos)
        for pt in [prev] + pts:
            rep.bbox_all = _grow(rep.bbox_all, pt)
        seg = [prev] + pts
        for a, b in zip(seg, seg[1:]):
            if min(a[2], b[2]) < -EPS:
                rep.bbox_cut = _grow(rep.bbox_cut, a if a[2] < -EPS else b)
                rep.bbox_cut = _grow(rep.bbox_cut, b if b[2] < -EPS else a)
        if motion == 0:
            rate = FEED_LIMIT_Z if moved_z and not moved_xy else min(feed or FEED_LIMIT_XY, FEED_LIMIT_XY)
            rep.seconds += math.dist(pos, target) / rate * 60.0
        pos = target

    _check_extents(rep, stock, spoilboard)
    return rep


def value_str(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _check_extents(rep: Report, stock, spoilboard):
    if rep.bbox_all is None:
        rep.error(0, "no moves in the file")
        return
    x0, x1, y0, y1, z0, z1 = rep.bbox_all
    for name, lo, hi in (("X", x0, x1), ("Y", y0, y1), ("Z", z0, z1)):
        if hi - lo > TRAVEL:
            rep.error(0, f"the job spans {hi - lo:.1f} mm in {name}; BoXZY travels {TRAVEL:.0f} mm")
    if x0 < -EPS or y0 < -EPS:
        rep.warn(0, "the job goes to negative X or Y: behind or left of User Home. Make sure "
                    "User Home is far enough from the back-left corner of the travel.")
    if z1 > 50:
        rep.warn(0, f"the job lifts the bit {z1:.1f} mm above the stock; check the Z travel")
    if stock:
        length, width, thick = stock
        if rep.bbox_cut:
            cx0, cx1, cy0, cy1, cz0, _ = rep.bbox_cut
            # bbox_cut is the bit's centre line; the bit itself is wider.
            if cx0 < -EPS or cy0 < -EPS or cx1 > length + EPS or cy1 > width + EPS:
                rep.error(0, f"the bit's centre goes outside the {value_str(length)} x {value_str(width)} "
                             f"stock while cutting (X {cx0:.2f}..{cx1:.2f}, Y {cy0:.2f}..{cy1:.2f})")
        if z0 < -(thick + spoilboard) - EPS:
            rep.error(0, f"the job cuts to Z{value_str(z0)}: more than {value_str(spoilboard)} mm "
                         f"through the {value_str(thick)} mm stock (into the platform)")
        elif z0 < -thick - EPS:
            rep.warn(0, f"the job cuts {value_str(-thick - z0)} mm below the stock: put a spoilboard under it")


def summary(rep: Report, path: str) -> str:
    out = [f"{path}: {rep.lines} lines, {rep.moves} moves"]
    if rep.bbox_all:
        x0, x1, y0, y1, z0, z1 = rep.bbox_all
        out.append(f"  extents   X {x0:.2f} .. {x1:.2f}   Y {y0:.2f} .. {y1:.2f}   Z {z0:.2f} .. {z1:.2f}")
        out.append("            (from User Home; +X = toward the front, +Y = to the right)")
    if rep.bbox_cut:
        x0, x1, y0, y1, z0, _ = rep.bbox_cut
        out.append(f"  cutting   X {x0:.2f} .. {x1:.2f}   Y {y0:.2f} .. {y1:.2f}   deepest Z {z0:.2f}"
                   "   (bit centre)")
    mins, secs = divmod(int(round(rep.seconds)), 60)
    out.append(f"  distance  {rep.cut_mm / 1000:.2f} m cutting, {rep.rapid_mm / 1000:.2f} m rapid;"
               f" about {mins} min {secs:02d} s")
    for w in rep.warnings:
        out.append(f"  WARNING  {w}")
    for e in rep.errors:
        out.append(f"  ERROR    {e}")
    out.append("  OK - no errors. Still do an air pass." if not rep.errors
               else f"  {len(rep.errors)} error(s): do not run this file.")
    return "\n".join(out)


def _stock(s: str):
    try:
        parts = [float(v) for v in re.split(r"[x*,]", s.lower())]
    except ValueError:
        parts = []
    if len(parts) != 3 or min(parts) <= 0:
        raise argparse.ArgumentTypeError("use LENGTHxWIDTHxTHICKNESS in mm, e.g. 100x80x6")
    return tuple(parts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="+", help="G-code files")
    ap.add_argument("--stock", type=_stock, metavar="LxWxT",
                    help="board size in mm (X length x Y width x thickness), origin at its back-left top corner")
    ap.add_argument("--spoilboard", type=float, default=0.5,
                    help="how far below the stock a through cut may go (mm, default 0.5)")
    args = ap.parse_args(argv)
    status = 0
    for path in args.files:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError as e:
            print(f"{path}: {e}", file=sys.stderr)
            return 2
        rep = check(text, args.stock, args.spoilboard)
        print(summary(rep, path))
        if rep.errors:
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
