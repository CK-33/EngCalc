# 002 — Dimensionamento de condutor BT (1.1) e motor WEG W22 7,5 kW (M01)

Autor: Gemini (com aprovação do Italo para usar dados web oficiais do WEG W22)
Data: 2026-12-21
Estado: aceita

## Contexto
Após o fechamento do M00 (`e81101d`), o primeiro cálculo funcional (`1.1`) precisava
implementar o dimensionamento por seção mínima e ampacidade usando o motor real
**WEG W22 IR3 Premium 7,5 kW (produto 11407291)**, mantendo o exemplo **MD-1** da
apostila como teste de regressão separado.

## Decisão
1. **Dados oficiais do motor (origem `catalogo`):** obtidos em `weg.net/catalog/weg/BR/pt/compare/11407291`
   em 2026-12-21 (`7,5 kW`, 4P, `380 V`, `60 Hz`, `In = 15,2 A`, `eta = 91,7%`,
   `cos phi = 0,82`, `Ip = 142 A`, `Ip/In = 9,4`, `1775 rpm`, `J = 0,0563 kg·m²`).
2. **Parâmetros do circuito (origem `assumida`):** até que o Italo feche a instalação
   definitiva, `FT = 0,87` (40 °C, PVC 70 °C), `FA = 0,65` (4 circuitos agrupados) e
   `S_min = 2,5 mm²` entram como premissas explícitas — levando o veredito parcial para
   `atende_sob_premissas`.
3. **Tabela CSV (`data/cabo_bt_prysmian_b1_pvc.csv`):** contém apenas os 4 pontos
   conferidos na apostila (`2,5 -> 21 A`, `4,0 -> 28 A`, `6,0 -> 36 A`, `10,0 -> 50 A`),
   nas unidades originais da fonte (`mm²`, `A`), sem inventar linhas adicionais.
4. **Critérios ainda não implementados:** `queda_tensao`, `partida_motor`,
   `curto_circuito`, `sobrecarga` e `choque_eletrico` são emitidos explicitamente como
   `nao_verificado` (lógica AND).

## Alternativas descartadas e por quê
- **Usar página de revenda antiga (`14,8 A`, `1765 rpm`):** descartado por divergir da
  ficha oficial atual em `weg.net` (`15,2 A`, `1775 rpm`).
- **Embutir tabela completa de ampacidade sem fonte primária:** descartado para não
  inventar valores não conferidos.

## Impacto (arquivos, testes, interfaces)
- Novos: `data/cabo_bt_prysmian_b1_pvc.csv`, `engcalc/conductor.py`,
  `tests/test_conductor.py`, `notebooks/01_conductor.ipynb`,
  `docs/decisoes/002_gemini_condutor_bt.md`, `docs/EngCalc_Relatorio_M01.pdf`,
  `docs/PROMPT_DEPLOY_M01.md`.
- Atualizados: `docs/STATUS.md`, `docs/previsoes.md`.

## Verificação feita (comando e resultado)
- Sandbox Linux (Python 3.11.2): 7/7 testes de `test_conductor.py` + 7/7 de `test_core.py`
  aprovados; `Ib_calc = 15,16 A` vs. `15,20 A` (erro `0,28%`).
- `ruff` e `pytest` nativos ficam para o agente da IDE local (Windows `.venv`).

## O que o outro precisa conferir
- Rodar `ruff check .`, `ruff format --check .`, `pytest -q` e validar a seção `4,0 mm²`
  (WEG W22 `15,2 A`, folga `+4,2%`) vs. `6,0 mm²` (MD-1 `17,2 A`).

## Incertezas abertas
- Edição vigente da `ABNT NBR 5410` e confirmação dos valores secundários do Guia Prysmian.
- Comprimento do circuito, método definitivo, temperatura e agrupamento do caso base.
