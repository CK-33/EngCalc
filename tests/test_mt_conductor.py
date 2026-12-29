"""Testes unitários do Módulo 2.1 — Condutor MT (ABNT NBR 14039:2003)."""

from __future__ import annotations

import math

import pytest

from engcalc.core import Status
from engcalc.mt_conductor import (
    MT_METHODS,
    get_mt_table_bounds,
    load_mt_ampacity_table,
    mt_design_current_a,
    mt_pe_min_section_mm2,
    size_mt_conductor,
)
from ui.presenters import (
    build_mt_conductor_result,
    extract_mt_conductor_metrics,
    get_mt_catalog_entries,
    get_voltage_regime_options,
)


def test_tabela_28_completeness_all_methods() -> None:
    for method in MT_METHODS:
        rows = load_mt_ampacity_table(method=method)
        assert len(rows) == 17
        assert rows[0][0] == 10.0
        assert rows[-1][0] == 1000.0
        amps = [iz for _, iz in rows]
        assert amps == sorted(amps)


def test_mt_sizing_13_8kv_1000kva_method_e() -> None:
    # 1000 kVA em 13,8 kV -> Ib = 41,84 A; 40 °C ar -> FT = 0,91; Ib' = 45,98 A
    ib = mt_design_current_a(1000.0, 13.8)
    assert math.isclose(ib, 41.836976, rel_tol=1e-4)

    res = size_mt_conductor(
        design_current_a=ib,
        line_voltage_kv=13.8,
        method="E",
        insulation="XLPE 90 °C",
        ambient_temp_c=40,
        grouping_factor=1.0,
    )
    m = extract_mt_conductor_metrics(res)
    assert m["section_mm2"] == 10.0
    assert m["iz_tab_a"] == 67.0
    assert m["pe_min_mm2"] == 10.0
    # 6.2.6 curto-circuito e 6.2.3.3 campo radial ficam nao_verificado
    assert res.status == Status.NOT_VERIFIED


def test_mt_sizing_4_16kv_2000kva_method_a() -> None:
    ib = mt_design_current_a(2000.0, 4.16)
    res = build_mt_conductor_result(
        design_current_a=ib,
        line_voltage_kv=4.16,
        method="A",
        insulation="EPR 90 °C",
        ambient_temp_c=30,
        grouping_factor=1.0,
    )
    m = extract_mt_conductor_metrics(res)
    assert m["section_mm2"] == 95.0
    assert m["iz_tab_a"] == 337.0
    assert m["pe_min_mm2"] == 47.5


def test_mt_pvc_prohibited_above_6kv() -> None:
    res = size_mt_conductor(
        design_current_a=50.0,
        line_voltage_kv=13.8,
        method="E",
        insulation="PVC 70 °C",
        ambient_temp_c=30,
    )
    assert res.status == Status.FAIL
    assert any("PROIBIDA" in w for w in res.diagnostic.warnings)


def test_mt_buried_soil_resistivity_correction() -> None:
    res = size_mt_conductor(
        design_current_a=100.0,
        line_voltage_kv=13.8,
        method="H",
        ambient_temp_c=20,
        soil_resistivity_k_m_w=3.0,
    )
    m = extract_mt_conductor_metrics(res)
    assert math.isclose(m["f_comb"], 0.92, rel_tol=1e-6)
    assert m["section_mm2"] == 35.0


def test_mt_pe_min_tabela_44() -> None:
    assert mt_pe_min_section_mm2(10.0) == 10.0
    assert mt_pe_min_section_mm2(16.0) == 16.0
    assert mt_pe_min_section_mm2(25.0) == 16.0
    assert mt_pe_min_section_mm2(35.0) == 16.0
    assert mt_pe_min_section_mm2(95.0) == 47.5


def test_mt_out_of_range_raises_value_error() -> None:
    _, max_s, max_iz = get_mt_table_bounds("F")
    assert max_s == 1000.0
    assert max_iz == 555.0
    with pytest.raises(ValueError):
        size_mt_conductor(design_current_a=900.0, line_voltage_kv=13.8, method="F")


def test_mt_regime_enabled_and_catalog() -> None:
    regimes = {r.key: r for r in get_voltage_regime_options()}
    assert regimes["mt"].available is True
    entries = get_mt_catalog_entries()
    assert any(e.module_id == "2.1" and e.available for e in entries)
