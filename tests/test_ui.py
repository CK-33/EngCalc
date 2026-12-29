"""Testes unitários da camada `ui/` (presenters, guias e métricas seguras)."""

from __future__ import annotations

from engcalc.core import Status
from ui.guides import SECTION_GUIDES, get_section_guide
from ui.presenters import (
    build_conductor_result,
    build_motor_start_bundle,
    build_motorlab_handoff_bundle,
    build_protection_result,
    build_voltage_drop_result,
    default_motorlab_sample_json,
    extract_conductor_metrics,
    extract_motor_start_metrics,
    extract_protection_metrics,
    extract_voltage_drop_metrics,
    format_eng_value,
    format_status_badge,
    get_catalog_entries,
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


def test_all_sections_have_como_funciona_guide() -> None:
    for mid in ("1.1", "1.2", "1.3", "1.3d", "1.4"):
        assert mid in SECTION_GUIDES
        guide = get_section_guide(mid)
        assert guide.summary
        assert len(guide.equations) >= 2
        assert guide.audit_hint


def test_format_status_badge_covers_all_statuses() -> None:
    for status in Status:
        label, kind = format_status_badge(status)
        assert label
        assert kind in {"success", "warning", "error", "info"}


def test_conductor_metrics_fix_key_error_and_tables() -> None:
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


def test_voltage_drop_metrics_and_markdown_export() -> None:
    res = build_voltage_drop_result(15.2, 380.0, 80.0, 0.82, 3.69, 0.17, 4.0, 20.36)
    metrics = extract_voltage_drop_metrics(res)
    assert metrics["delta_v_pct"] > 1.0
    assert metrics["l_max_ib_m"] > 100.0
    md = render_markdown_audit_report(res, "1.2 Queda de tensão")
    assert "## Verificações" in md
    assert "## Origem das entradas e premissas" in md
    assert "Veredito:" in summarize_verdict_pt(res)


def test_motor_start_metrics_and_scenarios_rows() -> None:
    res, scenarios = build_motor_start_bundle(
        380.0, 15.2, 142.0, 0.30, 10.0, 75.0, 4.0, 80.0, 3.69, 0.17, 10.0
    )
    metrics = extract_motor_start_metrics(res)
    assert metrics["dv_exact_pct"] > 10.0
    rows = scenarios_to_rows(scenarios)
    assert len(rows) == 3
    assert rows[0]["Tensão"] == "Excede"


def test_protection_metrics_and_humanized_labels() -> None:
    res = build_protection_result(15.2, 20.36, 6.0, 15.2, 13.0, 10.0, 142.0, 0.02)
    metrics = extract_protection_metrics(res)
    assert metrics["k2s2_cable_a2s"] == 476_100.0
    assert "×10³ A²·s" in format_eng_value(metrics["i2t_demand_a2s"], "A²·s")
    assert humanize_criterion("sobrecarga") != "sobrecarga"
    assert humanize_criterion("curto_circuito") != "curto_circuito"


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
