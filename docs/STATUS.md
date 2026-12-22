# STATUS — EngCalc

**Atualizado:** 2026-12-22 · **Módulo atual:** M05 (Interface Streamlit + `ui/`) · **Base:** commit local de `M04`

## Feito
- `M00` (`e81101d`): contrato de dados + ADR `001` (9 passed).
- `M01` (`ba37629`): `1.1` condutor BT (`4,0 mm²` WEG W22; `6,0 mm²` MD-1) — 16 passed.
- `M02` (`8e253c2`): `1.2` queda de tensão em regime e comprimento crítico — 24 passed.
- `M03` (`6c32b50`): `1.3` partida estática e diagnóstico de gargalo — 32 passed.
- `M04` (em deploy local): `1.4` proteção, disjuntor e curto adiabático — 39 passed esperados.
- `M05` entregue no `.zip` (com PDF): `ui/presenters.py`, `app/streamlit_app.py`, `tests/test_ui.py`, ADR `006` — 45 passed esperados na IDE (incluindo 2 smoke tests).

## Em andamento
- Deploy local do `M04` e do `M05` na IDE (`ruff`, `pytest`, commits locais sem `git push`).

## Backlog / Refinamento Futuro
- **Refinar premissas `assumida` (registrado explicitamente):** substituir `Scc`, transformador, `cos φ_p`, carga, `t_cc`, `k_i2`, `k_mag`, `Icu` e `k_pico` por dados reais de projeto e catálogos (ex.: WEG MPW).
- Confirmar edição vigente da `ABNT NBR 5410` (itens `6.2.7`, `6.5.1.3.3`, `5.3.4`/`5.3.5`, `k = 115`).
- Conferir `R_ca` e `X` de `4,0 mm²` no Guia Prysmian para avaliar `4,0 mm²` em `1.2`–`1.4`.
- Integração dinâmica de partida vinda do **MotorLab** (gate de fechamento da v1).

## Próximos passos
- **Italo / IDE:** concluir M04, aplicar `engcalc_modulo05.zip`, rodar `ruff` + `pytest` e testar `.\run_app.bat`.
