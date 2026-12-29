# ADR 011 — Generalização BT, Tabela 36 completa e proteção realista (M10)

- **Data:** 2026-12-29
- **Status:** Aceito (pronto para deploy local)

## Contexto
1. `data/cabo_bt_prysmian_b1_pvc.csv` continha apenas 4 seções (`2,5` a `10,0 mm²`, até `50,0 A`). Ao testar `Ib = 30,2 A` com `FT = 0,87` e `FA = 0,65` (`Ib' = 53,4 A`), `select_conductor_section` lançava `ValueError` não tratado e a interface exibia traceback cru.
2. Os diagramas unifilares em `1.1` e `1.2` exibiam `DJ = Ib` (ex.: `DJ 15,2 A`) e valores fixos (`380 V`, `80 m`, `7,5 kW`, `6,0 mm²`), induzindo a falsa leitura de que o disjuntor sempre segue literalmente `Ib` e que o sistema só atende o motor base WEG W22 `11407291`.

## Decisão
1. Expandir `data/cabo_bt_prysmian_b1_pvc.csv` para toda a **ABNT NBR 5410:2004 (Versão Corrigida 17.03.2008), Tabela 36, p. 101** (`1,5` a `1000 mm²`, Cu, PVC 70 °C, método B1, 3 condutores carregados, `theta_0 = 30 °C`), preservando o nome do arquivo para retrocompatibilidade.
2. Capturar `ValueError` em `1.1`, `1.2` e `1.4` na interface Streamlit com mensagens claras de engenharia, exibindo limites reais da tabela e alternativas práticas.
3. Tornar `render_unifilar_motor_svg` genérico (`breaker_adj_a`, `section_mm2`, `length_m`, `power_kw` opcionais): sem proteção configurada em `1.4`, exibir `Proteção / ver seção 1.4` em vez de `DJ = Ib`.
4. Em `1.4`, adicionar seletor entre **Disjuntor fixo (In comercial)** (lista padronizada `6` a `1000 A`) e **Disjuntor-motor (I_adj ajustável)**, salvando o rótulo real em `st.session_state` para uso nos SVGs de `1.1` e `1.2`.
5. Generalizar o aviso de Fator de Serviço (`get_nbr5410_warnings`) para calcular `In × FS` com a corrente atual em vez de citar `WEG W22` fixo.

## Consequências
- Correntes BT reais (ex.: `30,2 A`, `80 A`, `150 A`) calculam sem erro; extrapolações acima de `906 A` exibem diagnóstico claro em vez de traceback.
- A base BT fica desacoplada do preset único de `7,5 kW`, preparando o terreno para a v2 em Média Tensão (`ABNT NBR 14039:2003`).
