# ADR 006 — Interface Streamlit e Camada Testável `ui/` (M05)

**Status:** Aceito (v1) · **Data:** 2026-12-22 · **Base:** commit local de `M04`

## Contexto
Com os quatro módulos elétricos da v1 implementados (`1.1` condutor, `1.2` queda de tensão em regime, `1.3` partida estática, `1.4` proteção e disjuntor), é hora de substituir a tela de catálogo provisória em `app/streamlit_app.py` pela interface navegável do **EngCalc**.

## Decisão
1. **Separação estrita (`ARCHITECTURE.md`):**
   - `engcalc/`: cálculos puros sem dependência de Streamlit.
   - `ui/presenters.py`: orquestração, montagem de `InputValue`, formatação de tabelas, badges de status (cobrindo todos os 5 estados de `Status`, inclusive `INDETERMINATE_TOLERANCE`) e catálogo v1/v2/v3.
   - `app/streamlit_app.py`: camada fina de apresentação (sidebar, métricas, tabelas e gráficos Matplotlib com `plt.close(fig)`).
2. **Testes sem sessão Streamlit:** `tests/test_ui.py` valida diretamente `ui/presenters.py` (6 testes).
3. **Transparência na tela:** todos os módulos v1 pré-carregam os dados oficiais do **WEG W22 `11407291`**, exibem tabela de rastreabilidade (`catalogo`, `norma`, `assumida`) e mantêm aviso explícito sobre cláusulas da `ABNT NBR 5410` pendentes de confirmação e premissas provisórias para refinamento futuro.

## Consequências
- Executar `.\run_app.bat` passa a abrir a suite interativa completa do núcleo BT da v1.
- A evolução futura para catálogos reais (ex.: WEG MPW) e curva dinâmica vinda do **MotorLab** exige mudanças mínimas em `app/` e `ui/`.
