"""Suíte de auditoria técnica independente — EngCalc (BT NBR 5410 / MT NBR 14039).

Todos os valores esperados são calculados diretamente a partir das equações
normativas e de catálogo, sem reutilizar funções de `engcalc`.
"""

from __future__ import annotations

import math

import pytest

from engcalc.conductor import (
    DEFAULT_TABLE_PATH,
    load_ampacity_table,
    select_conductor_section,
    temperature_factor_ideal,
    three_phase_design_current,
)
from engcalc.core import InputValue, Origin, Status
from engcalc.motor_start import (
    Impedance,
    cable_impedance_ohm,
    check_motor_start_static,
    compare_starting_methods,
    estimate_accel_time_s,
    exact_phasor_start,
    network_impedance_ohm,
    transformer_impedance_ohm,
)
from engcalc.mt_conductor import (
    get_mt_cable_restrictions,
    mt_design_current_a,
    mt_pe_min_section_mm2,
    size_mt_conductor,
)
from engcalc.mt_protection import (
    evaluate_mt_protection,
    get_mt_pe_k_factor,
    mt_pe_adiabatic_min_section_mm2,
    mt_protection_rule_5_3_1,
)
from engcalc.mt_voltage_drop import (
    evaluate_mt_voltage_drop,
    mt_max_length_for_drop_m,
    mt_voltage_drop_calc,
)
from engcalc.protection import (
    adiabatic_max_time_s,
    adiabatic_min_section_mm2,
    check_motor_protection,
    short_circuit_current_3f_a,
)
from engcalc.voltage_drop import (
    check_voltage_drop,
    compute_voltage_drop,
    max_length_for_drop_m,
)

# ABNT NBR 5410:2004, Tabela 36 (p. 101) — Cu, PVC 70 °C, método B1, 3 cond. carregados.
OFFICIAL_NBR5410_TAB36_B1_3C: list[tuple[float, float]] = [
    (1.5, 15.5),
    (2.5, 21.0),
    (4.0, 28.0),
    (6.0, 36.0),
    (10.0, 50.0),
    (16.0, 68.0),
    (25.0, 89.0),
    (35.0, 110.0),
    (50.0, 134.0),
    (70.0, 171.0),
    (95.0, 207.0),
    (120.0, 239.0),
    (150.0, 275.0),
    (185.0, 314.0),
    (240.0, 370.0),
    (300.0, 426.0),
    (400.0, 510.0),
    (500.0, 587.0),
    (630.0, 678.0),
    (800.0, 788.0),
    (1000.0, 906.0),
]


def _inp(name: str, value: float | str, unit: str = "adim") -> InputValue:
    return InputValue(
        name=name, value=value, unit=unit, origin=Origin.ASSUMED, source="audit"
    )


# ---------------------------------------------------------------------------
# 1. Fechamento da brecha 1: todas as 21 linhas da Tabela 36 BT (1.5 a 1000 mm²)
# ---------------------------------------------------------------------------


def test_bt_csv_all_21_rows_match_nbr5410_table_36() -> None:
    rows = load_ampacity_table(DEFAULT_TABLE_PATH)
    assert len(rows) == 21
    assert rows == OFFICIAL_NBR5410_TAB36_B1_3C


# ---------------------------------------------------------------------------
# 2. Fechamento da brecha 2: fronteira t <= 5,0 s em mt_protection.py
# ---------------------------------------------------------------------------


def test_mt_protection_adiabatic_time_boundary_5s() -> None:
    res_at = evaluate_mt_protection(
        substation_kva=500.0, t_cc_s=5.0, pe_section_mm2=120.0
    )
    v_at = next(v for v in res_at.verifications if "PE adiabático" in v.criterion)
    assert v_at.status == Status.PASS

    res_over = evaluate_mt_protection(
        substation_kva=500.0, t_cc_s=5.001, pe_section_mm2=120.0
    )
    v_over = next(v for v in res_over.verifications if "PE adiabático" in v.criterion)
    assert v_over.status == Status.NOT_VERIFIED


# ---------------------------------------------------------------------------
# 3. Pelo menos 10 cálculos independentes "do zero" cobrindo os 7 módulos
# ---------------------------------------------------------------------------


