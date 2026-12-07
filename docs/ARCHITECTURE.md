# Architecture

How Goal 1 is built, and where Goals 2–8 attach.

## Guiding principle

```
CAD file
   ↓
OCCT / deterministic engineering algorithms
   ↓
verified numeric results
   ↓
AI agent
   ↓
interpretation + recommendations
```

The AI never performs a calculation that software can compute deterministically.
It receives already-verified numbers and explains them. This is enforced by the
`DesignReviewAgent` interface, whose input is a structured findings payload —
not raw geometry.

## Core domain model

```
Upload  ──<  AnalysisJob  ──<  AnalysisTask (one per module)
```

This is the decision that makes Goals 2–5 additive. Each future capability is a
*task type*, not a new subsystem: adding an analysis means registering
one more `Analyzer`, and it immediately gains job creation, status tracking,
persistence, API exposure and UI rendering.

`TaskStatus.NOT_IMPLEMENTED` is a first-class state. A job that could run
nothing resolves to `JobStatus.BLOCKED`, which is deliberately distinct from
`COMPLETED` — the API cannot accidentally imply an analysis succeeded.

## Extension points

Each seam is a `Protocol` with a placeholder implementation that raises rather
than returning plausible numbers.

| Goal | Interface | File | To implement |
|------|-----------|------|--------------|
| 2 | `CadProcessor` | `services/cad/base.py` | Write `OcctCadProcessor.extract_geometry`, return it from `deps.get_cad_processor` |
| 3 | `DesignReviewAgent` | `services/ai/base.py` | Implement; call it from `ManufacturabilityAnalyzer` |
| 4 | `CostEstimator` | `services/costing/base.py` | Implement; call it from `CostAnalyzer` |
| 5 | Viewer highlighting | `components/viewport/` | Locate each finding on the part and highlight it |
| 6 | `ReportGenerator` | `services/reports/base.py` | Implement; add a `/analyses/{id}/report` route |
| — | `Repository` | `repositories/base.py` | Add `SqlRepository`, swap in `deps.get_repository` |
| 8 | `StorageBackend` | `storage/base.py` | Add S3/Supabase backend, swap in `deps.get_storage` |

`app/api/deps.py` is the only place concrete implementations are chosen. Every
swap above is a one-line change there.

## The capability manifest

`GET /api/v1/capabilities` returns supported formats, materials, processes and
analysis modules — each with an `implemented` flag and the goal that delivers
it. The frontend renders every "Available" / "Planned" badge from this
response.

This means the UI **cannot** claim a capability the backend does not have.
Since Goal 2 the flags are computed at runtime, not hardcoded: format
`parsing_implemented` comes from `CadProcessor.supports()`, and the Geometry
module's `implemented` from whether the OCCT bindings import. A server without
the CAD kernel therefore advertises parsing as unavailable instead of failing
on the first upload.

## Geometry engine (Goal 2)

```text
stored file ─► loader ─► B-Rep (STEP, IGES) ─► exact integrals ─┐
                    └─► mesh (STL) ──────────► mesh integrals ─┤
                                                               ├─► GeometryReport
             B-Rep ─► tessellation ─► ray-cast wall thickness ─┘    (cached on Upload)
```

| Module | Responsibility |
|---|---|
| `services/cad/geometry.py` | `GeometryReport` — the typed contract Goals 3–6 consume |
| `services/cad/occt/loader.py` | Read STEP/IGES/STL; heal invalid shapes; sew IGES surfaces |
| `services/cad/occt/brep.py` | Exact volume, area, centroid, boxes, topology, hole count |
| `services/cad/mesh.py` | Kernel-free mesh maths and the wall-thickness ray caster |
| `services/cad/complexity.py` | Transparent complexity heuristic |
| `services/cad/occt_processor.py` | Orchestrates the above behind `CadProcessor` |
| `services/geometry_service.py` | Compute once per upload, cache, reuse |

**Three kinds of number, labelled as such.** Volume, area, centroid and boxes
are exact kernel integrals over the true surfaces. Wall thickness is *sampled*
(600 area-weighted rays, fixed seed, so results repeat) and the report states
its sample count and tessellation tolerance. Complexity is a *heuristic* whose
inputs and weights are returned with it.

