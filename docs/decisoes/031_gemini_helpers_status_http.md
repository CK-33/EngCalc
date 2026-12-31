# 031 — Helpers centralizados de estado HTTP e normativo (M21b pré)

**Data:** 2026-12-31
**Autor:** gemini
**Status:** aceito
**Escopo:** `web/src/utils/status.js`, `web/src/utils/http.js`

## Contexto
Antes desta mudança, cada componente do workbench React (`App.jsx`, `ProjectExplorer.jsx`,
`CircuitWorkspace.jsx`, `BottomDock.jsx`, `StandaloneToolView.jsx`, `ScenariosView.jsx`)
definia sua própria cópia local de `resolveStatusPill` / `statusPillInfo` e de `STATUS_COLOR` /
`STATUS_DOT_COLOR`, com variações de texto (`"Não verif."` vs `"Não verificado"`), classes
(`neutral` vs `warn`) e tratamento inconsistente do valor cru `"indeterminado_por_tolerancia"` do
núcleo Python (`engcalc/core.py` usa `INDETERMINATE_TOLERANCE = "indeterminado_por_tolerancia"`).

Além disso, todas as chamadas `fetch(...)` em `App.jsx` e `StandaloneToolView.jsx` eram feitas sem
timeout, podendo travar a interface indefinidamente quando o backend FastAPI não responde.

## Decisão
Criar dois módulos puros em `web/src/utils/`:

1. `status.js` — fonte única dos 5 estados normativos (`atende`, `atende_sob_premissas`,
   `nao_atende`, `nao_verificado`, `indeterminado`) com:
   - `normalizeStatus(raw)`: mapeia `"indeterminado"`, `"indeterminado_tolerancia"` e
     `"indeterminado_por_tolerancia"` para `"indeterminado"`; devolve `"idle"` para vazio/desconhecido.
   - `statusPillInfo(raw)`: devolve `{ cls, text }` em PT-BR (`ok`/`"Atende"`,
     `warn`/`"Premissas"`, `fail`/`"Revisar"`, `neutral`/`"Não verificado"`,
     `indeterminate`/`"Indeterminado"`, `idle`/`"Pendente"`).
   - `STATUS_COLOR` e `STATUS_DOT_COLOR` mapeando os 5 estados de forma consistente.

   Todos os componentes acima foram refatorados para importar de `status.js`, eliminando as cópias
   locais duplicadas.

2. `http.js` — `fetchWithTimeout(url, options, timeoutMs = 8000)` usando `AbortController` com
   `clearTimeout(timer)` em ambos os caminhos (sucesso/erro), lançando erro em PT-BR
   (`"Tempo limite esgotado ao comunicar com a API"`) em caso de timeout.

   `App.jsx` e `StandaloneToolView.jsx` agora usam `fetchWithTimeout`. A chamada `GET /api/demo`
   em `App.jsx` ganha `if (!d.ok) throw new Error("Falha ao carregar projeto demo");`.

## Consequências
- Comportamento e visual preservados (Apple claro + palco esmeralda + CTA lima intactos).
- Nenhuma nova dependência npm instalada.
- Nenhuma alteração em `engcalc/`, `api/` ou `tests/`.
- `dirtyModules` / `dependency_service.py` inalterados: `length_m` continua invalidando apenas
  `1.2`/`2.2` e `1.4`/`2.3` (ampacidade não depende de comprimento de cabo).

## Rastreabilidade
- M19a/M19b: contrato `audit_rows` idêntico BT/MT preservado.
- M21a: `deriveOverallStatus` em `scenarioDiff.js` agora normaliza statuses via `normalizeStatus`.
- M21b (PDF): nenhuma dependência direta, mas o estado centralizado facilita o relatório de exportação.
