# ADR 014 — Módulo 2.3: Proteção e Curto-Circuito MT (ABNT NBR 14039:2003)

- **Data:** 2026-12-29
- **Status:** Implementado e empacotado (M13)
- **Responsável:** Gemini (em conjunto com Italo Gustavo Souza)
- **Referência normativa:** `ABNT NBR 14039:2003` (DEZ 2003) — `5.3.1`,
  `5.3.4.1`, `6.2.6`, `6.3.3.5.1`, `6.4.3.1.1`, Tabelas 41 e 42.

## Contexto e objetivo
Concluir a tríade inicial de Média Tensão (`2.1`, `2.2` e `2.3`) no EngCalc,
mantendo aderência estrita às cláusulas verificadas do PDF oficial da NBR 14039
sem inventar constantes ou fatores térmicos ausentes da norma.

## Decisões tomadas
1. **Regra dos 300 kVA (`5.3.1`, p. 21):** subestações `<= 300 kVA` admitem
   disjuntor com relé `50/51` ou chave + fusível (+ disjuntor geral BT). Acima
   de `300 kVA`, exige-se exclusivamente disjuntor com relé `50/51`.
2. **Capacidade e sensibilidade (`6.3.3.5.1`, p. 51):** exige
   `Icu >= Icc_max` e atuação assegurada para `Icc_min` (falta bifásica remota;
   quando não fornecida, estimada por `(√3/2) · Icc_3F_remoto` e marcada com
   `Origin.ASSUMED`).
3. **Condutor de fase MT (`6.2.6`, p. 41):** como a NBR 14039 não traz tabela
   de `k` para condutores de fase MT, quando o usuário não informa `k` do
   fabricante o critério permanece explicitamente em `Status.NOT_VERIFIED`.
   Quando informado, verifica `I²t <= k²S²`.
4. **Condutor de proteção PE adiabático (`6.4.3.1.1`, Tabelas 41–42, p. 55–56):**
   implementados os 8 valores exatos de `k` (Cu/Al × PVC/EPR-XLPE × separado/veia
   multipolar). Para `t_cc > 5,0 s`, o método adiabático simplificado é
   marcado como `Status.NOT_VERIFIED`.
5. **Correções de interface preservadas do deploy M12:**
   - Rótulo do botão de regime na tela inicial corrigido para usar `opt.label`
     (`Abrir Baixa Tensão` / `Abrir Média Tensão`), eliminando o bug que
     exibia ambos como `"Abrir Baixa Tensão"`.
   - Docstrings/markdown com LaTeX em `_page_mt_conductor`,
     `_page_mt_voltage_drop` e `_page_mt_protection` convertidas para raw
     strings `r"""..."""`, eliminando `SyntaxWarning` de escapes.

## Validação
- 10 testes determinísticos novos em `tests/test_mt_protection.py`.
- 41/41 testes passando na suíte combinada (`2.3` + `2.2` + `2.1` + `UI`).
- Zero `SyntaxWarning`, zero violações `E501 <= 88` nos módulos MT e zero
  `use_container_width`.
