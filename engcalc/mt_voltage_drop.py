"""Módulo 2.2 — Queda de tensão em média tensão (M12).

Baseado na ABNT NBR 14039:2003 (DEZ 2003), p. 41:
- 6.2.7.1: queda de tensão máxima em regime permanente <= 5% da origem até o
  ponto de utilização.
- 6.2.7.2: durante partida de motor admite-se queda superior desde que atenda
  ao limite específico do equipamento (sem teto fixo de 10%).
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

MT_VD_STD_REF = StandardRef(
    name="ABNT NBR 14039",
    edition="2003 (DEZ 2003)",
    item="6.2.7.1–6.2.7.2 (p. 41)",
    source="nbr_14039_instalacoes_eletricas_media_tensao.pdf",
)


def mt_kv_factor(r_ohm_km: float, x_ohm_km: float, cos_phi: float) -> float:
    """Coeficiente unitário trifásico ``sqrt(3)*(R*cos(phi) + X*sin(phi))``."""

    if r_ohm_km < 0.0 or x_ohm_km < 0.0:
        raise ValueError("R e X (Ω/km) não podem ser negativos.")
    if not (0.0 < cos_phi <= 1.0):
        raise ValueError("Fator de potência (cos φ) deve estar em (0, 1].")
    sin_phi = math.sqrt(max(0.0, 1.0 - cos_phi * cos_phi))
    return math.sqrt(3.0) * (r_ohm_km * cos_phi + x_ohm_km * sin_phi)


def mt_voltage_drop_calc(
    design_current_a: float,
    line_voltage_kv: float,
    length_m: float,
    r_ohm_km: float,
    x_ohm_km: float,
    cos_phi: float,
) -> tuple[float, float, float]:
    """Calcula ``(delta_v_v, delta_v_pct, kv_v_per_a_km)`` em circuito MT."""

    if design_current_a <= 0.0 or line_voltage_kv <= 0.0 or length_m < 0.0:
        raise ValueError("Ib e V_L devem ser > 0 e comprimento >= 0.")
    kv = mt_kv_factor(r_ohm_km, x_ohm_km, cos_phi)
    delta_v_v = kv * design_current_a * (length_m / 1000.0)
    delta_v_pct = 100.0 * delta_v_v / (line_voltage_kv * 1000.0)
    return (delta_v_v, delta_v_pct, kv)


def mt_max_length_for_drop_m(
    line_voltage_kv: float,
    current_a: float,
    limit_pct: float,
    kv: float,
) -> float:
    """Comprimento máximo (m) para atingir exatamente ``limit_pct`` (%)."""

    if line_voltage_kv <= 0.0 or current_a <= 0.0 or limit_pct <= 0.0:
        raise ValueError("V_L, corrente e limite percentual devem ser > 0.")
    if kv <= 0.0:
        raise ValueError("Coeficiente k_v deve ser positivo.")
    v_drop_max = (limit_pct / 100.0) * (line_voltage_kv * 1000.0)
    return (v_drop_max / (kv * current_a)) * 1000.0


def evaluate_mt_voltage_drop(
    design_current_a: float,
    line_voltage_kv: float,
    length_m: float,
    r_ohm_km: float,
    x_ohm_km: float,
    cos_phi: float = 0.85,
    steady_limit_pct: float = 5.0,
    iz_corr_a: float | None = None,
    start_current_a: float | None = None,
    start_cos_phi: float | None = None,
    start_limit_pct: float | None = None,
    scenario: str = "Queda de tensão MT — seção 2.2",
) -> CalculationResult:
    """Avalia queda de tensão em MT (regime 6.2.7.1 e partida 6.2.7.2)."""

    if steady_limit_pct <= 0.0:
        raise ValueError("Limite de queda em regime deve ser > 0.")

    dv_v, dv_pct, kv = mt_voltage_drop_calc(
        design_current_a=design_current_a,
        line_voltage_kv=line_voltage_kv,
        length_m=length_m,
        r_ohm_km=r_ohm_km,
        x_ohm_km=x_ohm_km,
        cos_phi=cos_phi,
    )
    l_max_ib = (
        mt_max_length_for_drop_m(
            line_voltage_kv, design_current_a, steady_limit_pct, kv
        )
        if kv > 0.0
        else 0.0
    )
    l_star_iz: float | None = None
    if iz_corr_a is not None and iz_corr_a > 0.0 and kv > 0.0:
        l_star_iz = mt_max_length_for_drop_m(
            line_voltage_kv, iz_corr_a, steady_limit_pct, kv
        )

    verifications: list[Verification] = [
        Verification(
            criterion="Queda em regime permanente (6.2.7.1)",
            status=Status.PASS if dv_pct <= steady_limit_pct else Status.FAIL,
            value=dv_pct,
            unit="%",
            standard=MT_VD_STD_REF,
            upper_limit=steady_limit_pct,
            note=(
                f"ΔV = {dv_pct:.3f}% ({dv_v:.1f} V) vs limite {steady_limit_pct:.2f}%."
            ),
        )
    ]

    derived: list[DerivedValue] = [
        DerivedValue("kv", kv, "V/(A·km)", "sqrt(3)*(R*cos φ + X*sen φ)"),
        DerivedValue("delta_v_v", dv_v, "V", "kv * Ib * L/1000"),
        DerivedValue("delta_v_pct", dv_pct, "%", "100 * ΔV / (V_kV * 1000)"),
        DerivedValue("l_max_ib_m", l_max_ib, "m", "L para ΔV = limite com Ib"),
    ]
    if l_star_iz is not None:
        derived.append(
            DerivedValue(
                "l_star_iz_m",
                l_star_iz,
                "m",
                "L crítico para ΔV = limite com Iz_corr",
            )
        )

    steps: list[str] = [
        f"1. Coeficiente k_v = {kv:.4f} V/(A·km) (cos φ = {cos_phi:.2f}).",
        f"2. Queda absoluta ΔV = {dv_v:.2f} V em {length_m:.1f} m.",
        f"3. Queda percentual ΔV% = {dv_pct:.3f}% "
        f"(limite 6.2.7.1 = {steady_limit_pct:.2f}%).",
        f"4. Comprimento máximo L_max(Ib) = {l_max_ib:.1f} m.",
    ]

    inputs: list[InputValue] = [
        InputValue("Ib", design_current_a, "A", Origin.ASSUMED, "Alimentador MT"),
        InputValue("V_L", line_voltage_kv, "kV", Origin.ASSUMED, "4.2.5.2"),
        InputValue("L", length_m, "m", Origin.ASSUMED, "Traçado do alimentador"),
        InputValue("R_ca", r_ohm_km, "Ω/km", Origin.ASSUMED, "Catálogo do cabo"),
        InputValue("X", x_ohm_km, "Ω/km", Origin.ASSUMED, "Catálogo do cabo"),
        InputValue("cos_phi", cos_phi, "adim", Origin.ASSUMED, "Carga MT"),
        InputValue(
            "lim_regime",
            steady_limit_pct,
            "%",
            Origin.STANDARD,
            "NBR 14039:2003, 6.2.7.1 (p. 41)",
        ),
    ]

    warnings: list[str] = []
    has_start = (
        start_current_a is not None
        and start_cos_phi is not None
        and start_limit_pct is not None
    )
    if has_start:
        dv_st_v, dv_st_pct, kv_st = mt_voltage_drop_calc(
            design_current_a=float(start_current_a),
            line_voltage_kv=line_voltage_kv,
            length_m=length_m,
            r_ohm_km=r_ohm_km,
            x_ohm_km=x_ohm_km,
            cos_phi=float(start_cos_phi),
        )
        lim_st = float(start_limit_pct)
        verifications.append(
            Verification(
                criterion="Queda na partida MT (6.2.7.2, limite do equip.)",
                status=Status.PASS if dv_st_pct <= lim_st else Status.FAIL,
                value=dv_st_pct,
                unit="%",
                standard=MT_VD_STD_REF,
                upper_limit=lim_st,
                note=(
                    f"ΔV_part = {dv_st_pct:.3f}% ({dv_st_v:.1f} V) vs "
                    f"limite do equipamento {lim_st:.2f}%."
                ),
            )
        )
        derived.append(DerivedValue("delta_v_start_pct", dv_st_pct, "%", "Partida MT"))
        derived.append(DerivedValue("kv_start", kv_st, "V/(A·km)", "k_v na partida"))
        inputs.append(
            InputValue(
                "lim_partida_eq",
                lim_st,
                "%",
                Origin.ASSUMED,
                "6.2.7.2 (limite do equipamento — sem teto fixo de 10%)",
            )
        )
        steps.append(
            f"5. Partida MT: ΔV_part = {dv_st_pct:.3f}% "
            f"(limite do equipamento = {lim_st:.2f}%)."
        )
    else:
        verifications.append(
            Verification(
                criterion="Queda na partida MT (6.2.7.2)",
                status=Status.NOT_VERIFIED,
                value=None,
                unit="%",
                standard=MT_VD_STD_REF,
                note=(
                    "NBR 14039:2003, 6.2.7.2 não fixa teto de 10%: informe "
                    "Ip, cos φ_part e limite do equipamento para verificar."
                ),
            )
        )
        warnings.append(
            "6.2.7.2 (p. 41): sem teto fixo de 10% para partida em MT — "
            "informe dados de partida e limite do equipamento quando aplicável."
        )

    diagnostic = Diagnostic(
        bottleneck="queda_tensao_mt" if dv_pct > steady_limit_pct else "nenhum",
        items=(
            DiagnosticItem(
                element=f"Trecho MT ({length_m:.0f} m)",
                delta_v_pct=dv_pct,
                share_pct=100.0,
                note=(
                    f"ΔV = {dv_pct:.3f}% | L_max(Ib) = {l_max_ib:.1f} m"
                    + (
                        f" | L*(Iz) = {l_star_iz:.1f} m"
                        if l_star_iz is not None
                        else ""
                    )
                ),
            ),
        ),
        alternatives=(
            "Aumentar seção do cabo MT (reduz R_ca).",
            "Reduzir comprimento do trecho ou elevar classe de tensão.",
            "Avaliar correção do fator de potência da carga.",
        ),
        warnings=tuple(warnings),
    )

    inputs_t = tuple(inputs)
    verif_t = tuple(verifications)

    return CalculationResult(
        module_id="2.2",
        problem=f"{scenario} ({line_voltage_kv} kV, {length_m:.0f} m)",
        hypotheses=(
            "Aproximação fasorial em fase trifásica equilibrada.",
            "R_ca e X informados pelo usuário conforme catálogo do cabo MT.",
        ),
        standard=MT_VD_STD_REF,
        inputs=inputs_t,
        derived=tuple(derived),
        steps=tuple(steps),
        verifications=verif_t,
        status=consolidate_status(verif_t, inputs_t),
        limitations=(
            "Sem impedância de transformador/rede a montante neste módulo.",
            "A partida MT depende do limite do equipamento (6.2.7.2).",
        ),
        diagnostic=diagnostic,
    )
