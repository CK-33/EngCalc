"""Testes determinísticos do módulo de segurança/partida no projeto (M16)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from engcalc.core import Status
from engcalc.project_model import (
    Bus,
    Circuit,
    Project,
    ProjectValidationError,
    build_demo_industrial_project,
)
from engcalc.project_protection import GridSafetyParams, evaluate_project_safety


def test_demo_project_runs_all_five_safety_checks() -> None:
    proj = build_demo_industrial_project()
    rep = evaluate_project_safety(proj)
    assert len(rep.circuit_reports) == 5
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-MT-QGBT"].module_ids == ("2.3",)
    assert "1.3" in by_id["CT-CCM-M75"].module_ids
    assert len(by_id["CT-CCM-M75"].starting_scenarios) == 3
    assert sum(rep.summary_counts.values()) == 5


def test_mt_above_300kva_rejects_switch_fuse() -> None:
    proj = build_demo_industrial_project()
    prots = list(proj.protections)
    prots[0] = replace(prots[0], kind="chave_fusivel")
    rep = evaluate_project_safety(
        replace(proj, protections=tuple(prots)),
        GridSafetyParams(substation_kva=500.0),
    )
    assert "CT-MT-QGBT" in rep.failing_circuit_ids


def test_mt_insufficient_icu_fails() -> None:
    proj = build_demo_industrial_project()
    prots = list(proj.protections)
    prots[0] = replace(prots[0], icu_ka=8.0)
    rep = evaluate_project_safety(
        replace(proj, protections=tuple(prots)),
        GridSafetyParams(mt_icc_3f_max_ka=12.5),
    )
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-MT-QGBT"].status == Status.FAIL.value


def test_bt_clearing_time_above_5s_is_not_verified() -> None:
    proj = build_demo_industrial_project()
    prots = list(proj.protections)
    prots[4] = replace(prots[4], rated_current_a=32.0, icu_ka=20.0, clearing_time_s=5.5)
    rep = evaluate_project_safety(
        replace(proj, protections=tuple(prots)),
        GridSafetyParams(bt_icc_bus_ka=10.0),
    )
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-QGBT-ILUM"].checks["adiabatic_status"] == Status.NOT_VERIFIED.value
    assert by_id["CT-QGBT-ILUM"].status == Status.NOT_VERIFIED.value


def test_bt_overload_ir_above_iz_fails() -> None:
    proj = build_demo_industrial_project()
    prots = list(proj.protections)
    # Ib = 28.79 A <= Ir = 32 A, mas Ir = 32 A > Iz_corr = 28 A
    prots[4] = replace(prots[4], rated_current_a=32.0)
    rep = evaluate_project_safety(
        replace(proj, protections=tuple(prots)),
        iz_corr_map={"CT-QGBT-ILUM": 28.0},
    )
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-QGBT-ILUM"].checks["ib_le_ir"] is True
    assert by_id["CT-QGBT-ILUM"].checks["ir_le_iz"] is False
    assert by_id["CT-QGBT-ILUM"].status == Status.FAIL.value


def test_bt_adiabatic_short_circuit_failure() -> None:
    proj = build_demo_industrial_project()
    # Cabo de iluminação 4 mm² sob curto de 16 kA por 0,15 s -> destrói o cabo
    rep = evaluate_project_safety(proj, GridSafetyParams(bt_icc_bus_ka=16.0))
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-QGBT-ILUM"].checks["adiabatic_ok"] is False
    assert by_id["CT-QGBT-ILUM"].status == Status.FAIL.value


def test_bt_motor_starting_scenarios_use_exact_phasor() -> None:
    proj = build_demo_industrial_project()
    rep = evaluate_project_safety(proj)
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    scens = by_id["CT-CCM-M75"].starting_scenarios
    names = [s.method for s in scens]
    assert "Direta (DOL)" in names
    assert "Estrela-Triângulo (Y-Δ)" in names
    for s in scens:
        assert s.delta_v_exact_pct <= s.delta_v_lin_pct + 1e-6


def test_mt_blind_pickup_above_min_2f_fails() -> None:
    proj = build_demo_industrial_project()
    rep = evaluate_project_safety(
        proj,
        GridSafetyParams(mt_i_pickup_a=9000.0, mt_icc_min_2f_ka=7.0),
    )
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    assert by_id["CT-MT-QGBT"].status == Status.FAIL.value


def test_circuit_without_protection_is_not_verified() -> None:
    b = Bus(id="B1", name="B1", voltage_kv=0.38, level="BT")
    ct = Circuit(id="C1", name="Sem prot", from_bus_id="B1", active_power_kw=5.0)
    proj = Project(project_id="P1", name="NoProt", buses=(b,), circuits=(ct,))
    rep = evaluate_project_safety(proj)
    assert rep.circuit_reports[0].status == Status.NOT_VERIFIED.value


def test_invalid_project_raises_validation_error() -> None:
    b1 = Bus(id="B1", name="B1", voltage_kv=0.38)
    b2 = Bus(id="B2", name="B2", voltage_kv=0.38)
    c12 = Circuit(id="C12", name="1->2", from_bus_id="B1", to_bus_id="B2")
    c21 = Circuit(id="C21", name="2->1", from_bus_id="B2", to_bus_id="B1")
    proj = Project(project_id="P-CYC", name="Cyc", buses=(b1, b2), circuits=(c12, c21))
    with pytest.raises(ProjectValidationError):
        evaluate_project_safety(proj)


def test_real_icc_bus_and_end_from_upstream_graph() -> None:
    proj = build_demo_industrial_project()
    rep = evaluate_project_safety(proj)
    by_id = {r.circuit_id: r for r in rep.circuit_reports}

    ilum = by_id["CT-QGBT-ILUM"].checks
    m15 = by_id["CT-CCM-M15"].checks
    assert ilum["icc_bus_source"] == "grafo_impedancias"
    assert abs(ilum["icc_bus_ka"] - 11.6901) < 0.05
    assert abs(m15["icc_bus_ka"] - 8.671) < 0.05
    assert abs(m15["icc_end_ka"] - 3.045) < 0.05
    assert m15["icu_ok"] is True


def test_mt_without_manufacturer_k_is_not_verified() -> None:
    proj = build_demo_industrial_project()
    rep = evaluate_project_safety(proj)
    by_id = {r.circuit_id: r for r in rep.circuit_reports}
    mt = by_id["CT-MT-QGBT"]
    assert mt.status == Status.NOT_VERIFIED.value
    assert mt.checks["Curto-circuito da fase MT (6.2.6)"] == Status.NOT_VERIFIED.value
