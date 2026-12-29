"""Interface Streamlit do EngCalc — Núcleo Elétrico BT v1 (M06).

Separa apresentação (`app/`) da lógica testável (`ui/`) e dos cálculos de
engenharia puros (`engcalc/`).
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from engcalc.core import CalculationResult
from engcalc.voltage_drop import max_length_for_drop_m
from ui.presenters import (
    build_conductor_result,
    build_motor_start_bundle,
    build_motorlab_handoff_bundle,
    build_protection_result,
    build_voltage_drop_result,
    default_motorlab_sample_json,
    format_status_badge,
    get_catalog_entries,
    handoff_scenarios_to_rows,
    result_to_inputs_rows,
    result_to_verifications_rows,
    scenarios_to_rows,
)


def _render_status_banner(result: CalculationResult) -> None:
    label, kind = format_status_badge(result.status)
    text = f"Status consolidado ({result.module_id}): **{label}**"
    if kind == "success":
        st.success(text)
    elif kind == "warning":
        st.warning(text)
    elif kind == "error":
        st.error(text)
    else:
        st.info(text)


def _render_result_details(result: CalculationResult) -> None:
    _render_status_banner(result)
    st.subheader("Verificações")
    st.dataframe(result_to_verifications_rows(result), use_container_width=True)

    with st.expander("Rastreabilidade das entradas e premissas"):
        st.dataframe(result_to_inputs_rows(result), use_container_width=True)

    if result.diagnostic is not None:
        st.subheader("Diagnóstico")
        st.write(f"**Gargalo principal:** `{result.diagnostic.bottleneck}`")
        for warn in result.diagnostic.warnings:
            st.warning(warn)
        for alt in result.diagnostic.alternatives:
            st.write(f"- {alt}")

    with st.expander("Memorial passo a passo e limitações"):
        for step in result.steps:
            st.write(step)
        st.caption("Limitações:")
        for lim in result.limitations:
            st.write(f"- {lim}")


def _page_overview() -> None:
    st.title("EngCalc — Catálogo v1 (BT)")
    st.write(
        "Cálculos de engenharia elétrica em baixa tensão com rastreabilidade "
        "de origem (`catalogo`, `norma`, `assumida`). Motor base de referência: "
        "**WEG W22 IR3 Premium 7,5 kW (`11407291`, 380 V, 15,2 A)**."
    )
    st.info(
        "Cláusulas da ABNT NBR 5410 seguem sinalizadas como *a confirmar na "
        "norma*, e premissas provisórias de rede/disjuntor podem ser "
        "refinadas com catálogos reais."
    )
    rows = [
        {
            "Módulo": e.module_id,
            "Cálculo": e.title,
            "Escopo": e.scope,
            "Status": "Disponível" if e.available else "Planejado",
            "Resumo": e.note,
        }
        for e in get_catalog_entries()
    ]
    st.dataframe(rows, use_container_width=True)


def _page_conductor() -> None:
    st.title("1.1 — Dimensionamento de Condutor (BT)")
    c1, c2, c3, c4 = st.columns(4)
    ib_a = c1.number_input("Ib (A)", min_value=0.1, value=15.2, step=0.5)
    ft = c2.number_input("FT (temp.)", min_value=0.1, max_value=1.5, value=0.87)
    fa = c3.number_input("FA (agrup.)", min_value=0.1, max_value=1.0, value=0.65)
    s_min = c4.number_input("S_min (mm²)", min_value=1.5, value=2.5, step=0.5)

    res = build_conductor_result(ib_a, ft, fa, s_min)
    dmap = {d.name: d.value for d in res.derived}
    m1, m2, m3 = st.columns(3)
    m1.metric("Seção selecionada", f"{dmap['secao_mm2']:.1f} mm²")
    m2.metric("Iz corrigida", f"{dmap['Iz_corr']:.2f} A")
    m3.metric("Ib' (decisão)", f"{dmap['Ib_equiv']:.2f} A")
    _render_result_details(res)


def _page_voltage_drop() -> None:
    st.title("1.2 — Queda de Tensão em Regime Permanente")
    c1, c2, c3, c4 = st.columns(4)
    ib_a = c1.number_input("Ib (A)", min_value=0.1, value=15.2, step=0.5)
    v_l = c2.number_input("VL (V)", min_value=100.0, value=380.0, step=10.0)
    length_m = c3.number_input("L (m)", min_value=1.0, value=80.0, step=5.0)
    cos_phi = c4.number_input("cos φ", min_value=0.1, max_value=1.0, value=0.82)

    c5, c6, c7, c8 = st.columns(4)
    r_km = c5.number_input("R_ca (Ω/km)", min_value=0.0, value=3.69, step=0.1)
    x_km = c6.number_input("X (Ω/km)", min_value=0.0, value=0.17, step=0.01)
    lim_pct = c7.number_input("Limite (%)", min_value=0.5, value=4.0, step=0.5)
    iz_corr = c8.number_input("Iz_corr opcional (A)", min_value=0.1, value=20.36)

    res = build_voltage_drop_result(
        ib_a, v_l, length_m, cos_phi, r_km, x_km, lim_pct, iz_corr
    )
    dmap = {d.name: d.value for d in res.derived}
    m1, m2, m3 = st.columns(3)
    m1.metric("ΔV", f"{dmap['delta_V_pct']:.2f}% ({dmap['delta_V']:.2f} V)")
    m2.metric("L_max (Ib)", f"{dmap['L_max_Ib_m']:.1f} m")
    m3.metric("L* (Iz_corr)", f"{dmap['L_star_Iz_corr_m']:.1f} m")

    l_max = max_length_for_drop_m(v_l, ib_a, lim_pct, dmap["queda_unitaria"])
    xs = np.linspace(0.0, max(length_m * 1.4, l_max * 1.15), 80)
    ys = 100.0 * (dmap["queda_unitaria"] * ib_a * (xs / 1000.0)) / v_l
    fig, ax = plt.subplots(figsize=(6.8, 2.8))
    ax.plot(xs, ys, label="ΔV(L) para Ib", linewidth=2.0)
    ax.axhline(lim_pct, color="#c53030", linestyle="--", label=f"Limite {lim_pct}%")
    ax.scatter([length_m], [dmap["delta_V_pct"]], color="#2b6cb0", zorder=4)
    ax.set_xlabel("Comprimento L (m)")
    ax.set_ylabel("Queda de tensão (%)")
    ax.grid(alpha=0.25)
    ax.legend()
    st.pyplot(fig)
    plt.close(fig)

    _render_result_details(res)


def _page_motor_start() -> None:
    st.title("1.3 — Partida de Motor (Modo Estático)")
    c1, c2, c3, c4 = st.columns(4)
    v_l = c1.number_input("VL (V)", min_value=100.0, value=380.0, step=10.0)
    i_n = c2.number_input("In (A)", min_value=0.1, value=15.2, step=0.5)
    i_p = c3.number_input("Ip (A)", min_value=0.5, value=142.0, step=5.0)
    cos_p = c4.number_input("cos φ partida", min_value=0.05, max_value=1.0, value=0.30)

    c5, c6, c7, c8 = st.columns(4)
    scc = c5.number_input("Scc rede (MVA)", min_value=0.5, value=10.0, step=1.0)
    s_tr = c6.number_input("Trafo (kVA)", min_value=10.0, value=75.0, step=5.0)
    z_tr = c7.number_input("Z trafo (%)", min_value=1.0, value=4.0, step=0.25)
    length_m = c8.number_input("L cabo (m)", min_value=1.0, value=80.0, step=5.0)

    c9, c10, c11, c12 = st.columns(4)
    r_km = c9.number_input("R_ca (Ω/km)", min_value=0.0, value=3.69, step=0.1)
    x_km = c10.number_input("X (Ω/km)", min_value=0.0, value=0.17, step=0.01)
    lim_pct = c11.number_input("Limite partida (%)", min_value=1.0, value=10.0)
    soft_in = c12.number_input("Soft-Starter (×In)", min_value=1.5, value=3.0)

    res, scenarios = build_motor_start_bundle(
        v_l, i_n, i_p, cos_p, scc, s_tr, z_tr, length_m, r_km, x_km, lim_pct, soft_in
    )
    dmap = {d.name: d.value for d in res.derived}
    m1, m2, m3 = st.columns(3)
    m1.metric("ΔV fasorial exata (DOL)", f"{dmap['delta_V_exata_pct']:.2f}%")
    m2.metric("V terminal (DOL)", f"{dmap['V_terminal_pu']:.3f} pu")
    m3.metric("Gargalo", res.diagnostic.bottleneck if res.diagnostic else "—")

    st.subheader("Cenários 'e se' por método de partida")
    st.dataframe(scenarios_to_rows(scenarios), use_container_width=True)

    fig, ax = plt.subplots(figsize=(6.6, 2.7))
    labels = [s.method for s in scenarios]
    drops = [s.delta_v_exact_pct for s in scenarios]
    colors = ["#e45756" if not s.voltage_ok else "#2f855a" for s in scenarios]
    ax.bar(labels, drops, color=colors, width=0.52)
    ax.axhline(lim_pct, color="#c53030", linestyle="--", label=f"Limite {lim_pct}%")
    ax.set_ylabel("ΔV exata (%)")
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    st.pyplot(fig)
    plt.close(fig)

    _render_result_details(res)


def _page_motorlab_handoff() -> None:
    st.title("1.3d — Handoff Dinâmico MotorLab v1")
    st.caption(
        "Importa JSON no schema `motorlab.engcalc_contract.v1` com salvaguardas "
        "explícitas para `bus_drop`, `I²t` referido à linha e `SingleCage`."
    )
    c1, c2, c3 = st.columns(3)
    dv_cab = c1.number_input("ΔV cabo M03 (%)", min_value=0.0, value=6.57, step=0.1)
    k2s2 = c2.number_input(
        "k²S² cabo M04 (A²·s)", min_value=1.0, value=476100.0, step=1000.0
    )
    lim_pct = c3.number_input("Limite ΔV partida (%)", min_value=1.0, value=10.0)

    payload_text = st.text_area(
        "Payload JSON (motorlab.engcalc_contract.v1)",
        value=default_motorlab_sample_json(),
        height=240,
    )
    try:
        handoff, res, checks = build_motorlab_handoff_bundle(
            payload_text,
            cable_drop_m03_pct=dv_cab,
            cable_k2s2_a2s=k2s2,
            drop_limit_pct=lim_pct,
        )
    except ValueError as exc:
        st.error(f"Erro ao validar payload MotorLab v1: {exc}")
        return

    method_names = [sc.method_label for sc in handoff.scenarios]
    chosen = st.selectbox("Cenário ativo para verificação detalhada", method_names)
    handoff, res, checks = build_motorlab_handoff_bundle(
        payload_text,
        selected_method=chosen,
        cable_drop_m03_pct=dv_cab,
        cable_k2s2_a2s=k2s2,
        drop_limit_pct=lim_pct,
    )

    st.subheader("Comparação cruzada (MotorLab v1 × M03/M04)")
    st.dataframe(handoff_scenarios_to_rows(checks), use_container_width=True)

    active_sc = next(s for s in handoff.scenarios if s.method_label == chosen)
    if active_sc.curve_i_of_t:
        ts = [pt.get("t_s", 0.0) for pt in active_sc.curve_i_of_t]
        cur = [pt.get("i_a", 0.0) for pt in active_sc.curve_i_of_t]
        fig, ax = plt.subplots(figsize=(6.6, 2.6))
        ax.plot(ts, cur, marker="o", linewidth=2.0, color="#1b365d")
        ax.set_xlabel("Tempo (s)")
        ax.set_ylabel("Corrente de linha (A)")
        ax.set_title(f"Curva I(t) — {chosen} (SingleCage)")
        ax.grid(alpha=0.25)
        st.pyplot(fig)
        plt.close(fig)

    _render_result_details(res)


def _page_protection() -> None:
    st.title("1.4 — Proteção e Disjuntor do Motor (BT)")
    c1, c2, c3, c4 = st.columns(4)
    ib_a = c1.number_input("Ib (A)", min_value=0.1, value=15.2, step=0.5)
    iz_corr = c2.number_input("Iz_corr (A)", min_value=0.1, value=20.36, step=0.5)
    s_mm2 = c3.number_input("Seção S (mm²)", min_value=1.5, value=6.0, step=0.5)
    i_adj = c4.number_input("I_adj disjuntor (A)", min_value=0.1, value=15.2)

    c5, c6, c7, c8 = st.columns(4)
    k_mag = c5.number_input("k_mag (×I_adj)", min_value=1.0, value=13.0, step=0.5)
    icu_ka = c6.number_input("Icu (kA)", min_value=1.0, value=10.0, step=1.0)
    i_p = c7.number_input("Ip partida (A)", min_value=0.5, value=142.0, step=5.0)
    t_cc = c8.number_input("t_cc (s)", min_value=0.005, value=0.020, step=0.005)

    res = build_protection_result(
        ib_a, iz_corr, s_mm2, i_adj, k_mag, icu_ka, i_p, t_cc
    )
    dmap = {d.name: d.value for d in res.derived}
    m1, m2, m3 = st.columns(3)
    m1.metric("I²t demanda", f"{dmap['I2t_demanda'] / 1e3:.1f} ×10³ A²·s")
    m2.metric("k²S² cabo", f"{dmap['k2S2_cabo'] / 1e3:.1f} ×10³ A²·s")
    m3.metric("S_min adiabática", f"{dmap['S_min_cc_mm2']:.2f} mm²")

    fig, ax = plt.subplots(figsize=(5.8, 2.6))
    vals = [dmap["I2t_demanda"] / 1e3, dmap["k2S2_cabo"] / 1e3]
    ax.bar(["Demanda I²t", "Capacidade k²S²"], vals, color=["#e45756", "#2f855a"])
    ax.set_ylabel("×10³ A²·s")
    ax.grid(axis="y", alpha=0.25)
    st.pyplot(fig)
    plt.close(fig)

    _render_result_details(res)


def main() -> None:
    st.set_page_config(page_title="EngCalc v1", layout="wide")
    pages = {
        "Visão Geral": _page_overview,
        "1.1 Condutor BT": _page_conductor,
        "1.2 Queda de Tensão": _page_voltage_drop,
        "1.3 Partida Estática": _page_motor_start,
        "1.3d Handoff MotorLab": _page_motorlab_handoff,
        "1.4 Proteção e Disjuntor": _page_protection,
    }
    choice = st.sidebar.radio("Módulos EngCalc", list(pages.keys()))
    pages[choice]()


if __name__ == "__main__":
    main()