def test_case_01_bt_three_phase_design_current() -> None:
    # P = 15 kW, VL = 380 V, eta = 0.90, cos_phi = 0.85
    expected = 15000.0 / (math.sqrt(3.0) * 380.0 * 0.90 * 0.85)
    got = three_phase_design_current(15000.0, 380.0, 0.90, 0.85)
    assert got == pytest.approx(expected, rel=1e-9)


def test_case_02_bt_temperature_factor_and_selection() -> None:
    # PVC 70 °C, ambiente 40 °C, ref 30 °C -> sqrt(30/40) = sqrt(0.75) = 0.8660254...
    expected_ft = math.sqrt(30.0 / 40.0)
    assert temperature_factor_ideal(70.0, 40.0, 30.0) == pytest.approx(
        expected_ft, rel=1e-9
    )

    # Ib = 30 A, FT = 0.87, FA = 0.80 -> Ib' = 30 / 0.696 = 43.1034 A -> 10 mm² (50 A)
    s_mm2, iz_tab, iz_corr, ib_eq = select_conductor_section(
        30.0, 0.87, 0.80, 2.5, OFFICIAL_NBR5410_TAB36_B1_3C
    )
    assert s_mm2 == 10.0
    assert iz_tab == 50.0
    assert iz_corr == pytest.approx(50.0 * 0.87 * 0.80, rel=1e-9)
    assert ib_eq == pytest.approx(30.0 / (0.87 * 0.80), rel=1e-9)


def test_case_03_bt_voltage_drop_3f_and_1f() -> None:
    # 3F: VL=380 V, I=20 A, L=100 m (0.1 km), R=3.0, X=0.2, cos=0.8 (sin=0.6)
    expected_kv_3f = math.sqrt(3.0) * (3.0 * 0.8 + 0.2 * 0.6)
    expected_dv_3f = expected_kv_3f * 20.0 * 0.1
    expected_pct_3f = 100.0 * expected_dv_3f / 380.0
    dv_v, dv_pct, kv = compute_voltage_drop(380.0, 20.0, 100.0, 3.0, 0.2, 0.8, True)
    assert kv == pytest.approx(expected_kv_3f, rel=1e-9)
    assert dv_v == pytest.approx(expected_dv_3f, rel=1e-9)
    assert dv_pct == pytest.approx(expected_pct_3f, rel=1e-9)

    # Monofásico: VL = 220 V -> factor 2.0
    expected_kv_1f = 2.0 * (3.0 * 0.8 + 0.2 * 0.6)
    _, dv_pct_1f, kv_1f = compute_voltage_drop(220.0, 20.0, 100.0, 3.0, 0.2, 0.8, False)
    assert kv_1f == pytest.approx(expected_kv_1f, rel=1e-9)
    assert dv_pct_1f == pytest.approx(
        100.0 * expected_kv_1f * 20.0 * 0.1 / 220.0, rel=1e-9
    )

    # L_max para 4% em 380 V
    expected_lmax = 1000.0 * (380.0 * 0.04) / (20.0 * expected_kv_3f)
    assert max_length_for_drop_m(380.0, 20.0, 4.0, expected_kv_3f) == pytest.approx(
        expected_lmax, rel=1e-9
    )


def test_case_04_bt_voltage_drop_boundary_exact() -> None:
    # Força delta_v_pct == 4.0 exato
    kv = math.sqrt(3.0) * 1.0
    l_exact = 1000.0 * (400.0 * 0.04) / (10.0 * kv)
    res = check_voltage_drop(
        design_current=_inp("Ib", 10.0, "A"),
        line_voltage=_inp("VL", 400.0, "V"),
        length=_inp("L", l_exact, "m"),
        power_factor=_inp("cos_phi", 1.0),
        r_ohm_km=_inp("R", 1.0, "ohm/km"),
        x_ohm_km=_inp("X", 0.0, "ohm/km"),
        drop_limit_pct=_inp("lim", 4.0, "%"),
    )
    vd_ver = next(v for v in res.verifications if v.criterion == "queda_tensao")
    assert vd_ver.status == Status.PASS


