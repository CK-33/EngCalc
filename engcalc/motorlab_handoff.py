"""Adaptador puro de handoff dinâmico MotorLab v1 -> EngCalc (M06).

Lê e valida payloads JSON no schema `motorlab.engcalc_contract.v1`, converte
proveniência para o contrato `engcalc.core` e aplica salvaguardas explícitas
para as três limitações conhecidas da fronteira `v1`:
1. `max_voltage_drop_pct` não distingue queda no barramento (`bus_drop`) de
   queda nos terminais após o cabo;
2. `i2t_start_a2s` é referido à corrente de linha (em Y-Δ e autotransformador,
   o limite térmico de rotor bloqueado no enrolamento do motor fica como
   `nao_verificado`);
3. A simulação dinâmica atual do MotorLab usa `SingleCage` (`DoubleCage` ainda
   não está conectado ao `_build_dynamic_spec`).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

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

EXPECTED_SCHEMA = "motorlab.engcalc_contract.v1"
MOTORLAB_ORIGINS = frozenset({"catalog", "estimated", "simulated", "declared"})
MOTORLAB_STATUSES = frozenset({"ok", "warning", "failed", "pending"})
PARTIAL_BENCHMARK_MOTOR_IDS = frozenset({"11407291"})

ORIGIN_MAP: dict[str, Origin] = {
    "catalog": Origin.CATALOG,
    "declared": Origin.ASSUMED,
    "estimated": Origin.ASSUMED,
    "simulated": Origin.ASSUMED,
}

_REDUCED_LINE_KEYWORDS = ("y-δ", "y-Δ", "y-d", "estrela", "star", "auto")


@dataclass(frozen=True)
class MotorLabQuantity:
    """Espelho imutável de `ProvenancedQuantity` do contrato MotorLab v1."""

    value: float | None
    unit: str
    origin: str
    source: str
    status: str
    confidence: str

    def __post_init__(self) -> None:
        if self.origin not in MOTORLAB_ORIGINS:
            raise ValueError(f"origin inválida no contrato v1: {self.origin!r}.")
        if self.status not in MOTORLAB_STATUSES:
            raise ValueError(f"status inválido no contrato v1: {self.status!r}.")
        if not self.unit.strip():
            raise ValueError("unit não pode ser vazia no contrato v1.")
        if self.value is not None and (
            math.isnan(self.value) or math.isinf(self.value)
        ):
            raise ValueError("value não pode ser NaN ou infinito.")


@dataclass(frozen=True)
class MotorLabScenario:
    """Espelho imutável de `StartingScenarioDTO` do contrato MotorLab v1."""

    method_label: str
    overall_status: str
    start_time_s: MotorLabQuantity
    peak_line_current_a: MotorLabQuantity
    max_voltage_drop_pct: MotorLabQuantity
    i2t_start_a2s: MotorLabQuantity
    rotor_energy_j: MotorLabQuantity
    i2t_margin_hot_pct: MotorLabQuantity
    max_consecutive_cold_starts: int
    curve_i_of_t: tuple[dict[str, float], ...]


@dataclass(frozen=True)
class MotorLabHandoff:
    """Payload raiz validado do contrato `motorlab.engcalc_contract.v1`."""

    schema: str
    motor_id: str
    motor_source: str
    v_line_source_v: MotorLabQuantity
    freq_hz: MotorLabQuantity
    rated_current_a: MotorLabQuantity
    locked_rotor_current_a: MotorLabQuantity
    t_locked_cold_s: MotorLabQuantity
    t_locked_hot_s: MotorLabQuantity
    scenarios: tuple[MotorLabScenario, ...]


@dataclass(frozen=True)
class ScenarioCrossCheck:
    """Resumo auditável por cenário cruzando MotorLab v1 com M03/M04."""

    method_label: str
    motorlab_status: str
    start_time_s: float | None
    peak_line_current_a: float | None
    dv_bus_pct: float | None
    dv_cable_m03_pct: float | None
    i2t_line_a2s: float | None
    i2t_line_ka2s: float | None
    cable_k2s2_a2s: float | None
    rotor_energy_j: float | None
    i2t_margin_hot_pct: float | None
    motor_winding_i2t_status: Status
    rotor_model_tag: str
    warnings: tuple[str, ...]


def _parse_quantity(raw: Any, field_name: str) -> MotorLabQuantity:
    if not isinstance(raw, dict):
        raise ValueError(f"Campo '{field_name}' deve ser um objeto JSON.")
    required = ("value", "unit", "origin", "source", "status", "confidence")
    for key in required:
        if key not in raw:
            raise ValueError(f"Campo '{field_name}.{key}' ausente no contrato v1.")
    val = raw["value"]
    if val is not None:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"Campo '{field_name}.value' deve ser número ou null.")
        val = float(val)
    return MotorLabQuantity(
        value=val,
        unit=str(raw["unit"]),
        origin=str(raw["origin"]),
        source=str(raw["source"]),
        status=str(raw["status"]),
        confidence=str(raw["confidence"]),
    )


def _parse_curve(raw: Any) -> tuple[dict[str, float], ...]:
    if not isinstance(raw, list):
        raise ValueError("curve_i_of_t deve ser uma lista.")
    parsed: list[dict[str, float]] = []
    for pt in raw:
        if not isinstance(pt, dict):
            raise ValueError("Cada ponto de curve_i_of_t deve ser um objeto.")
        parsed.append({str(k): float(v) for k, v in pt.items()})
    return tuple(parsed)


def _parse_scenario(raw: Any) -> MotorLabScenario:
    if not isinstance(raw, dict):
        raise ValueError("Cada cenário deve ser um objeto JSON.")
    label = str(raw.get("method_label", "")).strip()
    if not label:
        raise ValueError("scenario.method_label não pode ser vazio.")
    overall = str(raw.get("overall_status", ""))
    if overall not in MOTORLAB_STATUSES:
        raise ValueError(f"overall_status inválido: {overall!r}.")
    max_cold = raw.get("max_consecutive_cold_starts")
    if isinstance(max_cold, bool) or not isinstance(max_cold, int):
        raise ValueError("max_consecutive_cold_starts deve ser inteiro.")
    return MotorLabScenario(
        method_label=label,
        overall_status=overall,
        start_time_s=_parse_quantity(raw.get("start_time_s"), "start_time_s"),
        peak_line_current_a=_parse_quantity(
            raw.get("peak_line_current_a"), "peak_line_current_a"
        ),
        max_voltage_drop_pct=_parse_quantity(
            raw.get("max_voltage_drop_pct"), "max_voltage_drop_pct"
        ),
        i2t_start_a2s=_parse_quantity(raw.get("i2t_start_a2s"), "i2t_start_a2s"),
        rotor_energy_j=_parse_quantity(raw.get("rotor_energy_j"), "rotor_energy_j"),
        i2t_margin_hot_pct=_parse_quantity(
            raw.get("i2t_margin_hot_pct"), "i2t_margin_hot_pct"
        ),
        max_consecutive_cold_starts=max_cold,
        curve_i_of_t=_parse_curve(raw.get("curve_i_of_t", [])),
    )


def parse_motorlab_handoff(payload: str | dict[str, Any]) -> MotorLabHandoff:
    """Valida e converte um JSON `motorlab.engcalc_contract.v1`."""

    data = json.loads(payload) if isinstance(payload, str) else payload
    if not isinstance(data, dict):
        raise ValueError("Payload do handoff deve ser um objeto JSON.")
    schema = str(data.get("schema", ""))
    if schema != EXPECTED_SCHEMA:
        raise ValueError(
            f"Schema incompatível: {schema!r}. Esperado: {EXPECTED_SCHEMA!r}."
        )
    motor_id = str(data.get("motor_id", "")).strip()
    if not motor_id:
        raise ValueError("motor_id não pode ser vazio.")
    motor_source = str(data.get("motor_source", "")).strip()
    if not motor_source:
        raise ValueError("motor_source não pode ser vazio.")

    raw_scenarios = data.get("scenarios")
    if not isinstance(raw_scenarios, list) or not raw_scenarios:
        raise ValueError("Informe ao menos um cenário em 'scenarios'.")

    return MotorLabHandoff(
        schema=schema,
        motor_id=motor_id,
        motor_source=motor_source,
        v_line_source_v=_parse_quantity(
            data.get("v_line_source_v"), "v_line_source_v"
        ),
        freq_hz=_parse_quantity(data.get("freq_hz"), "freq_hz"),
        rated_current_a=_parse_quantity(
            data.get("rated_current_a"), "rated_current_a"
        ),
        locked_rotor_current_a=_parse_quantity(
            data.get("locked_rotor_current_a"), "locked_rotor_current_a"
        ),
        t_locked_cold_s=_parse_quantity(
            data.get("t_locked_cold_s"), "t_locked_cold_s"
        ),
        t_locked_hot_s=_parse_quantity(data.get("t_locked_hot_s"), "t_locked_hot_s"),
        scenarios=tuple(_parse_scenario(s) for s in raw_scenarios),
    )


def is_reduced_voltage_motor_current_uncoupled(method_label: str) -> bool:
    """Identifica métodos em que a corrente de linha difere da do enrolamento."""

    norm = method_label.lower().replace("–", "-")
    return any(key in norm for key in _REDUCED_LINE_KEYWORDS)


def to_engcalc_input(name: str, q: MotorLabQuantity) -> InputValue:
    """Converte uma `MotorLabQuantity` para `InputValue` preservando origem."""

    if q.value is None:
        raise ValueError(f"Grandeza '{name}' está nula e não pode virar InputValue.")
    mapped_origin = ORIGIN_MAP[q.origin]
    source_label = f"motorlab:{q.source} ({q.origin}, conf={q.confidence})"
    return InputValue(
        name=name,
        value=q.value,
        unit=q.unit,
        origin=mapped_origin,
        source=source_label,
    )


def _select_scenario(
    handoff: MotorLabHandoff, selected_method: str | None
) -> MotorLabScenario:
    if selected_method is None:
        return handoff.scenarios[0]
    for sc in handoff.scenarios:
        if sc.method_label.lower() == selected_method.lower():
            return sc
    available = ", ".join(s.method_label for s in handoff.scenarios)
    raise ValueError(
        f"Método {selected_method!r} não encontrado. Disponíveis: {available}."
    )


def evaluate_motorlab_handoff(
    handoff: MotorLabHandoff,
    *,
    selected_method: str | None = None,
    cable_drop_m03_pct: float | None = None,
    cable_k2s2_a2s: float | None = None,
    drop_limit_pct: float = 10.0,
    rotor_model_tag: str = "SingleCage",
    scenario_note: str = "",
) -> tuple[CalculationResult, tuple[ScenarioCrossCheck, ...]]:
    """Cruza o handoff dinâmico MotorLab v1 com os limites de M03 e M04."""

    std = StandardRef(
        name="MotorLab Handoff v1",
        edition=handoff.schema,
        item="1.3d / 1.4",
        source=handoff.motor_source,
    )

    cross_checks: list[ScenarioCrossCheck] = []
    for sc in handoff.scenarios:
        warns: list[str] = [
            "ΔV do payload v1 deve ser tratado como bus_drop (não terminal).",
        ]
        if rotor_model_tag.lower() == "singlecage":
            warns.append(
                "Dinâmica v1 em SingleCage (DoubleCage ainda fora do "
                "_build_dynamic_spec)."
            )
        if handoff.motor_id in PARTIAL_BENCHMARK_MOTOR_IDS:
            warns.append(
                f"Motor {handoff.motor_id} consta como partial no MotorLab; "
                "use a folha oficial do EngCalc como referência."
            )

        reduced_uncoupled = is_reduced_voltage_motor_current_uncoupled(sc.method_label)
        if reduced_uncoupled:
            winding_status = Status.NOT_VERIFIED
            warns.append(
                "I²t referido à linha: limite térmico de rotor bloqueado no "
                "lado do motor marcado como nao_verificado."
            )
        elif sc.i2t_margin_hot_pct.value is None:
            winding_status = Status.NOT_VERIFIED
        elif sc.i2t_margin_hot_pct.value >= 0.0:
            winding_status = Status.PASS_WITH_ASSUMPTIONS
        else:
            winding_status = Status.FAIL

        i2t_a2s = sc.i2t_start_a2s.value
        i2t_ka2s = None if i2t_a2s is None else i2t_a2s / 1_000_000.0
        cross_checks.append(
            ScenarioCrossCheck(
                method_label=sc.method_label,
                motorlab_status=sc.overall_status,
                start_time_s=sc.start_time_s.value,
                peak_line_current_a=sc.peak_line_current_a.value,
                dv_bus_pct=sc.max_voltage_drop_pct.value,
                dv_cable_m03_pct=cable_drop_m03_pct,
                i2t_line_a2s=i2t_a2s,
                i2t_line_ka2s=i2t_ka2s,
                cable_k2s2_a2s=cable_k2s2_a2s,
                rotor_energy_j=sc.rotor_energy_j.value,
                i2t_margin_hot_pct=sc.i2t_margin_hot_pct.value,
                motor_winding_i2t_status=winding_status,
                rotor_model_tag=rotor_model_tag,
                warnings=tuple(warns),
            )
        )

    active_sc = _select_scenario(handoff, selected_method)
    active_cc = next(
        cc for cc in cross_checks if cc.method_label == active_sc.method_label
    )

    inputs: list[InputValue] = [
        to_engcalc_input("VL_fonte", handoff.v_line_source_v),
        to_engcalc_input("f_rede", handoff.freq_hz),
        to_engcalc_input("In", handoff.rated_current_a),
        to_engcalc_input("Ip", handoff.locked_rotor_current_a),
        to_engcalc_input("t_rb_frio", handoff.t_locked_cold_s),
        to_engcalc_input("t_rb_quente", handoff.t_locked_hot_s),
        to_engcalc_input("dV_bus_max", active_sc.max_voltage_drop_pct),
        to_engcalc_input("Ip_pico_linha", active_sc.peak_line_current_a),
        to_engcalc_input("I2t_linha_partida", active_sc.i2t_start_a2s),
        to_engcalc_input("E_rotor", active_sc.rotor_energy_j),
    ]
    if active_sc.start_time_s.value is not None:
        inputs.append(to_engcalc_input("t_partida", active_sc.start_time_s))
    if cable_drop_m03_pct is not None:
        inputs.append(
            InputValue(
                "dV_cabo_M03",
                cable_drop_m03_pct,
                "%",
                Origin.ASSUMED,
                "EngCalc M03 (queda no alimentador)",
            )
        )
    if cable_k2s2_a2s is not None:
        inputs.append(
            InputValue(
                "k2S2_cabo_M04",
                cable_k2s2_a2s,
                "A²·s",
                Origin.ASSUMED,
                "EngCalc M04 (capacidade adiabática do cabo)",
            )
        )

    dv_val = active_sc.max_voltage_drop_pct.value
    dv_status = (
        Status.NOT_VERIFIED
        if dv_val is None
        else (Status.PASS if dv_val <= drop_limit_pct else Status.FAIL)
    )
    v_dv = Verification(
        criterion="Queda dinâmica no barramento (bus_drop)",
        status=dv_status,
        value=dv_val,
        unit="%",
        standard=std,
        upper_limit=drop_limit_pct,
        margin=None if dv_val is None else drop_limit_pct - dv_val,
        warnings=(
            "Valor v1 não inclui flag explícita terminal vs. barramento.",
        ),
        note=(
            f"Comparar lado a lado com cabo M03 ({cable_drop_m03_pct:.2f}%)."
            if cable_drop_m03_pct is not None
            else "Cruzar com a parcela de cabo do M03."
        ),
    )

    i2t_val = active_sc.i2t_start_a2s.value
    if cable_k2s2_a2s is None or i2t_val is None:
        cable_i2t_status = Status.NOT_VERIFIED
        cable_margin = None
    else:
        cable_i2t_status = Status.PASS if i2t_val <= cable_k2s2_a2s else Status.FAIL
        cable_margin = cable_k2s2_a2s - i2t_val
    v_cable_i2t = Verification(
        criterion="Energia de partida na linha vs. cabo (I²t ≤ k²S²)",
        status=cable_i2t_status,
        value=i2t_val,
        unit="A²·s",
        standard=std,
        upper_limit=cable_k2s2_a2s,
        margin=cable_margin,
        note="1 kA²·s = 10⁶ A²·s (comparação feita em A²·s SI).",
    )

    v_winding = Verification(
        criterion="Térmico de rotor bloqueado no motor (quente)",
        status=active_cc.motor_winding_i2t_status,
        value=active_sc.i2t_margin_hot_pct.value,
        unit="%",
        standard=std,
        lower_limit=0.0,
        margin=active_sc.i2t_margin_hot_pct.value,
        warnings=(
            (
                "Bloqueado como nao_verificado: Y-Δ/autotransformador com I²t "
                "referido à linha."
            ),
        )
        if active_cc.motor_winding_i2t_status == Status.NOT_VERIFIED
        else (),
    )

    rotor_e = active_sc.rotor_energy_j.value
    rotor_st = (
        Status.FAIL
        if active_sc.rotor_energy_j.status == "failed"
        else (Status.PASS if rotor_e is not None else Status.NOT_VERIFIED)
    )
    v_rotor = Verification(
        criterion="Capacidade térmica do rotor (E_rotor)",
        status=rotor_st,
        value=rotor_e,
        unit="J",
        standard=std,
        warnings=(
            "Simulação dinâmica baseada em SingleCage.",
        )
        if rotor_model_tag.lower() == "singlecage"
        else (),
    )

    verifications = (v_dv, v_cable_i2t, v_winding, v_rotor)
    overall = consolidate_status(verifications, inputs)

    derived: list[DerivedValue] = []
    if i2t_val is not None:
        derived.append(
            DerivedValue(
                "I2t_linha_kA2s",
                i2t_val / 1_000_000.0,
                "kA²·s",
                "I2t_linha_a2s / 1e6",
                ("I2t_linha_partida",),
            )
        )
    if dv_val is not None and cable_drop_m03_pct is not None:
        derived.append(
            DerivedValue(
                "dV_soma_conservadora_pct",
                dv_val + cable_drop_m03_pct,
                "%",
                "dV_bus_max + dV_cabo_M03",
                ("dV_bus_max", "dV_cabo_M03"),
            )
        )
    if active_sc.start_time_s.value is not None:
        derived.append(
            DerivedValue(
                "t_partida_dinamica_s",
                active_sc.start_time_s.value,
                "s",
                "MotorLab v1",
                ("t_partida",),
            )
        )

    diag_items: list[DiagnosticItem] = [
        DiagnosticItem(
            element="Barramento (MotorLab v1)",
            delta_v_pct=dv_val,
            note="Referido como bus_drop na camada v1.",
        )
    ]
    if cable_drop_m03_pct is not None:
        diag_items.append(
            DiagnosticItem(
                element="Cabo alimentador (EngCalc M03)",
                delta_v_pct=cable_drop_m03_pct,
                note="Mantido separado até o MotorLab v2 sinalizar referência.",
            )
        )

    bottleneck = (
        "barramento_dinamico"
        if dv_status == Status.FAIL
        else (
            "i2t_enrolamento_nao_verificado"
            if active_cc.motor_winding_i2t_status == Status.NOT_VERIFIED
            else "sem_gargalo_ativo"
        )
    )

    alternatives: list[str] = [
        "Confirmar com o MotorLab se o JSON inclui impedância completa do cabo.",
        "Na próxima versão do contrato (v2), incluir dv_reference, "
        "i2t_reference e rotor_model.",
    ]
    if active_cc.motor_winding_i2t_status == Status.NOT_VERIFIED:
        alternatives.append(
            "Para Y-Δ ou autotransformador, exportar corrente do enrolamento "
            "antes de aprovar limite térmico de rotor bloqueado."
        )

    result = CalculationResult(
        module_id="1.3d",
        problem=(
            f"Handoff dinâmico MotorLab v1 ({handoff.motor_id}) — "
            f"cenário {active_sc.method_label}."
        ),
        hypotheses=(
            "Schema validado: motorlab.engcalc_contract.v1.",
            "Origens declared/estimated/simulated mapeadas para assumida.",
            "Comparação energética realizada em unidades SI (A²·s).",
        ),
        standard=std,
        inputs=tuple(inputs),
        derived=tuple(derived),
        steps=(
            f"1. Validado schema {handoff.schema} para {handoff.motor_id}.",
            f"2. Cenário ativo: {active_sc.method_label} (status MotorLab: "
            f"{active_sc.overall_status}).",
            "3. Aplicadas salvaguardas de bus_drop, I²t na linha e SingleCage.",
            f"4. Veredito consolidado EngCalc: {overall.value}.",
        ),
        verifications=verifications,
        status=overall,
        limitations=(
            "O contrato v1 não informa dv_reference, i2t_reference nem "
            "rotor_model.",
            "DoubleCage ainda não está conectado ao _build_dynamic_spec.",
            "Motores <= 5,5 kW possuem desvios de Ip/In e Tmax no backlog "
            "de calibração do MotorLab.",
        ),
        diagnostic=Diagnostic(
            bottleneck=bottleneck,
            items=tuple(diag_items),
            alternatives=tuple(alternatives),
            warnings=active_cc.warnings,
        ),
        scenario=scenario_note or f"Handoff {active_sc.method_label}",
    )
    return result, tuple(cross_checks)
