# ADR 026 — Dependências/invalidação e Acesso rápido conectado à API (M19c)

- **Status:** Implementado
- **Data:** 2026-12-30
- **Escopo:** `api/dependency_service.py`, `api/main.py`, `tests/test_api_m19c.py`, `web/src/components/StandaloneToolView.jsx`, `web/src/App.jsx`, `web/src/styles.css`

## Contexto
Com os endpoints BT (`M19a`) e MT (`M19b`) prontos, o `M19c` fecha o ciclo do `M19` adicionando rastreio determinístico de invalidação no backend e conectando as 7 ferramentas de **Acesso rápido (Fase 1)** no frontend diretamente às rotas reais da API FastAPI.

## Decisão
1. Criado `api/dependency_service.py` com `NORMATIVE_STATES`, `normalize_status` (preservando os 5 estados normativos) e `compute_invalidated_modules` (mapa explícito BT/MT sem heurísticas ocultas).
2. Registrada a rota `POST /api/dependencies` em `api/main.py`.
3. Criado `web/src/components/StandaloneToolView.jsx` substituindo o placeholder de `Acesso rápido (Fase 1)` no `App.jsx`:
   - Payload JSON editável inicializado com os mesmos exemplos válidos de `test_api_m19a.py` e `test_api_m19b.py`.
   - Botão lima **Executar verificação** chamando a rota `POST` correspondente.
   - 3 sub-abas padrão (**Resultados**, **Auditoria e relatório**, **Como funciona?**) exibindo apenas dados reais da API.

## Validação
- `ruff check`, `ruff format --check`, `pytest` e `npm run build` executados ao final da etapa.
