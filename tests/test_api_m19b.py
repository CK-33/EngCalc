"""Testes unitários dos handlers puros MT 2.1–2.3 (M19b)."""

from __future__ import annotations

import json

import pytest

from api.mt_service import (
    handle_mt_conductor,
    handle_mt_protection,
    handle_mt_voltage_drop,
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


def test_mt_2_1_conductor_valid_and_circuit_id() -> None:
    payload = {
        "circuit_id": "CT-MT-QGBT",
        "design_current_a": 25.0,
        "line_voltage_kv": 13.8,
        "method": "E",
        "ambient_temp_c": 30,
        "grouping_factor": 1.0,
    }
    resp = handle_mt_conductor(payload)
    _assert_contract(resp, "mt-2.1")
    assert resp["circuit_id"] == "CT-MT-QGBT"


def test_mt_2_2_voltage_drop_valid() -> None:
    payload = {
        "design_current_a": 25.0,
        "line_voltage_kv": 13.8,
        "length_m": 120.0,
        "r_ohm_km": 0.668,
        "x_ohm_km": 0.145,
        "cos_phi": 0.85,
        "steady_limit_pct": 5.0,
    }
    resp = handle_mt_voltage_drop(payload)
    _assert_contract(resp, "mt-2.2")
    assert resp["circuit_id"] is None


def test_mt_2_3_protection_valid() -> None:
    payload = {
        "circuit_id": "CT-MT-QGBT",
        "substation_kva": 500.0,
        "device_type": "disjuntor_50_51",
        "icu_ka": 12.5,
        "icc_3f_max_ka": 8.0,
        "icc_3f_remote_ka": 6.0,
        "i_pickup_a": 500.0,
        "phase_section_mm2": 35.0,
        "t_cc_s": 0.2,
    }
    resp = handle_mt_protection(payload)
    _assert_contract(resp, "mt-2.3")
    assert resp["circuit_id"] == "CT-MT-QGBT"


def test_mt_2_3_protection_t_cc_gt_5s_is_not_verified() -> None:
    payload = {
        "substation_kva": 500.0,
        "t_cc_s": 6.0,
    }
    resp = handle_mt_protection(payload)
    _assert_contract(resp, "mt-2.3")
    assert resp["overall_status"] == "nao_verificado"


def test_mt_invalid_payload_raises_key_error() -> None:
    with pytest.raises(KeyError):
        handle_mt_conductor({})
