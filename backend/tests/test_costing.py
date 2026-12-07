"""Cost models, checked against arithmetic worked by hand.

The reference part is 100 x 60 x 20 mm, 100,000 mm^3, 18,400 mm^2, one hole,
complexity index 25, 6 mm median wall. Every expected figure below is derived
in the comment beside it from the rate book, not copied from the model.
"""

from __future__ import annotations

import pytest

from app.models.domain import AnalysisConfig
from app.models.enums import AnalysisModule, ManufacturingProcess as P
from app.services.costing.common import EstimateUnavailable
from app.services.costing.estimator import estimate
from tests.test_dfm_rules import geometry


def config(process, material="al_6061_t6", quantity=10) -> AnalysisConfig:
    return AnalysisConfig(material_id=material, process=process, quantity=quantity,
                          modules=[AnalysisModule.COST])


def lines(est) -> dict[str, float]:
    return {l.key: l.amount for l in [*est.per_unit, *est.per_batch]}


def sheet(**extra) -> dict:
    """A 100 x 60 x 3 mm plate with one 20 mm hole."""
    g = geometry(
        oriented_box={"sizes_mm": [100.0, 60.0, 3.0], "volume_mm3": 18_000.0},
        bounding_box={"size": {"x": 100.0, "y": 60.0, "z": 3.0}},
        mass={"volume_mm3": 17_057.5, "surface_area_mm2": 12_520.0},
        wall_thickness={"min_mm": 3.0, "p05_mm": 3.0, "median_mm": 3.0, "max_mm": 100.0},
    )
    g["features"]["largest_flat_face"] = {"area_mm2": 5685.84, "outline_mm": 382.83, "loops": 2}
    g.update(extra)
    return g


# --- CNC ---------------------------------------------------------------------------
def test_cnc_matches_hand_calculation():
    est = estimate(geometry(), config(P.CNC_MACHINING))
    got = lines(est)

    # Stock 106 x 66 x 26 = 181,896 mm3 -> 0.4911 kg of aluminium x $8.
    assert got["material"] == pytest.approx(3.93, abs=0.01)
    # Roughing 81.896 cm3 / 30 = 2.730 min; finishing 184 cm2 / 40 = 4.600 min;
    # one hole 0.3 min. (7.630) x 1.125 complexity + 2 handling = 10.584 min x $75/h.
    assert est.cycle_minutes == pytest.approx(10.58, abs=0.01)
    assert got["machining"] == pytest.approx(13.23, abs=0.01)
    # 60 min at $75/h, once.
    assert got["setup"] == pytest.approx(75.00)
    # 3.93 + 13.23 + 75/10
    assert est.unit_cost == pytest.approx(24.66, abs=0.02)
    assert est.batch_cost == pytest.approx(246.6, abs=0.2)


def test_harder_material_costs_more_to_machine():
    aluminium = estimate(geometry(), config(P.CNC_MACHINING, "al_6061_t6"))
    titanium = estimate(geometry(), config(P.CNC_MACHINING, "ti_6al_4v"))
    assert lines(titanium)["machining"] > 3 * lines(aluminium)["machining"]
    assert lines(titanium)["material"] > 10 * lines(aluminium)["material"]


def test_deep_holes_take_longer():
    shallow = estimate(geometry(), config(P.CNC_MACHINING))
    deep = geometry()
    deep["features"]["holes"] = [{"diameter_mm": 2.0, "depth_mm": 20.0, "through": True, "depth_to_diameter": 10.0}]
    assert estimate(deep, config(P.CNC_MACHINING)).cycle_minutes > shallow.cycle_minutes


# --- Injection moulding ----------------------------------------------------------------
def test_moulding_matches_hand_calculation():
    est = estimate(geometry(), config(P.INJECTION_MOLDING, "abs", quantity=1000))
    got = lines(est)

    # 100,000 mm3 x 1.05 runner x 1040 kg/m3 = 0.1092 kg x $3.
    assert got["material"] == pytest.approx(0.33, abs=0.01)
    # Cooling 2 x 6^2 = 72 s + 8 s = 80 s at $60/h.
    assert got["machine"] == pytest.approx(1.33, abs=0.01)
    # $3000 + 60 cm2 x $40 + complexity 25 x $60.
    assert got["tooling"] == pytest.approx(6900.0)
    assert got["setup"] == pytest.approx(120.0)
    # 0.33 + 1.33 + 7020 / 1000
    assert est.unit_cost == pytest.approx(8.68, abs=0.02)
    assert est.amortised_per_unit == pytest.approx(7.02)


