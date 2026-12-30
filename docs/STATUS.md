# EngCalc — STATUS

**Última atualização:** 2026-12-29 (Módulo 09 — unificação `1.3`/`1.3d` + fix `i_line_a`)

## Módulos concluídos

| Módulo | Commit / Pacote | Escopo | Testes |
|---|---|---|---|
| M00–M07 | até `8eb0b9a` | Núcleo BT (`1.1`–`1.4`), `1.3d`, tema escuro, auditoria e guias por seção | `53 passed` |
| M08 | `6ebf08d` | Seletor BT/MT, NBR 5410:2004 confirmada, 3 SVGs, curva `I×t`, `FS` toggle, `width="stretch"` | `56 passed` |
| M09 | `engcalc_modulo09.zip` | Unificação `1.3 Partida de Motor` (Estática / Dinâmica) + fix `i_line_a` | a validar localmente |

## Roadmap seguinte

1. **v2 — Média Tensão (`ABNT NBR 14039`):** auditar PDF oficial com a skill
   `norma-audit-nbr` e implementar circuito radial de único motor/ramal.
2. **Pós-MT — Múltiplos motores / CCM / QGBT:** demanda (`P + jQ`), partida
   simultânea e contribuição de `Icc`.
3. **v3 — Elementos de máquinas.**

## M10 — BT genérico, Tabela 36 completa e proteção realista (2026-12-29, pronto para deploy)
- `data/cabo_bt_prysmian_b1_pvc.csv`: expandido de 4 seções (até 50 A) para a Tabela 36 completa da ABNT NBR 5410:2004 (1,5 a 1000 mm², até 906 A, Cu PVC 70 °C, método B1, 3 cond. carregados, p. 101).
- `app/streamlit_app.py`: captura `ValueError` em 1.1, 1.2 e 1.4 sem traceback; remove rótulos fixos de `DJ = Ib` e `7,5 kW` dos SVGs; adiciona seletor de disjuntor fixo comercial vs. disjuntor-motor ajustável em 1.4 compartilhado via `st.session_state`.
- `ui/diagrams.py` e `ui/presenters.py`: SVG unifilar genérico, lista comercial padronizada de disjuntores, bounds da tabela e aviso FS calculado pela corrente real.
- `tests/test_ui.py`: 15/15 testes passando no sandbox (incluindo 30,2 A -> 16,0 mm², 80 A, 150 A, SVG genérico e sugestão comercial).
- ADR: `docs/decisoes/011_gemini_bt_generico_tab36_e_protecao.md`.

## M11 — v2 Módulo 2.1: Condutor MT (ABNT NBR 14039:2003, 2026-12-29)
- `data/cabo_mt_nbr14039_tab28_cu.csv`: Tabela 28 completa (Cu, XLPE/EPR 90 °C, <= 8,7/15 kV, 10–1000 mm², métodos A–I).
- `engcalc/mt_conductor.py`: cálculo genérico (por `Ib` ou `kVA`), Tabelas 32/33/44, trava `6.2.3.5` (proibição PVC/PE > 3,6/6 kV) e marcação `nao_verificado` para `6.2.3.3` e `6.2.6`.
- `ui/presenters.py` e `app/streamlit_app.py`: seletor **Média Tensão** habilitado com página `2.1 Condutor MT` (Resultados, Auditoria e Como funciona?).
- Testes no sandbox: `8/8` (`test_mt_conductor.py`) + `15/15` (`test_ui.py`) = **`23/23 PASSED`**.
- ADR: `docs/decisoes/012_gemini_condutor_mt_nbr14039.md`.

## M12 — v2 Módulo 2.2: Queda de tensão MT (ABNT NBR 14039:2003, 2026-12-29)
- `engcalc/mt_voltage_drop.py`: regime <= 5% (`6.2.7.1`) e partida por limite do equipamento (`6.2.7.2`, sem teto fixo de 10%), `L_max(Ib)` e `L*(Iz_corr)`.
- `ui/presenters.py` e `app/streamlit_app.py`: navegação lateral MT com `2.1` e `2.2`.
- Testes no sandbox: `8/8` (`2.2`) + `8/8` (`2.1`) + `15/15` (`UI`) = `31/31 PASSED`.
- Mini-relatório: `EngCalc_Relatorio_M12.pdf`.
- ADR: `docs/decisoes/013_gemini_queda_tensao_mt_nbr14039.md`.
- **M13 (2026-12-29):** Módulo `2.3 Proteção e curto-circuito MT` (`engcalc/mt_protection.py`, `ABNT NBR 14039:2003` — `5.3.1`, `6.2.6`, `6.3.3.5.1`, `6.4.3.1.1`, Tabelas 41–42), fix do rótulo do botão MT e raw strings LaTeX (`r"""..."""`). **41/41** testes passando na sandbox (`10` novos em `tests/test_mt_protection.py`). Mini-relatório: `EngCalc_Relatorio_M13.pdf`.
