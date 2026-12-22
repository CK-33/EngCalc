"""Testes do módulo 1.2 — Queda de tensão em regime BT (M02)."""

from __future__ import annotations

import math

import pytest

from engcalc.core import InputValue, Origin, Status
from engcalc.voltage_drop import (
    check_voltage_drop,
    compute_voltage_drop,
    default_weg_w22_7k5_vd_inputs,
    max_length_for_drop_m,
    unit_voltage_drop_v_a_km,
)


def _derived_map(result) -> dict[str, float]:
    return {item.name: item.value for item in result.derived}


def test_prysmian_tab19_unit_drop_6mm2() -> None:
    """Confere Tab. 19 do Guia Prysmian: 6 mm², cos phi=0,8 -> 5,29 V/(A·km)."""

    k_v = unit_voltage_drop_v_a_km(r_ohm_km=3.69, x_ohm_km=0.17, power_factor=0.8)
    assert math.isclose(k_v, 5.29, abs_tol=0.01)


def test_md1_apostila_regression_and_critical_length() -> None:
    """Confere MD-1 (17,2 A, cos phi=0,856, 6 mm²): L_max=157 m vs L*=133 m."""

    ib = InputValue("Ib", 17.2, "A", Origin.ASSUMED, "Apostila EngCalc MD-1")
    v_l = InputValue("VL", 380.0, "V", Origin.ASSUMED, "Apostila EngCalc MD-1")
    length = InputValue("L", 80.0, "m", Origin.ASSUMED, "Apostila EngCalc MD-1")
    cos_phi = InputValue("cos_phi", 0.856, "adim", Origin.ASSUMED, "Apostila MD-1")
    r_val = InputValue("R_ca", 3.69, "ohm/km", Origin.STANDARD, "Prysmian Tab. 28")
    x_val = InputValue("X", 0.17, "ohm/km", Origin.STANDARD, "Prysmian Tab. 28")
    lim = InputValue("delta_V_lim", 4.0, "%", Origin.ASSUMED, "Prysmian item 6.2")

    res = check_voltage_drop(
        ib,
        v_l,
        length,
        cos_phi,
        r_val,
        x_val,
        lim,
        iz_corr_a=20.4,
    )
    d = _derived_map(res)

    assert math.isclose(d["queda_unitaria"], 5.623, abs_tol=0.01)
    assert math.isclose(d["delta_V_pct"], 2.04, abs_tol=0.05)
    assert math.isclose(d["L_max_Ib_m"], 157.2, abs_tol=0.5)
    assert math.isclose(d["L_star_Iz_corr_m"], 132.5, abs_tol=0.5)
    assert res.status == Status.PASS_WITH_ASSUMPTIONS


def test_weg_w22_7k5_vd_base_case() -> None:
    """WEG W22 7,5 kW (15,2 A, 80 m, 6 mm²) atende 4% sob premissas."""

    inputs = default_weg_w22_7k5_vd_inputs()
    res = check_voltage_drop(*inputs, iz_corr_a=20.358)
    d = _derived_map(res)

    assert res.module_id == "1.2"
    assert res.status == Status.PASS_WITH_ASSUMPTIONS
    assert d["delta_V_pct"] < 4.0
    assert d["L_max_Ib_m"] > 80.0
    assert res.diagnostic is not None
    assert res.diagnostic.bottleneck == "nenhum"


def test_round_trip_max_length() -> None:
    """Ida e volta exata: queda em L_max deve igualar o limite."""

    k_v = unit_voltage_drop_v_a_km(3.69, 0.17, 0.82)
    l_max = max_length_for_drop_m(380.0, 15.2, 4.0, k_v)
    _, pct, _ = compute_voltage_drop(380.0, 15.2, l_max, 3.69, 0.17, 0.82)
    assert math.isclose(pct, 4.0, rel_tol=1e-12)


def test_single_vs_three_phase_ratio() -> None:
    k_3 = unit_voltage_drop_v_a_km(3.69, 0.17, 0.82, three_phase=True)
    k_1 = unit_voltage_drop_v_a_km(3.69, 0.17, 0.82, three_phase=False)
    assert math.isclose(k_1 / k_3, 2.0 / math.sqrt(3.0), rel_tol=1e-12)


def test_linearity_in_length_and_current() -> None:
    _, p1, _ = compute_voltage_drop(380.0, 15.2, 50.0, 3.69, 0.17, 0.82)
    _, p2, _ = compute_voltage_drop(380.0, 15.2, 100.0, 3.69, 0.17, 0.82)
    _, p3, _ = compute_voltage_drop(380.0, 30.4, 50.0, 3.69, 0.17, 0.82)
    assert math.isclose(p2, 2.0 * p1, rel_tol=1e-12)
    assert math.isclose(p3, 2.0 * p1, rel_tol=1e-12)


def test_fail_when_length_exceeds_limit() -> None:
    inputs = list(default_weg_w22_7k5_vd_inputs())
    inputs[2] = InputValue("L", 220.0, "m", Origin.ASSUMED, "Teste acima do limite")
    res = check_voltage_drop(*inputs)
    assert res.status == Status.FAIL
    assert res.diagnostic is not None
    assert res.diagnostic.bottleneck == "cabo"


def test_validation_errors() -> None:
    with pytest.raises(ValueError, match="power_factor"):
        unit_voltage_drop_v_a_km(3.69, 0.17, 0.0)
    with pytest.raises(ValueError, match="power_factor"):
        unit_voltage_drop_v_a_km(3.69, 0.17, 1.1)
    with pytest.raises(ValueError, match="positivo"):
        compute_voltage_drop(380.0, 15.2, -10.0, 3.69, 0.17, 0.82)
    with pytest.raises(ValueError, match="limit_pct"):
        max_length_for_drop_m(380.0, 15.2, 0.0, 5.29)