def test_thicker_walls_slow_the_moulding_cycle():
    thin = estimate(geometry(wall_thickness={"median_mm": 2.0}), config(P.INJECTION_MOLDING, "abs", 1000))
    thick = estimate(geometry(wall_thickness={"median_mm": 4.0}), config(P.INJECTION_MOLDING, "abs", 1000))
    # Cooling goes with the square of the wall: 8 s vs 32 s, plus 8 s to open.
    assert thick.cycle_minutes == pytest.approx(40 / 60, abs=0.01)
    assert thin.cycle_minutes == pytest.approx(16 / 60, abs=0.01)


# --- Printing --------------------------------------------------------------------------
def test_fdm_matches_hand_calculation():
    est = estimate(geometry(), config(P.FDM_3D_PRINTING, "abs", quantity=10))
    got = lines(est)

    # Shell 18,400 x 1.2 = 22,080 mm3; infill 20% of 77,920 = 15,584; x1.1 = 41,430 mm3
    # = 43.1 g of ABS at $25/kg.
    assert got["material"] == pytest.approx(1.08, abs=0.01)
    # 41.43 cm3 / 12 cm3/h = 3.453 h, plus 100 layers x 3 s = 0.083 h, at $5/h.
    assert got["machine"] == pytest.approx(17.68, abs=0.01)
    # Ten parts fit one 300 x 250 bed, so one build handled: 15 min at $40/h.
    assert got["build"] == pytest.approx(10.0)
    assert est.unit_cost == pytest.approx(19.76, abs=0.02)


def test_an_eleventh_part_needs_a_second_build():
    ten = estimate(geometry(), config(P.FDM_3D_PRINTING, "abs", quantity=10))
    eleven = estimate(geometry(), config(P.FDM_3D_PRINTING, "abs", quantity=11))
    assert lines(ten)["build"] == pytest.approx(10.0)
    assert lines(eleven)["build"] == pytest.approx(20.0)


def test_sla_time_follows_height_not_volume():
    squat = estimate(geometry(), config(P.SLA_3D_PRINTING, "abs"))
    hollowed = estimate(geometry(mass={"volume_mm3": 20_000.0}), config(P.SLA_3D_PRINTING, "abs"))
    assert lines(squat)["machine"] == pytest.approx(lines(hollowed)["machine"])
    assert lines(squat)["material"] > lines(hollowed)["material"]


# --- Laser ---------------------------------------------------------------------------
def test_laser_matches_hand_calculation():
    est = estimate(sheet(), config(P.SHEET_LASER_CUTTING, "steel_1018", quantity=50))
    got = lines(est)

    # 3 mm steel cuts at 6000 / 3 = 2000 mm/min: 382.83 mm = 0.191 min.
    # Two pierces x (0.5 + 0.3 x 3) s = 2.8 s. Plus 0.5 min handling = 0.738 min at $90/h.
    assert est.cycle_minutes == pytest.approx(0.74, abs=0.01)
    assert got["machine"] == pytest.approx(1.11, abs=0.01)
    # Blank 100 x 60 x 3 x 1.15 = 20,700 mm3 = 0.163 kg x $2.50.
    assert got["material"] == pytest.approx(0.41, abs=0.01)
    assert got["setup"] == pytest.approx(30.0)
    assert est.unit_cost == pytest.approx(2.12, abs=0.02)


def test_laser_refuses_a_block():
    with pytest.raises(EstimateUnavailable, match="not a flat sheet"):
        estimate(geometry(), config(P.SHEET_LASER_CUTTING, "steel_1018"))


# --- What every estimate must be ----------------------------------------------------------
ALL = [
    (P.CNC_MACHINING, "al_6061_t6", geometry),
    (P.FDM_3D_PRINTING, "abs", geometry),
    (P.SLA_3D_PRINTING, "abs", geometry),
    (P.SLS_3D_PRINTING, "nylon_pa12", geometry),
    (P.INJECTION_MOLDING, "abs", geometry),
    (P.SHEET_LASER_CUTTING, "steel_1018", sheet),
]


