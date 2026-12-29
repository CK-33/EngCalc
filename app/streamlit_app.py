"""Interface Streamlit do EngCalc — Auditoria de Circuitos Elétricos BT.

Separa apresentação (`app/`), guias por seção (`ui/guides.py`), formatação e
auditoria testável (`ui/presenters.py`) e cálculos puros (`engcalc/`).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from engcalc.core import CalculationResult
from engcalc.voltage_drop import max_length_for_drop_m
from ui.guides import get_section_guide
from ui.presenters import (
    build_conductor_result,
    build_motor_start_bundle,
    build_motorlab_handoff_bundle,
    build_protection_result,
    build_voltage_drop_result,
    default_motorlab_sample_json,
    extract_conductor_metrics,
    extract_motor_start_metrics,
    extract_protection_metrics,
    extract_voltage_drop_metrics,
    format_eng_value,
    format_ptbr_number,
    format_status_badge,
    get_catalog_entries,
    handoff_scenarios_to_rows,
    render_markdown_audit_report,
    result_to_inputs_rows,
    result_to_verifications_rows,
    scenarios_to_rows,
    summarize_verdict_pt,
)

_DARK_TEXT = "#E8EAED"
_DARK_MUTED = "#A8B0BC"
_DARK_GRID = "#343A46"
_ACCENT_BLUE = "#5B8DEF"
_ACCENT_GREEN = "#38A169"
_ACCENT_RED = "#E05252"
_ACCENT_TERRA = "#DD6B20"


def _make_dark_figure(figsize: tuple[float, float]) -> tuple[Any, Any]:
    """Cria figura Matplotlib integrada ao tema escuro (lazy import)."""

    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=figsize)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("#1D2026")
    for spine in ax.spines.values():
        spine.set_color(_DARK_GRID)
    ax.tick_params(colors=_DARK_MUTED, labelsize=8.5)
    ax.xaxis.label.set_color(_DARK_TEXT)
    ax.yaxis.label.set_color(_DARK_TEXT)
    ax.title.set_color(_DARK_TEXT)
    ax.grid(alpha=0.35, color=_DARK_GRID, linestyle="-", linewidth=0.7)
    return fig, ax


def _render_verdict_banner(result: CalculationResult) -> None:
    _, kind = format_status_badge(result.status)
    text = summarize_verdict_pt(result)
    if kind == "success":
        st.success(text)
    elif kind == "warning":
        st.warning(text)
    elif kind == "error":
        st.error(text)
    else:
        st.info(text)


def _render_audit_tab(
    result: CalculationResult, section_title: str, file_slug: str
) -> None:
    st.subheader("Verificações técnicas")
    st.dataframe(
        result_to_verifications_rows(result),
        use_container_width=True,
        hide_index=True,
    )

    st.subheader("Origem das entradas e premissas")
    st.dataframe(
        result_to_inputs_rows(result),
        use_container_width=True,
        hide_index=True,
    )

    if result.diagnostic is not None:
        st.subheader("Diagnóstico")
        st.write(f"**Ponto de atenção principal:** `{result.diagnostic.bottleneck}`")
        for warn in result.diagnostic.warnings:
            st.warning(warn)
        for alt in result.diagnostic.alternatives:
            st.write(f"- {alt}")

    st.subheader("Memorial de cálculo")
    for step in result.steps:
        st.write(f"- {step}")

    st.subheader("Limitações desta verificação")
    for lim in result.limitations:
        st.write(f"- {lim}")

    md_text = render_markdown_audit_report(result, section_title)
    st.download_button(
        label="Baixar relatório de auditoria (.md)",
        data=md_text,
        file_name=f"auditoria_{file_slug}.md",
        mime="text/markdown",
    )


def _render_guide_tab(module_id: str) -> None:
    guide = get_section_guide(module_id)
    st.subheader(guide.title)
    st.write(guide.summary)

    st.markdown("#### Equações principais")
    for label, latex, note in guide.equations:
        st.markdown(f"**{label}**")
        st.latex(latex)
        if note:
            st.caption(note)

    st.markdown("#### O que esta seção verifica")
    for item in guide.what_is_verified:
        st.write(f"- {item}")

    st.markdown("#### Origem esperada dos dados")
    for item in guide.data_origins:
        st.write(f"- {item}")

    st.markdown("#### Limitações e cuidados")
    for item in guide.limitations:
        st.write(f"- {item}")

    st.info(f"**Como auditar:** {guide.audit_hint}")


def _page_overview() -> None:
    st.title("EngCalc — Auditoria de Circuitos Elétricos")
    st.write(
        "Ferramenta de cálculo e verificação técnica em baixa tensão com "
        "rastreabilidade explícita de origem (**Catálogo**, **Norma**, "
        "**Medida** e **Assumida**). Cada seção traz sua própria aba "
        "**Como funciona?** e um relatório de auditoria exportável."
    )
    st.info(
        "Motor de referência atual: **WEG W22 IR3 Premium 7,5 kW (4P, 380 V, "
        "15,2 A, código 11407291)**. Cláusulas da ABNT NBR 5410 seguem "
        "sinalizadas para confirmação na edição vigente."
    )
    rows = [
        {
            "Seção": e.module_id,
            "Verificação": e.title,
            "Escopo": e.scope,
            "Status": "Disponível" if e.available else "Planejado",
            "Resumo": e.note,
        }
        for e in get_catalog_entries()
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)


def _page_conductor() -> None:
    st.title("Dimensionamento de condutor (BT)")
    st.caption(
        "Critério térmico em regime permanente (cobre, PVC 70 °C, método B1) e "
        "seção mínima para circuitos de força."
    )
    with st.sidebar:
        st.subheader("Parâmetros do circuito")
        ib_a = st.number_input(
            "Corrente de projeto (A)",
            min_value=0.1,
            value=15.2,
            step=0.5,
            help="Corrente nominal do motor ou carga em regime permanente.",
        )
        ft = st.number_input(
            "Fator de temperatura (FT)",
            min_value=0.1,
            max_value=1.5,
            value=0.87,
            help="Correção para temperatura ambiente (ex.: 40 °C → 0,87).",
        )
        fa = st.number_input(
            "Fator de agrupamento (FA)",
            min_value=0.1,
            max_value=1.0,
            value=0.65,
            help="Correção pela quantidade de circuitos no mesmo conduto.",
        )
        s_min = st.number_input(
            "Seção mínima de força (mm²)",
            min_value=1.5,
            value=2.5,
            step=0.5,
            help="Limite mínimo normativo para circuitos de força.",
        )

    res = build_conductor_result(ib_a, ft, fa, s_min)
    metrics = extract_conductor_metrics(res)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Seção selecionada",
            f"{format_ptbr_number(metrics['section_mm2'], 1)} mm²",
        )
        c2.metric(
            "Ampacidade corrigida",
            f"{format_ptbr_number(metrics['iz_corr_a'], 2)} A",
        )
        c3.metric(
            "Corrente equivalente (Ib')",
            f"{format_ptbr_number(metrics['ib_equiv_a'], 2)} A",
        )
        c4.metric(
            "Fator combinado (FT×FA)",
            format_ptbr_number(metrics["f_comb"], 3),
        )
        fig, ax = _make_dark_figure((6.6, 2.5))
        bars = ["Ib (projeto)", "Iz corrigida"]
        vals = [ib_a, metrics["iz_corr_a"]]
        colors = [
            _ACCENT_BLUE,
            _ACCENT_GREEN if metrics["iz_corr_a"] >= ib_a else _ACCENT_RED,
        ]
        ax.bar(bars, vals, color=colors, width=0.45)
        ax.set_ylabel("Corrente (A)")
        ax.set_title("Folga térmica do condutor selecionado", fontsize=10)
        fig.tight_layout()
        st.pyplot(fig)

    with tab_audit:
        _render_audit_tab(res, "1.1 Dimensionamento de condutor (BT)", "1_1_condutor")

    with tab_guide:
        _render_guide_tab("1.1")


def _page_voltage_drop() -> None:
    st.title("Queda de tensão em regime permanente")
    st.caption(
        "Avalia a queda percentual no alimentador e os comprimentos máximos "
        "para a corrente de projeto e para o limite térmico do cabo."
    )
    with st.sidebar:
        st.subheader("Parâmetros do alimentador")
        ib_a = st.number_input("Corrente de projeto (A)", min_value=0.1, value=15.2)
        v_l = st.number_input("Tensão de linha (V)", min_value=100.0, value=380.0)
        length_m = st.number_input("Comprimento do cabo (m)", min_value=1.0, value=80.0)
        cos_phi = st.number_input(
            "Fator de potência (cos φ)", min_value=0.1, max_value=1.0, value=0.82
        )
        r_km = st.number_input("Resistência CA (Ω/km)", min_value=0.0, value=3.69)
        x_km = st.number_input("Reatância X (Ω/km)", min_value=0.0, value=0.17)
        lim_pct = st.number_input("Limite de queda (%)", min_value=0.5, value=4.0)
        iz_corr = st.number_input(
            "Ampacidade corrigida (A)",
            min_value=0.1,
            value=20.36,
            help="Usada para estimar o comprimento crítico L*.",
        )

    res = build_voltage_drop_result(
        ib_a, v_l, length_m, cos_phi, r_km, x_km, lim_pct, iz_corr
    )
    metrics = extract_voltage_drop_metrics(res)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Queda percentual", f"{format_ptbr_number(metrics['delta_v_pct'])}%")
        c2.metric("Queda absoluta", f"{format_ptbr_number(metrics['delta_v_v'])} V")
        c3.metric("L máximo (Ib)", f"{format_ptbr_number(metrics['l_max_ib_m'], 1)} m")
        c4.metric(
            "L crítico (Iz)", f"{format_ptbr_number(metrics['l_star_iz_m'], 1)} m"
        )

        import numpy as np

        l_max = max_length_for_drop_m(v_l, ib_a, lim_pct, metrics["kv"])
        xs = np.linspace(0.0, max(length_m * 1.4, l_max * 1.15), 80)
        ys = 100.0 * (metrics["kv"] * ib_a * (xs / 1000.0)) / v_l
        fig, ax = _make_dark_figure((6.8, 2.8))
        ax.plot(xs, ys, label="ΔV(L) para Ib", linewidth=2.2, color=_ACCENT_BLUE)
        ax.axhline(
            lim_pct,
            color=_ACCENT_RED,
            linestyle="--",
            label=f"Limite ({format_ptbr_number(lim_pct, 1)}%)",
        )
        ax.scatter(
            [length_m],
            [metrics["delta_v_pct"]],
            color=_ACCENT_TERRA,
            zorder=5,
            s=45,
            label="Projeto",
        )
        ax.set_xlabel("Comprimento (m)")
        ax.set_ylabel("Queda de tensão (%)")
        ax.legend(facecolor="#1D2026", edgecolor=_DARK_GRID, labelcolor=_DARK_TEXT)
        fig.tight_layout()
        st.pyplot(fig)

    with tab_audit:
        _render_audit_tab(res, "1.2 Queda de tensão em regime", "1_2_queda_tensao")

    with tab_guide:
        _render_guide_tab("1.2")


def _page_motor_start() -> None:
    st.title("Partida de motor (estática)")
    st.caption(
        "Compara a queda de tensão na partida direta, identifica o gargalo "
        "entre rede, transformador e cabo e avalia alternativas de arranque."
    )
    with st.sidebar:
        st.subheader("Motor e rede")
        v_l = st.number_input("Tensão de linha (V)", min_value=100.0, value=380.0)
        i_n = st.number_input("Corrente nominal (A)", min_value=0.1, value=15.2)
        i_p = st.number_input("Corrente de partida Ip (A)", min_value=0.5, value=142.0)
        cos_p = st.number_input(
            "cos φ na partida", min_value=0.05, max_value=1.0, value=0.30
        )
        scc = st.number_input("Curto-circuito da rede (MVA)", min_value=0.5, value=10.0)
        s_tr = st.number_input("Transformador (kVA)", min_value=10.0, value=75.0)
        z_tr = st.number_input("Impedância do trafo (%)", min_value=1.0, value=4.0)
        st.subheader("Cabo e critério")
        length_m = st.number_input("Comprimento do cabo (m)", min_value=1.0, value=80.0)
        r_km = st.number_input("Resistência CA (Ω/km)", min_value=0.0, value=3.69)
        x_km = st.number_input("Reatância X (Ω/km)", min_value=0.0, value=0.17)
        lim_pct = st.number_input("Limite de queda na partida (%)", value=10.0)
        soft_in = st.number_input("Limite soft-starter (×In)", value=3.0)

    res, scenarios = build_motor_start_bundle(
        v_l, i_n, i_p, cos_p, scc, s_tr, z_tr, length_m, r_km, x_km, lim_pct, soft_in
    )
    metrics = extract_motor_start_metrics(res)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("ΔV exata (DOL)", f"{format_ptbr_number(metrics['dv_exact_pct'])}%")
        c2.metric(
            "Tensão terminal", f"{format_ptbr_number(metrics['v_terminal_pu'], 3)} pu"
        )
        c3.metric("Tempo preliminar", f"{format_ptbr_number(metrics['t_est_s'], 2)} s")
        c4.metric("Gargalo", res.diagnostic.bottleneck if res.diagnostic else "—")

        st.subheader("Comparação por método de partida")
        st.dataframe(
            scenarios_to_rows(scenarios), use_container_width=True, hide_index=True
        )

        fig, ax = _make_dark_figure((6.8, 2.7))
        labels = [s.method for s in scenarios]
        drops = [s.delta_v_exact_pct for s in scenarios]
        colors = [_ACCENT_RED if not s.voltage_ok else _ACCENT_GREEN for s in scenarios]
        ax.bar(labels, drops, color=colors, width=0.48)
        ax.axhline(
            lim_pct,
            color=_ACCENT_RED,
            linestyle="--",
            label=f"Limite ({format_ptbr_number(lim_pct, 1)}%)",
        )
        ax.set_ylabel("Queda de tensão exata (%)")
        ax.legend(facecolor="#1D2026", edgecolor=_DARK_GRID, labelcolor=_DARK_TEXT)
        fig.tight_layout()
        st.pyplot(fig)

    with tab_audit:
        _render_audit_tab(res, "1.3 Partida estática de motor", "1_3_partida_estatica")

    with tab_guide:
        _render_guide_tab("1.3")


def _page_motorlab_handoff() -> None:
    st.title("Importação dinâmica (MotorLab v1)")
    st.caption(
        "Valida resultados dinâmicos exportados em JSON no schema "
        "`motorlab.engcalc_contract.v1` com salvaguardas explícitas de "
        "referência de tensão, I²t na linha e modelo de gaiola."
    )
    with st.sidebar:
        st.subheader("Limites do circuito local")
        dv_cab = st.number_input("ΔV do cabo (%) — seção 1.3", value=6.57, step=0.1)
        k2s2 = st.number_input(
            "Capacidade k²S² do cabo (A²·s)",
            min_value=1.0,
            value=476100.0,
            step=1000.0,
        )
        lim_pct = st.number_input("Limite ΔV na partida (%)", value=10.0)

    payload_text = st.text_area(
        "Arquivo JSON (motorlab.engcalc_contract.v1)",
        value=default_motorlab_sample_json(),
        height=210,
    )
    try:
        handoff, _, _ = build_motorlab_handoff_bundle(
            payload_text,
            cable_drop_m03_pct=dv_cab,
            cable_k2s2_a2s=k2s2,
            drop_limit_pct=lim_pct,
        )
    except ValueError as exc:
        st.error(f"Payload inválido: {exc}")
        return

    chosen = st.selectbox(
        "Cenário para auditoria detalhada",
        [sc.method_label for sc in handoff.scenarios],
    )
    handoff, res, checks = build_motorlab_handoff_bundle(
        payload_text,
        selected_method=chosen,
        cable_drop_m03_pct=dv_cab,
        cable_k2s2_a2s=k2s2,
        drop_limit_pct=lim_pct,
    )
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        st.subheader("Comparação cruzada (simulação × circuito)")
        st.dataframe(
            handoff_scenarios_to_rows(checks),
            use_container_width=True,
            hide_index=True,
        )
        active_sc = next(s for s in handoff.scenarios if s.method_label == chosen)
        if active_sc.curve_i_of_t:
            ts = [pt.get("t_s", 0.0) for pt in active_sc.curve_i_of_t]
            cur = [pt.get("i_a", 0.0) for pt in active_sc.curve_i_of_t]
            fig, ax = _make_dark_figure((6.8, 2.7))
            ax.plot(ts, cur, marker="o", linewidth=2.2, color=_ACCENT_BLUE)
            ax.set_xlabel("Tempo (s)")
            ax.set_ylabel("Corrente de linha (A)")
            ax.set_title(f"Curva de corrente — {chosen} (SingleCage)", fontsize=10)
            fig.tight_layout()
            st.pyplot(fig)

    with tab_audit:
        _render_audit_tab(
            res, "1.3d Importação dinâmica (MotorLab v1)", "1_3d_handoff_dinamico"
        )

    with tab_guide:
        _render_guide_tab("1.3d")


def _page_protection() -> None:
    st.title("Proteção e disjuntor do motor (BT)")
    st.caption(
        "Verifica sobrecarga, imunidade à partida, sensibilidade magnética no "
        "fim do cabo, suportabilidade adiabática (I²t ≤ k²S²) e Icu."
    )
    with st.sidebar:
        st.subheader("Circuito e disjuntor")
        ib_a = st.number_input("Corrente de projeto (A)", min_value=0.1, value=15.2)
        iz_corr = st.number_input(
            "Ampacidade corrigida (A)", min_value=0.1, value=20.36
        )
        s_mm2 = st.number_input("Seção do cabo (mm²)", min_value=1.5, value=6.0)
        i_adj = st.number_input("Ajuste térmico I_adj (A)", min_value=0.1, value=15.2)
        k_mag = st.number_input(
            "Fator magnético (×I_adj)", min_value=1.0, value=13.0, step=0.5
        )
        icu_ka = st.number_input("Capacidade de interrupção Icu (kA)", value=10.0)
        i_p = st.number_input("Corrente de partida Ip (A)", value=142.0, step=5.0)
        t_cc = st.number_input(
            "Tempo de eliminação t_cc (s)",
            min_value=0.005,
            value=0.020,
            step=0.005,
            format="%.3f",
        )

    res = build_protection_result(ib_a, iz_corr, s_mm2, i_adj, k_mag, icu_ka, i_p, t_cc)
    metrics = extract_protection_metrics(res)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Demanda I²t", format_eng_value(metrics["i2t_demand_a2s"], "A²·s"))
        c2.metric(
            "Capacidade k²S²", format_eng_value(metrics["k2s2_cable_a2s"], "A²·s")
        )
        c3.metric(
            "Seção mín. adiabática",
            f"{format_ptbr_number(metrics['s_min_cc_mm2'])} mm²",
        )
        c4.metric(
            "Tempo máx. do cabo",
            f"{format_ptbr_number(metrics['t_max_cable_s'] * 1000.0, 1)} ms",
        )

        fig, ax = _make_dark_figure((6.2, 2.6))
        vals = [
            metrics["i2t_demand_a2s"] / 1e3,
            metrics["k2s2_cable_a2s"] / 1e3,
        ]
        bar_colors = [
            _ACCENT_RED
            if metrics["i2t_demand_a2s"] > metrics["k2s2_cable_a2s"]
            else _ACCENT_TERRA,
            _ACCENT_GREEN,
        ]
        ax.bar(["Demanda I²t", "Capacidade k²S²"], vals, color=bar_colors, width=0.45)
        ax.set_ylabel("Energia específica (×10³ A²·s)")
        ax.set_title("Verificação adiabática no curto-circuito", fontsize=10)
        fig.tight_layout()
        st.pyplot(fig)

    with tab_audit:
        _render_audit_tab(res, "1.4 Proteção e disjuntor (BT)", "1_4_protecao")

    with tab_guide:
        _render_guide_tab("1.4")


def main() -> None:
    st.set_page_config(
        page_title="EngCalc — Auditoria Elétrica",
        layout="wide",
    )
    pages = {
        "Visão Geral": _page_overview,
        "1.1 Condutor BT": _page_conductor,
        "1.2 Queda de Tensão": _page_voltage_drop,
        "1.3 Partida Estática": _page_motor_start,
        "1.3d Importação Dinâmica": _page_motorlab_handoff,
        "1.4 Proteção e Disjuntor": _page_protection,
    }
    choice = st.sidebar.radio("Seções", list(pages.keys()))
    pages[choice]()


if __name__ == "__main__":
    main()
