"""Diagramas SVG paramétricos e escuros para a interface do EngCalc (M08).

Todos os diagramas são funções puras em Python (sem dependência de Streamlit),
com escaping XML seguro e paleta escura consistente com `.streamlit/config.toml`.
"""

from __future__ import annotations

from html import escape

_BG = "#161920"
_PANEL = "#1D2026"
_BORDER = "#343A46"
_TEXT = "#E8EAED"
_MUTED = "#A8B0BC"
_BLUE = "#5B8DEF"
_GREEN = "#38A169"
_RED = "#E05252"
_AMBER = "#DD6B20"


def _fmt_num(value: float, decimals: int = 1) -> str:
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


def _esc(text: str) -> str:
    return escape(text, quote=True)


def render_unifilar_motor_svg(
    line_voltage_v: float | None = 380.0,
    ib_a: float = 15.2,
    section_mm2: float | None = 4.0,
    length_m: float | None = None,
    breaker_adj_a: float | None = None,
    power_kw: float | None = None,
    breaker_label: str | None = None,
) -> str:
    """Diagrama unifilar paramétrico de circuito BT genérico.

    Quando ``breaker_adj_a`` e ``breaker_label`` não são informados, o bloco
    exibe ``Proteção / ver seção 1.4`` em vez de assumir ``DJ = Ib``.
    """

    v_txt = (
        _esc(f"{_fmt_num(line_voltage_v, 0)} V · 3F")
        if line_voltage_v is not None
        else "Tensão (3F)"
    )
    ib_txt = _esc(f"Ib = {_fmt_num(ib_a, 1)} A")
    if breaker_label:
        dj_txt = _esc(breaker_label)
        dj_sub = "Proteção BT"
    elif breaker_adj_a is not None:
        dj_txt = _esc(f"DJ {_fmt_num(breaker_adj_a, 1)} A")
        dj_sub = "Proteção BT"
    else:
        dj_txt = "Proteção"
        dj_sub = "ver seção 1.4"
    cabo_txt = (
        _esc(f"{_fmt_num(section_mm2, 1)} mm² Cu")
        if section_mm2 is not None
        else "Seção (ver 1.1)"
    )
    len_txt = (
        _esc(f"L = {_fmt_num(length_m, 0)} m")
        if length_m is not None
        else "Comprimento n/d"
    )
    mot_txt = (
        _esc(f"M 3~ {_fmt_num(power_kw, 1)} kW")
        if power_kw is not None
        else "Carga / Motor 3~"
    )

    return (
        f'<svg viewBox="0 0 760 175" width="100%" '
        f'xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="Diagrama unifilar do circuito BT">'
        f'<rect x="1" y="1" width="758" height="173" rx="10" '
        f'fill="{_BG}" stroke="{_BORDER}" stroke-width="1.2"/>'
        f'<text x="20" y="26" fill="{_MUTED}" font-family="sans-serif" '
        f'font-size="11" font-weight="600">'
        f"UNIFILAR ESQUEMÁTICO — CIRCUITO RADIAL BT</text>"
        # Barramento / Trafo
        f'<rect x="28" y="64" width="110" height="58" rx="6" '
        f'fill="{_PANEL}" stroke="{_BLUE}" stroke-width="1.8"/>'
        f'<text x="83" y="88" text-anchor="middle" fill="{_TEXT}" '
        f'font-family="sans-serif" font-size="12" font-weight="700">'
        f"Rede / Trafo</text>"
        f'<text x="83" y="108" text-anchor="middle" fill="{_MUTED}" '
        f'font-family="sans-serif" font-size="10.5">{v_txt}</text>'
        # Trecho 1
        f'<line x1="138" y1="93" x2="218" y2="93" '
        f'stroke="{_TEXT}" stroke-width="2.2"/>'
        # Disjuntor-motor
        f'<rect x="218" y="64" width="116" height="58" rx="6" '
        f'fill="{_PANEL}" stroke="{_AMBER}" stroke-width="1.8"/>'
        f'<line x1="252" y1="84" x2="300" y2="84" '
        f'stroke="{_AMBER}" stroke-width="2"/>'
        f'<path d="M266 78 L276 84 L266 90" fill="none" '
        f'stroke="{_AMBER}" stroke-width="1.8"/>'
        f'<text x="276" y="102" text-anchor="middle" fill="{_TEXT}" '
        f'font-family="sans-serif" font-size="11.5" font-weight="700">'
        f"{dj_txt}</text>"
        f'<text x="276" y="116" text-anchor="middle" fill="{_MUTED}" '
        f'font-family="sans-serif" font-size="9.5">{_esc(dj_sub)}</text>'
        # Trecho cabo
        f'<line x1="334" y1="93" x2="548" y2="93" '
        f'stroke="{_BLUE}" stroke-width="3.2"/>'
        f'<rect x="380" y="64" width="124" height="44" rx="5" '
        f'fill="{_PANEL}" stroke="{_BORDER}" stroke-width="1.2"/>'
        f'<text x="442" y="83" text-anchor="middle" fill="{_TEXT}" '
        f'font-family="sans-serif" font-size="11.5" font-weight="600">'
        f"{cabo_txt}</text>"
        f'<text x="442" y="99" text-anchor="middle" fill="{_MUTED}" '
        f'font-family="sans-serif" font-size="10">{len_txt}</text>'
        # Seta corrente
        f'<text x="442" y="128" text-anchor="middle" fill="{_GREEN}" '
        f'font-family="sans-serif" font-size="10.5" font-weight="600">'
        f"{ib_txt}</text>"
        # Motor
        f'<circle cx="606" cy="93" r="36" fill="{_PANEL}" '
        f'stroke="{_GREEN}" stroke-width="2.2"/>'
        f'<text x="606" y="90" text-anchor="middle" fill="{_TEXT}" '
        f'font-family="sans-serif" font-size="18" font-weight="700">M</text>'
        f'<text x="606" y="108" text-anchor="middle" fill="{_MUTED}" '
        f'font-family="sans-serif" font-size="9.5">3~ Gaiola</text>'
        f'<line x1="548" y1="93" x2="570" y2="93" '
        f'stroke="{_TEXT}" stroke-width="2.2"/>'
        f'<text x="694" y="88" text-anchor="middle" fill="{_TEXT}" '
        f'font-family="sans-serif" font-size="11.5" font-weight="700">'
        f"{mot_txt}</text>"
        f'<text x="694" y="106" text-anchor="middle" fill="{_MUTED}" '
        f'font-family="sans-serif" font-size="9.5">NBR 5410 · 6.5.1</text>'
        # Rodapé
        f'<text x="20" y="156" fill="{_MUTED}" font-family="sans-serif" '
        f'font-size="9.5">'
        f"Representação esquemática de circuito radial único "
        f"(circuito isolado — sem barramento compartilhado).</text>"
        f"</svg>"
    )


