"""Testes unitários da camada `ui/presenters.py` (sem sessão Streamlit)."""

from __future__ import annotations

from engcalc.core import Status
from ui.presenters import (
    build_conductor_result,
    build_motor_start_bundle,
    build_motorlab_handoff_bundle,
    build_protection_result,
    build_voltage_drop_result,
    default_motorlab_sample_json,
    format_status_badge,
    get_catalog_entries,
    handoff_scenarios_to_rows,
    result_to_inputs_rows,
    result_to_verifications_rows,
    scenarios_to_rows,
)


def test_catalog_marks_v1_modules_available() -> None:
    entries = get_catalog_entries()
    v1_available = [e.module_id for e in entries if e.available]
    assert v1_available == ["1.1", "1.2", "1.3", "1.3d", "1.4"]


def test_format_status_badge_covers_all_statuses() -> None:
    for status in Status:
        label, kind = format_status_badge(status)
        assert label
        assert kind in {"success", "warning", "error", "info"}


def test_build_conductor_result_and_tables() -> None:
    res = build_conductor_result(15.2, 0.87, 0.65, 2.5)
    assert res.module_id == "1.1"
    v_rows = result_to_verifications_rows(res)
    i_rows = result_to_inputs_rows(res)
    assert len(v_rows) >= 2
    assert len(i_rows) == len(res.inputs)


def test_build_voltage_drop_result() -> None:
    res = build_voltage_drop_result(15.2, 380.0, 80.0, 0.82, 3.69, 0.17, 4.0, 20.36)
    assert res.module_id == "1.2"
    assert res.status == Status.PASS_WITH_ASSUMPTIONS


def test_build_motor_start_bundle_and_scenarios_rows() -> None:
    res, scenarios = build_motor_start_bundle(
        380.0, 15.2, 142.0, 0.30, 10.0, 75.0, 4.0, 80.0, 3.69, 0.17, 10.0
    )
    assert res.module_id == "1.3"
    assert res.status == Status.FAIL
    rows = scenarios_to_rows(scenarios)
    assert len(rows) == 3
    assert rows[0]["Tensão"] == "Excede"


def test_build_protection_result() -> None:
    res = build_protection_result(15.2, 20.36, 6.0, 15.2, 13.0, 10.0, 142.0, 0.02)
    assert res.module_id == "1.4"
    assert res.status == Status.PASS_WITH_ASSUMPTIONS


def test_build_motorlab_handoff_bundle_and_rows() -> None:
    payload = default_motorlab_sample_json()
    handoff, res, checks = build_motorlab_handoff_bundle(
        payload, selected_method="Y-Δ (80%)"
    )
    assert handoff.motor_id == "11407291"
    assert res.module_id == "1.3d"
    assert res.status == Status.NOT_VERIFIED
    rows = handoff_scenarios_to_rows(checks)
    assert len(rows) == 2
    assert rows[1]["I²t motor (quente)"] == "Não verificado"
