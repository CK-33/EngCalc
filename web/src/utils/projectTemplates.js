export const DEFAULT_SCHEMA_VERSION = "engcalc.project.v1";

export function slugProjectId(name) {
  const base = String(name || "projeto")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 18);
  const suffix = Math.random().toString(36).slice(2, 5);
  return `PRJ-${base || "novo"}-${suffix}`;
}

export function createEmptyProject(name, schemaVersion = DEFAULT_SCHEMA_VERSION) {
  const cleanName = String(name || "").trim() || "Novo Projeto";
  const projectId = slugProjectId(cleanName);
  return {
    project_id: projectId,
    name: cleanName,
    schema_version: schemaVersion,
    standard_bt: "ABNT NBR 5410:2004",
    standard_mt: "ABNT NBR 14039:2003",
    buses: [
      {
        id: "BUS-QGBT-01",
        name: "QGBT Principal",
        voltage_kv: 0.38,
        level: "BT",
        system: "3F",
        upstream_bus_id: null,
        diversity_factor: 1.0,
        notes: "",
      },
    ],
    cables: [],
    protections: [],
    motors: [],
    circuits: [],
    metadata: {},
  };
}

export function cloneProject(sourceProject, name) {
  const cleanName = String(name || "").trim() || `${sourceProject?.name || "Projeto"} (cópia)`;
  const cloned = JSON.parse(JSON.stringify(sourceProject || {}));
  delete cloned.id;
  cloned.project_id = slugProjectId(cleanName);
  cloned.name = cleanName;
  if (!cloned.schema_version) {
    cloned.schema_version = DEFAULT_SCHEMA_VERSION;
  }
  return cloned;
}
