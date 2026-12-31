import React, { useEffect, useState } from "react";
import { slugEntityId } from "../utils/projectMutations.js";

const CIRCUIT_KINDS = [
  { value: "general", label: "Carga geral" },
  { value: "motor", label: "Motor trifásico" },
  { value: "feeder", label: "Alimentador" },
  { value: "lighting", label: "Iluminação" },
  { value: "socket", label: "Tomadas" },
];

export default function EntityEditorModal({
  modal,
  project,
  busy,
  error,
  onCancel,
  onSave,
}) {
  const mode = modal?.mode || "bus";
  const isEdit = Boolean(modal?.isEdit);
  const initial = modal?.initial || null;
  const buses = project?.buses || [];

  const [id, setId] = useState("");
  const [idTouched, setIdTouched] = useState(false);
  const [name, setName] = useState("");

  // Bus fields
  const [level, setLevel] = useState("BT");
  const [voltageKv, setVoltageKv] = useState("0.38");
  const [system, setSystem] = useState("3F");
  const [upstreamBusId, setUpstreamBusId] = useState("");
  const [diversityFactor, setDiversityFactor] = useState("1.0");
  const [notes, setNotes] = useState("");

  // Circuit fields
  const [fromBusId, setFromBusId] = useState("");
  const [kind, setKind] = useState("general");
  const [toBusId, setToBusId] = useState("");
  const [activePowerKw, setActivePowerKw] = useState("10");
  const [powerFactor, setPowerFactor] = useState("0.92");
  const [demandFactor, setDemandFactor] = useState("1.0");
  const [inductive, setInductive] = useState(true);
  const [lengthM, setLengthM] = useState("25");

  // MotorLoad fields (required by project_model.py when kind === "motor")
  const [motorPowerKw, setMotorPowerKw] = useState("7.5");
  const [motorEfficiency, setMotorEfficiency] = useState("0.90");
  const [motorPf, setMotorPf] = useState("0.85");
  const [motorIpIn, setMotorIpIn] = useState("6.5");
  const [motorCosStart, setMotorCosStart] = useState("0.30");
  const [motorSpeedRpm, setMotorSpeedRpm] = useState("1770");
  const [motorInertia, setMotorInertia] = useState("0.1");

  useEffect(() => {
    if (!modal) return;
    setIdTouched(isEdit);

    if (mode === "bus") {
      if (isEdit && initial) {
        setId(initial.id || "");
        setName(initial.name || "");
        setLevel(initial.level || "BT");
        setVoltageKv(String(initial.voltage_kv ?? 0.38));
        setSystem(initial.system || "3F");
        setUpstreamBusId(initial.upstream_bus_id || "");
        setDiversityFactor(String(initial.diversity_factor ?? 1.0));
        setNotes(initial.notes || "");
      } else {
        setId("");
        setName("");
        setLevel("BT");
        setVoltageKv("0.38");
        setSystem("3F");
        setUpstreamBusId(buses[0]?.id || "");
        setDiversityFactor("1.0");
        setNotes("");
      }
      return;
    }

    // Circuit mode
    if (isEdit && initial) {
      const cable = (project?.cables || []).find(
        (c) => c.id === initial.cable_id
      );
      const motor = (project?.motors || []).find(
        (m) => m.id === initial.motor_id
      );
      setId(initial.id || "");
      setName(initial.name || "");
      setFromBusId(initial.from_bus_id || buses[0]?.id || "");
      setKind(initial.kind || "general");
      setToBusId(initial.to_bus_id || "");
      setActivePowerKw(String(initial.active_power_kw ?? 0));
      setPowerFactor(String(initial.power_factor ?? 0.92));
      setDemandFactor(String(initial.demand_factor ?? 1.0));
      setInductive(initial.inductive !== false);
      setLengthM(String(cable?.length_m ?? 25));

      setMotorPowerKw(String(motor?.mechanical_power_kw ?? 7.5));
      setMotorEfficiency(String(motor?.efficiency ?? 0.9));
      setMotorPf(String(motor?.power_factor ?? 0.85));
      setMotorIpIn(String(motor?.ip_over_in ?? 6.5));
      setMotorCosStart(String(motor?.cos_phi_start ?? 0.3));
      setMotorSpeedRpm(String(motor?.rated_speed_rpm ?? 1770));
      setMotorInertia(String(motor?.inertia_kg_m2 ?? 0.1));
    } else {
      setId("");
      setName("");
      setFromBusId(modal.defaultBusId || buses[0]?.id || "");
      setKind("general");
      setToBusId("");
      setActivePowerKw("10");
      setPowerFactor("0.92");
      setDemandFactor("1.0");
      setInductive(true);
      setLengthM("25");

      setMotorPowerKw("7.5");
      setMotorEfficiency("0.90");
      setMotorPf("0.85");
      setMotorIpIn("6.5");
      setMotorCosStart("0.30");
      setMotorSpeedRpm("1770");
      setMotorInertia("0.1");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [modal]);

  function handleNameChange(value) {
    setName(value);
    if (!isEdit && !idTouched) {
      const existing =
        mode === "bus"
          ? (project?.buses || []).map((b) => b.id)
          : (project?.circuits || []).map((c) => c.id);
      setId(slugEntityId(mode === "bus" ? "BUS" : "CT", value, existing));
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    if (!name.trim() || !id.trim()) return;

    if (mode === "bus") {
      onSave({
        id: id.trim(),
        name: name.trim(),
        level,
        voltage_kv: Number(String(voltageKv).replace(",", ".")),
        system,
        upstream_bus_id: upstreamBusId || null,
        diversity_factor: Number(String(diversityFactor).replace(",", ".")),
        notes,
      });
      return;
    }

    onSave({
      id: id.trim(),
      name: name.trim(),
      from_bus_id: fromBusId,
      kind,
      to_bus_id: kind === "feeder" && toBusId ? toBusId : null,
      cable_id: isEdit ? initial?.cable_id || null : null,
      protection_id: isEdit ? initial?.protection_id || null : null,
      motor_id: isEdit ? initial?.motor_id || null : null,
      active_power_kw: Number(String(activePowerKw).replace(",", ".")),
      power_factor: Number(String(powerFactor).replace(",", ".")),
      demand_factor: Number(String(demandFactor).replace(",", ".")),
      inductive,
      length_m: Number(String(lengthM).replace(",", ".")),
      last_snapshot: isEdit ? initial?.last_snapshot || null : null,
      motor:
        kind === "motor"
          ? {
              name: name.trim(),
              mechanical_power_kw: Number(
                String(motorPowerKw).replace(",", ".")
              ),
              efficiency: Number(String(motorEfficiency).replace(",", ".")),
              power_factor: Number(String(motorPf).replace(",", ".")),
              ip_over_in: Number(String(motorIpIn).replace(",", ".")),
              cos_phi_start: Number(String(motorCosStart).replace(",", ".")),
              rated_speed_rpm: Number(String(motorSpeedRpm).replace(",", ".")),
              inertia_kg_m2: Number(String(motorInertia).replace(",", ".")),
            }
          : null,
    });
  }

  if (!modal) return null;

  const title =
    mode === "bus"
      ? isEdit
        ? "Editar barramento"
        : "Novo barramento"
      : isEdit
      ? "Editar circuito"
      : "Novo circuito";

  const upstreamOptions = buses.filter((b) => b.id !== id);
  const childBusOptions = buses.filter((b) => b.id !== fromBusId);

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="entity-modal-title"
      onClick={onCancel}
    >
      <form
        className="modal-card entity-modal"
        onClick={(e) => e.stopPropagation()}
        onSubmit={handleSubmit}
      >
        <h3 id="entity-modal-title" className="modal-title">
          {title}
        </h3>

        {error && (
          <div className="entity-error-box" role="alert">
            {error}
          </div>
        )}

        <div className="entity-form-grid">
          <label className="modal-field entity-span-2">
            <span className="modal-label">Nome</span>
            <input
              type="text"
              className="modal-input"
              value={name}
              onChange={(e) => handleNameChange(e.target.value)}
              placeholder={
                mode === "bus"
                  ? "Ex.: QGBT Galpão B"
                  : "Ex.: Iluminação Expedição"
              }
              autoFocus
              required
            />
          </label>

          <label className="modal-field">
            <span className="modal-label">ID</span>
            <input
              type="text"
              className="modal-input"
              value={id}
              onChange={(e) => {
                setIdTouched(true);
                setId(e.target.value);
              }}
              disabled={isEdit}
              placeholder={mode === "bus" ? "BUS-QGBT-B" : "CT-ILUM-01"}
              required
            />
          </label>

          {mode === "bus" ? (
            <>
              <label className="modal-field">
                <span className="modal-label">Nível</span>
                <select
                  className="modal-input"
                  value={level}
                  onChange={(e) => {
                    const nextLevel = e.target.value;
                    setLevel(nextLevel);
                    if (!isEdit) {
                      setVoltageKv(nextLevel === "MT" ? "13.8" : "0.38");
                    }
                  }}
                >
                  <option value="BT">BT</option>
                  <option value="MT">MT</option>
                </select>
              </label>

              <label className="modal-field">
                <span className="modal-label">Tensão de linha (kV)</span>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  className="modal-input"
                  value={voltageKv}
                  onChange={(e) => setVoltageKv(e.target.value)}
                  required
                />
              </label>

              <label className="modal-field">
                <span className="modal-label">Sistema</span>
                <select
                  className="modal-input"
                  value={system}
                  onChange={(e) => setSystem(e.target.value)}
                >
                  <option value="3F">3F (Trifásico)</option>
                  <option value="2F">2F (Bifásico)</option>
                  <option value="1F">1F (Monofásico)</option>
                </select>
              </label>

              <label className="modal-field">
                <span className="modal-label">Barramento a montante</span>
                <select
                  className="modal-input"
                  value={upstreamBusId}
                  onChange={(e) => setUpstreamBusId(e.target.value)}
                >
                  <option value="">Raiz (nenhum)</option>
                  {upstreamOptions.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name} ({b.id})
                    </option>
                  ))}
                </select>
              </label>

              <label className="modal-field">
                <span className="modal-label">Fator de diversidade</span>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max="1"
                  className="modal-input"
                  value={diversityFactor}
                  onChange={(e) => setDiversityFactor(e.target.value)}
                  required
                />
              </label>

              <label className="modal-field entity-span-2">
                <span className="modal-label">Notas</span>
                <input
                  type="text"
                  className="modal-input"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Opcional"
                />
              </label>
            </>
          ) : (
            <>
              <label className="modal-field">
                <span className="modal-label">Tipo</span>
                <select
                  className="modal-input"
                  value={kind}
                  onChange={(e) => setKind(e.target.value)}
                >
                  {CIRCUIT_KINDS.map((k) => (
                    <option key={k.value} value={k.value}>
                      {k.label}
                    </option>
                  ))}
                </select>
              </label>

              <label className="modal-field">
                <span className="modal-label">Barramento de origem</span>
                <select
                  className="modal-input"
                  value={fromBusId}
                  onChange={(e) => setFromBusId(e.target.value)}
                  required
                >
                  {buses.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name} ({b.level})
                    </option>
                  ))}
                </select>
              </label>

              {kind === "feeder" && (
                <label className="modal-field">
                  <span className="modal-label">Barramento filho</span>
                  <select
                    className="modal-input"
                    value={toBusId}
                    onChange={(e) => setToBusId(e.target.value)}
                  >
                    <option value="">Nenhum (carga terminal)</option>
                    {childBusOptions.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name} ({b.id})
                      </option>
                    ))}
                  </select>
                </label>
              )}

              <label className="modal-field">
                <span className="modal-label">Potência ativa (kW)</span>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  className="modal-input"
                  value={activePowerKw}
                  onChange={(e) => setActivePowerKw(e.target.value)}
                  required
                />
              </label>

              <label className="modal-field">
                <span className="modal-label">Fator de potência</span>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max="1"
                  className="modal-input"
                  value={powerFactor}
                  onChange={(e) => setPowerFactor(e.target.value)}
                  required
                />
              </label>

              <label className="modal-field">
                <span className="modal-label">Fator de demanda</span>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max="1"
                  className="modal-input"
                  value={demandFactor}
                  onChange={(e) => setDemandFactor(e.target.value)}
                  required
                />
              </label>

              <label className="modal-field">
                <span className="modal-label">Comprimento do cabo (m)</span>
                <input
                  type="number"
                  step="0.5"
                  min="0.5"
                  className="modal-input"
                  value={lengthM}
                  onChange={(e) => setLengthM(e.target.value)}
                  required
                />
              </label>

              <label className="entity-checkbox-row entity-span-2">
                <input
                  type="checkbox"
                  checked={inductive}
                  onChange={(e) => setInductive(e.target.checked)}
                />
                <span>Carga indutiva</span>
              </label>

              {kind === "motor" && (
                <>
                  <div className="entity-section-label entity-span-2">
                    Dados do motor (MotorLoad)
                  </div>
                  <label className="modal-field">
                    <span className="modal-label">Potência mecânica (kW)</span>
                    <input
                      type="number"
                      step="0.1"
                      min="0.1"
                      className="modal-input"
                      value={motorPowerKw}
                      onChange={(e) => setMotorPowerKw(e.target.value)}
                      required
                    />
                  </label>
                  <label className="modal-field">
                    <span className="modal-label">Rendimento (η)</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      max="1"
                      className="modal-input"
                      value={motorEfficiency}
                      onChange={(e) => setMotorEfficiency(e.target.value)}
                      required
                    />
                  </label>
                  <label className="modal-field">
                    <span className="modal-label">FP do motor</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      max="1"
                      className="modal-input"
                      value={motorPf}
                      onChange={(e) => setMotorPf(e.target.value)}
                      required
                    />
                  </label>
                  <label className="modal-field">
                    <span className="modal-label">Ip / In</span>
                    <input
                      type="number"
                      step="0.1"
                      min="0.1"
                      className="modal-input"
                      value={motorIpIn}
                      onChange={(e) => setMotorIpIn(e.target.value)}
                      required
                    />
                  </label>
                  <label className="modal-field">
                    <span className="modal-label">cos φ partida</span>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      max="1"
                      className="modal-input"
                      value={motorCosStart}
                      onChange={(e) => setMotorCosStart(e.target.value)}
                      required
                    />
                  </label>
                  <label className="modal-field">
                    <span className="modal-label">Rotação nominal (rpm)</span>
                    <input
                      type="number"
                      step="1"
                      min="1"
                      className="modal-input"
                      value={motorSpeedRpm}
                      onChange={(e) => setMotorSpeedRpm(e.target.value)}
                      required
                    />
                  </label>
                </>
              )}
            </>
          )}
        </div>

        <div className="modal-actions">
          <button type="button" className="btn-ghost" onClick={onCancel}>
            Cancelar
          </button>
          <button
            type="submit"
            className="btn-lime"
            disabled={busy || !name.trim() || !id.trim()}
          >
            {busy ? "Validando…" : isEdit ? "Salvar alterações" : "Criar"}
          </button>
        </div>
      </form>
    </div>
  );
}
