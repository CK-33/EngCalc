"""Motor de recálculo em cascata para projetos `engcalc.project.v1` (M15).

Conecta o grafo estruturado de `engcalc.project_model` aos motores reais de
Baixa Tensão (`conductor`, `voltage_drop`) e Média Tensão (`mt_conductor`,
`mt_voltage_drop`), mantendo:
- Recálculo incremental: pula circuitos com `CalcSnapshot` fresco e recalcula
  apenas circuitos novos, alterados ou impactados por mudança a jusante.
- Propagação de corrente agregada `P + jQ`: alimentadores (`to_bus_id != None`)
  recebem a carga total do barramento filho e têm seu hash efetivo invalidado
  automaticamente quando qualquer carga filha muda.
- Rastreabilidade completa via `ProjectRunReport` e atualização imutável de
  `CalcSnapshot`.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from engcalc.conductor import (
    load_ampacity_table,
    select_conductor_section,
    temperature_factor_ideal,
)
from engcalc.core import Status
from engcalc.mt_conductor import load_mt_ampacity_table, size_mt_conductor
from engcalc.mt_voltage_drop import mt_max_length_for_drop_m, mt_voltage_drop_calc
from engcalc.project_model import (
    Bus,
    BusLoadSummary,
    Cable,
    CalcSnapshot,
    Circuit,
    Project,
    ProjectValidationError,
    aggregate_bus_loads,
    compute_input_hash,
    validate_project,
)
from engcalc.voltage_drop import compute_voltage_drop, max_length_for_drop_m

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_DEFAULT_BT_CSV = _DATA_DIR / "cabo_bt_prysmian_b1_pvc.csv"
_DEFAULT_MT_CSV = _DATA_DIR / "cabo_mt_nbr14039_tab28_cu.csv"

_STATUS_RANK = {
    Status.PASS.value: 0,
    Status.PASS_WITH_ASSUMPTIONS.value: 1,
    Status.NOT_VERIFIED.value: 2,
    Status.INDETERMINATE_TOLERANCE.value: 3,
    Status.FAIL.value: 4,
}


@dataclass(frozen=True)
class CircuitEvalReport:
    """Resultado consolidado da avaliação de um circuito no recálculo."""

    circuit_id: str
    circuit_name: str
    level: str
    status: str
    recalculated: bool
    design_current_a: float
    effective_hash: str
    summary: dict[str, Any]


@dataclass(frozen=True)
class ProjectRunReport:
    """Relatório completo de uma execução de `recalculate_project`."""

    project: Project
    bus_loads: dict[str, BusLoadSummary]
    circuit_reports: tuple[CircuitEvalReport, ...]
    recalculated_ids: tuple[str, ...]
    skipped_fresh_ids: tuple[str, ...]
    overall_status: str


def _effective_circuit_hash(
    circuit: Circuit,
    project: Project,
    design_current_a: float,
    bt_drop_limit_pct: float,
    mt_drop_limit_pct: float,
) -> str:
    """Estende o hash base com a corrente agregada real e limites de queda."""
    base_hash = compute_input_hash(circuit, project)
    payload = {
        "base_hash": base_hash,
        "design_current_a": round(design_current_a, 9),
        "bt_drop_limit_pct": round(bt_drop_limit_pct, 6),
        "mt_drop_limit_pct": round(mt_drop_limit_pct, 6),
        "engine_version": "m15.v2",
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _circuit_design_params(
    circuit: Circuit,
    project: Project,
    bus_loads: dict[str, BusLoadSummary],
) -> tuple[float, float]:
    """Retorna `(design_current_a, power_factor)` reais do circuito."""
    bus = project._bus_map()[circuit.from_bus_id]
    if circuit.to_bus_id is not None:
        child = bus_loads[circuit.to_bus_id]
        s_kva = child.s_total_kva * circuit.demand_factor
        pf = child.power_factor
        if bus.system == "3F":
            i_a = s_kva / (math.sqrt(3.0) * bus.voltage_kv)
        else:
            i_a = s_kva / bus.voltage_kv
        return i_a, pf

    if circuit.motor_id is not None:
        motor = project._motor_map()[circuit.motor_id]
        p_kw = motor.electrical_active_power_kw * circuit.demand_factor
        pf = motor.power_factor
    else:
        p_kw = circuit.active_power_kw * circuit.demand_factor
        pf = circuit.power_factor

    s_kva = (p_kw / pf) if (p_kw > 0.0 and pf > 0.0) else 0.0
    if bus.system == "3F":
        i_a = s_kva / (math.sqrt(3.0) * bus.voltage_kv)
    else:
        i_a = s_kva / bus.voltage_kv
    return i_a, pf


def _worst_status(statuses: list[str]) -> str:
    if not statuses:
        return Status.NOT_VERIFIED.value
    return max(statuses, key=lambda s: _STATUS_RANK.get(s, 2))


def _evaluate_bt_circuit(
    circuit: Circuit,
    bus: Bus,
    cable: Cable,
    design_current_a: float,
    power_factor: float,
    bt_table: tuple[Any, ...],
    bt_drop_limit_pct: float,
) -> tuple[str, dict[str, Any]]:
    """Executa ampacidade BT (1.1) e queda de tensão BT (1.2)."""
    if design_current_a <= 0.0:
        return Status.NOT_VERIFIED.value, {
            "level": "BT",
            "reason": "Corrente de projeto nula.",
        }

    theta_max = 70.0 if cable.insulation == "PVC" else 90.0
    ft = temperature_factor_ideal(theta_max, cable.ambient_temp_c, 30.0)
    fa = cable.grouping_factor
    min_sec = 1.5 if circuit.kind == "lighting" else 2.5

    assumptions: list[str] = []
    if cable.material != "Cu" or cable.insulation != "PVC" or cable.method != "B1":
        assumptions.append(
            "Tabela BT carregada cobre apenas Cu/PVC 70 °C método B1 "
            f"(cabo informado: {cable.material}/{cable.insulation}/{cable.method})."
        )

    s_sel: float | None = None
    iz_tab_sel: float | None = None
    iz_corr_sel: float | None = None
    ib_eq: float | None = None
    sel_error: str | None = None
    try:
        s_sel, iz_tab_sel, iz_corr_sel, ib_eq = select_conductor_section(
            design_current_a, ft, fa, min_sec, bt_table
        )
    except ValueError as exc:
        sel_error = str(exc)

    table_map = {float(sec): float(iz) for sec, iz in bt_table}
    iz_inst_tab = table_map.get(float(cable.section_mm2))
    if iz_inst_tab is not None:
        iz_inst_corr = iz_inst_tab * ft * fa
        amp_ok = iz_inst_corr >= design_current_a - 1e-9
        if not amp_ok:
            amp_status = Status.FAIL.value
        elif assumptions:
            amp_status = Status.PASS_WITH_ASSUMPTIONS.value
        else:
            amp_status = Status.PASS.value
    else:
        iz_inst_corr = None
        amp_ok = False
        amp_status = Status.NOT_VERIFIED.value
        assumptions.append(
            f"Seção instalada {cable.section_mm2} mm² não encontrada na tabela BT."
        )

    v_ll = bus.voltage_kv * 1000.0
    three_phase = bus.system == "3F"
    dv_v, dv_pct, kv = compute_voltage_drop(
        line_voltage_v=v_ll,
        current_a=design_current_a,
        length_m=cable.length_m,
        r_ohm_km=cable.r_ohm_km,
        x_ohm_km=cable.x_ohm_km,
        power_factor=power_factor,
        three_phase=three_phase,
    )
    l_max_m = max_length_for_drop_m(v_ll, design_current_a, bt_drop_limit_pct, kv)
    vd_ok = dv_pct <= bt_drop_limit_pct + 1e-9
    vd_status = Status.PASS.value if vd_ok else Status.FAIL.value

    status = _worst_status([amp_status, vd_status])
    summary: dict[str, Any] = {
        "level": "BT",
        "module_ids": ["1.1", "1.2"],
        "design_current_a": round(design_current_a, 4),
        "power_factor": round(power_factor, 4),
        "ft": round(ft, 4),
        "fa": round(fa, 4),
        "ib_equiv_a": round(ib_eq, 4) if ib_eq is not None else None,
        "selected_section_mm2": s_sel,
        "iz_table_selected_a": iz_tab_sel,
        "iz_corr_selected_a": (
            round(iz_corr_sel, 4) if iz_corr_sel is not None else None
        ),
        "iz_table_a": iz_inst_tab,
        "iz_corr_a": round(iz_inst_corr, 4) if iz_inst_corr is not None else None,
        "cable_section_mm2": cable.section_mm2,
        "ampacity_ok": amp_ok,
        "dv_v": round(dv_v, 4),
        "dv_pct": round(dv_pct, 4),
        "dv_limit_pct": bt_drop_limit_pct,
        "l_max_m": round(l_max_m, 2),
        "voltage_drop_ok": vd_ok,
    }
    if sel_error:
        summary["selection_error"] = sel_error
    if assumptions:
        summary["assumptions"] = assumptions
    return status, summary


def _evaluate_mt_circuit(
    circuit: Circuit,
    bus: Bus,
    cable: Cable,
    design_current_a: float,
    power_factor: float,
    mt_csv_path: Path,
    mt_drop_limit_pct: float,
) -> tuple[str, dict[str, Any]]:
    """Executa dimensionamento MT (2.1) e queda de tensão MT (2.2)."""
    if design_current_a <= 0.0:
        return Status.NOT_VERIFIED.value, {
            "level": "MT",
            "reason": "Corrente de projeto nula.",
        }

    if cable.method not in ("D", "E", "F"):
        return Status.NOT_VERIFIED.value, {
            "level": "MT",
            "design_current_a": round(design_current_a, 4),
            "reason": (
                f"Método MT '{cable.method}' não suportado pelo motor "
                "(suportados: D, E, F)."
            ),
        }
    method = cable.method
    soil_res = (
        cable.soil_resistivity_k_m_w
        if cable.soil_resistivity_k_m_w is not None
        else 2.5
    )
    assumptions: list[str] = []
    if method == "D" and cable.soil_resistivity_k_m_w is not None:
        assumptions.append(
            "Método D consulta tabela de ar em mt_conductor.py; "
            f"soil_resistivity_k_m_w={cable.soil_resistivity_k_m_w} não foi aplicado."
        )

    try:
        # Pré-valida tabela para erro legível caso CSV esteja ausente
        load_mt_ampacity_table(method, mt_csv_path)
        res_c = size_mt_conductor(
            design_current_a=design_current_a,
            line_voltage_kv=bus.voltage_kv,
            method=method,
            insulation=cable.insulation,
            ambient_temp_c=cable.ambient_temp_c,
            grouping_factor=cable.grouping_factor,
            soil_resistivity_k_m_w=soil_res,
            csv_path=mt_csv_path,
        )
    except ValueError as exc:
        return Status.FAIL.value, {
            "level": "MT",
            "design_current_a": round(design_current_a, 4),
            "error": str(exc),
        }

    derived_map = {d.name: d.value for d in res_c.derived}
    dv_v, dv_pct, kv = mt_voltage_drop_calc(
        design_current_a=design_current_a,
        line_voltage_kv=bus.voltage_kv,
        length_m=cable.length_m,
        r_ohm_km=cable.r_ohm_km,
        x_ohm_km=cable.x_ohm_km,
        cos_phi=power_factor,
    )
    l_max_m = mt_max_length_for_drop_m(
        bus.voltage_kv, design_current_a, mt_drop_limit_pct, kv
    )
    vd_ok = dv_pct <= mt_drop_limit_pct + 1e-9
    vd_status = Status.PASS.value if vd_ok else Status.FAIL.value

    status_list = [res_c.status.value, vd_status]
    if assumptions and res_c.status.value == Status.PASS.value:
        status_list.append(Status.PASS_WITH_ASSUMPTIONS.value)
    status = _worst_status(status_list)
    summary: dict[str, Any] = {
        "level": "MT",
        "module_ids": ["2.1", "2.2"],
        "design_current_a": round(design_current_a, 4),
        "power_factor": round(power_factor, 4),
        "selected_section_mm2": derived_map.get("S_selecionada"),
        "iz_table_a": derived_map.get("Iz_tabela"),
        "iz_corr_a": (
            round(float(derived_map["Iz_corrigida"]), 4)
            if "Iz_corrigida" in derived_map
            else None
        ),
        "pe_min_mm2": derived_map.get("PE_minimo"),
        "conductor_status": res_c.status.value,
        "dv_v": round(dv_v, 4),
        "dv_pct": round(dv_pct, 4),
        "dv_limit_pct": mt_drop_limit_pct,
        "l_max_m": round(l_max_m, 2),
        "voltage_drop_ok": vd_ok,
    }
    if assumptions:
        summary["assumptions"] = assumptions
    return status, summary


def _topological_circuits(project: Project) -> list[Circuit]:
    """Ordena circuitos bottom-up (folhas primeiro, alimentadores por último)."""
    bus_ids = {b.id for b in project.buses}
    depth_memo: dict[str, int] = {}

    outgoing: dict[str, list[Circuit]] = {bid: [] for bid in bus_ids}
    for ct in project.circuits:
        outgoing[ct.from_bus_id].append(ct)

    def _depth(bid: str) -> int:
        if bid in depth_memo:
            return depth_memo[bid]
        child_depths = [
            _depth(ct.to_bus_id) for ct in outgoing[bid] if ct.to_bus_id is not None
        ]
        val = (max(child_depths) + 1) if child_depths else 0
        depth_memo[bid] = val
        return val

    for bid in bus_ids:
        _depth(bid)

    return sorted(
        project.circuits,
        key=lambda ct: (depth_memo.get(ct.from_bus_id, 0), ct.id),
    )


def recalculate_project(
    project: Project,
    *,
    force: bool = False,
    bt_csv_path: str | Path = _DEFAULT_BT_CSV,
    mt_csv_path: str | Path = _DEFAULT_MT_CSV,
    bt_drop_limit_pct: float = 4.0,
    mt_drop_limit_pct: float = 5.0,
    timestamp_iso: str | None = None,
) -> ProjectRunReport:
    """Recalcula circuitos obsoletos em cascata e retorna `ProjectRunReport`."""
    errs = validate_project(project)
    if errs:
        raise ProjectValidationError("Projeto inválido: " + " | ".join(errs))

    bus_loads = aggregate_bus_loads(project)
    buses = project._bus_map()
    cables = project._cable_map()
    bt_table = load_ampacity_table(Path(bt_csv_path))
    mt_path = Path(mt_csv_path)
    ts = timestamp_iso or datetime.now(timezone.utc).isoformat()

    updated_circuits_by_id: dict[str, Circuit] = {}
    reports: list[CircuitEvalReport] = []
    recalc_ids: list[str] = []
    skipped_ids: list[str] = []

    for ct in _topological_circuits(project):
        bus = buses[ct.from_bus_id]
        design_i, pf = _circuit_design_params(ct, project, bus_loads)
        eff_hash = _effective_circuit_hash(
            ct, project, design_i, bt_drop_limit_pct, mt_drop_limit_pct
        )

        is_fresh = (
            not force
            and ct.last_snapshot is not None
            and ct.last_snapshot.input_hash == eff_hash
        )
        if is_fresh and ct.last_snapshot is not None:
            updated_circuits_by_id[ct.id] = ct
            skipped_ids.append(ct.id)
            reports.append(
                CircuitEvalReport(
                    circuit_id=ct.id,
                    circuit_name=ct.name,
                    level=bus.level,
                    status=ct.last_snapshot.status,
                    recalculated=False,
                    design_current_a=design_i,
                    effective_hash=eff_hash,
                    summary=dict(ct.last_snapshot.summary),
                )
            )
            continue

        cable = cables.get(ct.cable_id) if ct.cable_id else None
        if cable is None:
            status = Status.NOT_VERIFIED.value
            summary: dict[str, Any] = {
                "level": bus.level,
                "reason": "Circuito sem cabo vinculado (cable_id=None).",
            }
            module_id = "2.1+2.2" if bus.level == "MT" else "1.1+1.2"
        elif bus.level == "MT":
            status, summary = _evaluate_mt_circuit(
                ct, bus, cable, design_i, pf, mt_path, mt_drop_limit_pct
            )
            module_id = "2.1+2.2"
        else:
            status, summary = _evaluate_bt_circuit(
                ct, bus, cable, design_i, pf, bt_table, bt_drop_limit_pct
            )
            module_id = "1.1+1.2"

        snap = CalcSnapshot(
            module_id=module_id,
            input_hash=eff_hash,
            status=status,
            timestamp_iso=ts,
            summary=summary,
        )
        updated_circuits_by_id[ct.id] = replace(ct, last_snapshot=snap)
        recalc_ids.append(ct.id)
        reports.append(
            CircuitEvalReport(
                circuit_id=ct.id,
                circuit_name=ct.name,
                level=bus.level,
                status=status,
                recalculated=True,
                design_current_a=design_i,
                effective_hash=eff_hash,
                summary=summary,
            )
        )

    # Acumula queda de tensão em série percorrendo `bus.upstream_bus_id`
    feeder_to_bus: dict[str, Circuit] = {}
    for ct in project.circuits:
        if ct.to_bus_id is not None and ct.to_bus_id not in feeder_to_bus:
            feeder_to_bus[ct.to_bus_id] = ct

    rep_by_id: dict[str, CircuitEvalReport] = {r.circuit_id: r for r in reports}

    def _upstream_dv_pct(bus_id: str) -> tuple[float, float]:
        total = 0.0
        total_bt = 0.0
        cur_id: str | None = bus_id
        visited: set[str] = set()
        while cur_id and cur_id not in visited:
            visited.add(cur_id)
            feeder = feeder_to_bus.get(cur_id)
            if feeder is None:
                break
            f_rep = rep_by_id.get(feeder.id)
            if f_rep is not None:
                f_dv = float(f_rep.summary.get("dv_pct") or 0.0)
                total += f_dv
                if f_rep.level == "BT":
                    total_bt += f_dv
            cur_id = buses[feeder.from_bus_id].id
        return total, total_bt

    final_reports: list[CircuitEvalReport] = []
    for r in reports:
        ct = updated_circuits_by_id[r.circuit_id]
        summary = dict(r.summary)
        status = r.status
        if isinstance(summary.get("dv_pct"), (int, float)):
            dv_seg = float(summary["dv_pct"])
            dv_up, dv_up_bt = _upstream_dv_pct(ct.from_bus_id)
            dv_cum = dv_up + dv_seg
            dv_cum_bt = dv_up_bt + (dv_seg if r.level == "BT" else 0.0)
            limit = float(
                summary.get("dv_limit_pct")
                or (mt_drop_limit_pct if r.level == "MT" else bt_drop_limit_pct)
            )
            cum_ok = dv_cum <= limit + 1e-9
            summary["dv_upstream_pct"] = round(dv_up, 4)
            summary["dv_cumulative_bt_pct"] = round(dv_cum_bt, 4)
            summary["dv_cumulative_pct"] = round(dv_cum, 4)
            summary["dv_cumulative_ok"] = cum_ok
            if not cum_ok:
                status = _worst_status([status, Status.FAIL.value])
            if ct.last_snapshot is not None:
                new_snap = replace(ct.last_snapshot, status=status, summary=summary)
                updated_circuits_by_id[ct.id] = replace(ct, last_snapshot=new_snap)
        final_reports.append(replace(r, status=status, summary=summary))

    ordered_circuits = tuple(updated_circuits_by_id[ct.id] for ct in project.circuits)
    updated_project = replace(project, circuits=ordered_circuits)
    overall = _worst_status([r.status for r in final_reports])

    return ProjectRunReport(
        project=updated_project,
        bus_loads=bus_loads,
        circuit_reports=tuple(final_reports),
        recalculated_ids=tuple(recalc_ids),
        skipped_fresh_ids=tuple(skipped_ids),
        overall_status=overall,
    )
