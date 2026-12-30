"""Modelo de projeto estruturado `engcalc.project.v1` (Fase 2 — M14).

Define entidades tipadas para projetos elétricos BT/MT com:
- Serialização JSON determinística (`to_dict`, `from_dict`, `to_json`, `from_json`,
  `save_project`, `load_project`).
- Validação de integridade referencial e detecção de ciclos no grafo de barramentos.
- Hashing determinístico SHA-256 (`compute_input_hash`) e invalidação automática
  de resultados antigos (`is_snapshot_stale`).
- Agregação bottom-up de potência complexa `S = P + jQ` por barramento
  (`aggregate_bus_loads`), respeitando fatores de demanda e diversidade.

Não depende de bibliotecas externas além da biblioteca padrão do Python 3.11+.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

SCHEMA_VERSION = "engcalc.project.v1"

VoltageLevel = Literal["BT", "MT"]
SystemType = Literal["3F", "1F", "2F"]
CircuitKind = Literal["feeder", "motor", "lighting", "socket", "general"]
ProtectionKind = Literal["disjuntor_bt", "disjuntor_50_51", "chave_fusivel"]


class ProjectValidationError(ValueError):
    """Erro estrutural ou de integridade referencial em um projeto EngCalc."""


def _is_finite_pos(val: float) -> bool:
    return isinstance(val, (int, float)) and math.isfinite(val) and val > 0.0


def _is_finite_non_neg(val: float) -> bool:
    return isinstance(val, (int, float)) and math.isfinite(val) and val >= 0.0


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Bus:
    """Barramento elétrico (BT ou MT) com tensão de linha nominal."""

    id: str
    name: str
    voltage_kv: float
    level: VoltageLevel = "BT"
    system: SystemType = "3F"
    upstream_bus_id: str | None = None
    diversity_factor: float = 1.0
    notes: str = ""

    def validate(self) -> list[str]:
        errs: list[str] = []
        if not self.id or not self.id.strip():
            errs.append("Bus.id não pode ser vazio.")
        if not self.name or not self.name.strip():
            errs.append(f"Bus '{self.id}': name não pode ser vazio.")
        if not _is_finite_pos(self.voltage_kv):
            errs.append(f"Bus '{self.id}': voltage_kv deve ser > 0.")
        if self.level not in ("BT", "MT"):
            errs.append(f"Bus '{self.id}': level inválido ({self.level}).")
        if self.system not in ("3F", "1F", "2F"):
            errs.append(f"Bus '{self.id}': system inválido ({self.system}).")
        if not (
            isinstance(self.diversity_factor, (int, float))
            and 0.0 < self.diversity_factor <= 1.0
        ):
            errs.append(f"Bus '{self.id}': diversity_factor deve estar em (0, 1].")
        if self.upstream_bus_id == self.id:
            errs.append(f"Bus '{self.id}': auto-referência em upstream_bus_id.")
        return errs


@dataclass(frozen=True)
class Cable:
    """Condutor ou conjunto de condutores associado a um circuito."""

    id: str
    name: str
    material: Literal["Cu", "Al"] = "Cu"
    insulation: Literal["PVC", "EPR", "XLPE"] = "PVC"
    section_mm2: float = 2.5
    length_m: float = 1.0
    r_ohm_km: float = 0.0
    x_ohm_km: float = 0.0
    method: str = "B1"
    ambient_temp_c: float = 30.0
    grouping_factor: float = 1.0
    soil_resistivity_k_m_w: float | None = None

    def validate(self) -> list[str]:
        errs: list[str] = []
        if not self.id or not self.id.strip():
            errs.append("Cable.id não pode ser vazio.")
        if self.material not in ("Cu", "Al"):
            errs.append(f"Cable '{self.id}': material inválido ({self.material}).")
        if self.insulation not in ("PVC", "EPR", "XLPE"):
            errs.append(f"Cable '{self.id}': insulation inválida ({self.insulation}).")
        if not _is_finite_pos(self.section_mm2):
            errs.append(f"Cable '{self.id}': section_mm2 deve ser > 0.")
        if not _is_finite_pos(self.length_m):
            errs.append(f"Cable '{self.id}': length_m deve ser > 0.")
        if not _is_finite_non_neg(self.r_ohm_km):
            errs.append(f"Cable '{self.id}': r_ohm_km deve ser >= 0.")
        if not _is_finite_non_neg(self.x_ohm_km):
            errs.append(f"Cable '{self.id}': x_ohm_km deve ser >= 0.")
        if not _is_finite_pos(self.ambient_temp_c):
            errs.append(f"Cable '{self.id}': ambient_temp_c deve ser > 0.")
        if not (
            isinstance(self.grouping_factor, (int, float))
            and 0.0 < self.grouping_factor <= 1.0
        ):
            errs.append(f"Cable '{self.id}': grouping_factor deve estar em (0, 1].")
        if self.soil_resistivity_k_m_w is not None and not _is_finite_pos(
            self.soil_resistivity_k_m_w
        ):
            errs.append(f"Cable '{self.id}': soil_resistivity_k_m_w deve ser > 0.")
        return errs


@dataclass(frozen=True)
class ProtectionDevice:
    """Dispositivo de proteção (disjuntor BT, disjuntor MT 50/51 ou chave+fusível)."""

    id: str
    name: str
    kind: ProtectionKind = "disjuntor_bt"
    rated_current_a: float = 16.0
    icu_ka: float = 10.0
    trip_factor_i2: float | None = None
    magnetic_factor: float | None = None
    clearing_time_s: float | None = None

    def validate(self) -> list[str]:
        errs: list[str] = []
        if not self.id or not self.id.strip():
            errs.append("ProtectionDevice.id não pode ser vazio.")
        if self.kind not in ("disjuntor_bt", "disjuntor_50_51", "chave_fusivel"):
            errs.append(f"ProtectionDevice '{self.id}': kind inválido ({self.kind}).")
        if not _is_finite_pos(self.rated_current_a):
            errs.append(f"ProtectionDevice '{self.id}': rated_current_a deve ser > 0.")
        if not _is_finite_pos(self.icu_ka):
            errs.append(f"ProtectionDevice '{self.id}': icu_ka deve ser > 0.")
        if self.clearing_time_s is not None and not _is_finite_pos(
            self.clearing_time_s
        ):
            errs.append(f"ProtectionDevice '{self.id}': clearing_time_s deve ser > 0.")
        return errs


@dataclass(frozen=True)
class MotorLoad:
    """Carga motriz trifásica (potência mecânica no eixo + rendimento + FP)."""

    id: str
    name: str
    mechanical_power_kw: float
    efficiency: float = 0.90
    power_factor: float = 0.85
    ip_over_in: float = 6.5
    cos_phi_start: float = 0.30
    rated_speed_rpm: float = 1770.0
    inertia_kg_m2: float = 0.0

    @property
    def electrical_active_power_kw(self) -> float:
        """Potência elétrica ativa absorvida: P_elec = P_mec / eta."""
        return self.mechanical_power_kw / self.efficiency

    def validate(self) -> list[str]:
        errs: list[str] = []
        if not self.id or not self.id.strip():
            errs.append("MotorLoad.id não pode ser vazio.")
        if not _is_finite_pos(self.mechanical_power_kw):
            errs.append(f"MotorLoad '{self.id}': mechanical_power_kw deve ser > 0.")
        if not (
            isinstance(self.efficiency, (int, float)) and 0.0 < self.efficiency <= 1.0
        ):
            errs.append(f"MotorLoad '{self.id}': efficiency deve estar em (0, 1].")
        if not (
            isinstance(self.power_factor, (int, float))
            and 0.0 < self.power_factor <= 1.0
        ):
            errs.append(f"MotorLoad '{self.id}': power_factor deve estar em (0, 1].")
        if not _is_finite_pos(self.ip_over_in):
            errs.append(f"MotorLoad '{self.id}': ip_over_in deve ser > 0.")
        if not (
            isinstance(self.cos_phi_start, (int, float))
            and 0.0 < self.cos_phi_start <= 1.0
        ):
            errs.append(f"MotorLoad '{self.id}': cos_phi_start deve estar em (0, 1].")
        if not _is_finite_pos(self.rated_speed_rpm):
            errs.append(f"MotorLoad '{self.id}': rated_speed_rpm deve ser > 0.")
        if not _is_finite_non_neg(self.inertia_kg_m2):
            errs.append(f"MotorLoad '{self.id}': inertia_kg_m2 deve ser >= 0.")
        return errs


@dataclass(frozen=True)
class CalcSnapshot:
    """Registro auditável do último cálculo executado para um circuito."""

    module_id: str
    input_hash: str
    status: str
    timestamp_iso: str
    summary: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Circuit:
    """Circuito elétrico ligando um barramento de origem a carga ou barramento filho."""

    id: str
    name: str
    from_bus_id: str
    kind: CircuitKind = "general"
    to_bus_id: str | None = None
    cable_id: str | None = None
    protection_id: str | None = None
    motor_id: str | None = None
    active_power_kw: float = 0.0
    power_factor: float = 0.92
    demand_factor: float = 1.0
    inductive: bool = True
    last_snapshot: CalcSnapshot | None = None

    def validate(self) -> list[str]:
        errs: list[str] = []
        if not self.id or not self.id.strip():
            errs.append("Circuit.id não pode ser vazio.")
        if not self.from_bus_id or not self.from_bus_id.strip():
            errs.append(f"Circuit '{self.id}': from_bus_id não pode ser vazio.")
        if self.kind not in ("feeder", "motor", "lighting", "socket", "general"):
            errs.append(f"Circuit '{self.id}': kind inválido ({self.kind}).")
        if self.to_bus_id is not None and self.to_bus_id == self.from_bus_id:
            errs.append(f"Circuit '{self.id}': auto-laço from_bus_id == to_bus_id.")
        if not _is_finite_non_neg(self.active_power_kw):
            errs.append(f"Circuit '{self.id}': active_power_kw deve ser >= 0.")
        if not (
            isinstance(self.power_factor, (int, float))
            and 0.0 < self.power_factor <= 1.0
        ):
            errs.append(f"Circuit '{self.id}': power_factor deve estar em (0, 1].")
        if not (
            isinstance(self.demand_factor, (int, float))
            and 0.0 < self.demand_factor <= 1.0
        ):
            errs.append(f"Circuit '{self.id}': demand_factor deve estar em (0, 1].")
        if self.kind == "motor" and not self.motor_id:
            errs.append(f"Circuit '{self.id}': kind='motor' exige motor_id.")
        return errs


@dataclass(frozen=True)
class BusLoadSummary:
    """Resumo da agregação complexa `S = P + jQ` de um barramento."""

    bus_id: str
    bus_name: str
    voltage_kv: float
    p_direct_kw: float
    q_direct_kvar: float
    p_children_kw: float
    q_children_kvar: float
    diversity_factor: float
    p_total_kw: float
    q_total_kvar: float
    s_total_kva: float
    power_factor: float
    i_total_a: float


@dataclass(frozen=True)
class Project:
    """Entidade raiz do modelo `engcalc.project.v1`."""

    project_id: str
    name: str
    schema_version: str = SCHEMA_VERSION
    standard_bt: str = "ABNT NBR 5410:2004"
    standard_mt: str = "ABNT NBR 14039:2003"
    buses: tuple[Bus, ...] = ()
    cables: tuple[Cable, ...] = ()
    protections: tuple[ProtectionDevice, ...] = ()
    motors: tuple[MotorLoad, ...] = ()
    circuits: tuple[Circuit, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def _bus_map(self) -> dict[str, Bus]:
        return {b.id: b for b in self.buses}

    def _cable_map(self) -> dict[str, Cable]:
        return {c.id: c for c in self.cables}

    def _protection_map(self) -> dict[str, ProtectionDevice]:
        return {p.id: p for p in self.protections}

    def _motor_map(self) -> dict[str, MotorLoad]:
        return {m.id: m for m in self.motors}

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(
            self.to_dict(), indent=indent, ensure_ascii=False, sort_keys=False
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Project:
        version = data.get("schema_version")
        if version != SCHEMA_VERSION:
            raise ProjectValidationError(
                f"schema_version incompatível: esperado '{SCHEMA_VERSION}', "
                f"recebido '{version}'."
            )

        def _build_circuit(raw: dict[str, Any]) -> Circuit:
            snap_raw = raw.get("last_snapshot")
            snap = CalcSnapshot(**snap_raw) if snap_raw is not None else None
            payload = {k: v for k, v in raw.items() if k != "last_snapshot"}
            return Circuit(**payload, last_snapshot=snap)

        return cls(
            project_id=data["project_id"],
            name=data["name"],
            schema_version=version,
            standard_bt=data.get("standard_bt", "ABNT NBR 5410:2004"),
            standard_mt=data.get("standard_mt", "ABNT NBR 14039:2003"),
            buses=tuple(Bus(**b) for b in data.get("buses", ())),
            cables=tuple(Cable(**c) for c in data.get("cables", ())),
            protections=tuple(
                ProtectionDevice(**p) for p in data.get("protections", ())
            ),
            motors=tuple(MotorLoad(**m) for m in data.get("motors", ())),
            circuits=tuple(_build_circuit(ct) for ct in data.get("circuits", ())),
            metadata=dict(data.get("metadata", {})),
        )

    @classmethod
    def from_json(cls, text: str) -> Project:
        return cls.from_dict(json.loads(text))


def _check_unique_ids(items: tuple[Any, ...], label: str) -> list[str]:
    seen: set[str] = set()
    errs: list[str] = []
    for item in items:
        if item.id in seen:
            errs.append(f"ID duplicado em {label}: '{item.id}'.")
        seen.add(item.id)
    return errs


def validate_project(project: Project) -> list[str]:
    """Valida todas as entidades, referências cruzadas e ausência de ciclos."""
    errs: list[str] = []
    if project.schema_version != SCHEMA_VERSION:
        errs.append(f"schema_version inválido: '{project.schema_version}'.")
    if not project.project_id or not project.project_id.strip():
        errs.append("Project.project_id não pode ser vazio.")
    if not project.name or not project.name.strip():
        errs.append("Project.name não pode ser vazio.")

    errs.extend(_check_unique_ids(project.buses, "buses"))
    errs.extend(_check_unique_ids(project.cables, "cables"))
    errs.extend(_check_unique_ids(project.protections, "protections"))
    errs.extend(_check_unique_ids(project.motors, "motors"))
    errs.extend(_check_unique_ids(project.circuits, "circuits"))

    for b in project.buses:
        errs.extend(b.validate())
    for c in project.cables:
        errs.extend(c.validate())
    for p in project.protections:
        errs.extend(p.validate())
    for m in project.motors:
        errs.extend(m.validate())
    for ct in project.circuits:
        errs.extend(ct.validate())

    bus_ids = {b.id for b in project.buses}
    cable_ids = {c.id for c in project.cables}
    prot_ids = {p.id for p in project.protections}
    motor_ids = {m.id for m in project.motors}

    for b in project.buses:
        if b.upstream_bus_id is not None and b.upstream_bus_id not in bus_ids:
            errs.append(
                f"Bus '{b.id}': upstream_bus_id inexistente ('{b.upstream_bus_id}')."
            )

    adj: dict[str, list[str]] = {bid: [] for bid in bus_ids}
    for ct in project.circuits:
        if ct.from_bus_id not in bus_ids:
            errs.append(
                f"Circuit '{ct.id}': from_bus_id inexistente ('{ct.from_bus_id}')."
            )
        if ct.to_bus_id is not None:
            if ct.to_bus_id not in bus_ids:
                errs.append(
                    f"Circuit '{ct.id}': to_bus_id inexistente ('{ct.to_bus_id}')."
                )
            elif ct.from_bus_id in adj:
                adj[ct.from_bus_id].append(ct.to_bus_id)
        if ct.cable_id is not None and ct.cable_id not in cable_ids:
            errs.append(f"Circuit '{ct.id}': cable_id inexistente ('{ct.cable_id}').")
        if ct.protection_id is not None and ct.protection_id not in prot_ids:
            errs.append(
                f"Circuit '{ct.id}': protection_id inexistente ('{ct.protection_id}')."
            )
        if ct.motor_id is not None and ct.motor_id not in motor_ids:
            errs.append(f"Circuit '{ct.id}': motor_id inexistente ('{ct.motor_id}').")

    # Detecção de ciclos no grafo de alimentadores (DFS 3 cores)
    state: dict[str, int] = {}

    def _dfs(node: str) -> bool:
        state[node] = 1
        for nxt in adj.get(node, ()):
            st = state.get(nxt, 0)
            if st == 1:
                return True
            if st == 0 and _dfs(nxt):
                return True
        state[node] = 2
        return False

    for bid in sorted(bus_ids):
        if state.get(bid, 0) == 0 and _dfs(bid):
            errs.append(f"Ciclo detectado no grafo de barramentos envolvendo '{bid}'.")
            break

    return errs


def compute_input_hash(circuit: Circuit, project: Project) -> str:
    """Calcula hash SHA-256 determinístico das entradas elétricas de um circuito."""
    bus = project._bus_map().get(circuit.from_bus_id)
    cable = project._cable_map().get(circuit.cable_id) if circuit.cable_id else None
    prot = (
        project._protection_map().get(circuit.protection_id)
        if circuit.protection_id
        else None
    )
    motor = project._motor_map().get(circuit.motor_id) if circuit.motor_id else None

    payload = {
        "schema_version": project.schema_version,
        "circuit": {
            "id": circuit.id,
            "from_bus_id": circuit.from_bus_id,
            "to_bus_id": circuit.to_bus_id,
            "kind": circuit.kind,
            "active_power_kw": circuit.active_power_kw,
            "power_factor": circuit.power_factor,
            "demand_factor": circuit.demand_factor,
            "inductive": circuit.inductive,
        },
        "bus": asdict(bus) if bus else None,
        "cable": asdict(cable) if cable else None,
        "protection": asdict(prot) if prot else None,
        "motor": asdict(motor) if motor else None,
        "standards": {
            "bt": project.standard_bt,
            "mt": project.standard_mt,
        },
    }
    return _sha256_text(_canonical_json(payload))


def is_snapshot_stale(circuit: Circuit, project: Project) -> bool:
    """Retorna True se o circuito não possui snapshot ou se qualquer entrada mudou."""
    if circuit.last_snapshot is None:
        return True
    return circuit.last_snapshot.input_hash != compute_input_hash(circuit, project)


def _pq_from_pf(p_kw: float, cos_phi: float, inductive: bool) -> tuple[float, float]:
    if p_kw == 0.0:
        return 0.0, 0.0
    sin_phi = math.sqrt(max(0.0, 1.0 - cos_phi * cos_phi))
    q_kvar = p_kw * (sin_phi / cos_phi)
    return p_kw, (q_kvar if inductive else -q_kvar)


def aggregate_bus_loads(project: Project) -> dict[str, BusLoadSummary]:
    """Agrega potências complexas `S = P + jQ` bottom-up por barramento.

    Para cada circuito partindo de `bus_id`:
    - Se `to_bus_id` estiver definido, soma a potência total já agregada do barramento
      filho multiplicada por `circuit.demand_factor`.
    - Se `motor_id` estiver definido, usa `P_elec = P_mec / eta` e FP do motor.
    - Caso contrário, usa `active_power_kw` e `power_factor` do circuito.
    - No barramento, aplica `diversity_factor` sobre `(soma direta + soma filhos)`.
    """
    errs = validate_project(project)
    if errs:
        raise ProjectValidationError("Projeto inválido: " + " | ".join(errs))

    buses = project._bus_map()
    motors = project._motor_map()
    outgoing: dict[str, list[Circuit]] = {bid: [] for bid in buses}
    for ct in project.circuits:
        outgoing[ct.from_bus_id].append(ct)

    memo: dict[str, BusLoadSummary] = {}

    def _compute(bus_id: str) -> BusLoadSummary:
        if bus_id in memo:
            return memo[bus_id]

        bus = buses[bus_id]
        p_dir = 0.0
        q_dir = 0.0
        p_ch = 0.0
        q_ch = 0.0

        for ct in outgoing[bus_id]:
            if ct.to_bus_id is not None:
                child = _compute(ct.to_bus_id)
                p_ch += child.p_total_kw * ct.demand_factor
                q_ch += child.q_total_kvar * ct.demand_factor
            elif ct.motor_id is not None:
                m = motors[ct.motor_id]
                p_m = m.electrical_active_power_kw * ct.demand_factor
                pm, qm = _pq_from_pf(p_m, m.power_factor, ct.inductive)
                p_dir += pm
                q_dir += qm
            else:
                p_c = ct.active_power_kw * ct.demand_factor
                pc, qc = _pq_from_pf(p_c, ct.power_factor, ct.inductive)
                p_dir += pc
                q_dir += qc

        p_tot = (p_dir + p_ch) * bus.diversity_factor
        q_tot = (q_dir + q_ch) * bus.diversity_factor
        s_tot = math.hypot(p_tot, q_tot)
        pf = (p_tot / s_tot) if s_tot > 0.0 else 1.0
        if bus.system == "3F":
            i_tot = (
                (s_tot / (math.sqrt(3.0) * bus.voltage_kv))
                if bus.voltage_kv > 0
                else 0.0
            )
        else:
            i_tot = (s_tot / bus.voltage_kv) if bus.voltage_kv > 0 else 0.0

        summary = BusLoadSummary(
            bus_id=bus.id,
            bus_name=bus.name,
            voltage_kv=bus.voltage_kv,
            p_direct_kw=p_dir,
            q_direct_kvar=q_dir,
            p_children_kw=p_ch,
            q_children_kvar=q_ch,
            diversity_factor=bus.diversity_factor,
            p_total_kw=p_tot,
            q_total_kvar=q_tot,
            s_total_kva=s_tot,
            power_factor=pf,
            i_total_a=i_tot,
        )
        memo[bus_id] = summary
        return summary

    for bid in buses:
        _compute(bid)
    return memo


def save_project(project: Project, path: str | Path) -> Path:
    """Salva o projeto em JSON UTF-8 após validar integridade referencial."""
    errs = validate_project(project)
    if errs:
        raise ProjectValidationError(
            "Não foi possível salvar projeto inválido: " + " | ".join(errs)
        )
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(project.to_json(indent=2), encoding="utf-8")
    return target


def load_project(path: str | Path) -> Project:
    """Carrega e valida um projeto JSON no esquema `engcalc.project.v1`."""
    source = Path(path)
    proj = Project.from_json(source.read_text(encoding="utf-8"))
    errs = validate_project(proj)
    if errs:
        raise ProjectValidationError("Projeto carregado inválido: " + " | ".join(errs))
    return proj


def build_demo_industrial_project() -> Project:
    """Cria um projeto industrial demonstrativo MT/BT para testes e onboarding."""
    buses = (
        Bus(
            id="BUS-MT-13K8",
            name="SE Entrada 13,8 kV",
            voltage_kv=13.8,
            level="MT",
            system="3F",
        ),
        Bus(
            id="BUS-QGBT-380",
            name="QGBT Principal 380 V",
            voltage_kv=0.38,
            level="BT",
            system="3F",
            upstream_bus_id="BUS-MT-13K8",
            diversity_factor=0.90,
        ),
        Bus(
            id="BUS-CCM-01",
            name="CCM-01 Motores 380 V",
            voltage_kv=0.38,
            level="BT",
            system="3F",
            upstream_bus_id="BUS-QGBT-380",
            diversity_factor=0.85,
        ),
    )
    cables = (
        Cable(
            id="CB-MT-01",
            name="Alimentador SE 13,8 kV",
            material="Cu",
            insulation="XLPE",
            section_mm2=35.0,
            length_m=120.0,
            r_ohm_km=0.668,
            x_ohm_km=0.145,
            method="D",
            ambient_temp_c=20.0,
            grouping_factor=1.0,
            soil_resistivity_k_m_w=2.5,
        ),
        Cable(
            id="CB-ALIM-CCM",
            name="Alimentador QGBT -> CCM-01",
            material="Cu",
            insulation="PVC",
            section_mm2=120.0,
            length_m=45.0,
            r_ohm_km=0.184,
            x_ohm_km=0.082,
            method="B1",
            ambient_temp_c=30.0,
            grouping_factor=1.0,
        ),
        Cable(
            id="CB-MOT-75",
            name="Circuito Motor 75 kW",
            material="Cu",
            insulation="PVC",
            section_mm2=95.0,
            length_m=30.0,
            r_ohm_km=0.233,
            x_ohm_km=0.084,
            method="B1",
            ambient_temp_c=35.0,
            grouping_factor=0.80,
        ),
        Cable(
            id="CB-MOT-15",
            name="Circuito Motor 15 kW",
            material="Cu",
            insulation="PVC",
            section_mm2=10.0,
            length_m=25.0,
            r_ohm_km=2.21,
            x_ohm_km=0.095,
            method="B1",
            ambient_temp_c=35.0,
            grouping_factor=0.80,
        ),
        Cable(
            id="CB-ILUM-01",
            name="Iluminação Galpão",
            material="Cu",
            insulation="PVC",
            section_mm2=4.0,
            length_m=40.0,
            r_ohm_km=5.52,
            x_ohm_km=0.105,
            method="B1",
            ambient_temp_c=30.0,
            grouping_factor=1.0,
        ),
    )
    protections = (
        ProtectionDevice(
            id="PR-MT-5051",
            name="Disjuntor MT 50/51",
            kind="disjuntor_50_51",
            rated_current_a=630.0,
            icu_ka=16.0,
            clearing_time_s=0.5,
        ),
        ProtectionDevice(
            id="PR-BT-CCM",
            name="Disjuntor Caixa Moldada CCM",
            kind="disjuntor_bt",
            rated_current_a=250.0,
            icu_ka=35.0,
        ),
        ProtectionDevice(
            id="PR-BT-M75",
            name="Disjuntor Motor 75 kW",
            kind="disjuntor_bt",
            rated_current_a=160.0,
            icu_ka=25.0,
        ),
        ProtectionDevice(
            id="PR-BT-M15",
            name="Disjuntor Motor 15 kW",
            kind="disjuntor_bt",
            rated_current_a=32.0,
            icu_ka=15.0,
        ),
        ProtectionDevice(
            id="PR-BT-ILUM",
            name="Minidisjuntor Iluminação",
            kind="disjuntor_bt",
            rated_current_a=25.0,
            icu_ka=10.0,
        ),
    )
    motors = (
        MotorLoad(
            id="MOT-75KW",
            name="Compressor 75 kW",
            mechanical_power_kw=75.0,
            efficiency=0.93,
            power_factor=0.86,
            ip_over_in=6.8,
            cos_phi_start=0.28,
            rated_speed_rpm=1780.0,
            inertia_kg_m2=1.45,
        ),
        MotorLoad(
            id="MOT-15KW",
            name="Bomba Centrífuga 15 kW",
            mechanical_power_kw=15.0,
            efficiency=0.90,
            power_factor=0.85,
            ip_over_in=6.5,
            cos_phi_start=0.30,
            rated_speed_rpm=1760.0,
            inertia_kg_m2=0.18,
        ),
    )
    circuits = (
        Circuit(
            id="CT-MT-QGBT",
            name="Trafo 500 kVA 13,8 kV / 380 V",
            from_bus_id="BUS-MT-13K8",
            to_bus_id="BUS-QGBT-380",
            kind="feeder",
            cable_id="CB-MT-01",
            protection_id="PR-MT-5051",
            demand_factor=1.0,
        ),
        Circuit(
            id="CT-QGBT-CCM",
            name="Alimentador CCM-01",
            from_bus_id="BUS-QGBT-380",
            to_bus_id="BUS-CCM-01",
            kind="feeder",
            cable_id="CB-ALIM-CCM",
            protection_id="PR-BT-CCM",
            demand_factor=1.0,
        ),
        Circuit(
            id="CT-QGBT-ILUM",
            name="Iluminação Industrial",
            from_bus_id="BUS-QGBT-380",
            kind="lighting",
            cable_id="CB-ILUM-01",
            protection_id="PR-BT-ILUM",
            active_power_kw=18.0,
            power_factor=0.95,
            demand_factor=1.0,
        ),
        Circuit(
            id="CT-CCM-M75",
            name="Alimentação Compressor 75 kW",
            from_bus_id="BUS-CCM-01",
            kind="motor",
            cable_id="CB-MOT-75",
            protection_id="PR-BT-M75",
            motor_id="MOT-75KW",
            demand_factor=1.0,
        ),
        Circuit(
            id="CT-CCM-M15",
            name="Alimentação Bomba 15 kW",
            from_bus_id="BUS-CCM-01",
            kind="motor",
            cable_id="CB-MOT-15",
            protection_id="PR-BT-M15",
            motor_id="MOT-15KW",
            demand_factor=0.80,
        ),
    )
    return Project(
        project_id="PRJ-DEMO-IND-01",
        name="Planta Industrial Demo — SE 500 kVA (13,8 kV / 380 V)",
        buses=buses,
        cables=cables,
        protections=protections,
        motors=motors,
        circuits=circuits,
        metadata={"author": "EngCalc", "phase": "2-M14"},
    )
