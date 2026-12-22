"""Testes unitários do módulo 1.3 — Partida de motor estática (M03)."""

from __future__ import annotations

import math

import pytest

from engcalc.core import Status
from engcalc.motor_start import (
    Impedance,
    cable_impedance_ohm,
    check_motor_start_static,
    compare_starting_methods,
    default_weg_w22_7k5_start_inputs,
    estimate_accel_time_s,
    exact_phasor_start,
    network_impedance_ohm,
    transformer_impedance_ohm,
)


def test_impedances_basic_math() -> None:
    z_net = network_impedance_ohm(380.0, 10.0, r_over_x=0.0)
    assert math.isclose(z_net.x_ohm, 380.0**2 / 10.0e6, rel_tol=1e-9)
    assert math.isclose(z_net.r_ohm, 0.0, abs_tol=1e-12)

    z_tr = transformer_impedance_ohm(380.0, 75.0, 4.0, r_over_x=0.25)
    expected_mag = 0.04 * (380.0**2) / 75.0e3
    assert math.isclose(z_tr.magnitude, expected_mag, rel_tol=1e-9)

    z_cab = cable_impedance_ohm(80.0, 3.69, 0.17)
    assert math.isclose(z_cab.r_ohm, 0.2952, rel_tol=1e-9)
    assert math.isclose(z_cab.x_ohm, 0.0136, rel_tol=1e-9)


def test_exact_phasor_drop_matches_zero_impedance_limit() -> None:
    v_pu, dv_pct, i_eff = exact_phasor_start(380.0, 142.0, 0.3, Impedance(0.0, 0.0))
    assert math.isclose(v_pu, 1.0, rel_tol=1e-12)
    assert math.isclose(dv_pct, 0.0, abs_tol=1e-12)
    assert math.isclose(i_eff, 142.0, rel_tol=1e-12)


def test_exact_phasor_drop_positive_and_reduces_current() -> None:
    z_tot = Impedance(0.5, 0.2)
    v_pu, dv_exact, i_eff = exact_phasor_start(380.0, 142.0, 0.3, z_tot)
    assert 0.0 < v_pu < 1.0
    assert dv_exact > 0.0
    assert math.isclose(i_eff, 142.0 * v_pu, rel_tol=1e-9)


def test_estimate_accel_time_none_when_torque_insufficient() -> None:
    assert estimate_accel_time_s(0.1, 1775.0, 10.0, 10.0) is None
    assert estimate_accel_time_s(0.1, 1775.0, 8.0, 12.0) is None
    t_s = estimate_accel_time_s(0.1, 1775.0, 50.0, 10.0)
    assert t_s is not None and t_s > 0.0


def test_weg_w22_default_case_fails_dol_with_cable_bottleneck() -> None:
    kw = default_weg_w22_7k5_start_inputs()
    res = check_motor_start_static(**kw)

    assert res.module_id == "1.3"
    assert res.status == Status.FAIL
    assert res.diagnostic is not None
    assert res.diagnostic.bottleneck == "cabo"
    share_sum = sum(item.share_pct for item in res.diagnostic.items)
    assert math.isclose(share_sum, 100.0, rel_tol=1e-6)
    assert any(v.criterion == "curto_circuito" for v in res.verifications)


def test_weg_w22_short_cable_passes_with_assumptions() -> None:
    kw = default_weg_w22_7k5_start_inputs()
    cab = kw["cable_length_m"]
    kw["cable_length_m"] = type(cab)(
        name=cab.name,
        value=20.0,
        unit=cab.unit,
        origin=cab.origin,
        source="Teste de alimentador curto",
    )
    res = check_motor_start_static(**kw)
    assert res.status == Status.PASS_WITH_ASSUMPTIONS
    assert res.diagnostic is not None
    assert res.diagnostic.bottleneck == "nenhum"


def test_compare_starting_methods_orders_voltage_drop() -> None:
    z_tot = Impedance(0.3160, 0.1026)
    scenarios = compare_starting_methods(
        line_voltage_v=380.0,
        rated_current_a=15.2,
        locked_rotor_current_a=142.0,
        cos_phi_start=0.30,
        total_impedance=z_tot,
        locked_rotor_torque_nm=105.05,
        load_start_torque_nm=8.08,
        total_inertia_kg_m2=0.1126,
        rated_speed_rpm=1775.0,
        drop_limit_pct=10.0,
        torque_safety_factor=1.15,
        soft_starter_limit_in=3.0,
    )
    assert len(scenarios) == 3
    dol, yd, soft = scenarios
    assert dol.delta_v_exact_pct > yd.delta_v_exact_pct
    assert dol.delta_v_exact_pct > soft.delta_v_exact_pct
    assert not dol.voltage_ok
    assert yd.voltage_ok and yd.torque_ok
    assert soft.voltage_ok and soft.torque_ok


def test_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        network_impedance_ohm(380.0, 0.0)
    with pytest.raises(ValueError):
        transformer_impedance_ohm(380.0, 75.0, -1.0)
    with pytest.raises(ValueError):
        cable_impedance_ohm(-5.0, 3.69, 0.17)