**Through-holes are derived, not detected.** The Euler–Poincaré relation
V − E + F − (L − F) = 2(S − G) gives the genus G of the solid exactly. That
counts through-holes and handles; blind holes and sealed voids correctly do
not change it.

**Absent beats estimated.** Open geometry gets no volume, centroid or
thickness. STL gets no topology, hole count, oriented box or complexity,
because a triangle mesh has no features. Each omission carries its reason in
`integrity.warnings`.

**FreeCAD projects are read without FreeCAD.** An `.FCStd` is a ZIP of
`Document.xml` plus one OCCT `.brp` per shape (`services/cad/occt/freecad.py`).
PartDesign features are stored cumulatively, so only each Body's final shape
is measured; outside Bodies, Part-workbench results count only if no other
operation consumed them. The report's `source_note` names what was measured.

**Uploads are checked by content, not just name** (`services/cad/sniff.py`).
A FreeCAD project saved under a `.step` name is caught at upload with a fix,
instead of failing later in the parser. It only rejects when certain.

**3D viewer shows the real model.** `GET /uploads/{id}/mesh` returns a binary
STL tessellated from the model (coarser than the analysis mesh), cached beside
the upload and deleted with it. The browser stands it Z-up, rests it on the
grid and scales it for display; the dimension readout is the true size.

**Units.** STEP and IGES are converted to millimetres from the unit the file
declares. FreeCAD always stores millimetres. STL has no unit field and is taken as millimetres, which the report
says.

**Verified against closed-form answers.** `tests/cad_fixtures.py` builds real
STEP, IGES and STL exports with hand-calculated expectations: B-Rep volume and
area agree to better than 1e-9 relative, an inch-declared cube reads back as
25.4 mm, a 2 mm-walled hollow part measures 2.0 mm, and a filleted L-bracket
with six holes was checked by hand (113,166.6 mm³ expected, 113,166.5 reported).

**Not yet done:** a processing timeout, a size cap on how many triangles the
wall-thickness sampler will accept, and applying App::Part container
placements in FreeCAD projects.

## AI design review (Goal 3)

```text
geometry ─► DFM rules ─► findings (measurement vs limit) ─┬─► report
                                                          └─► AI agent ─► explanation, priority
```

Two layers, and the split is the point. The rules decide *what is wrong*; the
AI only decides *how to say it*. If the AI is unavailable the findings are
unchanged and the report says the interpretation is missing.

| Module | Responsibility |
|---|---|
| `analysis/dfm/limits.py` | Process capability table (nominal guidelines, stated as such) |
| `analysis/dfm/rules.py` | Deterministic rules: walls, holes, corners, voids, envelope, economics |
| `analysis/dfm/models.py` | `Finding` — measurement, limit, basis, deterministic fix |
| `ai/payload.py` | The privacy boundary: builds the facts sent to the provider |
| `ai/gemini.py` | One JSON-in/JSON-out call; key in a header, errors scrubbed |
| `ai/review_agent.py` | Prompt, validation, number verification |

**The AI never receives a CAD file.** `payload.py` builds its input field by
field from an explicit whitelist, so a geometry field added later cannot leak
by default. Excluded deliberately: the file and its triangles, the file name,
content hash, storage keys, ids, and FreeCAD object labels (the user's own
naming). A test asserts these never appear.

**The AI cannot invent findings or numbers.** It may only comment on finding
ids the rules produced — others are discarded — and every number in its answer
is checked against the facts it was given. Anything matching nothing is listed
as `unverified_figures` and shown to the reader as unfounded, rather than
being presented as a measurement.

**Failure is a state, not an exception.** No key, a refused key, a timeout, a
blocked or malformed answer all resolve to `available: false` with a reason a
user can act on. The analysis still completes.

**Google Gemini is an external, billable service** (free tier in AI Studio).
It is the one place this project talks to a third party. Set
`AIEDA_GEMINI_API_KEY` in `backend/.env` (gitignored) to enable it, or
`AIEDA_AI_PROVIDER=none` to switch the layer off.

