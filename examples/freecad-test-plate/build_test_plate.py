# BoXZY FreeCAD CAM test project: a 80 x 60 x 6 mm test plate.
#
# Builds the model, the CAM Job (stock, tool, operations) and posts the
# G-code with tools/freecad/boxzy_post.py, the same way you would by hand in
# the FreeCAD GUI (see docs/CNC_milling_with_FreeCAD.md, "Test project").
#
# Run headless (no GUI needed):
#
#   make freecad-test                  # 3.1 mm flat end mill (default)
#   make freecad-test TOOL=6.35        # the 1/4" end mill supplied with BoXZY
#   # or
#   BOXZY_TOOL_D=3.1 /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd \
#       examples/freecad-test-plate/build_test_plate.py
#
# Output (in build/freecad-test-plate/ unless BOXZY_OUT is set):
#   test_plate.FCStd   open it in FreeCAD to inspect / simulate / re-post
#   test_plate.gcode   BoXZY G-code, upload to Repetier-Server
#
# Part (FreeCAD coordinates, mm; the origin is the job origin = User Home):
#   stock  100 x 80 x 6, top at Z0, back-left corner at X0 Y0
#   plate  80 x 60, 10 mm in from the stock edges, R5 corners, cut out
#          through with 4 holding tabs
#   pocket 40 x 20, 2 mm deep, R4 corners, in the middle of the plate
#   holes  3 x 6.35 mm (1/4"), through: two on the centre line 10 mm from
#          the short ends, and an orientation marker 10 mm from the plate's
#          X0 Y0 corner. On the machine the marker must end up at the
#          back-left, nearest User Home. Milled with a helix when the bit is
#          smaller than the hole; drilled (pecked) when it is the hole size.
# One flat end mill for everything, diameter BOXZY_TOOL_D (default 3.1 mm).

import os
import sys

import FreeCAD
import Part

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.environ.get("BOXZY_OUT", os.path.join(REPO, "build", "freecad-test-plate"))

# --- dimensions (mm) -----------------------------------------------------------
STOCK = (100.0, 80.0, 6.0)     # length (X), width (Y), thickness
MARGIN = 10.0                  # stock edge to plate edge
PLATE = (80.0, 60.0)
CORNER_R = 5.0
POCKET = (40.0, 20.0, 2.0)     # length, width, depth
POCKET_R = 4.0                 # >= tool radius so the corners come out clean
HOLE_D = 6.35                  # 1/4"
HOLE_INSET = 10.0              # hole centre from the plate edges
TAB_HEIGHT = 1.8               # from the final depth: 1.5 mm of real material
BREAKTHROUGH = 0.3             # cut this far below the stock: needs a spoilboard

# --- tool and feeds (see the guide, step 5) ----------------------------------
# Flat (square) end mill. Feeds are for softwood / MDF / plywood on BoXZY's
# light frame; a small bit gets a lighter step down and feed.
TOOL_D = float(os.environ.get("BOXZY_TOOL_D") or 3.1)
if TOOL_D < 4:
    HORIZ_FEED, VERT_FEED, STEP_DOWN, FLUTE_LENGTH = "500 mm/min", "100 mm/min", 1.0, 12.0
else:
    HORIZ_FEED, VERT_FEED, STEP_DOWN, FLUTE_LENGTH = "600 mm/min", "120 mm/min", 1.5, 19.05
STEPOVER = 40                  # percent
HELIX_HOLES = TOOL_D < 0.8 * HOLE_D
if not 1 <= TOOL_D <= HOLE_D or TOOL_D > 2 * POCKET_R:
    raise SystemExit(f"BOXZY_TOOL_D={TOOL_D:g}: use a bit from 1 to {HOLE_D} mm")

T = STOCK[2]


def rounded_rect(x, y, lx, ly, r, z0, h):
    """Box from (x, y, z0) of size lx * ly * h with vertical edges rounded r."""
    box = Part.makeBox(lx, ly, h, FreeCAD.Vector(x, y, z0))
    vertical = [e for e in box.Edges
                if abs(e.Vertexes[0].Point.x - e.Vertexes[1].Point.x) < 1e-9
                and abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) < 1e-9]
    return box.makeFillet(r, vertical)


