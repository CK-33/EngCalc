"""Testes unitários dos handlers puros BT 1.1–1.4 (M19a)."""

from __future__ import annotations

import json

import pytest

from api.bt_service import (
    handle_bt_conductor,
    handle_bt_motor_start,
    handle_bt_protection,
    handle_bt_voltage_drop,
)

_REQUIRED_AUDIT_KEYS = {
    "verification",
    "status",
    "calculated_value",
    "reference",
    "reason",
    "source",
    "assumptions",
}


def _assert_contract(resp: dict, expected_module: str) -> None:
    assert resp["module"] == expected_module
    assert isinstance(resp["overall_status"], str)
    assert isinstance(resp["result"], dict)
    assert isinstance(resp["audit_rows"], list)
    assert len(resp["audit_rows"]) > 0
    for row in resp["audit_rows"]:
        assert _REQUIRED_AUDIT_KEYS.issubset(row.keys())
    json.dumps(resp)


def test_bt_1_1_conductor_valid_and_circuit_id() -> None:
    payload = {
        "circuit_id": "CT-CCM-M15",
        "design_current_a": 14.5,
        "temp_factor": 0.94,
        "grouping_factor": 0.8,
        "min_section_mm2": 2.5,
    }
    resp = handle_bt_conductor(payload)
    _assert_contract(resp, "bt-1.1")
    assert resp["circuit_id"] == "CT-CCM-M15"


def test_bt_1_2_voltage_drop_valid() -> None:
    payload = {
        "design_current_a": 14.5,
        "line_voltage_v": 380.0,
        "length_m": 45.0,
        "power_factor": 0.86,
        "r_ohm_km": 4.61,
        "x_ohm_km": 0.12,
        "drop_limit_pct": 4.0,
        "iz_corr_a": 24.0,
    }
    resp = handle_bt_voltage_drop(payload)
    _assert_contract(resp, "bt-1.2")
    assert resp["circuit_id"] is None


def test_bt_1_3_motor_start_valid() -> None:
    payload = {
        "circuit_id": "CT-CCM-M75",
        "line_voltage_v": 380.0,
        "rated_current_a": 14.5,
        "locked_rotor_current_a": 98.0,
        "cos_phi_start": 0.35,
        "scc_mva": 150.0,
        "r_x_network": 0.15,
        "trafo_kva": 500.0,
        "trafo_z_pct": 4.5,
        "r_x_trafo": 0.25,
        "cable_length_m": 40.0,
        "cable_r_ohm_km": 4.61,
        "cable_x_ohm_km": 0.12,
        "rated_speed_rpm": 1765.0,
        "locked_rotor_torque_nm": 95.0,
        "load_start_torque_nm": 45.0,
        "motor_inertia_kg_m2": 0.045,
        "load_inertia_kg_m2": 0.12,
        "locked_rotor_time_hot_s": 12.0,
        "drop_limit_pct": 10.0,
        "torque_safety_factor": 1.2,
    }
    resp = handle_bt_motor_start(payload)
    _assert_contract(resp, "bt-1.3")
    assert resp["circuit_id"] == "CT-CCM-M75"


def _base_protection_payload(clearing_time_s: float = 0.05) -> dict:
    return {
        "circuit_id": "CT-CCM-M15",
        "design_current_a": 14.5,
        "iz_corr_a": 24.0,
        "cable_section_mm2": 4.0,
        "k_thermal": 115.0,
        "breaker_adj_a": 16.0,
        "trip_factor_i2": 1.3,
        "magnetic_factor": 13.0,
        "breaker_icu_ka": 25.0,
        "starting_current_a": 98.0,
        "start_peak_factor": 1.5,
        "icc_bus_a": 12000.0,
        "icc_end_a": 950.0,
        "clearing_time_s": clearing_time_s,
    }


def test_bt_1_4_protection_valid() -> None:
    resp = handle_bt_protection(_base_protection_payload(0.05))
    _assert_contract(resp, "bt-1.4")
    assert resp["circuit_id"] == "CT-CCM-M15"


def test_bt_1_4_protection_t_cc_gt_5s_is_not_verified() -> None:
    resp = handle_bt_protection(_base_protection_payload(6.0))
    _assert_contract(resp, "bt-1.4")
    assert resp["overall_status"] == "nao_verificado"


def test_bt_invalid_payload_raises_key_error() -> None:
    with pytest.raises(KeyError):
        handle_bt_conductor({"design_current_a": 14.5})
