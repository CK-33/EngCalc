# ADR 010 — Unificação de Partida (`1.3` + `1.3d`) e correção de `i_line_a`

- **Data:** 2026-12-29
- **Status:** Aceito
- **Módulo:** M09 (ajuste de UX e integração real com MotorLab v1)

## Contexto

A inspeção direta do repositório **MotorLab** (`src/motorlab/integration/engcalc_contract.py`
e `src/motorlab/dynamics/*.py`) revelou três fatos concretos:

1. `curve_i_of_t` no MotorLab real exporta `{"t_s": ..., "i_line_a": ...}`,
   enquanto o exemplo sintético e o gráfico do EngCalc liam `i_a`.
2. `max_voltage_drop_pct` dinâmico no MotorLab já é calculado nos **terminais
   do motor** com `FeederImpedance` (rede + trafo + cabo) e decomposto
   internamente em `dv_grid_pct`, `dv_xfmr_pct` e `dv_cable_pct`.
3. `i2t_start_a2s` é confirmado como **corrente de linha** (`∫ i_line² dt`),
   validando o bloqueio da verificação térmica do enrolamento em Y–Δ e
   autotransformador.

## Decisão

1. **Corrigir `i_line_a`:** atualizar `default_motorlab_sample_json()` para
   emitir `i_line_a` e centralizar a leitura em `extract_curve_points()`
   (priorizando `i_line_a` com fallback para `i_a`).
2. **Unificar navegação:** substituir as duas entradas irmãs (`1.3 Partida
   Estática` e `1.3d Importação Dinâmica`) por uma única seção
   **`1.3 Partida de Motor`** com seletor horizontal:
   - **Estática (EngCalc):** triagem rápida no rotor bloqueado (`Z_rede + Z_trafo + Z_cabo`).
   - **Dinâmica (MotorLab):** importação e auditoria cruzada do JSON `v1`.
3. **Compatibilidade:** manter os módulos `1.3` e `1.3d` no catálogo e nos
   testes unitários existentes sem quebra de contrato.
