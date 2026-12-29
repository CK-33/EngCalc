"""Testes unitários da camada `ui/` (presenters, guias, diagramas e NBR 5410)."""

from __future__ import annotations

from engcalc.core import Origin, Status
from ui.diagrams import (
    render_impedance_divider_svg,
    render_starting_comparison_svg,
    render_unifilar_motor_svg,
)
from ui.guides import SECTION_GUIDES, get_section_guide
from ui.presenters import (
    build_conductor_result,
    build_motor_start_bundle,
    build_motorlab_handoff_bundle,
    build_protection_result,
    build_voltage_drop_result,
    compute_schematic_it_curve,
    default_motorlab_sample_json,
    extract_conductor_metrics,
    extract_curve_points,
    extract_impedance_drop_breakdown,
    extract_motor_start_metrics,
    extract_protection_metrics,
    extract_voltage_drop_metrics,
    format_eng_value,
    format_status_badge,
    get_catalog_entries,
    get_nbr5410_warnings,
    get_voltage_regime_options,
    handoff_scenarios_to_rows,
    humanize_criterion,
    render_markdown_audit_report,
    result_to_inputs_rows,
    result_to_verifications_rows,
    scenarios_to_rows,
    summarize_verdict_pt,
)


def test_catalog_marks_v1_modules_available() -> None:
    entries = get_catalog_entries()
    v1_available = [e.module_id for e in entries if e.available]
    assert v1_available == ["1.1", "1.2", "1.3", "1.3d", "1.4"]


def test_voltage_regime_options_bt_available_mt_planned() -> None:
    opts = get_voltage_regime_options()
    assert [o.key for o in opts] == ["bt", "mt"]
    assert opts[0].available is True
    assert opts[1].available is False


def test_all_sections_have_como_funciona_guide_without_placeholders() -> None:
    for mid in ("1.1", "1.2", "1.3", "1.3d", "1.4"):
        assert mid in SECTION_GUIDES
        guide = get_section_guide(mid)
        assert guide.summary
        assert len(guide.equations) >= 2
        assert guide.audit_hint
        blob = " ".join(
            [guide.summary, *guide.data_origins, *guide.limitations]
        ).lower()
        assert "a confirmar" not in blob


def test_format_status_badge_covers_all_statuses() -> None:
    for status in Status:
        label, kind = format_status_badge(status)
        assert label
        assert kind in {"success", "warning", "error", "info"}


def test_conductor_metrics_and_service_factor_toggle() -> None:
    res = build_conductor_result(15.2, 0.87, 0.65, 2.5)
    assert res.module_id == "1.1"
    metrics = extract_conductor_metrics(res)
    assert metrics["section_mm2"] == 4.0
    assert metrics["iz_corr_a"] > 15.2
    assert metrics["ib_equiv_a"] > 20.0
    v_rows = result_to_verifications_rows(res)
    i_rows = result_to_inputs_rows(res)
    assert len(v_rows) >= 2
    assert "Motivo" in v_rows[0]
    assert len(i_rows) == len(res.inputs)

    res_fs = build_conductor_result(
        15.2, 0.87, 0.65, 2.5, service_factor=1.25, use_service_factor=True
    )
    metrics_fs = extract_conductor_metrics(res_fs)
    assert metrics_fs["section_mm2"] == 6.0


def test_nbr5410_critical_warnings_present() -> None:
    w11 = get_nbr5410_warnings("1.1", use_service_factor=False)
    assert w11 and "6.5.1.3.1" in w11[0]
    w13 = get_nbr5410_warnings("1.3", power_kw=7.5)
    assert w13 and "6.5.1.2.1" in w13[0]
    assert get_nbr5410_warnings("1.3", power_kw=2.2) == ()
    w14 = get_nbr5410_warnings("1.4", section_mm2=6.0)
    assert w14 and "Tabela 30" in w14[0]
    assert get_nbr5410_warnings("1.4", section_mm2=10.0) == ()


def test_voltage_drop_metrics_and_markdown_export() -> None:
    res = build_voltage_drop_result(15.2, 380.0, 80.0, 0.82, 3.69, 0.17, 4.0, 20.36)
    metrics = extract_voltage_drop_metrics(res)
    assert metrics["delta_v_pct"] > 1.0
    assert metrics["l_max_ib_m"] > 100.0
    extra = ("Nota de teste NBR 5410",)
    md = render_markdown_audit_report(res, "1.2 Queda de tensão", extra)
    assert "## Verificações" in md
    assert "## Origem das entradas e premissas" in md
    assert "Nota de teste NBR 5410" in md
    assert "Veredito:" in summarize_verdict_pt(res)


def test_motor_start_metrics_breakdown_and_scenarios_rows() -> None:
    res, scenarios = build_motor_start_bundle(
        380.0, 15.2, 142.0, 0.30, 10.0, 75.0, 4.0, 80.0, 3.69, 0.17, 10.0
    )
    metrics = extract_motor_start_metrics(res)
    assert metrics["dv_exact_pct"] > 10.0
    bd = extract_impedance_drop_breakdown(
        380.0, 142.0, 0.30, 10.0, 75.0, 4.0, 80.0, 3.69, 0.17
    )
    assert bd["dv_cable_pct"] > 0.0
    assert bd["dv_trafo_pct"] > 0.0
    assert bd["dv_net_pct"] > 0.0
    rows = scenarios_to_rows(scenarios)
    assert len(rows) == 3
    assert rows[0]["Tensão"] == "Excede"


