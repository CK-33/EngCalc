import React, { useEffect, useState } from "react";

const STATUS_COLOR = {
  atende: "#22c55e",
  atende_sob_premissas: "#f59e0b",
  nao_verificado: "#f59e0b",
  nao_atende: "#ef4444",
};

function statusClass(status) {
  if (status === "atende") return "ok";
  if (status === "nao_atende") return "fail";
  return "warn";
}

function fmt(val, dec = 2) {
  if (typeof val !== "number" || Number.isNaN(val)) return "-";
  return val.toFixed(dec).replace(".", ",");
}

export default function App() {
  const [apiOk, setApiOk] = useState(null);
  const [project, setProject] = useState(null);
  const [busLoads, setBusLoads] = useState({});
  const [calcMap, setCalcMap] = useState({});
  const [safetyMap, setSafetyMap] = useState({});
  const [lastRunMsg, setLastRunMsg] = useState("");
  const [selected, setSelected] = useState({ type: "circuit", id: "CT-CCM-M75" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    async function boot() {
      try {
        const h = await fetch("/health");
        if (!h.ok) throw new Error("API offline");
        setApiOk(true);
        const d = await fetch("/api/demo");
        const data = await d.json();
        setProject(data.project);
        setBusLoads(data.bus_loads || {});
      } catch (err) {
        setApiOk(false);
        setError(
          "Backend FastAPI não encontrado em /api. Rode: uvicorn api.main:app --reload"
        );
      }
    }
    boot();
  }, []);

  async function runRecalculate(force = false) {
    if (!project) return;
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/recalculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project, force }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Falha no recálculo");
      setProject(data.project);
      setBusLoads(data.bus_loads || {});
      const map = {};
      (data.circuit_reports || []).forEach((r) => {
        map[r.circuit_id] = r;
      });
      setCalcMap(map);
      setLastRunMsg(
        `M15: ${data.recalculated_ids.length} recalculados · ${data.skipped_fresh_ids.length} em cache`
      );
    } catch (err) {
      setError(String(err.message || err));
    } finally {
      setBusy(false);
    }
  }

  async function runSafety() {
    if (!project) return;
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/safety", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Falha na varredura de segurança");
      const map = {};
      (data.circuit_reports || []).forEach((r) => {
        map[r.circuit_id] = r;
      });
      setSafetyMap(map);
      setLastRunMsg(
        `M16: ${data.failing_circuit_ids.length} falhas · ${data.not_verified_circuit_ids.length} não verificados`
      );
    } catch (err) {
      setError(String(err.message || err));
    } finally {
      setBusy(false);
    }
  }

  function circuitColor(cid) {
    const saf = safetyMap[cid];
    if (saf) return STATUS_COLOR[saf.status] || "#64748b";
    const cal = calcMap[cid];
    if (cal) return STATUS_COLOR[cal.status] || "#64748b";
    return "#38bdf8";
  }

  const selCircuit =
    selected.type === "circuit" && project
      ? project.circuits.find((c) => c.id === selected.id)
      : null;
  const selBus =
    selected.type === "bus" && project
      ? project.buses.find((b) => b.id === selected.id)
      : null;
  const selCalc = selCircuit ? calcMap[selCircuit.id] : null;
  const selSafety = selCircuit ? safetyMap[selCircuit.id] : null;
  const selLoad = selBus ? busLoads[selBus.id] : null;

  return (
    <div>
      <header className="topbar">
        <div className="brand">
          <h1>EngCalc · Workbench Unifilar</h1>
          <span className={`pill ${apiOk ? "ok" : "fail"}`}>
            {apiOk === null ? "Conectando..." : apiOk ? "API online" : "API offline"}
          </span>
          {lastRunMsg && <span className="pill">{lastRunMsg}</span>}
        </div>
        <div className="actions">
          <button className="primary" disabled={!apiOk || busy} onClick={() => runRecalculate(false)}>
            Recalcular (M15)
          </button>
          <button disabled={!apiOk || busy} onClick={() => runRecalculate(true)}>
            Forçar Tudo
          </button>
          <button disabled={!apiOk || busy} onClick={runSafety}>
            Segurança &amp; Partida (M16)
          </button>
        </div>
      </header>

      <main className="layout">
        <section className="canvas-wrap">
          {error && <div className="error-box">{error}</div>}
          <div className="svg-card">
            <svg viewBox="0 0 760 470" width="100%" height="470">
              {/* MT Bus */}
              <g
                className="node-group"
                onClick={() => setSelected({ type: "bus", id: "BUS-MT-13K8" })}
              >
                <rect x="210" y="34" width="340" height="14" rx="4" fill="#38bdf8" />
                <text x="380" y="24" textAnchor="middle" fill="#e2e8f0" fontSize="13" fontWeight="700">
                  SE Entrada · BUS-MT-13K8 (13,8 kV)
                </text>
                {busLoads["BUS-MT-13K8"] && (
                  <text x="562" y="46" fill="#94a3b8" fontSize="11">
                    {fmt(busLoads["BUS-MT-13K8"].s_total_kva, 1)} kVA · {fmt(busLoads["BUS-MT-13K8"].i_total_a)} A
                  </text>
                )}
              </g>

              {/* CT-MT-QGBT + Trafo */}
              <g
                className="node-group"
                onClick={() => setSelected({ type: "circuit", id: "CT-MT-QGBT" })}
              >
                <line x1="380" y1="48" x2="380" y2="100" stroke={circuitColor("CT-MT-QGBT")} strokeWidth="4" />
                <circle cx="380" cy="116" r="18" fill="#0f172a" stroke={circuitColor("CT-MT-QGBT")} strokeWidth="3" />
                <circle cx="380" cy="136" r="18" fill="#0f172a" stroke={circuitColor("CT-MT-QGBT")} strokeWidth="3" />
                <line x1="380" y1="154" x2="380" y2="196" stroke={circuitColor("CT-MT-QGBT")} strokeWidth="4" />
                <text x="410" y="130" fill="#cbd5e1" fontSize="11.5" fontWeight="600">
                  CT-MT-QGBT · 500 kVA
                </text>
              </g>

              {/* QGBT Bus */}
              <g
                className="node-group"
                onClick={() => setSelected({ type: "bus", id: "BUS-QGBT-380" })}
              >
                <rect x="130" y="196" width="500" height="14" rx="4" fill="#60a5fa" />
                <text x="380" y="186" textAnchor="middle" fill="#e2e8f0" fontSize="13" fontWeight="700">
                  QGBT Principal · BUS-QGBT-380 (380 V)
                </text>
                {busLoads["BUS-QGBT-380"] && (
                  <text x="640" y="207" fill="#94a3b8" fontSize="11">
                    {fmt(busLoads["BUS-QGBT-380"].i_total_a)} A
                  </text>
                )}
              </g>

              {/* CT-QGBT-ILUM */}
              <g
                className="node-group"
                onClick={() => setSelected({ type: "circuit", id: "CT-QGBT-ILUM" })}
              >
                <line x1="210" y1="210" x2="210" y2="290" stroke={circuitColor("CT-QGBT-ILUM")} strokeWidth="3.5" />
                <rect x="138" y="290" width="144" height="58" rx="8" fill="#1e293b" stroke={circuitColor("CT-QGBT-ILUM")} strokeWidth="2.5" />
                <text x="210" y="315" textAnchor="middle" fill="#f8fafc" fontSize="12" fontWeight="700">Iluminação</text>
                <text x="210" y="333" textAnchor="middle" fill="#94a3b8" fontSize="10.5">18 kW · CT-QGBT-ILUM</text>
              </g>

              {/* CT-QGBT-CCM */}
              <g
                className="node-group"
                onClick={() => setSelected({ type: "circuit", id: "CT-QGBT-CCM" })}
              >
                <line x1="500" y1="210" x2="500" y2="290" stroke={circuitColor("CT-QGBT-CCM")} strokeWidth="4" />
                <text x="514" y="255" fill="#cbd5e1" fontSize="11">CT-QGBT-CCM</text>
              </g>

              {/* CCM Bus */}
              <g
                className="node-group"
                onClick={() => setSelected({ type: "bus", id: "BUS-CCM-01" })}
              >
                <rect x="330" y="290" width="340" height="14" rx="4" fill="#38bdf8" />
                <text x="500" y="280" textAnchor="middle" fill="#e2e8f0" fontSize="12.5" fontWeight="700">
                  CCM-01 · BUS-CCM-01 (380 V)
                </text>
              </g>

              {/* Motor 75 kW */}
              <g
                className="node-group"
                onClick={() => setSelected({ type: "circuit", id: "CT-CCM-M75" })}
              >
                <line x1="415" y1="304" x2="415" y2="365" stroke={circuitColor("CT-CCM-M75")} strokeWidth="3.5" />
                <circle cx="415" cy="398" r="32" fill="#0f172a" stroke={circuitColor("CT-CCM-M75")} strokeWidth="3" />
                <text x="415" y="403" textAnchor="middle" fill="#f8fafc" fontSize="16" fontWeight="800">M</text>
                <text x="415" y="449" textAnchor="middle" fill="#e2e8f0" fontSize="11.5" fontWeight="600">
                  Compressor 75 kW
                </text>
              </g>

              {/* Motor 15 kW */}
              <g
                className="node-group"
                onClick={() => setSelected({ type: "circuit", id: "CT-CCM-M15" })}
              >
                <line x1="590" y1="304" x2="590" y2="365" stroke={circuitColor("CT-CCM-M15")} strokeWidth="3.5" />
                <circle cx="590" cy="398" r="32" fill="#0f172a" stroke={circuitColor("CT-CCM-M15")} strokeWidth="3" />
                <text x="590" y="403" textAnchor="middle" fill="#f8fafc" fontSize="16" fontWeight="800">M</text>
                <text x="590" y="449" textAnchor="middle" fill="#e2e8f0" fontSize="11.5" fontWeight="600">
                  Bomba 15 kW
                </text>
              </g>
            </svg>
          </div>
          <div className="legend">
            <span><span className="dot" style={{ background: "#38bdf8" }} />Não calculado</span>
            <span><span className="dot" style={{ background: "#22c55e" }} />Atende</span>
            <span><span className="dot" style={{ background: "#f59e0b" }} />Premissas / Não verificado</span>
            <span><span className="dot" style={{ background: "#ef4444" }} />Não atende</span>
          </div>
        </section>

        <aside className="inspector">
          {!selCircuit && !selBus && <h2>Selecione um barramento ou circuito</h2>}

          {selBus && (
            <>
              <h2>{selBus.name}</h2>
              <span className="pill">{selBus.id} · {selBus.level}</span>
              <div className="kv"><span className="k">Tensão</span><span className="v">{fmt(selBus.voltage_kv, 2)} kV ({selBus.system})</span></div>
              <div className="kv"><span className="k">Fator diversidade</span><span className="v">{fmt(selBus.diversity_factor, 2)}</span></div>
              {selLoad && (
                <>
                  <h3>Agregação P + jQ</h3>
                  <div className="kv"><span className="k">P total</span><span className="v">{fmt(selLoad.p_total_kw)} kW</span></div>
                  <div className="kv"><span className="k">Q total</span><span className="v">{fmt(selLoad.q_total_kvar)} kVAR</span></div>
                  <div className="kv"><span className="k">S total</span><span className="v">{fmt(selLoad.s_total_kva)} kVA</span></div>
                  <div className="kv"><span className="k">FP equivalente</span><span className="v">{fmt(selLoad.power_factor, 4)}</span></div>
                  <div className="kv"><span className="k">Corrente</span><span className="v">{fmt(selLoad.i_total_a)} A</span></div>
                </>
              )}
            </>
          )}

          {selCircuit && (
            <>
              <h2>{selCircuit.name}</h2>
              <span className={`pill ${selSafety ? statusClass(selSafety.status) : selCalc ? statusClass(selCalc.status) : ""}`}>
                {selCircuit.id} · {selSafety ? selSafety.status : selCalc ? selCalc.status : "aguardando cálculo"}
              </span>

              {selCalc && (
                <>
                  <h3>Dimensionamento &amp; ΔV (M15)</h3>
                  <div className="kv"><span className="k">Corrente Ib</span><span className="v">{fmt(selCalc.design_current_a)} A</span></div>
                  <div className="kv"><span className="k">Seção sugerida</span><span className="v">{selCalc.summary.selected_section_mm2 ?? "-"} mm²</span></div>
                  <div className="kv"><span className="k">ΔV%</span><span className="v">{fmt(selCalc.summary.dv_pct, 4)}%</span></div>
                  <div className="kv"><span className="k">L máx</span><span className="v">{fmt(selCalc.summary.l_max_m)} m</span></div>
                  <div className="kv"><span className="k">Cache</span><span className="v">{selCalc.recalculated ? "recalculado" : "fresco (pulado)"}</span></div>
                </>
              )}

              {selSafety && (
                <>
                  <h3>Segurança &amp; Proteção (M16)</h3>
                  {Object.entries(selSafety.checks || {}).map(([k, v]) => (
                    <div className="kv" key={k}>
                      <span className="k">{k}</span>
                      <span className="v">{String(v)}</span>
                    </div>
                  ))}
                  {selSafety.starting_scenarios && selSafety.starting_scenarios.length > 0 && (
                    <>
                      <h3>Partida de Motor (1.3 Fasorial)</h3>
                      <table className="mini">
                        <thead>
                          <tr><th>Método</th><th>ΔV%</th><th>t_acc</th><th>OK</th></tr>
                        </thead>
                        <tbody>
                          {selSafety.starting_scenarios.map((sc) => (
                            <tr key={sc.method}>
                              <td>{sc.method.replace(" (Y-Δ)", "")}</td>
                              <td>{fmt(sc.delta_v_exact_pct, 2)}%</td>
                              <td>{sc.est_accel_time_s ? `${fmt(sc.est_accel_time_s, 1)} s` : "trava"}</td>
                              <td>{sc.voltage_ok && sc.torque_ok ? "OK" : "NOK"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </>
                  )}
                </>
              )}
            </>
          )}
        </aside>
      </main>
    </div>
  );
}