def build_model(doc):
    px, py = MARGIN, MARGIN
    plate = rounded_rect(px, py, PLATE[0], PLATE[1], CORNER_R, -T, T)
    cx, cy = px + PLATE[0] / 2, py + PLATE[1] / 2
    pocket = rounded_rect(cx - POCKET[0] / 2, cy - POCKET[1] / 2, POCKET[0], POCKET[1],
                          POCKET_R, -POCKET[2], POCKET[2] + 1)
    shape = plate.cut(pocket)
    holes = [(px + HOLE_INSET, cy), (px + PLATE[0] - HOLE_INSET, cy),
             (px + HOLE_INSET, py + HOLE_INSET)]  # the last one is the marker
    for hx, hy in holes:
        shape = shape.cut(Part.makeCylinder(HOLE_D / 2, T + 2, FreeCAD.Vector(hx, hy, -T - 1)))
    shape = shape.removeSplitter()
    obj = doc.addObject("Part::Feature", "TestPlate")
    obj.Shape = shape
    return obj


def face_names(shape, test):
    return [f"Face{i + 1}" for i, f in enumerate(shape.Faces) if test(f)]


def is_pocket_floor(f):
    bb = f.BoundBox
    return (f.Surface.TypeId == "Part::GeomPlane" and abs(bb.ZMin + POCKET[2]) < 1e-6
            and abs(bb.ZMax + POCKET[2]) < 1e-6)


def is_hole_wall(f):
    return (f.Surface.TypeId == "Part::GeomCylinder" and abs(f.Surface.Radius - HOLE_D / 2) < 1e-6)


