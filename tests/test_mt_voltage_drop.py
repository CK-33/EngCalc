"""Testes determinísticos do Módulo 2.2 — Queda de tensão MT (NBR 14039)."""

from __future__ import annotations

import math

import pytest

from engcalc.core import Status
from engcalc.mt_voltage_drop import (
    evaluate_mt_voltage_drop,
    mt_kv_factor,
    mt_max_length_for_drop_m,
    mt_voltage_drop_calc,
)
from engcalc.voltage_drop import compute_voltage_drop
from ui.presenters import (
    build_mt_voltage_drop_result,
    extract_mt_voltage_drop_metrics,
    get_mt_catalog_entries,
)


def test_mt_vd_analytical_hand_check() -> None:
    # Caso gabarito: Ib=50 A, V_L=13,8 kV, L=1000 m, R=0,5 Ω/km, X=0,12 Ω/km,
    # cos φ = 0,8 -> sen φ = 0,6
    kv = mt_kv_factor(0.5, 0.12, 0.8)
    expected_kv = math.sqrt(3.0) * (0.5 * 0.8 + 0.12 * 0.6)
    assert math.isclose(kv, expected_kv, rel_tol=1e-9)

    dv_v, dv_pct, _ = mt_voltage_drop_calc(50.0, 13.8, 1000.0, 0.5, 0.12, 0.8)
    assert math.isclose(dv_v, expected_kv * 50.0, rel_tol=1e-9)
    assert math.isclose(dv_pct, 100.0 * dv_v / 13800.0, rel_tol=1e-9)


def test_mt_vd_reversibility_l_max() -> None:
    kv = mt_kv_factor(0.387, 0.105, 0.85)
    l_max = mt_max_length_for_drop_m(13.8, 120.0, 5.0, kv)
    _, dv_pct, _ = mt_voltage_drop_calc(120.0, 13.8, l_max, 0.387, 0.105, 0.85)
    assert math.isclose(dv_pct, 5.0, abs_tol=1e-9)


def test_mt_vd_purely_resistive_independent_of_x() -> None:
    _, dv1, _ = mt_voltage_drop_calc(80.0, 13.8, 500.0, 0.5, 0.0, 1.0)
    _, dv2, _ = mt_voltage_drop_calc(80.0, 13.8, 500.0, 0.5, 9.9, 1.0)
    assert math.isclose(dv1, dv2, abs_tol=1e-12)


def test_mt_vd_boundary_5_percent_6_2_7_1() -> None:
    kv = mt_kv_factor(0.5, 0.1, 0.85)
    l_exact = mt_max_length_for_drop_m(13.8, 100.0, 5.0, kv)

    res_pass = evaluate_mt_voltage_drop(
        design_current_a=100.0,
        line_voltage_kv=13.8,
        length_m=l_exact * 0.999,
        r_ohm_km=0.5,
        x_ohm_km=0.1,
        cos_phi=0.85,
    )
    assert res_pass.verifications[0].status == Status.PASS
    # Sem dados de partida, status consolidado fica NOT_VERIFIED
    assert res_pass.status == Status.NOT_VERIFIED

    res_fail = evaluate_mt_voltage_drop(
        design_current_a=100.0,
        line_voltage_kv=13.8,
        length_m=l_exact * 1.002,
        r_ohm_km=0.5,
        x_ohm_km=0.1,
        cos_phi=0.85,
    )
    assert res_fail.verifications[0].status == Status.FAIL
    assert res_fail.status == Status.FAIL


def test_mt_vd_starting_uses_equipment_limit_no_fixed_10pct() -> None:
    # Com limite de equipamento 15% e queda na partida ~12%, deve PASS
    res = build_mt_voltage_drop_result(
        design_current_a=50.0,
        line_voltage_kv=13.8,
        length_m=1500.0,
        r_ohm_km=0.5,
        x_ohm_km=0.12,
        cos_phi=0.85,
        steady_limit_pct=5.0,
        start_current_a=300.0,
        start_cos_phi=0.30,
        start_limit_pct=15.0,
    )
    m = extract_mt_voltage_drop_metrics(res)
    assert m["delta_v_start_pct"] > 0.0
    assert res.verifications[1].status == Status.PASS


def test_mt_vd_matches_bt_1_2_equivalence() -> None:
    # Mesmo circuito físico em V (BT 1.2) vs kV (MT 2.2) deve bater exatamente
    _, dv_mt_pct, _ = mt_voltage_drop_calc(40.0, 0.38, 100.0, 3.69, 0.17, 0.82)
    _, dv_bt_pct, _ = compute_voltage_drop(380.0, 40.0, 100.0, 3.69, 0.17, 0.82)
    assert math.isclose(dv_mt_pct, dv_bt_pct, rel_tol=1e-9)


def test_mt_vd_l_star_ratio_and_catalog() -> None:
    res = evaluate_mt_voltage_drop(
        design_current_a=50.0,
        line_voltage_kv=13.8,
        length_m=300.0,
        r_ohm_km=0.5,
        x_ohm_km=0.12,
        iz_corr_a=100.0,
    )
    m = extract_mt_voltage_drop_metrics(res)
    assert math.isclose(m["l_star_iz_m"], m["l_max_ib_m"] * 0.5, rel_tol=1e-9)
    entries = get_mt_catalog_entries()
    assert any(e.module_id == "2.2" and e.available for e in entries)


def test_mt_vd_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        mt_voltage_drop_calc(-10.0, 13.8, 100.0, 0.5, 0.1, 0.85)
    with pytest.raises(ValueError):
        mt_kv_factor(0.5, 0.1, 1.2)
