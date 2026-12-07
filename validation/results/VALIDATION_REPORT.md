# Validation report

Run on 2026-10-26. We modelled 17 simple test parts in FreeCAD, worked out the right answers by hand, and checked the platform against those answers and against published design guides. The spreadsheet `Validation_Report.xlsx` has every check, with the hand calculations as live formulas.

## Scorecard

| Area | Question | Score | Verdict |
|---|---|---|---|
| Measurements | Does the platform measure size, volume, holes and walls correctly? | 42 of 43 match | ✘ Needs work |
| Spotting design problems | When a part has a real problem, does it warn you? | 16 of 19 caught | ✘ Needs work |
| No false alarms | When a part is designed well, does it stay quiet? | 15 of 15 correct | ✔ Good |
| Cost maths | Does the cost add up when worked out by hand? | 5 of 5 match | ✔ Good |
| Cost common sense | Does cost behave the way engineers expect? | 9 of 9 pass | ✔ Good |
| Bad files | Does it explain broken files instead of crashing? | 4 of 4 pass | ✔ Good |
| AI explanations | Does the AI stick to the real measurements? | 6 of 6 pass | ✔ Good |

## What needs fixing

1. Box with 2 mm walls (Injection moulding): 'No draft on vertical walls' was not flagged. The guide says: Walls should taper by at least 0.5 degrees so the part slides out of the mould. These walls are perfectly straight.
2. Pocket with 2 mm corners (CNC machining): 'Tight internal corners' was not flagged. The guide says: Pocket corners should be rounded by at least a third of the pocket depth (15 mm deep, so 5 mm). These are 2 mm.
3. Pocket with perfectly sharp corners (CNC machining): 'Tight internal corners' was not flagged. The guide says: A spinning round cutter cannot make a perfectly sharp inside corner.
4. Pocket with perfectly sharp corners: smallest internal corner radius should be 0, but the platform reported nothing.

## Measurements

