"""Conteúdo auditável de 'Como funciona?' por seção do EngCalc (M07).

Cada módulo (`1.1`, `1.2`, `1.3`, `1.3d`, `1.4`) possui sua própria explicação
concisa, equações em LaTeX, origem esperada dos dados, limitações e orientações
de auditoria — sem jargões internos de desenvolvimento.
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
            "método B1) cuja capacidade de condução corrigida por temperatura "
            "e agrupamento supera a corrente de projeto e respeita a seção "
            "mínima de força."
        ),
        equations=(
            (
                "Fator de correção combinado",
                r"F_{\text{comb}} = F_T \cdot F_A",
                "Combina temperatura ambiente (FT) e agrupamento (FA).",
            ),
            (
                "Corrente equivalente de decisão",
                r"I_b' = \frac{I_b}{F_{\text{comb}}}",
                "Valor comparado diretamente com a tabela base de ampacidade.",
            ),
            (
                "Ampacidade corrigida do cabo selecionado",
                r"I_{z,\text{corr}} = I_{z,\text{tab}} \cdot F_{\text{comb}} \ge I_b",
                "Verifica a folga térmica em regime permanente.",
            ),
        ),
        what_is_verified=(
            "Capacidade de condução corrigida maior ou igual à corrente de projeto.",
            "Seção comercial maior ou igual à seção mínima para circuitos de força.",
        ),
        data_origins=(
            "Corrente nominal e potência do motor vêm de folha de dados oficial.",
            "Ampacidade e fatores FT/FA vêm de tabelas técnicas secundárias "
            "(Guia Prysmian Rev. 9).",
            "Seção mínima normativa segue sinalizada para confirmação na edição "
            "vigente da ABNT NBR 5410.",
        ),
        limitations=(
            "Cobre apenas critério térmico em regime permanente e seção mínima.",
            "Queda de tensão, partida do motor e proteção contra curto-circuito "
            "são auditadas nas seções seguintes.",
        ),
        audit_hint=(
            "Confira a tabela de origem das entradas: qualquer parâmetro "
            "marcado como 'assumida' rebaixa o parecer para 'atende sob premissas'."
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
            "Queda de tensão percentual menor ou igual ao limite informado.",
            "Comparação entre comprimento de projeto, L_max(Ib) e L*(Iz_corr).",
        ),
        data_origins=(
            "Resistência CA e reatância provêm do catálogo de condutores "
            "(ex.: 6,0 mm² PVC).",
            "Comprimento do cabo e limite percentual são definidos pelo usuário "
            "ou assumidos provisoriamente.",
        ),
        limitations=(
            "Não modela a queda transitória na partida do motor (ver seção 1.3).",
            "Limite percentual deve ser confirmado conforme o trecho da "
            "ABNT NBR 5410 vigente.",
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
            "Queda de tensão fasorial na partida abaixo do limite especificado.",
            "Conjugado disponível na partida superior ao exigido com margem.",
            "Tempo preliminar de aceleração abaixo do limite térmico de rotor "
            "bloqueado a quente.",
        ),
        data_origins=(
            "Dados nominais e de rotor bloqueado do motor vêm de catálogo oficial.",
            "Potência de curto-circuito da rede, transformador, fator de potência "
            "de partida e torque da carga são premissas explícitas editáveis.",
        ),
        limitations=(
            "Estimativa quase estática: não integra a equação mecânica completa "
            "com curva de torque × velocidade (use a seção 1.3d para curvas "
            "dinâmicas importadas).",
            "Não substitui a verificação de proteção térmica e magnética (seção 1.4).",
        ),
        audit_hint=(
            "Observe a decomposição linear (rede, transformador e cabo) no "
            "diagnóstico para saber onde atuar antes de trocar o método de partida."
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
                "Coordenação de sobrecarga",
                r"I_b \le I_{\text{adj}} \le I_{z,\text{corr}}, "
                r"\quad I_2 \le 1{,}45\,I_{z,\text{corr}}",
                "Garante atuação antes de danificar a isolação do condutor.",
            ),
            (
                "Imunidade à partida e sensibilidade no fim",
                r"k_{\text{pico}}\,I_p \le I_{\text{mag}} \le I_{cc,\text{fim}}",
                "Evita disparo indevido na partida sem perder atuação no curto remoto.",
            ),
            (
                "Critério adiabático de curto-circuito",
                r"I^2 t = I_{cc,\text{bus}}^2 \cdot t_{cc} \le k^2 S^2",
                "Define a seção mínima térmica para o tempo de eliminação adotado.",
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
            "Constante k, fatores de disparo, Icu e tempo de eliminação t_cc "
            "são premissas explícitas até a vinculação com curvas reais de disjuntor.",
        ),
        limitations=(
            "Não substitui a sobreposição gráfica das curvas tempo × corrente "
            "(I×t) do fabricante do disjuntor.",
            "Seletividade com proteções a montante não é verificada nesta etapa.",
        ),
        audit_hint=(
            "Use a tabela de rastreabilidade para confirmar se I_adj, k_mag, Icu "
            "e t_cc já foram substituídos por dados de catálogo real."
        ),
    ),
}


def get_section_guide(module_id: str) -> SectionGuide:
    """Retorna o guia 'Como funciona?' da seção solicitada."""

    return SECTION_GUIDES[module_id]
