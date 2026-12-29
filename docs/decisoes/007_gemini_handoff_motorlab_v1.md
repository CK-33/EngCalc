# ADR 007 — Adaptador de Handoff Dinâmico MotorLab v1 → EngCalc (M06)

- **Status:** Aceito (em deploy local)
- **Data:** 2026-12-29
- **Base:** M05 (`ui/presenters.py` e `app/streamlit_app.py`) + contrato MotorLab `motorlab.engcalc_contract.v1` (ADR `026` do MotorLab)

## Contexto
Com o fechamento da **v3.2** do MotorLab, a integração dinâmica entre a camada eletromecânica (`src/motorlab/integration/engcalc_contract.py`) e o EngCalc (`1.3` / `1.4`) exige validar o schema `motorlab.engcalc_contract.v1` sem misturar grandezas de referências físicas distintas.

A inspeção direta de `engcalc_contract.py` mostrou que o DTO `v1` ainda **não** transporta campos explícitos para `dv_reference`, `i2t_reference` nem `rotor_model`.

## Decisão
Criar `engcalc/motorlab_handoff.py` (puro, sem acoplamento de UI) e integrá-lo à camada `ui/presenters.py` e à página `1.3d Handoff MotorLab` no Streamlit:

1. **Validação estrita do contrato:** exige `schema == "motorlab.engcalc_contract.v1"`, `origin` em `{"catalog", "estimated", "simulated", "declared"}`, `status` em `{"ok", "warning", "failed", "pending"}`, `unit` não vazia e ao menos um cenário.
2. **Mapeamento conservador de proveniência:**
   - `"catalog"` → `Origin.CATALOG`
   - `"declared"`, `"estimated"`, `"simulated"` → `Origin.ASSUMED` (preservando origem e confiança originais no campo `source`, mantendo aprovação sob `atende_sob_premissas`).
3. **Unidades SI na fronteira:** compara `I²t` diretamente em **A²·s** (`1 kA²·s = 10⁶ A²·s`). Corrige também o rótulo visual em `_page_protection` de `app/streamlit_app.py` (`÷ 1e3` exibido como `×10³ A²·s`, não `kA²·s`).
4. **Salvaguardas explícitas para as 3 ressalvas da v1:**
   - `max_voltage_drop_pct` tratado como `bus_drop` (mantido lado a lado com a parcela de cabo do **M03**, sem sobrescrevê-la).
   - Em **Y–Δ** e **autotransformador**, `I²t` referido à linha bloqueia o critério térmico de rotor bloqueado no enrolamento do motor como **`nao_verificado`**.
   - Curvas dinâmicas marcadas explicitamente como **`SingleCage`** (com aviso de que `DoubleCage` ainda não está ligado ao `_build_dynamic_spec` e que motores `≤ 5,5 kW` estão no backlog de calibração).
5. **Motor `11407291`:** alerta explícito para manter a folha oficial do EngCalc como referência enquanto o item constar como `partial` no benchmark do MotorLab.

## Evolução recomendada para `motorlab.engcalc_contract.v2`
Incluir no payload raiz/cenário:
- `dv_reference`: `"bus"` | `"terminal"`
- `i2t_reference`: `"line"` | `"motor_winding"`
- `rotor_model`: `"SingleCage"` | `"DoubleCage"`
