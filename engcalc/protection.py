"""Módulo 1.4 — Proteção e disjuntor do motor em BT (M04).

Fecha o núcleo elétrico da v1 verificando a coordenação entre motor, cabo
alimentador e dispositivo de proteção em três eixos:
1. Sobrecarga: `Ib <= I_adj <= Iz_corr` e `I2 <= 1,45 * Iz_corr`.
2. Partida e sensibilidade magnética: `k_pico * Ip <= I_mag <= Icc_fim`.
3. Curto-circuito térmico (adiabático): `Icc_bus^2 * t_cc <= k^2 * S^2`
   e capacidade de interrupção `Icc_bus <= Icu`.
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

DEFAULT_PROT_STD = StandardRef(
    name="ABNT NBR 5410",
    edition="a confirmar na norma (ref. secundária: 2004 via apostila)",
    item="5.3.4 / 5.3.5 (sobrecarga, curto-circuito e k=115 a confirmar)",
    source="EngCalc_Apostila_Teoria.pdf (fonte secundária)",
)


def short_circuit_current_3f_a(
    line_voltage_v: float,
    r_ohm: float,
    x_ohm: float,
) -> float:
    """Calcula a corrente de curto-circuito trifásica simétrica em ampères."""

    if line_voltage_v <= 0.0:
        raise ValueError("line_voltage_v deve ser positivo.")
    z_mag = math.hypot(r_ohm, x_ohm)
    if z_mag <= 0.0:
        raise ValueError("A impedância total deve ser positiva.")
    return line_voltage_v / (math.sqrt(3.0) * z_mag)


def adiabatic_max_time_s(
    section_mm2: float,
    k_factor: float,
    i_cc_a: float,
) -> float:
    """Tempo máximo suportável pelo cabo sob regime adiabático `(k*S/Icc)^2`."""

    if section_mm2 <= 0.0 or k_factor <= 0.0 or i_cc_a <= 0.0:
        raise ValueError("section_mm2, k_factor e i_cc_a devem ser positivos.")
    return (k_factor * section_mm2 / i_cc_a) ** 2


def adiabatic_min_section_mm2(
    i_cc_a: float,
    clearing_time_s: float,
    k_factor: float,
) -> float:
    """Seção mínima adiabática do condutor `Icc * sqrt(t) / k` em mm²."""

    if i_cc_a <= 0.0 or clearing_time_s <= 0.0 or k_factor <= 0.0:
        raise ValueError("i_cc_a, clearing_time_s e k_factor devem ser positivos.")
    return i_cc_a * math.sqrt(clearing_time_s) / k_factor


def check_motor_protection(
    design_current: InputValue,
    iz_corr_a: InputValue,
    cable_section_mm2: InputValue,
    k_thermal: InputValue,
    breaker_adj_a: InputValue,
    trip_factor_i2: InputValue,
    magnetic_factor: InputValue,
    breaker_icu_ka: InputValue,
    starting_current_a: InputValue,
    start_peak_factor: InputValue,
    icc_bus_a: InputValue,
    icc_end_a: InputValue,
    clearing_time_s: InputValue,
    standard: StandardRef = DEFAULT_PROT_STD,
    scenario: str = "WEG W22 7,5 kW — disjuntor-motor BT (premissas provisórias)",
) -> CalculationResult:
    """Executa a verificação 1.4 de coordenação térmica e magnética."""

    i_b = float(design_current.value)
    iz_c = float(iz_corr_a.value)
    s_mm2 = float(cable_section_mm2.value)
    k_val = float(k_thermal.value)
    i_adj = float(breaker_adj_a.value)
    k_i2 = float(trip_factor_i2.value)
    k_mag = float(magnetic_factor.value)
    icu_a = float(breaker_icu_ka.value) * 1000.0
    i_p = float(starting_current_a.value)
    k_peak = float(start_peak_factor.value)
    icc_bus = float(icc_bus_a.value)
    icc_end = float(icc_end_a.value)
    t_cc = float(clearing_time_s.value)

    if i_adj <= 0.0 or iz_c <= 0.0:
        raise ValueError("breaker_adj_a e iz_corr_a devem ser positivos.")

    i_2 = k_i2 * i_adj
    i_2_lim = 1.45 * iz_c
    i_mag = k_mag * i_adj
    i_start_guard = k_peak * i_p

    i2t_demand = (icc_bus**2) * t_cc
    k2s2_cap = (k_val * s_mm2) ** 2
    t_max_cable = adiabatic_max_time_s(s_mm2, k_val, icc_bus)
    s_min_cc = adiabatic_min_section_mm2(icc_bus, t_cc, k_val)

    overload_ok = (i_b <= i_adj <= iz_c) and (i_2 <= i_2_lim)
    start_immune_ok = i_mag >= i_start_guard
    mag_sens_ok = icc_end >= i_mag
    thermal_cc_adiabatic_valid = t_cc <= 5.0
    thermal_cc_ok = i2t_demand <= k2s2_cap
    icu_ok = icc_bus <= icu_a

    inputs = (
        design_current,
        iz_corr_a,
        cable_section_mm2,
        k_thermal,
        breaker_adj_a,
        trip_factor_i2,
        magnetic_factor,
        breaker_icu_ka,
        starting_current_a,
        start_peak_factor,
        icc_bus_a,
        icc_end_a,
        clearing_time_s,
    )

    derived = (
        DerivedValue("I2_convencional", i_2, "A", "trip_factor_i2 * I_adj"),
        DerivedValue("limite_145_Iz", i_2_lim, "A", "1.45 * Iz_corr"),
        DerivedValue("I_mag_disparo", i_mag, "A", "magnetic_factor * I_adj"),
        DerivedValue("I_guarda_partida", i_start_guard, "A", "k_pico * Ip"),
        DerivedValue("I2t_demanda", i2t_demand, "A²·s", "Icc_bus^2 * t_cc"),
        DerivedValue("k2S2_cabo", k2s2_cap, "A²·s", "(k * S)^2"),
        DerivedValue("t_max_cabo_s", t_max_cable, "s", "(k * S / Icc_bus)^2"),
        DerivedValue("S_min_cc_mm2", s_min_cc, "mm²", "Icc_bus * sqrt(t_cc) / k"),
    )

    verifications = (
        Verification(
            criterion="sobrecarga",
            status=Status.PASS if overload_ok else Status.FAIL,
            value=i_2,
            unit="A",
            standard=standard,
            upper_limit=i_2_lim,
            margin=i_2_lim - i_2,
            assumptions=(
                "Exige simultaneamente Ib <= I_adj <= Iz_corr e I2 <= 1,45*Iz_corr.",
            ),
            warnings=(
                f"Ajuste I_adj={i_adj:.2f} A entre Ib={i_b:.2f} A "
                f"e Iz_corr={iz_c:.2f} A.",
            ),
        ),
        Verification(
            criterion="imunidade_partida",
            status=Status.PASS if start_immune_ok else Status.FAIL,
            value=i_mag,
            unit="A",
            lower_limit=i_start_guard,
            margin=i_mag - i_start_guard,
            assumptions=(
                "Margem contra atuação magnética indevida no transiente inicial.",
            ),
            warnings=(
                f"Relação I_mag / Ip = {i_mag / i_p:.2f}x (exigido >= {k_peak:.2f}x).",
            ),
        ),
        Verification(
            criterion="sensibilidade_magnetica_fim",
            status=Status.PASS if mag_sens_ok else Status.FAIL,
            value=icc_end,
            unit="A",
            lower_limit=i_mag,
            margin=icc_end - i_mag,
            assumptions=(
                "Curto-circuito trifásico no fim do alimentador deve sensibilizar.",
            ),
            warnings=(f"Relação Icc_fim / I_mag = {icc_end / i_mag:.2f}x.",),
        ),
        Verification(
            criterion="curto_circuito",
            status=(
                (Status.PASS if thermal_cc_ok else Status.FAIL)
                if thermal_cc_adiabatic_valid
                else Status.NOT_VERIFIED
            ),
            value=i2t_demand if thermal_cc_adiabatic_valid else t_cc,
            unit="A²·s" if thermal_cc_adiabatic_valid else "s",
            standard=standard,
            upper_limit=k2s2_cap if thermal_cc_adiabatic_valid else 5.0,
            margin=(
                (k2s2_cap - i2t_demand) if thermal_cc_adiabatic_valid else (5.0 - t_cc)
            ),
            note=(
                ""
                if thermal_cc_adiabatic_valid
                else (
                    f"Tempo t_cc = {t_cc:.3f} s excede o limite adiabático "
                    "de 5,0 s (NBR 5410)."
                )
            ),
            assumptions=("Aquecimento adiabático para t_cc curto (cobre PVC 70 °C).",),
            warnings=(
                f"t_max_cabo={t_max_cable:.4f} s vs. t_cc={t_cc:.4f} s.",
                f"Seção mínima adiabática: S_min_cc={s_min_cc:.2f} mm².",
            ),
        ),
        Verification(
            criterion="capacidade_interrupcao",
            status=Status.PASS if icu_ok else Status.FAIL,
            value=icc_bus / 1000.0,
            unit="kA",
            upper_limit=icu_a / 1000.0,
            margin=(icu_a - icc_bus) / 1000.0,
            assumptions=(
                "Icu do disjuntor avaliada frente ao curto trifásico no barramento.",
            ),
        ),
    )

    required = (
        "sobrecarga",
        "imunidade_partida",
        "sensibilidade_magnetica_fim",
        "curto_circuito",
        "capacidade_interrupcao",
    )
    status = consolidate_status(
        verifications=verifications,
        inputs=inputs,
        required_criteria=required,
    )

    failed = [v.criterion for v in verifications if v.status == Status.FAIL]
    bottleneck = failed[0] if failed else "nenhum"
    diag_items = (
        DiagnosticItem(
            element="termico_sobrecarga",
            delta_v_pct=0.0,
            share_pct=100.0 * (i_2 / i_2_lim),
            note=f"Utilização do limite 1,45·Iz_corr: {100.0 * i_2 / i_2_lim:.1f}%.",
        ),
        DiagnosticItem(
            element="termico_curto",
            delta_v_pct=0.0,
            share_pct=100.0 * (i2t_demand / k2s2_cap),
            note=f"Utilização de k²S² no curto: {100.0 * i2t_demand / k2s2_cap:.1f}%.",
        ),
    )
    alts = (
        ("Revisar ajuste/curva do disjuntor-motor ou seção do cabo.",)
        if failed
        else (
            "Substituir fatores genéricos por curva real de fabricante (ex.: MPW).",
            "Validar coordenação de partida com o modelo dinâmico do MotorLab.",
        )
    )
    diagnostic = Diagnostic(
        bottleneck=bottleneck,
        items=diag_items,
        alternatives=alts,
        warnings=(
            "Premissas provisórias de disjuntor e t_cc: refinar com catálogo real.",
        ),
    )

    steps = (
        f"1. Sobrecarga: Ib={i_b:.2f} A <= I_adj={i_adj:.2f} A <= Iz={iz_c:.2f} A; "
        f"I2={i_2:.2f} A <= {i_2_lim:.2f} A.",
        f"2. Partida: I_mag={i_mag:.1f} A vs. guarda {i_start_guard:.1f} A.",
        f"3. Sensibilidade: Icc_fim={icc_end:.1f} A vs. I_mag={i_mag:.1f} A.",
        f"4. Curto adiabático: I²t={i2t_demand:.0f} A²·s vs. "
        f"k²S²={k2s2_cap:.0f} A²·s (S_min={s_min_cc:.2f} mm²).",
        f"5. Interrupção: Icc_bus={icc_bus / 1000.0:.2f} kA vs. "
        f"Icu={icu_a / 1000.0:.2f} kA.",
    )

    hypotheses = (
        "Modelo adiabático válido para curtos rápidos (tipicamente t_cc <= 5 s).",
        "Curto-circuito trifásico simétrico sem impedância de falta (conservador).",
        "Fatores k_i2, k_mag e t_cc genéricos de disjuntor-motor (provisórios).",
    )

    limitations = (
        "Não modela seletividade com disjuntor geral a montante.",
        "Não verifica energia específica passante real I²t do fabricante.",
        "Não substitui confirmação da edição vigente da ABNT NBR 5410.",
        "Premissas provisórias registradas para refinamento futuro com catálogo real.",
    )

    return CalculationResult(
        module_id="1.4",
        problem=(
            "Verificar coordenação térmica (sobrecarga e curto-circuito) e "
            "magnética (partida e fim de cabo) do disjuntor-motor em BT."
        ),
        hypotheses=hypotheses,
        standard=standard,
        inputs=inputs,
        derived=derived,
        steps=steps,
        verifications=verifications,
        status=status,
        limitations=limitations,
        diagnostic=diagnostic,
        scenario=scenario,
    )


def default_weg_w22_7k5_protection_inputs() -> dict[str, InputValue]:
    """Entradas para o WEG W22 7,5 kW (6,0 mm², 80 m) com premissas explícitas."""

    # Valores consistentes com M03:
    # Z_bus = 0.02082 + j0.08899 -> Icc_bus = 2400.2 A
    # Z_tot = 0.31602 + j0.10259 -> Icc_end = 660.3 A
    icc_bus = short_circuit_current_3f_a(380.0, 0.02082, 0.08899)
    icc_end = short_circuit_current_3f_a(380.0, 0.31602, 0.10259)

    return {
        "design_current": InputValue(
            "Ib", 15.2, "A", Origin.CATALOG, "WEG catálogo oficial 11407291 (weg.net)"
        ),
        "iz_corr_a": InputValue(
            "Iz_corr",
            20.358,
            "A",
            Origin.STANDARD,
            "M01 / Prysmian Rev. 9 (6,0 mm², 40 °C, 4 circuitos)",
        ),
        "cable_section_mm2": InputValue(
            "S", 6.0, "mm²", Origin.STANDARD, "Cabo de referência de M02/M03"
        ),
        "k_thermal": InputValue(
            "k",
            115.0,
            "A·s^0.5/mm²",
            Origin.ASSUMED,
            "Cobre PVC 70 °C (a confirmar na ABNT NBR 5410 vigente)",
        ),
        "breaker_adj_a": InputValue(
            "I_adj",
            15.2,
            "A",
            Origin.ASSUMED,
            "Ajuste térmico igual a In do motor (a refinar com faixa real)",
        ),
        "trip_factor_i2": InputValue(
            "k_i2",
            1.20,
            "adim",
            Origin.ASSUMED,
            "Fator genérico de disparo térmico classe 10 (melhorar com catálogo)",
        ),
        "magnetic_factor": InputValue(
            "k_mag",
            13.0,
            "adim",
            Origin.ASSUMED,
            "Faixa magnética típica de disjuntor-motor (melhorar com catálogo)",
        ),
        "breaker_icu_ka": InputValue(
            "Icu",
            10.0,
            "kA",
            Origin.ASSUMED,
            "Capacidade de interrupção típica BT (melhorar com catálogo)",
        ),
        "starting_current_a": InputValue(
            "Ip", 142.0, "A", Origin.CATALOG, "WEG catálogo oficial 11407291 (weg.net)"
        ),
        "start_peak_factor": InputValue(
            "k_pico",
            1.20,
            "adim",
            Origin.ASSUMED,
            "Margem conservadora sobre Ip nominal (a refinar com curva real)",
        ),
        "icc_bus_a": InputValue(
            "Icc_bus",
            icc_bus,
            "A",
            Origin.ASSUMED,
            "Calculada a partir das premissas rede+trafo de M03",
        ),
        "icc_end_a": InputValue(
            "Icc_fim",
            icc_end,
            "A",
            Origin.ASSUMED,
            "Calculada a partir das premissas rede+trafo+cabo de M03",
        ),
        "clearing_time_s": InputValue(
            "t_cc",
            0.020,
            "s",
            Origin.ASSUMED,
            "Tempo típico de disjuntor limitador (a refinar com curva I²t real)",
        ),
    }
