"""What each reference part should produce, worked out by hand.

Three kinds of expectation:

* MEASUREMENTS: numbers the CAD engine must reproduce. Each has the formula
  written out (`expr`), which is evaluated here for the verdict and written
  into the spreadsheet as a live Excel formula, so the hand calculation can be
  checked in the sheet itself.
* DESIGN_CASES: one part, one material/process/quantity. For each design issue
  a published guideline is cited, and the guideline (not the platform's own
  limit) decides whether the issue should be raised.
* SOURCES: where each guideline figure comes from.

Formulas use only + - * / ** ( ) and `pi`, so they translate directly to Excel.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# --- sources ------------------------------------------------------------------------
SOURCES = {
    "hubs_cnc": (
        "Hubs (Protolabs Network), 'How to design parts for CNC machining'",
        "https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/",
        "Walls: 0.8 mm recommended / 0.5 mm feasible (metals), 1.5 / 1.0 mm (plastics). "
        "Holes: 2.5 mm recommended minimum, drilling feasible above 1 mm; depth 4x diameter "
        "recommended, 10x typical, 40x feasible. Vertical internal corners: radius at least "
        "1/3 of cavity depth.",
    ),
    "protolabs_im": (
        "Protolabs, 'Design guidelines: plastic injection molding' and wall-thickness design tips",
        "https://www.protolabs.com/services/injection-molding/plastic-injection-molding/design-guidelines/",
        "ABS recommended wall 1.14-3.56 mm (0.045-0.140 in). Keep wall thickness uniform. "
        "Include at least 0.5 degrees of draft on vertical faces.",
    ),
    "uzh_fdm": (
        "University of Zurich Additive Manufacturing, 'Design Guideline FDM'",
        "https://www.amf.uzh.ch/dam/jcr:fd1ee024-1a98-488b-89ec-ffd85befa786/Design-Guideline-FDM.pdf",
        "Minimum hole diameter 2.0 mm. Published FDM minimum walls range 0.8-1.0 mm "
        "(GrabCAD's FDM guidelines give 1 mm).",
    ),
    "practice": (
        "General manufacturing practice (no single published figure)",
        "",
        "Statements process textbooks make qualitatively: a cutter cannot reach a sealed "
        "cavity or cut a perfectly sharp internal corner; powder is trapped in closed or "
        "blind cavities; laser cutting makes flat profiles; FDM cannot print aluminium; "
        "mould tooling has to be paid for by the quantity made.",
    ),
    "platform": (
        "The platform's own review threshold (not an external guideline)",
        "",
        "Used only where no published figure was found. Marked so a pass here is not read "
        "as agreement with an outside standard.",
    ),
}


# --- measurements -------------------------------------------------------------------
@dataclass(frozen=True)
class Measure:
    part: str
    quantity: str
    unit: str
    working: str        # the hand calculation as a reader would write it
    expr: str           # the same calculation, evaluable
    path: str           # where the platform reports it
    tol: float          # allowed difference
    relative: bool = True


def M(part, quantity, unit, working, expr, path, tol=0.001, relative=True):
    return Measure(part, quantity, unit, working, expr, path, tol, relative)


VOL, AREA = "mass.volume_mm3", "mass.surface_area_mm2"

MEASUREMENTS: list[Measure] = [
    # plate_hole: 100 x 50 x 10 plate, one 10 mm through hole
    M("plate_hole", "Volume", "mm3", "box 100x50x10 minus hole pi x 5^2 x 10",
      "100*50*10 - pi*5**2*10", VOL),
    M("plate_hole", "Surface area", "mm2",
      "box faces 2(100x50 + 100x10 + 50x10), minus two hole openings 2 x pi x 5^2, plus bore wall pi x 10 x 10",
      "2*(100*50 + 100*10 + 50*10) - 2*pi*5**2 + pi*10*10", AREA),
    M("plate_hole", "Holes found", "count", "one drilled hole", "1", "features.hole_count", 0, False),
    M("plate_hole", "Hole diameter", "mm", "modelled as 10", "10", "features.holes.0.diameter_mm", 0.01, False),
    M("plate_hole", "Hole depth", "mm", "through the 10 mm plate", "10", "features.holes.0.depth_mm", 0.01, False),
    M("plate_hole", "Mass (aluminium 6061)", "g", "volume x 2700 kg/m3 = volume x 0.0027 g/mm3",
      "(100*50*10 - pi*5**2*10)*0.0027", "cost.part_mass_g"),

    # l_bracket: 80 x 40 x 6 base + 6 x 40 x 60 upright, R5 inside fillet, four 6.5 mm holes
    M("l_bracket", "Volume", "mm3",
      "L section (80x6 + 6x54) plus fillet fill (5^2 - pi x 5^2/4), times 40 wide, minus 4 holes pi x 3.25^2 x 6",
      "(80*6 + 6*54 + (5**2 - pi*5**2/4))*40 - 4*pi*3.25**2*6", VOL),
    M("l_bracket", "Holes found", "count", "two in each leg", "4", "features.hole_count", 0, False),
    M("l_bracket", "Inside fillet radius", "mm", "modelled as R5", "5",
      "features.min_internal_corner_radius_mm", 0.01, False),

    # deep_hole_block: 40 x 40 x 60 block, 4 mm blind hole 44 deep
    M("deep_hole_block", "Volume", "mm3", "block 40x40x60 minus hole pi x 2^2 x 44",
      "40*40*60 - pi*2**2*44", VOL),
    M("deep_hole_block", "Surface area", "mm2",
      "block 2(40x40 + 40x60 + 40x60); the opening and the flat bottom cancel; plus bore wall pi x 4 x 44",
      "2*(40*40 + 40*60 + 40*60) + pi*4*44", AREA),
    M("deep_hole_block", "Hole depth / diameter", "ratio", "44 / 4", "44/4",
      "features.deepest_hole_ratio", 0.01, False),

    # small_holes_plate: 50 x 40 x 3 plate, four 0.8 mm holes
    M("small_holes_plate", "Volume", "mm3", "plate 50x40x3 minus 4 x pi x 0.4^2 x 3",
      "50*40*3 - 4*pi*0.4**2*3", VOL),
    M("small_holes_plate", "Smallest hole", "mm", "modelled as 0.8", "0.8",
      "features.smallest_hole_diameter_mm", 0.01, False),

    # open boxes: 60 x 40 x 30, walls and floor t thick
    M("thin_wall_box", "Volume", "mm3", "outer 60x40x30 minus inner (60-1.2)x(40-1.2)x(30-0.6)",
      "60*40*30 - (60-1.2)*(40-1.2)*(30-0.6)", VOL),
    M("thin_wall_box", "Surface area", "mm2",
      "outside: sides 2(60x30 + 40x30) + base 60x40; rim + inner floor = 60x40; inner walls 2(58.8 + 38.8) x 29.4",
      "2*(60*30 + 40*30) + 60*40 + 60*40 + 2*(58.8 + 38.8)*29.4", AREA),
    M("thin_wall_box", "Typical wall (median)", "mm", "every wall and the floor are 0.6", "0.6",
      "wall_thickness.median_mm", 0.05, False),
    M("box_2mm", "Volume", "mm3", "outer 60x40x30 minus inner 56x36x28", "60*40*30 - 56*36*28", VOL),
    M("box_2mm", "Surface area", "mm2",
      "outside 2(60x30 + 40x30) + 60x40; rim + inner floor = 60x40; inner walls 2(56 + 36) x 28",
      "2*(60*30 + 40*30) + 60*40 + 60*40 + 2*(56 + 36)*28", AREA),
    M("box_2mm", "Typical wall (median)", "mm", "every wall and the floor are 2", "2",
      "wall_thickness.median_mm", 0.05, False),

    # solid block and sealed void
    M("solid_block", "Volume", "mm3", "60 x 40 x 20", "60*40*20", VOL),
    M("solid_block", "Surface area", "mm2", "2(60x40 + 60x20 + 40x20)", "2*(60*40 + 60*20 + 40*20)", AREA),
    M("sealed_void", "Volume", "mm3", "50^3 minus the 20^3 cavity", "50**3 - 20**3", VOL),
    M("sealed_void", "Surface area", "mm2", "outer 6 x 50^2 plus cavity 6 x 20^2", "6*50**2 + 6*20**2", AREA),
    M("sealed_void", "Shells (outer skin + cavity)", "count", "one outer, one inner", "2", "topology.shells", 0, False),

    # pockets: 80 x 60 x 25 block, 40 x 30 pocket 15 deep, vertical corner radius r
    M("pocket_sharp", "Volume", "mm3", "block 80x60x25 minus pocket 40x30x15", "80*60*25 - 40*30*15", VOL),
    M("pocket_sharp", "Surface area", "mm2",
      "block 2(80x60 + 80x25 + 60x25); pocket floor replaces its opening; plus pocket walls 2(40+30) x 15",
      "2*(80*60 + 80*25 + 60*25) + 2*(40 + 30)*15", AREA),
    M("pocket_sharp", "Smallest internal corner radius", "mm", "sharp corners: radius 0", "0",
      "features.min_internal_corner_radius_mm", 0.01, False),
    M("pocket_r0_5", "Volume", "mm3",
      "pocket area 40x30 less the corner material (4 - pi) x 0.5^2, times 15 deep",
      "80*60*25 - (40*30 - (4 - pi)*0.5**2)*15", VOL),
    M("pocket_r0_5", "Smallest internal corner radius", "mm", "modelled as R0.5", "0.5",
      "features.min_internal_corner_radius_mm", 0.01, False),
    M("pocket_r2", "Volume", "mm3", "pocket area 40x30 less (4 - pi) x 2^2, times 15",
      "80*60*25 - (40*30 - (4 - pi)*2**2)*15", VOL),
    M("pocket_r2", "Smallest internal corner radius", "mm", "modelled as R2", "2",
      "features.min_internal_corner_radius_mm", 0.01, False),
    M("pocket_r6", "Volume", "mm3", "pocket area 40x30 less (4 - pi) x 6^2, times 15",
      "80*60*25 - (40*30 - (4 - pi)*6**2)*15", VOL),
    M("pocket_r6", "Surface area", "mm2",
      "block faces plus pocket walls: perimeter 2(40+30) - 8 x 6 + 2 x pi x 6, times 15",
      "2*(80*60 + 80*25 + 60*25) + (2*(40 + 30) - 8*6 + 2*pi*6)*15", AREA),

    # floors under bores
    M("blind_floor_2mm", "Volume", "mm3", "block 60x40x20 minus bore pi x 5^2 x 18",
      "60*40*20 - pi*5**2*18", VOL),
    M("blind_floor_2mm", "Thinnest wall", "mm", "floor under the 18 mm bore in a 20 mm block: 20 - 18",
      "20 - 18", "wall_thickness.min_mm", 0.1, False),
    M("thin_floor", "Volume", "mm3", "block 60x40x20 minus bore pi x 15^2 x 19.5",
      "60*40*20 - pi*15**2*19.5", VOL),
    M("thin_floor", "Thinnest wall", "mm", "floor under the 19.5 mm bore: 20 - 19.5",
      "20 - 19.5", "wall_thickness.min_mm", 0.1, False),

    # beam and sheet parts
    M("long_beam", "Volume", "mm3", "600 x 80 x 60", "600*80*60", VOL),
    M("laser_plate", "Volume", "mm3", "plate 200x100x2 minus 4 x pi x 4^2 x 2",
      "200*100*2 - 4*pi*4**2*2", VOL),
    M("laser_plate", "Surface area", "mm2",
      "2(200x100 + 200x2 + 100x2), minus 8 hole openings pi x 4^2, plus 4 bore walls pi x 8 x 2",
      "2*(200*100 + 200*2 + 100*2) - 8*pi*4**2 + 4*pi*8*2", AREA),
    M("laser_block", "Volume", "mm3", "50 x 50 x 30", "50*50*30", VOL),
]


# --- design review ------------------------------------------------------------------
@dataclass(frozen=True)
class Issue:
    """One design question, answered by the cited guideline."""

    label: str
    expected: bool | None         # None: the guideline does not decide; reported, not scored
    finding_ids: tuple[str, ...]  # platform findings that raise this issue; () = no rule exists
    guideline: str                # the guideline, applied to this part's numbers
    source: str


@dataclass(frozen=True)
class DesignCase:
    id: str
    part: str
    material: str
    process: str
    quantity: int
    purpose: str
    issues: tuple[Issue, ...] = field(default_factory=tuple)


THIN = ("thin_wall", "local_thin_wall")


def I(label, expected, ids, guideline, source):
    ids = tuple(ids) if isinstance(ids, (list, tuple)) else (ids,)
    return Issue(label, expected, ids, guideline, source)


def clear(label, ids, guideline, source="hubs_cnc"):
    return I(label, False, ids, guideline, source)


DESIGN_CASES: list[DesignCase] = [
    DesignCase("D01", "plate_hole", "al_6061_t6", "cnc_machining", 50,
               "Well-designed control part: nothing should be flagged.", (
        clear("Thin walls", THIN, "Metal walls should be at least 0.8 mm. This plate is 10 mm thick."),
        clear("Small holes", "small_hole", "Holes should be at least 2.5 mm across. This one is 10 mm."),
        clear("Deep holes", "deep_hole", "A drilled hole should be no deeper than 4 times its width. This one is 1 times."),
    )),
    DesignCase("D02", "l_bracket", "al_6061_t6", "cnc_machining", 50,
               "Realistic bracket, machined from solid.", (
        I("Most of the stock block cut away", True, "high_material_removal",
          "Only 16% of the starting block ends up in the part; 84% is cut away as waste. "
          "Brackets like this are usually bent from sheet or cut from angle instead", "platform"),
        clear("Tight internal corners", "tight_internal_corner", "The inside corner is rounded to 5 mm, which a cutter reaches easily."),
        clear("Deep holes", "deep_hole", "The holes are shallower than they are wide."),
    )),
    DesignCase("D03", "deep_hole_block", "al_6061_t6", "cnc_machining", 20,
               "Drilled hole far deeper than recommended.", (
        I("Deep hole", True, "deep_hole", "A drilled hole should be no deeper than 4 times its width. This one is 11 times (44 mm deep, 4 mm wide).", "hubs_cnc"),
    )),
    DesignCase("D04", "deep_hole_block", "pla", "fdm_3d_printing", 20,
               "Same part printed: depth ratio is drilling guidance, so it should not be flagged.", (
        I("Deep hole", False, "deep_hole", "Printed holes are built up layer by layer, not drilled, so depth is not a problem. "
          "Printed holes should be at least 2 mm wide; this one is 4 mm", "uzh_fdm"),
    )),
    DesignCase("D05", "deep_hole_block", "nylon_pa12", "sls_3d_printing", 20,
               "Same part in powder-bed nylon: a narrow blind hole traps powder.", (
        I("Blind hole traps powder", True, "blind_holes_powder",
          "Loose powder gets stuck in a narrow hole with a closed end (4 mm wide, 44 mm deep).", "practice"),
    )),
    DesignCase("D06", "small_holes_plate", "al_6061_t6", "cnc_machining", 20,
               "Holes below what a standard drill makes.", (
        I("Small holes", True, "small_hole", "Holes should be at least 2.5 mm across, and drills below 1 mm are impractical. These are 0.8 mm.", "hubs_cnc"),
        clear("Deep holes", "deep_hole", "The holes are 3.75 times deeper than wide, inside the 4 times limit."),
    )),
    DesignCase("D07", "thin_wall_box", "al_6061_t6", "cnc_machining", 20,
               "Machined enclosure with walls below the metal minimum.", (
        I("Thin walls", True, THIN, "Metal walls should be at least 0.8 mm. These are 0.6 mm.", "hubs_cnc"),
        I("Most of the stock block cut away", True, "high_material_removal",
          "Only 7% of the starting block ends up in the part; 93% is cut away as waste.", "platform"),
    )),
    DesignCase("D08", "thin_wall_box", "pla", "fdm_3d_printing", 20,
               "Same enclosure printed.", (
        I("Thin walls", True, THIN, "Printed walls should be at least 0.8-1.0 mm. These are 0.6 mm.", "uzh_fdm"),
    )),
    DesignCase("D09", "box_2mm", "abs", "injection_molding", 5000,
               "Moulded enclosure with good walls but no draft.", (
        clear("Thin walls", THIN, "Moulded ABS walls should be 1.14-3.56 mm. These are 2 mm.", "protolabs_im"),
        clear("Thick walls", "thick_wall_moulding", "Moulded ABS walls should be 1.14-3.56 mm. These are 2 mm.", "protolabs_im"),
        clear("Uneven walls", "uneven_wall_moulding", "Every wall is the same 2 mm, which is what moulding wants.", "protolabs_im"),
        I("No draft on vertical walls", True, (), "Walls should taper by at least 0.5 degrees so the part slides out of the mould. These walls are perfectly straight.",
          "protolabs_im"),
    )),
    DesignCase("D10", "box_2mm", "abs", "fdm_3d_printing", 10,
               "Same enclosure printed: control, nothing to flag.", (
        clear("Thin walls", THIN, "Printed walls should be at least 0.8-1.0 mm. These are 2 mm.", "uzh_fdm"),
    )),
    DesignCase("D11", "solid_block", "abs", "injection_molding", 100,
               "Solid moulded block at prototype quantity.", (
        I("Thick walls", True, "thick_wall_moulding", "Moulded ABS should be at most 3.56 mm thick. This block is solid, 20 mm.", "protolabs_im"),
        I("Quantity too low for a mould", True, "moulding_low_quantity",
          "A mould costs thousands, so it is not worth making for only 100 parts.", "practice"),
        I("Uneven walls", None, "uneven_wall_moulding",
          "A solid block is thick rather than uneven, so the guide does not say.", "protolabs_im"),
    )),
    DesignCase("D12", "pocket_r0_5", "al_6061_t6", "cnc_machining", 20,
               "Pocket corners far tighter than a practical cutter.", (
        I("Tight internal corners", True, "tight_internal_corner", "Pocket corners should be rounded by at least a third of the pocket depth (15 mm deep, so 5 mm). These are 0.5 mm.", "hubs_cnc"),
    )),
    DesignCase("D13", "pocket_r2", "al_6061_t6", "cnc_machining", 20,
               "Corners pass a fixed 1 mm limit but fail the depth-based guideline.", (
        I("Tight internal corners", True, "tight_internal_corner", "Pocket corners should be rounded by at least a third of the pocket depth (15 mm deep, so 5 mm). These are 2 mm.", "hubs_cnc"),
    )),
    DesignCase("D14", "pocket_r6", "al_6061_t6", "cnc_machining", 20,
               "Corners large enough: control.", (
        clear("Tight internal corners", "tight_internal_corner", "Pocket corners should be rounded by at least 5 mm here. These are 6 mm."),
    )),
    DesignCase("D15", "pocket_sharp", "al_6061_t6", "cnc_machining", 20,
               "Perfectly sharp pocket corners, which no rotating cutter can make.", (
        I("Tight internal corners", True, "tight_internal_corner",
          "A spinning round cutter cannot make a perfectly sharp inside corner.", "practice"),
    )),
    DesignCase("D16", "sealed_void", "al_6061_t6", "cnc_machining", 10,
               "Sealed internal cavity.", (
        I("Sealed cavity", True, "enclosed_void", "No cutting tool can reach a hollow that is sealed inside the part.", "practice"),
    )),
    DesignCase("D17", "sealed_void", "nylon_pa12", "sls_3d_printing", 10,
               "Same cavity in powder-bed nylon.", (
        I("Sealed cavity traps powder", True, "enclosed_void", "Loose powder gets trapped inside a sealed hollow.", "practice"),
    )),
    DesignCase("D18", "blind_floor_2mm", "al_6061_t6", "cnc_machining", 20,
               "2 mm floor under a bore: thin but acceptable.", (
        clear("Thin walls", THIN, "Metal walls should be at least 0.8 mm. This floor is 2 mm."),
        clear("Deep holes", "deep_hole", "The hole is 1.8 times deeper than wide, inside the 4 times limit."),
    )),
    DesignCase("D19", "thin_floor", "al_6061_t6", "cnc_machining", 20,
               "0.5 mm floor under a wide bore.", (
        I("Thin walls", True, THIN, "Metal walls should be at least 0.8 mm. This floor is 0.5 mm.", "hubs_cnc"),
    )),
    DesignCase("D20", "long_beam", "al_6061_t6", "cnc_machining", 5,
               "Part longer than a typical 3-axis mill's travel.", (
        I("Larger than the machine", True, ("exceeds_envelope", "near_envelope"),
          "A typical CNC mill handles parts up to about 500 mm. This beam is 600 mm.", "platform"),
    )),
    DesignCase("D21", "laser_plate", "steel_1018", "sheet_laser_cutting", 100,
               "Flat 2 mm plate with holes: the right part for a laser.", (
        I("Not a flat sheet", False, "not_sheet_like", "Laser cutters cut flat sheet. This is a flat 2 mm plate.", "practice"),
    )),
    DesignCase("D22", "laser_block", "steel_1018", "sheet_laser_cutting", 10,
               "A 30 mm block sent to a laser cutter.", (
        I("Not a flat sheet", True, "not_sheet_like", "Laser cutters cut flat sheet, not 30 mm thick blocks.", "practice"),
    )),
    DesignCase("D23", "plate_hole", "al_6061_t6", "fdm_3d_printing", 10,
               "Aluminium chosen with a plastic printing process.", (
        I("Material cannot be made by process", True, "material_process_mismatch",
          "FDM printers melt plastic; they cannot print aluminium.", "practice"),
    )),
]


# --- cost ---------------------------------------------------------------------------
# Rows the user completes by hand from an online instant-quote service.
QUOTE_ROWS = [
    ("plate_hole", "al_6061_t6", "cnc_machining", 50),
    ("l_bracket", "al_6061_t6", "cnc_machining", 50),
    ("box_2mm", "abs", "fdm_3d_printing", 10),
]

# Sample files that are wrong on purpose (in the repository's samples/ folder).
ROBUSTNESS = [
    ("broken.step", "A truncated STEP file", "Rejected or failed with a reason; no measurements invented"),
    ("open.stl", "A mesh with a hole in it", "Accepted, flagged as not a closed solid; no volume-based cost"),
    ("sketch_only.FCStd", "A FreeCAD project with only a sketch", "Failed with a reason: no solid to measure"),
    ("two_bodies.FCStd", "A FreeCAD project with two bodies", "Measured; both bodies counted"),
]
