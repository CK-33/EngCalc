# ADR 012 — Módulo 2.1: Condutor MT (ABNT NBR 14039:2003, M11)

- **Data:** 2026-12-29
- **Status:** Aceito (pronto para deploy local)

## Contexto
Com a BT estabilizada e generalizada (`M09` e `M10`), a v2 inicia o domínio de
**Média Tensão (1,0 kV a 36,2 kV)** sem acoplamento ao motor base BT de 7,5 kW.

## Decisão
1. Adicionar `data/cabo_mt_nbr14039_tab28_cu.csv` com a **Tabela 28 completa**
   da `ABNT NBR 14039:2003` (p. 36): cobre, XLPE/EPR 90 °C, classe
   `<= 8,7/15 kV`, 17 seções (`10` a `1000 mm²`) e todos os 9 métodos (`A`–`I`).
2. Implementar `engcalc/mt_conductor.py` com:
   - entrada genérica por corrente (`Ib`) ou potência trifásica (`kVA`),
   - correção de temperatura (`Tabela 32`, p. 40, ar e solo),
   - correção de resistividade térmica do solo (`Tabela 33`, p. 40, `F`–`I`),
   - fator de agrupamento (ref. `Tabelas 35–38`),
   - seção mínima de PE (`Tabela 44`, p. 56),
   - trava normativa de proibição de PVC/PE acima de `3,6/6 kV` (`6.2.3.5`),
   - marcação explícita de campo elétrico radial (`6.2.3.3`) e curto-circuito
     sem tabela `k` (`6.2.6`, exige fabricante) como `nao_verificado`,
   - aviso de escopo quando `V_L > 15 kV` (`23,1` e `34,5 kV`).
3. Habilitar o botão **Média Tensão (MT)** na tela inicial do Streamlit com a
   página `2.1 Condutor MT` (abas Resultados, Auditoria e Como funciona?).

## Próximos passos v2
- `2.2` Queda de tensão MT (`<= 5%` em regime permanente, `6.2.7.1`).
- `2.3` Proteção e curto-circuito MT (`300 kVA`, `Icc_min` bifásico remoto e
  PE adiabático `Tabelas 41–44`).
