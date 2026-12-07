# Sample CAD files

Real STEP, IGES and STL files with answers calculated by hand, for checking the
geometry engine. Upload one, run an analysis with **Geometry Analysis** ticked,
and compare against the table.

| File | Size (mm) | Volume (mm³) | Surface area (mm²) | Through-holes | Min wall (mm) |
|---|---|---|---|---|---|
| `plate.step` | 100 × 60 × 20 | 113,716.8 | 19,028.3 | 1 | 20 |
| `plate.igs` | 100 × 60 × 20 | 113,716.8 | 19,028.3 | 1 | 20 |
| `l_bracket.step` | 120 × 80 × 68 | 113,166.6 | — | 6 | 8 |
| `hollow.step` | 50 × 50 × 50 | 27,664 | 27,696 | 0 | 2 |
| `inch_cube.step` | 25.4 × 25.4 × 25.4 | 16,387.1 | 3,871.0 | 0 | 25.4 |
| `box.stl` | 100 × 60 × 20 | 120,000 | 18,400 | not available | 20 |
| `partdesign.FCStd` | 100 × 60 × 20 | 113,716.8 | 19,028.3 | 1 | 20 |
| `part_cut.FCStd` | 100 × 60 × 20 | 113,716.8 | 19,028.3 | 1 | 20 |
| `two_bodies.FCStd` | 250 × 60 × 50 | 147,664 | — | 0 | 2 |

What each one tests:

- **plate.step / plate.igs** — same part in two formats; both should give identical numbers.
- **l_bracket.step** — a realistic part: 4 holes in the base, 2 in the flange, filleted inner corner.
  Volume by hand: 115,200 + 618.1 (fillet) − 2,035.8 − 615.8 (holes) = 113,166.6.
- **hollow.step** — a cube with a sealed 46 mm void inside. Proves a void is not counted as a hole,
  and that wall thickness finds the real 2 mm wall.
- **inch_cube.step** — the file says its unit is inches and stores the size as `1`.
  It must read back as 25.4 mm, not 1 mm.
- **box.stl** — mesh format: volume and thickness work, but holes, oriented box and
  complexity show "Not available", because STL has no features.

- **partdesign.FCStd** — a FreeCAD project with a Pad → Pocket feature chain, an empty reference
  body and a sketch. Each feature's shape includes everything before it, so adding them up would
  overcount; only the finished body may be measured. The report names it: body 'Bracket'.
- **part_cut.FCStd** — Part workbench Cut of a Box and a Cylinder. Only the Cut is the part.
- **two_bodies.FCStd** — two separate bodies. Measured together, with a warning naming both.

## Cost estimates to try

Tick **Cost Estimation** when configuring an analysis.

| File | Material, process, quantity | Expect |
|---|---|---|
| `l_bracket.step` | Aluminium, CNC, 10 | About $84 each: 45 min of machining, most of it roughing |
| `l_bracket.step` | ABS, injection moulding, 10 then 10,000 | About $1,000 each, then under $4: the mould is paid for once |
| `l_bracket.step` | ABS, FDM, any quantity | About $30 each: printing has almost no volume discount |
| `sheet_plate.step` | Mild steel, laser cutting, 50 | About $2.66 each; cut length 595.4 mm, 6 pierces |
| `plate.step` | Mild steel, laser cutting | Refused: a 20 mm block is not sheet |
| `l_bracket.step` | Aluminium, FDM | Refused: metal cannot be printed on an FDM machine |

`sheet_plate.step` is a 120 x 80 x 3 mm plate with four 6 mm holes and a 40 x 20 mm cut-out.
Its cut length by hand: 400 mm outline + 75.4 mm of holes + 120 mm cut-out = 595.4 mm.

Files that should fail or be limited, on purpose:

- **open.stl** — the box with one triangle deleted. Volume, centroid and thickness must say
  "not available" with a "not watertight" warning. Area is still measured.
- **broken.step** — not a real model. The Geometry task must fail with
  "The STEP file could not be read", not crash.

- **sketch_only.FCStd** — a project with no solid. Must fail with "contains no solid part".

Every file that loads should also appear in the 3D viewer: on the upload page right after
uploading, and in the analysis workspace.

These are rebuilt by the test suite from `backend/tests/cad_fixtures.py`.
