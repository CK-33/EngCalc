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
