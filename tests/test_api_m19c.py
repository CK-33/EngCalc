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


def test_bt_physical_fields_dependency_map() -> None:
    assert compute_invalidated_modules(["grouping_factor"], level="BT")[
        "invalidated_modules"
    ] == ["bt-1.1", "bt-1.4"]
    assert compute_invalidated_modules(["r_ohm_km"], level="BT")[
        "invalidated_modules"
    ] == ["bt-1.2", "bt-1.3", "bt-1.4"]
    assert compute_invalidated_modules(["section_mm2"], level="BT")[
        "invalidated_modules"
    ] == ["bt-1.1", "bt-1.4"]
    assert compute_invalidated_modules(["voltage_kv"], level="BT")[
        "invalidated_modules"
    ] == ["bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"]
    assert compute_invalidated_modules(["efficiency"], level="BT")[
        "invalidated_modules"
    ] == ["bt-1.1", "bt-1.2", "bt-1.3", "bt-1.4"]
    assert compute_invalidated_modules(["ip_over_in"], level="BT")[
        "invalidated_modules"
    ] == ["bt-1.3", "bt-1.4"]


def test_mt_soil_resistivity_and_length_rule() -> None:
    assert compute_invalidated_modules(["soil_resistivity_k_m_w"], level="MT")[
        "invalidated_modules"
    ] == ["mt-2.1"]
    mt_len = compute_invalidated_modules(["length_m"], level="MT")[
        "invalidated_modules"
    ]
    assert "mt-2.1" not in mt_len
    assert mt_len == ["mt-2.2", "mt-2.3"]


def test_status_rank_preserves_indeterminate_above_not_verified() -> None:
    from engcalc.core import Status
    from engcalc.project_engine import _worst_status as m15_worst
    from engcalc.project_protection import _worst_status as m16_worst

    indet = Status.INDETERMINATE_TOLERANCE.value
    nv = Status.NOT_VERIFIED.value
    assump = Status.PASS_WITH_ASSUMPTIONS.value
    fail = Status.FAIL.value

    for fn in (m15_worst, m16_worst):
        assert fn([nv, indet]) == indet
        assert fn([indet, nv]) == indet
        assert fn([assump, indet]) == indet
        assert fn([indet, fail]) == fail
