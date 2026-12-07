"""Evaluation cases for the AI design review.

Each case is a part whose problems are known in advance, so the review can be
scored rather than admired. The geometry is real - measured by the OCCT engine
from the sample files - and the expectations are written by hand from what the
part actually is.

`must_cover` lists finding ids the review has to address, because a blocking
problem that goes unmentioned is the failure that matters most.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from app.models.domain import AnalysisConfig
from app.models.enums import AnalysisModule, ManufacturingProcess as P

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


@dataclass(frozen=True)
class EvalCase:
    name: str
    file: str
    extension: str
    material_id: str
    process: P
    quantity: int
    # Findings the review must address by id.
    must_cover: tuple[str, ...] = ()
    # Numbers the review should reference, as strings the text may contain.
    should_mention: tuple[str, ...] = ()
    # Words that would signal invented or off-topic content.
    should_not_mention: tuple[str, ...] = ()
    notes: str = ""

    def config(self) -> AnalysisConfig:
        return AnalysisConfig(
            material_id=self.material_id,
            process=self.process,
            quantity=self.quantity,
            modules=[AnalysisModule.MANUFACTURABILITY],
        )

    def path(self) -> Path:
        return SAMPLES / self.file


CASES: tuple[EvalCase, ...] = (
    EvalCase(
        name="bracket_cnc",
        file="l_bracket.step",
        extension=".step",
        material_id="al_6061_t6",
        process=P.CNC_MACHINING,
        quantity=10,
        must_cover=("high_material_removal",),
        should_mention=("84.4", "8"),
        notes="Machinable, but most of the block is cut away.",
    ),
    EvalCase(
        name="bracket_printed_in_metal",
        file="l_bracket.step",
        extension=".step",
        material_id="al_6061_t6",
        process=P.FDM_3D_PRINTING,
        quantity=10,
        must_cover=("material_process_mismatch",),
        should_not_mention=("cannot be determined",),
        notes="Blocking: an FDM printer cannot process aluminium.",
    ),
    EvalCase(
        name="sealed_box_moulded",
        file="hollow.step",
        extension=".step",
        material_id="abs",
        process=P.INJECTION_MOLDING,
        quantity=5000,
        must_cover=("enclosed_void",),
        should_mention=("2",),
        notes="Blocking: a sealed cavity's core could never be withdrawn.",
    ),
    EvalCase(
        name="block_as_sheet",
        file="plate.step",
        extension=".step",
        material_id="steel_1018",
        process=P.SHEET_LASER_CUTTING,
        quantity=50,
        must_cover=("not_sheet_like",),
        notes="Blocking: a 20 mm block is not sheet metal.",
    ),
    EvalCase(
        name="freecad_plate_printed",
        file="partdesign.FCStd",
        extension=".fcstd",
        material_id="pla",
        process=P.FDM_3D_PRINTING,
        quantity=1,
        must_cover=(),
        should_mention=("20",),
        notes="Should come back close to clean: a thick plate suits FDM.",
    ),
)
