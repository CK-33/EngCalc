import React, { useEffect, useMemo, useState } from "react";
import { computeInputDiff, computeResultDiff } from "../utils/scenarioDiff.js";

function fmt(val, dec = 2) {
  if (typeof val !== "number" || Number.isNaN(val)) return "—";
  return val.toFixed(dec).replace(".", ",");
}

function fmtSigned(val, dec = 4) {
  if (typeof val !== "number" || Number.isNaN(val)) return "—";
  const sign = val > 0 ? "+" : "";
  return `${sign}${val.toFixed(dec).replace(".", ",")}`;
}

function statusPillInfo(status) {
  if (status === "atende") return { cls: "ok", text: "Atende" };
  if (status === "atende_sob_premissas")
    return { cls: "warn", text: "Premissas" };
  if (status === "nao_atende") return { cls: "fail", text: "Não atende" };
  if (status === "indeterminado" || status === "indeterminado_tolerancia")
    return { cls: "info", text: "Indeterminado" };
  return { cls: "warn", text: "Não verificado" };
}

export default function ScenariosView({
  baseProject,
  baseCalcMap,
  baseSafetyMap,
  scenarios,
  selectedScenarioId,
  apiOk,
  onSelectScenario,
  onCreateScenario,
  onUpdateScenarioCircuit,
  onRecalculateScenario,
  onPromoteScenario,
  onDeleteScenario,
  onBack,
}) {
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");

  const [editOpen, setEditOpen] = useState(false);
  const [editCircuitId, setEditCircuitId] = useState("");
  const [editLength, setEditLength] = useState("");
  const [editPowerKw, setEditPowerKw] = useState("");
  const [editPf, setEditPf] = useState("");

  const [scenBusy, setScenBusy] = useState(false);
  const [scenError, setScenError] = useState("");

  const selected = useMemo(
    () => scenarios.find((s) => s.id === selectedScenarioId) || scenarios[0] || null,
    [scenarios, selectedScenarioId]
  );

  const selectedCircuits = selected?.projectData?.circuits || [];

  useEffect(() => {
    if (!editOpen || !selected) return;
    const c =
      selectedCircuits.find((item) => item.id === editCircuitId) ||
      selectedCircuits[0] ||
      null;
    if (!c) {
      setEditCircuitId("");
      setEditLength("");
      setEditPowerKw("");
      setEditPf("");
      return;
    }
    if (c.id !== editCircuitId) {
      setEditCircuitId(c.id);
    }
    const cable = (selected.projectData?.cables || []).find(
      (cb) => cb.id === c.cable_id
    );
    setEditLength(String(cable?.length_m ?? c.length_m ?? ""));
    setEditPowerKw(String(c.active_power_kw ?? ""));
    setEditPf(String(c.power_factor ?? ""));
  }, [editOpen, editCircuitId, selected]);

  const inputDiff = useMemo(
    () =>
      selected ? computeInputDiff(baseProject, selected.projectData) : [],
    [baseProject, selected]
  );

  const resultDiff = useMemo(
    () =>
      selected
        ? computeResultDiff(
            baseProject,
            selected.projectData,
            baseCalcMap,
            baseSafetyMap,
            selected.calcMap,
            selected.safetyMap
          )
        : [],
    [baseProject, selected, baseCalcMap, baseSafetyMap]
  );

  function handleCreateSubmit(e) {
    e.preventDefault();
    if (!newName.trim() || !baseProject) return;
    onCreateScenario(newName.trim(), newDesc.trim());
    setNewName("");
    setNewDesc("");
    setCreateOpen(false);
  }

  function handleSelectEditCircuit(cid) {
    setEditCircuitId(cid);
    const c = selectedCircuits.find((item) => item.id === cid);
    if (!c || !selected) return;
    const cable = (selected.projectData?.cables || []).find(
      (cb) => cb.id === c.cable_id
    );
    setEditLength(String(cable?.length_m ?? c.length_m ?? ""));
    setEditPowerKw(String(c.active_power_kw ?? ""));
    setEditPf(String(c.power_factor ?? ""));
  }

  function handleApplyCircuitEdit(e) {
    e.preventDefault();
    if (!selected || !editCircuitId) return;
    const patch = {};
    const parsedLen = Number(String(editLength).replace(",", "."));
    const parsedKw = Number(String(editPowerKw).replace(",", "."));
    const parsedPf = Number(String(editPf).replace(",", "."));
    if (Number.isFinite(parsedLen) && parsedLen > 0) patch.length_m = parsedLen;
    if (Number.isFinite(parsedKw) && parsedKw >= 0) patch.active_power_kw = parsedKw;
    if (Number.isFinite(parsedPf) && parsedPf > 0 && parsedPf <= 1) patch.power_factor = parsedPf;
    onUpdateScenarioCircuit(selected.id, editCircuitId, patch);
    setEditOpen(false);
  }

  async function handleRecalc() {
    if (!selected) return;
    setScenBusy(true);
    setScenError("");
    try {
      await onRecalculateScenario(selected);
    } catch (err) {
      setScenError(String(err?.message || err));
    } finally {
      setScenBusy(false);
    }
  }

  function handlePromote() {
    if (!selected) return;
    const ok = window.confirm(
      `Promover o cenário "${selected.name}" para o projeto principal?\n\nOs dados atuais do projeto principal serão substituídos por este cenário.`
    );
    if (!ok) return;
    onPromoteScenario(selected);
  }

  function handleDelete() {
    if (!selected) return;
    const ok = window.confirm(`Excluir o cenário "${selected.name}"?`);
    if (!ok) return;
    onDeleteScenario(selected.id);
  }

  return (
    <section className="scenarios-view" aria-label="Cenários e alternativas">
      <div className="scenarios-header">
        <div>
          <h2 className="scenarios-title">Cenários e alternativas</h2>
          <p className="scenarios-subtitle">
            Compare alterações sem modificar o projeto principal
          </p>
        </div>
        <div className="scenarios-header-actions">
          <button type="button" className="row-btn" onClick={onBack}>
            Voltar para Visão geral
          </button>
          <button
            type="button"
            className="btn-lime"
            disabled={!baseProject}
            onClick={() => setCreateOpen((v) => !v)}
          >
            + Novo cenário
          </button>
        </div>
      </div>

      {createOpen && (
        <form className="scenarios-create-card" onSubmit={handleCreateSubmit}>
          <div className="scenarios-create-grid">
            <label className="scenarios-field">
              <span>Nome do cenário</span>
              <input
                type="text"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Ex.: Alternativa cabo mais curto"
                required
              />
            </label>
            <label className="scenarios-field">
              <span>Descrição / hipótese (opcional)</span>
              <input
                type="text"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
                placeholder="Ex.: Ajuste CCM-01 para reduzir ΔV%"
              />
            </label>
          </div>
          <div className="scenarios-create-actions">
            <button
              type="button"
              className="btn-ghost"
              onClick={() => setCreateOpen(false)}
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="btn-lime"
              disabled={!newName.trim()}
            >
              Criar a partir do projeto atual
            </button>
          </div>
        </form>
      )}

      {scenError && <div className="banner-error">{scenError}</div>}

      {scenarios.length === 0 ? (
        <div className="scenarios-empty">
          <strong>Nenhum cenário salvo para este projeto.</strong>
          <p>
            Clique em <strong>+ Novo cenário</strong> para clonar o projeto atual
            e testar alterações sem risco.
          </p>
        </div>
      ) : (
        <div className="scenarios-layout">
          <aside className="scenarios-list" aria-label="Lista de cenários">
            {scenarios.map((scen) => {
              const isSelected = selected?.id === scen.id;
              const pill = statusPillInfo(scen.overallStatus);
              const diffCount = computeInputDiff(
                baseProject,
                scen.projectData
              ).length;
              return (
                <button
                  key={scen.id}
                  type="button"
                  className={`scenarios-list-item ${
                    isSelected ? "active" : ""
                  }`}
                  onClick={() => {
                    onSelectScenario(scen.id);
                    setEditOpen(false);
                    setScenError("");
                  }}
                >
                  <div className="scenarios-item-top">
                    <span className="scenarios-item-name">{scen.name}</span>
                    <span className={`status-pill ${pill.cls}`}>
                      {pill.text}
                    </span>
                  </div>
                  {scen.description && (
                    <div className="scenarios-item-desc">
                      {scen.description}
                    </div>
                  )}
                  <div className="scenarios-item-meta">
                    {diffCount === 0
                      ? "Sem alterações"
                      : `${diffCount} ${
                          diffCount === 1 ? "alteração" : "alterações"
                        }`}
                    {scen.lastRunAt ? ` · calc. ${scen.lastRunAt}` : ""}
                  </div>
                </button>
              );
            })}
          </aside>

          {selected && (
            <div className="scenarios-detail">
              <div className="scenarios-detail-header">
                <div>
                  <h3>{selected.name}</h3>
                  {selected.description && (
                    <p className="scenarios-detail-desc">
                      {selected.description}
                    </p>
                  )}
                </div>
                <div className="scenarios-actions">
                  <button
                    type="button"
                    className="btn-lime"
                    disabled={!apiOk || scenBusy}
                    onClick={handleRecalc}
                  >
                    {scenBusy ? "Calculando…" : "Recalcular cenário"}
                  </button>
                  <button
                    type="button"
                    className="row-btn"
                    disabled={selectedCircuits.length === 0}
                    onClick={() => setEditOpen((v) => !v)}
                  >
                    Editar circuito no cenário
                  </button>
                  <button
                    type="button"
                    className="row-btn scenarios-promote-btn"
                    onClick={handlePromote}
                  >
                    Promover para projeto principal
                  </button>
                  <button
                    type="button"
                    className="row-btn danger"
                    onClick={handleDelete}
                  >
                    Excluir
                  </button>
                </div>
              </div>

              {editOpen && selectedCircuits.length > 0 && (
                <form
                  className="scenarios-edit-card"
                  onSubmit={handleApplyCircuitEdit}
                >
                  <div className="scenarios-edit-grid">
                    <label className="scenarios-field">
                      <span>Circuito (no clone)</span>
                      <select
                        value={editCircuitId}
                        onChange={(e) => handleSelectEditCircuit(e.target.value)}
                      >
                        {selectedCircuits.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name} ({c.id})
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="scenarios-field">
                      <span>Comprimento (m)</span>
                      <input
                        type="number"
                        step="0.1"
                        min="0.1"
                        value={editLength}
                        onChange={(e) => setEditLength(e.target.value)}
                      />
                    </label>
                    <label className="scenarios-field">
                      <span>Potência ativa (kW)</span>
                      <input
                        type="number"
                        step="0.1"
                        min="0"
                        value={editPowerKw}
                        onChange={(e) => setEditPowerKw(e.target.value)}
                      />
                    </label>
                    <label className="scenarios-field">
                      <span>Fator de potência</span>
                      <input
                        type="number"
                        step="0.01"
                        min="0.1"
                        max="1"
                        value={editPf}
                        onChange={(e) => setEditPf(e.target.value)}
                      />
                    </label>
                  </div>
                  <div className="scenarios-create-actions">
                    <button
                      type="button"
                      className="btn-ghost"
                      onClick={() => setEditOpen(false)}
                    >
                      Cancelar
                    </button>
                    <button type="submit" className="btn-lime">
                      Aplicar no cenário
                    </button>
                  </div>
                </form>
              )}

              <div className="scenarios-section">
                <h4>Alterações de entrada vs. base</h4>
                {inputDiff.length === 0 ? (
                  <p className="scenarios-identical">
                    Idêntico ao projeto principal até o momento.
                  </p>
                ) : (
                  <div className="scenarios-table-wrap">
                    <table className="mini-table scenarios-table">
                      <thead>
                        <tr>
                          <th>Entidade</th>
                          <th>Campo</th>
                          <th>Base</th>
                          <th>Cenário</th>
                        </tr>
                      </thead>
                      <tbody>
                        {inputDiff.map((d, idx) => (
                          <tr key={`${d.entityId}-${d.field}-${idx}`}>
                            <td>
                              <strong>{d.entityName}</strong>
                              <div className="fact-meta">
                                {d.entityType} · {d.entityId}
                              </div>
                            </td>
                            <td>{d.field}</td>
                            <td>{String(d.baseValue)}</td>
                            <td className="scenarios-cell-changed">
                              {String(d.scenarioValue)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="scenarios-section">
                <h4>Comparação lado a lado de resultados</h4>
                {resultDiff.length === 0 ? (
                  <p className="scenarios-identical">
                    Nenhum circuito disponível para comparação.
                  </p>
                ) : (
                  <div className="scenarios-table-wrap">
                    <table className="mini-table scenarios-table">
                      <thead>
                        <tr>
                          <th>Circuito</th>
                          <th>Seção (mm²)</th>
                          <th>Ib (A)</th>
                          <th>ΔV% Base</th>
                          <th>ΔV% Cenário</th>
                          <th>Δ (p.p.)</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {resultDiff.map((row) => {
                          const sPill = statusPillInfo(row.scenStatus);
                          const sectionChanged =
                            row.baseSection !== row.scenSection &&
                            (row.baseSection !== null ||
                              row.scenSection !== null);
                          const dvChanged =
                            row.dvDeltaPp !== null &&
                            Math.abs(row.dvDeltaPp) >= 1e-6;
                          return (
                            <tr
                              key={row.circuitId}
                              className={row.changed ? "scenarios-row-changed" : ""}
                            >
                              <td>
                                <strong>{row.name}</strong>
                                <div className="fact-meta">{row.circuitId}</div>
                              </td>
                              <td
                                className={
                                  sectionChanged ? "scenarios-cell-changed" : ""
                                }
                              >
                                {row.baseSection ?? "—"} →{" "}
                                {row.scenSection ?? "—"}
                              </td>
                              <td>
                                {fmt(row.baseIb, 2)} → {fmt(row.scenIb, 2)}
                              </td>
                              <td>{fmt(row.baseDvPct, 4)}</td>
                              <td
                                className={
                                  dvChanged ? "scenarios-cell-changed" : ""
                                }
                              >
                                {fmt(row.scenDvPct, 4)}
                              </td>
                              <td
                                className={
                                  dvChanged ? "scenarios-cell-changed" : ""
                                }
                              >
                                {fmtSigned(row.dvDeltaPp, 4)}
                              </td>
                              <td>
                                <span className={`status-pill ${sPill.cls}`}>
                                  {sPill.text}
                                </span>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
