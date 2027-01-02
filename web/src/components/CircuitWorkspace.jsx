import React, { useEffect, useState } from "react";
import { statusPillInfo } from "../utils/status.js";

const BT_MODULES = [
  { id: "1.1", label: "1.1 Condutor" },
  { id: "1.2", label: "1.2 Queda de tensão" },
  { id: "1.3", label: "1.3 Partida" },
  { id: "1.4", label: "1.4 Proteção" },
];

const MT_MODULES = [
  { id: "2.1", label: "2.1 Condutor MT" },
  { id: "2.2", label: "2.2 Queda de tensão MT" },
  { id: "2.3", label: "2.3 Proteção 50/51 & CC" },
];

const SUBTABS = [
  { id: "results", label: "Resultados" },
  { id: "audit", label: "Auditoria e relatório" },
  { id: "guide", label: "Como funciona?" },
];

const MODULE_GUIDES = {
  "1.1":
    "Dimensiona a seção mínima pelo critério de ampacidade da NBR 5410, aplicando os fatores de correção de temperatura (FT) e agrupamento (FA) sobre a corrente de projeto (Ib).",
  "1.2":
    "Calcula a queda de tensão fasorial (ΔV%) ao longo do circuito e determina o comprimento máximo admissível (L máx) dentro do limite normativo configurado.",
  "1.3":
    "Compara cenários fasoriais de partida de motor (Direta, Estrela-Triângulo e Soft-Starter), verificando afundamento de tensão e tempo preliminar de aceleração (t_acc).",
  "1.4":
    "Verifica a coordenação entre corrente de projeto, ajuste do dispositivo e capacidade do condutor (Ib <= Ir <= Iz), além de capacidade de interrupção (Icu) e suportabilidade térmica de curto-circuito adiabático.",
  "2.1":
    "Dimensiona o condutor de média tensão segundo critérios da NBR 14039, considerando corrente de projeto, nível de tensão e condições de instalação.",
  "2.2":
    "Avalia a queda de tensão em regime permanente e em condições de partida na rede de média tensão.",
  "2.3":
    "Analisa proteção 50/51, sensibilidade e verificação térmica adiabática dos condutores fase/PE em média tensão.",
};

function fmt(val, dec = 2) {
  if (typeof val !== "number" || Number.isNaN(val)) return "—";
  return val.toFixed(dec).replace(".", ",");
}

