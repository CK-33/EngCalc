"""Módulo 1.2 — Queda de tensão em regime permanente BT (M02).

Calcula a queda de tensão aproximada pela projeção em fase (`R cos φ + X sen φ`),
o comprimento máximo admissível para a corrente de projeto (`L_max(Ib)`) e,
opcionalmente, o comprimento crítico (`L*(Iz_corr)`) em que a queda atinge o
limite exatamente na ampacidade corrigida.

Distinção explícita (correção da apostila, pág. 6):
- `L_max(Ib)` responde até qual comprimento o circuito atual atende à queda.
- `L*(Iz_corr)` indica a transição de regime entre ampacidade e queda para uma
  seção específica.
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

DEFAULT_VD_STD = StandardRef(
    name="ABNT NBR 5410",
    edition="a confirmar na norma (ref. secundária: 2004 via Prysmian Rev. 9, 2020)",
    item="6.2.7 (limites 4%, 5%, 7% a confirmar na edição vigente)",
    source="Guia de dimensionamento de cabos BT, Prysmian Rev. 9 (2020)",
)


def unit_voltage_drop_v_a_km(
    r_ohm_km: float,
    x_ohm_km: float,
    power_factor: float,
    three_phase: bool = True,
) -> float:
    """Retorna a queda unitária em `V/(A·km)` para circuito trifásico ou monofásico."""

    if r_ohm_km < 0.0:
        raise ValueError("r_ohm_km não pode ser negativo.")
    if x_ohm_km < 0.0:
        raise ValueError("x_ohm_km não pode ser negativo.")
    if r_ohm_km == 0.0 and x_ohm_km == 0.0:
        raise ValueError("Ao menos um entre r_ohm_km e x_ohm_km deve ser positivo.")
    if not (0.0 < power_factor <= 1.0):
        raise ValueError("power_factor deve estar em (0, 1].")

    sin_phi = math.sqrt(max(0.0, 1.0 - power_factor * power_factor))
    factor = math.sqrt(3.0) if three_phase else 2.0
    return factor * (r_ohm_km * power_factor + x_ohm_km * sin_phi)


def compute_voltage_drop(
    line_voltage_v: float,
    current_a: float,
    length_m: float,
    r_ohm_km: float,
    x_ohm_km: float,
    power_factor: float,
    three_phase: bool = True,
) -> tuple[float, float, float]:
    """Calcula `(delta_v_v, delta_v_pct, unit_v_a_km)` convertendo `m -> km`."""

    if line_voltage_v <= 0.0:
        raise ValueError("line_voltage_v deve ser positivo.")
    if current_a <= 0.0:
        raise ValueError("current_a deve ser positivo.")
    if length_m <= 0.0:
        raise ValueError("length_m deve ser positivo.")

    k_v = unit_voltage_drop_v_a_km(r_ohm_km, x_ohm_km, power_factor, three_phase)
    length_km = length_m / 1000.0
    delta_v_v = k_v * current_a * length_km
    delta_v_pct = 100.0 * delta_v_v / line_voltage_v
    return delta_v_v, delta_v_pct, k_v


def max_length_for_drop_m(
    line_voltage_v: float,
    current_a: float,
    limit_pct: float,
    unit_drop_v_a_km: float,
) -> float:
    """Calcula o comprimento máximo em metros para respeitar `limit_pct`."""

    if line_voltage_v <= 0.0:
        raise ValueError("line_voltage_v deve ser positivo.")
    if current_a <= 0.0:
        raise ValueError("current_a deve ser positivo.")
    if limit_pct <= 0.0:
        raise ValueError("limit_pct deve ser positivo.")
    if unit_drop_v_a_km <= 0.0:
        raise ValueError("unit_drop_v_a_km deve ser positivo.")

    delta_v_max = line_voltage_v * (limit_pct / 100.0)
    length_km = delta_v_max / (current_a * unit_drop_v_a_km)
    return length_km * 1000.0


def check_voltage_drop(
    design_current: InputValue,
    line_voltage: InputValue,
    length: InputValue,
    power_factor: InputValue,
    r_ohm_km: InputValue,
    x_ohm_km: InputValue,
    drop_limit_pct: InputValue,
    iz_corr_a: float | None = None,
    three_phase: bool = True,
    standard: StandardRef = DEFAULT_VD_STD,
    scenario: str = "BT trifásico, regime permanente",
) -> CalculationResult:
    """Executa a verificação 1.2 de queda de tensão em regime permanente."""

    i_b = float(design_current.value)
    v_l = float(line_voltage.value)
    length_m = float(length.value)
    cos_phi = float(power_factor.value)
    r_val = float(r_ohm_km.value)
    x_val = float(x_ohm_km.value)
    lim_pct = float(drop_limit_pct.value)

    delta_v_v, delta_v_pct, k_v = compute_voltage_drop(
        line_voltage_v=v_l,
        current_a=i_b,
        length_m=length_m,
        r_ohm_km=r_val,
        x_ohm_km=x_val,
        power_factor=cos_phi,
        three_phase=three_phase,
    )
    l_max_ib = max_length_for_drop_m(v_l, i_b, lim_pct, k_v)

    inputs = (
        design_current,
        line_voltage,
        length,
        power_factor,
        r_ohm_km,
        x_ohm_km,
        drop_limit_pct,
    )
    derived_list = [
        DerivedValue(
            name="queda_unitaria",
            value=k_v,
            unit="V/(A·km)",
            formula="k * (R*cos_phi + X*sen_phi)",
            depends_on=(r_ohm_km.name, x_ohm_km.name, power_factor.name),
        ),
        DerivedValue(
            name="delta_V",
            value=delta_v_v,
            unit="V",
            formula="queda_unitaria * Ib * (L / 1000)",
            depends_on=("queda_unitaria", design_current.name, length.name),
        ),
        DerivedValue(
            name="delta_V_pct",
            value=delta_v_pct,
            unit="%",
            formula="100 * delta_V / VL",
            depends_on=("delta_V", line_voltage.name),
        ),
        DerivedValue(
            name="L_max_Ib_m",
            value=l_max_ib,
            unit="m",
            formula="1000 * (VL * lim/100) / (Ib * queda_unitaria)",
            depends_on=(
                line_voltage.name,
                drop_limit_pct.name,
                design_current.name,
                "queda_unitaria",
            ),
        ),
    ]

    l_star_text = ""
    if iz_corr_a is not None:
        l_star = max_length_for_drop_m(v_l, iz_corr_a, lim_pct, k_v)
        derived_list.append(
            DerivedValue(
                name="L_star_Iz_corr_m",
                value=l_star,
                unit="m",
                formula="1000 * (VL * lim/100) / (Iz_corr * queda_unitaria)",
                depends_on=(line_voltage.name, drop_limit_pct.name, "queda_unitaria"),
            )
        )
        l_star_text = (
            f" Comprimento crítico (usando Iz_corr = {iz_corr_a:.2f} A): "
            f"L* = {l_star:.1f} m."
        )

    margin_pct = lim_pct - delta_v_pct
    vd_status = Status.PASS if delta_v_pct <= lim_pct else Status.FAIL

    verifications = (
        Verification(
            criterion="queda_tensao",
            status=vd_status,
            value=delta_v_pct,
            unit="%",
            standard=standard,
            upper_limit=lim_pct,
            margin=margin_pct,
            assumptions=(
                "Aproximação fasorial em fase (válida para quedas pequenas).",
                "Impedância R e X assumidas constantes na temperatura de operação.",
            ),
            warnings=(
                "Não inclui impedância da rede/transformador nem corrente de partida.",
                f"Margem para o limite: {margin_pct:.2f} p.p.",
            ),
        ),
        Verification(
            criterion="partida_motor",
            status=Status.NOT_VERIFIED,
            note="Será verificado no módulo 1.3.",
        ),
        Verification(
            criterion="curto_circuito",
            status=Status.NOT_VERIFIED,
            note="Será verificado no módulo 1.4.",
        ),
        Verification(
            criterion="sobrecarga",
            status=Status.NOT_VERIFIED,
            note="Será verificado no módulo 1.4.",
        ),
        Verification(
            criterion="choque_eletrico",
            status=Status.NOT_VERIFIED,
            note="Fora do escopo da v1.",
        ),
    )

    status = consolidate_status(
        verifications=verifications,
        inputs=inputs,
        required_criteria=("queda_tensao",),
    )

    bottleneck = "cabo" if vd_status == Status.FAIL else "nenhum"
    alternatives = (
        ("Aumentar a seção do condutor, usar cabos em paralelo ou reduzir L.",)
        if vd_status == Status.FAIL
        else ("Verificar também a queda durante a partida no módulo 1.3.",)
    )
    diagnostic = Diagnostic(
        bottleneck=bottleneck,
        items=(
            DiagnosticItem(
                element="cabo",
                delta_v_pct=delta_v_pct,
                share_pct=100.0,
                note=f"L = {length_m:.1f} m vs. L_max(Ib) = {l_max_ib:.1f} m.",
            ),
        ),
        alternatives=alternatives,
        warnings=("Rede e transformador não são modelados neste módulo (ver 1.3).",),
    )

    steps = (
        f"1. Queda unitária: k_v = {k_v:.3f} V/(A·km) (cos phi = {cos_phi:.3f}).",
        f"2. Queda em {length_m:.1f} m com Ib = {i_b:.2f} A: "
        f"dV = {delta_v_v:.2f} V ({delta_v_pct:.2f}% de {v_l:.0f} V).",
        f"3. Limite adotado: {lim_pct:.2f}% | margem = {margin_pct:.2f} p.p.",
        f"4. Comprimento máximo para Ib: L_max(Ib) = {l_max_ib:.1f} m.{l_star_text}",
        "5. Demais critérios mantidos como nao_verificado.",
    )

    hypotheses = (
        "Circuito equilibrado em regime permanente com corrente senoidal.",
        "Projeção em fase ΔV ≈ ΔV_paralela (erro pequeno para ΔV% < ~10%).",
        "Resistência CA e reatância constantes conforme entrada fornecida.",
    )

    limitations = (
        "Não modela rede a montante nem transformador (tratados no módulo 1.3).",
        "Não substitui verificação de queda dinâmica na partida de motores.",
        "Limites 4%, 5% e 7% vêm de fonte secundária; confirmar na NBR 5410.",
        "Para grandes seções (R < X), dobrar a seção reduz pouco a queda.",
    )

    return CalculationResult(
        module_id="1.2",
        problem=(
            "Calcular a queda de tensão em regime permanente e o comprimento "
            "máximo admissível do circuito alimentador em BT."
        ),
        hypotheses=hypotheses,
        standard=standard,
        inputs=inputs,
        derived=tuple(derived_list),
        steps=steps,
        verifications=verifications,
        status=status,
        limitations=limitations,
        diagnostic=diagnostic,
        scenario=scenario,
    )


def default_weg_w22_7k5_vd_inputs() -> tuple[InputValue, ...]:
    """Entradas para o WEG W22 7,5 kW (11407291) com cabo de referência 6,0 mm².

    Nota: usa `6,0 mm²` porque `R = 3,69 Ω/km` e `X = 0,17 Ω/km` estão conferidos
    no Guia Prysmian Rev. 9 Tab. 28 (via apostila, pág. 13). O `4,0 mm²` escolhido
    em `1.1` precisa de leitura direta de `R` e `X` na tabela antes de ser usado.
    """

    ib = InputValue(
        name="Ib",
        value=15.2,
        unit="A",
        origin=Origin.CATALOG,
        source="WEG catálogo oficial produto 11407291 (weg.net, 2026-12-21)",
    )
    v_l = InputValue(
        name="VL",
        value=380.0,
        unit="V",
        origin=Origin.CATALOG,
        source="WEG catálogo oficial produto 11407291 (weg.net, 2026-12-21)",
    )
    length = InputValue(
        name="L",
        value=80.0,
        unit="m",
        origin=Origin.ASSUMED,
        source="Caso base provisório (a confirmar pelo Italo)",
    )
    cos_phi = InputValue(
        name="cos_phi",
        value=0.82,
        unit="adim",
        origin=Origin.CATALOG,
        source="WEG catálogo oficial produto 11407291 (100% de carga)",
    )
    r_ohm_km = InputValue(
        name="R_ca",
        value=3.69,
        unit="ohm/km",
        origin=Origin.STANDARD,
        source="Guia Prysmian Rev. 9 Tab. 28 (cabo 6 mm², PVC 70 °C)",
        conditions="Cobre, Superastic, 6 mm² (verificado na apostila, pág. 13)",
    )
    x_ohm_km = InputValue(
        name="X",
        value=0.17,
        unit="ohm/km",
        origin=Origin.STANDARD,
        source="Guia Prysmian Rev. 9 Tab. 28 (cabo 6 mm², PVC 70 °C)",
        conditions="Cobre, Superastic, 6 mm² (verificado na apostila, pág. 13)",
    )
    limit = InputValue(
        name="delta_V_lim",
        value=4.0,
        unit="%",
        origin=Origin.ASSUMED,
        source="Guia Prysmian Rev. 9 item 6.2 (a confirmar na NBR 5410)",
        conditions="Limite de circuito terminal (4%)",
    )
    return ib, v_l, length, cos_phi, r_ohm_km, x_ohm_km, limit
