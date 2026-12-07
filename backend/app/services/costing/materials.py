"""Material reference catalog.

These are nominal handbook property values for common engineering materials --
reference inputs, not analysis outputs. They are needed now because the
analysis-configuration UI must offer a real material list, and they will feed
the cost module (Goal 4).

Values are typical/nominal for the listed alloy or polymer and vary with temper,
heat treatment, print orientation and supplier. They are adequate for
preliminary screening and must not be used for certification. Cost figures are
deliberately absent: they are market-dependent and will be sourced explicitly
in Goal 4 rather than guessed here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Material:
    id: str
    name: str
    category: str
    # Nominal density, kg/m^3
    density_kg_m3: float
    # Nominal yield (polymers: tensile) strength, MPa
    yield_strength_mpa: float
    # Young's modulus, GPa
    elastic_modulus_gpa: float
    note: str


MATERIALS: tuple[Material, ...] = (
    Material(
        id="al_6061_t6",
        name="Aluminum 6061-T6",
        category="Metal",
        density_kg_m3=2700,
        yield_strength_mpa=276,
        elastic_modulus_gpa=68.9,
        note="General-purpose structural aluminum. Machines well; common CNC default.",
    ),
    Material(
        id="steel_1018",
        name="Mild Steel 1018",
        category="Metal",
        density_kg_m3=7870,
        yield_strength_mpa=370,
        elastic_modulus_gpa=205,
        note="Low-carbon steel. Inexpensive and weldable; requires corrosion protection.",
    ),
    Material(
        id="stainless_304",
        name="Stainless Steel 304",
        category="Metal",
        density_kg_m3=8000,
        yield_strength_mpa=215,
        elastic_modulus_gpa=193,
        note="Austenitic stainless. Corrosion resistant; work-hardens during machining.",
    ),
    Material(
        id="ti_6al_4v",
        name="Titanium Ti-6Al-4V",
        category="Metal",
        density_kg_m3=4430,
        yield_strength_mpa=880,
        elastic_modulus_gpa=113.8,
        note="High strength-to-weight. Expensive and slow to machine.",
    ),
    Material(
        id="abs",
        name="ABS",
        category="Polymer",
        density_kg_m3=1040,
        yield_strength_mpa=40,
        elastic_modulus_gpa=2.3,
        note="Tough thermoplastic for FDM and injection molding. Tensile strength shown.",
    ),
    Material(
        id="pla",
        name="PLA",
        category="Polymer",
        density_kg_m3=1240,
        yield_strength_mpa=50,
        elastic_modulus_gpa=3.5,
        note="Stiff, easy-to-print thermoplastic. Poor heat resistance. Tensile strength shown.",
    ),
    Material(
        id="nylon_pa12",
        name="Nylon PA12",
        category="Polymer",
        density_kg_m3=1010,
        yield_strength_mpa=48,
        elastic_modulus_gpa=1.6,
        note="Common SLS powder. Tough and chemically resistant. Tensile strength shown.",
    ),
)

_BY_ID = {m.id: m for m in MATERIALS}

# Sentinel allowing the user to proceed with a material not in the catalog.
CUSTOM_MATERIAL_ID = "custom"


def get_material(material_id: str) -> Material | None:
    return _BY_ID.get(material_id)


def is_valid_material_id(material_id: str) -> bool:
    return material_id == CUSTOM_MATERIAL_ID or material_id in _BY_ID