@pytest.mark.parametrize("process, material, part", ALL)
def test_the_lines_add_up_to_the_unit_cost(process, material, part):
    """The breakdown is the estimate: nothing may be hidden outside it."""
    est = estimate(part(), config(process, material, quantity=25))
    per_unit = sum(l.amount for l in est.per_unit)
    assert est.unit_cost == pytest.approx(per_unit + est.amortised_per_unit, abs=0.02)
    assert est.amortised_per_unit == pytest.approx(sum(l.amount for l in est.per_batch) / 25, abs=0.01)
    assert est.batch_cost == pytest.approx(est.unit_cost * 25, abs=0.5)


@pytest.mark.parametrize("process, material, part", ALL)
def test_every_estimate_shows_its_working(process, material, part):
    est = estimate(part(), config(process, material))
    assert all(l.working for l in [*est.per_unit, *est.per_batch])
    assert est.rates and all(r.basis and r.unit for r in est.rates)
    assert est.assumptions
    assert est.unit_cost_low < est.unit_cost < est.unit_cost_high
    assert "not a quotation" in est.disclaimer
    assert est.currency == "USD" and est.rate_book_date


@pytest.mark.parametrize("process, material, part", ALL)
def test_unit_cost_never_rises_with_quantity(process, material, part):
    curve = estimate(part(), config(process, material)).quantity_curve
    costs = [p.unit_cost for p in curve]
    assert costs == sorted(costs, reverse=True)
    assert [p.quantity for p in curve] == sorted(p.quantity for p in curve)


def test_moulding_overtakes_printing_as_quantity_grows():
    """The crossover that decides which process to use."""
    def unit(process, quantity):
        return estimate(geometry(), config(process, "abs", quantity)).unit_cost

    assert unit(P.INJECTION_MOLDING, 10) > unit(P.FDM_3D_PRINTING, 10)
    assert unit(P.INJECTION_MOLDING, 10_000) < unit(P.FDM_3D_PRINTING, 10_000)


def test_requested_quantity_appears_on_the_curve():
    curve = estimate(geometry(), config(P.CNC_MACHINING, quantity=37)).quantity_curve
    assert 37 in [p.quantity for p in curve]


# --- Refusing rather than guessing -----------------------------------------------------------
@pytest.mark.parametrize(
    "part, cfg, reason",
    [
        (geometry(), config(P.CNC_MACHINING, "custom"), "custom material"),
        (geometry(), config(P.OTHER), "no cost model"),
        (geometry(), config(P.FDM_3D_PRINTING, "al_6061_t6"), "cannot be made"),
        (geometry(mass={"volume_mm3": None}), config(P.CNC_MACHINING), "volume could not be measured"),
        (geometry(), config(P.SLS_3D_PRINTING, "abs"), "No powder price"),
        (geometry(wall_thickness=None), config(P.INJECTION_MOLDING, "abs"), "wall thickness"),
    ],
)
def test_unsupportable_inputs_are_refused_with_a_reason(part, cfg, reason):
    with pytest.raises(EstimateUnavailable) as exc:
        estimate(part, cfg)
    assert reason.lower() in exc.value.message.lower()


# --- Through the API ---------------------------------------------------------------------------
def test_cost_task_returns_an_estimate(client, step_file):
    name, content, mime = step_file
    upload_id = client.post("/api/v1/uploads", files={"file": (name, content, mime)}).json()["id"]
    job = client.post("/api/v1/analyses", json={"upload_id": upload_id, "config": {
        "material_id": "al_6061_t6", "process": "cnc_machining", "quantity": 20, "modules": ["cost"]}}).json()

    task = job["tasks"][0]
    assert job["status"] == "completed" and task["status"] == "completed"
    assert task["result"]["unit_cost"] > 0
    assert task["result"]["quantity"] == 20


def test_unpriceable_request_fails_the_task_with_the_reason(client, step_file):
    name, content, mime = step_file
    upload_id = client.post("/api/v1/uploads", files={"file": (name, content, mime)}).json()["id"]
    job = client.post("/api/v1/analyses", json={"upload_id": upload_id, "config": {
        "material_id": "al_6061_t6", "process": "fdm_3d_printing", "quantity": 5, "modules": ["cost"]}}).json()

    task = job["tasks"][0]
    assert task["status"] == "failed"
    assert task["result"] is None
    assert "cannot be made" in task["message"]


