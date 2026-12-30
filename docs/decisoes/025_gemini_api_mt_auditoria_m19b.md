# ADR 025 — API MT 2.1–2.3 com auditoria aberta (M19b)

- **Status:** Implementado
- **Data:** 2026-12-30
- **Escopo:** `api/mt_service.py`, `api/main.py`, `tests/test_api_m19b.py`

## Contexto
Complementando o M19a (BT `1.1–1.4`), era necessário expor os módulos de média tensão (MT `2.1–2.3`) via funções puras e endpoints FastAPI com o mesmo contrato de resposta e auditoria aberta (`audit_rows`).

## Rotas adicionadas em `api/main.py`
- `POST /api/mt/2-1-conductor` → `handle_mt_conductor`
- `POST /api/mt/2-2-voltage-drop` → `handle_mt_voltage_drop`
- `POST /api/mt/2-3-protection` → `handle_mt_protection`

Erros de payload (`KeyError`, `TypeError`, `ValueError`) retornam HTTP `422`.

## Reaproveitamento do contrato `audit_rows`
`api/mt_service.py` reutiliza diretamente `_wrap_response` de `api/bt_service.py`, preservando os 5 estados normativos (`atende`, `atende_sob_premissas`, `nao_atende`, `nao_verificado`, `indeterminado`) e a serialização JSON recursiva.

## Validação
- `ruff check`, `ruff format --check` e `pytest` executados ao final da etapa.
