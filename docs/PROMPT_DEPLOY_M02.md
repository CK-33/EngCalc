# Prompt de Deploy Local — Módulo 02 (1.2 Queda de Tensão BT)

Execute o deploy local do **Módulo 02 (M02)** a partir de `./engcalc_modulo02.zip` na raiz do repositório (`master`, base `ba37629`). **Não execute `git push`.**

## 1. Integridade e cópia
1. Confirme `git status` e `git log -n 2 --oneline` (base esperada: `ba37629`).
2. Extraia `./engcalc_modulo02.zip` para `$env:TEMP\m02_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M02.json` (`size_bytes` e `sha256`). Pare se houver qualquer divergência.
4. Copie os arquivos novos preservando o estado local pré-existente:
   - `engcalc/voltage_drop.py`
   - `tests/test_voltage_drop.py`
   - `notebooks/02_voltage_drop.ipynb`
   - `docs/decisoes/003_gemini_queda_tensao_bt.md`
   - `docs/EngCalc_Relatorio_M02.pdf`
   - `docs/PROMPT_DEPLOY_M02.md`
   - `MANIFEST_M02.json`
   - Mescle/atualize `docs/STATUS.md` e `docs/previsoes.md` preservando histórico local.

## 2. Integração mínima
Nenhuma edição em `app/streamlit_app.py`, `ui/`, `engcalc/core.py`, `engcalc/conductor.py` ou testes anteriores é necessária neste módulo.

## 3. Verificações obrigatórias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .`
3. `.\.venv\Scripts\pytest.exe -q tests/test_voltage_drop.py` (esperado: 8 passed)
4. `.\.venv\Scripts\pytest.exe -q` (esperado: 24 passed — 2 smoke + 7 core + 7 conductor + 8 voltage_drop)

## 4. Commit local e limpeza
1. Remova `$env:TEMP\m02_extract`.
2. Mantenha `engcalc_modulo00.zip`, `engcalc_modulo01.zip` e `engcalc_modulo02.zip` fora do commit.
3. Faça commit local: `git add -A` (conferindo `git status` antes) e `git commit -m "feat(voltage_drop): modulo 1.2 regime e comprimento critico (M02)"`.
4. **Não execute `git push`.**
5. Retorne resumo com: hash do commit, saída de `ruff`, `pytest` e `git status --short --branch`.
