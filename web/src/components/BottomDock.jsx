import React from "react";

function fmt(val, dec = 2) {
  if (typeof val !== "number" || Number.isNaN(val)) return "—";
  return val.toFixed(dec).replace(".", ",");
}

function resolveStatusPill(status) {
  if (status === "atende") return { cls: "ok", text: "Atende" };
  if (status === "atende_sob_premissas")
    return { cls: "warn", text: "Premissas" };
  if (status === "nao_atende") return { cls: "fail", text: "Não atende" };
  if (status === "nao_verificado")
    return { cls: "neutral", text: "Não verif." };
  if (status === "indeterminado" || status === "indeterminado_tolerancia")
    return { cls: "indeterminate", text: "Indeterminado" };
  return { cls: "idle", text: "Pendente" };
}

export default function BottomDock({
  open,
  onToggleOpen,
  activeTab,
  onSelectTab,
  project,
  calcMap,
  safetyMap,
  error,
  historyLog,
  onInspectCircuit,
}) {
  const circuits = project?.circuits || [];
  const buses = project?.buses || [];
  const busMap = {};
  buses.forEach((b) => {
    busMap[b.id] = b;
  });

  const diagnosticItems = [];
  if (error) {
    diagnosticItems.push({
      key: "api-error",
      kind: "error",
      label: "Erro de execução / API",
      detail: error,
    });
  }
  circuits.forEach((c) => {
    const saf = safetyMap?.[c.id];
    const failingChecks = Object.entries(saf?.checks || {})
      .filter(([, v]) => v === false)
      .map(([k]) => k);
    if (saf?.status === "nao_atende" || failingChecks.length > 0) {
      diagnosticItems.push({
        key: `diag-${c.id}`,
        kind: "circuit",
        circuitId: c.id,
        label: `${c.name} (${c.id})`,
        detail:
          failingChecks.length > 0
            ? `Checks com falha: ${failingChecks.join(", ")}`
            : "Status normativo: não atende",
      });
    }
  });

  const pendingItems = circuits.filter((c) => {
    const cal = calcMap?.[c.id];
    const saf = safetyMap?.[c.id];
    const st = saf?.status || cal?.status;
    return (
      !cal ||
      !saf ||
      st === "nao_verificado" ||
      st === "atende_sob_premissas"
    );
  });

  const tabs = [
    { id: "diagnostics", label: "Diagnósticos", count: diagnosticItems.length },
    { id: "audit", label: "Auditoria" },
    { id: "history", label: "Histórico" },
    { id: "pending", label: "Pendências", count: pendingItems.length },
  ];

  return (
    <section className={`bottom-dock ${open ? "is-open" : ""}`} aria-label="Painel inferior de diagnósticos">
      <div className="dock-header">
        <div className="dock-tabs" role="tablist" aria-label="Seções do painel inferior">
          {tabs.map((tab) => {
            const isActive = open && activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                className={`dock-tab ${isActive ? "active" : ""}`}
                onClick={() => {
                  onSelectTab(tab.id);
                  if (!open) onToggleOpen();
                }}
              >
                <span>{tab.label}</span>
                {typeof tab.count === "number" && (
                  <span
                    className={`dock-badge ${
                      tab.id === "diagnostics" && tab.count > 0 ? "alert" : ""
                    }`}
                  >
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        <button
          type="button"
          className="dock-toggle-btn"
          onClick={onToggleOpen}
        >
          {open ? "▾ Recolher" : "▴ Expandir"}
        </button>
      </div>

      {open && (
        <div className="dock-body">
          {activeTab === "diagnostics" && (
            <div className="dock-list">
              {diagnosticItems.length === 0 ? (
                <div className="dock-empty">
                  Nenhum erro ou bloqueio crítico detectado na última execução.
                </div>
              ) : (
                diagnosticItems.map((item) => (
                  <div
                    key={item.key}
                    className={`dock-row ${item.kind === "error" ? "is-error" : ""}`}
                  >
                    <div className="dock-row-main">
                      <span className="dock-row-title">{item.label}</span>
                      <span className="dock-row-detail">{item.detail}</span>
                    </div>
                    {item.kind === "circuit" && (
                      <button
                        type="button"
                        className="row-btn"
                        onClick={() => onInspectCircuit(item.circuitId)}
                      >
                        Abrir
                      </button>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === "audit" && (
            <div className="cw-table-wrap">
              <table className="mini-table dock-table">
                <thead>
                  <tr>
                    <th>Circuito</th>
                    <th>Nível</th>
                    <th>Ib (A)</th>
                    <th>Seção (mm²)</th>
                    <th>ΔV (%)</th>
                    <th>Estado</th>
                    <th>Ação</th>
                  </tr>
                </thead>
                <tbody>
                  {circuits.length === 0 ? (
                    <tr>
                      <td colSpan="7" className="dock-empty">
                        Nenhum circuito carregado.
                      </td>
                    </tr>
                  ) : (
                    circuits.map((c) => {
                      const cal = calcMap?.[c.id];
                      const saf = safetyMap?.[c.id];
                      const bus = busMap[c.from_bus_id];
                      const level = bus?.level || c.level || "BT";
                      const pill = resolveStatusPill(saf?.status || cal?.status);
                      return (
                        <tr key={c.id}>
                          <td>
                            <strong>{c.name}</strong>
                            <div className="fact-meta">{c.id}</div>
                          </td>
                          <td>{level}</td>
                          <td>{fmt(cal?.design_current_a, 2)}</td>
                          <td>{cal?.summary?.selected_section_mm2 ?? "—"}</td>
                          <td>{fmt(cal?.summary?.dv_pct, 3)}</td>
                          <td>
                            <span className={`status-pill ${pill.cls}`}>
                              {pill.text}
                            </span>
                          </td>
                          <td>
                            <button
                              type="button"
                              className="row-btn"
                              onClick={() => onInspectCircuit(c.id)}
                            >
                              Abrir
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          )}

          {activeTab === "history" && (
            <div className="dock-list">
              {historyLog.length === 0 ? (
                <div className="dock-empty">
                  Nenhuma alteração registrada nesta sessão.
                </div>
              ) : (
                historyLog.map((entry) => (
                  <div key={entry.id} className="dock-row">
                    <div className="dock-row-main">
                      <span className="dock-row-title">
                        <span className="dock-time">{entry.time}</span>{" "}
                        <span className="explorer-bus-tag">{entry.type}</span>{" "}
                        {entry.message}
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === "pending" && (
            <div className="dock-list">
              {pendingItems.length === 0 ? (
                <div className="dock-empty">
                  Nenhuma pendência aberta neste projeto.
                </div>
              ) : (
                pendingItems.map((c) => {
                  const cal = calcMap?.[c.id];
                  const saf = safetyMap?.[c.id];
                  const st = saf?.status || cal?.status;
                  const pill = resolveStatusPill(st);
                  return (
                    <div key={c.id} className="dock-row">
                      <div className="dock-row-main">
                        <span className="dock-row-title">
                          {c.name} ({c.id})
                        </span>
                        <span className="dock-row-detail">
                          {!cal || !saf
                            ? "Aguardando resultado completo de recálculo/segurança"
                            : `Status: ${st}`}
                        </span>
                      </div>
                      <div className="row-actions">
                        <span className={`status-pill ${pill.cls}`}>
                          {pill.text}
                        </span>
                        <button
                          type="button"
                          className="row-btn"
                          onClick={() => onInspectCircuit(c.id)}
                        >
                          Abrir
                        </button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
