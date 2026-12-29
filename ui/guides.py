"""Conteúdo auditável de 'Como funciona?' por seção do EngCalc (M08).

Cada módulo (`1.1`, `1.2`, `1.3`, `1.3d`, `1.4`) traz sua explicação concisa,
equações em LaTeX, referências confirmadas da ABNT NBR 5410:2004 (Versão
Corrigida 17.03.2008), limitações e orientações de auditoria.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SectionGuide:
    """Guia técnico exibido dentro da aba 'Como funciona?' de cada seção."""

    module_id: str
    title: str
    summary: str
    equations: tuple[tuple[str, str, str], ...]  # (rótulo, latex, nota curta)
    what_is_verified: tuple[str, ...]
    data_origins: tuple[str, ...]
    limitations: tuple[str, ...]
    audit_hint: str


SECTION_GUIDES: dict[str, SectionGuide] = {
    "1.1": SectionGuide(
        module_id="1.1",
        title="Como funciona o dimensionamento de condutor (BT)",
        summary=(
            "Seleciona a menor seção comercial de cabo de cobre (PVC 70 °C, "
            "método B1, 3 condutores carregados) cuja capacidade de condução "
            "corrigida por temperatura e agrupamento supera a corrente de "
            "projeto e respeita a seção mínima de força."
        ),
        equations=(
            (
                "Fator de correção combinado",
                r"F_{\text{comb}} = F_T \cdot F_A",
                "FT: Tabela 40 (p. 106). FA: Tabela 42 Ref. 1 (p. 108).",
            ),
            (
                "Corrente equivalente de decisão",
                r"I_b' = \frac{I_b}{F_{\text{comb}}}",
                "Valor comparado com a Tabela 36 (p. 101) — Cu PVC B1.",
            ),
            (
                "Ampacidade corrigida do cabo selecionado",
                r"I_{z,\text{corr}} = I_{z,\text{tab}} \cdot F_{\text{comb}} \ge I_b",
                "Verifica a folga térmica em regime permanente.",
            ),
        ),
        what_is_verified=(
            "Capacidade de condução corrigida maior ou igual à corrente de projeto.",
            "Seção comercial >= 2,5 mm² Cu para força (6.2.6.1.1 / Tabela 47, p. 113).",
            "PE mínimo de referência: S (S <= 16 mm²), 16 (16 < S <= 35), S/2 (S > 35) "
            "(Tabela 58, p. 147–150).",
        ),
        data_origins=(
            "Corrente nominal e FS do motor vêm de catálogo oficial (WEG 11407291).",
            "Ampacidade e fatores FT/FA confirmados na ABNT NBR 5410:2004 "
            "(Tabelas 36, 40 e 42 Ref. 1) e coerentes com o Guia Prysmian Rev. 9.",
            "Seção mínima normativa confirmada em 6.2.6.1.1 / Tabela 47 (p. 113).",
        ),
        limitations=(
            "Cobre apenas critério térmico em regime permanente e seção mínima.",
            "Se o Fator de Serviço (FS) for explorado continuamente, "
            "6.5.1.3.1 Nota 1 (p. 155) exige Ib >= In × FS.",
            "Queda de tensão, partida e curto-circuito são verificadas nas seções "
            "seguintes.",
        ),
        audit_hint=(
            "Use o toggle de Fator de Serviço na barra lateral se o motor operar "
            "acima da potência nominal em regime contínuo."
        ),
    ),
    "1.2": SectionGuide(
        module_id="1.2",
        title="Como funciona a queda de tensão em regime permanente",
        summary=(
            "Calcula a queda de tensão trifásica no alimentador com base na "
            "resistência CA e reatância por km, determina o comprimento máximo "
            "permitido para a corrente de projeto e o comprimento crítico até o "
            "limite térmico do cabo."
        ),
        equations=(
            (
                "Queda unitária trifásica (V/(A·km))",
                r"k_v = \sqrt{3}\,(R_{ca}\cos\varphi + "
                r"X\operatorname{sen}\varphi)",
                "Usa ângulo do fator de potência em regime permanente.",
            ),
            (
                "Queda de tensão percentual",
                r"\Delta V_{\%} = 100 \cdot \frac{k_v \cdot I_b \cdot (L/1000)}{V_L}",
                "L é o comprimento singelo do alimentador em metros.",
            ),
            (
                "Comprimento máximo admissível",
                r"L_{\max}(I_b) = 1000 \cdot "
                r"\frac{(\Delta V_{\lim}/100)\,V_L}{k_v \cdot I_b}",
                "Com I_z,corr no lugar de I_b obtém-se o comprimento crítico L*.",
            ),
        ),
        what_is_verified=(
            "Queda <= 4% no circuito terminal (ABNT NBR 5410:2004, 6.2.7.2, p. 115).",
            "Global <= 7% (trafo próprio/distribuidora) ou 5% (entrega BT) "
            "(6.2.7.1, p. 115; Nota 3: +0,005%/m acima de 100 m, máx. +0,5%).",
            "Comparação entre comprimento de projeto, L_max(Ib) e L*(Iz_corr).",
        ),
        data_origins=(
            "Resistência CA e reatância provêm do catálogo de condutores "
            "(ex.: 6,0 mm² PVC).",
            "Limites percentuais confirmados na ABNT NBR 5410:2004 "
            "(6.2.7.1–6.2.7.3, p. 115).",
        ),
        limitations=(
            "Não modela a queda transitória na partida do motor (ver seção 1.3).",
            "Quedas maiores que 6.2.7.1 são permitidas na partida dentro dos "
            "limites das normas dos equipamentos (6.2.7.3, p. 115).",
        ),
        audit_hint=(
            "Quando L ultrapassa L_max(Ib), a seção escolhida pelo critério "
            "térmico deixa de atender e é necessário aumentar a bitola."
        ),
    ),
    "1.3": SectionGuide(
        module_id="1.3",
        title="Como funciona a partida estática e o diagnóstico de gargalo",
        summary=(
            "Modela o circuito equivalente simplificado da rede, transformador e "
            "cabo alimentador para estimar a queda de tensão na partida direta, "
            "identificar o elemento dominante (gargalo) e comparar alternativas "
            "como estrela–triângulo e soft-starter."
        ),
        equations=(
            (
                "Impedância total de Thevenin",
                r"\mathbf{Z}_{\text{tot}} = \mathbf{Z}_{\text{rede}} + "
                r"\mathbf{Z}_{\text{trafo}} + \mathbf{Z}_{\text{cabo}}",
                "Cada parcela é decomposta em R e X na base da tensão de linha.",
            ),
            (
                "Queda fasorial exata na partida",
                r"\Delta V_{\%} = 100 \cdot \left(1 - V_{t,\text{pu}}\right)",
                "Considera a redução da corrente efetiva pela queda na própria rede.",
            ),
            (
                "Conjugado disponível reduzido pela tensão",
                r"C_{\text{disp}} \approx C_p \cdot V_{t,\text{pu}}^2",
                "Mostra por que quedas severas prejudicam o arranque da carga.",
            ),
        ),
        what_is_verified=(
            "Queda nos terminais do dispositivo de partida <= 10% "
            "(ABNT NBR 5410:2004, 6.5.1.3.3, p. 155–156).",
            "Conjugado disponível na partida superior ao exigido com margem.",
            "Tempo preliminar de aceleração abaixo do limite térmico de rotor "
            "bloqueado a quente.",
        ),
        data_origins=(
            "Dados nominais e de rotor bloqueado do motor vêm de catálogo oficial.",
            "Limite de 10% e cos φ = 0,3 com rotor bloqueado confirmados na "
            "ABNT NBR 5410:2004 (6.5.1.3.3 e Nota 2, p. 155–156).",
            "Potência de curto-circuito da rede, transformador e torque da carga "
            "são premissas explícitas editáveis.",
        ),
        limitations=(
            "Aplica-se a motores gaiola <= 150 kW S1 (6.5.1.1, p. 154). "
            "Partida direta > 3,7 kW (5 CV) na rede pública BT exige consulta "
            "à distribuidora local (6.5.1.2.1 Nota, p. 154).",
            "Estimativa quase estática de um único motor (sem partida simultânea "
            "prevista em 6.5.1.2.2).",
        ),
        audit_hint=(
            "Observe o diagrama equivalente de Thevenin destacado em vermelho "
            "para identificar onde atuar antes de trocar o método de partida."
        ),
    ),
    "1.3d": SectionGuide(
        module_id="1.3d",
        title="Como funciona a importação dinâmica (contrato MotorLab v1)",
        summary=(
            "Recebe arquivos JSON no schema padronizado "
            "motorlab.engcalc_contract.v1, valida tipos, unidades e origens, "
            "converte a proveniência para o padrão de auditoria e cruza os "
            "cenários com a queda no cabo e a capacidade adiabática do condutor."
        ),
        equations=(
            (
                "Conversão energética para unidades SI",
                r"I^2 t\,[\text{kA}^2\cdot\text{s}] = "
                r"\frac{I^2 t\,[\text{A}^2\cdot\text{s}]}{10^6}",
                "A comparação com k²S² do cabo ocorre diretamente em A²·s.",
            ),
            (
                "Referência conservadora de queda de tensão",
                r"\Delta V_{\text{cons}} = \Delta V_{\text{bus,v1}} "
                r"+ \Delta V_{\text{cabo}}",
                "Mantida separada até o contrato informar se a queda é terminal.",
            ),
        ),
        what_is_verified=(
            "Compatibilidade de schema, origens, status e unidades do payload JSON.",
            "Queda dinâmica no barramento contra o limite de partida.",
            "Energia de partida na linha frente ao limite adiabático k²S² do cabo.",
            "Bloqueio automático da verificação térmica no enrolamento do motor "
            "em Y–Δ e autotransformador enquanto I²t for referido à linha.",
        ),
        data_origins=(
            "Entradas marcadas como 'catalog' preservam origem de catálogo.",
            "Entradas 'declared', 'estimated' e 'simulated' entram como "
            "'assumida', mantendo a rastreabilidade da simulação original.",
        ),
        limitations=(
            "O contrato v1 ainda não traz flags explícitas para referência de "
            "tensão (barramento vs. terminal), referência de I²t (linha vs. motor) "
            "ou modelo de rotor.",
            "A simulação dinâmica atual utiliza gaiola simples (SingleCage).",
        ),
        audit_hint=(
            "Sempre verifique os alertas amarelos no painel de diagnóstico antes "
            "de concluir aprovação térmica para partidas a tensão reduzida."
        ),
    ),
    "1.4": SectionGuide(
        module_id="1.4",
        title="Como funciona a proteção e o disjuntor do motor (BT)",
        summary=(
            "Verifica a coordenação entre corrente de projeto, capacidade "
            "corrigida do cabo e ajustes do disjuntor-motor: proteção contra "
            "sobrecarga, imunidade à partida, sensibilidade magnética no fim "
            "do cabo, suportabilidade adiabática em curto-circuito e capacidade "
            "de interrupção (Icu)."
        ),
        equations=(
            (
                "Coordenação de sobrecarga (5.3.4.1, p. 63–64)",
                r"I_b \le I_{\text{adj}} \le I_{z,\text{corr}}, "
                r"\quad I_2 \le 1{,}45\,I_{z,\text{corr}}",
                "Válido se 100 °C (PVC) não durar > 100 h/12 meses ou > 500 h "
                "na vida útil (Tabela 35, p. 100).",
            ),
            (
                "Imunidade e sensibilidade magnética (6.3.4.3.2, p. 128–130)",
                r"k_{\text{pico}}\,I_p \le I_{\text{mag}} \le I_{cc,\text{fim}}",
                "Garante não atuação na partida e atuação no curto remoto (t <= 5 s).",
            ),
            (
                "Critério adiabático (5.3.5.5.2, p. 67)",
                r"I^2 t = I_{cc,\text{bus}}^2 \cdot t_{cc} \le k^2 S^2",
                "Tabela 30 (p. 68): Cu PVC <= 300 mm² adota k = 115.",
            ),
        ),
        what_is_verified=(
            "Proteção térmica contra sobrecarga (ajuste e corrente convencional I₂).",
            "Imunidade magnética ao pico transitório de partida.",
            "Sensibilidade magnética para curto-circuito no fim do alimentador.",
            "Suportabilidade térmica adiabática do cabo durante o curto-circuito.",
            "Capacidade de interrupção nominal (Icu) frente à corrente no barramento.",
        ),
        data_origins=(
            "Corrente nominal e de partida do motor vêm de catálogo oficial.",
            "Critérios e fator k = 115 confirmados na ABNT NBR 5410:2004 "
            "(5.3.4.1, 5.3.5.5, 6.3.4.3.2, 6.5.1.4–6.5.1.5 e Tabela 30).",
            "Fatores de disparo, Icu e t_cc seguem provisórios até seleção do "
            "disjuntor real de catálogo.",
        ),
        limitations=(
            "Ressalva crítica (Tabela 30, Nota 1, p. 68): valores de k para "
            "seções < 10 mm² e curtos > 5 s ainda não estão normalizados.",
            "A curva tempo × corrente (I×t) exibida na aba Resultados é "
            "esquemática/didática e não substitui a curva do fabricante.",
        ),
        audit_hint=(
            "Use a curva I×t esquemática para visualizar a folga entre partida, "
            "ajuste térmico/magnético e limite adiabático do cabo."
        ),
    ),
}


def get_section_guide(module_id: str) -> SectionGuide:
    """Retorna o guia 'Como funciona?' da seção solicitada."""

    return SECTION_GUIDES[module_id]