**Limits are guidelines, not a supplier's spec sheet.** Every finding reports
the limit it used and where it came from, so a shop with different tooling can
see exactly what to adjust. Draft angles, tolerances, undercuts and threads are
not checked yet.

## Cost estimation (Goal 4)

```text
geometry + material + process + quantity ─► process model ─► priced at quantity ─► CostEstimate
                                                 ▲
                                            rate book
```

Deterministic, with no language model involved. Cost is arithmetic on measured
geometry, so it is done by code that can be read and tested.

| Module | Responsibility |
|---|---|
| `costing/rates.py` | Every price and machine rate, with unit and basis |
| `costing/cnc.py` | Stock block, material removed, surface finished, holes |
| `costing/additive.py` | FDM (deposited volume), SLA (height), SLS (share of a packed build) |
| `costing/forming.py` | Injection moulding (tooling, cooling time) and laser cutting (cut length) |
| `costing/estimator.py` | Chooses the model, prices it, builds the quantity curve, refuses bad inputs |
| `costing/models.py` | `CostEstimate` — lines, each with the arithmetic that produced it |

**Each process is driven by what physically drives it.** Milling time follows
material removed and surface finished. FDM time follows deposited volume
(shell plus sparse infill, not the solid volume). SLA cures whole layers, so
its time follows height. SLS charges a part for the share of a packed chamber
its bounding box occupies. Moulding cycle time follows the square of wall
thickness. Laser time follows the outline length of the largest flat face,
which the geometry engine measures.

**Rates are assumptions, and are presented as assumptions.** Prices are not
facts about a part the way its volume is. They live in one file, each with a
unit and what it represents, and every estimate returns the rates it used.
The estimate carries a range (30-40% either way) and a statement that it is
not a quotation.

**The quantity curve is the main result.** One-off costs (setup, tooling) are
kept separate from per-part costs, so the unit price can be shown at 1, 10,
100, 1,000 and 10,000. That is where processes overtake one another: the
sample bracket costs about $1,000 each to mould at 10 and under $4 at 10,000,
while printing stays near $30 throughout.

**It refuses rather than guesses.** No measurable volume, a custom material, a
material the process cannot use, a block sent for laser cutting, or a material
with no price for that process: each fails the task with the reason.

**Checked by hand.** `tests/test_costing.py` derives every expected figure in
a comment from the rate book and compares the model against it, then asserts
properties any estimate must have: the lines add up to the unit cost, every
line shows its working, and unit cost never rises with quantity.

**Three user inputs adjust the base estimate**, applied in the estimator so
they behave the same for every process: tolerance multiplies the process-time
line (1.0, 1.3, 1.8), surface finish adds a cost per cm2 of surface, and a
supplier margin is added on top and shown as its own line. All default to
"no adjustment". The margin is the user's figure, and the estimate says so.

**Not modelled:** multiple setups or 5-axis work, heat treatment, support
removal and shipping. Parts per mould cavity is fixed at one.

## Issue highlighting in the viewer (Goal 5)

Every finding that belongs to a place on the part carries `locations`: points
in the model's own millimetre coordinates, with a label ("0.80 mm hole, 20.00
mm deep"). The viewer maps them with the same transform it applies to the
mesh, so a marker sits where the kernel measured the problem.

| Finding | Where the point comes from |
|---|---|
| Small or deep hole, blind hole (powder) | Midpoint of the cylinder axis, from the face's UV bounds |
| Tight internal corner | The fillet face evaluated at its UV centre |
| Thin wall | Thinnest ray-cast samples, spread at least 5% of the part apart |
| Enclosed void | Centre of each inner shell's bounding box |

**Whole-part findings have no marker** (overall size, volume, material
choice). The findings list says "Applies to the whole part" rather than
pointing at an arbitrary spot.

**Selection is shared both ways.** Clicking a marker selects its finding;
"Show on part" in the findings list scrolls to the viewer, turns the camera
to the first location and stops auto-rotation. Markers draw on top of the
part (no depth test) so a hole on the far side is still findable.

**Wall thickness mode colours the part itself.** `GET
/uploads/{id}/thickness` casts one ray inward from every triangle of the
served view mesh, so the colours line up with the mesh the browser draws,
and caches the result beside the upload. Red is at or below the selected
process's minimum wall; triangles whose ray hits nothing are grey rather than
guessed. Meshes above 20,000 triangles are refused with a reason instead of
taking minutes.

