# Prompt de Deploy Local — EngCalc M09

Execute o deploy local do pacote `engcalc_modulo09.zip` no repositório
`C:\Users\GalaxyBook4\Documents\Projetos de Maluco\EngCalc` **sem fazer `git push`**.

## Passos

1. Extrair `engcalc_modulo09.zip` em `$env:TEMP\m09_extract`.
2. Validar `size_bytes` e `sha256` de todos os arquivos listados em `MANIFEST_M09.json`.
3. Copiar apenas os arquivos listados no manifesto para a raiz do repositório EngCalc.
4. Rodar:
   - `.\.venv\Scripts\ruff.exe check .`
   - `.\.venv\Scripts\ruff.exe format --check .` (aplicar `ruff format` apenas nos arquivos modificados se precisar)
   - `.\.venv\Scripts\pytest.exe -q`
5. Remover `$env:TEMP\m09_extract`.
6. Fazer commit local (sem `git push`):
   - `fix(ui): unifica 1.3/1.3d em Partida de Motor e corrige chave i_line_a (M09)`
7. Informar resultado dos testes e avisar para testar visualmente via `.\run_app.bat`.
