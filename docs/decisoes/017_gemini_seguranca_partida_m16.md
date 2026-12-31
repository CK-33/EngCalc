# ADR-017 — Segurança, Partida e Proteção no Grafo `project_protection.py` (M16)

- **Data:** 2026-12-30
- **Status:** Aceito (M16, estritamente aditivo)
- **Módulos afetados:** `engcalc/project_protection.py`,
  `tests/test_project_protection.py` (zero alterações na Fase 1, M14 ou M15)

## Contexto
Com `M14` (`engcalc.project.v1`) e `M15` (`project_engine.py`: BT 1.1+1.2 e
MT 2.1+2.2), faltava plugar sobre o mesmo grafo os três verificadores críticos
de segurança e dinâmica: **partida de motor (`1.3`)**, **proteção/curto BT
(`1.4`)** e **proteção/curto MT (`2.3`)**.

## Decisões
1. **Parâmetros de rede explícitos (`GridSafetyParams`)**: impedâncias de rede e
   transformador, `Icc`, tempos de eliminação e fatores `k` ficam reunidos em um
   objeto imutável — zero suposições escondidas.
2. **Guarda adiabática BT (`t_cc > 5,0 s`)**: enquanto o fix direto em
   `protection.py` aguarda commit local, `project_protection.py` já sinaliza
   explicitamente `nao_verificado` quando `t_cc > 5,0 s`.
3. **Partida de motor integrada (`1.3`)**: todo circuito com `motor_id` roda
   automaticamente `compare_starting_methods` (`DOL`, `Y-Δ`, `Soft-Starter`)
   com divisor fasorial complexo exato.
4. **Proteção MT integrada (`2.3`)**: delega integralmente a
   `evaluate_mt_protection` (regra dos 300 kVA, `Icu`, falta bifásica mínima,
   curto de fase e PE adiabático).

## Próximo Passo
Conectar `project_model` (M14), `project_engine` (M15) e `project_protection`
(M16) a uma API **FastAPI + React** (Fase 3 — workbench estilo MotorLab).
