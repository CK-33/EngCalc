# STATUS — EngCalc

**Atualizado:** 2026-12-29 · **Módulo atual:** M06 (`1.3d` Handoff MotorLab v1) · **Base:** M04/M05

## Feito
- `M00` (`e81101d`): contrato de dados + ADR `001` (9 passed).
- `M01` (`ba37629`): `1.1` condutor BT (`4,0 mm²` WEG W22; `6,0 mm²` MD-1) — 16 passed.
- `M02` (`8e253c2`): `1.2` queda de tensão em regime e comprimento crítico — 24 passed.
- `M03` (`6c32b50`): `1.3` partida estática e diagnóstico de gargalo — 32 passed.
- `M04` (pacote entregue): `1.4` proteção, disjuntor e curto adiabático — 39 passed esperados.
- `M05` (pacote entregue): `ui/presenters.py`, `app/streamlit_app.py`, `tests/test_ui.py`, ADR `006` — 45 passed esperados.
- `M06` entregue no `.zip` (com PDF): `engcalc/motorlab_handoff.py`, `tests/test_motorlab_handoff.py`, página `1.3d` no Streamlit, notebook `06_motorlab_handoff.ipynb`, ADR `007` — 52 passed esperados na IDE (incluindo 2 smoke tests).

## Correção incluída no M06
- Corrigido rótulo de unidade em `_page_protection` (`app/streamlit_app.py`): `dmap['I2t_demanda'] / 1e3` agora exibe `×10³ A²·s` em vez de `kA²·s` (`1 kA²·s = 10⁶ A²·s`).

## Backlog / Refinamento Futuro
- **Refinar premissas `assumida`:** substituir `Scc`, transformador, `cos φ_p`, carga, `t_cc`, `k_i2`, `k_mag`, `Icu` e `k_pico` por dados reais de projeto e catálogos (ex.: WEG MPW).
- Confirmar edição vigente da `ABNT NBR 5410` (itens `6.2.7`, `6.5.1.3.3`, `5.3.4`/`5.3.5`, `k = 115`).
- Conferir `R_ca` e `X` de `4,0 mm²` no Guia Prysmian para avaliar `4,0 mm²` em `1.2`–`1.4`.
- Contrato **MotorLab v2:** adicionar `dv_reference`, `i2t_reference` e `rotor_model` explícitos no JSON + sincronizar dados oficiais do motor `11407291`.

## Próximos passos
- **Italo / IDE:** validar commits locais de `M04`/`M05` (se ainda pendentes), aplicar `engcalc_modulo06.zip`, rodar `ruff` + `pytest` (esperar `52 passed`) e testar a página `1.3d Handoff MotorLab` via `.\run_app.bat`.
