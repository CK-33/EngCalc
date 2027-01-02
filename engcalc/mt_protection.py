"""Módulo 2.3 — Proteção e curto-circuito em média tensão (M13).

Baseado diretamente na ABNT NBR 14039:2003 (DEZ 2003):
- 5.3.1 / 5.3.4.1 (p. 21–22): subestação <= 300 kVA admite disjuntor com relé
  50/51 OU chave + fusível (+ disjuntor geral BT); > 300 kVA exige
  exclusivamente disjuntor com relé 50/51.
- 6.2.6.1–6.2.6.2 (p. 41): sem tabela de `k` para condutores de fase MT —
  exige dado do fabricante do cabo.
- 6.3.3.5.1 (p. 51): capacidade de interrupção Icu >= Icc_max e atuação
  assegurada para Icc_min (falta bifásica remota).
- 6.4.3.1.1 / Tabelas 41–42 (p. 55–56): dimensionamento adiabático do PE
  (`S = sqrt(I²·t) / k`, válido para `t <= 5 s`).
"""

from __future__ import annotations

import math

from engcalc.core import (
    CalculationResult,
    DerivedValue,
    Diagnostic,
    DiagnosticItem,
    InputValue,
    Origin,
    StandardRef,
    Status,
    Verification,
    consolidate_status,
)

MT_PROT_STD_REF = StandardRef(
    name="ABNT NBR 14039",
    edition="2003 (DEZ 2003)",
    item="5.3.1, 6.2.6, 6.3.3.5.1, 6.4.3.1.1, Tab. 41–42",
    source="nbr_14039_instalacoes_eletricas_media_tensao.pdf",
)

# Tabela 41 (p. 55) — Condutor de proteção separado (30 °C inicial)
PE_K_TAB41_SEPARATE: dict[tuple[str, str], float] = {
    ("Cu", "PVC"): 143.0,
    ("Cu", "EPR/XLPE"): 176.0,
    ("Al", "PVC"): 95.0,
    ("Al", "EPR/XLPE"): 116.0,
}

# Tabela 42 (p. 56) — Veia de cabo multipolar
PE_K_TAB42_MULTICORE: dict[tuple[str, str], float] = {
    ("Cu", "PVC"): 115.0,
    ("Cu", "EPR/XLPE"): 143.0,
    ("Al", "PVC"): 76.0,
    ("Al", "EPR/XLPE"): 94.0,
}


def get_mt_pe_k_factor(
    material: str,
    insulation_group: str,
    separate_pe: bool = True,
) -> float:
    """Retorna o fator adiabático `k` do PE (Tabelas 41 ou 42)."""

    table = PE_K_TAB41_SEPARATE if separate_pe else PE_K_TAB42_MULTICORE
    key = (material, insulation_group)
    if key not in table:
        raise ValueError(
            f"Combinação PE inválida: material={material}, isolação={insulation_group}."
        )
    return table[key]


def mt_pe_adiabatic_min_section_mm2(
    i_cc_a: float,
    t_cc_s: float,
    k_factor: float,
) -> float:
    """Seção mínima adiabática do PE: ``sqrt(I^2 * t) / k`` (t <= 5 s)."""

    if i_cc_a <= 0.0 or t_cc_s <= 0.0 or k_factor <= 0.0:
        raise ValueError("i_cc_a, t_cc_s e k_factor devem ser > 0.")
    return math.sqrt(i_cc_a * i_cc_a * t_cc_s) / k_factor


def mt_adiabatic_max_time_s(
    section_mm2: float,
    k_factor: float,
    i_cc_a: float,
) -> float:
    """Tempo máximo adiabático suportável: ``(k * S / Icc)^2``."""

    if section_mm2 <= 0.0 or k_factor <= 0.0 or i_cc_a <= 0.0:
        raise ValueError("section_mm2, k_factor e i_cc_a devem ser > 0.")
    return (k_factor * section_mm2 / i_cc_a) ** 2


