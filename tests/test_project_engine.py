"""Testes determinísticos do motor de recálculo em cascata (M15)."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import pytest

from engcalc.core import Status
from engcalc.mt_voltage_drop import mt_voltage_drop_calc
from engcalc.project_engine import recalculate_project
from engcalc.project_model import (
    Bus,
    Circuit,
    Project,
    ProjectValidationError,
    build_demo_industrial_project,
    load_project,
    save_project,
)
from engcalc.voltage_drop import compute_voltage_drop

BT_CSV = Path("data/cabo_bt_prysmian_b1_pvc.csv")
MT_CSV = Path("data/cabo_mt_nbr14039_tab28_cu.csv")


def _run(proj: Project, *, force: bool = False):
    return recalculate_project(
        proj,
        force=force,
        bt_csv_path=BT_CSV,
        mt_csv_path=MT_CSV,
        timestamp_iso="2026-12-30T02:00:00+00:00",
    )


def test_full_demo_project_recalculates_all_five_circuits() -> None:
    proj = build_demo_industrial_project()
    rep = _run(proj)

    assert len(rep.recalculated_ids) == 5
    assert len(rep.skipped_fresh_ids) == 0
    assert all(ct.last_snapshot is not None for ct in rep.project.circuits)

    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-MT-QGBT"].level == "MT"
    assert by_id["CT-QGBT-CCM"].level == "BT"
    assert by_id["CT-CCM-M75"].summary["selected_section_mm2"] >= 50.0


def test_second_run_skips_all_fresh_circuits() -> None:
    rep1 = _run(build_demo_industrial_project())
    rep2 = _run(rep1.project)

    assert len(rep2.recalculated_ids) == 0
    assert len(rep2.skipped_fresh_ids) == 5


def test_force_true_recalculates_even_fresh_circuits() -> None:
    rep1 = _run(build_demo_industrial_project())
    rep2 = _run(rep1.project, force=True)

    assert len(rep2.recalculated_ids) == 5
    assert len(rep2.skipped_fresh_ids) == 0


def test_motor_change_propagates_invalidation_upstream_only() -> None:
    rep1 = _run(build_demo_industrial_project())
    proj = rep1.project

    # Aumenta potência do Motor 75 kW -> 90 kW
    motors = list(proj.motors)
    motors[0] = replace(motors[0], mechanical_power_kw=90.0)
    proj_mod = replace(proj, motors=tuple(motors))

    rep2 = _run(proj_mod)
    recalc = set(rep2.recalculated_ids)
    skipped = set(rep2.skipped_fresh_ids)

    # Motor 75 kW + alimentadores a montante (CCM e MT) devem recalcular
    assert {"CT-CCM-M75", "CT-QGBT-CCM", "CT-MT-QGBT"} == recalc
    # Irmãos não afetados permanecem em cache fresco
    assert {"CT-CCM-M15", "CT-QGBT-ILUM"} == skipped


def test_cable_temp_change_invalidates_only_target_circuit() -> None:
    rep1 = _run(build_demo_industrial_project())
    proj = rep1.project

    cables = list(proj.cables)
    # Altera apenas temperatura do cabo de iluminação (índice 4)
    cables[4] = replace(cables[4], ambient_temp_c=45.0)
    proj_mod = replace(proj, cables=tuple(cables))

    rep2 = _run(proj_mod)
    assert rep2.recalculated_ids == ("CT-QGBT-ILUM",)
    assert len(rep2.skipped_fresh_ids) == 4


def test_bt_voltage_drop_matches_direct_module() -> None:
    rep = _run(build_demo_industrial_project())
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    r_m15 = by_id["CT-CCM-M15"]
    cable = rep.project._cable_map()["CB-MOT-15"]
    motor = rep.project._motor_map()["MOT-15KW"]

    dv_v, dv_pct, _ = compute_voltage_drop(
        line_voltage_v=380.0,
        current_a=r_m15.design_current_a,
        length_m=cable.length_m,
        r_ohm_km=cable.r_ohm_km,
        x_ohm_km=cable.x_ohm_km,
        power_factor=motor.power_factor,
        three_phase=True,
    )
    assert math.isclose(r_m15.summary["dv_v"], dv_v, abs_tol=1e-3)
    assert math.isclose(r_m15.summary["dv_pct"], dv_pct, abs_tol=1e-3)


def test_mt_voltage_drop_matches_direct_module() -> None:
    rep = _run(build_demo_industrial_project())
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    r_mt = by_id["CT-MT-QGBT"]
    cable = rep.project._cable_map()["CB-MT-01"]
    qgbt = rep.bus_loads["BUS-QGBT-380"]

    dv_v, dv_pct, _ = mt_voltage_drop_calc(
        design_current_a=r_mt.design_current_a,
        line_voltage_kv=13.8,
        length_m=cable.length_m,
        r_ohm_km=cable.r_ohm_km,
        x_ohm_km=cable.x_ohm_km,
        cos_phi=qgbt.power_factor,
    )
    assert math.isclose(r_mt.summary["dv_v"], dv_v, abs_tol=1e-3)
    assert math.isclose(r_mt.summary["dv_pct"], dv_pct, abs_tol=1e-3)


def test_mt_pvc_in_13k8_flags_fail() -> None:
    proj = build_demo_industrial_project()
    cables = list(proj.cables)
    cables[0] = replace(cables[0], insulation="PVC")
    rep = _run(replace(proj, cables=tuple(cables)))
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-MT-QGBT"].status == Status.FAIL.value


def test_circuit_without_cable_is_not_verified() -> None:
    b = Bus(id="B1", name="B1", voltage_kv=0.38, level="BT")
    ct = Circuit(
        id="C-NOCABLE",
        name="Sem cabo",
        from_bus_id="B1",
        active_power_kw=10.0,
        power_factor=0.90,
    )
    proj = Project(project_id="P1", name="NoCable", buses=(b,), circuits=(ct,))
    rep = _run(proj)
    assert rep.circuit_reports[0].status == Status.NOT_VERIFIED.value


def test_invalid_project_raises_validation_error() -> None:
    b1 = Bus(id="B1", name="B1", voltage_kv=0.38)
    b2 = Bus(id="B2", name="B2", voltage_kv=0.38)
    c12 = Circuit(id="C12", name="1->2", from_bus_id="B1", to_bus_id="B2")
    c21 = Circuit(id="C21", name="2->1", from_bus_id="B2", to_bus_id="B1")
    proj = Project(project_id="P-CYC", name="Cyc", buses=(b1, b2), circuits=(c12, c21))
    with pytest.raises(ProjectValidationError):
        _run(proj)


def test_save_and_reload_keeps_zero_stale_circuits(tmp_path: Path) -> None:
    rep1 = _run(build_demo_industrial_project())
    target = tmp_path / "m15_demo.engcalc.json"
    save_project(rep1.project, target)
    reloaded = load_project(target)

    rep2 = _run(reloaded)
    assert len(rep2.recalculated_ids) == 0
    assert len(rep2.skipped_fresh_ids) == 5


def test_bt_voltage_drop_violation_marks_fail() -> None:
    proj = build_demo_industrial_project()
    cables = list(proj.cables)
    # Aumenta comprimento do circuito de iluminação para forçar ΔV > 4%
    cables[4] = replace(cables[4], length_m=200.0)
    rep = _run(replace(proj, cables=tuple(cables)))
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-QGBT-ILUM"].status == Status.FAIL.value
    assert by_id["CT-QGBT-ILUM"].summary["voltage_drop_ok"] is False


def test_bt_ampacity_uses_installed_cable_section() -> None:
    proj = build_demo_industrial_project()
    rep = _run(proj)
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    ilum = by_id["CT-QGBT-ILUM"]
    # Selecionado 6 mm², mas instalado 4 mm² (Iz=28 A < Ib=28,79 A)
    assert ilum.summary["selected_section_mm2"] == 6.0
    assert ilum.summary["cable_section_mm2"] == 4.0
    assert ilum.summary["ampacity_ok"] is False
    assert ilum.status == Status.FAIL.value


def test_cumulative_voltage_drop_series_m15() -> None:
    rep = _run(build_demo_industrial_project())
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    m15 = by_id["CT-CCM-M15"].summary
    assert math.isclose(m15["dv_pct"], 0.5237, abs_tol=1e-2)
    assert math.isclose(m15["dv_cumulative_bt_pct"], 1.1036, abs_tol=1e-2)
    assert math.isclose(m15["dv_cumulative_pct"], 1.1077, abs_tol=1e-2)
    assert m15["dv_cumulative_ok"] is True


def test_mt_unsupported_method_is_not_verified() -> None:
    proj = build_demo_industrial_project()
    cables = list(proj.cables)
    cables[0] = replace(cables[0], method="H")
    rep = _run(replace(proj, cables=tuple(cables)))
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-MT-QGBT"].status == Status.NOT_VERIFIED.value
