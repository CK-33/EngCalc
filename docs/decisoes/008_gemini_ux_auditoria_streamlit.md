# ADR 008 — Refatoração UX, Auditoria Explícita e "Como funciona?" por Seção (M07)

- **Status:** Aceito (em deploy local)
- **Data:** 2026-12-29
- **Base:** M06 (`27d60e5`) + revisão visual dos prints do Streamlit do EngCalc e do MotorLab

## Contexto
O teste visual real do Streamlit do EngCalc expôs quatro problemas concretos:
1. `KeyError: 'secao_mm2'` na seção `1.1 Condutor BT` (as chaves reais de `engcalc/conductor.py` são `S_selecionada`, `I_z_corr` e `I_b_equiv`).
2. Linguagem interna vazando na tela (`snake_case` em critérios, tags `M01`/`M03`/`M04`, textos de desenvolvimento).
3. Auditoria escondida em expanders recolhidos, sem coluna `Motivo` e sem exportação de relatório `.md`.
4. Gráficos Matplotlib com fundo branco sobre tema escuro e timeout de `3 s` em `tests/test_smoke.py::test_app_abre`.

## Decisão
1. **Extração segura de métricas em `ui/presenters.py`:** `extract_conductor_metrics`, `extract_voltage_drop_metrics`, `extract_motor_start_metrics` e `extract_protection_metrics`, todas cobertas por testes unitários.
2. **Tradução e auditoria visíveis:** `CRITERION_LABELS` converte chaves internas para rótulos claros em português; tabela de verificações exibe coluna **`Motivo`**; tabela de origem/fonte fica aberta na aba **Auditoria e relatório**, acompanhada do botão **`Baixar relatório de auditoria (.md)`**.
3. **Aba `Como funciona?` dentro de cada seção (`ui/guides.py`):** por preferência explícita do usuário, em vez de uma página global longa, cada seção (`1.1`, `1.2`, `1.3`, `1.3d`, `1.4`) traz seu próprio resumo, equações em LaTeX, origens esperadas, limitações e dica de auditoria.
4. **Tema escuro consistente e desempenho:** `.streamlit/config.toml` + gráficos Matplotlib com fundo transparente e tipografia clara; imports preguiçosos de `matplotlib`/`numpy`; `timeout=15` em `tests/test_smoke.py`.