**Old analyses still open.** Geometry schema version 4 added the locations;
a report cached under an older version is recomputed, and any finding stored
without locations simply shows no marker.

**Checked numerically.** Marker positions were run through three.js's own
transforms and compared with the viewer's mapping (worst error 6e-8 scene
units), and hole markers were confirmed to sit on their axes.
`tests/test_issue_locations.py` covers each location source, the spacing of
thin spots, old cached data and the thickness map's cache and refusal.

## Engineering reports (Goal 6)

`GET /api/v1/analyses/{id}/report` returns a PDF, generated on request from
the analysis's stored results. Nothing is re-run, so the report says exactly
what the app showed. ReportLab, pure Python, server-side: an engineering
report is printed, emailed and filed, so it has to look the same everywhere.

| Module | Responsibility |
|---|---|
| `reports/pdf.py` | Assembles the document; every requested module appears |
| `reports/sections_part.py` | Cover, summary, module status, geometry |
| `reports/sections_results.py` | Design review, AI interpretation, cost, limitations |
| `reports/views.py` | Orthographic views drawn from the part's own mesh |
| `reports/styles.py` | Page frame, typography, and text made safe for print |

**The part is drawn from its own geometry.** Top, front and side projections
at one shared scale, from the same mesh the 3D viewer uses: faces lightly
shaded, the shape carried by silhouette and feature-edge outlines, with faces
and edges depth-sorted together so lines behind the part stay hidden.

**Every section names its kind of evidence:** measured by the CAD kernel,
rule-based, AI-written, or an estimate. A module that failed or is not built
appears with its reason, so a report never reads as more complete than the
analysis behind it. If the model file has since been removed, the report is
still produced from the stored results, without drawings.

**Text is made safe before it is typeset.** File names, analysis names and
AI-written prose go through one function that escapes markup (a name
containing `<` would otherwise break the layout or be read as a tag) and
replaces characters the built-in PDF fonts cannot draw (`>=` for the Unicode
symbol, which would otherwise print as a box).

**Reading the generated report caught real defects**, which is why tests read
the PDF back as text rather than only checking it exists: "Cnc machining",
mixed-precision dimensions, one mass rounded two ways, and two box "fill"
figures that looked contradictory. The AI interpretation caught one more: the
topological count of through *openings* (which includes slots and cut-outs)
had been labelled "through-holes" beside a table of round holes only.

**Tests never call an AI provider.** `conftest.py` sets `AIEDA_AI_PROVIDER=none`.
Without it, tests that ran the design review through the API read the
developer's `.env`, called live providers, and took 96 seconds instead of 6.

## Validation (Goal 7)

`validation/` checks the platform against answers worked out independently of
it. Seventeen reference parts are modelled in FreeCAD (`build_parts.py`), each
simple enough to calculate by hand, and run through the real API by
`run_validation.py`. Results go to `validation/results/`: a spreadsheet whose
expected values are the hand calculations as live Excel formulas, and a
written report.

