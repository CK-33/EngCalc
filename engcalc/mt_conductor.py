"""Módulo 2.1 — Dimensionamento de condutor em média tensão (M11).

Baseado diretamente na ABNT NBR 14039:2003 (DEZ 2003), de 1,0 kV a 36,2 kV:
- Tabela 25 (p. 30): métodos de referência A a I.
- Tabela 28 (p. 36): ampacidade Cu, XLPE/EPR 90 °C (<= 8,7/15 kV).
- Tabela 32 (p. 40): fatores de correção de temperatura (ar e solo).
- Tabela 33 (p. 40): correção por resistividade térmica do solo (F–I).
- Tabelas 35–36 (p. 41–42): agrupamento em bandeja única (método A).
- 6.2.3.3 / 6.2.3.5 (p. 30): campo radial e proibição de PVC/PE > 3,6/6 kV.
- 6.2.6 (p. 41): curto-circuito sem tabela `k` (exige dado de fabricante).
- Tabela 44 (p. 56): seção mínima do condutor de proteção (PE).
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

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

DEFAULT_MT_TABLE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "cabo_mt_nbr14039_tab28_cu.csv"
)

MT_STD_REF = StandardRef(
    name="ABNT NBR 14039",
    edition="2003 (DEZ 2003)",
    item="6.2.3, 6.2.5, 6.2.6, Tab. 25/28/32/33/44",
    source="nbr_14039_instalacoes_eletricas_media_tensao.pdf",
)

MT_NOMINAL_VOLTAGES_KV: tuple[float, ...] = (3.0, 4.16, 6.0, 13.8, 23.1, 34.5)

MT_METHODS: dict[str, str] = {
    "A": "Ar livre — unipolares encostados/trifólio ou tripolar",
    "B": "Ar livre — unipolares espaçados",
    "C": "Canaleta (configuração C)",
    "D": "Canaleta (configuração D)",
    "E": "Eletroduto ao ar livre",
    "F": "Banco de dutos enterrado (configuração F)",
    "G": "Banco de dutos enterrado (configuração G)",
    "H": "Diretamente enterrado (configuração H)",
    "I": "Diretamente enterrado (configuração I)",
}

MT_BURIED_METHODS: frozenset[str] = frozenset({"F", "G", "H", "I"})

MT_TEMP_CORR_AIR: dict[int, float] = {
    10: 1.15,
    15: 1.12,
    20: 1.08,
    25: 1.04,
    30: 1.00,
    35: 0.96,
    40: 0.91,
    45: 0.87,
    50: 0.82,
    55: 0.76,
    60: 0.71,
    65: 0.65,
    70: 0.58,
    75: 0.50,
    80: 0.41,
}

MT_TEMP_CORR_SOIL: dict[int, float] = {
    10: 1.07,
    15: 1.04,
    20: 1.00,
    25: 0.96,
    30: 0.93,
    35: 0.89,
    40: 0.85,
    45: 0.80,
    50: 0.76,
    55: 0.71,
    60: 0.65,
    65: 0.60,
    70: 0.53,
    75: 0.46,
    80: 0.38,
}

MT_SOIL_RESISTIVITY_FG: dict[float, float] = {
    1.0: 1.25,
    1.5: 1.15,
    2.0: 1.07,
    2.5: 1.00,
    3.0: 0.94,
}

MT_SOIL_RESISTIVITY_HI: dict[float, float] = {
    1.0: 1.46,
    1.5: 1.24,
    2.0: 1.10,
    2.5: 1.00,
    3.0: 0.92,
}

MT_GROUPING_TREFOIL_1TRAY: dict[int, float] = {1: 1.00, 2: 0.98, 3: 0.96}
MT_GROUPING_3CORE_1TRAY: dict[int, float] = {
    1: 1.00,
    2: 0.98,
    3: 0.96,
    6: 0.93,
    9: 0.92,
}


def mt_design_current_a(power_kva: float, line_voltage_kv: float) -> float:
    """Calcula corrente de projeto trifásica em MT: ``S / (sqrt(3) * V_L)``."""

    if power_kva <= 0.0 or line_voltage_kv <= 0.0:
        raise ValueError("Potência (kVA) e tensão de linha (kV) devem ser > 0.")
    return power_kva / (math.sqrt(3.0) * line_voltage_kv)


def mt_pe_min_section_mm2(phase_section_mm2: float) -> float:
    """Seção mínima do condutor de proteção (PE) — NBR 14039, Tabela 44."""

    if phase_section_mm2 <= 0.0:
        raise ValueError("phase_section_mm2 deve ser positivo.")
    if phase_section_mm2 <= 16.0:
        return phase_section_mm2
    if phase_section_mm2 <= 35.0:
        return 16.0
    return phase_section_mm2 / 2.0


def get_mt_temp_factor(method: str, ambient_temp_c: int) -> float:
    """Retorna o fator de correção de temperatura (Tabela 32, EPR/XLPE 90 °C)."""

    table = MT_TEMP_CORR_SOIL if method in MT_BURIED_METHODS else MT_TEMP_CORR_AIR
    if ambient_temp_c not in table:
        kind = "solo" if method in MT_BURIED_METHODS else "ar"
        raise ValueError(f"Temperatura {ambient_temp_c} °C fora da Tabela 32 ({kind}).")
    return table[ambient_temp_c]


def get_mt_soil_resistivity_factor(
    method: str,
    resistivity_k_m_w: float,
) -> float:
    """Retorna fator de resistividade térmica do solo (Tabela 33, p. 40)."""

    if method not in MT_BURIED_METHODS:
        return 1.0
    table = MT_SOIL_RESISTIVITY_FG if method in {"F", "G"} else MT_SOIL_RESISTIVITY_HI
    if resistivity_k_m_w not in table:
        raise ValueError(f"Resistividade {resistivity_k_m_w} K·m/W fora da Tabela 33.")
    return table[resistivity_k_m_w]


def load_mt_ampacity_table(
    method: str = "E",
    csv_path: Path = DEFAULT_MT_TABLE_PATH,
) -> list[tuple[float, float]]:
    """Lê pares ``(secao_mm2, ampacidade_A)`` da Tabela 28 para o método."""

    if method not in MT_METHODS:
        raise ValueError(f"Método de referência inválido: {method}.")
    rows: list[tuple[float, float]] = []
    with csv_path.open(encoding="utf-8", newline="") as handle:
        filtered = (
            line
            for line in handle
            if line.strip() and not line.lstrip().startswith("#")
        )
        reader = csv.DictReader(filtered)
        for row in reader:
            rows.append((float(row["section_mm2"]), float(row[method])))
    return sorted(rows, key=lambda pair: pair[0])


def get_mt_table_bounds(
    method: str = "E",
    csv_path: Path = DEFAULT_MT_TABLE_PATH,
) -> tuple[float, float, float]:
    """Retorna ``(secao_min_mm2, secao_max_mm2, ampacidade_max_a)``."""

    rows = load_mt_ampacity_table(method=method, csv_path=csv_path)
    return (
        min(s for s, _ in rows),
        max(s for s, _ in rows),
        max(iz for _, iz in rows),
    )


def get_mt_cable_restrictions(
    line_voltage_kv: float,
    insulation: str,
) -> tuple[str, ...]:
    """Retorna restrições normativas aplicáveis conforme NBR 14039, 6.2.3."""

    ins_upper = insulation.upper()
    notes: list[str] = []
    if line_voltage_kv > 6.0:
        notes.append(
            "NBR 14039:2003, 6.2.3.3 (p. 30): acima de 3,6/6 kV é obrigatório "
            "cabo com campo elétrico radial (blindagem do condutor e isolação)."
        )
        notes.append(
            "NBR 14039:2003, 6.2.10.6 (p. 46): aterrar a blindagem metálica "
            "em pelo menos uma extremidade."
        )
        if "PVC" in ins_upper or ins_upper == "PE":
            notes.append(
                "NBR 14039:2003, 6.2.3.5 (p. 30): PROIBIDA isolação de PVC, "
                "copolímero cloreto/acetato de vinila ou PE termoplástico "
                "acima de 3,6/6 kV."
            )
    if line_voltage_kv > 15.0:
        notes.append(
            "Aviso de escopo: a Tabela 28 carregada cobre classe <= 8,7/15 kV. "
            "Para 23,1 kV e 34,5 kV confirme a coluna > 8,7/15 kV (p. 36)."
        )
    return tuple(notes)


def size_mt_conductor(
    design_current_a: float,
    line_voltage_kv: float = 13.8,
    method: str = "E",
    insulation: str = "XLPE 90 °C",
    ambient_temp_c: int = 30,
    grouping_factor: float = 1.0,
    soil_resistivity_k_m_w: float = 2.5,
    csv_path: Path = DEFAULT_MT_TABLE_PATH,
    scenario: str = "Dimensionamento MT — seção 2.1",
) -> CalculationResult:
    """Dimensiona condutor trifásico MT (cobre, XLPE/EPR 90 °C, Tab. 28)."""

    if design_current_a <= 0.0:
        raise ValueError("Corrente de projeto Ib deve ser positiva.")
    if line_voltage_kv <= 1.0:
        raise ValueError("Tensão de linha MT deve ser superior a 1,0 kV.")
    if not (0.1 <= grouping_factor <= 1.0):
        raise ValueError("Fator de agrupamento deve estar entre 0,1 e 1,0.")

    ft = get_mt_temp_factor(method, ambient_temp_c)
    fr = get_mt_soil_resistivity_factor(method, soil_resistivity_k_m_w)
    f_comb = ft * grouping_factor * fr
    ib_equiv_a = design_current_a / f_comb

    table = load_mt_ampacity_table(method=method, csv_path=csv_path)
    selected: tuple[float, float] | None = None
    for s_mm2, iz_tab_a in table:
        if iz_tab_a >= ib_equiv_a - 1e-9:
            selected = (s_mm2, iz_tab_a)
            break

    if selected is None:
        raise ValueError(
            "Nenhuma seção da Tabela 28 atende à corrente equivalente "
            f"Ib' = {ib_equiv_a:.2f} A no método {method}."
        )

    s_mm2, iz_tab_a = selected
    iz_corr_a = iz_tab_a * f_comb
    pe_min_mm2 = mt_pe_min_section_mm2(s_mm2)
    margin_a = iz_corr_a - design_current_a

    ins_upper = insulation.upper()
    is_banned_ins = line_voltage_kv > 6.0 and ("PVC" in ins_upper or ins_upper == "PE")

    verifications = (
        Verification(
            criterion="Ampacidade em regime permanente (Ib <= Iz_corr)",
            status=Status.PASS if iz_corr_a >= design_current_a - 1e-9 else Status.FAIL,
            value=iz_corr_a,
            unit="A",
            standard=MT_STD_REF,
            lower_limit=design_current_a,
            note=(
                f"Seção {s_mm2:.0f} mm² (método {method}): "
                f"Iz_corr = {iz_corr_a:.2f} A >= Ib = {design_current_a:.2f} A."
            ),
        ),
        Verification(
            criterion="Isolação permitida para a classe de tensão (6.2.3.5)",
            status=Status.FAIL if is_banned_ins else Status.PASS,
            value=line_voltage_kv,
            unit="kV",
            standard=MT_STD_REF,
            upper_limit=6.0 if is_banned_ins else None,
            note=(
                "PVC/PE proibido acima de 3,6/6 kV (NBR 14039, 6.2.3.5)."
                if is_banned_ins
                else f"Isolação {insulation} admitida para {line_voltage_kv} kV."
            ),
        ),
        Verification(
            criterion="Campo elétrico radial obrigatório (6.2.3.3)",
            status=Status.NOT_VERIFIED if line_voltage_kv > 6.0 else Status.PASS,
            value=None,
            unit="",
            standard=MT_STD_REF,
            note=(
                "Confirmar no catálogo do cabo blindagem de condutor e isolação."
                if line_voltage_kv > 6.0
                else "Tensão <= 6 kV: verificar requisito construtivo NBR 6251."
            ),
        ),
        Verification(
            criterion="Curto-circuito fase/blindagem (6.2.6)",
            status=Status.NOT_VERIFIED,
            value=None,
            unit="A²·s",
            standard=MT_STD_REF,
            note=(
                "NBR 14039 não fornece tabela de k para fase MT; "
                "exige dado do fabricante do cabo."
            ),
        ),
        Verification(
            criterion="Queda de tensão MT (6.2.7.1, <= 5%)",
            status=Status.NOT_VERIFIED,
            value=None,
            unit="%",
            standard=MT_STD_REF,
            upper_limit=5.0,
            note="Verificação prevista no Módulo 2.2.",
        ),
    )

    restrictions = get_mt_cable_restrictions(line_voltage_kv, insulation)
    diagnostic = Diagnostic(
        bottleneck="isolacao" if is_banned_ins else "ampacidade_mt",
        items=(
            DiagnosticItem(
                element=f"Cabo MT {s_mm2:.0f} mm² (método {method})",
                note=(
                    f"Folga térmica = {margin_a:.2f} A "
                    f"(Iz_corr = {iz_corr_a:.2f} A vs Ib = {design_current_a:.2f} A)."
                ),
            ),
        ),
        alternatives=(
            "Aumentar seção nominal na Tabela 28.",
            "Revisar método de instalação (ex.: A/B ou espaçamento).",
            "Adotar condutores em paralelo ou isolação EPR 105 °C.",
        ),
        warnings=restrictions,
    )

    inputs = (
        InputValue(
            "Ib", design_current_a, "A", Origin.ASSUMED, "Parâmetro do circuito MT"
        ),
        InputValue("V_L", line_voltage_kv, "kV", Origin.ASSUMED, "NBR 14039, 4.2.5.2"),
        InputValue(
            "Metodo",
            method,
            "",
            Origin.STANDARD,
            f"Tabela 25: {MT_METHODS[method]}",
        ),
        InputValue(
            "Isolacao",
            insulation,
            "",
            Origin.ASSUMED,
            "Tabela 27 (XLPE/EPR 90 °C ref.)",
        ),
        InputValue(
            "FT", ft, "adim", Origin.STANDARD, f"Tabela 32 ({ambient_temp_c} °C)"
        ),
        InputValue("FA", grouping_factor, "adim", Origin.ASSUMED, "Tabelas 35–38"),
        InputValue(
            "FR",
            fr,
            "adim",
            Origin.STANDARD,
            f"Tabela 33 ({soil_resistivity_k_m_w} K·m/W)",
        ),
    )

    derived = (
        DerivedValue("S_selecionada", s_mm2, "mm²", "Tabela 28, p. 36"),
        DerivedValue("Iz_tabela", iz_tab_a, "A", f"Tabela 28, método {method}"),
        DerivedValue("F_combinado", f_comb, "adim", "FT × FA × FR"),
        DerivedValue("Ib_equivalente", ib_equiv_a, "A", "Ib / (FT × FA × FR)"),
        DerivedValue("Iz_corrigida", iz_corr_a, "A", "Iz_tab × F_comb"),
        DerivedValue("Folga_termica", margin_a, "A", "Iz_corr − Ib"),
        DerivedValue("PE_minimo", pe_min_mm2, "mm²", "Tabela 44, p. 56"),
    )

    steps = (
        f"1. Fator combinado F = FT×FA×FR = {ft:.2f}×{grouping_factor:.2f}"
        f"×{fr:.2f} = {f_comb:.4f}.",
        f"2. Corrente equivalente Ib' = Ib / F = {design_current_a:.2f} / "
        f"{f_comb:.4f} = {ib_equiv_a:.2f} A.",
        f"3. Tabela 28 (método {method}, Cu XLPE/EPR 90 °C): "
        f"{s_mm2:.0f} mm² (Iz_tab = {iz_tab_a:.1f} A).",
        f"4. Ampacidade corrigida Iz_corr = {iz_tab_a:.1f} × {f_comb:.4f} = "
        f"{iz_corr_a:.2f} A (folga = {margin_a:.2f} A).",
        f"5. Condutor de proteção PE mínimo (Tabela 44): {pe_min_mm2:.1f} mm².",
    )

    limitations = (
        "Tabela 28 carregada para condutor de cobre, XLPE/EPR 90 °C, <= 8,7/15 kV.",
        "Curto-circuito de fase/blindagem exige curva/k do fabricante (6.2.6).",
        "Queda de tensão MT (<= 5%) será verificada no Módulo 2.2.",
    )

    return CalculationResult(
        module_id="2.1",
        problem=f"{scenario} ({line_voltage_kv} kV, método {method})",
        hypotheses=(
            "Regime permanente trifásico equilibrado.",
            "Cobre XLPE/EPR 90 °C (condições de referência Tabela 28).",
        ),
        standard=MT_STD_REF,
        inputs=inputs,
        derived=derived,
        steps=steps,
        verifications=verifications,
        status=consolidate_status(verifications, inputs),
        limitations=limitations,
        diagnostic=diagnostic,
    )
