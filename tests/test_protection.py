"""Testes unitários do módulo 1.4 — Proteção e disjuntor do motor BT (M04)."""

from __future__ import annotations

import math

import pytest

from engcalc.core import Status
from engcalc.protection import (
    adiabatic_max_time_s,
    adiabatic_min_section_mm2,
    check_motor_protection,
    default_weg_w22_7k5_protection_inputs,
    short_circuit_current_3f_a,
)


def test_short_circuit_3f_basic() -> None:
    icc = short_circuit_current_3f_a(380.0, 0.0, 0.1)
    expected = 380.0 / (math.sqrt(3.0) * 0.1)
    assert math.isclose(icc, expected, rel_tol=1e-9)


def test_adiabatic_formulas_inverse() -> None:
    s_min = adiabatic_min_section_mm2(2400.0, 0.02, 115.0)
    t_max = adiabatic_max_time_s(s_min, 115.0, 2400.0)
    assert math.isclose(t_max, 0.02, rel_tol=1e-9)


def test_weg_w22_default_case_passes_with_assumptions() -> None:
    kw = default_weg_w22_7k5_protection_inputs()
    res = check_motor_protection(**kw)
    assert res.module_id == "1.4"
    assert res.status == Status.PASS_WITH_ASSUMPTIONS
    assert res.diagnostic is not None
    assert res.diagnostic.bottleneck == "nenhum"


def test_low_magnetic_pickup_fails_start_immunity() -> None:
    kw = default_weg_w22_7k5_protection_inputs()
    mag = kw["magnetic_factor"]
    kw["magnetic_factor"] = type(mag)(
        name=mag.name,
        value=8.0,
        unit=mag.unit,
        origin=mag.origin,
        source="Teste de disparo indevido na partida",
    )
    res = check_motor_protection(**kw)
    assert res.status == Status.FAIL
    assert res.diagnostic is not None
    assert res.diagnostic.bottleneck == "imunidade_partida"


def test_long_clearing_time_fails_thermal_short_circuit() -> None:
    kw = default_weg_w22_7k5_protection_inputs()
    t_cc = kw["clearing_time_s"]
    kw["clearing_time_s"] = type(t_cc)(
        name=t_cc.name,
        value=0.15,
        unit=t_cc.unit,
        origin=t_cc.origin,
        source="Teste de eliminação lenta de curto",
    )
    res = check_motor_protection(**kw)
    assert res.status == Status.FAIL
    assert res.diagnostic is not None
    assert res.diagnostic.bottleneck == "curto_circuito"


def test_invalid_overload_setting_fails() -> None:
    kw = default_weg_w22_7k5_protection_inputs()
    adj = kw["breaker_adj_a"]
    kw["breaker_adj_a"] = type(adj)(
        name=adj.name,
        value=22.0,
        unit=adj.unit,
        origin=adj.origin,
        source="Ajuste acima de Iz_corr",
    )
    res = check_motor_protection(**kw)
    assert res.status == Status.FAIL
    assert res.diagnostic is not None
    assert res.diagnostic.bottleneck == "sobrecarga"


def test_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        short_circuit_current_3f_a(380.0, 0.0, 0.0)
    with pytest.raises(ValueError):
        adiabatic_max_time_s(-1.0, 115.0, 2000.0)
    with pytest.raises(ValueError):
        adiabatic_min_section_mm2(2000.0, 0.0, 115.0)
