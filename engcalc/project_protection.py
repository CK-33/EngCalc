"""Avaliação de partida de motor (1.3) e proteção/curto (1.4 e 2.3) no projeto (M16).

Complementa `project_engine.py` (M15, que integra BT 1.1+1.2 e MT 2.1+2.2) com
verificações de segurança sobre o grafo `engcalc.project.v1`:
- BT 1.3: comparação de métodos de partida (DOL, Y-Δ, Soft-Starter) via divisor
  fasorial complexo exato (`motor_start.py`).
- BT 1.4: coordenação de sobrecarga (`Ib <= Ir <= Iz_corr`), `Icu >= Icc_bus` e
  suportabilidade adiabática (`protection.py`), sinalizando explicitamente
  `t_cc > 5,0 s` como `nao_verificado`.
- MT 2.3: regra dos 300 kVA (5.3.1), `Icu >= Icc_max`, falta bifásica mínima,
  curto de fase e PE adiabático (`mt_protection.py`).

Módulo 100% aditivo — não altera nenhum arquivo da Fase 1, M14 ou M15.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from engcalc.core import Status
from engcalc.motor_start import (
    Impedance,
    StartingMethodScenario,
    cable_impedance_ohm,
    compare_starting_methods,
    network_impedance_ohm,
    transformer_impedance_ohm,
)
from engcalc.mt_protection import evaluate_mt_protection
from engcalc.project_model import (
    Bus,
    BusLoadSummary,
    Circuit,
    Project,
    ProjectValidationError,
    aggregate_bus_loads,
    validate_project,
)
from engcalc.protection import (
    adiabatic_max_time_s,
    adiabatic_min_section_mm2,
)

_STATUS_RANK = {
    Status.PASS.value: 0,
    Status.PASS_WITH_ASSUMPTIONS.value: 1,
    Status.NOT_VERIFIED.value: 2,
    Status.FAIL.value: 3,
}


@dataclass(frozen=True)
class GridSafetyParams:
    """Parâmetros explícitos de rede/subestação para partida e curto-circuito."""

    substation_kva: float = 500.0
    scc_mva: float = 25.0
    r_x_network: float = 0.20
    trafo_z_pct: float = 4.5
    r_x_trafo: float = 0.25
    bt_icc_bus_ka: float = 16.0
    bt_clearing_time_s: float = 0.15
    bt_k_pvc: float = 115.0
    bt_k_xlpe: float = 143.0
    bt_drop_limit_start_pct: float = 10.0
    bt_torque_safety_factor: float = 1.15
    bt_load_torque_ratio: float = 0.35
    mt_icc_3f_max_ka: float = 10.0
    mt_icc_3f_remote_ka: float = 8.0
    mt_icc_min_2f_ka: float = 6.9
    mt_k_phase_manufacturer: float = 143.0
    mt_t_cc_s: float = 0.5
    mt_i_pickup_a: float = 120.0


@dataclass(frozen=True)
class SafetyEvalReport:
    """Resultado de partida e/ou proteção para um circuito do projeto."""

    circuit_id: str
    circuit_name: str
    level: str
    status: str
    module_ids: tuple[str, ...]
    checks: dict[str, Any] = field(default_factory=dict)
    starting_scenarios: tuple[StartingMethodScenario, ...] = ()


@dataclass(frozen=True)
class ProjectSafetyReport:
    """Resumo consolidado de segurança (1.3, 1.4 e 2.3) do projeto inteiro."""

    bus_loads: dict[str, BusLoadSummary]
    circuit_reports: tuple[SafetyEvalReport, ...]
    overall_status: str
    failing_circuit_ids: tuple[str, ...]
    not_verified_circuit_ids: tuple[str, ...]
    summary_counts: dict[str, int]


def _worst_status(statuses: list[str]) -> str:
    if not statuses:
        return Status.NOT_VERIFIED.value
    return max(statuses, key=lambda s: _STATUS_RANK.get(s, 2))


def _circuit_ib_a(
    circuit: Circuit,
    project: Project,
    bus_loads: dict[str, BusLoadSummary],
) -> float:
    bus = project._bus_map()[circuit.from_bus_id]
    if circuit.to_bus_id is not None:
        s_kva = bus_loads[circuit.to_bus_id].s_total_kva * circuit.demand_factor
    elif circuit.motor_id is not None:
        m = project._motor_map()[circuit.motor_id]
        s_kva = (m.electrical_active_power_kw * circuit.demand_factor) / m.power_factor
    else:
        s_kva = (circuit.active_power_kw * circuit.demand_factor) / circuit.power_factor
    if bus.system == "3F":
        return s_kva / (math.sqrt(3.0) * bus.voltage_kv)
    return s_kva / bus.voltage_kv


def _eval_bt_safety(
    circuit: Circuit,
    bus: Bus,
    project: Project,
    ib_a: float,
    params: GridSafetyParams,
    iz_corr_override_a: float | None = None,
) -> SafetyEvalReport:
    prot = project._protection_map().get(circuit.protection_id or "")
    cable = project._cable_map().get(circuit.cable_id or "")
    if prot is None or cable is None:
        return SafetyEvalReport(
            circuit_id=circuit.id,
            circuit_name=circuit.name,
            level="BT",
            status=Status.NOT_VERIFIED.value,
            module_ids=("1.4",),
            checks={"reason": "Circuito BT sem proteção ou cabo vinculado."},
        )

    statuses: list[str] = []
    checks: dict[str, Any] = {"design_current_a": round(ib_a, 4)}
    module_ids: list[str] = ["1.4"]

    # 1) Sobrecarga: Ib <= Ir (e Ir <= Iz_corr quando fornecido)
    ib_le_ir = ib_a <= prot.rated_current_a + 1e-9
    checks["ib_le_ir"] = ib_le_ir
    checks["breaker_rated_a"] = prot.rated_current_a
    if not ib_le_ir:
        statuses.append(Status.FAIL.value)
    elif iz_corr_override_a is not None:
        ir_le_iz = prot.rated_current_a <= iz_corr_override_a + 1e-9
        checks["iz_corr_a"] = round(iz_corr_override_a, 4)
        checks["ir_le_iz"] = ir_le_iz
        statuses.append(Status.PASS.value if ir_le_iz else Status.FAIL.value)
    else:
        statuses.append(Status.PASS_WITH_ASSUMPTIONS.value)

    # 2) Capacidade de interrupção: Icu >= Icc_bus
    icu_ok = prot.icu_ka >= params.bt_icc_bus_ka - 1e-9
    checks["icu_ka"] = prot.icu_ka
    checks["icc_bus_ka"] = params.bt_icc_bus_ka
    checks["icu_ok"] = icu_ok
    statuses.append(Status.PASS.value if icu_ok else Status.FAIL.value)

    # 3) Suportabilidade adiabática (com guarda explícita para t_cc > 5,0 s)
    t_cc = (
        prot.clearing_time_s
        if prot.clearing_time_s is not None
        else params.bt_clearing_time_s
    )
    k_val = params.bt_k_pvc if cable.insulation == "PVC" else params.bt_k_xlpe
    icc_a = params.bt_icc_bus_ka * 1000.0
    checks["clearing_time_s"] = t_cc
    checks["k_thermal"] = k_val

    if t_cc > 5.0:
        checks["adiabatic_status"] = Status.NOT_VERIFIED.value
        checks["adiabatic_note"] = "t_cc > 5,0 s fora do domínio adiabático."
        statuses.append(Status.NOT_VERIFIED.value)
    else:
        s_min = adiabatic_min_section_mm2(icc_a, t_cc, k_val)
        t_max = adiabatic_max_time_s(cable.section_mm2, k_val, icc_a)
        adia_ok = t_max >= t_cc - 1e-12
        checks["s_min_mm2"] = round(s_min, 2)
        checks["t_max_s"] = round(t_max, 4)
        checks["adiabatic_ok"] = adia_ok
        statuses.append(Status.PASS.value if adia_ok else Status.FAIL.value)

    # 4) Partida de motor (BT 1.3) quando o circuito alimenta um MotorLoad
    scenarios: tuple[StartingMethodScenario, ...] = ()
    if circuit.motor_id is not None:
        module_ids.insert(0, "1.3")
        motor = project._motor_map()[circuit.motor_id]
        v_ll = bus.voltage_kv * 1000.0
        z_net = network_impedance_ohm(v_ll, params.scc_mva, params.r_x_network)
        z_tr = transformer_impedance_ohm(
            v_ll, params.substation_kva, params.trafo_z_pct, params.r_x_trafo
        )
        z_cb = cable_impedance_ohm(cable.length_m, cable.r_ohm_km, cable.x_ohm_km)
        z_tot = Impedance(
            z_net.r_ohm + z_tr.r_ohm + z_cb.r_ohm,
            z_net.x_ohm + z_tr.x_ohm + z_cb.x_ohm,
        )
        i_n = ib_a / max(circuit.demand_factor, 1e-9)
        i_lr = i_n * motor.ip_over_in
        omega_n = 2.0 * math.pi * motor.rated_speed_rpm / 60.0
        c_nom = (motor.mechanical_power_kw * 1000.0) / omega_n
        c_lr = c_nom * 1.8
        c_load = c_nom * params.bt_load_torque_ratio
        j_tot = motor.inertia_kg_m2 if motor.inertia_kg_m2 > 0.0 else 1.0

        sc_list = compare_starting_methods(
            line_voltage_v=v_ll,
            rated_current_a=i_n,
            locked_rotor_current_a=i_lr,
            cos_phi_start=motor.cos_phi_start,
            total_impedance=z_tot,
            locked_rotor_torque_nm=c_lr,
            load_start_torque_nm=c_load,
            total_inertia_kg_m2=j_tot,
            rated_speed_rpm=motor.rated_speed_rpm,
            drop_limit_pct=params.bt_drop_limit_start_pct,
            torque_safety_factor=params.bt_torque_safety_factor,
            soft_starter_limit_in=3.0,
        )
        scenarios = tuple(sc_list)
        any_ok = any(sc.voltage_ok and sc.torque_ok for sc in scenarios)
        checks["start_any_method_ok"] = any_ok
        statuses.append(Status.PASS.value if any_ok else Status.FAIL.value)

    return SafetyEvalReport(
        circuit_id=circuit.id,
        circuit_name=circuit.name,
        level="BT",
        status=_worst_status(statuses),
        module_ids=tuple(module_ids),
        checks=checks,
        starting_scenarios=scenarios,
    )


def _eval_mt_safety(
    circuit: Circuit,
    project: Project,
    params: GridSafetyParams,
) -> SafetyEvalReport:
    prot = project._protection_map().get(circuit.protection_id or "")
    cable = project._cable_map().get(circuit.cable_id or "")
    if prot is None or cable is None:
        return SafetyEvalReport(
            circuit_id=circuit.id,
            circuit_name=circuit.name,
            level="MT",
            status=Status.NOT_VERIFIED.value,
            module_ids=("2.3",),
            checks={"reason": "Circuito MT sem proteção ou cabo vinculado."},
        )

    dev_type = (
        prot.kind
        if prot.kind in ("disjuntor_50_51", "chave_fusivel")
        else "disjuntor_50_51"
    )
    t_cc = (
        prot.clearing_time_s if prot.clearing_time_s is not None else params.mt_t_cc_s
    )
    pe_ins = "PVC" if cable.insulation == "PVC" else "EPR/XLPE"

    res = evaluate_mt_protection(
        substation_kva=params.substation_kva,
        device_type=dev_type,
        icu_ka=prot.icu_ka,
        icc_3f_max_ka=params.mt_icc_3f_max_ka,
        icc_3f_remote_ka=params.mt_icc_3f_remote_ka,
        i_pickup_a=params.mt_i_pickup_a,
        phase_section_mm2=cable.section_mm2,
        t_cc_s=t_cc,
        k_phase_manufacturer=params.mt_k_phase_manufacturer,
        pe_material=cable.material,
        pe_insulation=pe_ins,
        pe_separate=True,
        icc_min_2f_ka=params.mt_icc_min_2f_ka,
    )
    checks = {v.criterion: v.status.value for v in res.verifications}
    checks["device_type"] = dev_type
    checks["t_cc_s"] = t_cc
    checks["phase_section_mm2"] = cable.section_mm2

    return SafetyEvalReport(
        circuit_id=circuit.id,
        circuit_name=circuit.name,
        level="MT",
        status=res.status.value,
        module_ids=("2.3",),
        checks=checks,
    )


def evaluate_project_safety(
    project: Project,
    params: GridSafetyParams | None = None,
    *,
    iz_corr_map: dict[str, float] | None = None,
) -> ProjectSafetyReport:
    """Executa verificações 1.3, 1.4 e 2.3 em todos os circuitos do projeto."""
    errs = validate_project(project)
    if errs:
        raise ProjectValidationError("Projeto inválido: " + " | ".join(errs))

    cfg = params or GridSafetyParams()
    iz_map = iz_corr_map or {}
    bus_loads = aggregate_bus_loads(project)
    buses = project._bus_map()

    reports: list[SafetyEvalReport] = []
    failing: list[str] = []
    not_verified: list[str] = []
    counts: dict[str, int] = {
        Status.PASS.value: 0,
        Status.PASS_WITH_ASSUMPTIONS.value: 0,
        Status.NOT_VERIFIED.value: 0,
        Status.FAIL.value: 0,
    }

    for ct in project.circuits:
        bus = buses[ct.from_bus_id]
        if bus.level == "MT":
            rep = _eval_mt_safety(ct, project, cfg)
        else:
            ib_a = _circuit_ib_a(ct, project, bus_loads)
            rep = _eval_bt_safety(ct, bus, project, ib_a, cfg, iz_map.get(ct.id))
        reports.append(rep)
        counts[rep.status] = counts.get(rep.status, 0) + 1
        if rep.status == Status.FAIL.value:
            failing.append(rep.circuit_id)
        elif rep.status == Status.NOT_VERIFIED.value:
            not_verified.append(rep.circuit_id)

    overall = _worst_status([r.status for r in reports])
    return ProjectSafetyReport(
        bus_loads=bus_loads,
        circuit_reports=tuple(reports),
        overall_status=overall,
        failing_circuit_ids=tuple(failing),
        not_verified_circuit_ids=tuple(not_verified),
        summary_counts=counts,
    )
