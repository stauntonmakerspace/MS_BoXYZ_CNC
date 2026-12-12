# -*- coding: utf-8 -*-
# ***************************************************************************
# *   BoXZY post processor for the FreeCAD CAM (Path) workbench             *
# *                                                                         *
# *   Target: BoXZY stock firmware, BoXZY_Repetier_0.10 (Repetier 0.92),    *
# *   streamed through Repetier-Server.                                     *
# *                                                                         *
# *   Install: copy this file into FreeCAD's macro directory, then pick     *
# *   "boxzy" as the Job's post processor.                                  *
# *                                                                         *
# *   License: LGPL-2.1-or-later (same as FreeCAD's bundled posts)          *
# ***************************************************************************
"""BoXZY post processor for FreeCAD CAM.

Writes G-code that the BoXZY firmware (Repetier 0.92 fork) accepts safely:

  * one command per line, with spaces between words; no line numbers
  * ';' comments only. The firmware does not understand '(...)' comments and
    treats ':' as an end of line, so a comment like '(Tool: ...)' would be
    run as commands.
  * metric, absolute coordinates (G21, G90), feeds in mm/min
  * G0 rapids get an explicit feed, because the firmware runs G0 at the last
    G1 feed rate; the next cutting move gets its feed back
  * drilling cycles G81/G82/G83 are expanded into G0/G1 moves (the firmware
    has no canned cycles)
  * helical arcs (G2/G3 that also move Z: Helix holes, helical ramp entries)
    are split into short G1 moves. The firmware's arcs move X and Y only; it
    applies the Z of an arc on the next straight move, so a helix would cut
    a flat circle at the starting height. Flat arcs stay G2/G3.
  * no G28, no G92, no M84: the User Home you set with G92 is preserved
  * the router is switched by hand, so M3/M4/M5 become comments
  * tool changes: one tool per file (error otherwise), or with
    --allow-toolchange a Repetier-Server '@pause' so you can swap the bit and
    re-zero Z
"""

from __future__ import annotations

import argparse
import math
import shlex

TOOLTIP = """BoXZY (Repetier firmware) post processor.
Outputs ';' comments, explicit G0 feeds, expanded drill cycles, and no
homing. Router on/off is manual. One tool per file unless --allow-toolchange.
"""

UNITS = "G21"  # read by FreeCAD's legacy-post wrapper

parser = argparse.ArgumentParser(prog="boxzy", add_help=False)
parser.add_argument("--rapid-feed", type=float, default=2400.0,
                    help="feed rate in mm/min used for G0 moves (default 2400; the firmware caps Z at 1200)")
parser.add_argument("--allow-toolchange", action="store_true",
                    help="allow several tools in one file; insert an @pause at each change")
parser.add_argument("--pause-for-router", action="store_true",
                    help="insert an @pause where the program switches the spindle on")
parser.add_argument("--no-comments", action="store_true", help="omit comments")
parser.add_argument("--precision", type=int, default=3, help="decimal places (default 3)")
TOOLTIP_ARGS = parser.format_help()

MAX_LINE = 90  # firmware MAX_CMD_SIZE is 96 including line number and checksum
FEED_LIMIT_XY = 2400.0  # 40 mm/s
FEED_LIMIT_Z = 1200.0   # 20 mm/s
ARC_TOLERANCE = 0.01    # mm, max deviation of a split helix from the true arc
ARC_MAX_SEGMENT = 1.0   # mm, max length of a split helix segment in XY

# Commands dropped silently (modal settings the firmware doesn't have and that
# need no translation).
IGNORED = {
    "G17", "G40", "G43", "G49", "G54", "G55", "G56", "G57", "G58", "G59",
    "G59.1", "G59.2", "G59.3", "G61", "G61.1", "G64", "G80", "G94",
    "G20", "G21", "M2", "M02", "M30", "M7", "M07", "M8", "M08", "M9", "M09",
}


class PostError(Exception):
    pass


