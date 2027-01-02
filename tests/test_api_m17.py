"""Testes determinísticos dos handlers da API FastAPI do EngCalc (M17)."""

from __future__ import annotations

from pathlib import Path

from api.main import (
    handle_demo,
    handle_health,
    handle_recalculate,
    handle_safety,
    handle_validate,
)

BT_CSV = Path("data/cabo_bt_prysmian_b1_pvc.csv")
MT_CSV = Path("data/cabo_mt_nbr14039_tab28_cu.csv")


def test_health_endpoint_payload() -> None:
    res = handle_health()
    assert res["status"] == "ok"
    assert res["schema_version"] == "engcalc.project.v1"
    assert res["module"] == "M17"


def test_demo_returns_project_and_bus_loads() -> None:
    res = handle_demo()
    assert res["project"]["project_id"] == "PRJ-DEMO-IND-01"
    assert "BUS-MT-13K8" in res["bus_loads"]
    assert "BUS-QGBT-380" in res["bus_loads"]
    assert "BUS-CCM-01" in res["bus_loads"]


def test_validate_accepts_demo_and_rejects_bad_schema() -> None:
    demo = handle_demo()["project"]
    assert handle_validate(demo)["valid"] is True

    bad = dict(demo)
    bad["schema_version"] = "engcalc.project.v99"
    res = handle_validate(bad)
    assert res["valid"] is False
    assert len(res["errors"]) >= 1


def test_recalculate_runs_incremental_cascade() -> None:
    demo = handle_demo()["project"]
    run1 = handle_recalculate(demo, bt_csv_path=BT_CSV, mt_csv_path=MT_CSV)
    assert len(run1["recalculated_ids"]) == 5
    assert len(run1["skipped_fresh_ids"]) == 0

    run2 = handle_recalculate(run1["project"], bt_csv_path=BT_CSV, mt_csv_path=MT_CSV)
    assert len(run2["recalculated_ids"]) == 0
    assert len(run2["skipped_fresh_ids"]) == 5


def test_safety_returns_counts_and_motor_scenarios() -> None:
    demo = handle_demo()["project"]
    res = handle_safety(demo)
    assert sum(res["summary_counts"].values()) == 5
    # Sem k de fabricante MT informado, CT-MT-QGBT permanece nao_verificado
    assert "CT-MT-QGBT" in res["not_verified_circuit_ids"]
    by_id = {r["circuit_id"]: r for r in res["circuit_reports"]}
    # /api/safety deriva iz_corr_map automaticamente sobre o cabo instalado
    assert by_id["CT-CCM-M15"]["checks"]["ir_le_iz"] is True
    assert by_id["CT-QGBT-CCM"]["checks"]["ir_le_iz"] is False
    assert len(by_id["CT-CCM-M75"]["starting_scenarios"]) == 3


def test_safety_respects_custom_grid_params() -> None:
    demo = handle_demo()["project"]
    res = handle_safety(demo, {"bt_icc_bus_ka": 5.0, "mt_icc_3f_max_ka": 10.0})
    by_id = {r["circuit_id"]: r for r in res["circuit_reports"]}
    # Com Icc_bus=5 kA, Icu=15 kA do motor 15 kW passa a atender
    assert by_id["CT-CCM-M15"]["checks"]["icu_ok"] is True
