"""Run with Python and inkex 1.4.1 in the development environment."""

import io
import unittest
from pathlib import Path

import inkex

from boxzy_export import BoXZYExport, generate


def drawing(content, viewbox="0 0 100 100"):
    data = f'''<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm"
              viewBox="{viewbox}">{content}</svg>'''
    return inkex.load_svg(io.BytesIO(data.encode())).getroot()


class TestExport(unittest.TestCase):
    def test_save_copy_defaults(self):
        output = io.BytesIO()
        BoXZYExport().run([str(Path(__file__).with_name("boxzy-test.svg"))], output=output)
        self.assertEqual(output.getvalue().decode().splitlines(), [
            "M42 L0", "G21", "G90", "G0 X5.000 Y5.000 F1200",
            "G1 X25.000 Y5.000 F300 L0", "G1 X25.000 Y15.000 F300 L0",
            "G1 X5.000 Y15.000 F300 L0", "G1 X5.000 Y5.000 F300 L0",
            "M400", "M42 L0"])

    def test_offset_scale_and_hidden_layer(self):
        svg = drawing('''<g style="display:none"><path d="M0 0L500 500"/></g>
            <g transform="translate(10 20)"><path transform="scale(2)"
            d="M1 2L3 4 M5 6L7 8"/></g>''', "10 20 200 200")
        self.assertEqual(generate(svg, 500, 24).splitlines()[3:-2], [
            "G0 X1.000 Y98.000 F1200", "G1 X3.000 Y96.000 F500 L24",
            "G0 X5.000 Y94.000 F1200", "G1 X7.000 Y92.000 F500 L24"])

    def test_circle(self):
        svg = drawing('<circle cx="50" cy="50" r="10"/>')
        moves = generate(svg, 400, 15).splitlines()[4:-2]
        self.assertGreater(len(moves), 16)
        for move in moves:
            self.assertRegex(move, r"^G1 X[0-9.]+ Y[0-9.]+ F400 L15$")
            x, y = (float(word[1:]) for word in move.split()[1:3])
            self.assertAlmostEqual(((x-50)**2 + (y-50)**2)**0.5, 10, delta=0.05)

    def test_rejects_invalid_jobs(self):
        for obj in ('<text>Test</text>', '<image/>', '<use/>', '',
                    '<rect width="120" height="5"/>', '<path d="M-1 0L10 10"/>',
                    '<path stroke-dasharray="1 2" d="M0 0H20"/>'):
            with self.subTest(obj=obj), self.assertRaises(inkex.AbortExtension):
                generate(drawing(obj), 300, 0)
        for feed, power in [(0, 15), (2401, 0), (300, -1), (300, 101)]:
            with self.assertRaises(inkex.AbortExtension):
                generate(drawing('<path d="M0 0H5"/>'), feed, power)


if __name__ == "__main__":
    unittest.main()
