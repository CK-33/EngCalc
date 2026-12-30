"""Application Services para os módulos BT 1.1–1.4 (M19a).

Expõe funções puras `handle_bt_*` (testáveis sem servidor HTTP) com contrato
de auditoria aberta (`audit_rows`) derivado estritamente dos objetos reais
retornados por `engcalc.conductor`, `engcalc.voltage_drop`,
`engcalc.motor_start` e `engcalc.protection`.

Regras:
- Não inventa cláusulas normativas, premissas ou valores de tabela.
- Preserva os 5 estados normativos do núcleo (`Status`).
- Converte dataclasses/enums recursivamente para tipos JSON nativos.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from engcalc.conductor import (
    DEFAULT_TABLE_PATH,
    load_ampacity_table,
    size_conductor,
)
from engcalc.core import CalculationResult, InputValue, Origin, Status, Verification
from engcalc.motor_start import check_motor_start_static
from engcalc.protection import check_motor_protection
from engcalc.voltage_drop import check_voltage_drop


def _to_jsonable(obj: Any) -> Any:
    """Converte dataclasses, enums, tuplas e paths para tipos JSON nativos."""
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, Path):
        return str(obj)
    if is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: _to_jsonable(getattr(obj, f.name)) for f in fields(obj)}
    if isinstance(obj, dict):
        return {str(k): _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_jsonable(v) for v in obj]
    return obj


def _normalize_status(status: Status | str) -> str:
    """Preserva os 5 estados normativos do núcleo sem colapsar."""
    raw = status.value if isinstance(status, Enum) else str(status)
    if raw == Status.INDETERMINATE_TOLERANCE.value:
        return "indeterminado"
    return raw


def _make_input(
    payload: dict[str, Any],
    key: str,
    *,
    unit: str,
    default_source: str,
    origin: Origin = Origin.ASSUMED,
) -> InputValue:
    """Constrói um `InputValue` validado a partir de escalar ou dict."""
    if key not in payload:
        raise KeyError(f"Campo obrigatório ausente: '{key}'.")
    raw = payload[key]
    if isinstance(raw, dict):
        if "value" not in raw:
            raise KeyError(f"Campo '{key}.value' é obrigatório.")
        orig_raw = raw.get("origin", origin.value)
        orig = orig_raw if isinstance(orig_raw, Origin) else Origin(str(orig_raw))
        return InputValue(
            name=str(raw.get("name", key)),
            value=raw["value"],
            unit=str(raw.get("unit", unit)),
            origin=orig,
            source=str(raw.get("source", default_source)),
            conditions=str(raw.get("conditions", "")),
        )
    return InputValue(
        name=key,
        value=raw,
        unit=unit,
        origin=origin,
        source=default_source,
    )


def _format_reference(v: Verification) -> str | None:
    """Monta a string de referência a partir dos limites reais do núcleo."""
    parts: list[str] = []
    unit_suffix = f" {v.unit}" if v.unit else ""
    if v.lower_limit is not None and v.upper_limit is not None:
        parts.append(f"[{v.lower_limit}, {v.upper_limit}]{unit_suffix}")
    elif v.upper_limit is not None:
        parts.append(f"<= {v.upper_limit}{unit_suffix}")
    elif v.lower_limit is not None:
        parts.append(f">= {v.lower_limit}{unit_suffix}")
    return " ".join(parts) if parts else None


def _build_audit_rows(
    calc_result: CalculationResult,
    default_source: str,
) -> list[dict[str, Any]]:
    """Serializa `calc_result.verifications` para o contrato aberto `audit_rows`."""
    rows: list[dict[str, Any]] = []
    for v in calc_result.verifications:
        source_parts = [default_source]
        if v.standard is not None:
            std_label = f"{v.standard.name}"
            if v.standard.item:
                std_label = f"{std_label} ({v.standard.item})"
            source_parts.append(std_label)
        reason_parts = [p for p in (v.note, *v.warnings) if p]
        rows.append(
            {
                "verification": v.criterion,
                "status": _normalize_status(v.status),
                "calculated_value": _to_jsonable(v.value),
                "reference": _format_reference(v),
                "reason": " | ".join(reason_parts) if reason_parts else None,
                "source": " · ".join(source_parts),
                "assumptions": list(v.assumptions),
            }
        )
    return rows


def _wrap_response(
    module: str,
    payload: dict[str, Any],
    calc_result: CalculationResult,
    default_source: str,
) -> dict[str, Any]:
    """Empacota `CalculationResult` no contrato JSON padrão do M19a."""
    audit_rows = _build_audit_rows(calc_result, default_source)
    all_assumptions: list[str] = []
    for row in audit_rows:
        for item in row["assumptions"]:
            if item not in all_assumptions:
                all_assumptions.append(item)
    all_limitations = list(getattr(calc_result, "limitations", ()))
    return {
        "module": module,
        "circuit_id": payload.get("circuit_id"),
        "overall_status": _normalize_status(calc_result.status),
        "result": _to_jsonable(calc_result),
        "audit_rows": audit_rows,
        "assumptions": all_assumptions,
        "limitations": all_limitations,
    }


def handle_bt_conductor(payload: dict[str, Any]) -> dict[str, Any]:
    """Módulo 1.1 — Dimensionamento de condutor BT (NBR 5410)."""
    if not isinstance(payload, dict):
        raise TypeError("payload deve ser um dicionário JSON.")
    src = "api/bt-1.1 (entrada do usuário)"
    design_current = _make_input(
        payload, "design_current_a", unit="A", default_source=src
    )
    temp_factor = _make_input(payload, "temp_factor", unit="-", default_source=src)
    grouping_factor = _make_input(
        payload, "grouping_factor", unit="-", default_source=src
    )
    min_section = _make_input(
        payload, "min_section_mm2", unit="mm2", default_source=src
    )
    csv_path = Path(payload.get("csv_path", DEFAULT_TABLE_PATH))
    table = load_ampacity_table(csv_path)
    calc_result = size_conductor(
        design_current=design_current,
        temp_factor=temp_factor,
        grouping_factor=grouping_factor,
        min_section=min_section,
        table=table,
        scenario=str(payload.get("scenario", "BT 1.1 — execução via API")),
    )
    return _wrap_response(
        "bt-1.1",
        payload,
        calc_result,
        f"engcalc.conductor (BT 1.1) / {csv_path.name}",
    )


def handle_bt_voltage_drop(payload: dict[str, Any]) -> dict[str, Any]:
    """Módulo 1.2 — Queda de tensão em regime permanente BT (NBR 5410)."""
    if not isinstance(payload, dict):
        raise TypeError("payload deve ser um dicionário JSON.")
    src = "api/bt-1.2 (entrada do usuário)"
    calc_result = check_voltage_drop(
        design_current=_make_input(
            payload, "design_current_a", unit="A", default_source=src
        ),
        line_voltage=_make_input(
            payload, "line_voltage_v", unit="V", default_source=src
        ),
        length=_make_input(payload, "length_m", unit="m", default_source=src),
        power_factor=_make_input(payload, "power_factor", unit="-", default_source=src),
        r_ohm_km=_make_input(payload, "r_ohm_km", unit="ohm/km", default_source=src),
        x_ohm_km=_make_input(payload, "x_ohm_km", unit="ohm/km", default_source=src),
        drop_limit_pct=_make_input(
            payload, "drop_limit_pct", unit="%", default_source=src
        ),
        iz_corr_a=payload.get("iz_corr_a"),
        three_phase=bool(payload.get("three_phase", True)),
        scenario=str(payload.get("scenario", "BT 1.2 — execução via API")),
    )
    return _wrap_response(
        "bt-1.2",
        payload,
        calc_result,
        "engcalc.voltage_drop (BT 1.2)",
    )


def handle_bt_motor_start(payload: dict[str, Any]) -> dict[str, Any]:
    """Módulo 1.3 — Partida de motor BT estática."""
    if not isinstance(payload, dict):
        raise TypeError("payload deve ser um dicionário JSON.")
    src = "api/bt-1.3 (entrada do usuário)"
    calc_result = check_motor_start_static(
        line_voltage=_make_input(
            payload, "line_voltage_v", unit="V", default_source=src
        ),
        rated_current=_make_input(
            payload, "rated_current_a", unit="A", default_source=src
        ),
        locked_rotor_current=_make_input(
            payload, "locked_rotor_current_a", unit="A", default_source=src
        ),
        cos_phi_start=_make_input(
            payload, "cos_phi_start", unit="-", default_source=src
        ),
        scc_mva=_make_input(payload, "scc_mva", unit="MVA", default_source=src),
        r_x_network=_make_input(payload, "r_x_network", unit="-", default_source=src),
        trafo_kva=_make_input(payload, "trafo_kva", unit="kVA", default_source=src),
        trafo_z_pct=_make_input(payload, "trafo_z_pct", unit="%", default_source=src),
        r_x_trafo=_make_input(payload, "r_x_trafo", unit="-", default_source=src),
        cable_length_m=_make_input(
            payload, "cable_length_m", unit="m", default_source=src
        ),
        cable_r_ohm_km=_make_input(
            payload, "cable_r_ohm_km", unit="ohm/km", default_source=src
        ),
        cable_x_ohm_km=_make_input(
            payload, "cable_x_ohm_km", unit="ohm/km", default_source=src
        ),
        rated_speed_rpm=_make_input(
            payload, "rated_speed_rpm", unit="rpm", default_source=src
        ),
        locked_rotor_torque_nm=_make_input(
            payload, "locked_rotor_torque_nm", unit="N.m", default_source=src
        ),
        load_start_torque_nm=_make_input(
            payload, "load_start_torque_nm", unit="N.m", default_source=src
        ),
        motor_inertia_kg_m2=_make_input(
            payload, "motor_inertia_kg_m2", unit="kg.m2", default_source=src
        ),
        load_inertia_kg_m2=_make_input(
            payload, "load_inertia_kg_m2", unit="kg.m2", default_source=src
        ),
        locked_rotor_time_hot_s=_make_input(
            payload, "locked_rotor_time_hot_s", unit="s", default_source=src
        ),
        drop_limit_pct=_make_input(
            payload, "drop_limit_pct", unit="%", default_source=src
        ),
        torque_safety_factor=_make_input(
            payload, "torque_safety_factor", unit="-", default_source=src
        ),
        scenario=str(payload.get("scenario", "BT 1.3 — execução via API")),
    )
    return _wrap_response(
        "bt-1.3",
        payload,
        calc_result,
        "engcalc.motor_start (BT 1.3)",
    )


def handle_bt_protection(payload: dict[str, Any]) -> dict[str, Any]:
    """Módulo 1.4 — Proteção, disjuntor e curto-circuito adiabático BT."""
    if not isinstance(payload, dict):
        raise TypeError("payload deve ser um dicionário JSON.")
    src = "api/bt-1.4 (entrada do usuário)"
    calc_result = check_motor_protection(
        design_current=_make_input(
            payload, "design_current_a", unit="A", default_source=src
        ),
        iz_corr_a=_make_input(payload, "iz_corr_a", unit="A", default_source=src),
        cable_section_mm2=_make_input(
            payload, "cable_section_mm2", unit="mm2", default_source=src
        ),
        k_thermal=_make_input(
            payload, "k_thermal", unit="A.s^0.5/mm2", default_source=src
        ),
        breaker_adj_a=_make_input(
            payload, "breaker_adj_a", unit="A", default_source=src
        ),
        trip_factor_i2=_make_input(
            payload, "trip_factor_i2", unit="-", default_source=src
        ),
        magnetic_factor=_make_input(
            payload, "magnetic_factor", unit="-", default_source=src
        ),
        breaker_icu_ka=_make_input(
            payload, "breaker_icu_ka", unit="kA", default_source=src
        ),
        starting_current_a=_make_input(
            payload, "starting_current_a", unit="A", default_source=src
        ),
        start_peak_factor=_make_input(
            payload, "start_peak_factor", unit="-", default_source=src
        ),
        icc_bus_a=_make_input(payload, "icc_bus_a", unit="A", default_source=src),
        icc_end_a=_make_input(payload, "icc_end_a", unit="A", default_source=src),
        clearing_time_s=_make_input(
            payload, "clearing_time_s", unit="s", default_source=src
        ),
        scenario=str(payload.get("scenario", "BT 1.4 — execução via API")),
    )
    return _wrap_response(
        "bt-1.4",
        payload,
        calc_result,
        "engcalc.protection (BT 1.4)",
    )
