# Prompt de Deploy Local — Módulo 04 (1.4 Proteção e Disjuntor BT)

Execute o deploy local do **Módulo 04 (M04)** a partir de `./engcalc_modulo04.zip` na raiz do repositório (`master`, base `6c32b50`). **Não execute `git push`.**

## 1. Integridade e cópia
1. Confirme `git status` e `git log -n 2 --oneline` (base esperada: `6c32b50`).
2. Extraia `./engcalc_modulo04.zip` para `$env:TEMP\m04_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M04.json` (`size_bytes` e `sha256`). Pare se houver qualquer divergência.
4. Copie os arquivos novos preservando o estado local pré-existente:
   - `engcalc/protection.py`
   - `tests/test_protection.py`
   - `notebooks/04_protection.ipynb`
   - `docs/decisoes/005_gemini_protecao_disjuntor_bt.md`
   - `docs/EngCalc_Relatorio_M04.pdf`
   - `docs/PROMPT_DEPLOY_M04.md`
   - `MANIFEST_M04.json`
   - Mescle/atualize `docs/STATUS.md` e `docs/previsoes.md` preservando histórico local.

## 2. Integração mínima
Nenhuma edição em `app/streamlit_app.py`, `ui/`, `engcalc/core.py`, `engcalc/conductor.py`, `engcalc/voltage_drop.py`, `engcalc/motor_start.py` ou testes anteriores é necessária neste módulo.

## 3. Verificações obrigatórias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .`
3. `.\.venv\Scripts\pytest.exe -q tests/test_protection.py` (esperado: 7 passed)
4. `.\.venv\Scripts\pytest.exe -q` (esperado: 39 passed — 2 smoke + 7 core + 7 conductor + 8 voltage_drop + 8 motor_start + 7 protection)

## 4. Commit local e limpeza
1. Remova `$env:TEMP\m04_extract`.
2. Mantenha os arquivos `engcalc_modulo0X.zip` fora do commit.
3. Faça commit local: `git add -A` (conferindo `git status` antes) e `git commit -m "feat(protection): modulo 1.4 coordenacao e curto adiabatico (M04)"`.
4. **Não execute `git push`.**
5. Retorne resumo com: hash do commit, saída de `ruff`, `pytest` e `git status --short --branch`.
