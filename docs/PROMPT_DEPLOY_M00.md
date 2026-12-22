# Prompt de Deploy Local — Módulo 00 (Contrato de Dados e ADR 001)

Execute o deploy local do **Módulo 00 (M00)** a partir de `./engcalc_modulo00.zip` na raiz do repositório (`C:\Users\GalaxyBook4\Documents\Projetos de Maluco\EngCalc`). **Não execute `git push`.**

## 1. Integridade e cópia
1. Confirme `git status` e `git branch`. (Nota: a branch `master` ainda não possui commits; `base_commit` esperado é `none`.)
2. Extraia `./engcalc_modulo00.zip` para `$env:TEMP\m00_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M00.json` (`size_bytes` e `sha256`). Pare se houver qualquer divergência.
4. Copie os arquivos novos preservando toda a infraestrutura local pré-existente:
   - `engcalc/core.py`
   - `tests/test_core.py`
   - `docs/decisoes/001_gemini_escopo_v1_e_contrato.md`
   - `docs/PROMPT_DEPLOY_M00.md`
   - `MANIFEST_M00.json`
   - Mescle/atualize `docs/STATUS.md` preservando qualquer anotação local relevante.

## 2. Integração mínima
Nenhuma edição em `app/streamlit_app.py`, `ui/` ou `tests/test_smoke.py` é necessária neste módulo.

## 3. Verificações obrigatórias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .`
3. `.\.venv\Scripts\pytest.exe -q tests/test_core.py` (esperado: 7 passed)
4. `.\.venv\Scripts\pytest.exe -q` (suíte completa: smoke + core)

## 4. Commit local e limpeza
1. Remova `$env:TEMP\m00_extract`.
2. Mantenha `engcalc_modulo00.zip` fora do commit (e `EngCalc_Relatorio_M00.pdf` também, salvo se o Italo pedir para versionar).
3. Como o repositório ainda não tem commits, adicione a base e o M00 e faça o commit local:
   - `git add -A` (conferindo antes com `git status` que nenhum `.zip`, `.venv` ou temporário entrou)
   - `git commit -m "feat(core): contrato de dados, ADR 001 e estrutura inicial (M00)"`
4. **Não execute `git push`.**
5. Retorne resumo com: hash do commit, saída de `ruff`, `pytest` e `git status --short --branch`.
