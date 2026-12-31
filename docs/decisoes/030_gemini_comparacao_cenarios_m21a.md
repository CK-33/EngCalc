# 030 — Comparação de cenários não destrutiva (M21a)

## Decisão
Implementado o micro-módulo M21a para clonagem não destrutiva do projeto-base, edição isolada de parâmetros de circuito no clone, recálculo real via API e comparação lado a lado com promoção explícita.

## Isolamento não destrutivo
- `createScenario` em `web/src/utils/scenarioDiff.js` clona `baseProject` com `structuredClone` (fallback `JSON.parse(JSON.stringify(...))`).
- Edições em `ScenariosView` (`handleUpdateScenarioCircuit`) e recálculos (`handleRecalculateScenario`) operam exclusivamente sobre `scenario.projectData`, enviando apenas o clone para `POST /api/recalculate` e `POST /api/safety`.
- O projeto principal (`projects` em `App.jsx`) só é alterado quando o usuário clica em **Promover para projeto principal** e confirma em `window.confirm`, disparando `pushHistory("Cenário", "Promovido: <nome>")` e `runCascadeAndSafety(nextProject, { force: false })`.

## Persistência
- Cenários salvos em `localStorage` sob a chave dedicada `engcalc_scenarios_v21a`, indexada por `activeId` do projeto, preservando compatibilidade total com `engcalc_projects_v17b`.

## Validação
- `cd web; npm run build; cd ..`: concluído com zero erros (`41 modules transformed`, `dist/assets/index-BTZOKwoj.js`).
