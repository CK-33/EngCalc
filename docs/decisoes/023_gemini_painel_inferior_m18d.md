# ADR 023 — Painel inferior recolhível (M18d)

- **Status:** Implementado
- **Data:** 2026-12-30
- **Escopo:** `web/src/components/BottomDock.jsx`, `web/src/App.jsx`, `web/src/styles.css`

## Contexto
Para concluir a bancada M18 (Explorador M18b + Workspace do circuito M18c), faltava um painel inferior recolhível para consolidar diagnósticos, auditoria resumida, histórico real da sessão e pendências sem poluir o palco esmeralda.

## Decisão
1. Criado `web/src/components/BottomDock.jsx` iniciando recolhido (`dockOpen = false`) com 4 abas: **Diagnósticos**, **Auditoria**, **Histórico** e **Pendências**.
2. Todos os dados são derivados exclusivamente dos estados reais (`error`, `calcMap`, `safetyMap`, `project` e `historyLog` real da sessão, limitado a 50 entradas).
3. No `App.jsx`, adicionado helper `pushHistory(type, message)` registrando recálculos, edições de comprimento e criação/exportação/importação de projetos.
4. Cliques em circuitos no dock sincronizam `activeNav` e abrem o `CircuitWorkspace` correspondente.

## Fechamento do M18
- M18a: correção semântica do palco esmeralda e lentes translúcidas (`.stage-lens-bar`).
- M18b: `ProjectExplorer` recolhível com separação BT/MT e Acesso rápido (Fase 1).
- M18c: `CircuitWorkspace` com abas contextuais BT `1.1–1.4` / MT `2.1–2.3` e 3 sub-abas padrão.
- M18d: `BottomDock` recolhível com Diagnósticos, Auditoria, Histórico e Pendências.

## Validação
- `cd web; npm run build; cd ..` executado sem erros.