| Part | What | Worked out by hand | By hand | Platform | Result |
|---|---|---|---|---|---|
| Plate with one 10 mm hole | Volume | box 100x50x10 minus hole pi x 5^2 x 10 | 49,214.602 | 49,214.602 | ✔ |
| Plate with one 10 mm hole | Surface area | box faces 2(100x50 + 100x10 + 50x10), minus two hole openings 2 x pi x 5^2, plus bore wall pi x 10 x 10 | 13,157.08 | 13,157.08 | ✔ |
| Plate with one 10 mm hole | Holes found | one drilled hole | 1 | 1 | ✔ |
| Plate with one 10 mm hole | Hole diameter | modelled as 10 | 10 | 10 | ✔ |
| Plate with one 10 mm hole | Hole depth | through the 10 mm plate | 10 | 10 | ✔ |
| Plate with one 10 mm hole | Mass (aluminium 6061) | volume x 2700 kg/m3 = volume x 0.0027 g/mm3 | 132.879 | 132.88 | ✔ |
| L-shaped bracket with 4 holes | Volume | L section (80x6 + 6x54) plus fillet fill (5^2 - pi x 5^2/4), times 40 wide, minus 4 holes pi x 3.25^2 x 6 | 31,578.208 | 31,578.208 | ✔ |
| L-shaped bracket with 4 holes | Holes found | two in each leg | 4 | 4 | ✔ |
| L-shaped bracket with 4 holes | Inside fillet radius | modelled as R5 | 5 | 5 | ✔ |
| Block with a deep, narrow hole | Volume | block 40x40x60 minus hole pi x 2^2 x 44 | 95,447.08 | 95,447.08 | ✔ |
| Block with a deep, narrow hole | Surface area | block 2(40x40 + 40x60 + 40x60); the opening and the flat bottom cancel; plus bore wall pi x 4 x 44 | 13,352.92 | 13,352.92 | ✔ |
| Block with a deep, narrow hole | Hole depth / diameter | 44 / 4 | 11 | 11 | ✔ |
| Plate with tiny 0.8 mm holes | Volume | plate 50x40x3 minus 4 x pi x 0.4^2 x 3 | 5,993.968 | 5,993.968 | ✔ |
| Plate with tiny 0.8 mm holes | Smallest hole | modelled as 0.8 | 0.8 | 0.8 | ✔ |
| Box with very thin 0.6 mm walls | Volume | outer 60x40x30 minus inner (60-1.2)x(40-1.2)x(30-0.6) | 4,925.664 | 4,925.664 | ✔ |
| Box with very thin 0.6 mm walls | Surface area | outside: sides 2(60x30 + 40x30) + base 60x40; rim + inner floor = 60x40; inner walls 2(58.8 + 38.8) x 29.4 | 16,538.88 | 16,538.88 | ✔ |
| Box with very thin 0.6 mm walls | Typical wall (median) | every wall and the floor are 0.6 | 0.6 | 0.6 | ✔ |
| Box with 2 mm walls | Volume | outer 60x40x30 minus inner 56x36x28 | 15,552 | 15,552 | ✔ |
| Box with 2 mm walls | Surface area | outside 2(60x30 + 40x30) + 60x40; rim + inner floor = 60x40; inner walls 2(56 + 36) x 28 | 15,952 | 15,952 | ✔ |
| Box with 2 mm walls | Typical wall (median) | every wall and the floor are 2 | 2 | 2 | ✔ |
| Solid block | Volume | 60 x 40 x 20 | 48,000 | 48,000 | ✔ |
| Solid block | Surface area | 2(60x40 + 60x20 + 40x20) | 8,800 | 8,800 | ✔ |
| Cube with a sealed hollow inside | Volume | 50^3 minus the 20^3 cavity | 117,000 | 117,000 | ✔ |
| Cube with a sealed hollow inside | Surface area | outer 6 x 50^2 plus cavity 6 x 20^2 | 17,400 | 17,400 | ✔ |
| Cube with a sealed hollow inside | Shells (outer skin + cavity) | one outer, one inner | 2 | 2 | ✔ |
| Pocket with perfectly sharp corners | Volume | block 80x60x25 minus pocket 40x30x15 | 102,000 | 102,000 | ✔ |
| Pocket with perfectly sharp corners | Surface area | block 2(80x60 + 80x25 + 60x25); pocket floor replaces its opening; plus pocket walls 2(40+30) x 15 | 18,700 | 18,700 | ✔ |
| Pocket with perfectly sharp corners | Smallest internal corner radius | sharp corners: radius 0 | 0 | not measured | ✘ |
| Pocket with tight 0.5 mm corners | Volume | pocket area 40x30 less the corner material (4 - pi) x 0.5^2, times 15 deep | 102,003.219 | 102,003.219 | ✔ |
| Pocket with tight 0.5 mm corners | Smallest internal corner radius | modelled as R0.5 | 0.5 | 0.5 | ✔ |
| Pocket with 2 mm corners | Volume | pocket area 40x30 less (4 - pi) x 2^2, times 15 | 102,051.504 | 102,051.504 | ✔ |
| Pocket with 2 mm corners | Smallest internal corner radius | modelled as R2 | 2 | 2 | ✔ |
| Pocket with generous 6 mm corners | Volume | pocket area 40x30 less (4 - pi) x 6^2, times 15 | 102,463.54 | 102,463.54 | ✔ |
| Pocket with generous 6 mm corners | Surface area | block faces plus pocket walls: perimeter 2(40+30) - 8 x 6 + 2 x pi x 6, times 15 | 18,545.487 | 18,545.487 | ✔ |
| Block with a 2 mm floor under a hole | Volume | block 60x40x20 minus bore pi x 5^2 x 18 | 46,586.283 | 46,586.283 | ✔ |
| Block with a 2 mm floor under a hole | Thinnest wall | floor under the 18 mm bore in a 20 mm block: 20 - 18 | 2 | 2 | ✔ |
| Block with a 0.5 mm floor under a hole | Volume | block 60x40x20 minus bore pi x 15^2 x 19.5 | 34,216.262 | 34,216.262 | ✔ |
| Block with a 0.5 mm floor under a hole | Thinnest wall | floor under the 19.5 mm bore: 20 - 19.5 | 0.5 | 0.5 | ✔ |
| 600 mm long beam | Volume | 600 x 80 x 60 | 2,880,000 | 2,880,000 | ✔ |
| Flat 2 mm steel plate | Volume | plate 200x100x2 minus 4 x pi x 4^2 x 2 | 39,597.876 | 39,597.876 | ✔ |
| Flat 2 mm steel plate | Surface area | 2(200x100 + 200x2 + 100x2), minus 8 hole openings pi x 4^2, plus 4 bore walls pi x 8 x 2 | 40,998.938 | 40,998.938 | ✔ |
| Thick 30 mm steel block | Volume | 50 x 50 x 30 | 75,000 | 75,000 | ✔ |
| Plate with one 10 mm hole | Volume read from the .FCStd project | must equal the volume read from the STEP export of the same part | 49,214.602 | 49,214.602 | ✔ |

