"""Módulo 1.1 — Dimensionamento de condutor em baixa tensão (M01).

Seleciona a menor seção comercial que atende simultaneamente (lógica AND) à
seção mínima mecânica e à capacidade de condução corrigida, mantendo os fatores
de correção (`FT` e `FA`) e as fontes normativas como entradas explícitas.

Regras adotadas:
- Unidades internas em SI (corrente em A, área em m² na fronteira física; CSV
  armazenado nas unidades comerciais da fonte: mm² e A).
- A corrente corrigida (`Ib_corr = Ib / (FT * FA)`) é explicitada como um
  artifício matemático de decisão; a corrente física do circuito é `Ib`.
- Critérios fora deste módulo (`queda_tensao`, `curto_circuito`, `sobrecarga` e
  `choque_eletrico`) saem registrados como `nao_verificado`.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from engcalc.core import (
    CalculationResult,
    DerivedValue,
    InputValue,
    Origin,
    StandardRef,
    Status,
    Verification,
    consolidate_status,
)

DEFAULT_TABLE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "cabo_bt_prysmian_b1_pvc.csv"
)

DEFAULT_TABLE_STD = StandardRef(
    name="ABNT NBR 5410",
    edition="a confirmar na norma (ref. secundária: 2004 via Prysmian Rev. 9, 2020)",
    item="6.2.5 / Tab. 36 (via Guia Prysmian Tab. 7)",
    source="Guia de dimensionamento de cabos BT, Prysmian Rev. 9 (2020)",
)


def load_ampacity_table(
    csv_path: Path = DEFAULT_TABLE_PATH,
) -> list[tuple[float, float]]:
    """Lê pares `(seção_mm2, ampacidade_A)` de CSV mantendo unidades da fonte."""

    rows: list[tuple[float, float]] = []
    with csv_path.open(encoding="utf-8", newline="") as handle:
        filtered = (
            line
            for line in handle
            if line.strip() and not line.lstrip().startswith("#")
        )
        reader = csv.DictReader(filtered)
        for row in reader:
            section = float(row["section_mm2"])
            ampacity = float(row["ampacity_a"])
            if section <= 0.0 or ampacity <= 0.0:
                raise ValueError("Seção e ampacidade devem ser positivas.")
            rows.append((section, ampacity))

    if not rows:
        raise ValueError(f"Tabela de ampacidade vazia: {csv_path}")

    return sorted(rows, key=lambda item: item[0])


def three_phase_design_current(
    power_w: float,
    line_voltage_v: float,
    efficiency: float,
    power_factor: float,
) -> float:
    """Calcula a corrente trifásica de projeto `Ib` em SI (A)."""

    if power_w <= 0.0:
        raise ValueError("power_w deve ser positivo.")
    if line_voltage_v <= 0.0:
        raise ValueError("line_voltage_v deve ser positivo.")
    if not (0.0 < efficiency <= 1.0):
        raise ValueError("efficiency deve estar em (0, 1].")
    if not (0.0 < power_factor <= 1.0):
        raise ValueError("power_factor deve estar em (0, 1].")

    return power_w / (math.sqrt(3.0) * line_voltage_v * efficiency * power_factor)


def temperature_factor_ideal(
    theta_max_c: float,
    theta_ambient_c: float,
    theta_ref_c: float = 30.0,
) -> float:
    """Calcula `FT = sqrt((theta_max - theta_a) / (theta_max - theta_0))`.

    Usa diferenças de temperatura (equivalentes em °C e K). Rejeita
    `theta_ambient_c >= theta_max_c` para evitar singularidade/raiz negativa.
    """

    if theta_ref_c >= theta_max_c:
        raise ValueError("theta_ref_c deve ser menor que theta_max_c.")
    if theta_ambient_c >= theta_max_c:
        raise ValueError("theta_ambient_c deve ser menor que theta_max_c.")

    return math.sqrt((theta_max_c - theta_ambient_c) / (theta_max_c - theta_ref_c))


def select_conductor_section(
    design_current_a: float,
    ft: float,
    fa: float,
    min_section_mm2: float,
    table: list[tuple[float, float]],
) -> tuple[float, float, float, float]:
    """Retorna `(secao_mm2, iz_tab_a, iz_corr_a, ib_equiv_a)` pelo critério AND.

    Exige `FT > 0` e `FA > 0` para evitar divisão por zero.
    """

    if design_current_a <= 0.0:
        raise ValueError("design_current_a deve ser positivo.")
    if ft <= 0.0:
        raise ValueError("ft deve ser positivo.")
    if fa <= 0.0:
        raise ValueError("fa deve ser positivo.")
    if min_section_mm2 <= 0.0:
        raise ValueError("min_section_mm2 deve ser positivo.")

    combined_factor = ft * fa
    ib_equiv_a = design_current_a / combined_factor

    for section_mm2, iz_tab_a in sorted(table, key=lambda item: item[0]):
        iz_corr_a = iz_tab_a * combined_factor
        meets_min = section_mm2 >= min_section_mm2
        meets_amp = iz_corr_a >= design_current_a
        if meets_min and meets_amp:
            return section_mm2, iz_tab_a, iz_corr_a, ib_equiv_a

    raise ValueError(
        "Nenhuma seção da tabela atende simultaneamente seção mínima e ampacidade."
    )


def size_conductor(
    design_current: InputValue,
    temp_factor: InputValue,
    grouping_factor: InputValue,
    min_section: InputValue,
    table: list[tuple[float, float]] | None = None,
    standard: StandardRef = DEFAULT_TABLE_STD,
    scenario: str = "BT trifásico, regime permanente",
) -> CalculationResult:
    """Dimensiona o condutor (1.1) pelos critérios de seção mínima e ampacidade.

    Os demais critérios da NBR 5410 (queda de tensão, curto-circuito, sobrecarga
    e choque elétrico) são retornados explicitamente como `nao_verificado`.
    """

    ib_a = float(design_current.value)
    ft = float(temp_factor.value)
    fa = float(grouping_factor.value)
    s_min_mm2 = float(min_section.value)

    rows = load_ampacity_table() if table is None else table
    s_mm2, iz_tab_a, iz_corr_a, ib_equiv_a = select_conductor_section(
        design_current_a=ib_a,
        ft=ft,
        fa=fa,
        min_section_mm2=s_min_mm2,
        table=rows,
    )

    s_m2 = s_mm2 * 1.0e-6
    margin_amp_a = iz_corr_a - ib_a
    margin_amp_pct = 100.0 * margin_amp_a / ib_a
    combined_factor = ft * fa

    inputs = (design_current, temp_factor, grouping_factor, min_section)
    derived = (
        DerivedValue(
            name="F_comb",
            value=combined_factor,
            unit="adim",
            formula="FT * FA",
            depends_on=(temp_factor.name, grouping_factor.name),
        ),
        DerivedValue(
            name="I_b_equiv",
            value=ib_equiv_a,
            unit="A",
            formula="Ib / (FT * FA)  [artifício de decisão; não é corrente física]",
            depends_on=(design_current.name, temp_factor.name, grouping_factor.name),
        ),
        DerivedValue(
            name="S_selecionada",
            value=s_mm2,
            unit="mm2",
            formula="menor S da tabela com S >= S_min e Iz_tab*FT*FA >= Ib",
            depends_on=(design_current.name, temp_factor.name, grouping_factor.name),
        ),
        DerivedValue(
            name="S_selecionada_SI",
            value=s_m2,
            unit="m2",
            formula="S_selecionada * 1e-6",
            depends_on=("S_selecionada",),
        ),
        DerivedValue(
            name="I_z_tab",
            value=iz_tab_a,
            unit="A",
            formula="consulta na tabela de ampacidade",
            depends_on=("S_selecionada",),
        ),
        DerivedValue(
            name="I_z_corr",
            value=iz_corr_a,
            unit="A",
            formula="I_z_tab * FT * FA",
            depends_on=("I_z_tab", temp_factor.name, grouping_factor.name),
        ),
    )

    verifications = (
        Verification(
            criterion="secao_minima",
            status=Status.PASS if s_mm2 >= s_min_mm2 else Status.FAIL,
            value=s_mm2,
            unit="mm2",
            standard=StandardRef(
                name=standard.name,
                edition=standard.edition,
                item="6.2.6 (a confirmar na norma)",
                source=min_section.source,
            ),
            lower_limit=s_min_mm2,
            margin=s_mm2 - s_min_mm2,
            assumptions=("Critério mecânico mínimo fornecido pelo usuário.",),
        ),
        Verification(
            criterion="ampacidade",
            status=Status.PASS if iz_corr_a >= ib_a else Status.FAIL,
            value=iz_corr_a,
            unit="A",
            standard=standard,
            lower_limit=ib_a,
            margin=margin_amp_a,
            assumptions=(
                "Grupo homogêneo e regime permanente (fator de carga 100%).",
                "Rca e Rt constantes na faixa de temperatura de operação.",
            ),
            warnings=(
                "I_b_equiv é artifício matemático; a corrente física é Ib.",
                f"Folga de ampacidade: {margin_amp_pct:.1f}% acima de Ib.",
            ),
        ),
        Verification(
            criterion="queda_tensao",
            status=Status.NOT_VERIFIED,
            note="Será verificado no módulo 1.2.",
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
        required_criteria=("secao_minima", "ampacidade"),
    )

    steps = (
        f"1. Corrente física de projeto: Ib = {ib_a:.2f} A.",
        f"2. Fator combinado: F_comb = FT * FA = {ft:.3f} * {fa:.3f} = "
        f"{combined_factor:.4f}.",
        f"3. Corrente corrigida (artifício de decisão): I'_b = Ib / F_comb = "
        f"{ib_equiv_a:.2f} A.",
        f"4. Menor seção com S >= {s_min_mm2:.1f} mm² e Iz_tab >= I'_b: "
        f"S = {s_mm2:.1f} mm² (Iz_tab = {iz_tab_a:.1f} A, "
        f"Iz_corr = {iz_corr_a:.2f} A).",
        f"5. Margem de ampacidade: {margin_amp_a:.2f} A ({margin_amp_pct:.1f}%).",
        "6. Veredito parcial (AND entre seção mínima e ampacidade); demais critérios "
        "mantidos como nao_verificado.",
    )

    hypotheses = (
        "Cobre, isolação PVC 70 °C, método B1, 3 condutores carregados (tabela CSV).",
        "Temperatura de referência theta_0 = 30 °C no ar.",
        "Ausência de harmônicas elevadas (3ª harmônica <= 15%).",
        "Circuitos agrupados homogêneos (mesma seção e corrente).",
    )

    limitations = (
        "Não verifica queda de tensão (1.2), partida (1.3) nem proteção (1.4).",
        "Não cobre proteção contra choques elétricos nem condutor neutro/PE.",
        "Tabela Prysmian Rev. 9 é fonte secundária; confirmar edição da NBR 5410.",
        "A faixa da tabela atual cobre apenas 1,5 a 1000,0 mm².",
    )

    return CalculationResult(
        module_id="1.1",
        problem=(
            "Determinar a menor seção comercial do condutor em BT que atenda à "
            "seção mínima mecânica e à capacidade de condução corrigida."
        ),
        hypotheses=hypotheses,
        standard=standard,
        inputs=inputs,
        derived=derived,
        steps=steps,
        verifications=verifications,
        status=status,
        limitations=limitations,
        scenario=scenario,
    )


def default_weg_w22_7k5_inputs() -> tuple[
    InputValue, InputValue, InputValue, InputValue
]:
    """Entradas do caso base candidato: WEG W22 IR3 7,5 kW (11407291) em 380 V.

    Dados do motor vêm do catálogo oficial WEG (`weg.net/catalog/.../11407291`).
    Os parâmetros do circuito (FT, FA, seção mínima) permanecem marcados como
    `assumida` até que o Italo feche a instalação definitiva.
    """

    ib = InputValue(
        name="Ib",
        value=15.2,
        unit="A",
        origin=Origin.CATALOG,
        source="WEG catálogo oficial produto 11407291 (weg.net, 2026-12-21)",
        conditions="W22 IR3 Premium, 7,5 kW, 4P, 380 V, 60 Hz, cos phi=0,82, eta=91,7%",
    )
    ft = InputValue(
        name="FT",
        value=0.87,
        unit="adim",
        origin=Origin.ASSUMED,
        source="Guia Prysmian Rev. 9 Tab. 11 (a confirmar na NBR 5410)",
        conditions="PVC 70 °C, ambiente 40 °C (circuito ainda assumido)",
    )
    fa = InputValue(
        name="FA",
        value=0.65,
        unit="adim",
        origin=Origin.ASSUMED,
        source="Guia Prysmian Rev. 9 Tab. 13 (a confirmar na NBR 5410)",
        conditions="4 circuitos agrupados em feixe em eletroduto (assumido)",
    )
    s_min = InputValue(
        name="S_min",
        value=2.5,
        unit="mm2",
        origin=Origin.ASSUMED,
        source="Guia Prysmian Rev. 9 Tab. 2 (a confirmar na NBR 5410)",
        conditions="Circuito de força, condutor de cobre",
    )
    return ib, ft, fa, s_min
