# Prompt de Deploy Local — Módulo 07 (UX, Auditoria e "Como funciona?" por Seção)

Execute **sem `git push`**:

1. Extraia `engcalc_modulo07.zip` em `$env:TEMP\m07_extract`.
2. Valide `size_bytes` e `sha256` de todos os arquivos em `MANIFEST_M07.json`.
3. Copie para a raiz do EngCalc (mantendo os `.zip` fora do git):
   - `.streamlit/config.toml`
   - `ui/guides.py`
   - `ui/presenters.py`
   - `app/streamlit_app.py`
   - `tests/test_ui.py`
   - `tests/test_smoke.py`
   - `docs/decisoes/008_gemini_ux_auditoria_streamlit.md`
   - `docs/STATUS.md`
   - `docs/PROMPT_DEPLOY_M07.md`
   - `MANIFEST_M07.json`
4. Rode as verificações:
   ```powershell
   .\.venv\Scripts\ruff.exe check .
   .\.venv\Scripts\ruff.exe format --check .
   .\.venv\Scripts\pytest.exe -q
   ```
   Expectativa: `All checks passed!`, **`53 passed`** (incluindo `test_app_abre` sem timeout).
   *(Observação: se `engcalc\motorlab_handoff.py` ainda apontar formatação do M06, rode `.\.venv\Scripts\ruff.exe format engcalc\motorlab_handoff.py`.)*
5. Remova `$env:TEMP\m07_extract` e faça commit local:
   ```powershell
   git add .streamlit/config.toml ui/guides.py ui/presenters.py app/streamlit_app.py tests/test_ui.py tests/test_smoke.py docs/decisoes/008_gemini_ux_auditoria_streamlit.md docs/STATUS.md docs/PROMPT_DEPLOY_M07.md MANIFEST_M07.json
   git commit -m "feat(ui): auditoria visivel, tema escuro, Como funciona por secao e fix 1.1 (M07)"
   ```
6. Teste visualmente via `.\run_app.bat` (confira especialmente a seção `1.1`, as abas **Auditoria e relatório** e **Como funciona?**, e o botão de exportar `.md`).
