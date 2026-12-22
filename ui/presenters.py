"""Camada testável de apresentação e orquestração da interface (`ui/`).

Mantém toda a formatação de tabelas, badges de status e montagem de
`InputValue` fora de `app/streamlit_app.py` para permitir testes unitários
rápidos sem depender de uma sessão ativa do Streamlit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from engcalc.conductor import load_ampacity_table, size_conductor
from engcalc.core import CalculationResult, InputValue, Origin, Status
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
from engcalc.protection import (
    check_motor_protection,
    short_circuit_current_3f_a,
)
from engcalc.voltage_drop import check_voltage_drop


@dataclass(frozen=True)
class CatalogEntry:
    """Item do catálogo exibido na visão geral do EngCalc."""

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


def format_status_badge(status: Status) -> tuple[str, str]:
    """Retorna `(rotulo_pt_br, tipo_alerta)` para renderização na interface."""

    return STATUS_META[status]


def get_catalog_entries() -> tuple[CatalogEntry, ...]:
    """Lista os módulos v1 disponíveis e os itens planejados para v2/v3."""

    return (
        CatalogEntry(
            "1.1",
            "Dimensionamento de condutor (BT)",
            "v1 — Elétrica BT",
            True,
            "Ampacidade corrigida e seção mínima (M01).",
        ),
        CatalogEntry(
            "1.2",
            "Queda de tensão em regime permanente",
            "v1 — Elétrica BT",
            True,
            "Queda unitária, L_max(Ib) e L*(Iz_corr) (M02).",
        ),
        CatalogEntry(
            "1.3",
            "Partida de motor (modo estático)",
            "v1 — Elétrica BT",
            True,
            "Gargalo rede/trafo/cabo e cenários 'e se' (M03).",
        ),
        CatalogEntry(
            "1.4",
            "Proteção e disjuntor do motor (BT)",
            "v1 — Elétrica BT",
            True,
            "Sobrecarga, partida, curto adiabático e Icu (M04).",
        ),
        CatalogEntry(
            "2.x",
            "Média tensão (ABNT NBR 14039)",
            "v2 — Planejado",
            False,
            "Foco em indústrias de médio porte.",
        ),
        CatalogEntry(
            "3.x",
            "Elementos de máquinas",
            "v3 — Planejado",
            False,
            "Engrenagem, eixo, rolamento, correia e junta.",
        ),
    )


def result_to_verifications_rows(result: CalculationResult) -> list[dict[str, str]]:
    """Converte `result.verifications` em linhas prontas para tabela."""

    rows: list[dict[str, str]] = []
    for item in result.verifications:
        label, _ = format_status_badge(item.status)
        val_txt = f"{item.value:.3f} {item.unit}" if item.value is not None else "—"
        if item.upper_limit is not None:
            lim_txt = f"≤ {item.upper_limit:.3f} {item.unit}"
        elif item.lower_limit is not None:
            lim_txt = f"≥ {item.lower_limit:.3f} {item.unit}"
        else:
            lim_txt = "—"
        margin_txt = f"{item.margin:+.3f}" if item.margin is not None else "—"
        rows.append(
            {
                "Critério": item.criterion,
                "Status": label,
                "Valor": val_txt,
                "Limite": lim_txt,
                "Margem": margin_txt,
            }
        )
    return rows


def result_to_inputs_rows(result: CalculationResult) -> list[dict[str, str]]:
    """Converte `result.inputs` em tabela de rastreabilidade de origem."""

    return [
        {
            "Entrada": inp.name,
            "Valor": f"{inp.value:.4g} {inp.unit}",
            "Origem": inp.origin.value,
            "Fonte": inp.source,
        }
        for inp in result.inputs
    ]


def build_conductor_result(
    ib_a: float,
    ft: float,
    fa: float,
    min_section_mm2: float,
    origin_ib: Origin = Origin.CATALOG,
) -> CalculationResult:
    """Monta entradas e executa o módulo `1.1` (condutor BT)."""

    table = load_ampacity_table()
    return size_conductor(
        design_current=InputValue(
            "Ib", ib_a, "A", origin_ib, "Entrada do usuário / WEG 11407291"
        ),
        temp_factor=InputValue(
            "FT", ft, "adim", Origin.STANDARD, "Guia Prysmian Rev. 9 Tab. 11"
        ),
        grouping_factor=InputValue(
            "FA", fa, "adim", Origin.STANDARD, "Guia Prysmian Rev. 9 Tab. 13"
        ),
        min_section=InputValue(
            "S_min", min_section_mm2, "mm²", Origin.STANDARD, "NBR 5410 (a confirmar)"
        ),
        table=table,
        scenario="Interface Streamlit — módulo 1.1",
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
    """Monta entradas e executa o módulo `1.2` (queda de tensão em regime)."""

    return check_voltage_drop(
        design_current=InputValue(
            "Ib", ib_a, "A", Origin.CATALOG, "Entrada do usuário / WEG 11407291"
        ),
        line_voltage=InputValue(
            "VL", line_voltage_v, "V", Origin.CATALOG, "Entrada do usuário"
        ),
        length=InputValue("L", length_m, "m", Origin.ASSUMED, "Entrada da tela"),
        power_factor=InputValue(
            "cos_phi", cos_phi, "adim", Origin.CATALOG, "Entrada do usuário"
        ),
        r_ohm_km=InputValue(
            "R_ca", r_ohm_km, "ohm/km", Origin.STANDARD, "Guia Prysmian Tab. 28"
        ),
        x_ohm_km=InputValue(
            "X", x_ohm_km, "ohm/km", Origin.STANDARD, "Guia Prysmian Tab. 28"
        ),
        drop_limit_pct=InputValue(
            "delta_V_lim",
            limit_pct,
            "%",
            Origin.ASSUMED,
            "NBR 5410 (a confirmar na norma)",
        ),
        iz_corr_a=iz_corr_a,
        scenario="Interface Streamlit — módulo 1.2",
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
    """Executa o módulo `1.3` (estático) e devolve cenários 'e se'."""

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
        scc_mva=InputValue("Scc", scc_mva, "MVA", Origin.ASSUMED, "Premissa rede"),
        r_x_network=InputValue("R_X_rede", 0.15, "adim", Origin.ASSUMED, "Típico"),
        trafo_kva=InputValue("S_tr", trafo_kva, "kVA", Origin.ASSUMED, "Trafo"),
        trafo_z_pct=InputValue("Z_tr", trafo_z_pct, "%", Origin.ASSUMED, "Trafo"),
        r_x_trafo=InputValue("R_X_tr", 0.25, "adim", Origin.ASSUMED, "Típico"),
        cable_length_m=InputValue("L", cable_length_m, "m", Origin.ASSUMED, "Tela"),
        cable_r_ohm_km=InputValue(
            "R_ca", cable_r_ohm_km, "ohm/km", Origin.STANDARD, "Prysmian Tab. 28"
        ),
        cable_x_ohm_km=InputValue(
            "X", cable_x_ohm_km, "ohm/km", Origin.STANDARD, "Prysmian Tab. 28"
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
            "NBR 5410 item 6.5.1.3.3 (a confirmar)",
        ),
        torque_safety_factor=InputValue(
            "FS_torque", 1.15, "adim", Origin.ASSUMED, "Didático"
        ),
        scenario="Interface Streamlit — módulo 1.3",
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
    """Executa o módulo `1.4` usando impedâncias coerentes com `1.3`."""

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
        iz_corr_a=InputValue("Iz_corr", iz_corr_a, "A", Origin.STANDARD, "M01"),
        cable_section_mm2=InputValue(
            "S", section_mm2, "mm²", Origin.STANDARD, "Cabo selecionado"
        ),
        k_thermal=InputValue(
            "k",
            115.0,
            "A·s^0.5/mm²",
            Origin.ASSUMED,
            "Cu PVC 70 °C (a confirmar na NBR 5410)",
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
            "Icu", breaker_icu_ka, "kA", Origin.ASSUMED, "Típico BT (refinar)"
        ),
        starting_current_a=InputValue(
            "Ip", starting_current_a, "A", Origin.CATALOG, "WEG 11407291"
        ),
        start_peak_factor=InputValue(
            "k_pico", 1.20, "adim", Origin.ASSUMED, "Margem conservadora"
        ),
        icc_bus_a=InputValue(
            "Icc_bus", icc_bus, "A", Origin.ASSUMED, "Rede + trafo (M03)"
        ),
        icc_end_a=InputValue(
            "Icc_fim", icc_end, "A", Origin.ASSUMED, "Rede + trafo + cabo (M03)"
        ),
        clearing_time_s=InputValue(
            "t_cc", clearing_time_s, "s", Origin.ASSUMED, "Limitador típico"
        ),
        scenario="Interface Streamlit — módulo 1.4",
    )


def scenarios_to_rows(
    scenarios: tuple[StartingMethodScenario, ...],
) -> list[dict[str, Any]]:
    """Converte cenários de partida em linhas amigáveis para tabela."""

    return [
        {
            "Método": s.method,
            "I_ef (A)": f"{s.effective_current_a:.1f}",
            "ΔV exata (%)": f"{s.delta_v_exact_pct:.2f}",
            "V_t (pu)": f"{s.terminal_voltage_pu:.3f}",
            "C_disp (N·m)": f"{s.available_torque_nm:.2f}",
            "C/C_c": f"{s.torque_margin_ratio:.2f}×",
            "t_est (s)": (
                f"{s.est_accel_time_s:.2f}" if s.est_accel_time_s is not None else "—"
            ),
            "Tensão": "OK" if s.voltage_ok else "Excede",
            "Torque": "OK" if s.torque_ok else "Baixo",
        }
        for s in scenarios
    ]