# --- Tolerance, finish and margin ---------------------------------------------------------
# Baseline for the reference part, CNC aluminium at 10: material 3.93, machining 13.23
# (10.58 min), setup 75.00 -> 24.66 per part.
def options(**extra) -> AnalysisConfig:
    return AnalysisConfig(material_id="al_6061_t6", process=P.CNC_MACHINING, quantity=10,
                          modules=[AnalysisModule.COST], **extra)


def test_defaults_add_nothing():
    est = estimate(geometry(), options())
    assert est.unit_cost == pytest.approx(24.66, abs=0.02)
    assert est.margin_per_unit == 0
    assert "finish" not in lines(est)
    assert (est.tolerance, est.finish, est.margin_percent) == ("standard", "as_made", 0)


def test_tight_tolerance_scales_process_time_only():
    est = estimate(geometry(), options(tolerance="tight"))
    got = lines(est)
    # 13.23 x 1.3 = 17.20; material is not affected by how tightly it is cut.
    assert got["machining"] == pytest.approx(17.20, abs=0.01)
    assert got["material"] == pytest.approx(3.93, abs=0.01)
    assert est.cycle_minutes == pytest.approx(13.76, abs=0.01)
    assert est.unit_cost == pytest.approx(28.63, abs=0.02)
    assert "x 1.3 for tight tolerance" in next(l.working for l in est.per_unit if l.key == "machining")


def test_finish_is_priced_by_surface_area():
    est = estimate(geometry(), options(finish="coated"))
    # 18,400 mm2 = 184 cm2 x $0.06.
    assert lines(est)["finish"] == pytest.approx(11.04, abs=0.01)
    assert est.unit_cost == pytest.approx(35.70, abs=0.02)


def test_margin_is_added_on_top_of_cost_and_shown_separately():
    est = estimate(geometry(), options(margin_percent=20))
    # 24.66 x 1.20
    assert est.unit_cost == pytest.approx(29.59, abs=0.02)
    assert est.margin_per_unit == pytest.approx(4.93, abs=0.02)
    # The cost lines themselves are untouched: margin is not hidden inside them.
    assert lines(est)["machining"] == pytest.approx(13.23, abs=0.01)
    assert any("your figure" in a for a in est.assumptions)


def test_options_combine():
    est = estimate(geometry(), options(tolerance="tight", finish="coated", margin_percent=20))
    # (3.93 + 17.20 + 11.04 + 7.50) x 1.20
    assert est.unit_cost == pytest.approx(47.60, abs=0.03)
    per_unit = sum(l.amount for l in est.per_unit)
    assert est.unit_cost == pytest.approx(per_unit + est.amortised_per_unit + est.margin_per_unit, abs=0.02)


def test_margin_applies_across_the_quantity_curve():
    plain = estimate(geometry(), options()).quantity_curve
    marked = estimate(geometry(), options(margin_percent=50)).quantity_curve
    for a, b in zip(plain, marked):
        assert b.unit_cost == pytest.approx(a.unit_cost * 1.5, abs=0.02)


def test_options_work_for_other_processes():
    cfg = AnalysisConfig(material_id="abs", process=P.FDM_3D_PRINTING, quantity=10,
                         modules=[AnalysisModule.COST], tolerance="precision", finish="smooth")
    got = lines(estimate(geometry(), cfg))
    assert got["machine"] == pytest.approx(17.68 * 1.8, abs=0.02)
    assert got["finish"] == pytest.approx(184 * 0.02, abs=0.01)


def test_api_validates_the_options(client, step_file):
    name, content, mime = step_file
    upload_id = client.post("/api/v1/uploads", files={"file": (name, content, mime)}).json()["id"]

    def post(**extra):
        return client.post("/api/v1/analyses", json={"upload_id": upload_id, "config": {
            "material_id": "al_6061_t6", "process": "cnc_machining", "quantity": 5,
            "modules": ["cost"], **extra}})

    ok = post(tolerance="tight", finish="coated", margin_percent=15).json()
    result = ok["tasks"][0]["result"]
    assert (result["tolerance"], result["finish"], result["margin_percent"]) == ("tight", "coated", 15)
    assert ok["config"]["margin_percent"] == 15

    assert post(margin_percent=-5).status_code == 422
    assert post(margin_percent=500).status_code == 422
    assert post(tolerance="impossible").status_code == 422
