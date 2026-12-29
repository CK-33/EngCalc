# EngCalc — STATUS

**Última atualização:** 2026-12-29 (Módulo 08 — fechamento da v1 BT)

## Módulos concluídos

| Módulo | Commit / Pacote | Escopo | Testes |
|---|---|---|---|
| M00 | `e81101d` | Contrato de dados (`engcalc/core.py`) + ADR `001` | `9 passed` |
| M01 | `ba37629` | `1.1` condutor BT (`4,0 mm²` WEG W22) + ADR `002` | `16 passed` |
| M02 | `8e253c2` | `1.2` queda de tensão e comprimento crítico + ADR `003` | `24 passed` |
| M03 | `6c32b50` | `1.3` partida estática e gargalo + ADR `004` | `32 passed` |
| M04 | deploy local | `1.4` proteção, disjuntor e curto adiabático + ADR `005` | `39 passed` (esp.) |
| M05 | deploy local | Primeira UI Streamlit + `ui/presenters.py` + ADR `006` | `45 passed` (esp.) |
| M06 | `27d60e5` | `1.3d` handoff MotorLab v1 + ADR `007` | `51/52` (timeout `3s`) |
| M07 | `8eb0b9a` | UX, tema escuro, auditoria visível, `Como funciona?` por seção + fix `1.1` | `53 passed` |
| M08 | `engcalc_modulo08.zip` | Seletor BT/MT, NBR 5410 confirmada, 3 SVGs, curva `I×t`, `FS` toggle, `width="stretch"` | a validar localmente |

## Roadmap seguinte

1. **v2 — Média Tensão (`ABNT NBR 14039`):** auditar PDF oficial com a skill
   `norma-audit-nbr` e implementar circuito radial de único motor/ramal.
2. **Pós-MT — Múltiplos motores / CCM / QGBT:** lista de cargas em barramento
   compartilhado, demanda (`P + jQ`), partida simultânea e contribuição de `Icc`.
3. **v3 — Elementos de máquinas.**
