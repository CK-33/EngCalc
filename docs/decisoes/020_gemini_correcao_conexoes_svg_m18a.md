# ADR 020 - Correcao de Conexoes SVG e Cabecalho do Palco Esmeralda (M18a)

- **Data:** 2026-12-30
- **Status:** Empacotado para instalacao local
- **Escopo:** Correcao pontual em `web/src/App.jsx` (zero alteracoes em `engcalc/`, `api/`, `tests/` ou dependencias `npm`).

## Alteracoes

1. **Ancoras dos 6 indicadores SVG alinhadas as bordas reais:**
   - `Barramentos` -> `(335, 65)` (borda esquerda de `BUS-MT-13K8`)
   - `Ampacidade` -> `(278, 182)` (borda esquerda de `BUS-QGBT-380`)
   - `Tensao / dV` -> `(266, 269)` (borda esquerda do card `Iluminacao`)
   - `Protecao 50/51` -> `(445, 129)` (borda direita do trafo `CT-MT-QGBT`)
   - `Partida Motor` -> `(598, 249)` (borda direita de `BUS-CCM-01`)
   - `Curto-circuito` -> `(580, 318)` (borda direita do motor `15 kW`)
2. **Linhas horizontais diretas** sem cruzamentos nem quadrados flutuantes.
3. **Rotulo `CCM-01 · 380 V`** deslocado para `x=516` (`textAnchor="start"`) para nao colidir com o alimentador vertical em `x=505`.
4. **Cabecalho limpo:** removido `"X a revisar"` duplicado de `lastSyncMsg`.
