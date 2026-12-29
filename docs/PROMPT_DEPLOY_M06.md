# Prompt de Deploy Local — Módulo 06 (Handoff MotorLab v1)

Execute **sem `git push`**:

1. Extraia `engcalc_modulo06.zip` em `$env:TEMP\m06_extract`.
2. Valide `size_bytes` e `sha256` de todos os arquivos listados em `MANIFEST_M06.json`.
3. Copie os arquivos para a raiz do repositório EngCalc (preservando os zips fora do git):
   - `engcalc/motorlab_handoff.py`
   - `tests/test_motorlab_handoff.py`
   - `ui/presenters.py`
   - `app/streamlit_app.py`
   - `tests/test_ui.py`
   - `notebooks/06_motorlab_handoff.ipynb`
   - `docs/decisoes/007_gemini_handoff_motorlab_v1.md`
   - `docs/STATUS.md`
   - `docs/EngCalc_Relatorio_M06.pdf`
   - `docs/PROMPT_DEPLOY_M06.md`
   - `MANIFEST_M06.json`
4. Rode as verificações:
   ```powershell
   .\.venv\Scripts\ruff.exe check .
   .\.venv\Scripts\ruff.exe format --check .
   .\.venv\Scripts\pytest.exe -q tests/test_motorlab_handoff.py tests/test_ui.py
   .\.venv\Scripts\pytest.exe -q
   ```
   Expectativa: `All checks passed!`, `52 passed` (incluindo os 2 smoke tests) após M04/M05.
5. Remova `$env:TEMP\m06_extract` e faça commit local:
   ```powershell
   git add engcalc/motorlab_handoff.py tests/test_motorlab_handoff.py ui/presenters.py app/streamlit_app.py tests/test_ui.py notebooks/06_motorlab_handoff.ipynb docs/decisoes/007_gemini_handoff_motorlab_v1.md docs/STATUS.md docs/EngCalc_Relatorio_M06.pdf docs/PROMPT_DEPLOY_M06.md MANIFEST_M06.json
   git commit -m "feat(integration): adaptador handoff dinamico MotorLab v1 (M06)"
   ```
6. Teste visualmente a aba **1.3d Handoff MotorLab** via `.\run_app.bat`.
