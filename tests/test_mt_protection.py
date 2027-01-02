"""Testes determinísticos do Módulo 2.3 — Proteção e curto-circuito MT."""

from __future__ import annotations

import math

import pytest

from engcalc.core import Status
from engcalc.mt_protection import (
    evaluate_mt_protection,
    get_mt_pe_k_factor,
    mt_adiabatic_max_time_s,
    mt_pe_adiabatic_min_section_mm2,
    mt_protection_rule_5_3_1,
)
from ui.presenters import (
    build_mt_protection_result,
    extract_mt_protection_metrics,
    get_mt_catalog_entries,
)


def test_mt_prot_300kva_boundary_5_3_1() -> None:
    ok_300_fuse, _ = mt_protection_rule_5_3_1(300.0, "chave_fusivel")
    assert ok_300_fuse is True

    ok_3001_fuse, msg = mt_protection_rule_5_3_1(300.1, "chave_fusivel")
    assert ok_3001_fuse is False
    assert "50/51" in msg

    ok_3001_brk, _ = mt_protection_rule_5_3_1(300.1, "disjuntor_50_51")
    assert ok_3001_brk is True


def test_mt_prot_icu_pass_and_fail() -> None:
    res_ok = evaluate_mt_protection(
        substation_kva=500.0, icu_ka=10.0, icc_3f_max_ka=10.0
    )
    assert res_ok.verifications[1].status == Status.PASS

    res_fail = evaluate_mt_protection(
        substation_kva=500.0, icu_ka=9.99, icc_3f_max_ka=10.0
    )
    assert res_fail.verifications[1].status == Status.FAIL
    assert res_fail.status == Status.FAIL


def test_mt_prot_icc_min_2f_sensitivity() -> None:
    # Icc_3F_remoto = 6,0 kA -> Icc_min_2F = 6000 * sqrt(3)/2 = 5196,15 A
    res_pass = evaluate_mt_protection(
        substation_kva=500.0, icc_3f_remote_ka=6.0, i_pickup_a=5190.0
    )
    m = extract_mt_protection_metrics(res_pass)
    assert math.isclose(m["icc_min_2f_ka"], 6.0 * math.sqrt(3.0) / 2.0, rel_tol=1e-9)
    assert res_pass.verifications[2].status == Status.PASS

    res_fail = evaluate_mt_protection(
        substation_kva=500.0, icc_3f_remote_ka=6.0, i_pickup_a=5200.0
    )
    assert res_fail.verifications[2].status == Status.FAIL


def test_mt_prot_phase_k_missing_stays_not_verified() -> None:
    res = evaluate_mt_protection(substation_kva=500.0, k_phase_manufacturer=None)
    phase_v = [v for v in res.verifications if "fase MT" in v.criterion][0]
    assert phase_v.status == Status.NOT_VERIFIED
    assert res.status == Status.NOT_VERIFIED


def test_mt_prot_phase_k_manufacturer_adiabatic() -> None:
    # Icc = 8 kA, t = 0,2 s -> I2t = 1,28e7 A2s; S=35, k=143 -> k2S2 = 2,504e7
    res_ok = build_mt_protection_result(
        substation_kva=500.0,
        icc_3f_max_ka=8.0,
        phase_section_mm2=35.0,
        t_cc_s=0.20,
        k_phase_manufacturer=143.0,
    )
    phase_v = [v for v in res_ok.verifications if "fase MT" in v.criterion][0]
    assert phase_v.status == Status.PASS
    m = extract_mt_protection_metrics(res_ok)
    assert math.isclose(m["i2t_demand_a2s"], 1.28e7, rel_tol=1e-9)
    assert math.isclose(m["k2s2_phase_a2s"], (143.0 * 35.0) ** 2, rel_tol=1e-9)

    res_fail = evaluate_mt_protection(
        substation_kva=500.0,
        icc_3f_max_ka=12.0,
        phase_section_mm2=35.0,
        t_cc_s=0.25,
        k_phase_manufacturer=143.0,
    )
    phase_vf = [v for v in res_fail.verifications if "fase MT" in v.criterion][0]
    assert phase_vf.status == Status.FAIL


