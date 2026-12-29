"""Camada testável de apresentação, auditoria e orquestração da interface.

Centraliza a tradução de critérios técnicos para português claro, formatação
de unidades de engenharia, extração segura de métricas e geração de relatório
de auditoria em Markdown — mantendo `app/streamlit_app.py` enxuto e testável.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from engcalc.conductor import load_ampacity_table, size_conductor
from engcalc.core import (
    CalculationResult,
    InputValue,
    Origin,
    Status,
    Verification,
)
from engcalc.motor_start import (
    G_STANDARD,
    Impedance,
    StartingMethodScenario,
    cable_impedance_ohm,
    check_motor_start_static,
    compare_starting_methods,
    network_impedance_ohm,
    transformer_impedance_ohm,
)
from engcalc.motorlab_handoff import (
    EXPECTED_SCHEMA,
    MotorLabHandoff,
    ScenarioCrossCheck,
    evaluate_motorlab_handoff,
    parse_motorlab_handoff,
)
from engcalc.protection import (
    check_motor_protection,
    short_circuit_current_3f_a,
)
from engcalc.voltage_drop import check_voltage_drop


@dataclass(frozen=True)
class CatalogEntry:
    """Item exibido na visão geral do catálogo de auditoria."""

    module_id: str
    title: str
    scope: str
    available: bool
    note: str


STATUS_META: dict[Status, tuple[str, str]] = {
    Status.PASS: ("Atende", "success"),
    Status.PASS_WITH_ASSUMPTIONS: ("Atende sob premissas", "warning"),
    Status.FAIL: ("Não atende", "error"),
    Status.INDETERMINATE_TOLERANCE: ("Indeterminado (tolerância)", "warning"),
    Status.NOT_VERIFIED: ("Não verificado", "info"),
}

ORIGIN_LABELS: dict[Origin, str] = {
    Origin.MEASURED: "Medida",
    Origin.CATALOG: "Catálogo",
    Origin.STANDARD: "Norma",
    Origin.ASSUMED: "Assumida",
}

CRITERION_LABELS: dict[str, str] = {
    "ampacidade": "Ampacidade corrigida (Ib ≤ Iz,corr)",
    "capacidade_conducao": "Ampacidade corrigida (Ib ≤ Iz,corr)",
    "secao_minima": "Seção mínima normativa (S ≥ S_min)",
    "queda_tensao": "Queda de tensão em regime permanente",
    "queda_tensao_regime": "Queda de tensão em regime permanente",
    "queda_tensao_partida": "Queda de tensão na partida",
    "conjugado_partida": "Conjugado disponível na partida",
    "tempo_aceleracao_preliminar": "Tempo preliminar de aceleração",
    "sobrecarga": "Proteção contra sobrecarga (Ib ≤ I_adj ≤ Iz,corr)",
    "imunidade_partida": "Imunidade magnética à partida",
    "sensibilidade_magnetica_fim": "Sensibilidade magnética no fim do cabo",
    "curto_circuito": "Suportabilidade adiabática (I²t ≤ k²S²)",
    "capacidade_interrupcao": "Capacidade de interrupção (Icu ≥ Icc)",
}


def format_status_badge(status: Status) -> tuple[str, str]:
    """Retorna `(rotulo_pt_br, tipo_alerta)` para exibição na interface."""

    return STATUS_META[status]


def humanize_criterion(criterion: str) -> str:
    """Converte chaves internas `snake_case` em rótulos de engenharia."""

    return CRITERION_LABELS.get(criterion, criterion)


def format_ptbr_number(value: float, decimals: int = 2) -> str:
    """Formata número com separador decimal brasileiro (vírgula)."""

    text = f"{value:,.{decimals}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def format_eng_value(value: float | None, unit: str) -> str:
    """Formata grandezas escalares de forma legível, escalando A²·s altos."""

    if value is None:
        return "—"
    if unit == "A²·s" and abs(value) >= 10_000.0:
        return f"{format_ptbr_number(value / 1_000.0, 1)} ×10³ A²·s"
    if unit in {"%", "V", "A", "s", "m", "kA", "mm²", "N·m"}:
        dec = 3 if unit in {"s", "kA"} else 2
        return f"{format_ptbr_number(value, dec)} {unit}"
    return f"{format_ptbr_number(value, 2)} {unit}".strip()


def _format_verification_reason(item: Verification) -> str:
    """Gera explicação direta do porquê cada critério passou ou falhou."""

    if item.status == Status.NOT_VERIFIED:
        return item.note or "Dado ou critério pendente de verificação."
    if item.margin is not None and item.unit:
        m_abs = format_eng_value(abs(item.margin), item.unit)
        if item.status == Status.FAIL:
            return f"Excede o limite em {m_abs}."
        return f"Margem de {m_abs} dentro do limite."
    return item.note or "—"


def summarize_verdict_pt(result: CalculationResult) -> str:
    """Produz frase curta e auditável explicando o veredito da seção."""

    label, _ = format_status_badge(result.status)
    failed = [
        humanize_criterion(v.criterion)
        for v in result.verifications
        if v.status == Status.FAIL
    ]
    pending = [
        humanize_criterion(v.criterion)
        for v in result.verifications
        if v.status == Status.NOT_VERIFIED
    ]
    assumed = [i.name for i in result.inputs if i.origin == Origin.ASSUMED]

    parts = [f"Veredito: **{label}**."]
    if failed:
        parts.append("Falhou em: " + ", ".join(failed) + ".")
    if pending:
        parts.append("Não verificado: " + ", ".join(pending) + ".")
    if not failed and not pending and assumed:
        parts.append(
            f"Há {len(assumed)} entrada(s) marcada(s) como assumida(s) "
            "para revisão com dados finais de projeto."
        )
    if not failed and not pending and not assumed:
        parts.append("Todos os critérios atendidos com dados confirmados.")
    return " ".join(parts)


def get_catalog_entries() -> tuple[CatalogEntry, ...]:
    """Lista as seções disponíveis em baixa tensão e o roteiro futuro."""

    return (
        CatalogEntry(
            "1.1",
            "Dimensionamento de condutor (BT)",
            "Baixa tensão",
            True,
            "Ampacidade corrigida (FT × FA) e seção mínima de força.",
        ),
        CatalogEntry(
            "1.2",
            "Queda de tensão em regime permanente",
            "Baixa tensão",
            True,
            "Queda unitária, comprimento máximo L_max(Ib) e crítico L*.",
        ),
        CatalogEntry(
            "1.3",
            "Partida de motor (estática)",
            "Baixa tensão",
            True,
            "Diagnóstico rede/trafo/cabo e comparação de métodos.",
        ),
        CatalogEntry(
            "1.3d",
            "Importação dinâmica (MotorLab v1)",
            "Baixa tensão",
            True,
            "Validação de JSON dinâmico com salvaguardas de bus_drop e I²t.",
        ),
        CatalogEntry(
            "1.4",
            "Proteção e disjuntor do motor (BT)",
            "Baixa tensão",
            True,
            "Sobrecarga, partida, sensibilidade magnética, I²t e Icu.",
        ),
        CatalogEntry(
            "2.x",
            "Média tensão (ABNT NBR 14039)",
            "Planejado",
            False,
            "Expansão para circuitos de indústrias de médio porte.",
        ),
        CatalogEntry(
            "3.x",
            "Elementos de máquinas",
            "Planejado",
            False,
            "Engrenagem, eixo, rolamento, correia e junta aparafusada.",
        ),
    )


def result_to_verifications_rows(result: CalculationResult) -> list[dict[str, str]]:
    """Converte `result.verifications` em tabela legível com motivo."""

    rows: list[dict[str, str]] = []
    for item in result.verifications:
        label, _ = format_status_badge(item.status)
        val_txt = format_eng_value(item.value, item.unit)
        if item.upper_limit is not None:
            lim_txt = f"≤ {format_eng_value(item.upper_limit, item.unit)}"
        elif item.lower_limit is not None:
            lim_txt = f"≥ {format_eng_value(item.lower_limit, item.unit)}"
        else:
            lim_txt = "—"
        rows.append(
            {
                "Critério": humanize_criterion(item.criterion),
                "Resultado": label,
                "Valor": val_txt,
                "Limite": lim_txt,
                "Motivo": _format_verification_reason(item),
            }
        )
    return rows


def result_to_inputs_rows(result: CalculationResult) -> list[dict[str, str]]:
    """Converte `result.inputs` em tabela de auditoria de origem e fonte."""

    return [
        {
            "Parâmetro": inp.name,
            "Valor": (
                format_ptbr_number(float(inp.value), 3)
                if isinstance(inp.value, (int, float))
                else str(inp.value)
            ),
            "Unidade": inp.unit,
            "Origem": ORIGIN_LABELS[inp.origin],
            "Fonte": inp.source,
        }
        for inp in result.inputs
    ]


def _derived_map(result: CalculationResult) -> dict[str, float]:
    return {d.name: d.value for d in result.derived}


def extract_conductor_metrics(result: CalculationResult) -> dict[str, float]:
    """Extrai métricas seguras da seção 1.1 (corrige chaves reais)."""

    dmap = _derived_map(result)
    return {
        "section_mm2": dmap["S_selecionada"],
        "iz_corr_a": dmap["I_z_corr"],
        "ib_equiv_a": dmap["I_b_equiv"],
        "f_comb": dmap["F_comb"],
    }


def extract_voltage_drop_metrics(result: CalculationResult) -> dict[str, float]:
    """Extrai métricas seguras da seção 1.2."""

    dmap = _derived_map(result)
    return {
        "kv": dmap["queda_unitaria"],
        "delta_v_v": dmap["delta_V"],
        "delta_v_pct": dmap["delta_V_pct"],
        "l_max_ib_m": dmap["L_max_Ib_m"],
        "l_star_iz_m": dmap["L_star_Iz_corr_m"],
    }


def extract_motor_start_metrics(result: CalculationResult) -> dict[str, float]:
    """Extrai métricas seguras da seção 1.3."""

    dmap = _derived_map(result)
    return {
        "dv_exact_pct": dmap["delta_V_exata_pct"],
        "v_terminal_pu": dmap["V_terminal_pu"],
        "ip_eff_a": dmap["Ip_efetiva"],
        "t_est_s": dmap["t_partida_est_s"],
    }


def extract_protection_metrics(result: CalculationResult) -> dict[str, float]:
    """Extrai métricas seguras da seção 1.4."""

    dmap = _derived_map(result)
    return {
        "i2t_demand_a2s": dmap["I2t_demanda"],
        "k2s2_cable_a2s": dmap["k2S2_cabo"],
        "s_min_cc_mm2": dmap["S_min_cc_mm2"],
        "t_max_cable_s": dmap["t_max_cabo_s"],
    }


def render_markdown_audit_report(result: CalculationResult, section_title: str) -> str:
    """Gera relatório de auditoria em Markdown pronto para download."""

    lines: list[str] = [
        f"# Relatório de Auditoria — {section_title}",
        "",
        summarize_verdict_pt(result).replace("**", ""),
        "",
        f"**Referência:** {result.standard.name} ({result.standard.edition})",
        "",
        "## Verificações",
        "",
        "| Critério | Resultado | Valor | Limite | Motivo |",
        "|---|---|---|---|---|",
    ]
    for row in result_to_verifications_rows(result):
        lines.append(
            f"| {row['Critério']} | {row['Resultado']} | {row['Valor']} "
            f"| {row['Limite']} | {row['Motivo']} |"
        )
    lines.extend(
        [
            "",
            "## Origem das entradas e premissas",
            "",
            "| Parâmetro | Valor | Unidade | Origem | Fonte |",
            "|---|---|---|---|---|",
        ]
    )
    for row in result_to_inputs_rows(result):
        lines.append(
            f"| {row['Parâmetro']} | {row['Valor']} | {row['Unidade']} "
            f"| {row['Origem']} | {row['Fonte']} |"
        )
    lines.extend(["", "## Memorial de cálculo", ""])
    for step in result.steps:
        lines.append(f"- {step}")
    lines.extend(["", "## Limitações", ""])
    for lim in result.limitations:
        lines.append(f"- {lim}")
    return "\n".join(lines) + "\n"


def build_conductor_result(
    ib_a: float,
    ft: float,
    fa: float,
    min_section_mm2: float,
    origin_ib: Origin = Origin.CATALOG,
) -> CalculationResult:
    """Executa o dimensionamento térmico e seção mínima de condutor (1.1)."""

    table = load_ampacity_table()
    return size_conductor(
        design_current=InputValue(
            "Ib", ib_a, "A", origin_ib, "WEG W22 11407291 / entrada do usuário"
        ),
        temp_factor=InputValue(
            "FT", ft, "adim", Origin.STANDARD, "Guia Prysmian Rev. 9 (Tab. 11)"
        ),
        grouping_factor=InputValue(
            "FA", fa, "adim", Origin.STANDARD, "Guia Prysmian Rev. 9 (Tab. 13)"
        ),
        min_section=InputValue(
            "S_min",
            min_section_mm2,
            "mm²",
            Origin.STANDARD,
            "ABNT NBR 5410 (a confirmar)",
        ),
        table=table,
        scenario="Dimensionamento BT — seção 1.1",
    )


def build_voltage_drop_result(
    ib_a: float,
    line_voltage_v: float,
    length_m: float,
    cos_phi: float,
    r_ohm_km: float,
    x_ohm_km: float,
    limit_pct: float,
    iz_corr_a: float | None = None,
) -> CalculationResult:
    """Executa o cálculo de queda de tensão em regime permanente (1.2)."""

    return check_voltage_drop(
        design_current=InputValue(
            "Ib", ib_a, "A", Origin.CATALOG, "WEG W22 11407291 / entrada do usuário"
        ),
        line_voltage=InputValue(
            "VL", line_voltage_v, "V", Origin.CATALOG, "Entrada do usuário"
        ),
        length=InputValue("L", length_m, "m", Origin.ASSUMED, "Comprimento informado"),
        power_factor=InputValue(
            "cos_phi", cos_phi, "adim", Origin.CATALOG, "Entrada do usuário"
        ),
        r_ohm_km=InputValue(
            "R_ca", r_ohm_km, "ohm/km", Origin.STANDARD, "Guia Prysmian (Tab. 28)"
        ),
        x_ohm_km=InputValue(
            "X", x_ohm_km, "ohm/km", Origin.STANDARD, "Guia Prysmian (Tab. 28)"
        ),
        drop_limit_pct=InputValue(
            "delta_V_lim",
            limit_pct,
            "%",
            Origin.ASSUMED,
            "ABNT NBR 5410 (a confirmar na norma)",
        ),
        iz_corr_a=iz_corr_a,
        scenario="Queda de tensão BT — seção 1.2",
    )


def build_motor_start_bundle(
    line_voltage_v: float,
    rated_current_a: float,
    locked_rotor_current_a: float,
    cos_phi_start: float,
    scc_mva: float,
    trafo_kva: float,
    trafo_z_pct: float,
    cable_length_m: float,
    cable_r_ohm_km: float,
    cable_x_ohm_km: float,
    drop_limit_pct: float,
    soft_limit_in: float = 3.0,
) -> tuple[CalculationResult, tuple[StartingMethodScenario, ...]]:
    """Executa a análise estática de partida e compara alternativas (1.3)."""

    cn_nm = 4.12 * G_STANDARD
    cp_nm = 2.60 * cn_nm
    c_load_nm = 0.20 * cn_nm

    res = check_motor_start_static(
        line_voltage=InputValue("VL", line_voltage_v, "V", Origin.CATALOG, "WEG"),
        rated_current=InputValue("In", rated_current_a, "A", Origin.CATALOG, "WEG"),
        locked_rotor_current=InputValue(
            "Ip", locked_rotor_current_a, "A", Origin.CATALOG, "WEG"
        ),
        cos_phi_start=InputValue(
            "cos_phi_p", cos_phi_start, "adim", Origin.ASSUMED, "Premissa provisória"
        ),
        scc_mva=InputValue("Scc", scc_mva, "MVA", Origin.ASSUMED, "Premissa da rede"),
        r_x_network=InputValue("R_X_rede", 0.15, "adim", Origin.ASSUMED, "Típico"),
        trafo_kva=InputValue("S_tr", trafo_kva, "kVA", Origin.ASSUMED, "Transformador"),
        trafo_z_pct=InputValue("Z_tr", trafo_z_pct, "%", Origin.ASSUMED, "Trafo"),
        r_x_trafo=InputValue("R_X_tr", 0.25, "adim", Origin.ASSUMED, "Típico"),
        cable_length_m=InputValue("L", cable_length_m, "m", Origin.ASSUMED, "Projeto"),
        cable_r_ohm_km=InputValue(
            "R_ca", cable_r_ohm_km, "ohm/km", Origin.STANDARD, "Guia Prysmian Tab. 28"
        ),
        cable_x_ohm_km=InputValue(
            "X", cable_x_ohm_km, "ohm/km", Origin.STANDARD, "Guia Prysmian Tab. 28"
        ),
        rated_speed_rpm=InputValue("n_n", 1775.0, "rpm", Origin.CATALOG, "WEG"),
        locked_rotor_torque_nm=InputValue("Cp", cp_nm, "N·m", Origin.CATALOG, "WEG"),
        load_start_torque_nm=InputValue(
            "C_carga_partida", c_load_nm, "N·m", Origin.ASSUMED, "Bomba (20% Cn)"
        ),
        motor_inertia_kg_m2=InputValue(
            "J_motor", 0.0563, "kg·m²", Origin.CATALOG, "WEG"
        ),
        load_inertia_kg_m2=InputValue(
            "J_carga", 0.0563, "kg·m²", Origin.ASSUMED, "1× J_motor"
        ),
        locked_rotor_time_hot_s=InputValue(
            "t_rb_quente", 8.0, "s", Origin.CATALOG, "WEG"
        ),
        drop_limit_pct=InputValue(
            "delta_V_part_lim",
            drop_limit_pct,
            "%",
            Origin.ASSUMED,
            "ABNT NBR 5410 (a confirmar na norma)",
        ),
        torque_safety_factor=InputValue(
            "FS_torque", 1.15, "adim", Origin.ASSUMED, "Margem preliminar"
        ),
        scenario="Partida estática — seção 1.3",
    )

    z_net = network_impedance_ohm(line_voltage_v, scc_mva, 0.15)
    z_tr = transformer_impedance_ohm(line_voltage_v, trafo_kva, trafo_z_pct, 0.25)
    z_cab = cable_impedance_ohm(cable_length_m, cable_r_ohm_km, cable_x_ohm_km)
    z_tot = Impedance(
        r_ohm=z_net.r_ohm + z_tr.r_ohm + z_cab.r_ohm,
        x_ohm=z_net.x_ohm + z_tr.x_ohm + z_cab.x_ohm,
    )
    scenarios = compare_starting_methods(
        line_voltage_v=line_voltage_v,
        rated_current_a=rated_current_a,
        locked_rotor_current_a=locked_rotor_current_a,
        cos_phi_start=cos_phi_start,
        total_impedance=z_tot,
        locked_rotor_torque_nm=cp_nm,
        load_start_torque_nm=c_load_nm,
        total_inertia_kg_m2=0.0563 * 2.0,
        rated_speed_rpm=1775.0,
        drop_limit_pct=drop_limit_pct,
        torque_safety_factor=1.15,
        soft_starter_limit_in=soft_limit_in,
    )
    return res, scenarios


def build_protection_result(
    ib_a: float,
    iz_corr_a: float,
    section_mm2: float,
    breaker_adj_a: float,
    magnetic_factor: float,
    breaker_icu_ka: float,
    starting_current_a: float,
    clearing_time_s: float,
    line_voltage_v: float = 380.0,
    scc_mva: float = 10.0,
    trafo_kva: float = 75.0,
    trafo_z_pct: float = 4.0,
    cable_length_m: float = 80.0,
    cable_r_ohm_km: float = 3.69,
    cable_x_ohm_km: float = 0.17,
) -> CalculationResult:
    """Executa a coordenação de proteção e curto adiabático (1.4)."""

    z_net = network_impedance_ohm(line_voltage_v, scc_mva, 0.15)
    z_tr = transformer_impedance_ohm(line_voltage_v, trafo_kva, trafo_z_pct, 0.25)
    z_cab = cable_impedance_ohm(cable_length_m, cable_r_ohm_km, cable_x_ohm_km)
    icc_bus = short_circuit_current_3f_a(
        line_voltage_v, z_net.r_ohm + z_tr.r_ohm, z_net.x_ohm + z_tr.x_ohm
    )
    icc_end = short_circuit_current_3f_a(
        line_voltage_v,
        z_net.r_ohm + z_tr.r_ohm + z_cab.r_ohm,
        z_net.x_ohm + z_tr.x_ohm + z_cab.x_ohm,
    )

    return check_motor_protection(
        design_current=InputValue("Ib", ib_a, "A", Origin.CATALOG, "WEG 11407291"),
        iz_corr_a=InputValue(
            "Iz_corr", iz_corr_a, "A", Origin.STANDARD, "Ampacidade corrigida"
        ),
        cable_section_mm2=InputValue(
            "S", section_mm2, "mm²", Origin.STANDARD, "Cabo selecionado"
        ),
        k_thermal=InputValue(
            "k",
            115.0,
            "A·s^0.5/mm²",
            Origin.ASSUMED,
            "Cu PVC 70 °C (a confirmar na ABNT NBR 5410)",
        ),
        breaker_adj_a=InputValue(
            "I_adj", breaker_adj_a, "A", Origin.ASSUMED, "Ajuste provisório"
        ),
        trip_factor_i2=InputValue(
            "k_i2", 1.20, "adim", Origin.ASSUMED, "Fator genérico (refinar)"
        ),
        magnetic_factor=InputValue(
            "k_mag", magnetic_factor, "adim", Origin.ASSUMED, "Fator genérico"
        ),
        breaker_icu_ka=InputValue(
            "Icu", breaker_icu_ka, "kA", Origin.ASSUMED, "Valor típico BT (refinar)"
        ),
        starting_current_a=InputValue(
            "Ip", starting_current_a, "A", Origin.CATALOG, "WEG 11407291"
        ),
        start_peak_factor=InputValue(
            "k_pico", 1.20, "adim", Origin.ASSUMED, "Margem conservadora"
        ),
        icc_bus_a=InputValue(
            "Icc_bus", icc_bus, "A", Origin.ASSUMED, "Rede + transformador"
        ),
        icc_end_a=InputValue(
            "Icc_fim", icc_end, "A", Origin.ASSUMED, "Rede + transformador + cabo"
        ),
        clearing_time_s=InputValue(
            "t_cc", clearing_time_s, "s", Origin.ASSUMED, "Tempo típico limitador"
        ),
        scenario="Proteção e disjuntor — seção 1.4",
    )


def default_motorlab_sample_json() -> str:
    """Retorna payload de exemplo no schema `motorlab.engcalc_contract.v1`."""

    def _q(val: float, unit: str, origin: str = "simulated", st: str = "ok") -> dict:
        conf = "high" if origin in {"catalog", "declared"} else "medium"
        return {
            "value": val,
            "unit": unit,
            "origin": origin,
            "source": "exemplo-sintetico-motorlab-v1",
            "status": st,
            "confidence": conf,
        }

    payload = {
        "schema": EXPECTED_SCHEMA,
        "motor_id": "11407291",
        "motor_source": "WEG W22 7,5 kW (exemplo sintético v1)",
        "v_line_source_v": _q(380.0, "V", "declared"),
        "freq_hz": _q(60.0, "Hz", "declared"),
        "rated_current_a": _q(15.2, "A", "catalog"),
        "locked_rotor_current_a": _q(142.0, "A", "catalog"),
        "t_locked_cold_s": _q(14.0, "s", "catalog"),
        "t_locked_hot_s": _q(8.0, "s", "catalog"),
        "scenarios": [
            {
                "method_label": "DOL",
                "overall_status": "warning",
                "start_time_s": _q(0.45, "s"),
                "peak_line_current_a": _q(130.0, "A"),
                "max_voltage_drop_pct": _q(11.4, "%", st="warning"),
                "i2t_start_a2s": _q(6500.0, "A2s", st="warning"),
                "rotor_energy_j": _q(4200.0, "J"),
                "i2t_margin_hot_pct": _q(25.0, "%"),
                "max_consecutive_cold_starts": 3,
                "curve_i_of_t": [
                    {"t_s": 0.0, "i_a": 130.0},
                    {"t_s": 0.15, "i_a": 118.0},
                    {"t_s": 0.30, "i_a": 88.0},
                    {"t_s": 0.45, "i_a": 15.2},
                ],
            },
            {
                "method_label": "Y-Δ (80%)",
                "overall_status": "ok",
                "start_time_s": _q(1.10, "s"),
                "peak_line_current_a": _q(48.0, "A"),
                "max_voltage_drop_pct": _q(4.2, "%"),
                "i2t_start_a2s": _q(2100.0, "A2s"),
                "rotor_energy_j": _q(4900.0, "J"),
                "i2t_margin_hot_pct": _q(40.0, "%"),
                "max_consecutive_cold_starts": 2,
                "curve_i_of_t": [
                    {"t_s": 0.0, "i_a": 48.0},
                    {"t_s": 0.60, "i_a": 41.0},
                    {"t_s": 0.90, "i_a": 54.0},
                    {"t_s": 1.10, "i_a": 15.2},
                ],
            },
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def build_motorlab_handoff_bundle(
    payload_json: str,
    selected_method: str | None = None,
    cable_drop_m03_pct: float | None = 6.57,
    cable_k2s2_a2s: float | None = 476_100.0,
    drop_limit_pct: float = 10.0,
) -> tuple[MotorLabHandoff, CalculationResult, tuple[ScenarioCrossCheck, ...]]:
    """Valida JSON dinâmico e cruza com queda no cabo e capacidade I²t."""

    handoff = parse_motorlab_handoff(payload_json)
    res, checks = evaluate_motorlab_handoff(
        handoff,
        selected_method=selected_method,
        cable_drop_m03_pct=cable_drop_m03_pct,
        cable_k2s2_a2s=cable_k2s2_a2s,
        drop_limit_pct=drop_limit_pct,
        scenario_note="Importação dinâmica — seção 1.3d",
    )
    return handoff, res, checks


def handoff_scenarios_to_rows(
    checks: tuple[ScenarioCrossCheck, ...],
) -> list[dict[str, str]]:
    """Converte `ScenarioCrossCheck` em tabela comparativa legível."""

    rows: list[dict[str, str]] = []
    for c in checks:
        w_label, _ = format_status_badge(c.motor_winding_i2t_status)
        rows.append(
            {
                "Método": c.method_label,
                "Status origem": c.motorlab_status,
                "ΔV barram. (%)": (
                    format_ptbr_number(c.dv_bus_pct, 2)
                    if c.dv_bus_pct is not None
                    else "—"
                ),
                "ΔV cabo (%)": (
                    format_ptbr_number(c.dv_cable_m03_pct, 2)
                    if c.dv_cable_m03_pct is not None
                    else "—"
                ),
                "I²t linha (A²·s)": (
                    format_ptbr_number(c.i2t_line_a2s, 0)
                    if c.i2t_line_a2s is not None
                    else "—"
                ),
                "I²t motor (quente)": w_label,
                "Modelo": c.rotor_model_tag,
            }
        )
    return rows


def scenarios_to_rows(
    scenarios: tuple[StartingMethodScenario, ...],
) -> list[dict[str, Any]]:
    """Converte cenários comparativos de partida em linhas enxutas."""

    return [
        {
            "Método": s.method,
            "I efetiva (A)": format_ptbr_number(s.effective_current_a, 1),
            "ΔV exata (%)": format_ptbr_number(s.delta_v_exact_pct, 2),
            "V term. (pu)": format_ptbr_number(s.terminal_voltage_pu, 3),
            "C disp. (N·m)": format_ptbr_number(s.available_torque_nm, 1),
            "C / C_carga": f"{format_ptbr_number(s.torque_margin_ratio, 2)}×",
            "t est. (s)": (
                format_ptbr_number(s.est_accel_time_s, 2)
                if s.est_accel_time_s is not None
                else "—"
            ),
            "Tensão": "OK" if s.voltage_ok else "Excede",
            "Torque": "OK" if s.torque_ok else "Baixo",
        }
        for s in scenarios
    ]
