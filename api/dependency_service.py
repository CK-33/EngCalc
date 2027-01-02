"""Rastreio explícito e determinístico de dependências/invalidação (M19c).

Funções puras sem heurísticas ocultas para informar quais módulos BT/MT são
invalidados quando determinados campos de entrada são alterados.
"""

from __future__ import annotations

from typing import Any

NORMATIVE_STATES: tuple[str, ...] = (
    "atende",
    "atende_sob_premissas",
    "nao_atende",
    "nao_verificado",
    "indeterminado",
)

_BT_DEPENDENCY_MAP: dict[str, tuple[str, ...]] = {
    "length_m": ("bt-1.2", "bt-1.4"),
    "active_power_kw": ("bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"),
    "power_factor": ("bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"),
    "demand_factor": ("bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"),
    "diversity_factor": ("bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"),
    "efficiency": ("bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"),
    "inductive": ("bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"),
    "voltage_kv": ("bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"),
    "system": ("bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"),
    "cable_id": ("bt-1.1", "bt-1.2", "bt-1.4"),
    "section_mm2": ("bt-1.1", "bt-1.4"),
    "material": ("bt-1.1", "bt-1.4"),
    "insulation": ("bt-1.1", "bt-1.4"),
    "method": ("bt-1.1", "bt-1.4"),
    "r_ohm_km": ("bt-1.2", "bt-1.3", "bt-1.4"),
    "x_ohm_km": ("bt-1.2", "bt-1.3", "bt-1.4"),
    "motor_id": ("bt-1.3", "bt-1.4"),
    "ip_over_in": ("bt-1.3", "bt-1.4"),
    "cos_phi_start": ("bt-1.3", "bt-1.4"),
    "inertia_kg_m2": ("bt-1.3",),
    "protection_id": ("bt-1.4",),
    "clearing_time_s": ("bt-1.4",),
    "rated_current_a": ("bt-1.4",),
    "icu_ka": ("bt-1.4",),
    "ambient_temp_c": ("bt-1.1", "bt-1.4"),
    "grouping_factor": ("bt-1.1", "bt-1.4"),
}

_MT_DEPENDENCY_MAP: dict[str, tuple[str, ...]] = {
    "length_m": ("mt-2.2", "mt-2.3"),
    "active_power_kw": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "power_factor": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "demand_factor": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "diversity_factor": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "efficiency": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "inductive": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "voltage_kv": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "system": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "cable_id": ("mt-2.1", "mt-2.2", "mt-2.3"),
    "section_mm2": ("mt-2.1", "mt-2.3"),
    "material": ("mt-2.1", "mt-2.3"),
    "insulation": ("mt-2.1", "mt-2.3"),
    "method": ("mt-2.1", "mt-2.3"),
    "soil_resistivity_k_m_w": ("mt-2.1",),
    "r_ohm_km": ("mt-2.2", "mt-2.3"),
    "x_ohm_km": ("mt-2.2", "mt-2.3"),
    "ip_over_in": ("mt-2.2", "mt-2.3"),
    "cos_phi_start": ("mt-2.2", "mt-2.3"),
    "inertia_kg_m2": ("mt-2.2",),
    "protection_id": ("mt-2.3",),
    "clearing_time_s": ("mt-2.3",),
    "rated_current_a": ("mt-2.3",),
    "icu_ka": ("mt-2.3",),
    "ambient_temp_c": ("mt-2.1", "mt-2.3"),
    "grouping_factor": ("mt-2.1", "mt-2.3"),
}


def normalize_status(raw: str | None) -> str:
    """Preserva exatamente os 5 estados normativos do EngCalc."""
    if raw is None:
        return "nao_verificado"
    cleaned = str(raw).strip().lower()
    if cleaned in ("indeterminado_tolerancia", "indeterminado_por_tolerancia"):
        return "indeterminado"
    if cleaned in NORMATIVE_STATES:
        return cleaned
    return "nao_verificado"


def compute_invalidated_modules(
    changed_fields: list[str],
    level: str = "BT",
) -> dict[str, Any]:
    """Calcula módulos invalidados e motivos para uma lista de campos."""
    if not isinstance(changed_fields, list):
        raise TypeError("changed_fields deve ser uma lista de strings.")
    norm_level = str(level).strip().upper()
    if norm_level not in ("BT", "MT"):
        raise ValueError("level deve ser 'BT' ou 'MT'.")

    dep_map = _BT_DEPENDENCY_MAP if norm_level == "BT" else _MT_DEPENDENCY_MAP
    reasons: dict[str, list[str]] = {}
    unique_fields: list[str] = []

    for field_name in changed_fields:
        key = str(field_name).strip()
        if not key:
            continue
        if key not in unique_fields:
            unique_fields.append(key)
        for mod in dep_map.get(key, ()):
            bucket = reasons.setdefault(mod, [])
            if key not in bucket:
                bucket.append(key)

    return {
        "level": norm_level,
        "changed_fields": unique_fields,
        "invalidated_modules": sorted(reasons.keys()),
        "reasons": {k: reasons[k] for k in sorted(reasons.keys())},
    }