def test_mt_prot_pe_tabela_41_all_4_values() -> None:
    assert get_mt_pe_k_factor("Cu", "PVC", separate_pe=True) == 143.0
    assert get_mt_pe_k_factor("Cu", "EPR/XLPE", separate_pe=True) == 176.0
    assert get_mt_pe_k_factor("Al", "PVC", separate_pe=True) == 95.0
    assert get_mt_pe_k_factor("Al", "EPR/XLPE", separate_pe=True) == 116.0


def test_mt_prot_pe_tabela_42_all_4_values() -> None:
    assert get_mt_pe_k_factor("Cu", "PVC", separate_pe=False) == 115.0
    assert get_mt_pe_k_factor("Cu", "EPR/XLPE", separate_pe=False) == 143.0
    assert get_mt_pe_k_factor("Al", "PVC", separate_pe=False) == 76.0
    assert get_mt_pe_k_factor("Al", "EPR/XLPE", separate_pe=False) == 94.0


def test_mt_prot_pe_adiabatic_exact_reversibility() -> None:
    # Icc = 8000 A, t = 0,25 s, k = 176 -> S = 4000 / 176 = 22,7272 mm2
    s_min = mt_pe_adiabatic_min_section_mm2(8000.0, 0.25, 176.0)
    assert math.isclose(s_min, 4000.0 / 176.0, rel_tol=1e-9)
    t_back = mt_adiabatic_max_time_s(s_min, 176.0, 8000.0)
    assert math.isclose(t_back, 0.25, rel_tol=1e-9)


def test_mt_prot_pe_no_tautology_without_installed_section() -> None:
    res_no_pe = evaluate_mt_protection(
        substation_kva=500.0,
        icc_3f_max_ka=8.0,
        t_cc_s=0.25,
        k_phase_manufacturer=143.0,
        pe_section_mm2=None,
    )
    derived_names = {d.name for d in res_no_pe.derived}
    assert "pe_t_max_s" not in derived_names
    pe_v = next(v for v in res_no_pe.verifications if "PE adiabático" in v.criterion)
    assert pe_v.status == Status.NOT_VERIFIED

    res_with_pe = evaluate_mt_protection(
        substation_kva=500.0,
        icc_3f_max_ka=8.0,
        t_cc_s=0.25,
        k_phase_manufacturer=143.0,
        pe_section_mm2=35.0,
    )
    m = extract_mt_protection_metrics(res_with_pe)
    assert m["pe_t_max_s"] > 0.25
    pe_v_ok = next(
        v for v in res_with_pe.verifications if "PE adiabático" in v.criterion
    )
    assert pe_v_ok.status == Status.PASS


def test_mt_prot_pe_above_5s_not_verified() -> None:
    # Usa S_fase = 240 mm² para isolar o limite t <= 5 s do PE (fase atende)
    res = evaluate_mt_protection(
        substation_kva=500.0,
        t_cc_s=5.1,
        phase_section_mm2=240.0,
        k_phase_manufacturer=143.0,
    )
    pe_v = [v for v in res.verifications if "PE adiabático" in v.criterion][0]
    assert pe_v.status == Status.NOT_VERIFIED
    assert res.status == Status.NOT_VERIFIED


def test_mt_prot_invalid_inputs_and_catalog() -> None:
    with pytest.raises(ValueError):
        mt_protection_rule_5_3_1(0.0, "disjuntor_50_51")
    with pytest.raises(ValueError):
        get_mt_pe_k_factor("Fe", "PVC", True)
    with pytest.raises(ValueError):
        evaluate_mt_protection(substation_kva=500.0, t_cc_s=-0.1)
    entries = get_mt_catalog_entries()
    assert any(e.module_id == "2.3" and e.available for e in entries)
