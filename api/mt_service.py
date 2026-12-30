"""Application Services para os módulos MT 2.1–2.3 (M19b).

Expõe funções puras `handle_mt_*` (testáveis sem servidor HTTP) reutilizando
exatamente o contrato JSON e os helpers de serialização/auditoria de
`api/bt_service.py`.

Regras:
- Não inventa cláusulas normativas, premissas ou valores de tabela.
- Preserva os 5 estados normativos do núcleo (`Status`).
- Converte dataclasses/enums recursivamente para tipos JSON nativos.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from api.bt_service import _wrap_response
from engcalc.mt_conductor import DEFAULT_MT_TABLE_PATH, size_mt_conductor
from engcalc.mt_protection import evaluate_mt_protection
from engcalc.mt_voltage_drop import evaluate_mt_voltage_drop


def _require_float(payload: dict[str, Any], key: str) -> float:
    if key not in payload:
        raise KeyError(f"Campo obrigatório ausente: '{key}'.")
    return float(payload[key])


def handle_mt_conductor(payload: dict[str, Any]) -> dict[str, Any]:
    """Módulo 2.1 — Dimensionamento de condutor MT (NBR 14039)."""
    if not isinstance(payload, dict):
        raise TypeError("payload deve ser um dicionário JSON.")
    csv_path = Path(payload.get("csv_path", DEFAULT_MT_TABLE_PATH))
    calc_result = size_mt_conductor(
        design_current_a=_require_float(payload, "design_current_a"),
        line_voltage_kv=float(payload.get("line_voltage_kv", 13.8)),
        method=str(payload.get("method", "E")),
        insulation=str(payload.get("insulation", "XLPE 90 °C")),
        ambient_temp_c=int(payload.get("ambient_temp_c", 30)),
        grouping_factor=float(payload.get("grouping_factor", 1.0)),
        soil_resistivity_k_m_w=float(payload.get("soil_resistivity_k_m_w", 2.5)),
        csv_path=csv_path,
        scenario=str(payload.get("scenario", "MT 2.1 — execução via API")),
    )
    return _wrap_response(
        "mt-2.1",
        payload,
        calc_result,
        f"engcalc.mt_conductor (MT 2.1) / {csv_path.name}",
    )


def handle_mt_voltage_drop(payload: dict[str, Any]) -> dict[str, Any]:
    """Módulo 2.2 — Queda de tensão MT (NBR 14039)."""
    if not isinstance(payload, dict):
        raise TypeError("payload deve ser um dicionário JSON.")
    calc_result = evaluate_mt_voltage_drop(
        design_current_a=_require_float(payload, "design_current_a"),
        line_voltage_kv=_require_float(payload, "line_voltage_kv"),
        length_m=_require_float(payload, "length_m"),
        r_ohm_km=_require_float(payload, "r_ohm_km"),
        x_ohm_km=_require_float(payload, "x_ohm_km"),
        cos_phi=float(payload.get("cos_phi", 0.85)),
        steady_limit_pct=float(payload.get("steady_limit_pct", 5.0)),
        iz_corr_a=payload.get("iz_corr_a"),
        start_current_a=payload.get("start_current_a"),
        start_cos_phi=payload.get("start_cos_phi"),
        start_limit_pct=payload.get("start_limit_pct"),
        scenario=str(payload.get("scenario", "MT 2.2 — execução via API")),
    )
    return _wrap_response(
        "mt-2.2",
        payload,
        calc_result,
        "engcalc.mt_voltage_drop (MT 2.2)",
    )


def handle_mt_protection(payload: dict[str, Any]) -> dict[str, Any]:
    """Módulo 2.3 — Proteção 50/51 e curto-circuito MT (NBR 14039)."""
    if not isinstance(payload, dict):
        raise TypeError("payload deve ser um dicionário JSON.")
    calc_result = evaluate_mt_protection(
        substation_kva=_require_float(payload, "substation_kva"),
        device_type=str(payload.get("device_type", "disjuntor_50_51")),
        icu_ka=float(payload.get("icu_ka", 12.5)),
        icc_3f_max_ka=float(payload.get("icc_3f_max_ka", 8.0)),
        icc_3f_remote_ka=float(payload.get("icc_3f_remote_ka", 6.0)),
        i_pickup_a=float(payload.get("i_pickup_a", 500.0)),
        phase_section_mm2=float(payload.get("phase_section_mm2", 35.0)),
        t_cc_s=float(payload.get("t_cc_s", 0.20)),
        k_phase_manufacturer=payload.get("k_phase_manufacturer"),
        pe_material=str(payload.get("pe_material", "Cu")),
        pe_insulation=str(payload.get("pe_insulation", "EPR/XLPE")),
        pe_separate=bool(payload.get("pe_separate", True)),
        icc_min_2f_ka=payload.get("icc_min_2f_ka"),
        scenario=str(payload.get("scenario", "MT 2.3 — execução via API")),
    )
    return _wrap_response(
        "mt-2.3",
        payload,
        calc_result,
        "engcalc.mt_protection (MT 2.3)",
    )
