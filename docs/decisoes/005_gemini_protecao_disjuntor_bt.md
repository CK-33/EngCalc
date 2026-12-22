# ADR 005 — Módulo 1.4: Proteção e Disjuntor do Motor em BT (M04)

**Status:** Aceito (v1 provisória) · **Data:** 2026-12-22 · **Base:** `6c32b50`

## Contexto
Para fechar o núcleo elétrico de baixa tensão da **v1** (`1.1` → `1.2` → `1.3` → `1.4`), é necessário verificar a coordenação térmica e magnética entre motor (**WEG W22 `11407291`**), cabo alimentador (`6,0 mm²`, `80 m`) e disjuntor-motor.

## Decisão
1. **Cinco verificações obrigatórias:**
   - `sobrecarga`: `Ib <= I_adj <= Iz_corr` e `I2 <= 1,45 · Iz_corr`.
   - `imunidade_partida`: `I_mag >= k_pico · Ip`.
   - `sensibilidade_magnetica_fim`: `Icc_fim >= I_mag`.
   - `curto_circuito`: `Icc_bus² · t_cc <= k² · S²` (modelo adiabático).
   - `capacidade_interrupcao`: `Icc_bus <= Icu`.
2. **Premissas explícitas (`Origin.ASSUMED`) — registro para refinamento futuro:**
   - Fatores genéricos de disjuntor-motor: `I_adj = 15,2 A`, `k_i2 = 1,20`, `k_mag = 13,0`, `Icu = 10 kA`, `k_pico = 1,20`, `t_cc = 20 ms`.
   - Constante térmica `k = 115 A·s^{1/2}/mm²` (cobre PVC 70 °C) e cláusulas `5.3.4`/`5.3.5` marcadas como *"a confirmar na ABNT NBR 5410 vigente"*.
   - Correntes de curto-circuito derivadas diretamente das impedâncias de M03 (`Icc_bus = 2400,2 A`, `Icc_fim = 660,3 A`).
3. **Melhoria planejada:** substituir esses fatores provisórios por dados reais de catálogo (ex.: família WEG MPW ou caixa moldada), curva real `I²t` limitadora e medição/dado oficial de concessionária (`Scc`).

## Resultado no caso base (WEG W22 7,5 kW, 6,0 mm², 80 m)
- **Sobrecarga:** `15,20 <= 15,20 <= 20,36 A`; `I2 = 18,24 A <= 29,52 A` (**PASS**).
- **Partida e sensibilidade:** `I_mag = 197,6 A` (acima da guarda `170,4 A` e abaixo de `Icc_fim = 660,3 A`) (**PASS**).
- **Curto adiabático:** `I²t = 115,3 kA²·s <= k²S² = 476,1 kA²·s` (`t_max = 82,6 ms`, `S_min = 2,95 mm²`) (**PASS**).
- **Interrupção:** `2,40 kA <= 10,00 kA` (**PASS**).
- **Status consolidado:** **`atende_sob_premissas`**.

## Consequências
- O núcleo de cálculo BT da v1 (`1.1`, `1.2`, `1.3` estático, `1.4`) está completo.
- O fechamento definitivo da v1 depende da integração dinâmica de partida do **MotorLab**, confirmação das cláusulas da `ABNT NBR 5410` e refinamento das premissas `assumida` de M02/M03/M04.
