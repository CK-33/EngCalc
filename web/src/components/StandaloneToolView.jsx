import React, { useEffect, useState } from "react";

const TOOL_CONFIG = {
  "bt-1.1": {
    endpoint: "/api/bt/1-1-conductor",
    norm: "NBR 5410",
    guide:
      "Dimensiona a seção mínima pelo critério de ampacidade da NBR 5410, aplicando fatores de correção de temperatura (FT) e agrupamento (FA) sobre a corrente de projeto (Ib).",
    defaultPayload: {
      circuit_id: "CT-CCM-M15",
      design_current_a: 14.5,
      temp_factor: 0.94,
      grouping_factor: 0.8,
      min_section_mm2: 2.5,
    },
  },
  "bt-1.2": {
    endpoint: "/api/bt/1-2-voltage-drop",
    norm: "NBR 5410",
    guide:
      "Calcula a queda de tensão em regime permanente (ΔV%) e o comprimento máximo admissível (L máx) dentro do limite informado.",
    defaultPayload: {
      design_current_a: 14.5,
      line_voltage_v: 380.0,
      length_m: 45.0,
      power_factor: 0.86,
      r_ohm_km: 4.61,
      x_ohm_km: 0.12,
      drop_limit_pct: 4.0,
      iz_corr_a: 24.0,
    },
  },
  "bt-1.3": {
    endpoint: "/api/bt/1-3-motor-start",
    norm: "NBR 5410",
    guide:
      "Compara cenários fasoriais de partida de motor (Direta, Estrela-Triângulo e Soft-Starter) e estima o tempo preliminar de aceleração.",
    defaultPayload: {
      circuit_id: "CT-CCM-M75",
      line_voltage_v: 380.0,
      rated_current_a: 14.5,
      locked_rotor_current_a: 98.0,
      cos_phi_start: 0.35,
      scc_mva: 150.0,
      r_x_network: 0.15,
      trafo_kva: 500.0,
      trafo_z_pct: 4.5,
      r_x_trafo: 0.25,
      cable_length_m: 40.0,
      cable_r_ohm_km: 4.61,
      cable_x_ohm_km: 0.12,
      rated_speed_rpm: 1765.0,
      locked_rotor_torque_nm: 95.0,
      load_start_torque_nm: 45.0,
      motor_inertia_kg_m2: 0.045,
      load_inertia_kg_m2: 0.12,
      locked_rotor_time_hot_s: 12.0,
      drop_limit_pct: 10.0,
      torque_safety_factor: 1.2,
    },
  },
  "bt-1.4": {
    endpoint: "/api/bt/1-4-protection",
    norm: "NBR 5410",
    guide:
      "Verifica coordenação térmica (sobrecarga e curto adiabático) e magnética (partida e sensibilidade) do disjuntor em BT.",
    defaultPayload: {
      circuit_id: "CT-CCM-M15",
      design_current_a: 14.5,
      iz_corr_a: 24.0,
      cable_section_mm2: 4.0,
      k_thermal: 115.0,
      breaker_adj_a: 16.0,
      trip_factor_i2: 1.3,
      magnetic_factor: 13.0,
      breaker_icu_ka: 25.0,
      starting_current_a: 98.0,
      start_peak_factor: 1.5,
      icc_bus_a: 12000.0,
      icc_end_a: 950.0,
      clearing_time_s: 0.05,
    },
  },
  "mt-2.1": {
    endpoint: "/api/mt/2-1-conductor",
    norm: "NBR 14039",
    guide:
      "Dimensiona condutor trifásico de média tensão segundo a NBR 14039 (Tabela 28, cobre, XLPE/EPR 90 °C).",
    defaultPayload: {
      circuit_id: "CT-MT-QGBT",
      design_current_a: 25.0,
      line_voltage_kv: 13.8,
      method: "E",
      ambient_temp_c: 30,
      grouping_factor: 1.0,
    },
  },
  "mt-2.2": {
    endpoint: "/api/mt/2-2-voltage-drop",
    norm: "NBR 14039",
    guide:
      "Avalia a queda de tensão em regime permanente e partida em circuitos de média tensão conforme a NBR 14039.",
    defaultPayload: {
      design_current_a: 25.0,
      line_voltage_kv: 13.8,
      length_m: 120.0,
      r_ohm_km: 0.668,
      x_ohm_km: 0.145,
      cos_phi: 0.85,
      steady_limit_pct: 5.0,
    },
  },
  "mt-2.3": {
    endpoint: "/api/mt/2-3-protection",
    norm: "NBR 14039",
    guide:
      "Executa verificações de proteção 50/51, sensibilidade para falta bifásica mínima e curto adiabático PE em média tensão.",
    defaultPayload: {
      circuit_id: "CT-MT-QGBT",
      substation_kva: 500.0,
      device_type: "disjuntor_50_51",
      icu_ka: 12.5,
      icc_3f_max_ka: 8.0,
      icc_3f_remote_ka: 6.0,
      i_pickup_a: 500.0,
      phase_section_mm2: 35.0,
      t_cc_s: 0.2,
    },
  },
};

