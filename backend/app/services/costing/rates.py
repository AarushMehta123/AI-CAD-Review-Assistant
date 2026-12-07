"""The rate book: every price and rate the cost models use.

Costs are market-dependent, so none of these numbers is a fact about the
world in the way a measured volume is. They are stated assumptions - nominal
figures for a small job shop, in US dollars - kept in one place, each with its
unit and what it represents, and all returned with every estimate so a reader
can see exactly what was assumed and substitute their own.

Material prices depend on the form the process consumes: billet for a mill is
not priced like filament for a printer, even when both are "ABS".
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import ManufacturingProcess as P
from app.models.enums import SurfaceFinish, ToleranceClass

CURRENCY = "USD"
# When these figures were last reviewed. Estimates quote it.
RATE_BOOK_DATE = "2026-10"


@dataclass(frozen=True)
class Rate:
    value: float
    unit: str
    basis: str


# --- Material prices, USD per kg, by feedstock form ---------------------------------
_BILLET = "Bar and plate stock, small-quantity retail."
_SHEET = "Sheet stock, small-quantity retail."
_FILAMENT = "1.75 mm filament, mid-range brand."
_POWDER = "SLS powder; price reflects refresh-rate losses separately."
_PELLET = "Moulding pellets, 25 kg bags."

MATERIAL_PRICE: dict[str, dict[str, Rate]] = {
    "billet": {
        "al_6061_t6": Rate(8.0, "USD/kg", _BILLET),
        "steel_1018": Rate(3.0, "USD/kg", _BILLET),
        "stainless_304": Rate(9.0, "USD/kg", _BILLET),
        "ti_6al_4v": Rate(80.0, "USD/kg", _BILLET),
        "abs": Rate(8.0, "USD/kg", _BILLET),
        "pla": Rate(9.0, "USD/kg", _BILLET),
        "nylon_pa12": Rate(12.0, "USD/kg", _BILLET),
    },
    "sheet": {
        "al_6061_t6": Rate(7.0, "USD/kg", _SHEET),
        "steel_1018": Rate(2.5, "USD/kg", _SHEET),
        "stainless_304": Rate(8.0, "USD/kg", _SHEET),
        "ti_6al_4v": Rate(75.0, "USD/kg", _SHEET),
        "abs": Rate(7.0, "USD/kg", _SHEET),
        "pla": Rate(8.0, "USD/kg", _SHEET),
        "nylon_pa12": Rate(11.0, "USD/kg", _SHEET),
    },
    "filament": {
        "abs": Rate(25.0, "USD/kg", _FILAMENT),
        "pla": Rate(22.0, "USD/kg", _FILAMENT),
        "nylon_pa12": Rate(60.0, "USD/kg", _FILAMENT),
    },
    "powder": {
        "nylon_pa12": Rate(70.0, "USD/kg", _POWDER),
    },
    "pellet": {
        "abs": Rate(3.0, "USD/kg", _PELLET),
        "pla": Rate(3.5, "USD/kg", _PELLET),
        "nylon_pa12": Rate(6.0, "USD/kg", _PELLET),
    },
}

# SLA prints a photopolymer resin, whatever thermoplastic the design names.
SLA_RESIN = Rate(90.0, "USD/kg", "Standard engineering resin; the catalogue polymer is treated as the target it imitates.")
SLA_RESIN_DENSITY_KG_M3 = 1150.0

FEEDSTOCK: dict[P, str] = {
    P.CNC_MACHINING: "billet",
    P.SHEET_LASER_CUTTING: "sheet",
    P.FDM_3D_PRINTING: "filament",
    P.SLS_3D_PRINTING: "powder",
    P.INJECTION_MOLDING: "pellet",
}

# --- Machine rates: machine, operator and overhead, USD per hour --------------------
MACHINE_RATE: dict[P, Rate] = {
    P.CNC_MACHINING: Rate(75.0, "USD/h", "3-axis vertical mill with operator."),
    P.FDM_3D_PRINTING: Rate(5.0, "USD/h", "Desktop-class printer, mostly unattended."),
    P.SLA_3D_PRINTING: Rate(8.0, "USD/h", "Desktop-class resin printer, including post-cure."),
    P.SLS_3D_PRINTING: Rate(30.0, "USD/h", "Industrial powder-bed machine."),
    P.INJECTION_MOLDING: Rate(60.0, "USD/h", "50-150 tonne press with operator."),
    P.SHEET_LASER_CUTTING: Rate(90.0, "USD/h", "Fibre laser with operator."),
}

# --- Setup: time to prepare one batch (or one build), minutes ------------------------
SETUP_MINUTES: dict[P, Rate] = {
    P.CNC_MACHINING: Rate(60.0, "min/batch", "Fixturing, tool loading and first-part check."),
    P.FDM_3D_PRINTING: Rate(15.0, "min/build", "Slicing, bed preparation and part removal."),
    P.SLA_3D_PRINTING: Rate(25.0, "min/build", "Preparation, washing and post-cure handling."),
    P.SLS_3D_PRINTING: Rate(45.0, "min/build", "Build packing, cool-down handling and depowdering."),
    P.INJECTION_MOLDING: Rate(120.0, "min/batch", "Mould installation, purge and process tuning."),
    P.SHEET_LASER_CUTTING: Rate(20.0, "min/batch", "Sheet loading and program setup."),
}

# How far the true price may sit from the estimate, as a fraction either way.
# Wider where a single large assumption (tooling) dominates.
UNCERTAINTY: dict[P, float] = {
    P.CNC_MACHINING: 0.35,
    P.FDM_3D_PRINTING: 0.30,
    P.SLA_3D_PRINTING: 0.30,
    P.SLS_3D_PRINTING: 0.35,
    P.INJECTION_MOLDING: 0.40,
    P.SHEET_LASER_CUTTING: 0.30,
}

# --- Tolerance: multiplier on process time -------------------------------------------
# Holding tighter dimensions means slower passes, more measuring and more
# scrap. Applied to the process-time line only; material is unaffected.
TOLERANCE_FACTOR: dict[ToleranceClass, Rate] = {
    ToleranceClass.STANDARD: Rate(1.0, "x process time", "General tolerances, around +/-0.1 mm."),
    ToleranceClass.TIGHT: Rate(1.3, "x process time", "Around +/-0.05 mm: finishing passes and in-process checks."),
    ToleranceClass.PRECISION: Rate(1.8, "x process time", "Around +/-0.01 mm: slow finishing and full inspection."),
}

# --- Surface finish: cost per cm^2 of part surface ------------------------------------
FINISH_RATE: dict[SurfaceFinish, Rate] = {
    SurfaceFinish.AS_MADE: Rate(0.0, "USD/cm2", "Left as it comes off the machine."),
    SurfaceFinish.SMOOTH: Rate(0.02, "USD/cm2", "Bead blasting, tumbling or sanding."),
    SurfaceFinish.COATED: Rate(0.06, "USD/cm2", "Anodising, powder coat or paint, including preparation."),
}
