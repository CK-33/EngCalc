# ADR-015 — Modelo de Projeto `engcalc.project.v1` (Fase 2 — M14)

- **Data:** 2026-12-30
- **Status:** Aceito (M14, estritamente aditivo)
- **Módulos afetados:** `engcalc/project_model.py`, `tests/test_project_model.py` (zero alterações em BT 1.1–1.4 ou MT 2.1–2.3)

## Contexto
Com a Fase 1 concluída e auditada (`100/100` pytest, `20/20` Mutation Score, benchmarks externos E1–E4 e estresse extremo S1–S6), o próximo passo é sair de cálculos isolados por tela e introduzir uma **estrutura única de projeto elétrico** capaz de alimentar tanto a futura persistência em disco quanto o workbench CAD/API da Fase 3 (`FastAPI + React`).

## Decisões
1. **Entidades imutáveis (`@dataclass(frozen=True)`)**: `Project`, `Bus`, `Cable`, `ProtectionDevice`, `MotorLoad`, `Circuit` e `CalcSnapshot`, versionadas sob `schema_version = "engcalc.project.v1"`.
2. **Integridade referencial + detecção de ciclos**: `validate_project()` bloqueia IDs duplicados, referências pendentes, auto-laços e ciclos no grafo de alimentadores (DFS de 3 cores).
3. **Invalidação automática via `input_hash` SHA-256**: `compute_input_hash(circuit, project)` gera hash determinístico de todas as entradas elétricas relevantes do circuito (barramento, cabo, proteção, motor e normas ativas). `is_snapshot_stale()` detecta imediatamente qualquer alteração a montante.
4. **Agregação complexa bottom-up `S = P + jQ`**: `aggregate_bus_loads()` propaga potência ativa e reativa dos circuitos terminais até os barramentos superiores (MT/BT), respeitando `demand_factor` por circuito, `diversity_factor` por barramento e rendimento elétrico `P_elec = P_mec / η` para motores. Cargas capacitivas reduzem `Q`.

## Consequências
- **Positivas:** serialização JSON limpa sem dependências externas; auditabilidade exata de resultados obsoletos; base pronta para `M15` (integração de recálculo automático em cascata com os motores BT/MT existentes) e para a API da Fase 3.
- **Limitação explícita:** `M14` ainda não integra automaticamente a execução dos módulos `1.1–2.3` sobre o grafo — isso será entregue no `M15`.
