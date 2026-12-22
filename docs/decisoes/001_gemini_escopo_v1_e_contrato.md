# 001 — Escopo da v1, numeração limpa e contrato de dados (M00)

Autor: Gemini (com aprovação de arquitetura pelo Italo e revisão prévia do Claude)
Data: 2026-12-21
Estado: aceita

## Contexto
Antes de implementar o cálculo `1.1` (condutor), o EngCalc precisava consolidar a
numeração dos módulos, a divisão entre v1 (BT), v2 (MT) e mecânica, o acoplamento
com a dinâmica do MotorLab e o contrato mínimo de dados compartilhado entre as
funções puras (`engcalc/`), notebooks, PDF e Streamlit (`ui/`, `app/`).

## Decisão
1. **Numeração limpa e escopo da v1 (Elétrica BT):**
   - `1.1` Dimensionamento de condutor
   - `1.2` Queda de tensão em regime
   - `1.3` Partida de motor (estática primeiro; dinâmica integra quando fechada no MotorLab)
   - `1.4` Proteção e disjuntor do motor (antigo `3.3`)
2. **Critério de fechamento da v1:** os módulos `1.1`, `1.2`, `1.4` e `1.3` estático
   podem ser implementados agora, mas a v1 só fecha após a dinâmica de partida do MotorLab.
3. **Fases seguintes:** v2 = Média Tensão (`NBR 14039`, foco industrial de médio porte);
   v3 = Elementos de Máquinas (explicitando nível didático/preliminar vs. normativo).
4. **Contrato em `engcalc/core.py`:** `Origin`, `Status`, `StandardRef`, `InputValue`,
   `DerivedValue`, `Verification` (com `lower_limit`/`upper_limit`), `Diagnostic`,
   `CalculationResult` e o orquestrador `Circuit`.
5. **Regras de veredito:** `nao_atende` domina; critério obrigatório ausente ou
   `nao_verificado` impede aprovação; `indeterminado_por_tolerancia` cobre bandas de
   proteção; entrada `assumida` rebaixa aprovação para `atende_sob_premissas`.
6. **Norma NBR 5410:** edição registrada explicitamente como `"a confirmar na norma"`.

## Alternativas descartadas e por quê
- **Manter disjuntor como `3.3`:** descartado por confundir ordem de implementação com
  dependência física (BT precisa fechar coordenação de sobrecarga/curto junto com `1.1`–`1.3`).
- **Funções retornando os 8 itens em texto pronto:** descartado por acoplar física e
  apresentação; retorno estruturado permite reutilizar em notebook, PDF e Streamlit.
- **Classe monolítica `Circuito` contendo todas as fórmulas:** descartado para preservar
  testes isolados e leitura didática.

## Impacto (arquivos, testes, interfaces)
- Novos: `engcalc/core.py`, `tests/test_core.py`, `docs/decisoes/001_gemini_escopo_v1_e_contrato.md`,
  `docs/PROMPT_DEPLOY_M00.md`.
- Atualizado: `docs/STATUS.md`.
- Sem alteração em `app/streamlit_app.py` nem em `tests/test_smoke.py` neste módulo.

## Verificação feita (comando e resultado)
- Sandbox Linux (Python 3.11.2, sem `pytest`/`ruff`): lógica validada por runner Python
  direto cobrindo todos os testes de `tests/test_core.py` (7/7 aprovados).
- Pendente no Windows `.venv`: `ruff check .`, `ruff format --check .` e `pytest -q`.

## O que o outro precisa conferir
- Validar `ruff` + `pytest` locais no primeiro commit do repositório.
- Conferir se os 5 estados de `Status` atendem ao que será exibido na interface Streamlit.

## Incertezas abertas
- Edição vigente da `ABNT NBR 5410` e confirmação do item `6.5.1.3.3` (10% na partida).
- Dados finais do caso base WEG W22 7,5 kW (carga e circuito); MD-1 fica como regressão.
- Uso principal do software (estudo, pré-dimensionamento ou portfólio).
