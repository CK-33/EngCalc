"""Testes determinísticos do modelo de projeto `engcalc.project.v1` (M14)."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import pytest

from engcalc.project_model import (
    SCHEMA_VERSION,
    Bus,
    Cable,
    CalcSnapshot,
    Circuit,
    MotorLoad,
    Project,
    ProjectValidationError,
    ProtectionDevice,
    aggregate_bus_loads,
    build_demo_industrial_project,
    compute_input_hash,
    is_snapshot_stale,
    load_project,
    save_project,
    validate_project,
)


def test_demo_project_is_valid() -> None:
    proj = build_demo_industrial_project()
    assert proj.schema_version == SCHEMA_VERSION
    assert validate_project(proj) == []


def test_json_roundtrip_preserves_project_and_snapshots(tmp_path: Path) -> None:
    proj = build_demo_industrial_project()
    ct0 = proj.circuits[3]
    h0 = compute_input_hash(ct0, proj)
    snap = CalcSnapshot(
        module_id="1.1",
        input_hash=h0,
        status="atende",
        timestamp_iso="2026-12-30T00:00:00-03:00",
        summary={"section_mm2": 95.0},
    )
    circuits = list(proj.circuits)
    circuits[3] = replace(ct0, last_snapshot=snap)
    proj_with_snap = replace(proj, circuits=tuple(circuits))

    target = tmp_path / "demo.engcalc.json"
    save_project(proj_with_snap, target)
    loaded = load_project(target)
    assert loaded.to_dict() == proj_with_snap.to_dict()
    assert not is_snapshot_stale(loaded.circuits[3], loaded)


def test_schema_version_mismatch_rejected() -> None:
    proj = build_demo_industrial_project()
    data = proj.to_dict()
    data["schema_version"] = "engcalc.project.v99"
    with pytest.raises(ProjectValidationError):
        Project.from_dict(data)


def test_duplicate_ids_detected() -> None:
    b = Bus(id="B1", name="B1", voltage_kv=0.38)
    proj = Project(project_id="P1", name="Dup", buses=(b, b))
    errs = validate_project(proj)
    assert any("ID duplicado" in e for e in errs)


def test_dangling_references_detected() -> None:
    b = Bus(id="B1", name="B1", voltage_kv=0.38)
    ct = Circuit(
        id="C1",
        name="C1",
        from_bus_id="B1",
        to_bus_id="B_MISSING",
        cable_id="CB_MISSING",
        protection_id="PR_MISSING",
        motor_id="MOT_MISSING",
        kind="motor",
    )
    proj = Project(project_id="P1", name="Dangling", buses=(b,), circuits=(ct,))
    errs = validate_project(proj)
    assert any("to_bus_id inexistente" in e for e in errs)
    assert any("cable_id inexistente" in e for e in errs)
    assert any("protection_id inexistente" in e for e in errs)
    assert any("motor_id inexistente" in e for e in errs)


def test_cycle_detection_blocks_aggregation() -> None:
    b1 = Bus(id="B1", name="B1", voltage_kv=0.38)
    b2 = Bus(id="B2", name="B2", voltage_kv=0.38)
    c12 = Circuit(
        id="C12", name="1->2", from_bus_id="B1", to_bus_id="B2", kind="feeder"
    )
    c21 = Circuit(
        id="C21", name="2->1", from_bus_id="B2", to_bus_id="B1", kind="feeder"
    )
    proj = Project(project_id="P1", name="Cycle", buses=(b1, b2), circuits=(c12, c21))
    errs = validate_project(proj)
    assert any("Ciclo detectado" in e for e in errs)
    with pytest.raises(ProjectValidationError):
        aggregate_bus_loads(proj)


def test_self_loop_rejected() -> None:
    b1 = Bus(id="B1", name="B1", voltage_kv=0.38)
    c = Circuit(id="C1", name="Self", from_bus_id="B1", to_bus_id="B1", kind="feeder")
    proj = Project(project_id="P1", name="Self", buses=(b1,), circuits=(c,))
    assert any("auto-laço" in e for e in validate_project(proj))


def test_motor_circuit_requires_motor_id() -> None:
    b1 = Bus(id="B1", name="B1", voltage_kv=0.38)
    c = Circuit(id="C1", name="Mot", from_bus_id="B1", kind="motor")
    proj = Project(project_id="P1", name="NoMot", buses=(b1,), circuits=(c,))
    assert any("exige motor_id" in e for e in validate_project(proj))


def test_input_hash_is_deterministic_and_invalidates_on_cable_change() -> None:
    proj = build_demo_industrial_project()
    ct = proj.circuits[3]  # Motor 75 kW
    h1 = compute_input_hash(ct, proj)
    h2 = compute_input_hash(ct, proj)
    assert h1 == h2
    assert len(h1) == 64

    # Anexa snapshot válido
    snap = CalcSnapshot("1.1", h1, "atende", "2026-12-30T00:00:00-03:00")
    circuits = list(proj.circuits)
    circuits[3] = replace(ct, last_snapshot=snap)
    proj_fresh = replace(proj, circuits=tuple(circuits))
    assert not is_snapshot_stale(proj_fresh.circuits[3], proj_fresh)

    # Altera temperatura ambiente do cabo -> hash deve mudar e snapshot ficar obsoleto
    cables = list(proj_fresh.cables)
    cables[2] = replace(cables[2], ambient_temp_c=40.0)
    proj_changed = replace(proj_fresh, cables=tuple(cables))
    assert compute_input_hash(proj_changed.circuits[3], proj_changed) != h1
    assert is_snapshot_stale(proj_changed.circuits[3], proj_changed)


def test_input_hash_invalidates_on_motor_or_bus_change() -> None:
    proj = build_demo_industrial_project()
    ct = proj.circuits[3]
    h_base = compute_input_hash(ct, proj)

    motors = list(proj.motors)
    motors[0] = replace(motors[0], efficiency=0.95)
    assert compute_input_hash(ct, replace(proj, motors=tuple(motors))) != h_base

    buses = list(proj.buses)
    buses[2] = replace(buses[2], voltage_kv=0.44)
    assert compute_input_hash(ct, replace(proj, buses=tuple(buses))) != h_base


def test_input_hash_missing_snapshot_is_stale() -> None:
    proj = build_demo_industrial_project()
    assert is_snapshot_stale(proj.circuits[0], proj)


def test_aggregate_bus_loads_exact_complex_pq() -> None:
    proj = build_demo_industrial_project()
    agg = aggregate_bus_loads(proj)

    # Cálculo analítico independente bottom-up
    p_m75 = 75.0 / 0.93
    q_m75 = p_m75 * math.sqrt(1 - 0.86**2) / 0.86

    p_m15 = (15.0 / 0.90) * 0.80
    q_m15 = p_m15 * math.sqrt(1 - 0.85**2) / 0.85

    p_ccm = (p_m75 + p_m15) * 0.85
    q_ccm = (q_m75 + q_m15) * 0.85
    s_ccm = math.hypot(p_ccm, q_ccm)
    i_ccm = s_ccm / (math.sqrt(3) * 0.38)

    p_ilum = 18.0
    q_ilum = p_ilum * math.sqrt(1 - 0.95**2) / 0.95

    p_qgbt = (p_ilum + p_ccm) * 0.90
    q_qgbt = (q_ilum + q_ccm) * 0.90
    s_qgbt = math.hypot(p_qgbt, q_qgbt)
    i_qgbt = s_qgbt / (math.sqrt(3) * 0.38)
    i_mt = s_qgbt / (math.sqrt(3) * 13.8)

    ccm = agg["BUS-CCM-01"]
    qgbt = agg["BUS-QGBT-380"]
    mt = agg["BUS-MT-13K8"]

    assert math.isclose(ccm.p_total_kw, p_ccm, rel_tol=1e-12)
    assert math.isclose(ccm.q_total_kvar, q_ccm, rel_tol=1e-12)
    assert math.isclose(ccm.s_total_kva, s_ccm, rel_tol=1e-12)
    assert math.isclose(ccm.i_total_a, i_ccm, rel_tol=1e-12)

    assert math.isclose(qgbt.p_total_kw, p_qgbt, rel_tol=1e-12)
    assert math.isclose(qgbt.q_total_kvar, q_qgbt, rel_tol=1e-12)
    assert math.isclose(qgbt.s_total_kva, s_qgbt, rel_tol=1e-12)
    assert math.isclose(qgbt.i_total_a, i_qgbt, rel_tol=1e-12)

    assert math.isclose(mt.p_total_kw, p_qgbt, rel_tol=1e-12)
    assert math.isclose(mt.q_total_kvar, q_qgbt, rel_tol=1e-12)
    assert math.isclose(mt.i_total_a, i_mt, rel_tol=1e-12)


def test_aggregate_empty_bus() -> None:
    b = Bus(id="B-EMPTY", name="Vazio", voltage_kv=0.38)
    proj = Project(project_id="P-EMPTY", name="Vazio", buses=(b,))
    s = aggregate_bus_loads(proj)["B-EMPTY"]
    assert s.p_total_kw == 0.0
    assert s.q_total_kvar == 0.0
    assert s.s_total_kva == 0.0
    assert s.power_factor == 1.0
    assert s.i_total_a == 0.0


def test_aggregate_capacitive_load_reduces_q() -> None:
    b = Bus(id="B1", name="B1", voltage_kv=0.38)
    c_ind = Circuit(
        id="C1",
        name="Ind",
        from_bus_id="B1",
        active_power_kw=100.0,
        power_factor=0.80,
        inductive=True,
    )
    c_cap = Circuit(
        id="C2",
        name="Cap",
        from_bus_id="B1",
        active_power_kw=100.0,
        power_factor=0.80,
        inductive=False,
    )
    proj = Project(project_id="P-CAP", name="Cap", buses=(b,), circuits=(c_ind, c_cap))
    s = aggregate_bus_loads(proj)["B1"]
    assert math.isclose(s.p_total_kw, 200.0, rel_tol=1e-12)
    assert math.isclose(s.q_total_kvar, 0.0, abs_tol=1e-12)
    assert math.isclose(s.power_factor, 1.0, rel_tol=1e-12)


def test_single_phase_bus_current_uses_line_voltage_without_sqrt3() -> None:
    b = Bus(id="B1F", name="1F", voltage_kv=0.22, system="1F")
    c = Circuit(
        id="C1",
        name="Carga 1F",
        from_bus_id="B1F",
        active_power_kw=2.2,
        power_factor=1.0,
    )
    proj = Project(project_id="P-1F", name="1F", buses=(b,), circuits=(c,))
    s = aggregate_bus_loads(proj)["B1F"]
    assert math.isclose(s.i_total_a, 10.0, rel_tol=1e-12)


def test_invalid_diversity_and_power_factor_rejected() -> None:
    b = Bus(id="B1", name="B1", voltage_kv=0.38, diversity_factor=1.2)
    c = Cable(id="CB1", name="CB1", section_mm2=-2.5)
    p = ProtectionDevice(id="PR1", name="PR1", icu_ka=0.0)
    m = MotorLoad(id="M1", name="M1", mechanical_power_kw=10.0, efficiency=0.0)
    proj = Project(
        project_id="P-BAD",
        name="Bad",
        buses=(b,),
        cables=(c,),
        protections=(p,),
        motors=(m,),
    )
    errs = validate_project(proj)
    assert any("diversity_factor" in e for e in errs)
    assert any("section_mm2" in e for e in errs)
    assert any("icu_ka" in e for e in errs)
    assert any("efficiency" in e for e in errs)
