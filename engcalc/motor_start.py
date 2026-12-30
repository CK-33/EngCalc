"""Módulo 1.3 — Partida de motor em BT, modo estático (M03).

Avalia a queda de tensão na partida considerando rede a montante, transformador
e cabo alimentador em série, decompõe a queda por elemento para diagnóstico de
gargalo e compara métodos de partida (direta, estrela-triângulo e soft-starter).

Também realiza checagem estática preliminar de conjugado e estimativa simples
de tempo de aceleração frente ao tempo de rotor bloqueado do motor.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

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

G_STANDARD = 9.80665

DEFAULT_START_STD = StandardRef(
    name="ABNT NBR 5410",
    edition="a confirmar na norma (ref. secundária: 2004 via apostila)",
    item="6.5.1.3.3 (limite de 10% na partida a confirmar na edição vigente)",
    source="EngCalc_Apostila_Teoria.pdf (fonte secundária)",
)


@dataclass(frozen=True)
class Impedance:
    """Impedância série por fase em ohms."""

    r_ohm: float
    x_ohm: float

    @property
    def magnitude(self) -> float:
        return math.hypot(self.r_ohm, self.x_ohm)


@dataclass(frozen=True)
class StartingMethodScenario:
    """Resultado resumido de um cenário 'e se' de método de partida."""

    method: str
    current_factor: float
    torque_factor: float
    effective_current_a: float
    delta_v_lin_pct: float
    delta_v_exact_pct: float
    terminal_voltage_pu: float
    available_torque_nm: float
    torque_margin_ratio: float
    est_accel_time_s: float | None
    voltage_ok: bool
    torque_ok: bool


def network_impedance_ohm(
    line_voltage_v: float,
    scc_mva: float,
    r_over_x: float = 0.15,
) -> Impedance:
    """Calcula a impedância equivalente da rede por fase a partir de `Scc`."""

    if line_voltage_v <= 0.0:
        raise ValueError("line_voltage_v deve ser positivo.")
    if scc_mva <= 0.0:
        raise ValueError("scc_mva deve ser positivo.")
    if r_over_x < 0.0:
        raise ValueError("r_over_x não pode ser negativo.")

    z_mag = (line_voltage_v**2) / (scc_mva * 1.0e6)
    x_ohm = z_mag / math.sqrt(1.0 + r_over_x**2)
    r_ohm = r_over_x * x_ohm
    return Impedance(r_ohm=r_ohm, x_ohm=x_ohm)


def transformer_impedance_ohm(
    line_voltage_v: float,
    rating_kva: float,
    z_percent: float,
    r_over_x: float = 0.25,
) -> Impedance:
    """Calcula a impedância série do transformador referida ao secundário BT."""

    if line_voltage_v <= 0.0:
        raise ValueError("line_voltage_v deve ser positivo.")
    if rating_kva <= 0.0:
        raise ValueError("rating_kva deve ser positivo.")
    if z_percent <= 0.0:
        raise ValueError("z_percent deve ser positivo.")
    if r_over_x < 0.0:
        raise ValueError("r_over_x não pode ser negativo.")

    z_mag = (z_percent / 100.0) * (line_voltage_v**2) / (rating_kva * 1.0e3)
    x_ohm = z_mag / math.sqrt(1.0 + r_over_x**2)
    r_ohm = r_over_x * x_ohm
    return Impedance(r_ohm=r_ohm, x_ohm=x_ohm)


def cable_impedance_ohm(
    length_m: float,
    r_ohm_km: float,
    x_ohm_km: float,
) -> Impedance:
    """Calcula a impedância série do cabo alimentador convertendo `m -> km`."""

    if length_m <= 0.0:
        raise ValueError("length_m deve ser positivo.")
    if r_ohm_km < 0.0 or x_ohm_km < 0.0:
        raise ValueError("r_ohm_km e x_ohm_km não podem ser negativos.")

    length_km = length_m / 1000.0
    return Impedance(r_ohm=r_ohm_km * length_km, x_ohm=x_ohm_km * length_km)


def linearized_drop_pct(
    line_voltage_v: float,
    current_a: float,
    impedance: Impedance,
    cos_phi: float,
) -> float:
    """Queda de tensão percentual aproximada pela projeção em fase (3F)."""

    if not (0.0 < cos_phi <= 1.0):
        raise ValueError("cos_phi deve estar em (0, 1].")
    sin_phi = math.sqrt(max(0.0, 1.0 - cos_phi * cos_phi))
    dv_v = (
        math.sqrt(3.0)
        * current_a
        * (impedance.r_ohm * cos_phi + impedance.x_ohm * sin_phi)
    )
    return 100.0 * dv_v / line_voltage_v


def exact_phasor_start(
    line_voltage_v: float,
    locked_rotor_current_a: float,
    cos_phi_start: float,
    total_impedance: Impedance,
    current_factor: float = 1.0,
) -> tuple[float, float, float]:
    """Calcula `(v_terminal_pu, delta_v_exact_pct, effective_current_a)`.

    Usa o divisor de tensão fasorial entre `Z_tot` e a impedância equivalente
    de rotor bloqueado do motor (ajustada por `current_factor` quando aplicável).
    """

    if current_factor <= 0.0:
        raise ValueError("current_factor deve ser positivo.")
    if locked_rotor_current_a <= 0.0:
        raise ValueError("locked_rotor_current_a deve ser positivo.")

    sin_phi = math.sqrt(max(0.0, 1.0 - cos_phi_start * cos_phi_start))
    i_base = locked_rotor_current_a * current_factor
    z_m_mag = line_voltage_v / (math.sqrt(3.0) * i_base)
    z_m = complex(z_m_mag * cos_phi_start, z_m_mag * sin_phi)
    z_s = complex(total_impedance.r_ohm, total_impedance.x_ohm)

    v_pu = abs(z_m) / abs(z_s + z_m)
    dv_exact_pct = 100.0 * (1.0 - v_pu)
    i_eff = i_base * v_pu
    return v_pu, dv_exact_pct, i_eff


def estimate_accel_time_s(
    total_inertia_kg_m2: float,
    rated_speed_rpm: float,
    available_torque_nm: float,
    load_torque_nm: float,
) -> float | None:
    """Estimativa estática preliminar de aceleração `J * omega_n / T_liq`.

    Retorna `None` se o conjugado líquido for não positivo (motor não parte).
    """

    if total_inertia_kg_m2 <= 0.0:
        raise ValueError("total_inertia_kg_m2 deve ser positivo.")
    if rated_speed_rpm <= 0.0:
        raise ValueError("rated_speed_rpm deve ser positivo.")

    net_torque = available_torque_nm - load_torque_nm
    if net_torque <= 0.0:
        return None
    omega_n = 2.0 * math.pi * rated_speed_rpm / 60.0
    return total_inertia_kg_m2 * omega_n / net_torque


def compare_starting_methods(
    line_voltage_v: float,
    rated_current_a: float,
    locked_rotor_current_a: float,
    cos_phi_start: float,
    total_impedance: Impedance,
    locked_rotor_torque_nm: float,
    load_start_torque_nm: float,
    total_inertia_kg_m2: float,
    rated_speed_rpm: float,
    drop_limit_pct: float = 10.0,
    torque_safety_factor: float = 1.15,
    soft_starter_limit_in: float = 3.0,
) -> tuple[StartingMethodScenario, ...]:
    """Compara partida direta, estrela-triângulo e soft-starter no mesmo circuito."""

    if rated_current_a <= 0.0:
        raise ValueError("rated_current_a deve ser positivo.")
    ip_in = locked_rotor_current_a / rated_current_a
    k_soft = min(1.0, soft_starter_limit_in / ip_in)

    methods = (
        ("Direta (DOL)", 1.0, 1.0),
        ("Estrela-Triângulo (Y-Δ)", 1.0 / 3.0, 1.0 / 3.0),
        (f"Soft-Starter ({soft_starter_limit_in:.1f}×In)", k_soft, k_soft**2),
    )

    scenarios: list[StartingMethodScenario] = []
    for name, k_i, k_t in methods:
        i_nom_start = locked_rotor_current_a * k_i
        dv_lin = linearized_drop_pct(
            line_voltage_v, i_nom_start, total_impedance, cos_phi_start
        )
        v_pu, dv_exact, i_eff = exact_phasor_start(
            line_voltage_v=line_voltage_v,
            locked_rotor_current_a=locked_rotor_current_a,
            cos_phi_start=cos_phi_start,
            total_impedance=total_impedance,
            current_factor=k_i,
        )
        c_disp = locked_rotor_torque_nm * k_t * (v_pu**2)
        c_req = load_start_torque_nm * torque_safety_factor
        t_margin = c_disp / load_start_torque_nm if load_start_torque_nm > 0 else 99.0
        t_acc = estimate_accel_time_s(
            total_inertia_kg_m2=total_inertia_kg_m2,
            rated_speed_rpm=rated_speed_rpm,
            available_torque_nm=c_disp,
            load_torque_nm=load_start_torque_nm,
        )
        scenarios.append(
            StartingMethodScenario(
                method=name,
                current_factor=k_i,
                torque_factor=k_t,
                effective_current_a=i_eff,
                delta_v_lin_pct=dv_lin,
                delta_v_exact_pct=dv_exact,
                terminal_voltage_pu=v_pu,
                available_torque_nm=c_disp,
                torque_margin_ratio=t_margin,
                est_accel_time_s=t_acc,
                voltage_ok=dv_exact <= drop_limit_pct,
                torque_ok=c_disp >= c_req,
            )
        )
    return tuple(scenarios)


def check_motor_start_static(
    line_voltage: InputValue,
    rated_current: InputValue,
    locked_rotor_current: InputValue,
    cos_phi_start: InputValue,
    scc_mva: InputValue,
    r_x_network: InputValue,
    trafo_kva: InputValue,
    trafo_z_pct: InputValue,
    r_x_trafo: InputValue,
    cable_length_m: InputValue,
    cable_r_ohm_km: InputValue,
    cable_x_ohm_km: InputValue,
    rated_speed_rpm: InputValue,
    locked_rotor_torque_nm: InputValue,
    load_start_torque_nm: InputValue,
    motor_inertia_kg_m2: InputValue,
    load_inertia_kg_m2: InputValue,
    locked_rotor_time_hot_s: InputValue,
    drop_limit_pct: InputValue,
    torque_safety_factor: InputValue,
    standard: StandardRef = DEFAULT_START_STD,
    scenario: str = "WEG W22 7,5 kW — partida direta estática",
) -> CalculationResult:
    """Executa o módulo 1.3 (partida estática) e gera diagnóstico de gargalo."""

    v_l = float(line_voltage.value)
    i_p = float(locked_rotor_current.value)
    cos_p = float(cos_phi_start.value)
    lim_pct = float(drop_limit_pct.value)
    c_p = float(locked_rotor_torque_nm.value)
    c_load = float(load_start_torque_nm.value)
    fs_t = float(torque_safety_factor.value)
    j_tot = float(motor_inertia_kg_m2.value) + float(load_inertia_kg_m2.value)
    n_n = float(rated_speed_rpm.value)
    t_rb_hot = float(locked_rotor_time_hot_s.value)

    z_net = network_impedance_ohm(v_l, float(scc_mva.value), float(r_x_network.value))
    z_tr = transformer_impedance_ohm(
        v_l, float(trafo_kva.value), float(trafo_z_pct.value), float(r_x_trafo.value)
    )
    z_cab = cable_impedance_ohm(
        float(cable_length_m.value),
        float(cable_r_ohm_km.value),
        float(cable_x_ohm_km.value),
    )
    z_tot = Impedance(
        r_ohm=z_net.r_ohm + z_tr.r_ohm + z_cab.r_ohm,
        x_ohm=z_net.x_ohm + z_tr.x_ohm + z_cab.x_ohm,
    )

    dv_net = linearized_drop_pct(v_l, i_p, z_net, cos_p)
    dv_tr = linearized_drop_pct(v_l, i_p, z_tr, cos_p)
    dv_cab = linearized_drop_pct(v_l, i_p, z_cab, cos_p)
    dv_lin_sum = dv_net + dv_tr + dv_cab

    v_pu, dv_exact, i_eff = exact_phasor_start(v_l, i_p, cos_p, z_tot, 1.0)
    c_disp = c_p * (v_pu**2)
    c_req = c_load * fs_t
    t_acc = estimate_accel_time_s(j_tot, n_n, c_disp, c_load)

    inputs = (
        line_voltage,
        rated_current,
        locked_rotor_current,
        cos_phi_start,
        scc_mva,
        r_x_network,
        trafo_kva,
        trafo_z_pct,
        r_x_trafo,
        cable_length_m,
        cable_r_ohm_km,
        cable_x_ohm_km,
        rated_speed_rpm,
        locked_rotor_torque_nm,
        load_start_torque_nm,
        motor_inertia_kg_m2,
        load_inertia_kg_m2,
        locked_rotor_time_hot_s,
        drop_limit_pct,
        torque_safety_factor,
    )

    derived = (
        DerivedValue("R_total", z_tot.r_ohm, "ohm", "R_rede + R_tr + R_cabo"),
        DerivedValue("X_total", z_tot.x_ohm, "ohm", "X_rede + X_tr + X_cabo"),
        DerivedValue("delta_V_rede_pct", dv_net, "%", "projeção em fase"),
        DerivedValue("delta_V_trafo_pct", dv_tr, "%", "projeção em fase"),
        DerivedValue("delta_V_cabo_pct", dv_cab, "%", "projeção em fase"),
        DerivedValue("delta_V_lin_pct", dv_lin_sum, "%", "soma linear"),
        DerivedValue("delta_V_exata_pct", dv_exact, "%", "100*(1 - |Zm|/|Zs+Zm|)"),
        DerivedValue("V_terminal_pu", v_pu, "pu", "|Zm| / |Zs + Zm|"),
        DerivedValue("Ip_efetiva", i_eff, "A", "Ip * V_terminal_pu"),
        DerivedValue("C_disp_partida", c_disp, "N·m", "Cp * V_terminal_pu^2"),
        DerivedValue("J_total", j_tot, "kg·m²", "J_motor + J_carga"),
        DerivedValue(
            "t_partida_est_s",
            t_acc if t_acc is not None else float("inf"),
            "s",
            "J_tot * omega_n / (C_disp - C_carga)",
        ),
    )

    vd_margin = lim_pct - dv_exact
    vd_status = Status.PASS if dv_exact <= lim_pct else Status.FAIL
    t_margin = c_disp - c_req
    torque_status = Status.PASS if c_disp >= c_req else Status.FAIL
    time_ok = t_acc is not None and t_acc <= t_rb_hot
    time_status = Status.PASS if time_ok else Status.FAIL

    verifications = (
        Verification(
            criterion="queda_tensao_partida",
            status=vd_status,
            value=dv_exact,
            unit="%",
            standard=standard,
            upper_limit=lim_pct,
            margin=vd_margin,
            assumptions=(
                "Cálculo fasorial exato de divisor de tensão no instante inicial.",
                "Rede, trafo e cabo com parâmetros constantes em regime senoidal.",
            ),
            warnings=(
                f"Soma linear: {dv_lin_sum:.2f}% vs. fasorial exata: {dv_exact:.2f}%.",
                f"Margem para limite: {vd_margin:.2f} p.p.",
            ),
        ),
        Verification(
            criterion="conjugado_partida",
            status=torque_status,
            value=c_disp,
            unit="N·m",
            lower_limit=c_req,
            margin=t_margin,
            assumptions=(
                "Conjugado de partida escala com V² nos terminais do motor.",
                f"Fator de segurança adotado: {fs_t:.2f} sobre C_carga.",
            ),
            warnings=(f"Relação C_disp / C_carga = {c_disp / c_load:.2f}x.",),
        ),
        Verification(
            criterion="tempo_aceleracao_preliminar",
            status=time_status,
            value=t_acc if t_acc is not None else float("inf"),
            unit="s",
            upper_limit=t_rb_hot,
            margin=(t_rb_hot - t_acc) if t_acc is not None else None,
            assumptions=(
                "Aproximação estática com conjugado constante (não integra C(ω)).",
            ),
            warnings=("Não substitui o modelo dinâmico do MotorLab (gate da v1).",),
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
    )

    status = consolidate_status(
        verifications=verifications,
        inputs=inputs,
        required_criteria=(
            "queda_tensao_partida",
            "conjugado_partida",
            "tempo_aceleracao_preliminar",
        ),
    )

    parts = [
        ("rede", dv_net),
        ("transformador", dv_tr),
        ("cabo", dv_cab),
    ]
    parts_sorted = sorted(parts, key=lambda item: item[1], reverse=True)
    top_element, _ = parts_sorted[0]
    bottleneck = top_element if vd_status == Status.FAIL else "nenhum"

    diag_items = tuple(
        DiagnosticItem(
            element=el,
            delta_v_pct=val,
            share_pct=(100.0 * val / dv_lin_sum) if dv_lin_sum > 0 else 0.0,
            note=f"Contribuição linear na partida direta ({i_p:.1f} A).",
        )
        for el, val in parts
    )
    if vd_status == Status.FAIL:
        alts = (
            "Usar partida reduzida (estrela-triângulo ou soft-starter).",
            f"Atuar prioritariamente em '{top_element}' (maior fração da queda).",
        )
    else:
        alts = (
            "Avaliar cenários estrela-triângulo e soft-starter para menor impacto.",
            "Validar curva dinâmica C(ω) × t no MotorLab antes da v1 final.",
        )

    diagnostic = Diagnostic(
        bottleneck=bottleneck,
        items=diag_items,
        alternatives=alts,
        warnings=(
            "Estimativa de tempo estática; curvas dinâmicas vêm do MotorLab.",
            "Ip/In efetiva caiu pela queda na própria impedância da rede.",
        ),
    )

    t_acc_str = f"{t_acc:.2f} s" if t_acc is not None else "não parte"
    steps = (
        f"1. Impedâncias: R_tot={z_tot.r_ohm:.4f} Ω, X_tot={z_tot.x_ohm:.4f} Ω.",
        f"2. Queda linear: rede={dv_net:.2f}%, trafo={dv_tr:.2f}%, cabo={dv_cab:.2f}% "
        f"(soma={dv_lin_sum:.2f}%).",
        f"3. Queda fasorial exata: dV={dv_exact:.2f}% (V_t={v_pu:.3f} pu, "
        f"Ip_ef={i_eff:.1f} A).",
        f"4. Conjugado: C_disp={c_disp:.2f} N·m vs. C_req={c_req:.2f} N·m.",
        f"5. Tempo preliminar: t_est={t_acc_str} "
        f"vs. rotor bloq. quente={t_rb_hot:.1f} s.",
    )

    hypotheses = (
        "Modelo estático trifásico equilibrado no instante inicial (s = 1).",
        "Impedâncias constantes de rede, transformador e cabo.",
        "Conjugado de partida proporcional a V² nos terminais.",
        "Tempo de aceleração estimado por conjugado líquido constante.",
    )

    limitations = (
        "Não integra equação mecânica J·dω/dt = C_m(ω) - C_c(ω) (ver MotorLab).",
        "Limite de 10% na partida precisa ser confirmado na NBR 5410 vigente.",
        "Scc, transformador, cos φ_p e carga são premissas explícitas assumidas.",
        "Proteção térmica e magnética será verificada no módulo 1.4.",
    )

    return CalculationResult(
        module_id="1.3",
        problem=(
            "Verificar queda de tensão estática na partida direta, identificar o "
            "gargalo (rede, trafo ou cabo) e estimar conjugado e aceleração."
        ),
        hypotheses=hypotheses,
        standard=standard,
        inputs=inputs,
        derived=derived,
        steps=steps,
        verifications=verifications,
        status=status,
        limitations=limitations,
        diagnostic=diagnostic,
        scenario=scenario,
    )


def default_weg_w22_7k5_start_inputs() -> dict[str, InputValue]:
    """Entradas para o WEG W22 7,5 kW (11407291) com premissas explícitas."""

    cn_nm = 4.12 * G_STANDARD
    cp_nm = 2.60 * cn_nm
    c_load_nm = 0.20 * cn_nm

    return {
        "line_voltage": InputValue(
            "VL", 380.0, "V", Origin.CATALOG, "WEG catálogo oficial 11407291 (weg.net)"
        ),
        "rated_current": InputValue(
            "In", 15.2, "A", Origin.CATALOG, "WEG catálogo oficial 11407291 (weg.net)"
        ),
        "locked_rotor_current": InputValue(
            "Ip", 142.0, "A", Origin.CATALOG, "WEG catálogo oficial 11407291 (weg.net)"
        ),
        "cos_phi_start": InputValue(
            "cos_phi_p",
            0.30,
            "adim",
            Origin.ASSUMED,
            "Premissa típica de motor de indução em rotor bloqueado",
        ),
        "scc_mva": InputValue(
            "Scc",
            10.0,
            "MVA",
            Origin.ASSUMED,
            "Premissa explícita de rede BT industrial leve a montante",
        ),
        "r_x_network": InputValue(
            "R_X_rede",
            0.15,
            "adim",
            Origin.ASSUMED,
            "Premissa típica para sistema de distribuição a montante",
        ),
        "trafo_kva": InputValue(
            "S_tr",
            75.0,
            "kVA",
            Origin.ASSUMED,
            "Premissa explícita de transformador 13,8 kV / 380 V típico",
        ),
        "trafo_z_pct": InputValue(
            "Z_tr",
            4.0,
            "%",
            Origin.ASSUMED,
            "Premissa típica de impedância percentual para trafo 75 kVA",
        ),
        "r_x_trafo": InputValue(
            "R_X_tr",
            0.25,
            "adim",
            Origin.ASSUMED,
            "Premissa típica para transformador de distribuição em BT",
        ),
        "cable_length_m": InputValue(
            "L",
            80.0,
            "m",
            Origin.ASSUMED,
            "Caso base provisório herdado do módulo M02",
        ),
        "cable_r_ohm_km": InputValue(
            "R_ca",
            3.69,
            "ohm/km",
            Origin.STANDARD,
            "Guia Prysmian Rev. 9 Tab. 28 (cabo 6 mm², PVC 70 °C)",
        ),
        "cable_x_ohm_km": InputValue(
            "X",
            0.17,
            "ohm/km",
            Origin.STANDARD,
            "Guia Prysmian Rev. 9 Tab. 28 (cabo 6 mm², PVC 70 °C)",
        ),
        "rated_speed_rpm": InputValue(
            "n_n",
            1775.0,
            "rpm",
            Origin.CATALOG,
            "WEG catálogo oficial 11407291 (weg.net)",
        ),
        "locked_rotor_torque_nm": InputValue(
            "Cp",
            cp_nm,
            "N·m",
            Origin.CATALOG,
            "WEG 11407291: Cp/Cn = 2,60 e Cn = 4,12 kgf·m",
        ),
        "load_start_torque_nm": InputValue(
            "C_carga_partida",
            c_load_nm,
            "N·m",
            Origin.ASSUMED,
            "Premissa explícita: bomba centrífuga (20% de Cn na partida)",
        ),
        "motor_inertia_kg_m2": InputValue(
            "J_motor",
            0.0563,
            "kg·m²",
            Origin.CATALOG,
            "WEG catálogo oficial 11407291 (weg.net)",
        ),
        "load_inertia_kg_m2": InputValue(
            "J_carga",
            0.0563,
            "kg·m²",
            Origin.ASSUMED,
            "Premissa explícita: inércia da carga igual à do motor (1×J_m)",
        ),
        "locked_rotor_time_hot_s": InputValue(
            "t_rb_quente",
            8.0,
            "s",
            Origin.CATALOG,
            "WEG catálogo oficial 11407291 (14 s frio / 8 s quente)",
        ),
        "drop_limit_pct": InputValue(
            "delta_V_part_lim",
            10.0,
            "%",
            Origin.ASSUMED,
            "ABNT NBR 5410 item 6.5.1.3.3 (a confirmar na norma)",
        ),
        "torque_safety_factor": InputValue(
            "FS_torque",
            1.15,
            "adim",
            Origin.ASSUMED,
            "Premissa didática de margem mínima de conjugado na partida",
        ),
    }