function resolveStatusPill(status) {
  if (status === "atende") return { cls: "ok", text: "Atende" };
  if (status === "atende_sob_premissas")
    return { cls: "warn", text: "Atende sob premissas" };
  if (status === "nao_atende") return { cls: "fail", text: "Não atende" };
  if (status === "nao_verificado")
    return { cls: "neutral", text: "Não verificado" };
  if (status === "indeterminado" || status === "indeterminado_tolerancia")
    return { cls: "indeterminate", text: "Indeterminado" };
  return { cls: "idle", text: "Pendente" };
}

function formatCellValue(val) {
  if (val === null || val === undefined || val === "") return "—";
  if (typeof val === "number") return val.toFixed(4).replace(/\.?0+$/, "");
  if (typeof val === "boolean") return val ? "true" : "false";
  if (typeof val === "object") return JSON.stringify(val);
  return String(val);
}

export default function StandaloneToolView({
  tool,
  apiOk,
  onBack,
  onExecuted,
}) {
  const cfg = tool ? TOOL_CONFIG[tool.id] : null;
  const [payloadText, setPayloadText] = useState("");
  const [activeSubtab, setActiveSubtab] = useState("results");
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState("");
  const [response, setResponse] = useState(null);

  useEffect(() => {
    if (!cfg) return;
    setPayloadText(JSON.stringify(cfg.defaultPayload, null, 2));
    setActiveSubtab("results");
    setRunError("");
    setResponse(null);
  }, [tool?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!tool || !cfg) return null;

  async function handleRun() {
    setRunError("");
    let parsed;
    try {
      parsed = JSON.parse(payloadText);
    } catch (err) {
      setRunError(`JSON inválido: ${err.message}`);
      return;
    }
    setRunning(true);
    try {
      const res = await fetch(cfg.endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(parsed),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || `Erro HTTP ${res.status}`);
      }
      setResponse(data);
      if (onExecuted) {
        onExecuted(tool.id, data.overall_status);
      }
    } catch (err) {
      setRunError(String(err.message || err));
    } finally {
      setRunning(false);
    }
  }

  const statusPill = response
    ? resolveStatusPill(response.overall_status)
    : null;
  const resultEntries = Object.entries(response?.result || {});
  const auditRows = response?.audit_rows || [];
  const assumptions = response?.assumptions || [];
  const limitations = response?.limitations || [];

  return (
    <section className="cw-card standalone-card" aria-label={tool.label}>
      <header className="cw-header">
        <div className="cw-title-block">
          <div className="cw-title-row">
            <h2 className="cw-title">{tool.label}</h2>
            <span className="explorer-bus-tag">{cfg.norm}</span>
            {statusPill && (
              <span className={`status-pill ${statusPill.cls}`}>
                {statusPill.text}
              </span>
            )}
          </div>
          <div className="fact-meta">POST {cfg.endpoint}</div>
        </div>
        <button type="button" className="row-btn" onClick={onBack}>
          Voltar para Visão geral
        </button>
      </header>

      <div className="standalone-payload-box">
        <label className="standalone-label" htmlFor={`payload-${tool.id}`}>
          Payload JSON de entrada
        </label>
        <textarea
          id={`payload-${tool.id}`}
          className="standalone-textarea"
          rows={9}
          value={payloadText}
          onChange={(e) => setPayloadText(e.target.value)}
          spellCheck={false}
        />
        <div className="standalone-actions">
          <button
            type="button"
            className="btn-lime"
            disabled={!apiOk || running}
            onClick={handleRun}
          >
            {running ? "Executando…" : "Executar verificação"}
          </button>
          <button
            type="button"
            className="btn-ghost"
            onClick={() =>
              setPayloadText(JSON.stringify(cfg.defaultPayload, null, 2))
            }
          >
            Restaurar exemplo
          </button>
        </div>
      </div>

      {runError && <div className="banner-error">{runError}</div>}

      <div className="cw-subtabs" role="tablist">
        <button
          type="button"
          className={`cw-subtab ${activeSubtab === "results" ? "active" : ""}`}
          onClick={() => setActiveSubtab("results")}
        >
          Resultados
        </button>
        <button
          type="button"
          className={`cw-subtab ${activeSubtab === "audit" ? "active" : ""}`}
          onClick={() => setActiveSubtab("audit")}
        >
          Auditoria e relatório
        </button>
        <button
          type="button"
          className={`cw-subtab ${activeSubtab === "guide" ? "active" : ""}`}
          onClick={() => setActiveSubtab("guide")}
        >
          Como funciona?
        </button>
      </div>

      <div className="cw-body">
        {activeSubtab === "results" &&
          (!response ? (
            <div className="cw-empty-box">
              Clique em <strong>Executar verificação</strong> para consultar a
              API real.
            </div>
          ) : (
            <div className="inspector-grid">
              {resultEntries.map(([key, val]) => (
                <div key={key} className="kv-card">
                  <div className="kv-label">{key}</div>
                  <div className="kv-value standalone-kv">
                    {formatCellValue(val)}
                  </div>
                </div>
              ))}
            </div>
          ))}

        {activeSubtab === "audit" &&
          (!response ? (
            <div className="cw-empty-box">
              Execute a verificação para carregar a tabela aberta de auditoria.
            </div>
          ) : (
            <div className="cw-section">
              <div className="cw-table-wrap">
                <table className="mini-table cw-audit-table">
                  <thead>
                    <tr>
                      <th>Verificação</th>
                      <th>Estado</th>
                      <th>Calculado</th>
                      <th>Referência</th>
                      <th>Origem</th>
                      <th>Motivo</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditRows.map((row, idx) => {
                      const pill = resolveStatusPill(row.status);
                      return (
                        <tr key={`${row.verification}-${idx}`}>
                          <td>
                            <strong>{row.verification}</strong>
                          </td>
                          <td>
                            <span className={`status-pill ${pill.cls}`}>
                              {pill.text}
                            </span>
                          </td>
                          <td>{formatCellValue(row.calculated_value)}</td>
                          <td>{row.reference ?? "—"}</td>
                          <td>{row.source}</td>
                          <td>{row.reason ?? "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {(assumptions.length > 0 || limitations.length > 0) && (
                <div className="standalone-meta-grid">
                  {assumptions.length > 0 && (
                    <div className="cw-guide-box">
                      <div className="cw-guide-title">Premissas</div>
                      <ul className="standalone-list">
                        {assumptions.map((item, i) => (
                          <li key={i}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {limitations.length > 0 && (
                    <div className="cw-guide-box">
                      <div className="cw-guide-title">Limitações</div>
                      <ul className="standalone-list">
                        {limitations.map((item, i) => (
                          <li key={i}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}

        {activeSubtab === "guide" && (
          <div className="cw-guide-box">
            <div className="cw-guide-title">
              {tool.label} · {cfg.norm}
            </div>
            <p>{cfg.guide}</p>
          </div>
        )}
      </div>
    </section>
  );
}