def build_job(doc, model):
    import Path.Main.Job as PathJob
    import Path.Main.Stock as PathStock
    import Path.Op.Drilling as PathDrilling
    import Path.Op.Helix as PathHelix
    import Path.Op.Pocket as PathPocket
    import Path.Op.Profile as PathProfile
    import Path.Dressup.Tags as PathTags
    import Path.Tool.Controller as PathToolController
    from Path.Tool.toolbit import ToolBit

    # Let FreeCAD find tools/freecad/boxzy_post.py without installing it into
    # the user's macro directory.
    import Path.Preferences
    Path.Preferences.addAddonPostPath(os.path.join(REPO, "tools", "freecad"))

    job = PathJob.Create("Job", [model], None)
    job.Label = "TestPlate_Job"
    job.PostProcessor = "boxzy"
    job.PostProcessorArgs = ""
    job.PostProcessorOutputFile = os.path.join(OUT, "test_plate.gcode")
    job.OrderOutputBy = "Tool"
    job.SplitOutput = True

    # Stock = the real board: 100 x 80 x 6, back-left corner at the origin,
    # top at Z0.
    old = job.Stock
    job.Stock = PathStock.CreateBox(job, FreeCAD.Vector(*STOCK),
                                    FreeCAD.Placement(FreeCAD.Vector(0, 0, -T), FreeCAD.Rotation()))
    if old and old.Name != job.Stock.Name:
        doc.removeObject(old.Name)

    # Tool: flat end mill.
    bit = ToolBit.from_shape_id("endmill.fcstd")
    tool = bit.attach_to_doc(doc=doc)
    tool.Label = f"{TOOL_D:g} mm flat end mill"
    tool.Diameter = TOOL_D
    if hasattr(tool, "Flutes"):
        tool.Flutes = 2
    if hasattr(tool, "CuttingEdgeHeight"):
        tool.CuttingEdgeHeight = FLUTE_LENGTH
    tc = PathToolController.Create(f"TC: {TOOL_D:g} mm end mill", tool, 1)
    tc.HorizFeed = HORIZ_FEED
    tc.VertFeed = VERT_FEED
    tc.HorizRapid = "2400 mm/min"
    tc.VertRapid = "1200 mm/min"
    tc.SpindleSpeed = 10000  # comment only; set the router dial by hand
    for old_tc in list(job.Tools.Group):
        doc.removeObject(old_tc.Name)
    job.Tools.Group = [tc]

    # Heights: everything is relative to the stock top (Z0).
    def heights(op, final, step_down=True):
        values = {"StartDepth": 0, "FinalDepth": final, "SafeHeight": 3,
                  "ClearanceHeight": 10}
        if step_down:
            values["StepDown"] = STEP_DOWN
        for prop, value in values.items():
            if hasattr(op, prop):  # Drilling has no StepDown
                op.setExpression(prop, None)
                setattr(op, prop, value)
        op.ToolController = tc

    def set_plain(op, prop, value):
        op.setExpression(prop, None)  # many defaults are expressions
        setattr(op, prop, value)

    # 1. Holes first, while the plate is still held by the whole board.
    hole_walls = [(model, face_names(model.Shape, is_hole_wall))]
    if HELIX_HOLES:
        # Spiral down around each hole. The boxzy post splits the helical
        # arcs into short straight moves (the firmware can't move Z in an arc).
        holes = PathHelix.Create("Holes", parentJob=job)
        holes.Base = hole_walls
        heights(holes, -T - BREAKTHROUGH, step_down=False)  # Helix StepDown = levels
        set_plain(holes, "HelixMaxPitch", STEP_DOWN)        # descent per turn
        holes.RetractFromWall = False  # retract straight up, not sideways at depth
    else:
        holes = PathDrilling.Create("Holes", parentJob=job)
        holes.Base = hole_walls
        heights(holes, -T - BREAKTHROUGH)
        holes.PeckEnabled = True
        set_plain(holes, "PeckDepth", STEP_DOWN)
        set_plain(holes, "PeckRetract", 1)

    # 2. Pocket, 2 mm deep.
    pocket = PathPocket.Create("Pocket", parentJob=job)
    pocket.Base = [(model, face_names(model.Shape, is_pocket_floor))]
    heights(pocket, -POCKET[2])
    pocket.StepOver = STEPOVER

    # 3. Outside profile, through, with holding tabs.
    profile = PathProfile.Create("Profile", parentJob=job)
    heights(profile, -T - BREAKTHROUGH)
    profile.Side = "Outside"
    profile.processHoles = False
    profile.processPerimeter = True
    doc.recompute()

    tags = PathTags.Create(profile, "Tabs")
    tags.Width = 6
    tags.Height = TAB_HEIGHT
    # The GUI removes the dressed operation from the Job when the dressup is
    # created; headless, Tags.Create() leaves it in, and the plain Profile
    # would be posted after the tabbed one and cut the tabs away.
    job.Operations.Group = [op for op in job.Operations.Group if op.Name != profile.Name]
    doc.recompute()
    return job, [holes, pocket, tags]


def post(job):
    from Path.Post.Processor import PostProcessorFactory

    proc = PostProcessorFactory.get_post_processor(job, "boxzy")
    sections = proc.export()
    files = []
    for name, gcode in sections:
        fn = os.path.join(OUT, "test_plate.gcode" if len(sections) == 1 else f"test_plate_{name}.gcode")
        with open(fn, "w", newline="\n") as f:
            f.write(gcode)
        files.append(fn)
    return files


def main():
    os.makedirs(OUT, exist_ok=True)
    doc = FreeCAD.newDocument("TestPlate")
    model = build_model(doc)
    doc.recompute()
    job, ops = build_job(doc, model)
    empty = []
    for op in ops:
        n = len(op.Path.Commands) if op.Path else 0
        print(f"  {op.Label:8s} {n:5d} path commands")
        if not n:
            empty.append(op.Label)
    if empty:
        raise RuntimeError(f"operations with no toolpath: {', '.join(empty)}")
    fcstd = os.path.join(OUT, "test_plate.FCStd")
    doc.saveAs(fcstd)
    files = post(job)
    print(f"==> {fcstd}")
    for f in files:
        print(f"==> {f}")


# freecadcmd exits 0 when a script raises, so report failures explicitly.
try:
    main()
except Exception:
    import traceback
    traceback.print_exc()
    sys.exit(1)
