import { normalizeStatus } from "./status.js";

function deepClone(obj) {
  if (obj === null || obj === undefined) return null;
  if (typeof structuredClone === "function") {
    return structuredClone(obj);
  }
  return JSON.parse(JSON.stringify(obj));
}

function valuesEqual(a, b) {
  if (a === b) return true;
  if ((a === null || a === undefined || a === "") && (b === null || b === undefined || b === "")) {
    return true;
  }
  if (typeof a === "number" && typeof b === "number") {
    return Math.abs(a - b) < 1e-9;
  }
  return String(a) === String(b);
}

export function createScenario(baseProject, name, description = "") {
  const cleanName = String(name || "").trim() || "Novo cenário";
  const cleanDesc = String(description || "").trim();
  return {
    id: `scen_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    name: cleanName,
    description: cleanDesc,
    createdAt: new Date().toISOString(),
    projectData: deepClone(baseProject),
    calcMap: {},
    safetyMap: {},
    busLoads: {},
    overallStatus: "nao_verificado",
    lastRunAt: null,
  };
}

const BUS_FIELDS = [
  { key: "name", label: "Nome" },
  { key: "level", label: "Nível" },
  { key: "voltage_kv", label: "Tensão (kV)" },
  { key: "system", label: "Sistema" },
  { key: "diversity_factor", label: "Fator de diversidade" },
  { key: "upstream_bus_id", label: "Barramento montante" },
];

const CIRCUIT_FIELDS = [
  { key: "name", label: "Nome" },
  { key: "from_bus_id", label: "Barramento" },
  { key: "kind", label: "Tipo" },
  { key: "active_power_kw", label: "Potência ativa (kW)" },
  { key: "power_factor", label: "Fator de potência" },
  { key: "demand_factor", label: "Fator de demanda" },
  { key: "inductive", label: "Indutivo" },
  { key: "cable_id", label: "Cabo" },
  { key: "length_m", label: "Comprimento (m)" },
];

function getCableById(project, cableId) {
  if (!cableId || !Array.isArray(project?.cables)) return null;
  return project.cables.find((c) => c.id === cableId) || null;
}

export function computeInputDiff(baseProject, scenarioProject) {
  const diffs = [];
  if (!baseProject || !scenarioProject) return diffs;

  // Compare buses by ID
  const baseBuses = new Map((baseProject.buses || []).map((b) => [b.id, b]));
  const scenBuses = new Map((scenarioProject.buses || []).map((b) => [b.id, b]));
  const allBusIds = new Set([...baseBuses.keys(), ...scenBuses.keys()]);

  for (const id of allBusIds) {
    const bb = baseBuses.get(id);
    const sb = scenBuses.get(id);
    if (!bb && sb) {
      diffs.push({
        entityType: "Barramento",
        entityId: id,
        entityName: sb.name || id,
        field: "existência",
        baseValue: "(ausente)",
        scenarioValue: "adicionado",
      });
      continue;
    }
    if (bb && !sb) {
      diffs.push({
        entityType: "Barramento",
        entityId: id,
        entityName: bb.name || id,
        field: "existência",
        baseValue: "presente",
        scenarioValue: "(removido)",
      });
      continue;
    }
    for (const f of BUS_FIELDS) {
      if (!valuesEqual(bb[f.key], sb[f.key])) {
        diffs.push({
          entityType: "Barramento",
          entityId: id,
          entityName: sb.name || bb.name || id,
          field: f.label,
          baseValue: bb[f.key] ?? "—",
          scenarioValue: sb[f.key] ?? "—",
        });
      }
    }
  }

  // Compare circuits by ID (including linked cable length_m)
  const baseCircuits = new Map((baseProject.circuits || []).map((c) => [c.id, c]));
  const scenCircuits = new Map((scenarioProject.circuits || []).map((c) => [c.id, c]));
  const allCircuitIds = new Set([...baseCircuits.keys(), ...scenCircuits.keys()]);

  for (const id of allCircuitIds) {
    const bc = baseCircuits.get(id);
    const sc = scenCircuits.get(id);
    if (!bc && sc) {
      diffs.push({
        entityType: "Circuito",
        entityId: id,
        entityName: sc.name || id,
        field: "existência",
        baseValue: "(ausente)",
        scenarioValue: "adicionado",
      });
      continue;
    }
    if (bc && !sc) {
      diffs.push({
        entityType: "Circuito",
        entityId: id,
        entityName: bc.name || id,
        field: "existência",
        baseValue: "presente",
        scenarioValue: "(removido)",
      });
      continue;
    }
    for (const f of CIRCUIT_FIELDS) {
      if (!valuesEqual(bc[f.key], sc[f.key])) {
        diffs.push({
          entityType: "Circuito",
          entityId: id,
          entityName: sc.name || bc.name || id,
          field: f.label,
          baseValue: bc[f.key] ?? "—",
          scenarioValue: sc[f.key] ?? "—",
        });
      }
    }

    // Check linked cable length_m if cable_id is set
    const bCable = getCableById(baseProject, bc.cable_id);
    const sCable = getCableById(scenarioProject, sc.cable_id);
    if ((bCable || sCable) && !valuesEqual(bCable?.length_m, sCable?.length_m)) {
      diffs.push({
        entityType: "Cabo",
        entityId: sc.cable_id || bc.cable_id || id,
        entityName: `${sc.name || bc.name || id} (${sc.cable_id || bc.cable_id})`,
        field: "length_m (cabo)",
        baseValue: bCable?.length_m ?? "—",
        scenarioValue: sCable?.length_m ?? "—",
      });
    }
  }

  return diffs;
}

export function computeResultDiff(
  baseProject,
  scenarioProject,
  baseCalcMap = {},
  baseSafetyMap = {},
  scenCalcMap = {},
  scenSafetyMap = {}
) {
  const baseCircuits = new Map((baseProject?.circuits || []).map((c) => [c.id, c]));
  const scenCircuits = new Map((scenarioProject?.circuits || []).map((c) => [c.id, c]));
  const orderedIds = [];
  for (const id of baseCircuits.keys()) orderedIds.push(id);
  for (const id of scenCircuits.keys()) {
    if (!baseCircuits.has(id)) orderedIds.push(id);
  }

  return orderedIds.map((circuitId) => {
    const bc = baseCircuits.get(circuitId);
    const sc = scenCircuits.get(circuitId);
    const bCalc = baseCalcMap?.[circuitId] || null;
    const bSaf = baseSafetyMap?.[circuitId] || null;
    const sCalc = scenCalcMap?.[circuitId] || null;
    const sSaf = scenSafetyMap?.[circuitId] || null;

    const baseSection = bCalc?.summary?.selected_section_mm2 ?? null;
    const scenSection = sCalc?.summary?.selected_section_mm2 ?? null;
    const baseIb = typeof bCalc?.design_current_a === "number" ? bCalc.design_current_a : null;
    const scenIb = typeof sCalc?.design_current_a === "number" ? sCalc.design_current_a : null;
    const baseDvPct = typeof bCalc?.summary?.dv_pct === "number" ? bCalc.summary.dv_pct : null;
    const scenDvPct = typeof sCalc?.summary?.dv_pct === "number" ? sCalc.summary.dv_pct : null;
    const dvDeltaPp =
      baseDvPct !== null && scenDvPct !== null ? scenDvPct - baseDvPct : null;

    const baseStatus = bSaf?.status || bCalc?.status || "nao_verificado";
    const scenStatus = sSaf?.status || sCalc?.status || "nao_verificado";

    const changed =
      !valuesEqual(baseSection, scenSection) ||
      !valuesEqual(baseIb, scenIb) ||
      !valuesEqual(baseDvPct, scenDvPct) ||
      baseStatus !== scenStatus;

    return {
      circuitId,
      name: sc?.name || bc?.name || circuitId,
      baseSection,
      scenSection,
      baseIb,
      scenIb,
      baseDvPct,
      scenDvPct,
      dvDeltaPp,
      baseStatus,
      scenStatus,
      changed,
    };
  });
}

export function deriveOverallStatus(safetyMap = {}, calcMap = {}) {
  const keys = new Set([...Object.keys(safetyMap || {}), ...Object.keys(calcMap || {})]);
  if (keys.size === 0) return "nao_verificado";
  const statuses = [...keys]
    .map((k) => safetyMap?.[k]?.status || calcMap?.[k]?.status || "nao_verificado")
    .map((s) => normalizeStatus(s));
  if (statuses.includes("nao_atende")) return "nao_atende";
  if (statuses.includes("indeterminado")) {
    return "indeterminado";
  }
  if (statuses.includes("nao_verificado")) return "nao_verificado";
  if (statuses.includes("atende_sob_premissas")) return "atende_sob_premissas";
  if (statuses.every((s) => s === "atende")) return "atende";
  return "nao_verificado";
}
