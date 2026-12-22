"""Testes unitários do contrato de dados do EngCalc (M00)."""

from __future__ import annotations

import math

import pytest

from engcalc.core import (
    CalculationResult,
    Circuit,
    DerivedValue,
    Diagnostic,
    DiagnosticItem,
    InputValue,
    Origin,
    StandardRef,
    Status,
    Verification,
    consolidate_status,
    has_assumed_inputs,
    pending_criteria,
)


def _std() -> StandardRef:
    return StandardRef(
        name="ABNT NBR 5410",
        edition="a confirmar na norma",
        item="6.2.5",
        source="Pendência de conferência na norma vigente",
    )


def _input(
    name: str = "Ib", value: float = 17.2, origin: Origin = Origin.CATALOG
) -> InputValue:
    return InputValue(
        name=name,
        value=value,
        unit="A",
        origin=origin,
        source="Catálogo WEG (exemplo)",
    )


def test_standard_ref_requires_name_and_edition() -> None:
    with pytest.raises(ValueError, match="name"):
        StandardRef(name=" ", edition="2004")
    with pytest.raises(ValueError, match="edition"):
        StandardRef(name="NBR 5410", edition="")


def test_input_value_validation() -> None:
    with pytest.raises(ValueError, match="fonte"):
        InputValue(
            name="FT", value=0.87, unit="adim", origin=Origin.STANDARD, source=" "
        )
    with pytest.raises(ValueError, match="NaN"):
        InputValue(
            name="Ib",
            value=math.nan,
            unit="A",
            origin=Origin.MEASURED,
            source="multímetro",
        )
    with pytest.raises(ValueError, match="infinito"):
        InputValue(
            name="Ib",
            value=math.inf,
            unit="A",
            origin=Origin.MEASURED,
            source="multímetro",
        )
    with pytest.raises(ValueError, match="Origin"):
        InputValue(
            name="Ib",
            value=10.0,
            unit="A",
            origin="assumida",
            source="x",  # type: ignore[arg-type]
        )


def test_derived_value_rejects_nan() -> None:
    with pytest.raises(ValueError, match="NaN"):
        DerivedValue(name="I_b_corr", value=math.nan, unit="A", formula="Ib/(FT*FA)")


def test_verification_rejects_inverted_range() -> None:
    with pytest.raises(ValueError, match="lower_limit"):
        Verification(
            criterion="sobrecarga",
            status=Status.FAIL,
            value=25.0,
            unit="A",
            lower_limit=20.0,
            upper_limit=15.0,
        )


def test_consolidate_status_all_paths() -> None:
    v_pass = Verification(
        criterion="ampacidade", status=Status.PASS, value=20.4, unit="A"
    )
    v_fail = Verification(
        criterion="queda_tensao", status=Status.FAIL, value=5.2, unit="%"
    )
    v_tol = Verification(
        criterion="magnetico",
        status=Status.INDETERMINATE_TOLERANCE,
        value=210.0,
        unit="A",
    )
    v_nv = Verification(criterion="choque_eletrico", status=Status.NOT_VERIFIED)

    assert consolidate_status([], [_input()]) == Status.NOT_VERIFIED
    assert consolidate_status([v_pass, v_fail], [_input()]) == Status.FAIL
    assert consolidate_status([v_pass, v_nv], [_input()]) == Status.NOT_VERIFIED
    # Critério opcional fora da lista obrigatória não bloqueia aprovação:
    assert (
        consolidate_status(
            [v_pass, v_nv], [_input()], required_criteria=("ampacidade",)
        )
        == Status.PASS
    )
    # Critério obrigatório ausente força NOT_VERIFIED:
    assert (
        consolidate_status(
            [v_pass], [_input()], required_criteria=("ampacidade", "curto")
        )
        == Status.NOT_VERIFIED
    )
    assert (
        consolidate_status([v_pass, v_tol], [_input()])
        == Status.INDETERMINATE_TOLERANCE
    )
    assert consolidate_status([v_pass], [_input(origin=Origin.ASSUMED)]) == (
        Status.PASS_WITH_ASSUMPTIONS
    )
    assert consolidate_status([v_pass], [_input(origin=Origin.CATALOG)]) == Status.PASS


def test_pending_criteria_and_assumed_helper() -> None:
    checks = (
        Verification(criterion="ampacidade", status=Status.PASS),
        Verification(criterion="choque_eletrico", status=Status.NOT_VERIFIED),
    )
    assert pending_criteria(checks) == ("choque_eletrico",)
    assert has_assumed_inputs((_input(origin=Origin.ASSUMED),)) is True
    assert has_assumed_inputs((_input(origin=Origin.STANDARD),)) is False


def test_circuit_orchestration() -> None:
    circuit = Circuit(
        name="Motor W22 7,5 kW", scenario="partida_direta", line_voltage_v=380.0
    )
    assert circuit.overall_status() == Status.NOT_VERIFIED

    res_11 = CalculationResult(
        module_id="1.1",
        problem="Selecionar a seção mínima do condutor.",
        hypotheses=("Cobre, PVC, regime permanente.",),
        standard=_std(),
        inputs=(_input(origin=Origin.CATALOG),),
        derived=(
            DerivedValue(name="I_z_corr", value=20.4, unit="A", formula="I_z*FT*FA"),
        ),
        steps=("Aplicar FT e FA sobre Iz tabelado.",),
        verifications=(
            Verification(criterion="ampacidade", status=Status.PASS, value=20.4),
        ),
        status=Status.PASS,
        limitations=("Não verifica harmônicas.",),
        diagnostic=Diagnostic(
            bottleneck="nenhum",
            items=(DiagnosticItem(element="cabo", delta_v_pct=2.0, share_pct=100.0),),
        ),
        scenario="regime_permanente",
    )
    circuit.add_result(res_11)
    assert circuit.overall_status() == Status.PASS
    assert circuit.all_pending_criteria() == ()

    res_14 = CalculationResult(
        module_id="1.4",
        problem="Verificar coordenação de proteção.",
        hypotheses=("Curva genérica.",),
        standard=_std(),
        inputs=(_input(name="Icc_min", value=150.0, origin=Origin.ASSUMED),),
        derived=(),
        steps=("Comparar ajuste magnético com Icc_min.",),
        verifications=(
            Verification(criterion="choque_eletrico", status=Status.NOT_VERIFIED),
        ),
        status=Status.NOT_VERIFIED,
        limitations=("Sem curva real do fabricante.",),
    )
    circuit.add_result(res_14)
    assert circuit.overall_status() == Status.NOT_VERIFIED
    assert circuit.all_pending_criteria() == ("choque_eletrico",)
