# PROMPT DE DEPLOY — EngCalc M13 (Módulo 2.3: Proteção e Curto-Circuito MT)

Aplique o pacote `engcalc_modulo13.zip` no repositório local
`C:\Users\GalaxyBook4\Documents\Projetos de Maluco\EngCalc`.

## Restrições obrigatórias
1. **NÃO executar `git push`** sem confirmação explícita.
2. **Validar `MANIFEST_M13.json`** (contagem, tamanho em bytes e SHA-256) antes
   de sobrescrever arquivos.
3. **Preservar o rótulo corrigido do botão MT** na tela inicial (`Abrir Média
   Tensão` e `Abrir Baixa Tensão`) e **manter as raw strings `r"""..."""`**
   nos blocos LaTeX das páginas MT (já corrigidos neste pacote).
4. **Não reverter alterações locais não relacionadas.**

## Arquivos incluídos no pacote (8 arquivos + manifesto)
- `engcalc/mt_protection.py`
- `tests/test_mt_protection.py`
- `ui/presenters.py`
- `app/streamlit_app.py`
- `docs/decisoes/014_gemini_protecao_mt_nbr14039.md`
- `docs/PROMPT_DEPLOY_M13.md`
- `docs/STATUS.md`

## Verificação de alta fidelidade (OBRIGATÓRIO retornar a saída completa)
Execute no `.venv` local:
```powershell
ruff check engcalc/mt_protection.py tests/test_mt_protection.py ui/presenters.py app/streamlit_app.py
ruff format --check engcalc/mt_protection.py tests/test_mt_protection.py ui/presenters.py app/streamlit_app.py
pytest -v -W default --durations=10
```

### Checklist de verificação de UI real (Streamlit)
1. Abrir a tela inicial e confirmar os dois botões: **`Abrir Baixa Tensão`** e
   **`Abrir Média Tensão`**.
2. Entrar em **`Média Tensão` -> `2.3 Proteção MT`**.
3. Testar **caso padrão** (`500 kVA`, `disjuntor 50/51`, `Icu = 12,5 kA`,
   `Icc_max = 8,0 kA`, `Icc_rem = 6,0 kA`, `I_pickup = 500 A`, `t_cc = 0,20 s`,
   `k` fase desmarcado):
   - Confirmar `Icc_min,2F = 5,20 kA` (`5196,2 A`), `k (PE) = 176`,
     `PE mín. ≈ 20,32 mm²` e banner **`Não verificado`** pela ausência de `k`
     do fabricante (6.2.6).
4. Ativar **`Informar fator k da fase (fabricante)`** (`k = 143`, `S = 35 mm²`):
   - Confirmar exibição de `I²t = 1,28e7 A²·s` vs `k²S² = 2,50e7 A²·s` e status
     **`Atende`**.
5. Trocar para **`Chave + fusível`** com `500 kVA`:
   - Confirmar status **`Não atende`** (regra `5.3.1`, `> 300 kVA`).
6. Abrir a aba **`Como funciona?`** em `2.1`, `2.2` e `2.3` e confirmar que as
   fórmulas LaTeX renderizam sem avisos de escape no terminal.

## Retorno esperado para o usuário
Cole na resposta:
- Resultado do `MANIFEST_M13.json` (OK/falha).
- Saída completa de `ruff check` e `ruff format --check`.
- Saída completa de `pytest -v -W default --durations=10` (incluindo contagem
  final, warnings e os 10 testes `test_mt_protection.py`).
- Confirmação objetiva dos 6 passos de UI acima.
- Hash do commit local (`feat(m13): modulo 2.3 protecao e curto-circuito MT NBR 14039:2003`).
