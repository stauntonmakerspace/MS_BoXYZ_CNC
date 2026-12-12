#!/usr/bin/env python3
"""Tests for boxzy_gcode_check.py.  Run: python3 tools/freecad/test_boxzy_gcode_check.py"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from boxzy_gcode_check import check  # noqa: E402

GOOD = """; test
G21
G90
G0 Z5 F2400
G0 X10 Y10
G1 Z-1 F120
G1 X20 F600
G2 X30 Y20 I0 J10
G3 X20 Y30 I-10 J0
G1 X10 Y30
G0 Z5 F2400
"""


def has(msgs, text):
    return any(text in m for m in msgs)


class CheckTest(unittest.TestCase):
    def test_good_file(self):
        rep = check(GOOD, stock=(50, 50, 6))
        self.assertEqual(rep.errors, [])
        self.assertEqual(rep.warnings, [])
        x0, x1, y0, y1, z0, z1 = rep.bbox_cut
        self.assertAlmostEqual(z0, -1)
        self.assertAlmostEqual(x1, 30, places=2)
        self.assertAlmostEqual(y1, 30, places=2)
        self.assertGreater(rep.seconds, 0)

    def test_arc_extents_include_bulge(self):
        # Half circle from (0,0) to (20,0) about (10,0), clockwise: bulges to Y+10.
        rep = check("G1 Z-1 F100\nG2 X20 Y0 I10 J0\n")
        self.assertAlmostEqual(rep.bbox_cut[3], 10, places=1)

    def test_r_arc(self):
        rep = check("G1 Z-1 F100\nG2 X20 Y0 R10\n")
        self.assertEqual(rep.errors, [])
        self.assertAlmostEqual(rep.bbox_cut[3], 10, places=1)

    def test_helical_arc(self):
        rep = check("G0 X10 F2400\nG1 Z0 F100\nG2 X10 Y0 Z-1 I-10 J0\n")
        self.assertTrue(has(rep.errors, "arc also moves Z"))
        self.assertAlmostEqual(rep.bbox_cut[4], -1)

    def test_bad_arc(self):
        rep = check("G1 Z-1 F100\nG2 X20 Y0 I5 J0\n")
        self.assertTrue(has(rep.errors, "not on the circle"))

    def test_paren_comment_and_colon(self):
        rep = check("(Tool: endmill)\nG1 X1 F100 ; ok: here\nM117 a:b\n")
        self.assertTrue(has(rep.errors, "'(...)' comment"))
        self.assertTrue(has(rep.errors, "':' ends the line"))
        self.assertEqual(len(rep.errors), 2)  # ':' inside a ';' comment is fine

    def test_forbidden(self):
        rep = check("G28\nG92 X0\nM84\nT1 M6\nM3 S10000\nG81 X1 Y1 Z-1 R1 F100\n")
        for text in ("G28", "G92", "M84", "T1", "M6", "M3", "G81"):
            self.assertTrue(has(rep.errors, text), text)

    def test_rapid_in_material(self):
        rep = check("G1 Z-1 F100\nG0 X10\n")
        self.assertTrue(has(rep.errors, "rapid G0 sideways"))
        rep = check("G1 Z-1 F100\nG0 Z-0.5\n")  # straight up is fine
        self.assertEqual(rep.errors, [])
        rep = check("G0 Z0.2\nG0 X10\n")
        self.assertTrue(has(rep.warnings, "only 0.2 mm above"))

    def test_no_feed(self):
        rep = check("G1 X10\n")
        self.assertTrue(has(rep.errors, "no feed rate"))

    def test_feed_limits(self):
        rep = check("G1 X10 F3000\nG1 Z-5 F1500\n")
        self.assertTrue(has(rep.warnings, "XY limit"))
        self.assertTrue(has(rep.warnings, "Z limit"))

    def test_stock_and_depth(self):
        rep = check("G1 Z-1 F100\nG1 X60\n", stock=(50, 50, 6))
        self.assertTrue(has(rep.errors, "outside the 50 x 50 stock"))
        rep = check("G1 Z-6.3 F100\n", stock=(50, 50, 6))
        self.assertEqual(rep.errors, [])
        self.assertTrue(has(rep.warnings, "spoilboard"))
        rep = check("G1 Z-7 F100\n", stock=(50, 50, 6))
        self.assertTrue(has(rep.errors, "into the platform"))

    def test_travel(self):
        rep = check("G0 X170 F2400\n")
        self.assertTrue(has(rep.errors, "BoXZY travels 165"))

    def test_relative(self):
        rep = check("G91\nG1 Z-1 F100\nG1 X5\nG1 X5\nG90\n")
        self.assertAlmostEqual(rep.bbox_cut[1], 10)

    def test_long_line(self):
        rep = check("G1 X1 F100 ; " + "x" * 100 + "\n")
        self.assertTrue(has(rep.errors, "characters"))

    def test_host_commands_and_repeats(self):
        rep = check("@pause Switch the router on\n" + "G28\n" * 10 + "G0 X1\n")
        self.assertEqual(len(rep.errors), 4)  # 3 + "more lines like this"


if __name__ == "__main__":
    unittest.main()
