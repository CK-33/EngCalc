"""Testes do módulo 1.1 — Dimensionamento de condutor BT (M01)."""

from __future__ import annotations

import math

import pytest

from engcalc.conductor import (
    DEFAULT_TABLE_PATH,
    default_weg_w22_7k5_inputs,
    load_ampacity_table,
    select_conductor_section,
    size_conductor,
    temperature_factor_ideal,
    three_phase_design_current,
)
from engcalc.core import InputValue, Origin, Status


def _derived_map(result) -> dict[str, float]:
    return {item.name: item.value for item in result.derived}


def test_load_ampacity_table_matches_prysmian_rows() -> None:
    rows = load_ampacity_table(DEFAULT_TABLE_PATH)
    assert len(rows) == 21
    assert rows[0] == (1.5, 15.5)
    assert rows[-1] == (1000.0, 906.0)
    assert (16.0, 68.0) in rows


def test_weg_w22_7k5_current_cross_check() -> None:
    """Confere Ib calculada via P/(sqrt(3)*V*eta*cos_phi) com catálogo WEG 11407291."""

    ib_calc = three_phase_design_current(
        power_w=7500.0,
        line_voltage_v=380.0,
        efficiency=0.917,
        power_factor=0.82,
    )
    ib_catalog = 15.2
    rel_err = abs(ib_calc - ib_catalog) / ib_catalog
    assert rel_err < 0.005  # erro < 0,5% (15,16 A vs. 15,2 A)


def test_weg_w22_7k5_base_case_sizing() -> None:
    """WEG W22 7,5 kW (15,2 A) a 40 °C e 4 circuitos -> 4,0 mm² (sob premissas)."""

    ib, ft, fa, s_min = default_weg_w22_7k5_inputs()
    result = size_conductor(ib, ft, fa, s_min)
    d = _derived_map(result)

    assert result.module_id == "1.1"
    assert result.status == Status.PASS_WITH_ASSUMPTIONS
    assert d["S_selecionada"] == 4.0
    assert math.isclose(d["S_selecionada_SI"], 4.0e-6, rel_tol=1e-12)
    assert math.isclose(d["I_z_corr"], 28.0 * 0.87 * 0.65, rel_tol=1e-9)
    assert math.isclose(d["I_b_equiv"], 15.2 / (0.87 * 0.65), rel_tol=1e-9)
    assert d["I_z_corr"] >= 15.2
    assert any(v.status == Status.NOT_VERIFIED for v in result.verifications)


def test_md1_apostila_regression() -> None:
    """Regressão com o exemplo MD-1 da apostila (pág. 5): 17,2 A -> 6,0 mm²."""

    ib = InputValue(
        name="Ib",
        value=17.2,
        unit="A",
        origin=Origin.ASSUMED,
        source="Apostila EngCalc (MD-1 hipotético, pág. 5)",
    )
    ft = InputValue(
        name="FT",
        value=0.87,
        unit="adim",
        origin=Origin.STANDARD,
        source="Guia Prysmian Rev. 9 Tab. 11",
    )
    fa = InputValue(
        name="FA",
        value=0.65,
        unit="adim",
        origin=Origin.STANDARD,
        source="Guia Prysmian Rev. 9 Tab. 13",
    )
    s_min = InputValue(
        name="S_min",
        value=2.5,
        unit="mm2",
        origin=Origin.STANDARD,
        source="Guia Prysmian Rev. 9 Tab. 2",
    )
    result = size_conductor(ib, ft, fa, s_min)
    d = _derived_map(result)

    assert d["S_selecionada"] == 6.0
    assert math.isclose(d["I_z_corr"], 20.358, rel_tol=1e-4)
    assert math.isclose(d["I_b_equiv"], 30.4156, rel_tol=1e-3)


def test_temperature_factor_formula_matches_table() -> None:
    """Confere a fórmula térmica com os valores PVC da apostila (pág. 5)."""

    expected = {10.0: 1.22, 35.0: 0.94, 40.0: 0.87, 50.0: 0.71, 60.0: 0.50}
    for theta_a, ft_tab in expected.items():
        ft_calc = temperature_factor_ideal(theta_max_c=70.0, theta_ambient_c=theta_a)
        assert abs(ft_calc - ft_tab) <= 0.01


def test_monotonicity_property() -> None:
    """Aumentar corrente ou piorar FT/FA nunca reduz a seção selecionada."""

    table = load_ampacity_table(DEFAULT_TABLE_PATH)
    s_low, *_ = select_conductor_section(10.0, 1.0, 1.0, 2.5, table)
    s_mid, *_ = select_conductor_section(15.2, 0.87, 0.65, 2.5, table)
    s_high, *_ = select_conductor_section(25.0, 0.87, 0.65, 2.5, table)
    assert s_low <= s_mid <= s_high


def test_singularities_and_validation_errors() -> None:
    table = load_ampacity_table(DEFAULT_TABLE_PATH)

    with pytest.raises(ValueError, match="theta_ambient_c"):
        temperature_factor_ideal(theta_max_c=70.0, theta_ambient_c=70.0)
    with pytest.raises(ValueError, match="ft"):
        select_conductor_section(15.2, 0.0, 0.65, 2.5, table)
    with pytest.raises(ValueError, match="fa"):
        select_conductor_section(15.2, 0.87, -0.5, 2.5, table)
    with pytest.raises(ValueError, match="Nenhuma seção"):
        select_conductor_section(2000.0, 0.87, 0.65, 2.5, table)
    with pytest.raises(ValueError, match="efficiency"):
        three_phase_design_current(7500.0, 380.0, 1.2, 0.82)