export default function CircuitWorkspace({
  circuit,
  circuitLengthM = null,
  parentBus,
  calcReport,
  safetyReport,
  editingLength,
  onChangeLength,
  onApplyLength,
  busy,
  apiOk,
  onClose,
  onEditCircuit,
  onDeleteCircuit,
}) {
  const level = parentBus?.level || circuit?.level || "BT";
  const modules = level === "MT" ? MT_MODULES : BT_MODULES;

  const [activeModule, setActiveModule] = useState(modules[0].id);
  const [activeSubtab, setActiveSubtab] = useState("results");

  useEffect(() => {
    setActiveModule(level === "MT" ? "2.1" : "1.1");
    setActiveSubtab("results");
  }, [circuit?.id, level]);

  if (!circuit) return null;

  const rawEditing = String(editingLength ?? "").trim();
  const parsedEditing =
    rawEditing === "" ? NaN : Number(rawEditing.replace(",", "."));
  const hasCircuitLength =
    typeof circuitLengthM === "number" && Number.isFinite(circuitLengthM);
  const isLengthDirty =
    rawEditing !== "" &&
    Number.isFinite(parsedEditing) &&
    hasCircuitLength &&
    parsedEditing !== circuitLengthM;

  const effectiveStatus = safetyReport?.status || calcReport?.status;
  const statusBadge = statusPillInfo(effectiveStatus);

  const checksEntries = Object.entries(safetyReport?.checks || {});
  const summaryEntries = Object.entries(calcReport?.summary || {});
  const startingScenarios = safetyReport?.starting_scenarios || [];
  const isMotor =
    circuit.kind === "motor" || startingScenarios.length > 0;

  const dirtyModules =
    level === "MT" ? new Set(["2.2", "2.3"]) : new Set(["1.2", "1.4"]);

  function renderResults() {
    return (
      <div className="cw-section">
        <div className="inline-editor cw-inline-editor">
          <label>
            Comprimento (m)
            <input
              type="number"
              step="0.5"
              min="0.5"
              value={editingLength}
              onChange={(e) => onChangeLength(e.target.value)}
            />
          </label>
          <button
            type="button"
            className="btn-dark"
            disabled={!apiOk || busy}
            onClick={onApplyLength}
          >
            {busy ? "Calculando…" : "Aplicar & recalcular"}
          </button>
        </div>

        {(activeModule === "1.1" || activeModule === "2.1") && (
          <div className="inspector-grid">
            <div className="kv-card">
              <div className="kv-label">Corrente de projeto (Ib)</div>
              <div className="kv-value">
                {fmt(calcReport?.design_current_a, 2)} A
              </div>
            </div>
            <div className="kv-card">
              <div className="kv-label">Seção sugerida</div>
              <div className="kv-value">
                {calcReport?.summary?.selected_section_mm2 ?? "—"} mm²
              </div>
            </div>
            <div className="kv-card">
              <div className="kv-label">Status do recálculo</div>
              <div className="kv-value">
                {calcReport?.recalculated === false
                  ? "Em cache"
                  : calcReport
                  ? "Recalculado"
                  : "Aguardando"}
              </div>
            </div>
          </div>
        )}

        {(activeModule === "1.2" || activeModule === "2.2") && (
          <div className="inspector-grid">
            <div className="kv-card">
              <div className="kv-label">Queda de tensão (ΔV%)</div>
              <div className="kv-value">
                {fmt(calcReport?.summary?.dv_pct, 4)}%
              </div>
            </div>
            <div className="kv-card">
              <div className="kv-label">Comprimento máximo (L máx)</div>
              <div className="kv-value">
                {fmt(calcReport?.summary?.l_max_m, 1)} m
              </div>
            </div>
            <div className="kv-card">
              <div className="kv-label">Comprimento atual</div>
              <div className="kv-value">{fmt(circuitLengthM, 1)} m</div>
            </div>
          </div>
        )}

        {activeModule === "1.3" &&
          (!isMotor ? (
            <div className="cw-empty-box">
              Não aplicável a este tipo de circuito.
            </div>
          ) : startingScenarios.length === 0 ? (
            <div className="cw-empty-box">
              Não há cenários de partida disponíveis para este circuito.
            </div>
          ) : (
            <div className="cw-table-wrap">
              <table className="mini-table">
                <thead>
                  <tr>
                    <th>Método</th>
                    <th>ΔV Fasorial</th>
                    <th>t_acc</th>
                    <th>Resultado</th>
                  </tr>
                </thead>
                <tbody>
                  {startingScenarios.map((sc) => (
                    <tr key={sc.method}>
                      <td>{sc.method}</td>
                      <td>{fmt(sc.delta_v_exact_pct, 2)}%</td>
                      <td>
                        {sc.est_accel_time_s
                          ? `${fmt(sc.est_accel_time_s, 1)} s`
                          : "trava"}
                      </td>
                      <td>
                        {sc.voltage_ok && sc.torque_ok ? "OK" : "Revisar"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}

        {(activeModule === "1.4" || activeModule === "2.3") && (
          <div className="cw-checks-wrap">
            <div className="cw-checks-summary">
              <span>Resumo da varredura (M16):</span>
              <span className={`status-pill ${statusBadge.cls}`}>
                {safetyReport?.status || "aguardando varredura"}
              </span>
            </div>
            {checksEntries.length === 0 ? (
              <div className="cw-empty-box">
                Nenhuma verificação de proteção retornada para este circuito.
              </div>
            ) : (
              <div className="cw-check-list">
                {checksEntries.map(([key, val]) => {
                  const pill =
                    val === true
                      ? { cls: "ok", text: "OK" }
                      : val === false
                      ? { cls: "fail", text: "Revisar" }
                      : { cls: "neutral", text: String(val ?? "—") };
                  return (
                    <div key={key} className="cw-check-row">
                      <span className="cw-check-key">{key}</span>
                      <span className={`status-pill ${pill.cls}`}>
                        {pill.text}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>
    );
  }

  function renderAudit() {
    const rows = [
      ...summaryEntries.map(([key, val]) => ({
        key: `m15-${key}`,
        check: key,
        value: typeof val === "number" ? fmt(val, 4) : String(val ?? "—"),
        origin: "M15 cascade",
        detail: "Métrica agregada de dimensionamento",
      })),
      ...checksEntries.map(([key, val]) => ({
        key: `m16-${key}`,
        check: key,
        value:
          val === true ? "true (OK)" : val === false ? "false (Revisar)" : String(val ?? "—"),
        origin: "M16 safety",
        detail: "Verificação booleana / estado bruto",
      })),
    ];

    return (
      <div className="cw-section">
        <div className="cw-table-wrap">
          <table className="mini-table cw-audit-table">
            <thead>
              <tr>
                <th>Verificação</th>
                <th>Valor / Estado</th>
                <th>Origem</th>
                <th>Detalhamento</th>
              </tr>
            </thead>
            <tbody>
              {rows.length === 0 ? (
                <tr>
                  <td colSpan="4" className="empty-state">
                    Nenhum dado de auditoria disponível para este circuito.
                  </td>
                </tr>
              ) : (
                rows.map((row) => (
                  <tr key={row.key}>
                    <td>
                      <strong>{row.check}</strong>
                    </td>
                    <td>{row.value}</td>
                    <td>{row.origin}</td>
                    <td>{row.detail}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <div className="cw-audit-note">
          Cláusulas exatas, premissas por item e motivo textual completo serão
          expandidos pelos endpoints de auditoria do <strong>M19a / M19b</strong>.
        </div>
      </div>
    );
  }

  function renderGuide() {
    return (
      <div className="cw-guide-box">
        <div className="cw-guide-title">
          Módulo {activeModule} · {level === "MT" ? "NBR 14039" : "NBR 5410"}
        </div>
        <p>{MODULE_GUIDES[activeModule]}</p>
      </div>
    );
  }

  return (
    <section className="cw-card" aria-label={`Workspace do circuito ${circuit.name}`}>
      <header className="cw-header">
        <div className="cw-title-block">
          <div className="cw-title-row">
            <h3 className="cw-title">{circuit.name}</h3>
            <span className="explorer-bus-tag">{level}</span>
            <span className={`status-pill ${statusBadge.cls}`}>
              {statusBadge.text}
            </span>
            {isLengthDirty && (
              <span className="cw-dirty-badge">Desatualizado</span>
            )}
          </div>
          <div className="fact-meta">
            {circuit.id}
            {parentBus ? ` · Origem: ${parentBus.name}` : ""}
          </div>
        </div>
        <div className="cw-header-actions">
          <button
            type="button"
            className="row-btn"
            onClick={() => onEditCircuit?.(circuit)}
          >
            Editar circuito
          </button>
          <button
            type="button"
            className="row-btn danger"
            onClick={() => onDeleteCircuit?.(circuit.id)}
          >
            Excluir
          </button>
          <button type="button" className="row-btn" onClick={onClose}>
            Fechar
          </button>
        </div>
      </header>

      {isLengthDirty && (
        <div className="cw-dirty-banner">
          Alteração pendente em <code>length_m</code> ({fmt(circuitLengthM, 1)}{" "}
          m → {fmt(parsedEditing, 1)} m). Clique em{" "}
          <strong>Aplicar &amp; recalcular</strong> para atualizar os
          resultados.
        </div>
      )}

      {/* Abas contextuais BT 1.1-1.4 / MT 2.1-2.3 */}
      <div className="cw-module-tabs" role="tablist" aria-label="Módulos">
        {modules.map((mod) => {
          const isActive = activeModule === mod.id;
          const showDot = isLengthDirty && dirtyModules.has(mod.id);
          return (
            <button
              key={mod.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              className={`cw-module-tab ${isActive ? "active" : ""}`}
              onClick={() => setActiveModule(mod.id)}
            >
              <span>{mod.label}</span>
              {showDot && (
                <span
                  className="cw-dirty-dot"
                  title="Alteração pendente em length_m"
                />
              )}
            </button>
          );
        })}
      </div>

      {/* 3 sub-abas padrão */}
      <div className="cw-subtabs" role="tablist" aria-label="Visualização">
        {SUBTABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeSubtab === tab.id}
            className={`cw-subtab ${activeSubtab === tab.id ? "active" : ""}`}
            onClick={() => setActiveSubtab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="cw-body">
        {activeSubtab === "results" && renderResults()}
        {activeSubtab === "audit" && renderAudit()}
        {activeSubtab === "guide" && renderGuide()}
      </div>
    </section>
  );
}