## Design checks

| Part | Made from / by | Possible problem | Guide says | Result |
|---|---|---|---|---|
| Plate with one 10 mm hole | aluminium, CNC machining, 50 parts | Thin walls | Metal walls should be at least 0.8 mm. This plate is 10 mm thick. | ✔ Correct: left it alone |
| Plate with one 10 mm hole | aluminium, CNC machining, 50 parts | Small holes | Holes should be at least 2.5 mm across. This one is 10 mm. | ✔ Correct: left it alone |
| Plate with one 10 mm hole | aluminium, CNC machining, 50 parts | Deep holes | A drilled hole should be no deeper than 4 times its width. This one is 1 times. | ✔ Correct: left it alone |
| L-shaped bracket with 4 holes | aluminium, CNC machining, 50 parts | Most of the stock block cut away | Only 16% of the starting block ends up in the part; 84% is cut away as waste. Brackets like this are usually bent from sheet or cut from angle instead. | ✔ Correct: flagged it |
| L-shaped bracket with 4 holes | aluminium, CNC machining, 50 parts | Tight internal corners | The inside corner is rounded to 5 mm, which a cutter reaches easily. | ✔ Correct: left it alone |
| L-shaped bracket with 4 holes | aluminium, CNC machining, 50 parts | Deep holes | The holes are shallower than they are wide. | ✔ Correct: left it alone |
| Block with a deep, narrow hole | aluminium, CNC machining, 20 parts | Deep hole | A drilled hole should be no deeper than 4 times its width. This one is 11 times (44 mm deep, 4 mm wide). | ✔ Correct: flagged it |
| Block with a deep, narrow hole | PLA plastic, 3D printing (FDM), 20 parts | Deep hole | Printed holes are built up layer by layer, not drilled, so depth is not a problem. Printed holes should be at least 2 mm wide; this one is 4 mm. | ✔ Correct: left it alone |
| Block with a deep, narrow hole | nylon, 3D printing (SLS), 20 parts | Blind hole traps powder | Loose powder gets stuck in a narrow hole with a closed end (4 mm wide, 44 mm deep). | ✔ Correct: flagged it |
| Block with a deep, narrow hole | nylon, 3D printing (SLS), 20 parts | A hole is deep for its diameter | Not anticipated by the case: review whether a guideline supports it. | ! Extra warning we didn't plan for |
| Plate with tiny 0.8 mm holes | aluminium, CNC machining, 20 parts | Small holes | Holes should be at least 2.5 mm across, and drills below 1 mm are impractical. These are 0.8 mm. | ✔ Correct: flagged it |
| Plate with tiny 0.8 mm holes | aluminium, CNC machining, 20 parts | Deep holes | The holes are 3.75 times deeper than wide, inside the 4 times limit. | ✔ Correct: left it alone |
| Box with very thin 0.6 mm walls | aluminium, CNC machining, 20 parts | Thin walls | Metal walls should be at least 0.8 mm. These are 0.6 mm. | ✔ Correct: flagged it |
| Box with very thin 0.6 mm walls | aluminium, CNC machining, 20 parts | Most of the stock block cut away | Only 7% of the starting block ends up in the part; 93% is cut away as waste. | ✔ Correct: flagged it |
| Box with very thin 0.6 mm walls | PLA plastic, 3D printing (FDM), 20 parts | Thin walls | Printed walls should be at least 0.8-1.0 mm. These are 0.6 mm. | ✔ Correct: flagged it |
| Box with 2 mm walls | ABS plastic, Injection moulding, 5000 parts | Thin walls | Moulded ABS walls should be 1.14-3.56 mm. These are 2 mm. | ✔ Correct: left it alone |
| Box with 2 mm walls | ABS plastic, Injection moulding, 5000 parts | Thick walls | Moulded ABS walls should be 1.14-3.56 mm. These are 2 mm. | ✔ Correct: left it alone |
| Box with 2 mm walls | ABS plastic, Injection moulding, 5000 parts | Uneven walls | Every wall is the same 2 mm, which is what moulding wants. | ✔ Correct: left it alone |
| Box with 2 mm walls | ABS plastic, Injection moulding, 5000 parts | No draft on vertical walls | Walls should taper by at least 0.5 degrees so the part slides out of the mould. These walls are perfectly straight. | ✘ Missed it (no rule for this yet) |
| Box with 2 mm walls | ABS plastic, 3D printing (FDM), 10 parts | Thin walls | Printed walls should be at least 0.8-1.0 mm. These are 2 mm. | ✔ Correct: left it alone |
| Solid block | ABS plastic, Injection moulding, 100 parts | Thick walls | Moulded ABS should be at most 3.56 mm thick. This block is solid, 20 mm. | ✔ Correct: flagged it |
| Solid block | ABS plastic, Injection moulding, 100 parts | Quantity too low for a mould | A mould costs thousands, so it is not worth making for only 100 parts. | ✔ Correct: flagged it |
| Solid block | ABS plastic, Injection moulding, 100 parts | Uneven walls | A solid block is thick rather than uneven, so the guide does not say. | – Not counted (guide is unclear) |
| Pocket with tight 0.5 mm corners | aluminium, CNC machining, 20 parts | Tight internal corners | Pocket corners should be rounded by at least a third of the pocket depth (15 mm deep, so 5 mm). These are 0.5 mm. | ✔ Correct: flagged it |
| Pocket with 2 mm corners | aluminium, CNC machining, 20 parts | Tight internal corners | Pocket corners should be rounded by at least a third of the pocket depth (15 mm deep, so 5 mm). These are 2 mm. | ✘ Missed it |
| Pocket with generous 6 mm corners | aluminium, CNC machining, 20 parts | Tight internal corners | Pocket corners should be rounded by at least 5 mm here. These are 6 mm. | ✔ Correct: left it alone |
| Pocket with perfectly sharp corners | aluminium, CNC machining, 20 parts | Tight internal corners | A spinning round cutter cannot make a perfectly sharp inside corner. | ✘ Missed it |
| Cube with a sealed hollow inside | aluminium, CNC machining, 10 parts | Sealed cavity | No cutting tool can reach a hollow that is sealed inside the part. | ✔ Correct: flagged it |
| Cube with a sealed hollow inside | nylon, 3D printing (SLS), 10 parts | Sealed cavity traps powder | Loose powder gets trapped inside a sealed hollow. | ✔ Correct: flagged it |
| Block with a 2 mm floor under a hole | aluminium, CNC machining, 20 parts | Thin walls | Metal walls should be at least 0.8 mm. This floor is 2 mm. | ✔ Correct: left it alone |
| Block with a 2 mm floor under a hole | aluminium, CNC machining, 20 parts | Deep holes | The hole is 1.8 times deeper than wide, inside the 4 times limit. | ✔ Correct: left it alone |
| Block with a 0.5 mm floor under a hole | aluminium, CNC machining, 20 parts | Thin walls | Metal walls should be at least 0.8 mm. This floor is 0.5 mm. | ✔ Correct: flagged it |
| 600 mm long beam | aluminium, CNC machining, 5 parts | Larger than the machine | A typical CNC mill handles parts up to about 500 mm. This beam is 600 mm. | ✔ Correct: flagged it |
| Flat 2 mm steel plate | steel, Laser cutting, 100 parts | Not a flat sheet | Laser cutters cut flat sheet. This is a flat 2 mm plate. | ✔ Correct: left it alone |
| Thick 30 mm steel block | steel, Laser cutting, 10 parts | Not a flat sheet | Laser cutters cut flat sheet, not 30 mm thick blocks. | ✔ Correct: flagged it |
| Thick 30 mm steel block | steel, Laser cutting, 10 parts | Part is larger than a typical Sheet laser cutting envelope | Not anticipated by the case: review whether a guideline supports it. | ! Extra warning we didn't plan for |
| Plate with one 10 mm hole | aluminium, 3D printing (FDM), 10 parts | Material cannot be made by process | FDM printers melt plastic; they cannot print aluminium. | ✔ Correct: flagged it |