def test_protection_metrics_k_origin_and_schematic_it_curve() -> None:
    res = build_protection_result(15.2, 20.36, 6.0, 15.2, 13.0, 10.0, 142.0, 0.02)
    metrics = extract_protection_metrics(res)
    assert metrics["k2s2_cable_a2s"] == 476_100.0
    assert "×10³ A²·s" in format_eng_value(metrics["i2t_demand_a2s"], "A²·s")
    assert humanize_criterion("sobrecarga") != "sobrecarga"
    assert humanize_criterion("curto_circuito") != "curto_circuito"
    k_inp = next(i for i in res.inputs if i.name == "k")
    assert k_inp.origin == Origin.ASSUMED
    assert "Nota 1" in k_inp.source

    res_10 = build_protection_result(15.2, 32.5, 10.0, 15.2, 13.0, 10.0, 142.0, 0.02)
    k_inp_10 = next(i for i in res_10.inputs if i.name == "k")
    assert k_inp_10.origin == Origin.STANDARD

    it_data = compute_schematic_it_curve(15.2, 13.0, 6.0)
    assert len(it_data["currents_a"]) == len(it_data["t_breaker_s"]) == 120
    assert "não substitui" in it_data["disclaimer"].lower()


def test_svg_diagrams_render_cleanly() -> None:
    s1 = render_unifilar_motor_svg(380.0, 15.2, 4.0, 80.0, 15.2, 7.5)
    assert s1.startswith("<svg ") and s1.endswith("</svg>")
    assert "4,0 mm² Cu" in s1

    s2 = render_impedance_divider_svg(1.2, 3.1, 6.5, bottleneck="cabo")
    assert s2.startswith("<svg ") and "GARGALO" in s2

    s3 = render_starting_comparison_svg(
        ("DOL", "Y-Δ", "Soft-Starter"),
        (142.0, 47.3, 45.6),
        (12.1, 4.1, 3.9),
        (False, True, True),
        limit_pct=10.0,
    )
    assert s3.startswith("<svg ") and "EXCEDE" in s3 and "ATENDE" in s3


def test_motorlab_handoff_bundle_and_rows() -> None:
    payload = default_motorlab_sample_json()
    handoff, res, checks = build_motorlab_handoff_bundle(
        payload, selected_method="Y-Δ (80%)"
    )
    assert handoff.motor_id == "11407291"
    assert res.module_id == "1.3d"
    assert res.status == Status.NOT_VERIFIED
    rows = handoff_scenarios_to_rows(checks)
    assert len(rows) == 2
    assert rows[1]["I²t motor (quente)"] == "Não verificado"


def test_extract_curve_points_reads_i_line_a_and_legacy_i_a() -> None:
    import json

    sample = json.loads(default_motorlab_sample_json())
    first_curve = sample["scenarios"][0]["curve_i_of_t"]
    assert "i_line_a" in first_curve[0]
    ts, cur = extract_curve_points(first_curve)
    assert ts[0] == 0.0
    assert cur[0] == 130.0

    ts_leg, cur_leg = extract_curve_points([{"t_s": 0.2, "i_a": 99.5}])
    assert ts_leg == [0.2]
    assert cur_leg == [99.5]


def test_m10_expanded_tabela_36_handles_30a_and_large_currents() -> None:
    from ui.presenters import (
        build_conductor_result,
        extract_conductor_metrics,
        get_conductor_table_bounds,
    )

    min_s, max_s, max_iz = get_conductor_table_bounds()
    assert min_s == 1.5
    assert max_s == 1000.0
    assert max_iz == 906.0

    # Caso relatado pelo usuário: Ib=30,2 A, FT=0,87, FA=0,65 -> Ib'=53,4 A
    res_30 = build_conductor_result(30.2, 0.87, 0.65, 2.5)
    m_30 = extract_conductor_metrics(res_30)
    assert m_30["section_mm2"] == 16.0

    res_80 = build_conductor_result(80.0, 0.87, 0.65, 2.5)
    assert extract_conductor_metrics(res_80)["section_mm2"] >= 50.0

    res_150 = build_conductor_result(150.0, 0.87, 0.65, 2.5)
    assert extract_conductor_metrics(res_150)["section_mm2"] >= 150.0


def test_m10_unifilar_svg_generic_no_fake_breaker_or_power() -> None:
    from ui.diagrams import render_unifilar_motor_svg

    svg = render_unifilar_motor_svg(
        line_voltage_v=None,
        ib_a=30.2,
        section_mm2=16.0,
        length_m=None,
        breaker_adj_a=None,
        power_kw=None,
    )
    assert "ver seção 1.4" in svg
    assert "DJ 30,2 A" not in svg
    assert "7,5 kW" not in svg
    assert "16,0 mm² Cu" in svg


def test_m10_commercial_breaker_suggestion_and_generic_fs_warning() -> None:
    from ui.presenters import get_nbr5410_warnings, suggest_commercial_breaker_a

    assert suggest_commercial_breaker_a(15.2) == 16.0
    assert suggest_commercial_breaker_a(30.2) == 32.0
    assert suggest_commercial_breaker_a(1200.0) is None

    notes = get_nbr5410_warnings(
        "1.1",
        section_mm2=16.0,
        use_service_factor=False,
        service_factor=1.25,
        ib_a=30.2,
    )
    assert len(notes) == 1
    assert "WEG W22" not in notes[0]
    assert "30,2" in notes[0]
