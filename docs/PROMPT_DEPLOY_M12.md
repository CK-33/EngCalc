# Prompt de deploy local — M12 (Módulo 2.2: Queda de tensão MT)

1. Confirme `git status --short --branch` (`M09`–`M11` aplicados).
2. Valide `MANIFEST_M12.json` (`size_bytes` e `sha256`) antes de copiar.
3. Copie apenas os arquivos declarados para o repositório.
4. Execute `ruff check .`, `ruff format --check .` e `pytest`.
5. Teste na UI: **Média Tensão** → **2.2 Queda de tensão MT** (verifique
   regime permanente `<= 5%` e checkbox *Verificar partida MT*).
6. Commit local: `feat(m12): modulo 2.2 queda de tensao MT NBR 14039:2003`.
7. **Não execute `git push`** sem confirmação explícita.
