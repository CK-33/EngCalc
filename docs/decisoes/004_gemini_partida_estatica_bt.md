# ADR 004 — Módulo 1.3: Partida Estática de Motor em BT (M03)

**Status:** Aceito (v1 provisória) · **Data:** 2026-12-22 · **Base:** `8e253c2`

## Contexto
Após dimensionar a ampacidade (`M01`) e verificar a queda em regime permanente (`M02`), é preciso avaliar o impacto da corrente de partida (`Ip`) na tensão dos terminais do motor e diagnosticar qual elemento domina a queda (rede, transformador ou cabo alimentador).

O modelo dinâmico completo (`J dω/dt = C_m(ω) - C_c(ω)`) permanece no **MotorLab** e atua como critério de fechamento da v1 do EngCalc. Este módulo implementa o **modo estático** inicial.

## Decisão
1. **Dois cálculos complementares:**
   - **Projeção em fase (linear):** decompõe aditivamente a queda entre rede, transformador e cabo para diagnosticar o gargalo (`Diagnostic.items`).
   - **Divisor fasorial exato (`|Z_m| / |Z_s + Z_m|`):** determina a tensão real nos terminais (`V_t`), a queda exata (`ΔV_exata%`) e a corrente efetiva reduzida (`Ip_efetiva`).
2. **Premissas explícitas (`Origin.ASSUMED`):** na ausência de dados reais de concessionária/transformador/carga, o caso base **WEG W22 `11407291`** adota `Scc = 10 MVA` (`R/X = 0,15`), transformador `75 kVA` / `Z = 4%` (`R/X = 0,25`), `cos φ_p = 0,30`, `L = 80 m` (cabo `6,0 mm²`, Tab. 28 Prysmian), `C_carga = 0,20 · Cn`, `J_carga = J_motor`, `FS_torque = 1,15` e limite de partida `10%` (`ABNT NBR 5410 item 6.5.1.3.3 — a confirmar na norma`).
3. **Cenários "e se":** função `compare_starting_methods` compara Direta (DOL), Estrela-Triângulo (`k_i = k_t = 1/3`) e Soft-Starter (`3,0×In`, `k_t = k_i²`).
4. **Tempo de aceleração preliminar:** calculado com conjugado líquido constante apenas como triagem estática frente ao tempo de rotor bloqueado quente (`8 s` no WEG `11407291`).

## Resultado no caso base (WEG W22 7,5 kW, 6,0 mm², 80 m)
- **Direta (DOL):** `ΔV_lin = 12,47%` (rede `0,92%` / `7,4%`, trafo `4,98%` / `39,9%`, cabo `6,57%` / `52,7%`), `ΔV_exata = 12,15%` → **`nao_atende`**, gargalo = **`cabo`**.
- **Estrela-Triângulo (Y-Δ):** `ΔV_exata = 4,14%`, `C_disp = 32,18 N·m` (`3,98×`), `t_est = 0,87 s`.
- **Soft-Starter (`3,0×In`):** `ΔV_exata = 3,99%`, `C_disp = 9,99 N·m` (`1,24×`), `t_est = 10,99 s` (> `8 s` quente — exige ajuste ou validação dinâmica no MotorLab).

## Consequências
- Qualquer decisão final sobre Soft-Starter ou `ΔV_part_lim` depende de confirmação da norma vigente e da integração dinâmica com o MotorLab.
- Demais critérios (`curto_circuito`, `sobrecarga`) permanecem `nao_verificado` até o `M04` (`1.4`).
