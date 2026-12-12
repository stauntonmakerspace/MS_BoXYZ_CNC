#!/usr/bin/env python3
"""Tests for boxzy_laser.py. Run: python3 tools/test_boxzy_laser.py"""

import math
import re
import unittest

from boxzy_laser import ConvertError, convert


def body(lines, **kw):
    out, _ = convert(lines, **kw)
    return [l for l in out if not l.startswith(";")]


class TestConvert(unittest.TestCase):
    def test_m3_power_and_cut_moves(self):
        out = body(["G21", "G90", "G0 X10 Y10", "M3 S500", "G1 X20 Y10 F600", "G1 X20 Y20", "M5", "G0 X0 Y0"])
        self.assertEqual(out, ["G21", "G90", "G0 X10 Y10", "G1 X20 Y10 F600 L50", "G1 X20 Y20 L50",
                               "G0 X0 Y0", "M42 L0"])

    def test_grbl_inline_s_and_modal_lines(self):
        out = body(["M4 S0", "G1 X5 Y5 S0 F1000", "X10 S800", "Y10", "G0 X0"])
        self.assertEqual(out, ["G1 X5 Y5 F1000", "G1 X10 L80", "G1 Y10 L80", "G0 X0", "M42 L0"])

    def test_m106_defaults_and_s_max(self):
        out = body(["M106 S128", "G1 X1 Y0", "M107", "G1 X2"], s_max=255)
        self.assertEqual(out[0], "G1 X1 Y0 L50.2")
        self.assertEqual(out[1], "G1 X2")

    def test_z_only_move_does_not_fire(self):
        out = body(["M3 S1000", "G1 Z-1", "G1 X5"])
        self.assertEqual(out[:2], ["G1 Z-1", "G1 X5 L100"])

    def test_power_cap(self):
        out = body(["M3 S1000", "G1 X5"], max_power=60)
        self.assertEqual(out[0], "G1 X5 L60")

    def test_comments_line_numbers_checksums_stripped(self):
        out = body(["N10 G1 X1 (comment) ; trailing *45", "; only comment", "(paren)"])
        self.assertEqual(out, ["G1 X1", "M42 L0"])

    def test_dropped_end_and_air_assist(self):
        out, c = convert(["M8", "M3 S1000", "G1 X1", "M9", "M2"])
        self.assertIn("M8", c.stats["dropped"])
        self.assertNotIn("M2", "\n".join(out))

    def test_arc_linearized_and_each_segment_powered(self):
        out = body(["G0 X10 Y0", "M3 S1000", "G3 X0 Y10 I-10 J0 F300"], seg_mm=1.0)
        segs = [l for l in out if l.startswith("G1")]
        self.assertGreaterEqual(len(segs), 15)  # quarter circle r=10 ~ 15.7 mm
        self.assertTrue(all(l.endswith("L100") for l in segs))
        self.assertIn("F300", segs[0])
        self.assertTrue(segs[-1].startswith("G1 X0 Y10"))
        for l in segs:  # all points on the circle
            x, y = (float(re.search(a + r"(-?[\d.]+)", l).group(1)) for a in "XY")
            self.assertAlmostEqual(math.hypot(x, y), 10, delta=0.01)

    def test_cw_arc_direction(self):
        out = body(["G0 X0 Y10", "M3 S1000", "G2 X10 Y0 I0 J-10"], seg_mm=2.0)
        first = out[1]  # after G0
        x = float(re.search(r"X(-?[\d.]+)", first).group(1))
        self.assertGreater(x, 0)  # clockwise from (0,10) heads toward +X

    def test_r_arc_rejected(self):
        with self.assertRaises(ConvertError):
            convert(["M3 S1000", "G2 X10 Y0 R5"])

    def test_relative_mode(self):
        out = body(["G91", "M3 S1000", "G1 X5", "G1 X5", "G0 Y5"])
        self.assertEqual(out, ["G91", "G1 X5 L100", "G1 X5 L100", "G0 Y5", "M42 L0"])

    def test_lines_fit_firmware_buffer(self):
        out = body(["M3 S1000", "G1 X123.456789 Y98.7654321 Z-1.23456 F1234.5678"])
        self.assertTrue(all(len(l) <= 80 for l in out))


if __name__ == "__main__":
    unittest.main()
