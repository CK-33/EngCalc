# Prompt de Deploy Local — Módulo 05 (Interface Streamlit + `ui/`)

Execute o deploy local do **Módulo 05 (M05)** a partir de `./engcalc_modulo05.zip` na raiz do repositório (`master`, após concluir o commit local do `M04`). **Não execute `git push`.**

## 1. Integridade e cópia
1. Confirme `git status` e `git log -n 2 --oneline` (confirme que `M04` já foi commitado localmente).
2. Extraia `./engcalc_modulo05.zip` para `$env:TEMP\m05_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M05.json` (`size_bytes` e `sha256`). Pare se houver qualquer divergência.
4. Copie os arquivos (substituindo `app/streamlit_app.py` e adicionando `ui/presenters.py` e `tests/test_ui.py`):
   - `ui/presenters.py`
   - `app/streamlit_app.py`
   - `tests/test_ui.py`
   - `docs/decisoes/006_gemini_interface_streamlit.md`
   - `docs/EngCalc_Relatorio_M05.pdf`
   - `docs/PROMPT_DEPLOY_M05.md`
   - `MANIFEST_M05.json`
   - Mescle/atualize `docs/STATUS.md` preservando histórico local.

## 2. Verificações obrigatórias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .`
3. `.\.venv\Scripts\pytest.exe -q tests/test_ui.py` (esperado: 6 passed)
4. `.\.venv\Scripts\pytest.exe -q tests/test_smoke.py` (esperado: 2 passed)
5. `.\.venv\Scripts\pytest.exe -q` (esperado: 45 passed — 2 smoke + 7 core + 7 conductor + 8 voltage_drop + 8 motor_start + 7 protection + 6 ui)

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m05_extract`.
2. Mantenha os arquivos `engcalc_modulo0X.zip` fora do commit.
3. Faça commit local: `git add -A` (conferindo `git status` antes) e `git commit -m "feat(ui): interface Streamlit conectando modulos BT v1 (M05)"`.
4. **Não execute `git push`.**
5. Retorne resumo com: hash do commit, saída de `ruff`, `pytest` e `git status --short --branch`.
6. Depois, rode `.\run_app.bat` para abrir e testar visualmente a interface no navegador.
