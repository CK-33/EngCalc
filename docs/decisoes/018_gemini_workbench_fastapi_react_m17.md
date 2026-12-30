# ADR-018 — Workbench Unifilar FastAPI + React (Fase 3 — M17)

- **Data:** 2026-12-30
- **Status:** Aceito (M17, estritamente aditivo)
- **Novos caminhos:** `api/`, `web/`, `tests/test_api_m17.py`
  (zero alterações em `engcalc/`, `app/streamlit_app.py` ou `ui/`)

## Contexto
Com a Fase 1 (`1.1–1.4`, `2.1–2.3`) auditada e a Fase 2 (`M14–M16`) pronta,
o próximo salto é oferecer um **workbench unifilar interativo** em paralelo ao
Streamlit — sem reescrever nenhuma equação Python e alinhado ao stack React
do MotorLab.

## Decisões
1. **Handlers puros em `api/main.py`**: toda a lógica HTTP delega para
   `handle_health`, `handle_demo`, `handle_validate`, `handle_recalculate` e
   `handle_safety`, permitindo testes unitários mesmo sem servidor ativo.
2. **Importação tardia do FastAPI**: `create_app()` importa `fastapi` apenas
   quando disponível, evitando quebrar ambientes mínimos de CI/pytest.
3. **Frontend React + Vite + SVG (`web/`)**: diagrama unifilar clicável da
   planta (`SE 13,8 kV → QGBT 380 V → CCM-01 / Iluminação → M75 / M15`),
   codificado por status (`atende`, `premissas`, `nao_verificado`, `nao_atende`),
   com painel lateral inspetor e tabela de partida `DOL / Y-Δ / Soft-Starter`.
4. **Convivência pacífica com Streamlit**: `Abrir_EngCalc.bat` continua
   abrindo o Streamlit normalmente enquanto o workbench evolui em `api/` + `web/`.
