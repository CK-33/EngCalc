"""Camada testável de apresentação, auditoria e orquestração da interface (M08).

Centraliza a tradução de critérios técnicos para português claro, referências
confirmadas da ABNT NBR 5410:2004 (Versão Corrigida 17.03.2008), formatação de
unidades, extração segura de métricas, curva I×t esquemática e exportação de
relatório de auditoria em Markdown.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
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

NBR5410_REF = "ABNT NBR 5410:2004 (Versão Corrigida 17.03.2008)"


@dataclass(frozen=True)
class CatalogEntry:
    """Item exibido na visão geral do catálogo de auditoria."""

    module_id: str
    title: str
    scope: str
    available: bool
    note: str


@dataclass(frozen=True)
class VoltageRegimeOption:
    """Opção do seletor inicial de regime de tensão (BT / MT)."""

    key: str
    label: str
    standard: str
    available: bool
    summary: str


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


def get_voltage_regime_options() -> tuple[VoltageRegimeOption, ...]:
    """Retorna as opções do seletor inicial Baixa / Média Tensão."""

    return (
        VoltageRegimeOption(
            key="bt",
            label="Baixa Tensão (BT)",
            standard=NBR5410_REF,
            available=True,
            summary=(
                "Circuitos de único motor até 1000 V CA: condutor, queda de "
                "tensão, partida estática/dinâmica e proteção."
            ),
        ),
        VoltageRegimeOption(
            key="mt",
            label="Média Tensão (MT)",
            standard="ABNT NBR 14039:2003 (1,0 a 36,2 kV)",
            available=True,
            summary=(
                "Alimentadores e cargas MT: condutor pela Tabela 28 "
                "(Cu XLPE/EPR 90 °C), fatores das Tabelas 32–36 e PE (Tab. 44)."
            ),
        ),
    )


STANDARD_BREAKER_RATINGS_A: tuple[float, ...] = (
    6.0,
    10.0,
    16.0,
    20.0,
    25.0,
    32.0,
    40.0,
    50.0,
    63.0,
    80.0,
    100.0,
    125.0,
    160.0,
    200.0,
    225.0,
    250.0,
    315.0,
    400.0,
    500.0,
    630.0,
    800.0,
    1000.0,
)


def suggest_commercial_breaker_a(ib_a: float) -> float | None:
    """Retorna o menor calibre comercial padronizado >= ib_a."""

    for rating in STANDARD_BREAKER_RATINGS_A:
        if rating >= ib_a - 1e-9:
            return rating
    return None


def get_conductor_table_bounds(
    csv_path: str | Path | None = None,
) -> tuple[float, float, float]:
    """Retorna ``(secao_min_mm2, secao_max_mm2, ampacidade_max_a)``."""

    from engcalc.conductor import DEFAULT_TABLE_PATH, load_ampacity_table

    target = Path(csv_path) if csv_path is not None else DEFAULT_TABLE_PATH
    rows = load_ampacity_table(target)
    min_s = min(s for s, _ in rows)
    max_s = max(s for s, _ in rows)
    max_iz = max(iz for _, iz in rows)
    return (min_s, max_s, max_iz)


def get_nbr5410_warnings(
    module_id: str,
    *,
    section_mm2: float | None = None,
    power_kw: float | None = None,
    use_service_factor: bool = False,
    service_factor: float = 1.0,
    ib_a: float | None = None,
) -> tuple[str, ...]:
    """Retorna ressalvas verificadas da ABNT NBR 5410:2004 aplicáveis à seção."""

    notes: list[str] = []
    if module_id == "1.1":
        if use_service_factor and service_factor > 1.0:
            notes.append(
                f"ABNT NBR 5410:2004, 6.5.1.3.1 Nota 1 (p. 155): Fator de "
                f"Serviço ({format_ptbr_number(service_factor, 2)}) aplicado "
                "à corrente de projeto (Ib = In × FS)."
            )
        else:
            if ib_a is not None and service_factor > 1.0:
                fs_ib = ib_a * service_factor
                example_txt = (
                    f" (no circuito atual: {format_ptbr_number(ib_a, 1)} × "
                    f"{format_ptbr_number(service_factor, 2)} = "
                    f"{format_ptbr_number(fs_ib, 1)} A)"
                )
            else:
                example_txt = ""
            notes.append(
                "ABNT NBR 5410:2004, 6.5.1.3.1 Nota 1 (p. 155): se o Fator de "
                "Serviço (FS) do motor for explorado continuamente, adote "
                f"Ib ≥ In × FS{example_txt}."
            )
    elif module_id == "1.3":
        kw = power_kw if power_kw is not None else 7.5
        if kw > 3.7:
            notes.append(
                f"ABNT NBR 5410:2004, 6.5.1.2.1 Nota (p. 154): partida direta "
                f"de motor > 3,7 kW (5 CV) — caso atual {format_ptbr_number(kw, 1)} "
                "kW — ligada diretamente à rede pública BT exige consultar a "
                "distribuidora local."
            )
    elif module_id == "1.4":
        sec = section_mm2 if section_mm2 is not None else 6.0
        if sec < 10.0:
            notes.append(
                f"ABNT NBR 5410:2004, Tabela 30 Nota 1 (p. 68): o fator "
                f"k = 115 ainda não está normalizado para condutores de pequena "
                f"seção (< 10 mm² — seção atual {format_ptbr_number(sec, 1)} mm²) "
                "nem para curtos superiores a 5 s. O critério I²t ≤ k²S² vale "
                "sob premissa explícita."
            )
    return tuple(notes)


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
            "Tabelas 36, 40, 42, 47 e 58 da ABNT NBR 5410:2004.",
        ),
        CatalogEntry(
            "1.2",
            "Queda de tensão em regime permanente",
            "Baixa tensão",
            True,
            "Limites 6.2.7.1–6.2.7.2 (4% terminal), L_max e crítico L*.",
        ),
        CatalogEntry(
            "1.3",
            "Partida de motor (estática)",
            "Baixa tensão",
            True,
            "6.5.1.3.3 (10%, cos φ = 0,3), Thevenin e comparativo.",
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
            "5.3.4.1, 5.3.5.5, 6.3.4.3.2, Tabela 30 e curva I×t esquemática.",
        ),
        CatalogEntry(
            "2.x",
            "Média tensão (ABNT NBR 14039)",
            "Planejado",
            False,
            "Próxima etapa (v2): ramal e motor único em média tensão.",
        ),
        CatalogEntry(
            "2.m",
            "Múltiplos motores / CCM / QGBT",
            "Planejado",
            False,
            "Pós-MT: barramento compartilhado, demanda e partida simultânea.",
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


def extract_impedance_drop_breakdown(
    line_voltage_v: float,
    locked_rotor_current_a: float,
    cos_phi_start: float,
    scc_mva: float,
    trafo_kva: float,
    trafo_z_pct: float,
    cable_length_m: float,
    cable_r_ohm_km: float,
    cable_x_ohm_km: float,
) -> dict[str, float]:
    """Calcula a queda linear aproximada por trecho (rede, trafo e cabo)."""

    sin_phi = math.sqrt(max(0.0, 1.0 - cos_phi_start**2))
    factor = 100.0 * math.sqrt(3.0) * locked_rotor_current_a / line_voltage_v

    z_net = network_impedance_ohm(line_voltage_v, scc_mva, 0.15)
    z_tr = transformer_impedance_ohm(line_voltage_v, trafo_kva, trafo_z_pct, 0.25)
    z_cab = cable_impedance_ohm(cable_length_m, cable_r_ohm_km, cable_x_ohm_km)

    dv_net = factor * (z_net.r_ohm * cos_phi_start + z_net.x_ohm * sin_phi)
    dv_tr = factor * (z_tr.r_ohm * cos_phi_start + z_tr.x_ohm * sin_phi)
    dv_cab = factor * (z_cab.r_ohm * cos_phi_start + z_cab.x_ohm * sin_phi)
    return {
        "dv_net_pct": dv_net,
        "dv_trafo_pct": dv_tr,
        "dv_cable_pct": dv_cab,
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


def compute_schematic_it_curve(
    i_adj_a: float,
    k_mag: float,
    section_mm2: float,
    k_thermal: float = 115.0,
    clearing_time_s: float = 0.020,
    n_points: int = 120,
) -> dict[str, Any]:
    """Gera curva tempo × corrente (I×t) esquemática didática em log-log.

    NÃO substitui a curva oficial do fabricante do disjuntor-motor.
    """

    i_min = max(1.0, i_adj_a * 1.05)
    i_max = max(i_min * 20.0, i_adj_a * k_mag * 25.0)
    log_min = math.log10(i_min)
    log_max = math.log10(i_max)
    step = (log_max - log_min) / max(1, n_points - 1)
    currents = [10.0 ** (log_min + idx * step) for idx in range(n_points)]

    i_mag = i_adj_a * k_mag
    k2s2 = (k_thermal * section_mm2) ** 2

    t_breaker: list[float] = []
    t_cable: list[float] = []
    for cur in currents:
        if cur >= i_mag:
            tb = clearing_time_s
        else:
            ratio = max(1.05, cur / max(i_adj_a, 0.1))
            tb = min(1000.0, max(clearing_time_s * 1.5, 40.0 / (ratio**2 - 1.0)))
        tc = min(1000.0, max(0.002, k2s2 / (cur**2)))
        t_breaker.append(tb)
        t_cable.append(tc)

    return {
        "currents_a": currents,
        "t_breaker_s": t_breaker,
        "t_cable_s": t_cable,
        "i_mag_a": i_mag,
        "disclaimer": (
            "Curva esquemática didática — não substitui a curva tempo × "
            "corrente oficial do fabricante do disjuntor."
        ),
    }


def render_markdown_audit_report(
    result: CalculationResult,
    section_title: str,
    extra_warnings: tuple[str, ...] = (),
) -> str:
    """Gera relatório de auditoria em Markdown pronto para download."""

    lines: list[str] = [
        f"# Relatório de Auditoria — {section_title}",
        "",
        summarize_verdict_pt(result).replace("**", ""),
        "",
        f"**Referência:** {NBR5410_REF}",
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
    if extra_warnings:
        lines.extend(["", "## Notas críticas da ABNT NBR 5410:2004", ""])
        for note in extra_warnings:
            lines.append(f"- {note}")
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
    service_factor: float = 1.0,
    use_service_factor: bool = False,
) -> CalculationResult:
    """Executa o dimensionamento térmico e seção mínima de condutor (1.1)."""

    eff_ib = ib_a * service_factor if use_service_factor else ib_a
    ib_src = (
        f"WEG W22 11407291 × FS {format_ptbr_number(service_factor, 2)} "
        "(NBR 5410 6.5.1.3.1 Nota 1, p. 155)"
        if use_service_factor and service_factor > 1.0
        else "WEG W22 11407291 / entrada do usuário"
    )
    table = load_ampacity_table()
    return size_conductor(
        design_current=InputValue("Ib", eff_ib, "A", origin_ib, ib_src),
        temp_factor=InputValue(
            "FT",
            ft,
            "adim",
            Origin.STANDARD,
            "ABNT NBR 5410:2004, Tab. 40 (p. 106) / Prysmian",
        ),
        grouping_factor=InputValue(
            "FA",
            fa,
            "adim",
            Origin.STANDARD,
            "ABNT NBR 5410:2004, Tab. 42 Ref. 1 (p. 108) / Prysmian",
        ),
        min_section=InputValue(
            "S_min",
            min_section_mm2,
            "mm²",
            Origin.STANDARD,
            "ABNT NBR 5410:2004, 6.2.6.1.1 / Tab. 47 (p. 113)",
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
            Origin.STANDARD,
            "ABNT NBR 5410:2004, 6.2.7.2 (p. 115) — máx. 4% terminal",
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
            "cos_phi_p",
            cos_phi_start,
            "adim",
            Origin.STANDARD,
            "ABNT NBR 5410:2004, 6.5.1.3.3 Nota 2 (p. 156)",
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
            Origin.STANDARD,
            "ABNT NBR 5410:2004, 6.5.1.3.3 (p. 155–156) — máx. 10%",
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
    k_origin = Origin.ASSUMED if section_mm2 < 10.0 else Origin.STANDARD
    k_src = (
        "ABNT NBR 5410:2004, Tab. 30 (p. 68) — Nota 1: não normalizado < 10 mm²"
        if section_mm2 < 10.0
        else "ABNT NBR 5410:2004, Tab. 30 (p. 68) — Cu PVC 70→160 °C"
    )

    return check_motor_protection(
        design_current=InputValue("Ib", ib_a, "A", Origin.CATALOG, "WEG 11407291"),
        iz_corr_a=InputValue(
            "Iz_corr", iz_corr_a, "A", Origin.STANDARD, "Ampacidade corrigida"
        ),
        cable_section_mm2=InputValue(
            "S", section_mm2, "mm²", Origin.STANDARD, "Cabo selecionado"
        ),
        k_thermal=InputValue("k", 115.0, "A·s^0.5/mm²", k_origin, k_src),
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
                    {"t_s": 0.0, "i_line_a": 130.0},
                    {"t_s": 0.15, "i_line_a": 118.0},
                    {"t_s": 0.30, "i_line_a": 88.0},
                    {"t_s": 0.45, "i_line_a": 15.2},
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
                    {"t_s": 0.0, "i_line_a": 48.0},
                    {"t_s": 0.60, "i_line_a": 41.0},
                    {"t_s": 0.90, "i_line_a": 54.0},
                    {"t_s": 1.10, "i_line_a": 15.2},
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


def extract_curve_points(
    curve_i_of_t: list[dict[str, float]] | tuple[dict[str, float], ...],
) -> tuple[list[float], list[float]]:
    """Extrai `(tempos_s, correntes_a)` de `curve_i_of_t` (MotorLab v1).

    Prioriza `i_line_a` (contrato real do MotorLab) com fallback para `i_a`
    para compatibilidade com payloads sintéticos anteriores.
    """

    ts: list[float] = []
    currents: list[float] = []
    for pt in curve_i_of_t:
        ts.append(float(pt.get("t_s", 0.0)))
        if "i_line_a" in pt:
            currents.append(float(pt["i_line_a"]))
        else:
            currents.append(float(pt.get("i_a", 0.0)))
    return ts, currents


def get_mt_catalog_entries() -> tuple[CatalogEntry, ...]:
    """Lista os módulos disponíveis em média tensão e próximas etapas."""

    return (
        CatalogEntry(
            "2.1",
            "Dimensionamento de condutor (MT)",
            "Média tensão",
            True,
            "Tabela 28 (Cu XLPE/EPR 90 °C), Tab. 32–36, 6.2.3 e Tab. 44.",
        ),
        CatalogEntry(
            "2.2",
            "Queda de tensão MT",
            "Média tensão",
            True,
            "Limite 5% regime (6.2.7.1) e partida por equip. (6.2.7.2).",
        ),
        CatalogEntry(
            "2.3",
            "Proteção e curto-circuito MT",
            "Média tensão",
            True,
            "Regra 300 kVA (5.3.1), Icu, Icc_min, 6.2.6 e PE adiabático.",
        ),
    )


def build_mt_conductor_result(
    design_current_a: float,
    line_voltage_kv: float = 13.8,
    method: str = "E",
    insulation: str = "XLPE 90 °C",
    ambient_temp_c: int = 30,
    grouping_factor: float = 1.0,
    soil_resistivity_k_m_w: float = 2.5,
) -> CalculationResult:
    """Executa o módulo 2.1 (Condutor MT — ABNT NBR 14039:2003)."""

    from engcalc.mt_conductor import size_mt_conductor

    return size_mt_conductor(
        design_current_a=design_current_a,
        line_voltage_kv=line_voltage_kv,
        method=method,
        insulation=insulation,
        ambient_temp_c=ambient_temp_c,
        grouping_factor=grouping_factor,
        soil_resistivity_k_m_w=soil_resistivity_k_m_w,
    )


def extract_mt_conductor_metrics(
    result: CalculationResult,
) -> dict[str, float]:
    """Extrai métricas principais do resultado 2.1 (Condutor MT)."""

    d = _derived_map(result)
    return {
        "section_mm2": d["S_selecionada"],
        "iz_tab_a": d["Iz_tabela"],
        "iz_corr_a": d["Iz_corrigida"],
        "ib_equiv_a": d["Ib_equivalente"],
        "f_comb": d["F_combinado"],
        "margin_a": d["Folga_termica"],
        "pe_min_mm2": d["PE_minimo"],
    }


def build_mt_voltage_drop_result(
    design_current_a: float,
    line_voltage_kv: float = 13.8,
    length_m: float = 500.0,
    r_ohm_km: float = 0.5,
    x_ohm_km: float = 0.12,
    cos_phi: float = 0.85,
    steady_limit_pct: float = 5.0,
    iz_corr_a: float | None = None,
    start_current_a: float | None = None,
    start_cos_phi: float | None = None,
    start_limit_pct: float | None = None,
) -> CalculationResult:
    """Executa o módulo 2.2 (Queda de tensão MT — NBR 14039:2003)."""

    from engcalc.mt_voltage_drop import evaluate_mt_voltage_drop

    return evaluate_mt_voltage_drop(
        design_current_a=design_current_a,
        line_voltage_kv=line_voltage_kv,
        length_m=length_m,
        r_ohm_km=r_ohm_km,
        x_ohm_km=x_ohm_km,
        cos_phi=cos_phi,
        steady_limit_pct=steady_limit_pct,
        iz_corr_a=iz_corr_a,
        start_current_a=start_current_a,
        start_cos_phi=start_cos_phi,
        start_limit_pct=start_limit_pct,
    )


def extract_mt_voltage_drop_metrics(
    result: CalculationResult,
) -> dict[str, float]:
    """Extrai métricas principais do resultado 2.2 (Queda de tensão MT)."""

    d = _derived_map(result)
    out = {
        "kv": d["kv"],
        "delta_v_v": d["delta_v_v"],
        "delta_v_pct": d["delta_v_pct"],
        "l_max_ib_m": d["l_max_ib_m"],
    }
    if "l_star_iz_m" in d:
        out["l_star_iz_m"] = d["l_star_iz_m"]
    if "delta_v_start_pct" in d:
        out["delta_v_start_pct"] = d["delta_v_start_pct"]
    return out


def build_mt_protection_result(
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
) -> CalculationResult:
    """Executa o módulo 2.3 (Proteção e curto-circuito MT — NBR 14039)."""

    from engcalc.mt_protection import evaluate_mt_protection

    return evaluate_mt_protection(
        substation_kva=substation_kva,
        device_type=device_type,
        icu_ka=icu_ka,
        icc_3f_max_ka=icc_3f_max_ka,
        icc_3f_remote_ka=icc_3f_remote_ka,
        i_pickup_a=i_pickup_a,
        phase_section_mm2=phase_section_mm2,
        t_cc_s=t_cc_s,
        k_phase_manufacturer=k_phase_manufacturer,
        pe_material=pe_material,
        pe_insulation=pe_insulation,
        pe_separate=pe_separate,
        icc_min_2f_ka=icc_min_2f_ka,
    )


def extract_mt_protection_metrics(
    result: CalculationResult,
) -> dict[str, float]:
    """Extrai métricas principais do resultado 2.3 (Proteção MT)."""

    d = _derived_map(result)
    out = {
        "icc_min_2f_ka": d["icc_min_2f_ka"],
        "k_pe": d["k_pe"],
        "pe_s_min_mm2": d["pe_s_min_mm2"],
    }
    if "pe_t_max_s" in d:
        out["pe_t_max_s"] = d["pe_t_max_s"]
    if "i2t_demand_a2s" in d:
        out["i2t_demand_a2s"] = d["i2t_demand_a2s"]
        out["k2s2_phase_a2s"] = d["k2s2_phase_a2s"]
        out["t_max_phase_s"] = d["t_max_phase_s"]
    return out
