# ADR 019 — Redesign Web Apple-like da Bancada Unifilar (M17b)

- **Data:** 2026-12-30
- **Status:** Empacotado para instalação local
- **Escopo:** Somente camada visual React/CSS/SVG em `web/` (zero alterações em `engcalc/`, `api/main.py` ou `tests/`).

## Decisão

Refatorar `web/index.html`, `web/src/styles.css` e `web/src/App.jsx` para uma estética web limpa inspirada em interfaces macOS/Apple e no protótipo visual de referência:

1. **Barra lateral minimalista:** seletor de projetos com persistência em `localStorage`, clonagem via `+ Novo projeto` e exportação/importação `.engcalc.json` com validação em `POST /api/validate`.
2. **Cabeçalho direto com CTA lima:** dispara recálculo completo (`POST /api/recalculate` com `force=true`) seguido automaticamente de varredura de segurança (`POST /api/safety`).
3. **Palco central esmeralda:** diagrama unifilar SVG estilizado com halo radial e 6 indicadores clicáveis (`Barramentos`, `Ampacidade`, `Tensão / ΔV`, `Proteção 50/51`, `Partida Motor`, `Curto-circuito`) ligados por linhas de chamada ao nó correspondente.
4. **Lista filtrável de verificações + edição inline:** chips `Todos` / `Atenção` / `Atende`, badges de status e ajuste rápido de comprimento (`length_m`) com recálculo imediato na API.
5. **Responsividade mobile:** transforma a sidebar em chips horizontais e os callouts em pílulas logo abaixo do palco em telas `<= 920px`.

## Verificação

- Nenhuma nova dependência `npm` adicionada.
- Compatibilidade total com os endpoints existentes da API `M17` (`/health`, `/api/demo`, `/api/validate`, `/api/recalculate`, `/api/safety`).
- Empacotado com `MANIFEST_M17b.json` (tamanho em bytes e SHA-256).
