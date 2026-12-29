# Prompt de deploy local — M11 (v2 Módulo 2.1: Condutor MT, NBR 14039:2003)

Extraia `engcalc_modulo11.zip` na raiz do repositório EngCalc, valide cada arquivo declarado em `MANIFEST_M11.json` (`size_bytes` e `sha256`), copie somente os arquivos declarados e execute as verificações locais:

1. Confirme `git status --short --branch` (garanta que `M09` e `M10` já foram aplicados).
2. Valide `MANIFEST_M11.json` (contagem, tamanhos e SHA-256) antes de copiar.
3. Copie os arquivos declarados para o repositório.
4. Execute:
   - `ruff check .`
   - `ruff format --check .`
   - `pytest`
5. Teste na UI:
   - Clique em **Média Tensão (MT)** na tela inicial -> deve abrir **`2.1 Condutor MT`**.
   - Teste `1000 kVA` em `13,8 kV`, método `E`, `40 °C`, `XLPE 90 °C` -> seção `10 mm²`, `Iz_tab = 67 A`, PE `10,0 mm²`, status `nao_verificado` (por `6.2.6` e `6.2.3.3`).
   - Troque isolação para `PVC 70 °C` em `13,8 kV` -> deve **reprovar** com aviso `6.2.3.5`.
6. Faça commit local (`feat(m11): modulo 2.1 condutor MT NBR 14039:2003`).
7. **Não execute `git push`** sem confirmação explícita.