class BoxzyWriter:
    """Translate a stream of (name, params) commands into BoXZY G-code.

    Parameters are in FreeCAD's internal units: mm, and mm/s for F.
    """

    def __init__(self, rapid_feed=2400.0, allow_toolchange=False,
                 pause_for_router=False, comments=True, precision=3):
        self.rapid_feed = rapid_feed
        self.allow_toolchange = allow_toolchange
        self.pause_for_router = pause_for_router
        self.comments = comments
        self.precision = precision
        self.lines: list[str] = []
        self.warnings: list[str] = []
        self.pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}
        self.known: set[str] = set()  # axes whose position has been programmed
        self.absolute = True
        self.cur_f = None   # feed the firmware currently has (mm/min)
        self.cut_f = None   # last programmed cutting feed (mm/min)
        self.tool = None
        self.retract_mode = "G98"
        self.cycle_init_z = None
        self._warned = set()

    # --- output helpers --------------------------------------------------------
    def num(self, v: float) -> str:
        s = f"{v:.{self.precision}f}".rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s

    def emit(self, line: str) -> None:
        if len(line) > MAX_LINE:
            raise PostError(f"line too long for the firmware ({len(line)} chars): {line}")
        self.lines.append(line)

    def comment(self, text: str) -> None:
        if not self.comments:
            return
        text = text.replace("(", "").replace(")", "").replace(":", " -").strip()
        if text:
            self.emit(("; " + text)[:MAX_LINE])

    def warn(self, text: str) -> None:
        if text not in self._warned:
            self._warned.add(text)
            self.warnings.append(text)

    def feed_word(self, f: float | None) -> str:
        if f is None or f == self.cur_f:
            return ""
        self.cur_f = f
        return f" F{self.num(f)}"

    # --- moves -------------------------------------------------------------------
    def target(self, p: dict) -> dict:
        t = dict(self.pos)
        for ax in "XYZ":
            if ax in p:
                t[ax] = p[ax] if self.absolute else self.pos[ax] + p[ax]
        return t

    def axes(self, p: dict, keys="XYZ") -> str:
        return "".join(f" {k}{self.num(p[k])}" for k in keys if k in p)

    def rapid(self, p: dict) -> None:
        if not any(k in p for k in "XYZ"):
            return
        t = self.target(p)
        if all(k in self.known and t[k] == self.pos[k] for k in "XYZ" if k in p):
            return  # already there
        self.emit("G0" + self.axes(p) + self.feed_word(self.rapid_feed))
        self.pos = t
        self.known.update(k for k in "XYZ" if k in p)

    def cut(self, name: str, p: dict) -> None:
        if "F" in p:
            f = p["F"] * 60.0  # mm/s -> mm/min
            if f > 0:
                self.cut_f = f
        if self.cut_f is None:
            raise PostError(f"{name} without a feed rate: set feeds in the Tool Controller")
        if not any(k in p for k in "XYZ"):
            return
        t = self.target(p)
        if t["Z"] != self.pos["Z"] and self.cut_f > FEED_LIMIT_Z:
            self.warn(f"feed {self.num(self.cut_f)} mm/min on a Z move exceeds the BoXZY Z limit "
                      f"({self.num(FEED_LIMIT_Z)}); the firmware will cap it")
        elif self.cut_f > FEED_LIMIT_XY:
            self.warn(f"feed {self.num(self.cut_f)} mm/min exceeds the BoXZY XY limit "
                      f"({self.num(FEED_LIMIT_XY)}); the firmware will cap it")
        words = self.axes(p)
        if name in ("G2", "G3"):
            if "R" in p:
                words += f" R{self.num(p['R'])}"
            else:
                words += self.axes(p, "IJ")
        self.emit(name + words + self.feed_word(self.cut_f))
        self.pos = t
        self.known.update(k for k in "XYZ" if k in p)

    def helix(self, name: str, p: dict) -> None:
        """Split a G2/G3 that changes Z into G1 segments (see module doc)."""
        if "F" in p and p["F"] > 0:
            self.cut_f = p["F"] * 60.0
        if self.cut_f is None:
            raise PostError(f"{name} without a feed rate: set feeds in the Tool Controller")
        s, t = dict(self.pos), self.target(p)
        cw = name == "G2"
        if "R" in p:
            dx, dy = t["X"] - s["X"], t["Y"] - s["Y"]
            d = math.hypot(dx, dy)
            r = abs(p["R"])
            if d < 1e-9 or r < d / 2 - 1e-4:
                raise PostError(f"{name} with R{self.num(p['R'])} cannot reach its end point")
            h = math.sqrt(max(r * r - d * d / 4, 0.0))
            side = (-1 if cw else 1) * (-1 if p["R"] < 0 else 1)
            cx = s["X"] + dx / 2 - side * h * dy / d
            cy = s["Y"] + dy / 2 + side * h * dx / d
        else:
            cx, cy = s["X"] + p.get("I", 0.0), s["Y"] + p.get("J", 0.0)
        r = math.hypot(s["X"] - cx, s["Y"] - cy)
        if r < 1e-9:
            raise PostError(f"{name} with zero radius")
        a0 = math.atan2(s["Y"] - cy, s["X"] - cx)
        sweep = math.atan2(t["Y"] - cy, t["X"] - cx) - a0
        if cw and sweep >= -1e-9:
            sweep -= 2 * math.pi   # also a full circle (end = start)
        elif not cw and sweep <= 1e-9:
            sweep += 2 * math.pi
        max_angle = 2 * math.acos(1 - ARC_TOLERANCE / r) if r > ARC_TOLERANCE else math.pi / 2
        n = max(1, math.ceil(abs(sweep) / max_angle), math.ceil(abs(sweep) * r / ARC_MAX_SEGMENT))
        for k in range(1, n + 1):
            if k == n:
                x, y, z = t["X"], t["Y"], t["Z"]
            else:
                a = a0 + sweep * k / n
                x, y = cx + r * math.cos(a), cy + r * math.sin(a)
                z = s["Z"] + (t["Z"] - s["Z"]) * k / n
            q = {"X": x, "Y": y, "Z": z}
            if not self.absolute:
                q = {ax: q[ax] - self.pos[ax] for ax in "XYZ"}
            self.cut("G1", q)

    def drill(self, name: str, p: dict) -> None:
        if not self.absolute:
            raise PostError("drilling cycles need absolute mode (G90)")
        if "R" not in p or "Z" not in p:
            raise PostError(f"{name} needs R and Z")
        if "F" in p and p["F"] > 0:
            self.cut_f = p["F"] * 60.0
        if self.cut_f is None:
            raise PostError(f"{name} without a feed rate")
        if self.cycle_init_z is None:
            self.cycle_init_z = self.pos["Z"]
        r, bottom = p["R"], p["Z"]
        self.comment(f"{name} X{self.num(p.get('X', self.pos['X']))} Y{self.num(p.get('Y', self.pos['Y']))}"
                     f" to Z{self.num(bottom)}")
        if self.pos["Z"] < r:
            self.rapid({"Z": r})
        xy = {k: p[k] for k in "XY" if k in p}
        if xy:
            self.rapid(xy)
        self.rapid({"Z": r})
        if name == "G83":
            q = p.get("Q", 0.0)
            if q <= 0:
                raise PostError("G83 needs a positive peck depth Q")
            depth = r
            while depth > bottom:
                nxt = max(depth - q, bottom)
                if depth < r:
                    self.rapid({"Z": depth + 0.25})  # back down near the last depth
                self.cut("G1", {"Z": nxt})
                self.rapid({"Z": r})  # clear chips
                depth = nxt
        else:
            self.cut("G1", {"Z": bottom})
            if name == "G82" and p.get("P", 0) > 0:
                self.emit(f"G4 P{int(round(p['P'] * 1000))}")  # FreeCAD P is seconds
        self.rapid({"Z": self.cycle_init_z if self.retract_mode == "G98" else r})

    # --- dispatch ----------------------------------------------------------------
    def command(self, name: str, p: dict) -> None:
        name = name.strip().upper() if not name.startswith("(") else name
        if name.startswith("("):
            self.comment(name.strip("()"))
            return
        if name in ("G81", "G82", "G83"):
            self.drill(name, p)
            return
        if name not in ("G98", "G99"):
            self.cycle_init_z = None if name in ("G0", "G00", "G1", "G01", "G2", "G02",
                                                   "G3", "G03", "G80") else self.cycle_init_z
        if name in ("G0", "G00"):
            self.rapid(p)
        elif name in ("G1", "G01"):
            self.cut("G1", p)
        elif name in ("G2", "G02", "G3", "G03"):
            if "K" in p and "I" not in p and "J" not in p:
                raise PostError("arcs outside the XY plane (G18/G19) are not supported")
            name = "G2" if name in ("G2", "G02") else "G3"
            if "Z" in p and self.target(p)["Z"] != self.pos["Z"]:
                self.helix(name, p)
            else:
                self.cut(name, p)
        elif name in ("G18", "G19"):
            raise PostError(f"{name}: only the XY plane (G17) is supported")
        elif name == "G90":
            self.absolute = True
            self.emit("G90")
        elif name == "G91":
            self.absolute = False
            self.emit("G91")
        elif name in ("G98", "G99"):
            self.retract_mode = name
        elif name in ("G4", "G04"):
            self.emit(f"G4 P{int(round(p.get('P', 0) * 1000))}")
        elif name in ("M6", "M06"):
            self.tool_change(int(p.get("T", 0)))
        elif name in ("M3", "M03", "M4", "M04"):
            rpm = p.get("S")
            self.comment("Router ON" + (f" - {int(rpm)} rpm requested; set the dial" if rpm else ""))
            if self.pause_for_router:
                self.emit("@pause Switch the router on, then resume")
        elif name in ("M5", "M05"):
            self.comment("Router OFF - switch it off by hand when the job ends")
        elif name in ("M0", "M00", "M1", "M01"):
            self.emit("@pause Program pause")
        elif name in IGNORED:
            return
        elif name in ("G28", "G92", "M84", "M18"):
            self.warn(f"{name} dropped: it would disturb the User Home set with G92")
        else:
            self.warn(f"{name} not supported by the BoXZY firmware; dropped")

    def tool_change(self, t: int) -> None:
        if self.tool is None or t == self.tool:
            self.tool = t
            self.comment(f"Tool T{t}")
            return
        if not self.allow_toolchange:
            raise PostError(
                f"tool change T{self.tool} -> T{t}: BoXZY has no tool changer. Post one file per "
                "tool, or add --allow-toolchange to pause for a manual change")
        self.tool = t
        self.comment(f"Tool change to T{t}")
        self.emit(f"@pause Change to tool T{t}, re-zero Z with G92 Z0, then resume")
        self.cur_f = None  # resend the feed after the pause

    def header(self, title: str) -> None:
        self.comment(f"BoXZY G-code from FreeCAD - {title}")
        self.comment("Run with User Home set - G92 X0 Y0 Z0 at the job origin")
        self.emit("G21")
        self.emit("G90")

    def footer(self) -> None:
        for w in self.warnings:
            self.comment("WARNING " + w)
        self.comment("End - router off by hand")


