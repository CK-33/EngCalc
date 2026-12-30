# ADR 022 — Ambiente central de dimensionamento do circuito (M18c)

- **Status:** Implementado
- **Data:** 2026-12-30
- **Escopo:** `web/src/components/CircuitWorkspace.jsx`, `web/src/App.jsx`, `web/src/styles.css`

## Contexto
Após o explorador hierárquico (M18b), era necessário estruturar a inspeção de circuitos em abas contextuais fiéis ao nível de tensão (BT `1.1–1.4` / MT `2.1–2.3`) e às 3 sub-abas padrão (**Resultados**, **Auditoria e relatório**, **Como funciona?**), sem inventar valores ou cláusulas normativas.

## Decisão
1. Criado `web/src/components/CircuitWorkspace.jsx` com:
   - Suporte aos 5 estados normativos (`atende`, `atende_sob_premissas`, `nao_atende`, `nao_verificado`, `indeterminado`).
   - Detecção de edição pendente (`isLengthDirty`) exibindo badge **`Desatualizado`**, aviso contextual e ponto âmbar nas abas impactadas (`1.2`/`1.4` em BT, `2.2`/`2.3` em MT).
   - Sub-aba **Resultados** com edição inline de `length_m` e exibição exclusiva de dados reais de `calcMap` (M15) e `safetyMap` (M16).
   - Sub-aba **Auditoria e relatório** consolidando `calcReport.summary` e `safetyReport.checks` com origem explícita (`M15 cascade` / `M16 safety`).
   - Sub-aba **Como funciona?** com resumo técnico objetivo de cada módulo.
2. Integrado ao `App.jsx` quando `selCircuit` está selecionado, mantendo intactos o palco esmeralda, o `ProjectExplorer`, o resumo de `selBus`, `Dados da instalação` e os cards de `Acesso rápido (Fase 1)`.

## Fora de escopo
- Sem alterações em `engcalc/`, `api/` ou `tests/`.
- Sem novas dependências npm.
- O painel inferior recolhível fica para o `M18d`.

## Validação
- `cd web; npm run build; cd ..` executado sem erros.
