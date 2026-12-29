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