def test_case_05_motor_start_impedances_and_phasor() -> None:
    # Rede: 380 V, Scc=10 MVA, R/X=0 -> Z = 380^2/1e7 = 0.01444 ohm (reativa)
    z_net = network_impedance_ohm(380.0, 10.0, r_over_x=0.0)
    assert z_net.r_ohm == pytest.approx(0.0, abs=1e-12)
    assert z_net.x_ohm == pytest.approx(380.0**2 / 10e6, rel=1e-9)

    # Trafo: 380 V, 100 kVA, Z = 5%, R/X = 0 -> Z = 0.05 * 380^2 / 1e5 = 0.0722 ohm
    z_tr = transformer_impedance_ohm(380.0, 100.0, 5.0, r_over_x=0.0)
    assert z_tr.x_ohm == pytest.approx(0.05 * 380.0**2 / 100e3, rel=1e-9)

    # Cabo: 50 m, R = 2.0 ohm/km, X = 0.2 ohm/km
    z_cab = cable_impedance_ohm(50.0, 2.0, 0.2)
    assert z_cab.r_ohm == pytest.approx(0.1, rel=1e-9)
    assert z_cab.x_ohm == pytest.approx(0.01, rel=1e-9)

    # Divisor fasorial exato com Zs puramente reativa e motor puramente indutivo (cos=0)
    # Zm = 380 / (sqrt(3)*100) = 2.193931 ohm, Zs = 0.2193931 ohm -> v_pu = 10/11
    zm_mag = 380.0 / (math.sqrt(3.0) * 100.0)
    v_pu, dv_exact, i_eff = exact_phasor_start(
        380.0, 100.0, 0.0, Impedance(0.0, zm_mag * 0.1), current_factor=1.0
    )
    assert v_pu == pytest.approx(10.0 / 11.0, rel=1e-9)
    assert dv_exact == pytest.approx(100.0 / 11.0, rel=1e-9)
    assert i_eff == pytest.approx(100.0 * 10.0 / 11.0, rel=1e-9)


def test_case_06_motor_start_accel_time_and_methods() -> None:
    # J = 0.1 kg·m², n = 1800 rpm (omega = 60*pi rad/s), T_disp = 50, T_load = 20
    expected_t = 0.1 * (2.0 * math.pi * 1800.0 / 60.0) / (50.0 - 20.0)
    assert estimate_accel_time_s(0.1, 1800.0, 50.0, 20.0) == pytest.approx(
        expected_t, rel=1e-9
    )
    assert estimate_accel_time_s(0.1, 1800.0, 20.0, 20.0) is None

    scenarios = compare_starting_methods(
        line_voltage_v=380.0,
        rated_current_a=15.0,
        locked_rotor_current_a=120.0,
        cos_phi_start=0.3,
        total_impedance=Impedance(0.1, 0.1),
        locked_rotor_torque_nm=100.0,
        load_start_torque_nm=10.0,
        total_inertia_kg_m2=0.1,
        rated_speed_rpm=1770.0,
        soft_starter_limit_in=3.0,
    )
    assert len(scenarios) == 3
    assert scenarios[0].current_factor == 1.0
    assert scenarios[1].current_factor == pytest.approx(1.0 / 3.0, rel=1e-9)
    assert scenarios[1].torque_factor == pytest.approx(1.0 / 3.0, rel=1e-9)
    # Soft-starter: Ip/In = 8.0, limit = 3.0 -> k_i = 3/8 = 0.375, k_t = 0.375^2
    assert scenarios[2].current_factor == pytest.approx(3.0 / 8.0, rel=1e-9)
    assert scenarios[2].torque_factor == pytest.approx((3.0 / 8.0) ** 2, rel=1e-9)


def test_case_07_bt_protection_adiabatic_and_scc() -> None:
    # VL = 380 V, R = 0.03, X = 0.04 -> Z = 0.05 -> Icc = 380 / (sqrt(3)*0.05)
    expected_icc = 380.0 / (math.sqrt(3.0) * 0.05)
    assert short_circuit_current_3f_a(380.0, 0.03, 0.04) == pytest.approx(
        expected_icc, rel=1e-9
    )

    # k = 115, S = 6 mm², Icc = 2000 A -> t_max = (690/2000)^2 = 0.119025 s
    assert adiabatic_max_time_s(6.0, 115.0, 2000.0) == pytest.approx(0.119025, rel=1e-9)
    # S_min = 2000 * sqrt(0.119025) / 115 = 6.0 mm²
    assert adiabatic_min_section_mm2(2000.0, 0.119025, 115.0) == pytest.approx(
        6.0, rel=1e-9
    )


