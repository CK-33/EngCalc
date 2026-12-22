# Prompt de Deploy Local — Módulo 01 (1.1 Dimensionamento de Condutor BT)

Execute o deploy local do **Módulo 01 (M01)** a partir de `./engcalc_modulo01.zip` na raiz do repositório (`master`, base `e81101d`). **Não execute `git push`.**

## 1. Integridade e cópia
1. Confirme `git status` e `git log -n 2 --oneline` (base esperada: `e81101d`).
2. Extraia `./engcalc_modulo01.zip` para `$env:TEMP\m01_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M01.json` (`size_bytes` e `sha256`). Pare se houver qualquer divergência.
4. Copie os arquivos novos preservando o estado local pré-existente:
   - `data/cabo_bt_prysmian_b1_pvc.csv`
   - `engcalc/conductor.py`
   - `tests/test_conductor.py`
   - `notebooks/01_conductor.ipynb`
   - `docs/decisoes/002_gemini_condutor_bt.md`
   - `docs/EngCalc_Relatorio_M01.pdf`
   - `docs/PROMPT_DEPLOY_M01.md`
   - `MANIFEST_M01.json`
   - Mescle/atualize `docs/STATUS.md` e `docs/previsoes.md` preservando histórico local se houver.

## 2. Integração mínima
Nenhuma edição em `app/streamlit_app.py`, `ui/`, `engcalc/core.py` ou testes anteriores é necessária neste módulo.

## 3. Verificações obrigatórias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .`
3. `.\.venv\Scripts\pytest.exe -q tests/test_conductor.py` (esperado: 7 passed)
4. `.\.venv\Scripts\pytest.exe -q` (esperado: 16 passed — 2 smoke + 7 core + 7 conductor)

## 4. Commit local e limpeza
1. Remova `$env:TEMP\m01_extract`.
2. Mantenha `engcalc_modulo01.zip` fora do commit.
3. Faça commit local: `git add -A` (conferindo `git status` antes) e `git commit -m "feat(conductor): modulo 1.1 com WEG W22 7,5 kW e regressao MD-1 (M01)"`.
4. **Não execute `git push`.**
5. Retorne resumo com: hash do commit, saída de `ruff`, `pytest` e `git status --short --branch`.
