# STATUS — EngCalc

**Atualizado:** 2026-12-29 · **Módulo atual:** M07 (UX, auditoria e `Como funciona?` por seção) · **Base:** `27d60e5` (`M06`)

## Feito
- `M00` (`e81101d`): contrato de dados + ADR `001` — 9 passed.
- `M01` (`ba37629`): `1.1` condutor BT (`4,0 mm²` WEG W22; `6,0 mm²` MD-1) — 16 passed.
- `M02` (`8e253c2`): `1.2` queda de tensão em regime e comprimento crítico — 24 passed.
- `M03` (`6c32b50`): `1.3` partida estática e diagnóstico de gargalo — 32 passed.
- `M04` (deploy local): `1.4` proteção, disjuntor e curto adiabático — 39 passed esperados.
- `M05` (deploy local): primeira versão Streamlit + `ui/presenters.py` — 45 passed esperados.
- `M06` (`27d60e5`): adaptador de handoff dinâmico MotorLab v1 (`1.3d`) — 51/52 passed (`test_app_abre` deu timeout de `3 s`).
- `M07` entregue no `.zip`: corrige `KeyError` na `1.1`, move métricas para helpers testados, adiciona `ui/guides.py` (`Como funciona?` dentro de cada seção), aba **Auditoria e relatório** com exportação `.md`, gráficos escuros nativos, `.streamlit/config.toml` e `timeout=15` em `tests/test_smoke.py`. Sandbox: `51/51` unitários; IDE: **`53 passed`** esperados.

## Backlog / Refinamento Futuro
- Refinar premissas `assumida` com catálogos reais (ex.: WEG MPW).
- Confirmar edição vigente da `ABNT NBR 5410`.
- Conferir `R_ca` e `X` de `4,0 mm²` no Guia Prysmian para avaliar `4,0 mm²` em `1.2`–`1.4`.
- Contrato **MotorLab v2:** adicionar `dv_reference`, `i2t_reference` e `rotor_model`.

## Próximos passos
- **Italo / IDE:** aplicar `engcalc_modulo07.zip`, rodar `ruff` + `pytest` (esperar `53 passed`) e inspecionar visualmente via `.\run_app.bat`.
