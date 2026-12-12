#!/usr/bin/env python3
"""Tests for boxzy_post.py using mock FreeCAD objects. Run: python3 tools/freecad/test_boxzy_post.py"""

import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boxzy_post as post  # noqa: E402


class Cmd:
    def __init__(self, name, **params):
        self.Name = name
        self.Parameters = params


class Obj:
    def __init__(self, label, cmds, active=True):
        self.Label = label
        self.Active = active
        self.Path = type("P", (), {"Commands": cmds})()


def run(cmds, args="", objs=None):
    gcode, warnings = post.convert(objs or [Obj("op", cmds)], args)
    body = [l for l in gcode.splitlines() if not l.startswith(";")]
    return body, gcode, warnings


TC = [Cmd("M6", T=1), Cmd("M3", S=10000)]


class TestBoxzyPost(unittest.TestCase):
    def test_header_and_no_homing(self):
        body, gcode, _ = run(TC + [Cmd("G0", Z=5)])
        self.assertEqual(body[:2], ["G21", "G90"])
        self.assertNotIn("G28", gcode)
        self.assertNotIn("G92", "\n".join(body))
        self.assertNotIn("M84", gcode)

    def test_feeds_converted_and_restored_after_rapid(self):
        body, _, _ = run(TC + [
            Cmd("G0", X=10, Y=10, Z=5),
            Cmd("G1", Z=-1, F=5),            # 5 mm/s = 300 mm/min
            Cmd("G1", X=20, F=10),           # 600 mm/min
            Cmd("G1", Y=20),                 # modal 600, no F needed
            Cmd("G0", Z=5),
            Cmd("G1", Z=-1),                 # must re-send 600 after the rapid
        ])
        self.assertEqual(body[2:], [
            "G0 X10 Y10 Z5 F2400", "G1 Z-1 F300", "G1 X20 F600", "G1 Y20",
            "G0 Z5 F2400", "G1 Z-1 F600"])

    def test_comments_are_semicolon_and_colon_free(self):
        _, gcode, _ = run([Cmd("(Tool: 1/4in endmill (T1))")] + TC)
        for line in gcode.splitlines():
            self.assertNotIn("(", line)
            if line.startswith(";"):
                self.assertNotIn(":", line)
        self.assertIn("; Tool - 1/4in endmill T1", gcode)

    def test_spindle_is_comment_only(self):
        body, gcode, _ = run(TC + [Cmd("M5")])
        self.assertFalse(any(l.startswith("M3") or l.startswith("M5") for l in body))
        self.assertIn("Router ON", gcode)

    def test_pause_for_router_option(self):
        body, _, _ = run(TC, "--pause-for-router")
        self.assertIn("@pause Switch the router on, then resume", body)

    def test_single_tool_enforced(self):
        with self.assertRaises(post.PostError):
            run(TC + [Cmd("G1", X=1, F=5), Cmd("M6", T=2)])

    def test_toolchange_pause_when_allowed(self):
        body, _, _ = run(TC + [Cmd("G1", X=1, F=5), Cmd("M6", T=2), Cmd("G1", X=2)],
                         "--allow-toolchange")
        i = body.index("@pause Change to tool T2, re-zero Z with G92 Z0, then resume")
        self.assertEqual(body[i + 1], "G1 X2 F300")  # feed re-sent after the pause

    def test_helix_is_split_into_lines(self):
        # Full circle of radius 2 about (0, 0), dropping 1 mm: the firmware
        # ignores Z in arcs, so this must come out as G1 moves.
        body, _, _ = run(TC + [Cmd("G0", X=2, Y=0, Z=0),
                               Cmd("G2", X=2, Y=0, Z=-1, I=-2, J=0, K=0, F=5)])
        moves = body[body.index("G0 X2 Y0 Z0 F2400") + 1:]
        self.assertFalse(any(m.startswith(("G2", "G3")) for m in moves))
        self.assertGreater(len(moves), 20)
        self.assertTrue(moves[0].endswith("F300"))
        self.assertTrue(moves[-1].startswith("G1 X2 Y0 Z-1"))
        zs, prev = [], None
        for m in moves:
            w = dict((t[0], float(t[1:])) for t in m.split()[1:])
            self.assertAlmostEqual(math.hypot(w["X"], w["Y"]), 2, delta=0.002)
            if prev is not None:
                # clockwise: the cross product of successive points is negative
                self.assertLess(prev[0] * w["Y"] - prev[1] * w["X"], 0)
            prev = (w["X"], w["Y"])
            zs.append(w["Z"])
        self.assertEqual(zs, sorted(zs, reverse=True))

    def test_helix_r_format(self):
        # Quarter circle CCW from (10, 0) to (0, 10), R10: centre (0, 0).
        body, _, _ = run(TC + [Cmd("G0", X=10, Y=0, Z=0),
                               Cmd("G3", X=0, Y=10, Z=-2, R=10, F=5)])
        mid = [m for m in body if m.startswith("G1")][len(body) // 4]
        w = dict((t[0], float(t[1:])) for t in mid.split()[1:])
        self.assertAlmostEqual(math.hypot(w["X"], w["Y"]), 10, delta=0.002)
        self.assertGreater(w["X"], 0)
        self.assertGreater(w["Y"], 0)

    def test_flat_arc_with_z_word_stays_an_arc(self):
        body, _, _ = run(TC + [Cmd("G0", X=10, Y=0, Z=-1),
                               Cmd("G3", X=0, Y=10, Z=-1, I=-10, J=0, F=5)])
        self.assertEqual(body[-1], "G3 X0 Y10 Z-1 I-10 J0 F300")

    def test_arcs_ij(self):
        body, _, _ = run(TC + [Cmd("G0", X=10, Y=0, Z=0), Cmd("G3", X=0, Y=10, I=-10, J=0, K=0, F=5)])
        self.assertEqual(body[-1], "G3 X0 Y10 I-10 J0 F300")

    def test_drill_g81_g98_expanded(self):
        body, _, _ = run(TC + [Cmd("G0", Z=10), Cmd("G98"),
                               Cmd("G81", X=5, Y=5, Z=-3, R=2, F=2),
                               Cmd("G81", X=15, Y=5, Z=-3, R=2, F=2), Cmd("G80")])
        self.assertEqual(body[2:], [
            "G0 Z10 F2400",
            "G0 X5 Y5", "G0 Z2", "G1 Z-3 F120", "G0 Z10 F2400",
            "G0 X15 Y5", "G0 Z2", "G1 Z-3 F120", "G0 Z10 F2400"])

    def test_drill_g83_peck_g99(self):
        body, _, _ = run(TC + [Cmd("G0", Z=10), Cmd("G99"),
                               Cmd("G83", X=0, Y=0, Z=-5, R=1, Q=2.5, F=2)])
        self.assertEqual(body[2:], [
            "G0 Z10 F2400", "G0 X0 Y0", "G0 Z1",
            "G1 Z-1.5 F120", "G0 Z1 F2400",
            "G0 Z-1.25", "G1 Z-4 F120", "G0 Z1 F2400",
            "G0 Z-3.75", "G1 Z-5 F120", "G0 Z1 F2400"])

    def test_g82_dwell_seconds_to_ms(self):
        body, _, _ = run(TC + [Cmd("G0", Z=10), Cmd("G82", X=0, Y=0, Z=-1, R=1, P=0.5, F=2)])
        self.assertIn("G4 P500", body)

    def test_unsupported_and_disturbing_commands_dropped_with_warning(self):
        body, gcode, warnings = run(TC + [Cmd("G28"), Cmd("G54"), Cmd("G43", H=1), Cmd("M84")])
        self.assertEqual(body, ["G21", "G90"])
        self.assertTrue(any("G28" in w for w in warnings))
        self.assertIn("; WARNING", gcode)

    def test_feed_limit_warning(self):
        _, _, warnings = run(TC + [Cmd("G1", X=10, F=60)])  # 3600 mm/min
        self.assertTrue(any("XY limit" in w for w in warnings))

    def test_missing_feed_is_error(self):
        with self.assertRaises(post.PostError):
            run(TC + [Cmd("G1", X=1)])

    def test_inactive_operation_skipped(self):
        objs = [Obj("tc", TC), Obj("off", [Cmd("G1", X=99, F=5)], active=False),
                Obj("on", [Cmd("G1", X=1, F=5)])]
        body, _, _ = run(None, objs=objs)
        self.assertNotIn("G1 X99 F300", body)
        self.assertIn("G1 X1 F300", body)

    def test_plane_other_than_xy_rejected(self):
        with self.assertRaises(post.PostError):
            run(TC + [Cmd("G18")])

    def test_export_writes_file_and_returns_gcode(self):
        with tempfile.TemporaryDirectory() as d:
            fn = os.path.join(d, "out.nc")
            g = post.export([Obj("op", TC + [Cmd("G1", X=1, F=5)])], fn, "")
            with open(fn) as f:
                self.assertEqual(f.read(), g)
        self.assertEqual(post.export([Obj("op", TC)], "-", ""), g.replace("G1 X1 F300\n", ""))

    def test_line_length(self):
        _, gcode, _ = run([Cmd("(" + "x" * 200 + ")")] + TC + [Cmd("G1", X=123.456789, Y=98.7654321, Z=-1.234, F=5)])
        self.assertTrue(all(len(l) <= 90 for l in gcode.splitlines()))


if __name__ == "__main__":
    unittest.main()
