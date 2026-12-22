# 003 — Queda de tensão em regime BT e distinção L_max vs L* (M02)

Autor: Gemini
Data: 2026-12-22
Estado: aceita

## Contexto
Após o M01 (`ba37629`), o módulo `1.2` implementa a queda de tensão em regime
permanente em BT, corrigindo a ambiguidade encontrada na apostila (pág. 6) entre
`L*(Iz_corr)` (`133 m`) e `L_max(Ib)` (`157 m`).

## Decisão
1. **Aproximação fasorial em fase:** `k_v = k * (R cos φ + X sen φ)` com
   `k = sqrt(3)` (trifásico) ou `2` (monofásico), convertendo `m -> km` na fronteira.
2. **Separação explícita de comprimentos:** o resultado devolve `L_max_Ib_m` (com a
   corrente física de projeto `Ib`) e, opcionalmente, `L_star_Iz_corr_m` (com a
   ampacidade corrigida `Iz_corr`), evitando confusão conceitual.
3. **Dados de cabo verificados:** usa `6,0 mm²` (`R_ca = 3,69 Ω/km`, `X = 0,17 Ω/km`,
   Guia Prysmian Rev. 9 Tab. 28 via apostila, pág. 13). Não inventamos `R` e `X` para
   `4,0 mm²` até que o Italo confira a tabela primária.
4. **Limite de 4%:** entra como `InputValue` com origem `assumida` e referência
   `"a confirmar na NBR 5410"`.

## Alternativas descartadas e por quê
- **Estimar R/X de 4,0 mm² por regra de três:** descartado por risco de erro sem
  conferência direta da tabela Prysmian (especialmente para `X`).
- **Embutir 4% como constante fixa:** descartado pela governança do projeto.

## Impacto (arquivos, testes, interfaces)
- Novos: `engcalc/voltage_drop.py`, `tests/test_voltage_drop.py`,
  `notebooks/02_voltage_drop.ipynb`, `docs/decisoes/003_gemini_queda_tensao_bt.md`,
  `docs/EngCalc_Relatorio_M02.pdf`, `docs/PROMPT_DEPLOY_M02.md`.
- Atualizados: `docs/STATUS.md`, `docs/previsoes.md`.

## Verificação feita (comando e resultado)
- Sandbox Linux (Python 3.11.2): 22/22 testes (`7 core + 7 conductor + 8 voltage_drop`)
  aprovados; `0` linhas `> 88` chars em `.py` e células de código do `.ipynb`.
- Regressão MD-1: `k_v = 5,623 V/(A·km)`, `L_max(Ib) = 157,2 m`, `L*(Iz_corr) = 132,5 m`.
- Pendente no Windows `.venv`: `ruff check .`, `ruff format --check .` e `pytest -q`.

## O que o outro precisa conferir
- Validar `ruff`/`pytest` locais e conferir `R` e `X` de `4,0 mm²` no Guia Prysmian
  se quiser testar `4,0 mm²` diretamente em `1.2`.

## Incertezas abertas
- Edição vigente da `ABNT NBR 5410` e confirmação dos limites 4%, 5%, 7% e 10% (partida).
- Comprimento definitivo do cabo no caso base (provisório: `80 m`).
