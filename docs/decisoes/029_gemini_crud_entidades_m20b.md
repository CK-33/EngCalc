# Decisão 029 — CRUD Real de Barramentos e Circuitos (M20b)

**Data:** 2026-12-30  
**Escopo:** Frontend (`web/`) — zero alterações em `engcalc/`, `api/`, `tests/` e sem novas dependências npm.

## O que foi implementado

1. **Helpers puros (`web/src/utils/projectMutations.js`):**
   - `slugEntityId(prefix, rawName, existingIds)`: gera IDs únicos (`BUS-...`, `CT-...`, `CB-...`, `MOT-...`).
   - `addOrUpdateBus(project, busData, isEdit)`: cria/edita `Bus` seguindo exatamente os campos de `engcalc/project_model.py` (`id`, `name`, `voltage_kv`, `level`, `system`, `upstream_bus_id`, `diversity_factor`, `notes`).
   - `deleteBus(project, busId)`: bloqueia exclusão com mensagem em PT-BR quando:
     - resta apenas 1 barramento no projeto;
     - existe circuito com `from_bus_id === busId` ou `to_bus_id === busId`;
     - existe barramento filho com `upstream_bus_id === busId`.
   - `addOrUpdateCircuit(project, circuitData, isEdit)`: cria/edita `Circuit` usando `CircuitKind` real (`general`, `motor`, `feeder`, `lighting`, `socket`). Quando informado `length_m > 0`, cria ou atualiza o registro em `cables` (`cable_id`). Quando `kind === "motor"`, cria ou atualiza o registro obrigatório em `motors` (`MotorLoad` / `motor_id`).
   - `deleteCircuit(project, circuitId)`: remove o circuito sem mutar o projeto original.

2. **Modal Apple-like (`web/src/components/EntityEditorModal.jsx`):**
   - Suporta `mode = "bus"` e `mode = "circuit"` (criação e edição).
   - Exibe erros de validação retornados por `POST /api/validate` inline (`.entity-error-box`), sem fechar o modal nem corromper o estado do projeto.

3. **Integração na interface:**
   - `web/src/components/ProjectExplorer.jsx`: botão `+ Barramento` no cabeçalho do grupo BT; ações hover/ativas em cada barramento (`+`, `✎`, `×`) e em cada circuito (`✎`, `×`).
   - `web/src/components/CircuitWorkspace.jsx`: botões `Editar circuito` e `Excluir` ao lado de `Fechar`.
   - `web/src/App.jsx`: gerenciamento de `entityModal`, validação via `POST /api/validate`, persistência em `localStorage`, registro em `BottomDock` (`pushHistory`) e recálculo automático via `runCascadeAndSafety(nextProj, { force: false })`. Também adicionados `+ Circuito aqui`, `Editar barramento` e `Excluir` na inspeção de barramento (`selBus`), além da atualização do texto de estado vazio no palco esmeralda.
   - `web/src/styles.css`: estilos limpos para `.entity-modal`, `.entity-form-grid`, `.tree-row-actions`, `.entity-error-box`, `.explorer-add-bus-btn` e `.cw-header-actions`.

## Validação

- Build de produção executado com `cd web; npm run build; cd ..` (sem erros).
