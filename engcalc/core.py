"""Contrato de dados e regras de veredito do EngCalc (M00).

Este módulo define estruturas simples e auditáveis compartilhadas entre as
funções puras de cálculo (`engcalc/`), os notebooks, os relatórios em PDF e a
interface Streamlit (`ui/` e `app/`).

Regras centrais:
- Unidades internas em SI; tabelas CSV podem manter as unidades da fonte e
  convertem apenas na fronteira com as equações físicas.
- Nenhuma grandeza assumida vira padrão silencioso: toda `InputValue` exige
  origem explícita (`medida`, `catalogo`, `norma` ou `assumida`) e fonte.
- Critérios sem verificação ou com dados obrigatórios ausentes resultam em
  `nao_verificado`, nunca em `atende`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum


class Origin(str, Enum):
    """Origem declarada de uma entrada fornecida ao cálculo."""

    MEASURED = "medida"
    CATALOG = "catalogo"
    STANDARD = "norma"
    ASSUMED = "assumida"


class Status(str, Enum):
    """Status padronizado de uma verificação ou de um cálculo consolidado."""

    PASS = "atende"
    PASS_WITH_ASSUMPTIONS = "atende_sob_premissas"
    FAIL = "nao_atende"
    INDETERMINATE_TOLERANCE = "indeterminado_por_tolerancia"
    NOT_VERIFIED = "nao_verificado"


@dataclass(frozen=True)
class StandardRef:
    """Referência normativa ou bibliográfica associada a um critério ou tabela."""

    name: str
    edition: str
    item: str = ""
    source: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("StandardRef.name não pode ser vazio.")
        if not self.edition.strip():
            raise ValueError("StandardRef.edition não pode ser vazio.")


@dataclass(frozen=True)
class InputValue:
    """Grandeza primária fornecida pelo usuário, catálogo, norma ou medição."""

    name: str
    value: float | int | str
    unit: str
    origin: Origin
    source: str
    conditions: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("InputValue.name não pode ser vazio.")
        if not isinstance(self.origin, Origin):
            raise ValueError("InputValue.origin deve ser uma instância de Origin.")
        if not self.source.strip():
            raise ValueError(
                f"InputValue '{self.name}' exige fonte explícita (não pode ser vazia)."
            )
        if isinstance(self.value, float) and (
            math.isnan(self.value) or math.isinf(self.value)
        ):
            raise ValueError(f"InputValue '{self.name}' não aceita NaN ou infinito.")


@dataclass(frozen=True)
class DerivedValue:
    """Grandeza intermediária calculada internamente a partir das entradas."""

    name: str
    value: float
    unit: str
    formula: str
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("DerivedValue.name não pode ser vazio.")
        if math.isnan(self.value) or math.isinf(self.value):
            raise ValueError(f"DerivedValue '{self.name}' não aceita NaN ou infinito.")


@dataclass(frozen=True)
class Verification:
    """Resultado de um único critério de verificação técnica.

    Suporta limite único (`upper_limit` ou `lower_limit`) e faixas duplas
    (por exemplo, `Ib <= In <= Iz` na coordenação de sobrecarga).
    """

    criterion: str
    status: Status
    value: float | None = None
    unit: str = ""
    standard: StandardRef | None = None
    lower_limit: float | None = None
    upper_limit: float | None = None
    margin: float | None = None
    assumptions: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    note: str = ""

    def __post_init__(self) -> None:
        if not self.criterion.strip():
            raise ValueError("Verification.criterion não pode ser vazio.")
        if not isinstance(self.status, Status):
            raise ValueError("Verification.status deve ser uma instância de Status.")
        if (
            self.lower_limit is not None
            and self.upper_limit is not None
            and self.lower_limit > self.upper_limit
        ):
            raise ValueError(
                f"Verification '{self.criterion}': "
                "lower_limit não pode exceder upper_limit."
            )


@dataclass(frozen=True)
class DiagnosticItem:
    """Parcela de um elemento no diagnóstico de gargalo (rede, trafo, cabo etc.)."""

    element: str
    delta_v_pct: float | None = None
    share_pct: float | None = None
    note: str = ""


@dataclass(frozen=True)
class Diagnostic:
    """Diagnóstico estruturado de causa raiz e alternativas 'e se'."""

    bottleneck: str
    items: tuple[DiagnosticItem, ...] = ()
    alternatives: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class CalculationResult:
    """Saída estruturada de um cálculo, base para os 8 itens no notebook/PDF/GUI."""

    module_id: str
    problem: str
    hypotheses: tuple[str, ...]
    standard: StandardRef
    inputs: tuple[InputValue, ...]
    derived: tuple[DerivedValue, ...]
    steps: tuple[str, ...]
    verifications: tuple[Verification, ...]
    status: Status
    limitations: tuple[str, ...]
    diagnostic: Diagnostic | None = None
    scenario: str = ""


def pending_criteria(
    verifications: tuple[Verification, ...] | list[Verification],
) -> tuple[str, ...]:
    """Lista os nomes dos critérios que permaneceram como `nao_verificado`."""

    return tuple(v.criterion for v in verifications if v.status == Status.NOT_VERIFIED)


def has_assumed_inputs(inputs: tuple[InputValue, ...] | list[InputValue]) -> bool:
    """Indica se há ao menos uma entrada primária marcada como `assumida`."""

    return any(item.origin == Origin.ASSUMED for item in inputs)


def consolidate_status(
    verifications: tuple[Verification, ...] | list[Verification],
    inputs: tuple[InputValue, ...] | list[InputValue],
    required_criteria: tuple[str, ...] | list[str] = (),
) -> Status:
    """Consolida o veredito determinístico a partir de verificações e entradas.

    Prioridade:
    1. Algum `nao_atende` -> `nao_atende`.
    2. Lista de verificações vazia ou critério obrigatório ausente/`nao_verificado`
       -> `nao_verificado`.
    3. Algum `indeterminado_por_tolerancia` -> `indeterminado_por_tolerancia`.
    4. Todas as verificações obrigatórias atendidas, porém há entrada `assumida`
       -> `atende_sob_premissas`.
    5. Caso contrário -> `atende`.
    """

    if not verifications:
        return Status.NOT_VERIFIED

    by_name = {v.criterion: v for v in verifications}

    if any(v.status == Status.FAIL for v in verifications):
        return Status.FAIL

    for req in required_criteria:
        check = by_name.get(req)
        if check is None or check.status == Status.NOT_VERIFIED:
            return Status.NOT_VERIFIED

    if not required_criteria and any(
        v.status == Status.NOT_VERIFIED for v in verifications
    ):
        return Status.NOT_VERIFIED

    if any(v.status == Status.INDETERMINATE_TOLERANCE for v in verifications):
        return Status.INDETERMINATE_TOLERANCE

    if has_assumed_inputs(inputs):
        return Status.PASS_WITH_ASSUMPTIONS

    return Status.PASS


@dataclass
class Circuit:
    """Orquestrador simples do circuito elétrico em torno das funções puras.

    Mantém as entradas compartilhadas do cenário e acumula os resultados de
    cada módulo (`1.1`, `1.2`, `1.3`, `1.4`) sem embutir lógica de interface.
    """

    name: str
    scenario: str = ""
    line_voltage_v: float | None = None
    inputs: list[InputValue] = field(default_factory=list)
    results: dict[str, CalculationResult] = field(default_factory=dict)

    def add_result(self, result: CalculationResult) -> None:
        """Registra o resultado estruturado de um módulo pelo seu `module_id`."""

        self.results[result.module_id] = result

    def overall_status(self) -> Status:
        """Consolida o status global do circuito combinando todos os módulos."""

        if not self.results:
            return Status.NOT_VERIFIED

        all_verifications: list[Verification] = []
        all_inputs: list[InputValue] = list(self.inputs)
        for res in self.results.values():
            all_verifications.extend(res.verifications)
            all_inputs.extend(res.inputs)

        return consolidate_status(all_verifications, all_inputs)

    def all_pending_criteria(self) -> tuple[str, ...]:
        """Retorna todos os critérios pendentes (`nao_verificado`) no circuito."""

        pending: list[str] = []
        for res in self.results.values():
            pending.extend(pending_criteria(res.verifications))
        return tuple(pending)
