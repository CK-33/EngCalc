# ADR-016 — Motor de Recálculo em Cascata `project_engine.py` (Fase 2 — M15)

- **Data:** 2026-12-30
- **Status:** Aceito (M15, estritamente aditivo)
- **Módulos afetados:** `engcalc/project_engine.py`, `tests/test_project_engine.py`
  (zero alterações em BT 1.1–1.4, MT 2.1–2.3 ou M14)

## Contexto
O M14 entregou o modelo de projeto `engcalc.project.v1` com validação de integridade,
`input_hash` SHA-256 e agregação bottom-up `P + jQ`. O M15 conecta esse grafo aos
motores reais de cálculo BT (`conductor`, `voltage_drop`) e MT (`mt_conductor`,
`mt_voltage_drop`).

## Decisões
1. **Ordem topológica bottom-up**: folhas primeiro, alimentadores por último, usando
   a corrente agregada `S = P + jQ` de `aggregate_bus_loads()`.
2. **Hash efetivo propagado**: `effective_hash` combina `compute_input_hash()` com a
   corrente de projeto real (`design_current_a`) e os limites de queda de tensão.
   Alterar uma carga filha invalida automaticamente os alimentadores a montante sem
   recalcular circuitos irmãos não afetados.
3. **Execução incremental (`force=False`)**: circuitos com `CalcSnapshot` fresco são
   pulados e listados em `skipped_fresh_ids`.
4. **Falhas explícitas**: circuitos sem cabo retornam `nao_verificado`; violações de
   isolação MT (ex.: PVC em 13,8 kV) ou queda de tensão acima do limite retornam
   `nao_atende`.

## Limitações explícitas
- Este módulo integra **BT 1.1 + 1.2** e **MT 2.1 + 2.2**; a integração de partida de
  motor (`1.3`) e proteção/curto (`1.4` e `2.3`) sobre o grafo fica planejada para o
  próximo ciclo (`M16`) antes da API `FastAPI + React`.