def _commands(obj):
    """Commands of a FreeCAD object, with its placement applied when possible."""
    try:
        import PathScripts.PathUtils as PathUtils
        return PathUtils.getPathWithPlacement(obj).Commands
    except Exception:
        return obj.Path.Commands


def _active(obj) -> bool:
    try:
        import Path.Base.Util as PathUtil
        return PathUtil.opProperty(obj, "Active") is not False
    except Exception:
        return getattr(obj, "Active", True) is not False


def convert(objects, argstring: str = "", title: str = "job") -> tuple[str, list[str]]:
    args = parser.parse_args(shlex.split(argstring or ""))
    w = BoxzyWriter(rapid_feed=args.rapid_feed, allow_toolchange=args.allow_toolchange,
                    pause_for_router=args.pause_for_router, comments=not args.no_comments,
                    precision=args.precision)
    w.header(title)
    for obj in objects:
        if not hasattr(obj, "Path") or not _active(obj):
            continue
        label = getattr(obj, "Label", "")
        if label:
            w.comment(f"Operation {label}")
        for c in _commands(obj):
            w.command(c.Name, dict(c.Parameters))
    w.footer()
    return "\n".join(w.lines) + "\n", w.warnings


def _job_label(objects) -> str:
    """Label of the Job the objects belong to, for the file header."""
    try:
        import PathScripts.PathUtils as PathUtils
    except Exception:
        return "job"
    for obj in objects:
        # FreeCAD 26+ passes Postable wrappers; the document object is .source
        src = getattr(obj, "source", None) or obj
        try:
            job = PathUtils.findParentJob(src)
        except Exception:
            job = None
        if job is not None and getattr(job, "Label", ""):
            return job.Label
    return "job"


def export(objectslist, filename, argstring):
    """FreeCAD legacy post-processor entry point (FreeCAD 0.21, 1.x, 26.x)."""
    try:
        import FreeCAD
        console = FreeCAD.Console
    except Exception:  # running outside FreeCAD (tests)
        console = None
    try:
        gcode, warnings = convert(objectslist, argstring, _job_label(objectslist))
    except PostError as e:
        if console:
            console.PrintError(f"BoXZY post: {e}\n")
        raise
    if console:
        for wmsg in warnings:
            console.PrintWarning(f"BoXZY post: {wmsg}\n")
    if filename and filename != "-":
        with open(filename, "w", newline="\n") as f:
            f.write(gcode)
    return gcode