def render_impedance_divider_svg(
    dv_net_pct: float,
    dv_trafo_pct: float,
    dv_cable_pct: float,
    bottleneck: str = "cabo",
) -> str:
    """Circuito equivalente de impedâncias destacando o gargalo da partida."""

    bn = bottleneck.lower()
    net_col = _RED if "rede" in bn else _BLUE
    tr_col = _RED if "trafo" in bn or "transformador" in bn else _BLUE
    cab_col = _RED if "cabo" in bn else _BLUE

    net_tag = "GARGALO" if net_col == _RED else "Rede"
    tr_tag = "GARGALO" if tr_col == _RED else "Transformador"
    cab_tag = "GARGALO" if cab_col == _RED else "Cabo"

    def _box(x: int, label: str, tag: str, pct: float, col: str) -> str:
        pct_txt = _esc(f"ΔV ≈ {_fmt_num(pct, 2)}%")
        return (
            f'<rect x="{x}" y="58" width="136" height="62" rx="6" '
            f'fill="{_PANEL}" stroke="{col}" stroke-width="2.1"/>'
            f'<text x="{x + 68}" y="79" text-anchor="middle" fill="{col}" '
            f'font-family="sans-serif" font-size="9.5" font-weight="700">'
            f"{_esc(tag)}</text>"
            f'<text x="{x + 68}" y="96" text-anchor="middle" fill="{_TEXT}" '
            f'font-family="sans-serif" font-size="12" font-weight="700">'
            f"{_esc(label)}</text>"
            f'<text x="{x + 68}" y="112" text-anchor="middle" fill="{_MUTED}" '
            f'font-family="sans-serif" font-size="10.5">{pct_txt}</text>'
        )

    tot_pct = dv_net_pct + dv_trafo_pct + dv_cable_pct
    tot_txt = _esc(f"Soma linear: {_fmt_num(tot_pct, 2)}%")

    return (
        f'<svg viewBox="0 0 760 170" width="100%" '
        f'xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="Circuito equivalente de impedâncias">'
        f'<rect x="1" y="1" width="758" height="168" rx="10" '
        f'fill="{_BG}" stroke="{_BORDER}" stroke-width="1.2"/>'
        f'<text x="20" y="26" fill="{_MUTED}" font-family="sans-serif" '
        f'font-size="11" font-weight="600">'
        f"EQUIVALENTE DE THEVENIN — DECOMPOSIÇÃO DA QUEDA NA PARTIDA</text>"
        f'<text x="740" y="26" text-anchor="end" fill="{_AMBER}" '
        f'font-family="sans-serif" font-size="11" font-weight="600">'
        f"{tot_txt}</text>"
        # Fonte ideal
        f'<circle cx="62" cy="89" r="24" fill="{_PANEL}" '
        f'stroke="{_GREEN}" stroke-width="1.8"/>'
        f'<text x="62" y="94" text-anchor="middle" fill="{_TEXT}" '
        f'font-family="sans-serif" font-size="11" font-weight="700">1,0 pu</text>'
        f'<line x1="86" y1="89" x2="118" y2="89" '
        f'stroke="{_TEXT}" stroke-width="2"/>'
        # Blocos Z
        f"{_box(118, 'Z_rede', net_tag, dv_net_pct, net_col)}"
        f'<line x1="254" y1="89" x2="294" y2="89" '
        f'stroke="{_TEXT}" stroke-width="2"/>'
        f"{_box(294, 'Z_trafo', tr_tag, dv_trafo_pct, tr_col)}"
        f'<line x1="430" y1="89" x2="470" y2="89" '
        f'stroke="{_TEXT}" stroke-width="2"/>'
        f"{_box(470, 'Z_cabo', cab_tag, dv_cable_pct, cab_col)}"
        f'<line x1="606" y1="89" x2="648" y2="89" '
        f'stroke="{_TEXT}" stroke-width="2"/>'
        # Motor terminal
        f'<rect x="648" y="64" width="84" height="50" rx="6" '
        f'fill="{_PANEL}" stroke="{_GREEN}" stroke-width="1.8"/>'
        f'<text x="690" y="86" text-anchor="middle" fill="{_TEXT}" '
        f'font-family="sans-serif" font-size="11.5" font-weight="700">'
        f"Motor</text>"
        f'<text x="690" y="103" text-anchor="middle" fill="{_MUTED}" '
        f'font-family="sans-serif" font-size="9.5">Terminais</text>'
        # Rodapé
        f'<text x="20" y="152" fill="{_MUTED}" font-family="sans-serif" '
        f'font-size="9.5">'
        f"Parcela destacada em vermelho indica o maior contribuinte para a "
        f"queda de tensão na partida direta (DOL).</text>"
        f"</svg>"
    )


