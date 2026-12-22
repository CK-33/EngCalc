# Prompt de Deploy Local — Módulo 03 (1.3 Partida Estática BT)

Execute o deploy local do **Módulo 03 (M03)** a partir de `./engcalc_modulo03.zip` na raiz do repositório (`master`, base `8e253c2`). **Não execute `git push`.**

## 1. Integridade e cópia
1. Confirme `git status` e `git log -n 2 --oneline` (base esperada: `8e253c2`).
2. Extraia `./engcalc_modulo03.zip` para `$env:TEMP\m03_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M03.json` (`size_bytes` e `sha256`). Pare se houver qualquer divergência.
4. Copie os arquivos novos preservando o estado local pré-existente:
   - `engcalc/motor_start.py`
   - `tests/test_motor_start.py`
   - `notebooks/03_motor_start.ipynb`
   - `docs/decisoes/004_gemini_partida_estatica_bt.md`
   - `docs/EngCalc_Relatorio_M03.pdf`
   - `docs/PROMPT_DEPLOY_M03.md`
   - `MANIFEST_M03.json`
   - Mescle/atualize `docs/STATUS.md` e `docs/previsoes.md` preservando histórico local.

## 2. Integração mínima
Nenhuma edição em `app/streamlit_app.py`, `ui/`, `engcalc/core.py`, `engcalc/conductor.py`, `engcalc/voltage_drop.py` ou testes anteriores é necessária neste módulo.

## 3. Verificações obrigatórias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .`
3. `.\.venv\Scripts\pytest.exe -q tests/test_motor_start.py` (esperado: 8 passed)
4. `.\.venv\Scripts\pytest.exe -q` (esperado: 32 passed — 2 smoke + 7 core + 7 conductor + 8 voltage_drop + 8 motor_start)

## 4. Commit local e limpeza
1. Remova `$env:TEMP\m03_extract`.
2. Mantenha `engcalc_modulo00.zip`, `engcalc_modulo01.zip`, `engcalc_modulo02.zip` e `engcalc_modulo03.zip` fora do commit.
3. Faça commit local: `git add -A` (conferindo `git status` antes) e `git commit -m "feat(motor_start): modulo 1.3 partida estatica e gargalos (M03)"`.
4. **Não execute `git push`.**
5. Retorne resumo com: hash do commit, saída de `ruff`, `pytest` e `git status --short --branch`.
