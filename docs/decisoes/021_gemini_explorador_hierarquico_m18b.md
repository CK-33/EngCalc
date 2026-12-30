# ADR 021 — Explorador hierárquico recolhível (M18b)

- **Status:** Implementado
- **Data:** 2026-12-30
- **Escopo:** `web/src/components/ProjectExplorer.jsx`, `web/src/App.jsx`, `web/src/styles.css`

## Contexto
Com a estabilização do palco esmeralda e da barra de lentes translúcidas (`.stage-lens-bar`), o painel esquerdo precisava evoluir de uma lista plana de projetos para um explorador hierárquico da instalação com separação explícita entre **BT (Baixa tensão)** e **MT (Média tensão)**, além de atalhos honestos para as ferramentas da Fase 1.

## Decisão
1. Criado `web/src/components/ProjectExplorer.jsx` com modo expandido (`264px`) e recolhido (`48px`), preservando a estética Apple clara com borda sutil (`1px solid var(--border-subtle)`).
2. Organizada a árvore em: **Visão geral**, **Dados da instalação**, **BT — Baixa tensão**, **MT — Média tensão** (barramentos expansíveis + circuitos com `status-dot` real) e **Acesso rápido (Fase 1)** dividido em NBR 5410 e NBR 14039.
3. No `App.jsx`:
   - Cliques em `bus`/`circuit` na árvore mantêm o palco esmeralda visível e abrem o inspetor/editor inline.
   - `Dados da instalação` exibe metadados reais do projeto e tabela resumida de barramentos com `busLoads`.
   - Itens de `Acesso rápido (Fase 1)` exibem um card honesto indicando integração futura via API nos módulos `M19a` / `M19b`, sem cálculos locais fictícios.
4. No mobile (`<= 920px`), foi adicionado um botão compacto `Explorador` ao lado dos chips de projeto para abrir/fechar a árvore acima do workspace.

## Fora de escopo
- Sem alterações em `engcalc/`, `api/` ou `tests/`.
- Sem novas dependências npm.
- As 3 abas de inspeção (M18c) e o painel inferior (M18d) ficam para os próximos micro-módulos.

## Validação
- `cd web; npm run build; cd ..` executado sem erros.
