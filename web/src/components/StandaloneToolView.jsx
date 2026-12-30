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

const FIELD_LABELS = {
  circuit_id: "Circuito (opcional)",
  design_current_a: "Corrente de projeto (A)",
  temp_factor: "Fator de temperatura (FT)",
  grouping_factor: "Fator de agrupamento (FA)",
  min_section_mm2: "Seção mínima (mm²)",
  line_voltage_v: "Tensão de linha (V)",
  line_voltage_kv: "Tensão de linha (kV)",
  voltage_v: "Tensão (V)",
  length_m: "Comprimento (m)",
  cable_length_m: "Comprimento do cabo (m)",
  power_factor: "Fator de potência",
  cos_phi: "Fator de potência (cos φ)",
  cos_phi_start: "cos φ na partida",
  r_ohm_km: "Resistência (Ω/km)",
  x_ohm_km: "Reatância (Ω/km)",
  cable_r_ohm_km: "Resistência do cabo (Ω/km)",
  cable_x_ohm_km: "Reatância do cabo (Ω/km)",
  drop_limit_pct: "Limite de queda (%)",
  steady_limit_pct: "Limite em regime (%)",
  iz_corr_a: "Ampacidade corrigida Iz (A)",
  rated_current_a: "Corrente nominal (A)",
  locked_rotor_current_a: "Corrente rotor bloqueado (A)",
  scc_mva: "Potência de curto (MVA)",
  r_x_network: "Relação R/X da rede",
  trafo_kva: "Potência do trafo (kVA)",
  trafo_z_pct: "Impedância do trafo (%)",
  r_x_trafo: "Relação R/X do trafo",
  rated_speed_rpm: "Rotação nominal (rpm)",
  locked_rotor_torque_nm: "Conjugado partida (N·m)",
  load_start_torque_nm: "Conjugado carga (N·m)",
  motor_inertia_kg_m2: "Inércia do motor (kg·m²)",
  load_inertia_kg_m2: "Inércia da carga (kg·m²)",
  locked_rotor_time_hot_s: "Tempo rotor bloq. quente (s)",
  torque_safety_factor: "Fator seg. conjugado",
  cable_section_mm2: "Seção do cabo (mm²)",
  k_thermal: "Fator térmico k",
  breaker_adj_a: "Ajuste do disjuntor (A)",
  trip_factor_i2: "Fator I₂ / Ir",
  magnetic_factor: "Fator magnético",
  breaker_icu_ka: "Icu do disjuntor (kA)",
  starting_current_a: "Corrente de partida (A)",
  start_peak_factor: "Fator de pico partida",
  icc_bus_a: "Icc no barramento (A)",
  icc_end_a: "Icc no fim do cabo (A)",
  clearing_time_s: "Tempo de atuação (s)",
  method: "Método de instalação",
  ambient_temp_c: "Temp. ambiente (°C)",
  substation_kva: "Potência subestação (kVA)",
  device_type: "Dispositivo de proteção",
  icu_ka: "Icu (kA)",
  icc_3f_max_ka: "Icc 3φ máx. (kA)",
  icc_3f_remote_ka: "Icc 3φ remota (kA)",
  i_pickup_a: "Corrente pickup (A)",
  phase_section_mm2: "Seção da fase (mm²)",
  t_cc_s: "Tempo de curto t_cc (s)",
};

