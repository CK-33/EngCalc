# Prompt de Deploy Local — EngCalc M08 (Fechamento v1 BT)

Execute o deploy local do pacote `engcalc_modulo08.zip` no repositório
`C:\Users\GalaxyBook4\Documents\Projetos de Maluco\EngCalc` **sem fazer `git push`**.

## Passos

1. Extrair `engcalc_modulo08.zip` em `$env:TEMP\m08_extract`.
2. Validar `size_bytes` e `sha256` de todos os arquivos listados em `MANIFEST_M08.json`.
3. Copiar os arquivos (preservando a estrutura `ui/`, `app/`, `tests/`, `docs/`) para a raiz do repositório EngCalc.
4. Rodar verificações:
   - `.\.venv\Scripts\ruff.exe check .`
   - `.\.venv\Scripts\ruff.exe format --check .` (se houver divergência, aplicar `ruff format` e rechecar)
   - `.\.venv\Scripts\pytest.exe -q`
5. Remover `$env:TEMP\m08_extract`.
6. Fazer commit local (sem `git push`):
   - `feat(v1): seletor BT/MT, NBR 5410 confirmada, diagramas SVG e curva Ixt (M08)`
7. Informar o resultado dos testes e lembrar o usuário de testar visualmente via `.\run_app.bat`.