def mt_protection_rule_5_3_1(
    substation_kva: float,
    device_type: str,
) -> tuple[bool, str]:
    """Verifica regra dos 300 kVA (ABNT NBR 14039:2003, 5.3.1, p. 21)."""

    if substation_kva <= 0.0:
        raise ValueError("Potência da subestação (kVA) deve ser > 0.")
    is_breaker = device_type == "disjuntor_50_51"
    is_fuse = device_type == "chave_fusivel"
    if not (is_breaker or is_fuse):
        raise ValueError(f"Tipo de dispositivo inválido: {device_type}.")

    if substation_kva <= 300.0:
        return (
            True,
            f"Subestação {substation_kva:.1f} kVA <= 300 kVA: admite "
            "disjuntor 50/51 ou chave + fusível (+ disjuntor geral BT).",
        )
    if is_breaker:
        return (
            True,
            f"Subestação {substation_kva:.1f} kVA > 300 kVA: atendida com "
            "disjuntor e relé 50/51 (fase e neutro quando fornecido).",
        )
    return (
        False,
        f"Subestação {substation_kva:.1f} kVA > 300 kVA: exige "
        "exclusivamente disjuntor com relé 50/51 (5.3.1, p. 21).",
    )


def evaluate_mt_protection(
    substation_kva: float,
    device_type: str = "disjuntor_50_51",
    icu_ka: float = 12.5,
    icc_3f_max_ka: float = 8.0,
    icc_3f_remote_ka: float = 6.0,
    i_pickup_a: float = 500.0,
    phase_section_mm2: float = 35.0,
    t_cc_s: float = 0.20,
    k_phase_manufacturer: float | None = None,
    pe_material: str = "Cu",
    pe_insulation: str = "EPR/XLPE",
    pe_separate: bool = True,
    icc_min_2f_ka: float | None = None,
    pe_section_mm2: float | None = None,
    scenario: str = "Proteção e curto-circuito MT — seção 2.3",
) -> CalculationResult:
    """Executa verificações normativas de proteção e curto-circuito MT."""

    if (
        icu_ka <= 0.0
        or icc_3f_max_ka <= 0.0
        or icc_3f_remote_ka <= 0.0
        or i_pickup_a <= 0.0
        or phase_section_mm2 <= 0.0
        or t_cc_s <= 0.0
    ):
        raise ValueError("Correntes, seção, Icu e tempo devem ser > 0.")

    rule_ok, rule_msg = mt_protection_rule_5_3_1(substation_kva, device_type)
    icu_ok = icu_ka >= icc_3f_max_ka - 1e-9

    # Falta bifásica remota mínima (6.3.3.5.1-c)
    icc_min_assumed = icc_min_2f_ka is None
    eff_icc_min_ka = (
        icc_min_2f_ka
        if icc_min_2f_ka is not None
        else (math.sqrt(3.0) / 2.0) * icc_3f_remote_ka
    )
    eff_icc_min_a = eff_icc_min_ka * 1000.0
    sens_ok = i_pickup_a <= eff_icc_min_a + 1e-9

    # PE adiabático (6.4.3.1.1, Tabelas 41–42)
    k_pe = get_mt_pe_k_factor(pe_material, pe_insulation, pe_separate)
    icc_max_a = icc_3f_max_ka * 1000.0
    pe_adiab_valid = t_cc_s <= 5.0
    pe_s_min_mm2 = mt_pe_adiabatic_min_section_mm2(icc_max_a, t_cc_s, k_pe)
    pe_t_max_s: float | None = None
    if pe_section_mm2 is not None:
        if pe_section_mm2 <= 0.0:
            raise ValueError("pe_section_mm2 deve ser > 0.")
        pe_t_max_s = mt_adiabatic_max_time_s(pe_section_mm2, k_pe, icc_max_a)

    verifications: list[Verification] = [
        Verification(
            criterion="Dispositivo geral por potência (5.3.1, 300 kVA)",
            status=Status.PASS if rule_ok else Status.FAIL,
            value=substation_kva,
            unit="kVA",
            standard=MT_PROT_STD_REF,
            upper_limit=300.0 if device_type == "chave_fusivel" else None,
            note=rule_msg,
        ),
        Verification(
            criterion="Capacidade de interrupção (Icu >= Icc_max)",
            status=Status.PASS if icu_ok else Status.FAIL,
            value=icu_ka,
            unit="kA",
            standard=MT_PROT_STD_REF,
            lower_limit=icc_3f_max_ka,
            note=f"Icu = {icu_ka:.2f} kA vs Icc_max = {icc_3f_max_ka:.2f} kA.",
        ),
        Verification(
            criterion="Sensibilidade à falta mínima bifásica (6.3.3.5.1-c)",
            status=Status.PASS if sens_ok else Status.FAIL,
            value=eff_icc_min_a,
            unit="A",
            standard=MT_PROT_STD_REF,
            lower_limit=i_pickup_a,
            note=(
                f"Icc_min,2F = {eff_icc_min_a:.1f} A vs I_pickup = {i_pickup_a:.1f} A."
            ),
        ),
    ]

    derived: list[DerivedValue] = [
        DerivedValue("icc_min_2f_ka", eff_icc_min_ka, "kA", "0,866×Icc_3F"),
        DerivedValue("k_pe", k_pe, "A·s½/mm²", "Tabela 41/42"),
        DerivedValue("pe_s_min_mm2", pe_s_min_mm2, "mm²", "sqrt(I²·t) / k"),
    ]
    if pe_t_max_s is not None:
        derived.append(DerivedValue("pe_t_max_s", pe_t_max_s, "s", "(k·S_pe / Icc)²"))

    inputs: list[InputValue] = [
        InputValue("S_sub", substation_kva, "kVA", Origin.ASSUMED, "Projeto"),
        InputValue("Icu", icu_ka, "kA", Origin.ASSUMED, "Catálogo do disjuntor"),
        InputValue("Icc_max", icc_3f_max_ka, "kA", Origin.ASSUMED, "Rede MT"),
        InputValue(
            "Icc_min_2F",
            eff_icc_min_ka,
            "kA",
            Origin.ASSUMED if icc_min_assumed else Origin.MEASURED,
            "Estimado (√3/2)·Icc_3F_fim" if icc_min_assumed else "Fornecido",
        ),
        InputValue("I_pickup", i_pickup_a, "A", Origin.ASSUMED, "Ajuste 50/51"),
        InputValue("S_fase", phase_section_mm2, "mm²", Origin.ASSUMED, "2.1"),
        InputValue("t_cc", t_cc_s, "s", Origin.ASSUMED, "Tempo de atuação"),
        InputValue(
            "k_pe_tab",
            k_pe,
            "A·s½/mm²",
            Origin.STANDARD,
            "Tabela 41 (p. 55)" if pe_separate else "Tabela 42 (p. 56)",
        ),
    ]

    warnings: list[str] = []

    # Curto-circuito de fase (6.2.6 — sem tabela de k na NBR 14039)
    if k_phase_manufacturer is None:
        verifications.append(
            Verification(
                criterion="Curto-circuito da fase MT (6.2.6)",
                status=Status.NOT_VERIFIED,
                value=None,
                unit="A²·s",
                standard=MT_PROT_STD_REF,
                note=(
                    "NBR 14039 não traz tabela de k para fase MT; "
                    "informe k do fabricante para verificar I²t <= k²S²."
                ),
            )
        )
        warnings.append(
            "6.2.6 (p. 41): informe o fator k do fabricante do cabo MT para "
            "validar a suportabilidade térmica da fase."
        )
    else:
        if k_phase_manufacturer <= 0.0:
            raise ValueError("k_phase_manufacturer deve ser > 0.")
        i2t_dem = icc_max_a * icc_max_a * t_cc_s
        k2s2_cap = (k_phase_manufacturer * phase_section_mm2) ** 2
        t_max_phase = mt_adiabatic_max_time_s(
            phase_section_mm2, k_phase_manufacturer, icc_max_a
        )
        phase_ok = i2t_dem <= k2s2_cap + 1e-6
        verifications.append(
            Verification(
                criterion="Curto-circuito da fase MT (6.2.6, k fabricante)",
                status=Status.PASS if phase_ok else Status.FAIL,
                value=i2t_dem,
                unit="A²·s",
                standard=MT_PROT_STD_REF,
                upper_limit=k2s2_cap,
                note=(
                    f"I²t = {i2t_dem:.2e} vs k²S² = {k2s2_cap:.2e} A²·s "
                    f"(t_max = {t_max_phase * 1000.0:.1f} ms)."
                ),
            )
        )
        derived.append(DerivedValue("i2t_demand_a2s", i2t_dem, "A²·s", "I²·t"))
        derived.append(DerivedValue("k2s2_phase_a2s", k2s2_cap, "A²·s", "k²S²"))
        derived.append(DerivedValue("t_max_phase_s", t_max_phase, "s", "(k·S / Icc)²"))
        inputs.append(
            InputValue(
                "k_fase_fab",
                k_phase_manufacturer,
                "A·s½/mm²",
                Origin.CATALOG,
                "Catálogo do fabricante (6.2.6)",
            )
        )

    # PE adiabático (t <= 5 s)
    if not pe_adiab_valid:
        verifications.append(
            Verification(
                criterion="PE adiabático (6.4.3.1.1, t <= 5 s)",
                status=Status.NOT_VERIFIED,
                value=t_cc_s,
                unit="s",
                standard=MT_PROT_STD_REF,
                upper_limit=5.0,
                note=(
                    f"Tempo t_cc = {t_cc_s:.2f} s excede o limite adiabático "
                    "de 5,0 s (6.4.3.1.1)."
                ),
            )
        )
        warnings.append(
            "6.4.3.1.1: acima de 5 s o método adiabático simplificado não é "
            "aplicável; considere dissipação térmica com fabricante."
        )
    elif pe_section_mm2 is not None:
        pe_ok = pe_section_mm2 >= pe_s_min_mm2 - 1e-9
        verifications.append(
            Verification(
                criterion="PE adiabático (6.4.3.1.1, t <= 5 s)",
                status=Status.PASS if pe_ok else Status.FAIL,
                value=pe_section_mm2,
                unit="mm²",
                standard=MT_PROT_STD_REF,
                lower_limit=pe_s_min_mm2,
                note=(
                    f"PE instalado = {pe_section_mm2:.2f} mm² vs "
                    f"S_min = {pe_s_min_mm2:.2f} mm² "
                    f"(t_max = {pe_t_max_s:.4f} s, k = {k_pe:.0f})."
                ),
            )
        )
    else:
        verifications.append(
            Verification(
                criterion="PE adiabático (6.4.3.1.1, t <= 5 s)",
                status=Status.NOT_VERIFIED,
                value=pe_s_min_mm2,
                unit="mm²",
                standard=MT_PROT_STD_REF,
                note=(
                    f"S_min calculada = {pe_s_min_mm2:.2f} mm² "
                    f"(k = {k_pe:.0f}, t = {t_cc_s:.3f} s); "
                    "informe pe_section_mm2 instalada para verificar."
                ),
            )
        )
        warnings.append(
            "6.4.3.1.1: informe pe_section_mm2 instalada para verificar "
            "suportabilidade adiabática real do PE."
        )

    steps = (
        f"1. Regra 5.3.1: {rule_msg}",
        f"2. Icu ({icu_ka:.2f} kA) vs Icc_max ({icc_3f_max_ka:.2f} kA).",
        f"3. Icc_min,2F = {eff_icc_min_a:.1f} A vs I_pickup = {i_pickup_a:.1f} A.",
        f"4. PE adiabático (k={k_pe:.0f}): S_min = {pe_s_min_mm2:.2f} mm².",
    )

    inputs_t = tuple(inputs)
    verif_t = tuple(verifications)

    diagnostic = Diagnostic(
        bottleneck="protecao_mt",
        items=(
            DiagnosticItem(
                element="Subestação / Proteção geral MT",
                note=(
                    f"S = {substation_kva:.1f} kVA | Icc_max = "
                    f"{icc_3f_max_ka:.2f} kA | PE_min = {pe_s_min_mm2:.2f} mm²"
                ),
            ),
        ),
        alternatives=(
            "Para > 300 kVA, utilizar disjuntor MT com relé 50/51.",
            "Para digital 50/51: autonomia >= 2 h e fonte dedicada (5.3.4.1).",
            "Obter k de fase e blindagem diretamente do fabricante do cabo.",
        ),
        warnings=tuple(warnings),
    )

    return CalculationResult(
        module_id="2.3",
        problem=f"{scenario} ({substation_kva:.0f} kVA)",
        hypotheses=(
            "Falta trifásica simétrica máxima e bifásica remota mínima.",
            "Regime adiabático válido somente para t <= 5 s.",
        ),
        standard=MT_PROT_STD_REF,
        inputs=inputs_t,
        derived=tuple(derived),
        steps=steps,
        verifications=verif_t,
        status=consolidate_status(verif_t, inputs_t),
        limitations=(
            "Não substitui estudo completo de seletividade/coordenação 50/51.",
            "Blindagem metálica exige verificação própria de fabricante (6.2.6).",
        ),
        diagnostic=diagnostic,
    )
