"""Testes unitários do adaptador de handoff MotorLab v1 -> EngCalc (M06)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from engcalc.core import Origin, Status
from engcalc.motorlab_handoff import (
    EXPECTED_SCHEMA,
    evaluate_motorlab_handoff,
    is_reduced_voltage_motor_current_uncoupled,
    parse_motorlab_handoff,
)


def _qty(
    value: float | None,
    unit: str,
    origin: str = "simulated",
    source: str = "motorlab-v3.1",
    status: str = "ok",
    confidence: str = "medium",
) -> dict[str, Any]:
    return {
        "value": value,
        "unit": unit,
        "origin": origin,
        "source": source,
        "status": status,
        "confidence": confidence,
    }


def _sample_payload(motor_id: str = "REF-7.5KW-4P") -> dict[str, Any]:
    return {
        "schema": EXPECTED_SCHEMA,
        "motor_id": motor_id,
        "motor_source": "WEG W22 synthetic ref",
        "v_line_source_v": _qty(380.0, "V", "declared", "WEG W22", "ok", "high"),
        "freq_hz": _qty(60.0, "Hz", "declared", "WEG W22", "ok", "high"),
        "rated_current_a": _qty(15.2, "A", "catalog", "WEG W22", "ok", "high"),
        "locked_rotor_current_a": _qty(142.0, "A", "catalog", "WEG W22", "ok", "high"),
        "t_locked_cold_s": _qty(14.0, "s", "catalog", "WEG W22", "ok", "high"),
        "t_locked_hot_s": _qty(8.0, "s", "catalog", "WEG W22", "ok", "high"),
        "scenarios": [
            {
                "method_label": "DOL",
                "overall_status": "warning",
                "start_time_s": _qty(0.45, "s"),
                "peak_line_current_a": _qty(130.0, "A"),
                "max_voltage_drop_pct": _qty(11.4, "%", status="warning"),
                "i2t_start_a2s": _qty(6500.0, "A2s", status="warning"),
                "rotor_energy_j": _qty(4200.0, "J"),
                "i2t_margin_hot_pct": _qty(25.0, "%"),
                "max_consecutive_cold_starts": 3,
                "curve_i_of_t": [
                    {"t_s": 0.0, "i_a": 130.0},
                    {"t_s": 0.45, "i_a": 15.2},
                ],
            },
            {
                "method_label": "Y-Δ (80%)",
                "overall_status": "ok",
                "start_time_s": _qty(1.10, "s"),
                "peak_line_current_a": _qty(48.0, "A"),
                "max_voltage_drop_pct": _qty(4.2, "%"),
                "i2t_start_a2s": _qty(2100.0, "A2s"),
                "rotor_energy_j": _qty(9100.0, "J", status="failed"),
                "i2t_margin_hot_pct": _qty(40.0, "%"),
                "max_consecutive_cold_starts": 2,
                "curve_i_of_t": [{"t_s": 0.0, "i_a": 48.0}, {"t_s": 1.1, "i_a": 15.2}],
            },
            {
                "method_label": "Autotransformer (65%)",
                "overall_status": "ok",
                "start_time_s": _qty(0.95, "s"),
                "peak_line_current_a": _qty(56.0, "A"),
                "max_voltage_drop_pct": _qty(4.8, "%"),
                "i2t_start_a2s": _qty(2400.0, "A2s"),
                "rotor_energy_j": _qty(5000.0, "J"),
                "i2t_margin_hot_pct": _qty(35.0, "%"),
                "max_consecutive_cold_starts": 3,
                "curve_i_of_t": [{"t_s": 0.0, "i_a": 56.0}, {"t_s": 0.95, "i_a": 15.2}],
            },
        ],
    }


def test_parse_valid_motorlab_handoff_json() -> None:
    handoff = parse_motorlab_handoff(json.dumps(_sample_payload()))
    assert handoff.schema == EXPECTED_SCHEMA
    assert len(handoff.scenarios) == 3
    assert handoff.rated_current_a.origin == "catalog"
    assert handoff.scenarios[0].i2t_start_a2s.unit == "A2s"


def test_rejects_invalid_schema_and_origin() -> None:
    bad_schema = _sample_payload()
    bad_schema["schema"] = "motorlab.engcalc_contract.v99"
    with pytest.raises(ValueError):
        parse_motorlab_handoff(bad_schema)

    bad_origin = _sample_payload()
    bad_origin["rated_current_a"]["origin"] = "palpite"
    with pytest.raises(ValueError):
        parse_motorlab_handoff(bad_origin)


def test_reduced_voltage_detection() -> None:
    assert not is_reduced_voltage_motor_current_uncoupled("DOL")
    assert is_reduced_voltage_motor_current_uncoupled("Y-Δ (80%)")
    assert is_reduced_voltage_motor_current_uncoupled("Autotransformer (65%)")


def test_evaluate_dol_flags_bus_drop_failure_and_origin_mapping() -> None:
    handoff = parse_motorlab_handoff(_sample_payload())
    res, checks = evaluate_motorlab_handoff(
        handoff,
        selected_method="DOL",
        cable_drop_m03_pct=6.57,
        cable_k2s2_a2s=476_100.0,
    )
    assert res.module_id == "1.3d"
    assert res.status == Status.FAIL
    origins = {inp.name: inp.origin for inp in res.inputs}
    assert origins["In"] == Origin.CATALOG
    assert origins["VL_fonte"] == Origin.ASSUMED
    assert origins["I2t_linha_partida"] == Origin.ASSUMED
    assert checks[0].i2t_line_ka2s == pytest.approx(0.0065)
    assert checks[0].motor_winding_i2t_status == Status.PASS_WITH_ASSUMPTIONS


def test_star_delta_blocks_motor_winding_i2t_as_not_verified() -> None:
    handoff = parse_motorlab_handoff(_sample_payload())
    res, checks = evaluate_motorlab_handoff(
        handoff,
        selected_method="Y-Δ (80%)",
        cable_drop_m03_pct=2.10,
        cable_k2s2_a2s=476_100.0,
    )
    assert checks[1].motor_winding_i2t_status == Status.NOT_VERIFIED
    by_name = {v.criterion: v for v in res.verifications}
    winding_v = by_name["Térmico de rotor bloqueado no motor (quente)"]
    assert winding_v.status == Status.NOT_VERIFIED
    assert by_name["Capacidade térmica do rotor (E_rotor)"].status == Status.FAIL


def test_partial_benchmark_motor_11407291_emits_warning() -> None:
    handoff = parse_motorlab_handoff(_sample_payload(motor_id="11407291"))
    res, checks = evaluate_motorlab_handoff(
        handoff, selected_method="Autotransformer (65%)", cable_k2s2_a2s=476_100.0
    )
    assert any("11407291" in w for w in checks[2].warnings)
    assert res.status == Status.NOT_VERIFIED
    assert checks[2].rotor_model_tag == "SingleCage"