def test_case_08_bt_protection_full_check() -> None:
    res = check_motor_protection(
        design_current=_inp("Ib", 15.0, "A"),
        iz_corr_a=_inp("Iz_corr", 20.0, "A"),
        cable_section_mm2=_inp("S", 6.0, "mm²"),
        k_thermal=_inp("k", 115.0, "A·s^0.5/mm²"),
        breaker_adj_a=_inp("I_adj", 15.0, "A"),
        trip_factor_i2=_inp("k_i2", 1.20),
        magnetic_factor=_inp("k_mag", 13.0),
        breaker_icu_ka=_inp("Icu", 10.0, "kA"),
        starting_current_a=_inp("Ip", 120.0, "A"),
        start_peak_factor=_inp("k_pico", 1.20),
        icc_bus_a=_inp("Icc_bus", 2000.0, "A"),
        icc_end_a=_inp("Icc_fim", 500.0, "A"),
        clearing_time_s=_inp("t_cc", 0.02, "s"),
    )
    assert res.status == Status.PASS_WITH_ASSUMPTIONS


def test_case_09_mt_conductor_current_pe_and_selection() -> None:
    # 1000 kVA em 13.8 kV -> Ib = 1000 / (sqrt(3)*13.8) = 41.83698 A
    expected_ib = 1000.0 / (math.sqrt(3.0) * 13.8)
    assert mt_design_current_a(1000.0, 13.8) == pytest.approx(expected_ib, rel=1e-9)

    # Tabela 44 PE mínimo
    assert mt_pe_min_section_mm2(10.0) == 10.0
    assert mt_pe_min_section_mm2(16.0) == 16.0
    assert mt_pe_min_section_mm2(25.0) == 16.0
    assert mt_pe_min_section_mm2(35.0) == 16.0
    assert mt_pe_min_section_mm2(50.0) == 25.0
    assert mt_pe_min_section_mm2(95.0) == 47.5

    # Seleção método E, 30 °C, FA=1.0 -> Ib=41.84 A -> 10 mm² (Iz_tab=67 A)
    res = size_mt_conductor(
        design_current_a=expected_ib, line_voltage_kv=13.8, method="E"
    )
    s_sel = next(d.value for d in res.derived if d.name == "S_selecionada")
    assert s_sel == 10.0

    # Restrição de PVC acima de 6 kV
    notes = get_mt_cable_restrictions(13.8, "PVC")
    assert any("PROIBIDA" in n for n in notes)


def test_case_10_mt_voltage_drop_units_and_lmax() -> None:
    # Ib=100 A, VL=13.8 kV, L=500 m, R=0.5, X=0.15 ohm/km, cos=0.8 (sin=0.6)
    expected_kv = math.sqrt(3.0) * (0.5 * 0.8 + 0.15 * 0.6)
    expected_dv_v = expected_kv * 100.0 * 0.5
    expected_dv_pct = 100.0 * expected_dv_v / 13800.0
    dv_v, dv_pct, kv = mt_voltage_drop_calc(100.0, 13.8, 500.0, 0.5, 0.15, 0.8)
    assert kv == pytest.approx(expected_kv, rel=1e-9)
    assert dv_v == pytest.approx(expected_dv_v, rel=1e-9)
    assert dv_pct == pytest.approx(expected_dv_pct, rel=1e-9)

    expected_lmax = (0.05 * 13800.0 / (expected_kv * 100.0)) * 1000.0
    assert mt_max_length_for_drop_m(13.8, 100.0, 5.0, expected_kv) == pytest.approx(
        expected_lmax, rel=1e-9
    )

    res = evaluate_mt_voltage_drop(100.0, 13.8, 500.0, 0.5, 0.15, 0.8)
    vd_v = next(v for v in res.verifications if "regime permanente" in v.criterion)
    assert vd_v.status == Status.PASS