## Cost

| Step | Worked out by hand | By hand | Platform | Result |
|---|---|---|---|---|
| Stock block mass x price | block = part + 3 mm each side = 106 x 56 x 16 mm; x 2700 kg/m3 x $8/kg (rate book) | 2.05 | 2.05 | ✔ |
| Machining minutes per part | roughing (stock - part) cm3 / 30 cm3/min + finishing area cm2 / 40 cm2/min + 0.3 min x 1 hole, x complexity (1 + 0.5 x 23.7/100, index as measured), + 2 min handling | 7.72 | 7.72 | ✔ |
| Machining cost per part | minutes / 60 x $75/h machine rate | 9.65 | 9.65 | ✔ |
| Setup share per part | 60 min setup x $75/h, spread over 50 parts | 1.50 | 1.50 | ✔ |
| Unit cost | stock + machining + setup share | 13.20 | 13.20 | ✔ |

| Check | Platform's numbers | Result |
|---|---|---|
| Unit cost falls as quantity rises (cnc machining) | $84.59 > $17.09 > $10.34 > $9.66 > $9.60 | ✔ |
| Unit cost falls as quantity rises (fdm 3d printing) | $18.19 > $9.19 > $8.59 > $8.59 > $8.59 | ✔ |
| Unit cost falls as quantity rises (injection molding) | $5,160.32 > $516.32 > $51.92 > $5.48 > $0.84 | ✔ |
| At 10 parts, moulding is the most expensive way to make the box | moulding $516.32, CNC $17.09, FDM $9.19 | ✔ |
| At 10,000 parts, moulding is the cheapest way to make the box | moulding $0.84, CNC $9.60, FDM $8.59 | ✔ |
| Titanium costs more than aluminium for the same part | Ti $82.40 vs Al $13.20 | ✔ |
| Stainless steel takes longer to machine than aluminium | stainless 20.68 min vs aluminium 7.72 min | ✔ |
| Precision tolerance costs more than standard | precision $20.92 vs standard $13.20 | ✔ |
| No price for an impossible material/process pair | cost task failed: Aluminum 6061-T6 cannot be made by FDM 3D printing, so there is nothing to price. Choose a compatible material or a different process. | ✔ |

