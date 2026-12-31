# 028 — Layout dinâmico do unifilar e gestão de projetos (M20a)

- **Data:** 2026-12-30
- **Autor:** Gemini (via Kilo)
- **Escopo:** Frontend (`web/`) — zero alterações em `engcalc/`, `api/`, `tests/` e zero novas dependências npm.

## O que foi feito

1. **Templates de projeto (`web/src/utils/projectTemplates.js`)**:
   - `slugProjectId(name)`: geração determinística de `project_id` sem acentos.
   - `createEmptyProject(name, schemaVersion)`: cria um projeto `engcalc.project.v1` mínimo com 1 barramento raiz (`BUS-QGBT-01`, `QGBT Principal`, `voltage_kv: 0.38`, `level: "BT"`, `system: "3F"`, `upstream_bus_id: null`, `diversity_factor: 1.0`, `notes: ""`) e `circuits: []`.
   - `cloneProject(sourceProject, name)`: clona o projeto atual atribuindo novo `project_id` e `name` (removendo eventual `id` legado na raiz para manter aderência a `engcalc/project_model.py`).

2. **Layout dinâmico do grafo unifilar (`web/src/utils/unifilarLayout.js`)**:
   - Função pura `buildUnifilarLayout(project)` que calcula profundidade por `upstream_bus_id`, camadas verticais (`layerGap = 118`), largura proporcional às saídas, arestas de alimentação entre barramentos (com símbolo de trafo quando MT → BT) e nós terminais (motores como círculo `M`, demais cargas como card retangular).
   - Retorna `{ busNodes, circuitNodes, edges, viewBox, isEmpty }`, suportando tanto a Planta Industrial Demo quanto o Projeto em branco (1 barramento centralizado).

3. **Gestão de projetos (`ProjectExplorer.jsx` e `App.jsx`)**:
   - Modal compacto Apple-like ao clicar em `+ Novo projeto` com campo `Nome do projeto` e escolha explícita entre `Projeto em branco` e `Duplicar projeto atual`.
   - Ações discretas `Renomear` e `Excluir` (desabilitado se restar apenas 1 projeto, com confirmação) no hover/ativo de cada item.
   - Indicador honesto de persistência no rodapé da sidebar: `Salvo localmente · HH:MM` com tooltip `"Use Baixar cópia para salvar em arquivo"`.

4. **Integração no palco esmeralda (`App.jsx` e `styles.css`)**:
   - SVG estático substituído pela renderização dinâmica de `unifilarLayout`, preservando `.stage-lens-bar`, `nodeOpacity`, cores por status normativo e clique para inspeção no `CircuitWorkspace`.
   - Quando `layout.isEmpty === true`, exibe a mensagem limpa abaixo do barramento raiz: `"Barramento pronto — adicione circuitos no M20b ou importe um .engcalc.json."`