def render_starting_comparison_svg(
    labels: tuple[str, ...],
    currents_a: tuple[float, ...],
    drops_pct: tuple[float, ...],
    oks: tuple[bool, ...],
    limit_pct: float = 10.0,
) -> str:
    """Diagrama comparativo horizontal dos métodos de partida (DOL / Y-Δ / SS)."""

    lim_txt = _esc(f"Limite NBR 5410 (6.5.1.3.3): {_fmt_num(limit_pct, 1)}%")
    card_w = 224
    gap = 20
    start_x = 24
    cards = []
    for idx, (lbl, cur, dv, ok) in enumerate(
        zip(labels[:3], currents_a[:3], drops_pct[:3], oks[:3])
    ):
        x = start_x + idx * (card_w + gap)
        col = _GREEN if ok else _RED
        badge = "ATENDE" if ok else "EXCEDE"
        bar_ratio = max(0.05, min(1.0, dv / max(limit_pct * 1.6, 1.0)))
        bar_w = int(bar_ratio * (card_w - 36))
        lim_x = (
            x
            + 18
            + int(min(1.0, limit_pct / max(limit_pct * 1.6, 1.0)) * (card_w - 36))
        )
        cards.append(
            f'<rect x="{x}" y="46" width="{card_w}" height="106" rx="8" '
            f'fill="{_PANEL}" stroke="{col}" stroke-width="1.8"/>'
            f'<text x="{x + 18}" y="70" fill="{_TEXT}" '
            f'font-family="sans-serif" font-size="13" font-weight="700">'
            f"{_esc(lbl)}</text>"
            f'<text x="{x + card_w - 18}" y="70" text-anchor="end" '
            f'fill="{col}" font-family="sans-serif" font-size="10.5" '
            f'font-weight="700">{badge}</text>'
            f'<text x="{x + 18}" y="92" fill="{_MUTED}" '
            f'font-family="sans-serif" font-size="11">'
            f"I efetiva: {_esc(_fmt_num(cur, 1))} A</text>"
            f'<text x="{x + 18}" y="110" fill="{_MUTED}" '
            f'font-family="sans-serif" font-size="11">'
            f"ΔV exata: {_esc(_fmt_num(dv, 2))}%</text>"
            # Barra de queda
            f'<rect x="{x + 18}" y="122" width="{card_w - 36}" height="12" '
            f'rx="4" fill="{_BG}" stroke="{_BORDER}" stroke-width="0.9"/>'
            f'<rect x="{x + 18}" y="122" width="{bar_w}" height="12" '
            f'rx="4" fill="{col}"/>'
            f'<line x1="{lim_x}" y1="118" x2="{lim_x}" y2="138" '
            f'stroke="{_TEXT}" stroke-width="1.5" stroke-dasharray="2,2"/>'
        )

    return (
        f'<svg viewBox="0 0 760 172" width="100%" '
        f'xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="Comparativo de métodos de partida">'
        f'<rect x="1" y="1" width="758" height="170" rx="10" '
        f'fill="{_BG}" stroke="{_BORDER}" stroke-width="1.2"/>'
        f'<text x="24" y="26" fill="{_MUTED}" font-family="sans-serif" '
        f'font-size="11" font-weight="600">'
        f"COMPARATIVO ESQUEMÁTICO — MÉTODOS DE PARTIDA</text>"
        f'<text x="736" y="26" text-anchor="end" fill="{_MUTED}" '
        f'font-family="sans-serif" font-size="10.5">{lim_txt}</text>'
        f"{''.join(cards)}"
        f"</svg>"
    )