Real quotes still to be filled in (spreadsheet tab 3, section C).

## Bad files

| File | Problem | Result |
|---|---|---|
| broken.step | A truncated STEP file | ✔ |
| open.stl | A mesh with a hole in it | ✔ |
| sketch_only.FCStd | A FreeCAD project with only a sketch | ✔ |
| two_bodies.FCStd | A FreeCAD project with two bodies | ✔ |

## AI explanations

| Part | Problems it explained | Made anything up? | Result |
|---|---|---|---|
| Plate with one 10 mm hole | none to explain | no | ✔ |
| Block with a deep, narrow hole | deep_hole | no | ✔ |
| Box with very thin 0.6 mm walls | thin_wall, high_material_removal | no | ✔ |
| Solid block | thick_wall_moulding, moulding_low_quantity | no | ✔ |
| Pocket with perfectly sharp corners | none to explain | no | ✔ |
| Cube with a sealed hollow inside | enclosed_void | no | ✔ |

## Rules vs published guides

| Process | Rule | Platform | Guide | Verdict |
|---|---|---|---|---|
| CNC | Minimum wall, metal | 0.8 mm | 0.8 mm recommended, 0.5 mm feasible | Agrees |
| CNC | Minimum wall, plastic | 0.8 mm (same for all materials) | 1.5 mm recommended, 1.0 mm feasible | Looser: plastic walls of 0.8-1.5 mm pass |
| CNC | Minimum hole diameter | 1.0 mm | 2.5 mm recommended; drilling feasible above 1 mm | Matches the feasible limit, not the recommended one |
| CNC | Hole depth / diameter | 5x | 4x recommended, 10x typical, 40x feasible | Slightly looser than recommended |
| CNC | Internal corner radius | 1.0 mm, fixed | At least 1/3 of the cavity depth | Looser for any pocket deeper than 3 mm |
| FDM | Minimum wall | 0.8 mm | 0.8-1.0 mm across published guides | At the low end of the range |
| FDM | Minimum hole diameter | 2.0 mm | 2.0 mm | Agrees |
| Injection moulding | Minimum wall | 1.0 mm | ABS: 1.14 mm | Slightly looser |
| Injection moulding | Thick wall warning | 4.0 mm | ABS: 3.56 mm maximum | Slightly looser |
| Injection moulding | Wall uniformity | median/thin ratio above 2 | Keep walls uniform | Agrees in intent |
| Injection moulding | Draft angle | Not checked | At least 0.5 degrees on vertical faces | Missing rule |

## Sources

- Hubs (Protolabs Network), 'How to design parts for CNC machining': <https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/>
- Protolabs, 'Design guidelines: plastic injection molding' and wall-thickness design tips: <https://www.protolabs.com/services/injection-molding/plastic-injection-molding/design-guidelines/>
- University of Zurich Additive Manufacturing, 'Design Guideline FDM': <https://www.amf.uzh.ch/dam/jcr:fd1ee024-1a98-488b-89ec-ffd85befa786/Design-Guideline-FDM.pdf>
- General manufacturing practice (no single published figure)
- The platform's own review threshold (not an external guideline)
