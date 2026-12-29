# ADR 009 — Fechamento da v1: NBR 5410 confirmada, seletor BT/MT, diagramas SVG e curva I×t

- **Data:** 2026-12-29
- **Status:** Aceito
- **Módulo:** M08 (camada de interface, auditoria e documentação v1)

## Contexto

Com o M07 implantado localmente (`8eb0b9a`, `53 passed`) e a auditoria integral
do PDF oficial da **ABNT NBR 5410:2004** (Versão Corrigida `17.03.2008`, 209
páginas normativas) concluída, restavam os itens finais acordados para fechar a
v1 de baixa tensão (único motor) antes de iniciar média tensão (`ABNT NBR 14039`).

## Decisão

1. **Consolidação normativa (zero `"a confirmar"`):**
   - Substituir todas as marcações provisórias em `ui/guides.py` e
     `ui/presenters.py` pelas cláusulas, tabelas e páginas normativas exatas.
   - Destacar explicitamente as 3 ressalvas críticas encontradas nas notas da
     norma:
     - `6.5.1.3.1` Nota 1 (p. 155): se o Fator de Serviço (`FS`) for explorado
       continuamente, `Ib >= In × FS` (toggle opcional na seção `1.1`, mantendo
       `4,0 mm²` no caso padrão sem `FS` e `6,0 mm²` com `FS = 1,25`).
     - `6.5.1.2.1` Nota (p. 154): partida direta `> 3,7 kW (5 CV)` na rede
       pública BT exige consulta à distribuidora local.
     - `Tabela 30` Nota 1 (p. 68): `k = 115` ainda não está normalizado para
       seções `< 10 mm²` nem para curtos `> 5 s` (`k` marcado como `ASSUMED`
       quando `S < 10 mm²`).
2. **Seletor inicial de regime de tensão (BT / MT):**
   - Tela inicial permite escolher **Baixa Tensão (ABNT NBR 5410)** (ativa) ou
     **Média Tensão (ABNT NBR 14039)** (roadmap v2), com botão na barra lateral
     para alternar a qualquer momento.
3. **3 diagramas SVG paramétricos (`ui/diagrams.py`):**
   - Unifilar esquemático do circuito BT (`1.1` e `1.2`).
   - Circuito equivalente de Thevenin com destaque no gargalo (`1.3`).
   - Comparativo horizontal dos métodos de partida (`1.3`).
4. **Curva `I×t` esquemática didática (`1.4`):**
   - Plotagem log-log gerada em `compute_schematic_it_curve` com aviso explícito
     de que não substitui a curva oficial do fabricante do disjuntor.
5. **Limpeza Streamlit:**
   - Substituição integral de `use_container_width=True` por `width="stretch"`.
   - `tests/test_smoke.py` já traz `Path(__file__).parents[1]` e `timeout=15`.

## Consequências

- Fecha o escopo da **v1 (BT, único motor)** com auditoria normativa rastreável
  e pronta para servir de base ao início da **v2 (MT — `ABNT NBR 14039`)**.
- O estudo de **múltiplos motores / CCM / QGBT** permanece planejado para etapa
  pós-MT.