function labelForKey(key) {
  if (FIELD_LABELS[key]) return FIELD_LABELS[key];
  const text = key.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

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

function fmtNum(val, dec = 3) {
  if (typeof val !== "number" || Number.isNaN(val)) return "—";
  return val
    .toFixed(dec)
    .replace(/\.?0+$/, "")
    .replace(".", ",");
}

function formatScalar(val) {
  if (val === null || val === undefined || val === "") return "—";
  if (typeof val === "number") return fmtNum(val, 4);
  if (typeof val === "boolean") return val ? "Sim" : "Não";
  return String(val);
}

function formatVerificationRef(v) {
  if (!v) return "—";
  const u = v.unit ? ` ${v.unit}` : "";
  if (v.lower_limit !== null && v.lower_limit !== undefined && v.upper_limit !== null && v.upper_limit !== undefined) {
    return `[${formatScalar(v.lower_limit)}, ${formatScalar(v.upper_limit)}]${u}`;
  }
  if (v.upper_limit !== null && v.upper_limit !== undefined) {
    return `≤ ${formatScalar(v.upper_limit)}${u}`;
  }
  if (v.lower_limit !== null && v.lower_limit !== undefined) {
    return `≥ ${formatScalar(v.lower_limit)}${u}`;
  }
  return "—";
}

export default function StandaloneToolView({
  tool,
  apiOk,
  onBack,
  onExecuted,
}) {
  const cfg = tool ? TOOL_CONFIG[tool.id] : null;
  const [formValues, setFormValues] = useState({});
  const [payloadText, setPayloadText] = useState("");
  const [showRawJson, setShowRawJson] = useState(false);
  const [activeSubtab, setActiveSubtab] = useState("results");
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState("");
  const [response, setResponse] = useState(null);

  useEffect(() => {
    if (!cfg) return;
    setFormValues({ ...cfg.defaultPayload });
    setPayloadText(JSON.stringify(cfg.defaultPayload, null, 2));
    setShowRawJson(false);
    setActiveSubtab("results");
    setRunError("");
    setResponse(null);
  }, [tool?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!tool || !cfg) return null;

  function updateField(key, rawVal, originalType) {
    let parsed = rawVal;
    if (originalType === "boolean") {
      parsed = Boolean(rawVal);
    } else if (originalType === "number") {
      parsed = rawVal === "" ? "" : Number(rawVal);
    }
    const next = { ...formValues, [key]: parsed };
    setFormValues(next);
    setPayloadText(JSON.stringify(next, null, 2));
  }

  function handleRestoreDefault() {
    setFormValues({ ...cfg.defaultPayload });
    setPayloadText(JSON.stringify(cfg.defaultPayload, null, 2));
    setRunError("");
  }

  async function handleRun() {
    setRunError("");
    let bodyToSend = formValues;
    if (showRawJson) {
      try {
        bodyToSend = JSON.parse(payloadText);
        setFormValues(bodyToSend);
      } catch (err) {
        setRunError(`JSON inválido: ${err.message}`);
        return;
      }
    }
    setRunning(true);
    try {
      const res = await fetch(cfg.endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(bodyToSend),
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
  const result = response?.result || null;
  const isStructuredReport =
    result &&
    typeof result === "object" &&
    (Array.isArray(result.verifications) ||
      Array.isArray(result.derived) ||
      Array.isArray(result.steps) ||
      Array.isArray(result.inputs));

  const derivedList = Array.isArray(result?.derived) ? result.derived : [];
  const inputList = Array.isArray(result?.inputs) ? result.inputs : [];
  const verificationList = Array.isArray(result?.verifications)
    ? result.verifications
    : [];
  const stepList = Array.isArray(result?.steps) ? result.steps : [];
  const hypothesesList = Array.isArray(result?.hypotheses)
    ? result.hypotheses
    : response?.assumptions || [];
  const limitationsList = Array.isArray(result?.limitations)
    ? result.limitations
    : response?.limitations || [];
  const auditRows = response?.audit_rows || [];
  const stdInfo = result?.standard || null;

  // Build up to 6 clean KPI cards (derived + numeric verifications)
  const kpiCards = [];
  derivedList.slice(0, 4).forEach((d) => {
    kpiCards.push({
      key: `der-${d.name}`,
      label: d.name,
      value: formatScalar(d.value),
      unit: d.unit || "",
    });
  });
  verificationList.forEach((v) => {
    if (kpiCards.length >= 6) return;
    if (typeof v.value === "number") {
      kpiCards.push({
        key: `ver-${v.criterion}`,
        label: v.criterion,
        value: formatScalar(v.value),
        unit: v.unit || "",
      });
    }
  });

  const payloadKeys = Object.keys(cfg.defaultPayload);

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

      {/* Clean input form */}
      <div className="standalone-form-box">
        <div className="standalone-form-grid">
          {payloadKeys.map((key) => {
            const origVal = cfg.defaultPayload[key];
            const origType = typeof origVal;
            const currentVal = formValues[key] ?? "";
            if (origType === "boolean") {
              return (
                <label key={key} className="standalone-field standalone-check">
                  <input
                    type="checkbox"
                    checked={Boolean(currentVal)}
                    onChange={(e) =>
                      updateField(key, e.target.checked, "boolean")
                    }
                  />
                  <span>{labelForKey(key)}</span>
                </label>
              );
            }
            return (
              <label key={key} className="standalone-field">
                <span className="standalone-field-label">
                  {labelForKey(key)}
                </span>
                <input
                  className="standalone-input"
                  type={origType === "number" ? "number" : "text"}
                  step={origType === "number" ? "any" : undefined}
                  value={currentVal}
                  onChange={(e) =>
                    updateField(key, e.target.value, origType)
                  }
                />
              </label>
            );
          })}
        </div>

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
            onClick={handleRestoreDefault}
          >
            Restaurar exemplo
          </button>
          <button
            type="button"
            className="standalone-adv-toggle"
            onClick={() => setShowRawJson((v) => !v)}
          >
            {showRawJson
              ? "Ocultar JSON avançado"
              : "Avançado: editar JSON"}
          </button>
        </div>

        {showRawJson && (
          <textarea
            aria-label="Payload JSON avançado"
            className="standalone-textarea"
            rows={9}
            value={payloadText}
            onChange={(e) => setPayloadText(e.target.value)}
            spellCheck={false}
          />
        )}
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
              Preencha os parâmetros acima e clique em{" "}
              <strong>Executar verificação</strong> para consultar a API real.
            </div>
          ) : isStructuredReport ? (
            <div className="standalone-results">
              {/* a) KPI Strip */}
              {kpiCards.length > 0 && (
                <div className="standalone-kpi-grid">
                  {kpiCards.map((kpi) => (
                    <div key={kpi.key} className="standalone-kpi-card">
                      <div className="standalone-kpi-label">{kpi.label}</div>
                      <div className="standalone-kpi-value">
                        {kpi.value}
                        {kpi.unit && (
                          <span className="standalone-kpi-unit">
                            {kpi.unit}
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* b) Verifications list */}
              {verificationList.length > 0 && (
                <div className="standalone-block">
                  <h3 className="standalone-block-title">Verificações</h3>
                  <div className="fact-list">
                    {verificationList.map((v, idx) => {
                      const pill = resolveStatusPill(v.status);
                      return (
                        <div
                          key={`${v.criterion}-${idx}`}
                          className="standalone-ver-row"
                        >
                          <div className="standalone-ver-main">
                            <span className="fact-text">{v.criterion}</span>
                            {v.note && (
                              <span className="fact-meta">{v.note}</span>
                            )}
                          </div>
                          <div className="standalone-ver-val">
                            {v.value !== null && v.value !== undefined
                              ? `${formatScalar(v.value)}${v.unit ? ` ${v.unit}` : ""}`
                              : "—"}
                          </div>
                          <div className="standalone-ver-ref">
                            {formatVerificationRef(v)}
                          </div>
                          <span className={`status-pill ${pill.cls}`}>
                            {pill.text}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* c) Calculation steps */}
              {stepList.length > 0 && (
                <div className="standalone-block">
                  <h3 className="standalone-block-title">
                    Passo a passo do cálculo
                  </h3>
                  <ol className="standalone-steps">
                    {stepList.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ol>
                </div>
              )}

              {/* d) Hypotheses & Limitations */}
              {(hypothesesList.length > 0 || limitationsList.length > 0) && (
                <div className="standalone-meta-grid">
                  {hypothesesList.length > 0 && (
                    <div className="cw-guide-box">
                      <div className="cw-guide-title">Premissas</div>
                      <ul className="standalone-list">
                        {hypothesesList.map((item, i) => (
                          <li key={i}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {limitationsList.length > 0 && (
                    <div className="cw-guide-box">
                      <div className="cw-guide-title">Limitações</div>
                      <ul className="standalone-list">
                        {limitationsList.map((item, i) => (
                          <li key={i}>{item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              {/* e) Inputs & Derived table */}
              {(inputList.length > 0 || derivedList.length > 0) && (
                <div className="standalone-block">
                  <h3 className="standalone-block-title">
                    Entradas e grandezas derivadas
                  </h3>
                  <div className="cw-table-wrap">
                    <table className="mini-table">
                      <thead>
                        <tr>
                          <th>Parâmetro</th>
                          <th>Valor</th>
                          <th>Unidade</th>
                          <th>Origem / Fórmula</th>
                        </tr>
                      </thead>
                      <tbody>
                        {inputList.map((inp, i) => (
                          <tr key={`inp-${i}`}>
                            <td>
                              <strong>{inp.name}</strong>
                            </td>
                            <td>{formatScalar(inp.value)}</td>
                            <td>{inp.unit || "—"}</td>
                            <td>
                              {inp.origin
                                ? `${inp.origin}${inp.source ? ` · ${inp.source}` : ""}`
                                : inp.source || "—"}
                            </td>
                          </tr>
                        ))}
                        {derivedList.map((der, i) => (
                          <tr key={`der-${i}`}>
                            <td>
                              <strong>{der.name}</strong>
                            </td>
                            <td>{formatScalar(der.value)}</td>
                            <td>{der.unit || "—"}</td>
                            <td>{der.formula || "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="standalone-kpi-grid">
              {Object.entries(result || {}).map(([key, val]) => (
                <div key={key} className="standalone-kpi-card">
                  <div className="standalone-kpi-label">
                    {labelForKey(key)}
                  </div>
                  <div className="standalone-kpi-value">
                    {formatScalar(val)}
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
              {stdInfo && (
                <div className="cw-guide-box">
                  <div className="cw-guide-title">Referência normativa</div>
                  <div className="standalone-std-row">
                    <span>
                      <strong>Nome:</strong> {stdInfo.name || "—"}
                    </span>
                    <span>
                      <strong>Edição:</strong> {stdInfo.edition || "—"}
                    </span>
                    <span>
                      <strong>Cláusula / Tabela:</strong> {stdInfo.item || "—"}
                    </span>
                  </div>
                </div>
              )}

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
                          <td>{formatScalar(row.calculated_value)}</td>
                          <td>{row.reference ?? "—"}</td>
                          <td>{row.source}</td>
                          <td>{row.reason ?? "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          ))}

        {activeSubtab === "guide" && (
          <div className="cw-guide-box">
            <div className="cw-guide-title">
              {tool.label} · {cfg.norm}
            </div>
            {result?.problem && (
              <p style={{ marginBottom: 8 }}>
                <strong>Objetivo:</strong> {result.problem}
              </p>
            )}
            <p>{cfg.guide}</p>
          </div>
        )}
      </div>
    </section>
  );
}
