# Previsões — EngCalc

Responda todas com suas palavras no fim de cada módulo (sem consultar o código antes). O gabarito não fica salvo neste arquivo.

## Módulo 1.1 — Dimensionamento de condutor (M01)

1. Com o motor WEG W22 7,5 kW (`15,2 A`), `40 °C` (`FT = 0,87`) e 4 circuitos (`FA = 0,65`), a seção de `4,0 mm²` passa com apenas `4,2%` de folga na ampacidade. Se o número de circuitos agrupados subir de `4` para `5` (`FA = 0,60`), o `4,0 mm²` ainda atende? Explique sem usar calculadora.
2. Por que `I'_b = Ib / (FT * FA)` é chamada de *artifício matemático de decisão* e não de corrente física real do circuito?
3. Se você dobrar a seção de um condutor de cobre (mantendo o mesmo método de instalação e temperatura), a capacidade de condução dobra? Por quê?
4. Como um circuito pode passar em `1.1` (`secao_minima` e `ampacidade`) e mesmo assim ser reprovado quando rodarmos `1.2` (queda de tensão)?

## Módulo 1.2 — Queda de tensão em regime permanente (M02)

1. Por que, para seções grandes (como `120 mm²` vs. `240 mm²`), dobrar a área do condutor **não** corta a queda de tensão pela metade?
2. Qual é a diferença prática entre `L_max(Ib)` e `L*(Iz_corr)`? Em que situação os dois números coincidem?
3. Se o fator de potência do motor cair em carga parcial (mantendo a mesma corrente), o termo `R cos φ + X sen φ` aumenta ou diminui em um cabo fino onde `R >> X`? E em um cabo grosso onde `X > R`?

## Módulo 1.3 — Partida estática de motor (M03)

1. Por que a queda de tensão **fasorial exata** (`12,15%`) é um pouco menor que a **soma linear** (`12,47%`) na partida direta do WEG W22?
2. O cabo de `6,0 mm²` a `80 m` passou com folga em regime permanente (`1,73%` vs. `4%`), mas virou o maior gargalo na partida (`52,7%` da queda). Por que isso acontece fisicamente, mesmo com `cos φ_p = 0,30`?
3. No cenário de Soft-Starter limitada a `3,0×In`, a queda de tensão cai para `3,99%`, mas o tempo estimado de aceleração sobe para `10,99 s` (acima dos `8 s` de rotor bloqueado quente). Qual trade-off físico explica essa disparidade em relação à partida Estrela-Triângulo (`0,87 s`)?

## Módulo 1.4 — Proteção e disjuntor do motor em BT (M04)

1. Na condição de sobrecarga, por que verificamos **também** `I2 <= 1,45 · Iz_corr` e não apenas `Ib <= I_adj <= Iz_corr`?
2. Por que usamos **`Icc_bus`** (início do cabo) para testar capacidade de interrupção (`Icu`) e suportabilidade térmica (`I²t`), mas **`Icc_fim`** (terminais do motor) para testar sensibilidade magnética (`I_mag`)?
3. Se o disjuntor demorasse `150 ms` em vez de `20 ms` para interromper o curto no barramento (`2,40 kA`), o cabo de `6,0 mm²` sobreviveria pelo modelo adiabático?
