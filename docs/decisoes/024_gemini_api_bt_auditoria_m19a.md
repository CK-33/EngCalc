# ADR 024 — API BT 1.1–1.4 com auditoria aberta (M19a)

- **Status:** Implementado
- **Data:** 2026-12-30
- **Escopo:** `api/bt_service.py`, `api/main.py`, `tests/test_api_m19a.py`

## Contexto
Para conectar as ferramentas rápidas e abas detalhadas de baixa tensão (BT `1.1–1.4`) no workbench sem inventar cláusulas nem valores no frontend, era necessário expor os módulos reais de `engcalc/` via funções puras testáveis e endpoints FastAPI com contrato de auditoria aberta (`audit_rows`).

## Rotas adicionadas em `api/main.py`
- `POST /api/bt/1-1-conductor` → `handle_bt_conductor`
- `POST /api/bt/1-2-voltage-drop` → `handle_bt_voltage_drop`
- `POST /api/bt/1-3-motor-start` → `handle_bt_motor_start`
- `POST /api/bt/1-4-protection` → `handle_bt_protection`

Erros de payload (`KeyError`, `TypeError`, `ValueError`) retornam HTTP `422`.

## Contrato de `audit_rows`
Cada item contém exatamente:
`verification`, `status`, `calculated_value`, `reference`, `reason`, `source` e `assumptions`.
Todos os valores são serializados diretamente de `CalculationResult` e `Verification` do núcleo Python, preservando os 5 estados normativos (`atende`, `atende_sob_premissas`, `nao_atende`, `nao_verificado`, `indeterminado`).

## Validação
- `ruff check`, `ruff format --check` e `pytest` executados ao final da etapa.
