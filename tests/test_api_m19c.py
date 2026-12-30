"""Testes unitários do serviço de dependências/invalidação (M19c)."""

from __future__ import annotations

import json

import pytest

from api.dependency_service import (
    NORMATIVE_STATES,
    compute_invalidated_modules,
    normalize_status,
)


def test_bt_length_m_invalidates_1_2_and_1_4_only() -> None:
    res = compute_invalidated_modules(["length_m"], level="BT")
    assert res["level"] == "BT"
    assert res["invalidated_modules"] == ["bt-1.2", "bt-1.4"]
    assert "bt-1.1" not in res["invalidated_modules"]
    assert res["reasons"]["bt-1.2"] == ["length_m"]
    assert res["reasons"]["bt-1.4"] == ["length_m"]
    json.dumps(res)


def test_mt_length_m_invalidates_2_2_and_2_3() -> None:
    res = compute_invalidated_modules(["length_m"], level="MT")
    assert res["level"] == "MT"
    assert res["invalidated_modules"] == ["mt-2.2", "mt-2.3"]
    assert res["reasons"]["mt-2.2"] == ["length_m"]
    assert res["reasons"]["mt-2.3"] == ["length_m"]
    json.dumps(res)


def test_normalize_status_preserves_all_five_states() -> None:
    for state in NORMATIVE_STATES:
        assert normalize_status(state) == state
    assert normalize_status("indeterminado_tolerancia") == "indeterminado"
    assert normalize_status("indeterminado_por_tolerancia") == "indeterminado"
    assert normalize_status(None) == "nao_verificado"
    assert normalize_status("") == "nao_verificado"
    assert normalize_status("status_desconhecido") == "nao_verificado"


def test_invalid_level_raises_value_error() -> None:
    with pytest.raises(ValueError):
        compute_invalidated_modules(["length_m"], level="AT")
