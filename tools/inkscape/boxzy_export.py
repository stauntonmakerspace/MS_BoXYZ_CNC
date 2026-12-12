"""Inkscape Save a Copy extension for stock BoXZY vector laser jobs."""

import math

import inkex
from inkex.bezier import cspsubdiv

SHAPES = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}


def outlines(group):
    for node in group:
        if not isinstance(node.tag, str):
            continue
        tag = node.TAG
        if tag in {"defs", "metadata", "namedview", "title", "desc", "style"}:
            continue
        if not isinstance(node, inkex.ShapeElement):
            raise inkex.AbortExtension(f"Unsupported element {node.tag}. Simplify the SVG.")
        if not node.is_visible():
            continue
        style = node.specified_style()
        if any(style.get(prop, "none") != "none"
               for prop in ("clip-path", "mask", "filter", "stroke-dasharray")):
            raise inkex.AbortExtension("Remove clips, masks, filters and dashed strokes.")
        if tag == "g":
            yield from outlines(node)
        elif tag in SHAPES:
            if all(style.get(k, default) == "none" or float(style.get(k+"-opacity", 1)) == 0
                   for k, default in (("fill", "black"), ("stroke", "none"))):
                continue
            yield node
        else:
            raise inkex.AbortExtension(
                f"Unsupported {tag}. Convert text to paths, unlink clones and remove images.")


def generate(svg, feed, power):
    if not 1 <= feed <= 2400 or not 0 <= power <= 100:
        raise inkex.AbortExtension("Use 1–2400 mm/min and 0–100% power.")
    if len(svg.xpath("//inkscape:page")) > 1:
        raise inkex.AbortExtension("Use a single page.")
    if any(not svg.get(k) or "%" in svg.get(k) for k in ("width", "height")):
        raise inkex.AbortExtension("Set an explicit page size in mm.")
    width, height = (svg.viewport_width * 25.4 / 96, svg.viewport_height * 25.4 / 96)
    if not all(0 < n <= 165.0001 for n in (width, height)):
        raise inkex.AbortExtension("Page must fit within 165 × 165 mm.")
    x0, y0 = svg.get_viewbox()[:2]
    sx, sy = width / svg.viewbox_width, height / svg.viewbox_height
    if sx <= 0 or not math.isclose(sx, sy, rel_tol=0.0001):
        raise inkex.AbortExtension("Match the viewBox proportions to the page.")
    to_mm = inkex.Transform((sx, 0, 0, -sy, -x0*sx, height+y0*sy))
    lines = ["M42 L0", "G21", "G90"]
    for shape in outlines(svg):
        # Flatten after applying all transforms so tolerance is in physical mm.
        path = shape.path.transform(to_mm @ shape.composed_transform()).to_superpath()
        cspsubdiv(path, 0.05)
        for subpath in path:
            points = []
            for _, point, _ in subpath:
                x, y = (round(v, 3) + 0.0 for v in point)
                if not (0 <= x <= min(round(width, 3), 165)
                        and 0 <= y <= min(round(height, 3), 165)):
                    raise inkex.AbortExtension(f"Outside page at X{x} Y{y} mm.")
                if not points or points[-1] != (x, y):
                    points.append((x, y))
            if len(points) < 2:
                continue
            x, y = points[0]
            lines.append(f"G0 X{x:.3f} Y{y:.3f} F1200")
            for x, y in points[1:]:
                lines.append(f"G1 X{x:.3f} Y{y:.3f} F{feed} L{power}")
    if len(lines) == 3:
        raise inkex.AbortExtension("No visible vector outlines to export.")
    return "\n".join(lines + ["M400", "M42 L0", ""])


class BoXZYExport(inkex.OutputExtension):
    def add_arguments(self, pars):
        pars.add_argument("--feed", type=int, default=300)
        pars.add_argument("--power", type=int, default=0)

    def save(self, stream):
        stream.write(generate(self.svg, self.options.feed, self.options.power).encode("ascii"))


if __name__ == "__main__":
    BoXZYExport().run()
