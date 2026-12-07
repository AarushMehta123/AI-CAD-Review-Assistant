# Validation (Goal 7)

Checks the platform against answers worked out by hand and against published
design-for-manufacturing guidelines, using reference parts modelled in FreeCAD.

| File | What it is |
|---|---|
| `build_parts.py` | Builds the 17 reference parts in FreeCAD |
| `parts/` | Each part as a FreeCAD project (`.FCStd`, open it in FreeCAD) and a STEP export |
| `cases.py` | The hand calculations, the guideline each design case is judged by, and the sources |
| `run_validation.py` | Runs every case through the platform's API and scores it |
| `report.py` | Writes the spreadsheet and the Markdown report |
| `results/Validation_Report.xlsx` | Every check, with the hand calculation as a live Excel formula |
| `results/VALIDATION_REPORT.md` | The written report |

## Running it

Rebuild the parts (only needed if `build_parts.py` changes):

```bash
"C:/Program Files/FreeCAD 1.1/bin/freecadcmd.exe" validation/build_parts.py
```

Run the validation (rules, measurements, cost, faulty files):

```bash
backend/.venv/Scripts/python.exe validation/run_validation.py
```

Add `--ai` to also test the AI review on six representative cases. That sends
the measured results (never the CAD files) to the provider configured in
`backend/.env` and spends free-tier quota. Every other case runs with the AI
switched off.

To rebuild only the spreadsheet and report from the last run (for example after
rewording a note in `cases.py`), run `backend/.venv/Scripts/python.exe validation/report.py`.

The spreadsheet needs `openpyxl` in the backend's environment
(`pip install -r validation/requirements.txt`).

## How it is judged

- **Measurements** are compared with a formula written out by hand (volume, area,
  hole sizes, wall thickness, corner radii). FreeCAD's own figure is shown beside
  them as a second opinion.
- **Design review** cases are judged by the published guideline, not by the
  platform's own limit. Where the two disagree, the guideline wins and the case
  counts as a miss or a false alarm.
- **Cost** is recomputed by hand from the rate book for one part, then checked
  for behaviour standard practice predicts (unit cost falls with quantity,
  moulding wins only at volume, titanium costs more than aluminium, and so on).
  Comparison with commercial quotes is left to be filled in by hand in the
  spreadsheet's "Quotes (fill in)" sheet.
- **Faulty files** must produce a stated reason, never a crash or invented numbers.
