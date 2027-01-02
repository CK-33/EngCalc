/**
 * Pure mutation helpers for `engcalc.project.v1` entities (M20b).
 *
 * Every function returns a brand-new object (or `{ error }`) without mutating
 * the incoming `project`. All field names match `engcalc/project_model.py` verbatim.
 */

function deepClone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

export function slugEntityId(prefix, rawName, existingIds = []) {
  const base = String(rawName || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toUpperCase()
    .replace(/[^A-Z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 18);
  const candidateBase = base ? `${prefix}-${base}` : `${prefix}-01`;
  const used = new Set(existingIds);
  if (!used.has(candidateBase)) return candidateBase;
  let idx = 2;
  while (used.has(`${candidateBase}-${idx}`)) {
    idx += 1;
  }
  return `${candidateBase}-${idx}`;
}

export function addOrUpdateBus(project, busData, isEdit = false) {
  const next = deepClone(project);
  next.buses = Array.isArray(next.buses) ? next.buses : [];

  const busRecord = {
    id: String(busData.id || "").trim(),
    name: String(busData.name || "").trim(),
    voltage_kv: Number(busData.voltage_kv),
    level: busData.level === "MT" ? "MT" : "BT",
    system:
      busData.system === "1F" || busData.system === "2F"
        ? busData.system
        : "3F",
    upstream_bus_id: busData.upstream_bus_id ? busData.upstream_bus_id : null,
    diversity_factor:
      busData.diversity_factor !== "" &&
      busData.diversity_factor !== null &&
      busData.diversity_factor !== undefined
        ? Number(busData.diversity_factor)
        : 1.0,
    notes: String(busData.notes || ""),
  };

  if (isEdit) {
    const idx = next.buses.findIndex((b) => b.id === busRecord.id);
    if (idx === -1) {
      return { error: `Barramento '${busRecord.id}' não encontrado.` };
    }
    next.buses[idx] = { ...next.buses[idx], ...busRecord };
  } else {
    if (next.buses.some((b) => b.id === busRecord.id)) {
      return { error: `Já existe um barramento com o ID '${busRecord.id}'.` };
    }
    next.buses.push(busRecord);
  }

  return { project: next, bus: busRecord };
}

export function deleteBus(project, busId) {
  const buses = project?.buses || [];
  const circuits = project?.circuits || [];

  if (buses.length <= 1) {
    return {
      error:
        "Não é possível excluir o único barramento do projeto. Mantenha pelo menos 1 barramento.",
    };
  }

  const target = buses.find((b) => b.id === busId);
  if (!target) {
    return { error: `Barramento '${busId}' não encontrado.` };
  }

  const dependentCircuits = circuits.filter(
    (c) => c.from_bus_id === busId || c.to_bus_id === busId
  );
  if (dependentCircuits.length > 0) {
    const names = dependentCircuits.map((c) => c.id).join(", ");
    return {
      error: `Não é possível excluir '${target.name}': existem circuitos vinculados (${names}). Remova ou mova esses circuitos antes.`,
    };
  }

  const childBuses = buses.filter((b) => b.upstream_bus_id === busId);
  if (childBuses.length > 0) {
    const names = childBuses.map((b) => b.name || b.id).join(", ");
    return {
      error: `Não é possível excluir '${target.name}': existem barramentos filhos apontando para ele (${names}).`,
    };
  }

  const next = deepClone(project);
  next.buses = (next.buses || []).filter((b) => b.id !== busId);
  return { project: next };
}

export function addOrUpdateCircuit(project, circuitData, isEdit = false) {
  const next = deepClone(project);
  next.circuits = Array.isArray(next.circuits) ? next.circuits : [];
  next.cables = Array.isArray(next.cables) ? next.cables : [];
  next.protections = Array.isArray(next.protections) ? next.protections : [];
  next.motors = Array.isArray(next.motors) ? next.motors : [];

  const id = String(circuitData.id || "").trim();
  const kind = circuitData.kind || "general";
  const lengthM = Number(circuitData.length_m);
  const hasValidLength = Number.isFinite(lengthM) && lengthM > 0;

  let cableId = circuitData.cable_id || null;
  let motorId = circuitData.motor_id || null;
  let protectionId = circuitData.protection_id || null;

  // Associate or update Cable record when user provides a length
  if (hasValidLength) {
    if (cableId) {
      const cIdx = next.cables.findIndex((c) => c.id === cableId);
      if (cIdx >= 0) {
        next.cables[cIdx] = {
          ...next.cables[cIdx],
          length_m: lengthM,
        };
      }
    } else {
      const newCableId = slugEntityId(
        "CB",
        id,
        next.cables.map((c) => c.id)
      );
      const fromBus = (next.buses || []).find(
        (b) => b.id === circuitData.from_bus_id
      );
      const isMt = fromBus?.level === "MT";
      next.cables.push({
        id: newCableId,
        name: `Cabo ${circuitData.name || id}`,
        material: "Cu",
        insulation: isMt ? "XLPE" : "PVC",
        section_mm2: isMt ? 35.0 : 4.0,
        length_m: lengthM,
        r_ohm_km: isMt ? 0.668 : 5.52,
        x_ohm_km: isMt ? 0.145 : 0.105,
        method: isMt ? "D" : "B1",
        ambient_temp_c: isMt ? 20.0 : 30.0,
        grouping_factor: 1.0,
        soil_resistivity_k_m_w: isMt ? 2.5 : null,
      });
      cableId = newCableId;
    }
  }

  // MotorLoad record is required by project_model.py when kind === "motor"
  if (kind === "motor") {
    const motorPayload = circuitData.motor || {};
    const mechKw = Number(
      motorPayload.mechanical_power_kw ?? circuitData.active_power_kw ?? 7.5
    );
    const efficiency = Number(motorPayload.efficiency ?? 0.9);
    const motorPf = Number(
      motorPayload.power_factor ?? circuitData.power_factor ?? 0.85
    );
    const ipOverIn = Number(motorPayload.ip_over_in ?? 6.5);
    const cosPhiStart = Number(motorPayload.cos_phi_start ?? 0.3);
    const ratedSpeed = Number(motorPayload.rated_speed_rpm ?? 1770.0);
    const inertia = Number(motorPayload.inertia_kg_m2 ?? 0.1);

    if (motorId) {
      const mIdx = next.motors.findIndex((m) => m.id === motorId);
      if (mIdx >= 0) {
        next.motors[mIdx] = {
          ...next.motors[mIdx],
          name: motorPayload.name || circuitData.name || next.motors[mIdx].name,
          mechanical_power_kw: mechKw,
          efficiency,
          power_factor: motorPf,
          ip_over_in: ipOverIn,
          cos_phi_start: cosPhiStart,
          rated_speed_rpm: ratedSpeed,
          inertia_kg_m2: inertia,
        };
      }
    } else {
      const newMotorId = slugEntityId(
        "MOT",
        id,
        next.motors.map((m) => m.id)
      );
      next.motors.push({
        id: newMotorId,
        name: motorPayload.name || circuitData.name || id,
        mechanical_power_kw: mechKw,
        efficiency,
        power_factor: motorPf,
        ip_over_in: ipOverIn,
        cos_phi_start: cosPhiStart,
        rated_speed_rpm: ratedSpeed,
        inertia_kg_m2: inertia,
      });
      motorId = newMotorId;
    }
  } else if (!isEdit) {
    motorId = null;
  }

  const circuitRecord = {
    id,
    name: String(circuitData.name || "").trim(),
    from_bus_id: String(circuitData.from_bus_id || "").trim(),
    to_bus_id:
      kind === "feeder" && circuitData.to_bus_id
        ? circuitData.to_bus_id
        : null,
    kind,
    cable_id: cableId,
    protection_id: protectionId,
    motor_id: kind === "motor" ? motorId : null,
    active_power_kw:
      circuitData.active_power_kw !== "" &&
      circuitData.active_power_kw !== null &&
      circuitData.active_power_kw !== undefined
        ? Number(circuitData.active_power_kw)
        : 0.0,
    power_factor:
      circuitData.power_factor !== "" &&
      circuitData.power_factor !== null &&
      circuitData.power_factor !== undefined
        ? Number(circuitData.power_factor)
        : 0.92,
    demand_factor:
      circuitData.demand_factor !== "" &&
      circuitData.demand_factor !== null &&
      circuitData.demand_factor !== undefined
        ? Number(circuitData.demand_factor)
        : 1.0,
    inductive: Boolean(circuitData.inductive),
    last_snapshot: isEdit ? circuitData.last_snapshot ?? null : null,
  };

  if (isEdit) {
    const idx = next.circuits.findIndex((c) => c.id === circuitRecord.id);
    if (idx === -1) {
      return { error: `Circuito '${circuitRecord.id}' não encontrado.` };
    }
    next.circuits[idx] = { ...next.circuits[idx], ...circuitRecord };
  } else {
    if (next.circuits.some((c) => c.id === circuitRecord.id)) {
      return { error: `Já existe um circuito com o ID '${circuitRecord.id}'.` };
    }
    next.circuits.push(circuitRecord);
  }

  return { project: next, circuit: circuitRecord };
}

export function getCircuitCable(project, circuit) {
  if (!project || !circuit?.cable_id || !Array.isArray(project.cables)) {
    return null;
  }
  return project.cables.find((cb) => cb.id === circuit.cable_id) || null;
}

export function getCircuitLengthM(project, circuit) {
  const cable = getCircuitCable(project, circuit);
  return typeof cable?.length_m === "number" && Number.isFinite(cable.length_m)
    ? cable.length_m
    : null;
}

export function deleteCircuit(project, circuitId) {
  const circuits = project?.circuits || [];
  if (!circuits.some((c) => c.id === circuitId)) {
    return { error: `Circuito '${circuitId}' não encontrado.` };
  }
  const next = deepClone(project);
  next.circuits = (next.circuits || []).filter((c) => c.id !== circuitId);
  return { project: next };
}
