# Prompt de deploy local — M10 (BT genérico + Tabela 36 + proteção realista)

Extraia `engcalc_modulo10.zip` na raiz do repositório EngCalc, valide cada arquivo declarado em `MANIFEST_M10.json` (`size_bytes` e `sha256`), copie somente os arquivos declarados e execute as verificações locais:

1. Confirme `git status --short --branch` (não sobrescreva alterações não relacionadas).
2. Valide `MANIFEST_M10.json` (contagem, tamanhos e SHA-256) antes de copiar.
3. Copie os arquivos declarados para o repositório.
4. Execute:
   - `ruff check .`
   - `ruff format --check .`
   - `pytest`
5. Teste rapidamente na UI:
   - `1.1 Condutor BT`: altere `Ib` para `30,20 A` (`FT = 0,87`, `FA = 0,65`) -> deve selecionar `16,0 mm²` sem traceback, e o SVG deve exibir `Proteção / ver seção 1.4` (sem `DJ 30,2 A` nem `7,5 kW`).
   - `1.4 Proteção e Disjuntor`: alterne entre **Disjuntor fixo (In comercial)** e **Disjuntor-motor (I_adj ajustável)** e volte para `1.1` para confirmar o rótulo atualizado no SVG.
6. Faça commit local (mensagem sugerida: `feat(m10): BT generico, Tab. 36 completa e protecao realista`).
7. **Não execute `git push`** sem confirmação explícita.
