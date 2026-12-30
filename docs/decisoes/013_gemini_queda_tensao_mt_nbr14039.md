# ADR 013 — Módulo 2.2: Queda de tensão MT (ABNT NBR 14039:2003, M12)

- **Data:** 2026-12-29
- **Status:** Aceito (pronto para deploy local)

## Decisão
1. Criar `engcalc/mt_voltage_drop.py` puro (sem Streamlit) baseado em
   `ABNT NBR 14039:2003`, `6.2.7.1–6.2.7.2` (p. 41):
   - Regime permanente: limite padrão `<= 5,0%` (`Origin.STANDARD`).
   - Partida MT: **sem teto fixo de `10%`** — avalia apenas se informados
     `Ip`, `cos φ_part` e `limite_equipamento`; caso contrário, marca
     explicitamente como `nao_verificado`.
   - Comprimento máximo reversível `L_max(Ib)` e crítico `L*(Iz_corr)`.
2. Integrar **`2.2 Queda de tensão MT`** ao menu lateral MT no Streamlit com as
   3 abas (**Resultados**, **Auditoria e relatório**, **Como funciona?**) e
   tratamento amigável de `ValueError`.
3. Adicionar `tests/test_mt_voltage_drop.py` (`8/8` testes determinísticos:
   gabarito analítico, reversibilidade, caso puramente resistivo, fronteira de
   `5%`, partida por equipamento, equivalência numérica exata com `1.2`,
   razão `L*/L_max` e rejeição de entradas inválidas).