| Check | Judged against | Result |
|---|---|---|
| Volume, area, holes, walls, corner radii | Hand calculation (FreeCAD's figure beside it) | 42 / 43 |
| Design problems raised | Published guidelines (Hubs CNC, Protolabs moulding, UZH FDM) | 16 / 19 caught |
| Good designs left alone | The same guidelines | 15 / 15, no false alarms |
| Cost arithmetic | The rate book, recomputed by hand | 5 / 5 |
| Cost behaviour | Standard practice (quantity, process crossover, material, tolerance) | 9 / 9 |
| Faulty files | A stated reason, never a crash or invented figure | 4 / 4 |
| AI review (6 cases, `--ai`) | Explains only real findings, quotes only measured figures | 6 / 6 |

**The guideline decides, not the platform's own limit.** Where they differ,
the case counts against the platform. That is where every miss came from:

- *Sharp internal corners are not detected.* Corners are found from fillet
  faces, so a pocket with no fillet reports no corner at all, and the one
  corner no cutter can make passes silently.
- *The corner limit is a fixed 1 mm.* The guideline scales it with pocket
  depth (radius at least a third of the depth), so an R2 corner in a 15 mm
  pocket passes here but not there.
- *Draft is not checked* for moulding, as the process notes already state.

The limits audit also shows CNC uses one 0.8 mm minimum wall for every
material, where the guideline asks 1.5 mm for plastics.

**Not validated here:** prices against the market. The rate book is checked
for arithmetic and behaviour, but whether $75/h is a fair shop rate needs
real quotes, which the spreadsheet's "Quotes (fill in)" sheet is set up to
take.

## Providers: local or hosted

The review agent takes any client satisfying `ai/provider.py`, so the model
behind it is configuration:

| `AIEDA_AI_PROVIDER` | Cost | Data | Speed on this hardware |
|---|---|---|---|
| `ollama` | free | never leaves the machine | slow: CPU inference, tens of seconds |
| `gemini` | billable (free tier) | derived numbers only, sent to Google | ~7 s |
| `none` | free | nothing sent | rules only, no prose |

Both clients raise the same two errors, so the agent treats a missing local
model exactly as it treats a retired hosted one: report it, keep the findings.

**The local model is built, not downloaded.** `ai/build_model.py` renders a
Modelfile from `review_agent.SYSTEM_PROMPT` plus the worked examples in
`ai/examples.py`, then has Ollama create `aieda-reviewer`. The prompt lives in
one place, so the local and hosted models are always instructed identically.

```
winget install Ollama.Ollama
.venv/Scripts/python.exe -m ai.build_model            # qwen2.5:7b-instruct
.venv/Scripts/python.exe -m ai.build_model --base qwen2.5:3b-instruct   # faster
```

**Why weight fine-tuning is not part of this project.** It needs three things
this project does not have: a CUDA GPU (the dev machine has an AMD integrated
GPU with 0.5 GB of dedicated video memory), a corpus of expert-written reviews
to learn from, and a reason to prefer learned wording over instructions that
can be read and audited. A Modelfile is inspectable, diffable and reversible;
trained weights are none of those. If a dataset ever exists, the honest route
is LoRA on rented GPU time, exported to GGUF and loaded here with Ollama's
`ADAPTER` directive - which the provider layer already supports, since it only
ever names a model.

## Tuning the AI review (and why not fine-tuning)

**Fine-tuning is not available on an AI Studio key.** Checked directly against
the live API: `GET /tunedModels` returns `501 UNIMPLEMENTED`, and no base model
advertises a tuning method. Google moved custom tuning to Vertex AI, which
needs a billed GCP project and a service account.

It would also have been the wrong tool. There is no corpus of expert-written
design reviews to train on, so tuning would teach wording rather than
correctness - and correctness is what this module is judged on.

**What replaces it: measurement.** `backend/evals/` holds parts whose problems
are known in advance, and scores each review against them:

| Metric | What it protects |
|---|---|
| `coverage` | Every problem the rules found is addressed |
| `blocking_first` | A part that cannot be made is the first thing said |
| `risk_matches` | Stated risk equals the worst rule severity |
| `grounded` | No number appears that was not supplied |
| `mentions_key_numbers` | The review talks about the real feature sizes |
| `specific_advice` | Suggestions name a change, not "consider optimising" |
| `concise` | Summary and notes stay readable |

Run it with `python -m evals.run --label <name>`; each run saves a JSON record
so a prompt or model change can be shown to help. It calls the live provider,
so it costs quota and is deliberately not part of `pytest`.

**What the harness found**, in one sitting:

* The default model, `gemini-2.5-flash`, was retired for new keys. The agent
  now falls back to another model when a name is not recognised.
* `gemini-3.8-flash` answers in ~4 s against ~25 s for `gemini-3.5-flash`, but
  returned `503 out of capacity` on 3 of 5 calls. Retrying transient 503s fixed
  that: 5/5 at score 0.99, mean latency ~7 s.
* The facts sent to the model contradicted themselves: stock utilisation was
  measured from the axis-aligned box while the "material removed" rule used the
  tighter oriented box. The model quoted the wrong one of our own two numbers.
  Both now come from the same block.
* The number verifier flagged "17.3%" as invented when it had been given the
  fraction `0.173`. Percentage equivalents now count as grounded.
* An earlier payload sent the ray caster's *maximum* thickness, which is the
  distance through the solid, not a wall. The model duly asked about a "120 mm
  wall". Only the thin-side statistics are sent now.

**Model choice is configuration, not code**: `AIEDA_GEMINI_MODEL`,
`AIEDA_GEMINI_THINKING_LEVEL` (internal reasoning; "low" is much faster at the
same score) and `AIEDA_GEMINI_FALLBACK_MODELS`.

**Free-tier quota is a real limit.** Repeated eval runs exhaust it, and reviews
then report "quota reached" until it resets. That is a provider limit, not a
failure of the analysis: the deterministic findings are unaffected.

## Scope decisions

**Structural analysis is out of scope.** The original brief listed basic
structural analysis among the eventual capabilities. It was weighed as either
beam-theory screening or full finite element analysis, and removed by the
project owner's decision. The module, its enum value and its UI are gone.
Analyses saved while it existed still load: `RETIRED_MODULES` in
`models/enums.py` drops it from saved data on read, while new requests that
name it are rejected. Reports state that structural loading is not assessed.

## Decisions worth knowing

**Monorepo, two processes.** The backend carries the heavy native dependency
(OCCT); keeping the frontend independent means that packaging weight never
reaches it.

**OCCT via OCP, not `pythonocc-core` (Goal 2).** Goal 1 planned on
`pythonocc-core`, which is distributed only through conda-forge and would have
forced a conda environment or Docker image. Goal 2 uses `cadquery-ocp` instead:
the same Open CASCADE kernel, with native pip wheels for Windows, Linux and
macOS, so it installs into the existing venv. Costs: it pins OCCT 8, whose
binding names differ from older OCCT examples online, and it hard-depends on
`vtk` (~80 MB) even though the geometry code never uses it. Both sit behind
`CadProcessor`, so switching bindings later touches only `services/cad/occt/`.

**JSON file store, not a database.** Goal 1 only needs metadata to survive
between the upload request and the analysis request. `JsonRepository` satisfies
the same `Repository` protocol PostgreSQL will. Its process-local lock is the
explicit trigger to migrate: the moment the backend runs more than one worker,
move to Postgres.

**Analysis runs inline.** Geometry extraction is the only real work so far,
and it takes well under a second for typical parts and is cached per upload,
so a background queue is still premature. There is no timeout yet: a very
large or pathological model blocks its request until OCCT finishes. `AnalysisService.run_job` is already isolated as the unit
that becomes a worker task, and the API contract (create a job, then poll it)
already assumes asynchrony — so adding a queue changes no route and no client
code.

**Uploads are stored on disk.** Necessary because analysis happens in a later
request than upload. They are working data, not archives: `max_upload_bytes`
caps them, `DELETE /uploads/{id}` discards them, and `upload_retention_hours`
records the intended lifetime (cleanup job still to be written).

**No external AI calls.** CAD files are never transmitted off the backend. When
Goal 3 adds a model provider, it receives a structured findings payload only.
Any such provider is a paid API and must be flagged before adoption.

**Material properties are reference inputs, not results.** The catalog in
`services/costing/materials.py` holds nominal handbook values (density, yield
strength, elastic modulus) needed to populate the configuration UI and to feed
Goals 4–5. They are labelled as nominal and unsuitable for certification.

## Frontend structure

- `app/(app)/` — a route group so every screen shares `AppShell` chrome
- `lib/api.ts` — the only place that talks to the network; typed, with a single
  `ApiError` shape. Uploads use `XMLHttpRequest` because `fetch` cannot report
  upload progress, so the progress bar shows real bytes sent
- `hooks/` — `useCapabilities` (backend manifest) and `useCadUpload` (upload
  lifecycle: validation, progress, cancellation)
- `types/api.ts` — mirrors `backend/app/schemas/api.py`; keep them in sync
- Theme tokens live as CSS custom properties in `app/globals.css` and are
  exposed to Tailwind via `@theme inline`

Client-side file validation exists for fast feedback only. The backend
re-validates everything, since client checks can be bypassed.