def test_case_11_mt_protection_rule_300kva_and_pe_k() -> None:
    # Regra 5.3.1 (300 kVA)
    assert mt_protection_rule_5_3_1(300.0, "chave_fusivel")[0] is True
    assert mt_protection_rule_5_3_1(300.1, "chave_fusivel")[0] is False
    assert mt_protection_rule_5_3_1(300.1, "disjuntor_50_51")[0] is True

    # Tabelas 41 e 42
    assert get_mt_pe_k_factor("Cu", "EPR/XLPE", separate_pe=True) == 176.0
    assert get_mt_pe_k_factor("Cu", "PVC", separate_pe=False) == 115.0

    # S_min = sqrt(8000^2 * 0.25) / 176 = 4000 / 176 = 22.727272... mm²
    assert mt_pe_adiabatic_min_section_mm2(8000.0, 0.25, 176.0) == pytest.approx(
        4000.0 / 176.0, rel=1e-9
    )


def test_case_12_motor_start_time_exceeded_not_in_required_criteria() -> None:
    """Documenta achado: tempo_aceleracao_preliminar falha, status segue PASS."""
    res = check_motor_start_static(
        line_voltage=_inp("VL", 380.0, "V"),
        rated_current=_inp("In", 15.2, "A"),
        locked_rotor_current=_inp("Ip", 100.0, "A"),
        cos_phi_start=_inp("cos_p", 0.3),
        scc_mva=_inp("Scc", 50.0, "MVA"),
        r_x_network=_inp("rx_n", 0.15),
        trafo_kva=_inp("S_tr", 500.0, "kVA"),
        trafo_z_pct=_inp("Z_tr", 4.0, "%"),
        r_x_trafo=_inp("rx_t", 0.25),
        cable_length_m=_inp("L", 10.0, "m"),
        cable_r_ohm_km=_inp("R", 1.0, "ohm/km"),
        cable_x_ohm_km=_inp("X", 0.1, "ohm/km"),
        rated_speed_rpm=_inp("n", 1775.0, "rpm"),
        locked_rotor_torque_nm=_inp("Cp", 100.0, "N·m"),
        load_start_torque_nm=_inp("Cload", 10.0, "N·m"),
        motor_inertia_kg_m2=_inp("Jm", 5.0, "kg·m²"),
        load_inertia_kg_m2=_inp("Jc", 5.0, "kg·m²"),
        locked_rotor_time_hot_s=_inp("trb", 8.0, "s"),
        drop_limit_pct=_inp("lim", 10.0, "%"),
        torque_safety_factor=_inp("fs", 1.15),
    )
    t_ver = next(
        v for v in res.verifications if v.criterion == "tempo_aceleracao_preliminar"
    )
    assert t_ver.status == Status.FAIL
    # consolidate_status propaga FAIL mesmo fora de required_criteria
    assert res.status == Status.FAIL


def test_bt_protection_adiabatic_time_boundary_5s() -> None:
    def _run(t_cc: float) -> Status:
        res = check_motor_protection(
            design_current=_inp("Ib", 15.0, "A"),
            iz_corr_a=_inp("Iz_corr", 20.0, "A"),
            cable_section_mm2=_inp("S", 6.0, "mm²"),
            k_thermal=_inp("k", 115.0, "A·s^0.5/mm²"),
            breaker_adj_a=_inp("I_adj", 15.0, "A"),
            trip_factor_i2=_inp("k_i2", 1.20),
            magnetic_factor=_inp("k_mag", 13.0),
            breaker_icu_ka=_inp("Icu", 10.0, "kA"),
            starting_current_a=_inp("Ip", 120.0, "A"),
            start_peak_factor=_inp("k_pico", 1.20),
            icc_bus_a=_inp("Icc_bus", 200.0, "A"),
            icc_end_a=_inp("Icc_fim", 500.0, "A"),
            clearing_time_s=_inp("t_cc", t_cc, "s"),
        )
        cc_ver = next(v for v in res.verifications if v.criterion == "curto_circuito")
        return cc_ver.status

    assert _run(5.0) == Status.PASS
    assert _run(5.001) == Status.NOT_VERIFIED


def test_mt_conductor_exact_boundary_tolerance() -> None:
    # Método E, 10 mm² -> Iz_tab = 67.0 A; testa Ib = 67.0 + 5e-10 (dentro de 1e-9)
    res = size_mt_conductor(
        design_current_a=67.0 + 5e-10, line_voltage_kv=13.8, method="E"
    )
    amp_ver = next(
        v for v in res.verifications if "Ampacidade em regime permanente" in v.criterion
    )
    assert amp_ver.status == Status.PASS
    s_sel = next(d.value for d in res.derived if d.name == "S_selecionada")
    assert s_sel == 10.0
