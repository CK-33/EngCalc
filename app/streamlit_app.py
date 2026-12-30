"""Interface Streamlit do EngCalc — Auditoria de Circuitos Elétricos (M08).

Separa apresentação (`app/`), diagramas SVG (`ui/diagrams.py`), guias por
seção (`ui/guides.py`), formatação e auditoria testável (`ui/presenters.py`)
e cálculos puros (`engcalc/`).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from engcalc.core import CalculationResult
from engcalc.voltage_drop import max_length_for_drop_m
from ui.diagrams import (
    render_impedance_divider_svg,
    render_starting_comparison_svg,
    render_unifilar_motor_svg,
)
from ui.guides import get_section_guide
from ui.presenters import (
    NBR5410_REF,
    STANDARD_BREAKER_RATINGS_A,
    build_conductor_result,
    build_motor_start_bundle,
    build_motorlab_handoff_bundle,
    build_mt_conductor_result,
    build_mt_protection_result,
    build_mt_voltage_drop_result,
    build_protection_result,
    build_voltage_drop_result,
    compute_schematic_it_curve,
    default_motorlab_sample_json,
    extract_conductor_metrics,
    extract_curve_points,
    extract_impedance_drop_breakdown,
    extract_motor_start_metrics,
    extract_mt_conductor_metrics,
    extract_mt_protection_metrics,
    extract_mt_voltage_drop_metrics,
    extract_protection_metrics,
    extract_voltage_drop_metrics,
    format_eng_value,
    format_ptbr_number,
    format_status_badge,
    get_catalog_entries,
    get_conductor_table_bounds,
    get_mt_catalog_entries,
    get_nbr5410_warnings,
    get_voltage_regime_options,
    handoff_scenarios_to_rows,
    render_markdown_audit_report,
    result_to_inputs_rows,
    result_to_verifications_rows,
    scenarios_to_rows,
    suggest_commercial_breaker_a,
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


def _render_nbr_warnings(warnings: tuple[str, ...]) -> None:
    for note in warnings:
        st.warning(note)


def _render_svg(svg_markup: str) -> None:
    st.markdown(svg_markup, unsafe_allow_html=True)


def _render_audit_tab(
    result: CalculationResult,
    section_title: str,
    file_slug: str,
    extra_warnings: tuple[str, ...] = (),
) -> None:
    if extra_warnings:
        st.subheader("Notas críticas da ABNT NBR 5410:2004")
        _render_nbr_warnings(extra_warnings)

    st.subheader("Verificações técnicas")
    st.dataframe(
        result_to_verifications_rows(result),
        width="stretch",
        hide_index=True,
    )

    st.subheader("Origem das entradas e premissas")
    st.dataframe(
        result_to_inputs_rows(result),
        width="stretch",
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

    md_text = render_markdown_audit_report(result, section_title, extra_warnings)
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


def _page_regime_selector() -> None:
    st.title("EngCalc — Auditoria de Circuitos Elétricos")
    st.write(
        "Escolha o regime de tensão para iniciar. Cada seção traz resultados "
        "rastreáveis, diagramas esquemáticos, aba **Como funciona?** e "
        "relatório de auditoria exportável."
    )
    options = get_voltage_regime_options()
    cols = st.columns(len(options))
    for col, opt in zip(cols, options):
        with col:
            with st.container(border=True):
                st.subheader(opt.label)
                st.caption(opt.standard)
                st.write(opt.summary)
                btn_label = (
                    "Abrir Média Tensão" if opt.key == "mt" else "Abrir Baixa Tensão"
                )
                if st.button(btn_label, key=f"select_{opt.key}", width="stretch"):
                    st.session_state["voltage_regime"] = opt.key
                    st.rerun()


def _page_medium_tension_placeholder() -> None:
    st.title("Média Tensão (ABNT NBR 14039) — Planejado")
    st.info(
        "Esta área será construída na **v2**, iniciando por circuito radial "
        "de único motor/ramal em média tensão, após auditoria do PDF oficial "
        "da **ABNT NBR 14039** com a mesma metodologia usada na BT."
    )
    st.markdown(
        "- **Etapa atual (v1):** fechamento de baixa tensão (`1.1` a `1.4` + `1.3d`).\n"
        "- **Próxima etapa (v2):** média tensão (`ABNT NBR 14039`, único ramal).\n"
        "- **Pós-MT:** múltiplos motores, CCM/QGBT, demanda e partida simultânea."
    )
    if st.button("Voltar para Baixa Tensão (BT)"):
        st.session_state["voltage_regime"] = "bt"
        st.rerun()


def _page_overview() -> None:
    st.title("EngCalc — Baixa Tensão (v1)")
    st.write(
        "Ferramenta de cálculo e verificação técnica em baixa tensão com "
        "rastreabilidade explícita de origem (**Catálogo**, **Norma**, "
        "**Medida** e **Assumida**)."
    )
    st.success(
        f"Norma consolidada: **{NBR5410_REF}** (Tabelas 30, 35, 36, 40, 42, "
        "47, 58 e itens 5.3.4, 5.3.5, 6.2.6, 6.2.7, 6.3.4 e 6.5.1). "
        "Motor base: **WEG W22 IR3 Premium 7,5 kW (4P, 380 V, 15,2 A, 11407291)**."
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
    st.dataframe(rows, width="stretch", hide_index=True)


def _page_conductor() -> None:
    st.title("Dimensionamento de condutor (BT)")
    st.caption(
        "Critério térmico em regime permanente (cobre, PVC 70 °C, método B1) e "
        "seção mínima para circuitos de força — ABNT NBR 5410:2004."
    )
    with st.sidebar:
        st.subheader("Parâmetros do circuito")
        ib_a = st.number_input(
            "Corrente nominal / projeto (A)",
            min_value=0.1,
            value=15.2,
            step=0.5,
            help="Corrente nominal do motor ou carga em regime permanente.",
        )
        use_fs = st.checkbox(
            "Explorar Fator de Serviço (FS)",
            value=False,
            help="NBR 5410, 6.5.1.3.1 Nota 1: se explorado, Ib = In × FS.",
        )
        fs_val = st.number_input(
            "Fator de Serviço (FS)",
            min_value=1.0,
            max_value=1.5,
            value=1.25,
            step=0.05,
            disabled=not use_fs,
        )
        ft = st.number_input(
            "Fator de temperatura (FT)",
            min_value=0.1,
            max_value=1.5,
            value=0.87,
            help="Tabela 40 (p. 106): ex. 40 °C → 0,87.",
        )
        fa = st.number_input(
            "Fator de agrupamento (FA)",
            min_value=0.1,
            max_value=1.0,
            value=0.65,
            help="Tabela 42 Ref. 1 (p. 108): ex. 4 circuitos → 0,65.",
        )
        s_min = st.number_input(
            "Seção mínima de força (mm²)",
            min_value=1.5,
            value=2.5,
            step=0.5,
            help="Tabela 47 (p. 113): 2,5 mm² Cu para circuitos de força.",
        )

    eff_ib = ib_a * fs_val if use_fs else ib_a
    try:
        res = build_conductor_result(
            ib_a,
            ft,
            fa,
            s_min,
            service_factor=fs_val,
            use_service_factor=use_fs,
        )
    except ValueError as exc:
        min_s, max_s, max_iz = get_conductor_table_bounds()
        ib_eq = eff_ib / (ft * fa)
        st.error(f"Não foi possível selecionar uma seção única na tabela BT: {exc}")
        st.info(
            f"Faixa carregada (ABNT NBR 5410:2004, Tabela 36, Cu PVC 70 °C, "
            f"método B1, 3 cond. carregados): "
            f"{format_ptbr_number(min_s, 1)} a {format_ptbr_number(max_s, 0)} "
            f"mm² (até {format_ptbr_number(max_iz, 0)} A). "
            f"Para Ib' = {format_ptbr_number(ib_eq, 1)} A, considere revisão "
            "de FA/FT, isolação XLPE/EPR 90 °C ou condutores em paralelo."
        )
        return
    metrics = extract_conductor_metrics(res)
    st.session_state["engcalc_bt_conductor"] = {
        "ib_a": eff_ib,
        "section_mm2": metrics["section_mm2"],
        "iz_corr_a": metrics["iz_corr_a"],
    }
    nbr_notes = get_nbr5410_warnings(
        "1.1",
        section_mm2=metrics["section_mm2"],
        use_service_factor=use_fs,
        service_factor=fs_val,
        ib_a=ib_a,
    )
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        _render_svg(
            render_unifilar_motor_svg(
                line_voltage_v=None,
                ib_a=eff_ib,
                section_mm2=metrics["section_mm2"],
                length_m=None,
                breaker_label=st.session_state.get("engcalc_breaker_label"),
                power_kw=None,
            )
        )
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
        _render_nbr_warnings(nbr_notes)

        fig, ax = _make_dark_figure((6.6, 2.5))
        bars = ["Ib (projeto)", "Iz corrigida"]
        vals = [eff_ib, metrics["iz_corr_a"]]
        colors = [
            _ACCENT_BLUE,
            _ACCENT_GREEN if metrics["iz_corr_a"] >= eff_ib else _ACCENT_RED,
        ]
        ax.bar(bars, vals, color=colors, width=0.45)
        ax.set_ylabel("Corrente (A)")
        ax.set_title("Folga térmica do condutor selecionado", fontsize=10)
        fig.tight_layout()
        st.pyplot(fig)

    with tab_audit:
        _render_audit_tab(
            res, "1.1 Dimensionamento de condutor (BT)", "1_1_condutor", nbr_notes
        )

    with tab_guide:
        _render_guide_tab("1.1")


def _page_voltage_drop() -> None:
    st.title("Queda de tensão em regime permanente")
    st.caption(
        "Avalia a queda percentual no alimentador e os comprimentos máximos "
        "(ABNT NBR 5410:2004, 6.2.7.1–6.2.7.2, p. 115)."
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

    try:
        res = build_voltage_drop_result(
            ib_a, v_l, length_m, cos_phi, r_km, x_km, lim_pct, iz_corr
        )
    except ValueError as exc:
        st.error(f"Parâmetros inválidos para queda de tensão: {exc}")
        return
    metrics = extract_voltage_drop_metrics(res)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        _render_svg(
            render_unifilar_motor_svg(
                line_voltage_v=v_l,
                ib_a=ib_a,
                section_mm2=st.session_state.get("engcalc_bt_conductor", {}).get(
                    "section_mm2"
                ),
                length_m=length_m,
                breaker_label=st.session_state.get("engcalc_breaker_label"),
                power_kw=None,
            )
        )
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
    st.subheader("Cálculo estático — rotor bloqueado")
    st.caption(
        "Queda na partida direta, diagnóstico do gargalo entre rede, trafo e "
        "cabo e comparação de métodos — ABNT NBR 5410:2004, 6.5.1.3.3."
    )
    with st.sidebar:
        st.subheader("Motor e rede")
        v_l = st.number_input("Tensão de linha (V)", min_value=100.0, value=380.0)
        i_n = st.number_input("Corrente nominal (A)", min_value=0.1, value=15.2)
        i_p = st.number_input("Corrente de partida Ip (A)", min_value=0.5, value=142.0)
        cos_p = st.number_input(
            "cos φ na partida",
            min_value=0.05,
            max_value=1.0,
            value=0.30,
            help="NBR 5410, 6.5.1.3.3 Nota 2 (p. 156): típico 0,30.",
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
    breakdown = extract_impedance_drop_breakdown(
        v_l, i_p, cos_p, scc, s_tr, z_tr, length_m, r_km, x_km
    )
    bottleneck = res.diagnostic.bottleneck if res.diagnostic else "cabo"
    nbr_notes = get_nbr5410_warnings("1.3", power_kw=7.5)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        _render_svg(
            render_impedance_divider_svg(
                dv_net_pct=breakdown["dv_net_pct"],
                dv_trafo_pct=breakdown["dv_trafo_pct"],
                dv_cable_pct=breakdown["dv_cable_pct"],
                bottleneck=bottleneck,
            )
        )
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("ΔV exata (DOL)", f"{format_ptbr_number(metrics['dv_exact_pct'])}%")
        c2.metric(
            "Tensão terminal", f"{format_ptbr_number(metrics['v_terminal_pu'], 3)} pu"
        )
        c3.metric("Tempo preliminar", f"{format_ptbr_number(metrics['t_est_s'], 2)} s")
        c4.metric("Gargalo", bottleneck)
        _render_nbr_warnings(nbr_notes)

        _render_svg(
            render_starting_comparison_svg(
                labels=tuple(s.method for s in scenarios),
                currents_a=tuple(s.effective_current_a for s in scenarios),
                drops_pct=tuple(s.delta_v_exact_pct for s in scenarios),
                oks=tuple(s.voltage_ok for s in scenarios),
                limit_pct=lim_pct,
            )
        )

        st.subheader("Comparação por método de partida")
        st.dataframe(scenarios_to_rows(scenarios), width="stretch", hide_index=True)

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
        _render_audit_tab(
            res, "1.3 Partida estática de motor", "1_3_partida_estatica", nbr_notes
        )

    with tab_guide:
        _render_guide_tab("1.3")


def _page_motorlab_handoff() -> None:
    st.subheader("Importação dinâmica — contrato MotorLab v1")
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
            width="stretch",
            hide_index=True,
        )
        active_sc = next(s for s in handoff.scenarios if s.method_label == chosen)
        if active_sc.curve_i_of_t:
            ts, cur = extract_curve_points(active_sc.curve_i_of_t)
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
        "Sobrecarga, imunidade à partida, sensibilidade magnética no fim do "
        "cabo, suportabilidade adiabática e Icu — ABNT NBR 5410:2004."
    )
    with st.sidebar:
        st.subheader("Circuito e disjuntor")
        ib_a = st.number_input("Corrente de projeto (A)", min_value=0.1, value=15.2)
        iz_corr = st.number_input(
            "Ampacidade corrigida (A)", min_value=0.1, value=20.36
        )
        s_mm2 = st.number_input("Seção do cabo (mm²)", min_value=1.5, value=6.0)
        dev_mode = st.radio(
            "Tipo de dispositivo",
            ["Disjuntor fixo (In comercial)", "Disjuntor-motor (I_adj ajustável)"],
            horizontal=False,
        )
        if dev_mode.startswith("Disjuntor fixo"):
            suggested = suggest_commercial_breaker_a(ib_a) or 16.0
            default_idx = (
                STANDARD_BREAKER_RATINGS_A.index(suggested)
                if suggested in STANDARD_BREAKER_RATINGS_A
                else 0
            )
            i_adj = st.selectbox(
                "Calibre nominal comercial In (A)",
                options=list(STANDARD_BREAKER_RATINGS_A),
                index=default_idx,
                format_func=lambda v: f"{format_ptbr_number(v, 0)} A",
                help=(
                    "NBR 5410, 5.3.4.1: deve atender Ib ≤ In ≤ Iz_corr. "
                    "Se In > Iz_corr, aumente a seção do cabo."
                ),
            )
            brk_label = f"DJ In {format_ptbr_number(i_adj, 0)} A"
        else:
            i_adj = st.number_input(
                "Ajuste térmico I_adj (A)",
                min_value=0.1,
                value=float(ib_a),
                help="Ajuste do relé térmico dentro da faixa do disjuntor-motor.",
            )
            brk_label = f"DJ-M {format_ptbr_number(i_adj, 1)} A"
        st.session_state["engcalc_breaker_label"] = brk_label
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

    try:
        res = build_protection_result(
            ib_a, iz_corr, s_mm2, i_adj, k_mag, icu_ka, i_p, t_cc
        )
    except ValueError as exc:
        st.error(f"Parâmetros inválidos para proteção e disjuntor: {exc}")
        return
    metrics = extract_protection_metrics(res)
    nbr_notes = get_nbr5410_warnings("1.4", section_mm2=s_mm2)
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
        _render_nbr_warnings(nbr_notes)

        it_data = compute_schematic_it_curve(
            i_adj_a=i_adj,
            k_mag=k_mag,
            section_mm2=s_mm2,
            k_thermal=115.0,
            clearing_time_s=t_cc,
        )
        st.subheader("Curva tempo × corrente (I×t) — esquemática")
        fig_it, ax_it = _make_dark_figure((6.8, 3.1))
        ax_it.loglog(
            it_data["currents_a"],
            it_data["t_breaker_s"],
            color=_ACCENT_BLUE,
            linewidth=2.2,
            label="Disjuntor (esquemático)",
        )
        ax_it.loglog(
            it_data["currents_a"],
            it_data["t_cable_s"],
            color=_ACCENT_RED,
            linestyle="--",
            linewidth=1.9,
            label="Limite térmico do cabo (k²S²)",
        )
        ax_it.axvline(
            i_p,
            color=_ACCENT_TERRA,
            linestyle=":",
            linewidth=1.6,
            label=f"Ip partida ({format_ptbr_number(i_p, 0)} A)",
        )
        ax_it.axvline(
            it_data["i_mag_a"],
            color=_ACCENT_GREEN,
            linestyle="-.",
            linewidth=1.4,
            label=f"I_mag ({format_ptbr_number(it_data['i_mag_a'], 0)} A)",
        )
        ax_it.set_xlabel("Corrente (A)")
        ax_it.set_ylabel("Tempo de atuação (s)")
        ax_it.set_ylim(0.005, 500.0)
        ax_it.legend(
            facecolor="#1D2026",
            edgecolor=_DARK_GRID,
            labelcolor=_DARK_TEXT,
            fontsize=8,
        )
        fig_it.tight_layout()
        st.pyplot(fig_it)
        st.caption(it_data["disclaimer"])

        fig, ax = _make_dark_figure((6.2, 2.5))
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
        _render_audit_tab(
            res, "1.4 Proteção e disjuntor (BT)", "1_4_protecao", nbr_notes
        )

    with tab_guide:
        _render_guide_tab("1.4")


def _page_motor_start_unified() -> None:
    st.title("Partida de motor (BT)")
    mode = st.radio(
        "Modo de análise",
        ["Estática (EngCalc)", "Dinâmica (MotorLab)"],
        horizontal=True,
        key="motor_start_mode",
    )
    if mode == "Estática (EngCalc)":
        st.caption(
            "Triagem rápida de instalação no rotor bloqueado "
            "(Z_rede + Z_trafo + Z_cabo) e diagnóstico de gargalo."
        )
        _page_motor_start()
    else:
        st.caption(
            "Importa simulação dinâmica no tempo (MotorLab v1) e cruza "
            "queda de tensão e I²t de linha com os limites do cabo local."
        )
        _page_motorlab_handoff()


def _page_mt_conductor() -> None:
    from engcalc.mt_conductor import (
        MT_BURIED_METHODS,
        MT_METHODS,
        MT_NOMINAL_VOLTAGES_KV,
        MT_SOIL_RESISTIVITY_FG,
        MT_TEMP_CORR_AIR,
        MT_TEMP_CORR_SOIL,
        get_mt_table_bounds,
        mt_design_current_a,
    )

    st.title("Dimensionamento de condutor (MT)")
    st.caption(
        "Critério térmico em regime permanente (Cu, XLPE/EPR 90 °C, "
        "Tabela 28) — ABNT NBR 14039:2003 (1,0 a 36,2 kV)."
    )

    with st.sidebar:
        st.subheader("Parâmetros do alimentador MT")
        input_mode = st.radio(
            "Entrada da carga",
            ["Por corrente (Ib)", "Por potência (kVA)"],
            horizontal=True,
        )
        v_kv = st.selectbox(
            "Tensão nominal de linha (kV)",
            options=list(MT_NOMINAL_VOLTAGES_KV),
            index=3,
            format_func=lambda v: f"{format_ptbr_number(v, 2)} kV",
            help="NBR 14039:2003, 4.2.5.2 (p. 8).",
        )
        if input_mode == "Por corrente (Ib)":
            ib_a = st.number_input(
                "Corrente de projeto Ib (A)",
                min_value=0.1,
                value=50.0,
                step=5.0,
            )
        else:
            s_kva = st.number_input(
                "Potência aparente trifásica (kVA)",
                min_value=1.0,
                value=1000.0,
                step=50.0,
            )
            ib_a = mt_design_current_a(s_kva, v_kv)
            st.caption(f"Ib calculado: **{format_ptbr_number(ib_a, 2)} A**")

        insulation = st.selectbox(
            "Isolação do cabo",
            ["XLPE 90 °C", "EPR 90 °C", "PVC 70 °C"],
            help="Acima de 3,6/6 kV, PVC/PE é proibido (6.2.3.5, p. 30).",
        )
        method = st.selectbox(
            "Método de referência (Tabela 25)",
            options=list(MT_METHODS.keys()),
            index=4,
            format_func=lambda m: f"{m} — {MT_METHODS[m]}",
        )
        is_buried = method in MT_BURIED_METHODS
        temps = (
            list(MT_TEMP_CORR_SOIL.keys())
            if is_buried
            else list(MT_TEMP_CORR_AIR.keys())
        )
        default_t = 20 if is_buried else 30
        amb_t = st.selectbox(
            "Temperatura ambiente (°C)",
            options=temps,
            index=temps.index(default_t),
            help="Tabela 32 (p. 40): ref. 30 °C ar / 20 °C solo.",
        )
        if is_buried:
            rho = st.selectbox(
                "Resistividade térmica do solo (K·m/W)",
                options=list(MT_SOIL_RESISTIVITY_FG.keys()),
                index=3,
                help="Tabela 33 (p. 40): ref. 2,5 K·m/W.",
            )
        else:
            rho = 2.5
        fa = st.number_input(
            "Fator de agrupamento (FA)",
            min_value=0.1,
            max_value=1.0,
            value=1.0,
            step=0.02,
            help="Tabelas 35–38 (p. 41–45): 1,00 para circuito único.",
        )

    try:
        res = build_mt_conductor_result(
            design_current_a=ib_a,
            line_voltage_kv=v_kv,
            method=method,
            insulation=insulation,
            ambient_temp_c=int(amb_t),
            grouping_factor=fa,
            soil_resistivity_k_m_w=rho,
        )
    except ValueError as exc:
        min_s, max_s, max_iz = get_mt_table_bounds(method)
        st.error(f"Não foi possível selecionar uma seção única MT: {exc}")
        st.info(
            f"Tabela 28 (método {method}, Cu XLPE/EPR 90 °C): "
            f"{format_ptbr_number(min_s, 0)} a {format_ptbr_number(max_s, 0)} "
            f"mm² (até {format_ptbr_number(max_iz, 0)} A). "
            "Considere condutores em paralelo ou outro método."
        )
        return

    metrics = extract_mt_conductor_metrics(res)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Seção selecionada",
            f"{format_ptbr_number(metrics['section_mm2'], 0)} mm²",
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
            "PE mínimo (Tab. 44)",
            f"{format_ptbr_number(metrics['pe_min_mm2'], 1)} mm²",
        )
        if res.diagnostic and res.diagnostic.warnings:
            for warn in res.diagnostic.warnings:
                if "PROIBIDA" in warn:
                    st.error(warn)
                else:
                    st.warning(warn)

        fig, ax = _make_dark_figure((6.6, 2.5))
        bars = ["Ib (projeto)", "Iz corrigida"]
        vals = [ib_a, metrics["iz_corr_a"]]
        colors = [
            _ACCENT_BLUE,
            _ACCENT_GREEN if metrics["iz_corr_a"] >= ib_a else _ACCENT_RED,
        ]
        ax.bar(bars, vals, color=colors, width=0.45)
        ax.set_ylabel("Corrente (A)")
        ax.set_title(
            f"Folga térmica — MT {format_ptbr_number(v_kv, 2)} kV (método {method})",
            fontsize=10,
        )
        fig.tight_layout()
        st.pyplot(fig)

        st.caption(
            "Próximos módulos MT: "
            + " · ".join(
                f"{e.module_id} {e.title}"
                for e in get_mt_catalog_entries()
                if not e.available
            )
        )

    with tab_audit:
        _render_audit_tab(
            res,
            "2.1 Dimensionamento de condutor (MT)",
            "2_1_condutor_mt",
            res.diagnostic.warnings if res.diagnostic else (),
        )

    with tab_guide:
        st.markdown(
            r"""
            - **Fórmula:** $I_b' = I_b / (F_T \cdot F_A \cdot F_R)$
            - **Tabela 28 (p. 36):** cobre, XLPE/EPR 90 °C, <= 8,7/15 kV.
            - **Restrições (6.2.3, p. 30):** acima de 3,6/6 kV exige campo
              radial e proíbe PVC/PE termoplástico.
            - **Curto-circuito (6.2.6, p. 41):** a NBR 14039 não traz tabela
              de `k` para fase MT — use catálogo do fabricante.
            """
        )


def _page_mt_voltage_drop() -> None:
    from engcalc.mt_conductor import MT_NOMINAL_VOLTAGES_KV

    st.title("Queda de tensão (MT)")
    st.caption(
        "Regime permanente (<= 5%, 6.2.7.1) e partida por limite do "
        "equipamento (6.2.7.2) — ABNT NBR 14039:2003 (p. 41)."
    )
    with st.sidebar:
        st.subheader("Parâmetros do alimentador MT")
        v_kv = st.selectbox(
            "Tensão nominal de linha (kV)",
            options=list(MT_NOMINAL_VOLTAGES_KV),
            index=3,
            format_func=lambda v: f"{format_ptbr_number(v, 2)} kV",
            key="mt_vd_vkv",
        )
        ib_a = st.number_input(
            "Corrente de projeto Ib (A)", min_value=0.1, value=50.0, step=5.0
        )
        length_m = st.number_input(
            "Comprimento do trecho (m)", min_value=1.0, value=500.0, step=50.0
        )
        r_km = st.number_input(
            "Resistência CA R (Ω/km)", min_value=0.0, value=0.50, format="%.3f"
        )
        x_km = st.number_input(
            "Reatância X (Ω/km)", min_value=0.0, value=0.12, format="%.3f"
        )
        cos_phi = st.number_input(
            "Fator de potência (cos φ)", min_value=0.1, max_value=1.0, value=0.85
        )
        lim_pct = st.number_input(
            "Limite de regime (%)", min_value=0.5, value=5.0, step=0.5
        )
        check_start = st.checkbox("Verificar partida MT (6.2.7.2)", value=False)
        ip_a = st.number_input(
            "Corrente de partida Ip (A)",
            min_value=1.0,
            value=300.0,
            disabled=not check_start,
        )
        cos_st = st.number_input(
            "cos φ na partida",
            min_value=0.1,
            max_value=1.0,
            value=0.30,
            disabled=not check_start,
        )
        lim_st = st.number_input(
            "Limite do equipamento na partida (%)",
            min_value=1.0,
            value=15.0,
            disabled=not check_start,
        )

    try:
        res = build_mt_voltage_drop_result(
            design_current_a=ib_a,
            line_voltage_kv=v_kv,
            length_m=length_m,
            r_ohm_km=r_km,
            x_ohm_km=x_km,
            cos_phi=cos_phi,
            steady_limit_pct=lim_pct,
            start_current_a=ip_a if check_start else None,
            start_cos_phi=cos_st if check_start else None,
            start_limit_pct=lim_st if check_start else None,
        )
    except ValueError as exc:
        st.error(f"Parâmetros inválidos para queda de tensão MT: {exc}")
        return

    metrics = extract_mt_voltage_drop_metrics(res)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Queda em regime",
            f"{format_ptbr_number(metrics['delta_v_pct'], 3)}%",
        )
        c2.metric("Queda absoluta", f"{format_ptbr_number(metrics['delta_v_v'], 1)} V")
        c3.metric(
            "L máximo (Ib)",
            f"{format_ptbr_number(metrics['l_max_ib_m'], 1)} m",
        )
        c4.metric(
            "Coeficiente k_v",
            f"{format_ptbr_number(metrics['kv'], 3)} V/A·km",
        )
        if "delta_v_start_pct" in metrics:
            st.info(
                "Queda na partida MT: "
                f"{format_ptbr_number(metrics['delta_v_start_pct'], 2)}% "
                f"(limite do equipamento: {format_ptbr_number(lim_st, 1)}%)."
            )
        if res.diagnostic and res.diagnostic.warnings:
            for warn in res.diagnostic.warnings:
                st.warning(warn)

    with tab_audit:
        _render_audit_tab(
            res,
            "2.2 Queda de tensão (MT)",
            "2_2_queda_mt",
            res.diagnostic.warnings if res.diagnostic else (),
        )

    with tab_guide:
        st.markdown(
            r"""
            - **Fórmula:** $k_v = \sqrt{3}(R\cos\varphi + X\sin\varphi)$
            - **Regime (6.2.7.1, p. 41):** queda máxima ≤ 5% da origem até o
              ponto de utilização.
            - **Partida (6.2.7.2, p. 41):** admite valor superior conforme
              norma/limite do equipamento (sem teto fixo de 10%).
            """
        )


def _page_mt_protection() -> None:
    st.title("Proteção e curto-circuito (MT)")
    st.caption(
        "Regra 300 kVA (5.3.1), Icu, falta mínima bifásica (6.3.3.5.1), "
        "suportabilidade da fase (6.2.6) e PE adiabático (Tab. 41–42) — "
        "ABNT NBR 14039:2003."
    )
    with st.sidebar:
        st.subheader("Parâmetros de proteção MT")
        s_sub = st.number_input(
            "Potência da subestação (kVA)",
            min_value=10.0,
            value=500.0,
            step=50.0,
            help="5.3.1 (p. 21): > 300 kVA exige disjuntor 50/51.",
        )
        device_label = st.selectbox(
            "Dispositivo geral MT",
            ["Disjuntor com relé 50/51", "Chave + fusível (+ DJ BT)"],
        )
        device_type = (
            "disjuntor_50_51"
            if device_label.startswith("Disjuntor")
            else "chave_fusivel"
        )
        icu_ka = st.number_input(
            "Icu do disjuntor/fusível (kA)",
            min_value=0.1,
            value=12.5,
            step=0.5,
        )
        icc_max_ka = st.number_input(
            "Icc trifásica máxima na barra (kA)",
            min_value=0.1,
            value=8.0,
            step=0.5,
        )
        icc_rem_ka = st.number_input(
            "Icc trifásica remota (kA)",
            min_value=0.1,
            value=6.0,
            step=0.5,
            help="Usada para estimar Icc_min,2F = (√3/2)·Icc_3F_remoto.",
        )
        i_pickup = st.number_input(
            "Ajuste de atuação I_pickup (A)",
            min_value=1.0,
            value=500.0,
            step=25.0,
        )
        s_fase = st.number_input(
            "Seção do condutor de fase MT (mm²)",
            min_value=10.0,
            value=35.0,
            step=5.0,
        )
        t_cc = st.number_input(
            "Tempo de eliminação da falta t_cc (s)",
            min_value=0.01,
            value=0.20,
            step=0.05,
            format="%.2f",
            help="Método adiabático válido somente para t <= 5,0 s (6.4.3.1.1).",
        )
        has_k_fab = st.checkbox("Informar fator k da fase (fabricante)", value=False)
        k_fab = st.number_input(
            "k da fase MT (A·s½/mm²)",
            min_value=10.0,
            value=143.0,
            step=5.0,
            disabled=not has_k_fab,
            help="6.2.6 (p. 41): sem tabela normativa; usar catálogo.",
        )
        pe_mat = st.selectbox("Material do PE", ["Cu", "Al"])
        pe_ins = st.selectbox("Isolação (Tab. 41/42)", ["EPR/XLPE", "PVC"])
        pe_sep = st.checkbox("PE separado (Tabela 41)", value=True)

    try:
        res = build_mt_protection_result(
            substation_kva=s_sub,
            device_type=device_type,
            icu_ka=icu_ka,
            icc_3f_max_ka=icc_max_ka,
            icc_3f_remote_ka=icc_rem_ka,
            i_pickup_a=i_pickup,
            phase_section_mm2=s_fase,
            t_cc_s=t_cc,
            k_phase_manufacturer=k_fab if has_k_fab else None,
            pe_material=pe_mat,
            pe_insulation=pe_ins,
            pe_separate=pe_sep,
        )
    except ValueError as exc:
        st.error(f"Parâmetros inválidos para proteção MT: {exc}")
        return

    metrics = extract_mt_protection_metrics(res)
    _render_verdict_banner(res)

    tab_res, tab_audit, tab_guide = st.tabs(
        ["Resultados", "Auditoria e relatório", "Como funciona?"]
    )
    with tab_res:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Icc_min,2F remota",
            f"{format_ptbr_number(metrics['icc_min_2f_ka'], 2)} kA",
        )
        c2.metric(
            "Fator k (PE)",
            f"{format_ptbr_number(metrics['k_pe'], 0)}",
        )
        c3.metric(
            "PE mín. adiabático",
            f"{format_ptbr_number(metrics['pe_s_min_mm2'], 2)} mm²",
        )
        c4.metric(
            "Tempo t_cc",
            f"{format_ptbr_number(t_cc, 2)} s",
        )
        if "i2t_demand_a2s" in metrics:
            st.info(
                "Fase MT (fabricante): "
                f"I²t = {format_eng_value(metrics['i2t_demand_a2s'], 'A²·s')} "
                f"vs k²S² = "
                f"{format_eng_value(metrics['k2s2_phase_a2s'], 'A²·s')}."
            )
        if res.diagnostic and res.diagnostic.warnings:
            for warn in res.diagnostic.warnings:
                st.warning(warn)

    with tab_audit:
        _render_audit_tab(
            res,
            "2.3 Proteção e curto-circuito (MT)",
            "2_3_protecao_mt",
            res.diagnostic.warnings if res.diagnostic else (),
        )

    with tab_guide:
        st.markdown(
            r"""
            - **Regra 300 kVA (5.3.1, p. 21):** $\le 300$ kVA admite chave +
              fusível (+ disjuntor BT) ou disjuntor 50/51; $> 300$ kVA exige
              exclusivamente disjuntor com relé 50/51.
            - **Capacidade (6.3.3.5.1, p. 51):** $I_{cu} \ge I_{cc,\max}$ e
              atuação garantida para $I_{cc,\min}$ (falta bifásica remota).
            - **Fase MT (6.2.6, p. 41):** sem tabela normativa de $k$; exige
              dado do fabricante para verificar $I^2 t \le k^2 S^2$.
            - **PE adiabático (6.4.3.1.1, p. 55–56):**
              $S_{\min} = \frac{\sqrt{I^2 t}}{k}$ válido para $t \le 5{,}0$ s
              (Tabelas 41 e 42).
            """
        )


def main() -> None:
    st.set_page_config(
        page_title="EngCalc — Auditoria Elétrica",
        layout="wide",
    )
    regime = st.session_state.get("voltage_regime")
    if regime is None:
        _page_regime_selector()
        return

    with st.sidebar:
        st.caption("Regime de tensão")
        if st.button("Trocar BT / MT", key="switch_regime", width="stretch"):
            st.session_state["voltage_regime"] = None
            st.rerun()

    if regime == "mt":
        mt_pages = {
            "2.1 Condutor MT": _page_mt_conductor,
            "2.2 Queda de tensão MT": _page_mt_voltage_drop,
            "2.3 Proteção MT": _page_mt_protection,
        }
        with st.sidebar:
            st.subheader("Seções MT")
            mt_choice = st.radio(
                "Navegação MT",
                list(mt_pages.keys()),
                label_visibility="collapsed",
            )
        mt_pages[mt_choice]()
        return

    pages = {
        "Visão Geral": _page_overview,
        "1.1 Condutor BT": _page_conductor,
        "1.2 Queda de Tensão": _page_voltage_drop,
        "1.3 Partida de Motor": _page_motor_start_unified,
        "1.4 Proteção e Disjuntor": _page_protection,
    }
    choice = st.sidebar.radio("Seções", list(pages.keys()))
    pages[choice]()


if __name__ == "__main__":
    main()
