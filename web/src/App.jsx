import React, { useEffect, useMemo, useRef, useState } from "react";
import ProjectExplorer, { PHASE1_TOOLS } from "./components/ProjectExplorer.jsx";
import CircuitWorkspace from "./components/CircuitWorkspace.jsx";
import BottomDock from "./components/BottomDock.jsx";
import StandaloneToolView from "./components/StandaloneToolView.jsx";
import EntityEditorModal from "./components/EntityEditorModal.jsx";
import ScenariosView from "./components/ScenariosView.jsx";
import {
  createScenario,
  deriveOverallStatus,
} from "./utils/scenarioDiff.js";
import {
  addOrUpdateBus,
  addOrUpdateCircuit,
  deleteBus,
  deleteCircuit,
  getCircuitLengthM,
} from "./utils/projectMutations.js";
import {
  cloneProject,
  createEmptyProject,
  slugProjectId,
} from "./utils/projectTemplates.js";
import { buildUnifilarLayout } from "./utils/unifilarLayout.js";
import {
  normalizeStatus,
  statusPillInfo,
  STATUS_COLOR,
} from "./utils/status.js";
import { fetchWithTimeout } from "./utils/http.js";
import { downloadReportHtml, openPrintableReport } from "./utils/reportExport.js";

const STORAGE_KEY = "engcalc_projects_v17b";
const SCENARIOS_STORAGE_KEY = "engcalc_scenarios_v21a";

function sanitizeProjectData(data) {
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return { data: null, sanitized: false };
  }
  const hasBuses = Array.isArray(data.buses);
  const hasCircuits = Array.isArray(data.circuits);
  if (!hasBuses || !hasCircuits) {
    return { data: null, sanitized: false };
  }
  let sanitized = false;
  const circuits = data.circuits.map((c) => {
    if (c && typeof c === "object" && "length_m" in c) {
      sanitized = true;
      const { length_m: _legacyLen, ...rest } = c;
      return rest;
    }
    return c;
  });
  return {
    data: sanitized ? { ...data, circuits } : data,
    sanitized,
  };
}

function loadSavedScenarios() {
  try {
    const raw = localStorage.getItem(SCENARIOS_STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return {};
    }
    const clean = {};
    Object.entries(parsed).forEach(([uid, list]) => {
      if (!Array.isArray(list)) return;
      clean[uid] = list
        .filter((s) => s && typeof s === "object" && s.projectData)
        .map((s) => {
          const { data } = sanitizeProjectData(s.projectData);
          return data ? { ...s, projectData: data } : s;
        });
    });
    return clean;
  } catch {
    return {};
  }
}

const CATEGORIES = [
  { id: "barramentos", label: "Barramentos" },
  { id: "ampacidade", label: "Ampacidade" },
  { id: "tensao", label: "Tensão / ΔV" },
  { id: "protecao", label: "Proteção 50/51" },
  { id: "partida", label: "Partida Motor" },
  { id: "curto", label: "Curto-circuito" },
];

function fmt(val, dec = 2) {
  if (typeof val !== "number" || Number.isNaN(val)) return "—";
  return val.toFixed(dec).replace(".", ",");
}

function loadSavedProjects() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { items: [], warning: "" };
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      return {
        items: [],
        warning:
          "Dados locais antigos/incompatíveis foram ignorados. Crie ou carregue um projeto.",
      };
    }
    const items = [];
    let dropped = 0;
    let sanitizedAny = false;
    parsed.forEach((entry) => {
      if (!entry || typeof entry !== "object" || !entry.uid) {
        dropped += 1;
        return;
      }
      const { data, sanitized } = sanitizeProjectData(entry.data);
      if (!data) {
        dropped += 1;
        return;
      }
      if (sanitized) sanitizedAny = true;
      items.push({ ...entry, data });
    });
    const notes = [];
    if (sanitizedAny) {
      notes.push("Campos legados (circuit.length_m) foram removidos automaticamente.");
    }
    if (dropped > 0) {
      notes.push(`${dropped} registro(s) local(is) inválido(s) foram ignorados.`);
    }
    return { items, warning: notes.join(" ") };
  } catch {
    return {
      items: [],
      warning:
        "Não foi possível ler os projetos salvos localmente (JSON inválido). Iniciando limpo.",
    };
  }
}

export default function App() {
  const fileInputRef = useRef(null);
  const runSeqRef = useRef(0);

  const [apiOk, setApiOk] = useState(null);
  const [projects, setProjects] = useState([]);
  const [activeId, setActiveId] = useState(null);

  const [busLoads, setBusLoads] = useState({});
  const [calcMap, setCalcMap] = useState({});
  const [safetyMap, setSafetyMap] = useState({});

  const [activeCategory, setActiveCategory] = useState("tensao");
  const [rowFilter, setRowFilter] = useState("all");
  const [inspected, setInspected] = useState(null);
  const [navCollapsed, setNavCollapsed] = useState(false);
  const [mobileExplorerOpen, setMobileExplorerOpen] = useState(false);
  const [activeNav, setActiveNav] = useState({ kind: "overview" });
  const [dockOpen, setDockOpen] = useState(false);
  const [dockTab, setDockTab] = useState("diagnostics");
  const [historyLog, setHistoryLog] = useState([]);
  const [editingLength, setEditingLength] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [lastSyncMsg, setLastSyncMsg] = useState("");
  const [lastSavedAt, setLastSavedAt] = useState("");
  const [newProjectModalOpen, setNewProjectModalOpen] = useState(false);
  const [newProjectName, setNewProjectName] = useState("");
  const [newProjectMode, setNewProjectMode] = useState("empty");
  const [entityModal, setEntityModal] = useState(null);
  const [entityModalError, setEntityModalError] = useState("");
  const [scenariosByProject, setScenariosByProject] = useState(() =>
    loadSavedScenarios()
  );
  const [selectedScenarioId, setSelectedScenarioId] = useState(null);
  const [scenarioEditNotice, setScenarioEditNotice] = useState(null);

  function pushHistory(type, message) {
    const entry = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      time: new Date().toLocaleTimeString("pt-BR"),
      type,
      message,
    };
    setHistoryLog((prev) => [entry, ...prev].slice(0, 50));
  }

  const activeEntry = useMemo(
    () => projects.find((p) => p.uid === activeId) || null,
    [projects, activeId]
  );
  const project = activeEntry ? activeEntry.data : null;

  useEffect(() => {
    if (projects.length > 0) {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(projects));
        setLastSavedAt(
          new Date().toLocaleTimeString("pt-BR", {
            hour: "2-digit",
            minute: "2-digit",
          })
        );
      } catch {
        // Ignore quota errors on restricted environments.
      }
    }
  }, [projects]);

  useEffect(() => {
    try {
      localStorage.setItem(
        SCENARIOS_STORAGE_KEY,
        JSON.stringify(scenariosByProject)
      );
    } catch {
      // Ignore quota errors on restricted environments.
    }
  }, [scenariosByProject]);

  const activeScenarios = useMemo(
    () => (activeId ? scenariosByProject[activeId] || [] : []),
    [scenariosByProject, activeId]
  );

  function handleCreateScenario(name, description) {
    if (!activeId || !project) return;
    const scen = createScenario(project, name, description);
    setScenariosByProject((prev) => ({
      ...prev,
      [activeId]: [scen, ...(prev[activeId] || [])],
    }));
    setSelectedScenarioId(scen.id);
    pushHistory("Cenário", `Criado: ${scen.name}`);
  }

  function handleUpdateScenarioCircuit(scenarioId, circuitId, patch) {
    if (!activeId) return;
    setScenariosByProject((prev) => {
      const list = prev[activeId] || [];
      const nextList = list.map((scen) => {
        if (scen.id !== scenarioId) return scen;
        const nextProject = JSON.parse(JSON.stringify(scen.projectData));
        const { length_m: patchLengthM, ...circuitPatch } = patch || {};
        let linkedCableId = null;
        nextProject.circuits = (nextProject.circuits || []).map((c) => {
          if (c.id !== circuitId) return c;
          linkedCableId = c.cable_id || null;
          return { ...c, ...circuitPatch };
        });
        if (
          linkedCableId &&
          typeof patchLengthM === "number" &&
          Number.isFinite(patchLengthM) &&
          patchLengthM > 0
        ) {
          nextProject.cables = (nextProject.cables || []).map((cb) =>
            cb.id === linkedCableId ? { ...cb, length_m: patchLengthM } : cb
          );
        }
        return {
          ...scen,
          projectData: nextProject,
          overallStatus: "nao_verificado",
        };
      });
      return { ...prev, [activeId]: nextList };
    });
    setScenarioEditNotice("Alterado — clique em Recalcular cenário");
  }

  async function handleRecalculateScenario(scenario) {
    if (!activeId || !scenario?.projectData) return;
    const calcRes = await fetchWithTimeout("/api/recalculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project: scenario.projectData, force: true }),
    });
    const calcData = await calcRes.json();
    if (!calcRes.ok) {
      throw new Error(calcData.detail || "Falha no recálculo do cenário");
    }

    const safRes = await fetchWithTimeout("/api/safety", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project: calcData.project }),
    });
    const safData = await safRes.json();
    if (!safRes.ok) {
      throw new Error(safData.detail || "Falha na varredura do cenário");
    }

    const nextCalc = {};
    (calcData.circuit_reports || []).forEach((r) => {
      nextCalc[r.circuit_id] = r;
    });
    const nextSaf = {};
    (safData.circuit_reports || []).forEach((r) => {
      nextSaf[r.circuit_id] = r;
    });

    const overallStatus = deriveOverallStatus(nextSaf, nextCalc);
    setScenarioEditNotice(null);
    const lastRunAt = new Date().toLocaleTimeString("pt-BR", {
      hour: "2-digit",
      minute: "2-digit",
    });

    setScenariosByProject((prev) => ({
      ...prev,
      [activeId]: (prev[activeId] || []).map((item) =>
        item.id === scenario.id
          ? {
              ...item,
              projectData: calcData.project,
              calcMap: nextCalc,
              safetyMap: nextSaf,
              busLoads: calcData.bus_loads || {},
              overallStatus,
              lastRunAt,
            }
          : item
      ),
    }));
  }

  function handlePromoteScenario(scenario) {
    if (!activeId || !scenario?.projectData) return;
    const nextProject = JSON.parse(JSON.stringify(scenario.projectData));
    setProjects((prev) =>
      prev.map((item) =>
        item.uid === activeId
          ? {
              ...item,
              name: nextProject.name || item.name,
              data: nextProject,
            }
          : item
      )
    );
    pushHistory("Cenário", `Promovido: ${scenario.name}`);
    setActiveNav({ kind: "overview" });
    runCascadeAndSafety(nextProject, { force: false, targetUid: activeId });
  }

  function handleDeleteScenario(scenarioId) {
    if (!activeId) return;
    const target = (scenariosByProject[activeId] || []).find(
      (s) => s.id === scenarioId
    );
    setScenariosByProject((prev) => ({
      ...prev,
      [activeId]: (prev[activeId] || []).filter((s) => s.id !== scenarioId),
    }));
    if (selectedScenarioId === scenarioId) {
      setSelectedScenarioId(null);
    }
    if (target) {
      pushHistory("Cenário", `Excluído: ${target.name}`);
    }
  }

  async function runCascadeAndSafety(
    targetProj,
    { force = false, targetUid = activeId } = {}
  ) {
    if (!targetProj) return;
    const reqId = ++runSeqRef.current;
    setBusy(true);
    setError("");
    try {
      const calcRes = await fetchWithTimeout("/api/recalculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project: targetProj, force }),
      });
      const calcData = await calcRes.json();
      if (reqId !== runSeqRef.current) return;
      if (!calcRes.ok) {
        throw new Error(calcData.detail || "Falha no recálculo (M15)");
      }

      const safRes = await fetchWithTimeout("/api/safety", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project: calcData.project }),
      });
      const safData = await safRes.json();
      if (reqId !== runSeqRef.current) return;
      if (!safRes.ok) {
        throw new Error(safData.detail || "Falha na varredura (M16)");
      }

      const nextCalc = {};
      (calcData.circuit_reports || []).forEach((r) => {
        nextCalc[r.circuit_id] = r;
      });
      const nextSaf = {};
      (safData.circuit_reports || []).forEach((r) => {
        nextSaf[r.circuit_id] = r;
      });

      setBusLoads(calcData.bus_loads || {});
      setCalcMap(nextCalc);
      setSafetyMap(nextSaf);
      if (targetUid) {
        setProjects((prev) =>
          prev.map((item) =>
            item.uid === targetUid
              ? {
                  ...item,
                  name: calcData.project.name || item.name,
                  data: calcData.project,
                }
              : item
          )
        );
      }
      const reviewInRun = (safData.circuit_reports || []).filter(
        (s) => s.status === "nao_atende" || s.status === "nao_verificado"
      ).length;
      setLastSyncMsg(
        `${calcData.recalculated_ids.length} recalculados`
      );
      pushHistory(
        "Recálculo",
        `${calcData.recalculated_ids.length} recalculados · ${reviewInRun} a revisar`
      );
    } catch (err) {
      if (reqId !== runSeqRef.current) return;
      setError(String(err.message || err));
    } finally {
      if (reqId === runSeqRef.current) {
        setBusy(false);
      }
    }
  }

  useEffect(() => {
    async function boot() {
      const { items: saved, warning } = loadSavedProjects();
      if (warning) {
        setError(warning);
        pushHistory("Armazenamento", warning);
      }
      try {
        const h = await fetchWithTimeout("/health");
        if (!h.ok) throw new Error("API offline");
        setApiOk(true);

        if (saved.length > 0) {
          setProjects(saved);
          setActiveId(saved[0].uid);
        }
      } catch {
        setApiOk(false);
        if (saved.length > 0) {
          setProjects(saved);
          setActiveId(saved[0].uid);
        }
        setError(
          "Backend FastAPI indisponível em /api. Execute uvicorn api.main:app --reload."
        );
      }
    }
    boot();
  }, []);

  useEffect(() => {
    if (!project || !apiOk) return;
    setCalcMap({});
    setSafetyMap({});
    setInspected(null);
    runCascadeAndSafety(project, { force: false, targetUid: activeId });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, apiOk]);

  function handleSelectProject(uid) {
    if (uid === activeId) return;
    setActiveId(uid);
  }

  function handleNewProject() {
    setNewProjectName(`Projeto ${projects.length + 1}`);
    setNewProjectMode("empty");
    setNewProjectModalOpen(true);
  }

  async function handleLoadDemo() {
    setBusy(true);
    setError("");
    try {
      const response = await fetchWithTimeout("/api/demo");
      if (!response.ok) throw new Error("Falha ao carregar projeto demo");
      const demo = await response.json();
      const entry = {
        uid: "demo-industrial",
        name: demo.project.name || "Planta Industrial",
        data: demo.project,
      };
      setProjects((prev) => [
        ...prev.filter((item) => item.uid !== entry.uid),
        entry,
      ]);
      setActiveId(entry.uid);
      setActiveNav({ kind: "overview" });
      setBusLoads(demo.bus_loads || {});
      pushHistory("Projeto", "Planta demo carregada");
    } catch (err) {
      setError(String(err.message || err));
    } finally {
      setBusy(false);
    }
  }

  function handleCreateProject(event) {
    event?.preventDefault();
    const clean = newProjectName.trim();
    if (!clean) return;
    const data =
      newProjectMode === "clone" && project
        ? cloneProject(project, clean)
        : createEmptyProject(clean);
    const entry = { uid: data.project_id, name: clean, data };
    setProjects((prev) => [...prev, entry]);
    setActiveId(entry.uid);
    setActiveNav({ kind: "overview" });
    setNewProjectModalOpen(false);
    pushHistory(
      "Projeto",
      newProjectMode === "clone" && project
        ? `Projeto duplicado: ${clean}`
        : `Projeto em branco criado: ${clean}`
    );
  }

  function handleRenameProject(uid) {
    const target = projects.find((p) => p.uid === uid);
    if (!target) return;
    const label = window.prompt("Novo nome do projeto:", target.name);
    if (!label || !label.trim() || label.trim() === target.name) return;
    const clean = label.trim();
    setProjects((prev) =>
      prev.map((item) =>
        item.uid === uid
          ? { ...item, name: clean, data: { ...item.data, name: clean } }
          : item
      )
    );
    pushHistory("Projeto", `Projeto renomeado: ${clean}`);
  }

  function handleDeleteProject(uid) {
    if (projects.length <= 1) return;
    const target = projects.find((p) => p.uid === uid);
    if (!target) return;
    const ok = window.confirm(
      `Excluir o projeto "${target.name}"? Esta ação remove apenas a cópia salva localmente.`
    );
    if (!ok) return;
    const remaining = projects.filter((p) => p.uid !== uid);
    setProjects(remaining);
    if (activeId === uid && remaining.length > 0) {
      setActiveId(remaining[0].uid);
      setActiveNav({ kind: "overview" });
    }
    pushHistory("Projeto", `Projeto excluído: ${target.name}`);
  }

  function handleExportJson() {
    if (!project) return;
    const blob = new Blob([JSON.stringify(project, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(project.project_id || "projeto").toLowerCase()}.engcalc.json`;
    a.click();
    URL.revokeObjectURL(url);
    pushHistory("Projeto", `Cópia exportada: ${a.download}`);
  }

  function reportParams() {
    return {
      project,
      busLoads,
      calcMap,
      safetyMap,
      scenarios: activeScenarios,
    };
  }

  function handleOpenReport() {
    if (!project) return;
    openPrintableReport(reportParams());
    pushHistory("Relatório", "Memória de cálculo aberta para impressão/PDF");
  }

  function handleDownloadReport() {
    if (!project) return;
    downloadReportHtml(reportParams());
  }

  async function handleImportJson(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      if (apiOk) {
        const valRes = await fetchWithTimeout("/api/validate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(parsed),
        });
        const valData = await valRes.json();
        if (!valData.valid) {
          setError(
            `Arquivo inválido: ${(valData.errors || []).join(" · ")}`
          );
          return;
        }
      }
      const uid = slugProjectId(parsed.name || file.name);
      const entry = {
        uid,
        name: parsed.name || file.name.replace(/\.json$/i, ""),
        data: parsed,
      };
      setProjects((prev) => [...prev, entry]);
      setActiveId(uid);
      setError("");
      pushHistory("Projeto", `Cópia importada: ${entry.name}`);
    } catch (err) {
      setError(`Falha ao importar JSON: ${err.message}`);
    }
  }

  function openInspectCircuit(cid) {
    const c = project?.circuits.find((item) => item.id === cid);
    if (!c) return;
    const lenM = getCircuitLengthM(project, c);
    setInspected({ type: "circuit", id: cid });
    setEditingLength(lenM !== null ? String(lenM) : "");
  }

  function openInspectBus(bid) {
    setInspected({ type: "bus", id: bid });
    setEditingLength("");
  }

  function handleSelectNav(nextNav) {
    setActiveNav(nextNav);
    setMobileExplorerOpen(false);
    if (nextNav.kind === "bus" && nextNav.id) {
      openInspectBus(nextNav.id);
    } else if (nextNav.kind === "circuit" && nextNav.id) {
      openInspectCircuit(nextNav.id);
    } else if (nextNav.kind === "overview") {
      setInspected(null);
    }
  }

  async function handleApplyLengthEdit() {
    if (!project || inspected?.type !== "circuit") return;
    const val = Number(String(editingLength).replace(",", "."));
    if (!Number.isFinite(val) || val <= 0) {
      setError("Informe um comprimento válido maior que 0 m.");
      return;
    }
    const updated = JSON.parse(JSON.stringify(project));
    const target = updated.circuits.find((c) => c.id === inspected.id);
    if (!target) return;
    const cable = target.cable_id
      ? (updated.cables || []).find((cb) => cb.id === target.cable_id)
      : null;
    if (!cable) {
      setError("Este circuito não possui cabo vinculado para editar o comprimento.");
      return;
    }
    cable.length_m = val;
    pushHistory("Edição", `${inspected.id} alterado para ${val} m`);
    await runCascadeAndSafety(updated, { force: false });
  }

  function openAddBusModal() {
    setEntityModalError("");
    setEntityModal({ mode: "bus", isEdit: false });
  }

  function openEditBusModal(bus) {
    setEntityModalError("");
    setEntityModal({ mode: "bus", isEdit: true, initial: bus });
  }

  function openAddCircuitModal(defaultBusId) {
    setEntityModalError("");
    setEntityModal({ mode: "circuit", isEdit: false, defaultBusId });
  }

  function openEditCircuitModal(circuit) {
    setEntityModalError("");
    setEntityModal({ mode: "circuit", isEdit: true, initial: circuit });
  }

  async function handleSaveEntity(formData) {
    if (!project || !entityModal) return;
    setEntityModalError("");
    const result =
      entityModal.mode === "bus"
        ? addOrUpdateBus(project, formData, entityModal.isEdit)
        : addOrUpdateCircuit(project, formData, entityModal.isEdit);

    if (result.error) {
      setEntityModalError(result.error);
      return;
    }

    const nextProj = result.project;

    if (apiOk) {
      setBusy(true);
      try {
        const valRes = await fetchWithTimeout("/api/validate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(nextProj),
        });
        const valData = await valRes.json();
        if (!valData.valid) {
          setEntityModalError(
            (valData.errors || ["Projeto inválido."]).join(" · ")
          );
          setBusy(false);
          return;
        }
      } catch (err) {
        setEntityModalError(`Falha ao validar na API: ${err.message}`);
        setBusy(false);
        return;
      }
      setBusy(false);
    }

    setProjects((prev) =>
      prev.map((item) =>
        item.uid === activeId ? { ...item, data: nextProj } : item
      )
    );
    const label =
      entityModal.mode === "bus"
        ? entityModal.isEdit
          ? `Barramento atualizado: ${formData.name}`
          : `Barramento criado: ${formData.name}`
        : entityModal.isEdit
        ? `Circuito atualizado: ${formData.name}`
        : `Circuito criado: ${formData.name}`;
    pushHistory("Edição", label);
    setEntityModal(null);

    if (apiOk) {
      await runCascadeAndSafety(nextProj, { force: false });
    }
  }

  async function handleDeleteBus(busId) {
    if (!project) return;
    const target = (project.buses || []).find((b) => b.id === busId);
    if (!target) return;
    const result = deleteBus(project, busId);
    if (result.error) {
      setError(result.error);
      return;
    }
    const ok = window.confirm(
      `Excluir o barramento "${target.name}" (${target.id})?`
    );
    if (!ok) return;

    setProjects((prev) =>
      prev.map((item) =>
        item.uid === activeId ? { ...item, data: result.project } : item
      )
    );
    if (inspected?.type === "bus" && inspected.id === busId) {
      setInspected(null);
      setActiveNav({ kind: "overview" });
    }
    setError("");
    pushHistory("Edição", `Barramento excluído: ${target.name}`);
    if (apiOk) {
      await runCascadeAndSafety(result.project, { force: false });
    }
  }

  async function handleDeleteCircuit(circuitId) {
    if (!project) return;
    const target = (project.circuits || []).find((c) => c.id === circuitId);
    if (!target) return;
    const ok = window.confirm(
      `Excluir o circuito "${target.name}" (${target.id})?`
    );
    if (!ok) return;
    const result = deleteCircuit(project, circuitId);
    if (result.error) {
      setError(result.error);
      return;
    }
    setProjects((prev) =>
      prev.map((item) =>
        item.uid === activeId ? { ...item, data: result.project } : item
      )
    );
    if (inspected?.type === "circuit" && inspected.id === circuitId) {
      setInspected(null);
      setActiveNav({ kind: "overview" });
    }
    setError("");
    pushHistory("Edição", `Circuito excluído: ${target.name}`);
    if (apiOk) {
      await runCascadeAndSafety(result.project, { force: false });
    }
  }

  function circuitColor(cid) {
    const saf = safetyMap[cid];
    if (saf) return STATUS_COLOR[saf.status] || "#94a3b8";
    const cal = calcMap[cid];
    if (cal) return STATUS_COLOR[cal.status] || "#94a3b8";
    return "#6ee7b7";
  }

  const motorFocus = useMemo(() => {
    const motorCircuitIds = new Set();
    const motorBusIds = new Set();
    (project?.circuits || []).forEach((c) => {
      if (c.motor_id || c.kind === "motor") {
        motorCircuitIds.add(c.id);
        if (c.from_bus_id) motorBusIds.add(c.from_bus_id);
      }
    });
    return { motorCircuitIds, motorBusIds };
  }, [project]);

  function nodeOpacity(kind, id) {
    if (activeCategory === "barramentos") {
      return kind === "bus" ? 1 : 0.26;
    }
    if (activeCategory === "partida") {
      if (kind === "circuit" && motorFocus.motorCircuitIds.has(id)) return 1;
      if (kind === "bus" && motorFocus.motorBusIds.has(id)) return 0.55;
      return 0.26;
    }
    return kind === "circuit" ? 1 : 0.85;
  }

  const allItemsByCategory = useMemo(() => {
    const buses = project?.buses || [];
    const circuits = project?.circuits || [];

    const busRows = buses.map((b) => {
      const ld = busLoads[b.id];
      return {
        key: b.id,
        kind: "bus",
        targetId: b.id,
        text: `${b.name} (${fmt(b.voltage_kv, 2)} kV · ${b.system})`,
        meta: ld
          ? `${fmt(ld.s_total_kva, 1)} kVA · FP ${fmt(ld.power_factor, 2)} · ${fmt(
              ld.i_total_a,
              1
            )} A`
          : b.id,
        status: ld ? "atende" : "idle",
      };
    });

    const ampRows = circuits.map((c) => {
      const cal = calcMap[c.id];
      const lenM = getCircuitLengthM(project, c);
      return {
        key: `amp-${c.id}`,
        kind: "circuit",
        targetId: c.id,
        text: `${c.name} · seção ${cal?.summary?.selected_section_mm2 ?? "—"} mm²`,
        meta: `${c.id} · Ib ${fmt(cal?.design_current_a, 2)} A · ${fmt(
          lenM,
          1
        )} m`,
        status: cal?.status || "idle",
      };
    });

    const dvRows = circuits.map((c) => {
      const cal = calcMap[c.id];
      const lenM = getCircuitLengthM(project, c);
      return {
        key: `dv-${c.id}`,
        kind: "circuit",
        targetId: c.id,
        text: `${c.name} · queda de tensão ${fmt(cal?.summary?.dv_pct, 3)}%`,
        meta: `${c.id} · L máx ${fmt(cal?.summary?.l_max_m, 1)} m · comp. ${fmt(
          lenM,
          1
        )} m`,
        status: cal?.status || "idle",
      };
    });

    const protRows = circuits.map((c) => {
      const saf = safetyMap[c.id];
      const checks = saf?.checks || {};
      const okCount = Object.values(checks).filter((v) => v === true).length;
      const totCount = Object.keys(checks).length;
      return {
        key: `prot-${c.id}`,
        kind: "circuit",
        targetId: c.id,
        text: `${c.name} · verificação de proteção (${okCount}/${totCount || "—"})`,
        meta: `${c.id} · ${saf?.status || "aguardando varredura"}`,
        status: saf?.status || "idle",
      };
    });

    const motorCircuits = circuits.filter(
      (c) =>
        (safetyMap[c.id]?.starting_scenarios || []).length > 0 ||
        c.kind === "motor"
    );
    const startRows = motorCircuits.map((c) => {
      const sc = safetyMap[c.id]?.starting_scenarios || [];
      const dol = sc.find((s) => s.method.includes("Direta")) || sc[0];
      return {
        key: `start-${c.id}`,
        kind: "circuit",
        targetId: c.id,
        text: `${c.name} · ${
          dol
            ? `DOL ΔV ${fmt(dol.delta_v_exact_pct, 2)}% · ${
                dol.est_accel_time_s ? `${fmt(dol.est_accel_time_s, 1)} s` : "trava"
              }`
            : "aguardando simulação fasorial"
        }`,
        meta: `${c.id} · ${sc.length} métodos comparados`,
        status: safetyMap[c.id]?.status || "idle",
      };
    });

    const shortRows = circuits.map((c) => {
      const saf = safetyMap[c.id];
      const fromBus = buses.find((b) => b.id === c.from_bus_id);
      const failingChecks = Object.entries(saf?.checks || {})
        .filter(([, v]) => v === false)
        .map(([k]) => k);
      return {
        key: `cc-${c.id}`,
        kind: "circuit",
        targetId: c.id,
        text: `${c.name} · ${
          failingChecks.length > 0
            ? `pendência em ${failingChecks.join(", ")}`
            : saf
            ? "critérios térmicos/curto sem bloqueio"
            : "aguardando verificação"
        }`,
        meta: `${c.id} · ${fromBus?.level || ""}`,
        status: saf?.status || "idle",
      };
    });

    return {
      barramentos: busRows,
      ampacidade: ampRows,
      tensao: dvRows,
      protecao: protRows,
      partida: startRows,
      curto: shortRows,
    };
  }, [project, busLoads, calcMap, safetyMap]);

  const currentRows = allItemsByCategory[activeCategory] || [];
  const filteredRows = currentRows.filter((row) => {
    if (rowFilter === "attention") {
      return row.status !== "atende";
    }
    if (rowFilter === "ok") {
      return row.status === "atende";
    }
    return true;
  });

  const totalCircuits = project?.circuits.length || 0;
  const reviewCount = Object.values(safetyMap).filter(
    (s) => s.status === "nao_atende" || s.status === "nao_verificado"
  ).length;

  const selCircuit =
    inspected?.type === "circuit"
      ? project?.circuits.find((c) => c.id === inspected.id)
      : null;
  const selBus =
    inspected?.type === "bus"
      ? project?.buses.find((b) => b.id === inspected.id)
      : null;
  const selCalc = selCircuit ? calcMap[selCircuit.id] : null;
  const selSafety = selCircuit ? safetyMap[selCircuit.id] : null;
  const selParentBus = selCircuit
    ? project?.buses.find((b) => b.id === selCircuit.from_bus_id) || null
    : null;
  const selBusLoad = selBus ? busLoads[selBus.id] : null;

  const activeCategoryObj = CATEGORIES.find((c) => c.id === activeCategory);
  const selectedTool =
    activeNav.kind === "tool"
      ? PHASE1_TOOLS.find((t) => t.id === activeNav.id) || null
      : null;
  const showStageAndList =
    activeNav.kind === "overview" ||
    activeNav.kind === "bus" ||
    activeNav.kind === "circuit";
  const btBusCount = (project?.buses || []).filter((b) => b.level === "BT").length;
  const mtBusCount = (project?.buses || []).filter((b) => b.level === "MT").length;
  const unifilarLayout = useMemo(() => buildUnifilarLayout(project), [project]);
  const [vbX, vbY, vbW, vbH] = String(unifilarLayout.viewBox || "0 0 860 400")
    .split(/\s+/)
    .map(Number);
  const haloCx = Number.isFinite(vbX) && Number.isFinite(vbW) ? vbX + vbW / 2 : 430;
  const haloCy = Number.isFinite(vbY) && Number.isFinite(vbH) ? vbY + vbH / 2 : 200;

  return (
    <div className="app-frame">
      <div className={`app-shell ${navCollapsed ? "collapsed" : ""}`}>
        <ProjectExplorer
          projects={projects}
          activeId={activeId}
          project={project}
          busLoads={busLoads}
          calcMap={calcMap}
          safetyMap={safetyMap}
          activeNav={activeNav}
          collapsed={navCollapsed}
          mobileOpen={mobileExplorerOpen}
          onToggleCollapse={() => setNavCollapsed((v) => !v)}
          onSelectProject={handleSelectProject}
          onNewProject={handleNewProject}
          onRenameProject={handleRenameProject}
          onDeleteProject={handleDeleteProject}
          lastSavedAt={lastSavedAt}
          onSelectNav={handleSelectNav}
          onExportJson={handleExportJson}
          onDownloadReport={handleDownloadReport}
          onTriggerImport={() => fileInputRef.current?.click()}
          onAddBus={openAddBusModal}
          onEditBus={openEditBusModal}
          onDeleteBus={handleDeleteBus}
          onAddCircuit={openAddCircuitModal}
          onEditCircuit={openEditCircuitModal}
          onDeleteCircuit={handleDeleteCircuit}
          scenarioCount={activeScenarios.length}
        />

        <input
          ref={fileInputRef}
          type="file"
          accept=".engcalc.json,.json"
          className="hidden-file-input"
          onChange={handleImportJson}
        />

        {/* Main Workspace */}
        <main className="workspace">
          {/* Mobile horizontal project chips + explorer toggle */}
          <div className="mobile-projects">
            <button
              type="button"
              className={`mobile-explorer-btn ${
                mobileExplorerOpen ? "active" : ""
              }`}
              onClick={() => setMobileExplorerOpen((v) => !v)}
            >
              Explorador
            </button>
            {projects.map((item) => (
              <button
                key={item.uid}
                className={`mobile-project-chip ${
                  item.uid === activeId ? "active" : ""
                }`}
                onClick={() => handleSelectProject(item.uid)}
              >
                <span className="project-orb" />
                {item.name}
              </button>
            ))}
          </div>

          {/* Header */}
          <header className="workspace-header">
            <div className="header-titles">
              <h1>
                {project?.name ||
                  (apiOk === null
                    ? "Carregando projeto…"
                    : "Nenhum projeto ativo")}
              </h1>
              <div className="header-meta">
                <span>
                  <span
                    className={`meta-dot ${apiOk ? "ok" : "fail"}`}
                  />
                  {apiOk === null
                    ? "Conectando API"
                    : apiOk
                    ? "API online"
                    : "API offline"}
                </span>
                <span>· {totalCircuits} circuitos</span>
                <span>· {reviewCount} a revisar</span>
                {lastSyncMsg && <span>· {lastSyncMsg}</span>}
              </div>
            </div>
            <div className="header-actions">
              <button
                className="btn-ghost"
                disabled={!project}
                onClick={handleOpenReport}
              >
                Exportar PDF
              </button>
              <button
                className="btn-ghost"
                disabled={!apiOk || busy || !project}
                onClick={() => runCascadeAndSafety(project, { force: false })}
              >
                Incremental
              </button>
              <button
                className="btn-lime"
                disabled={!apiOk || busy || !project}
                onClick={() => runCascadeAndSafety(project, { force: true })}
              >
                {busy ? "Calculando…" : "Recalcular tudo"}
              </button>
            </div>
          </header>

          {error && <div className="banner-error">{error}</div>}

          {/* Dados da instalação */}
          {activeNav.kind === "installation" && (
            <section className="inspector-box">
              <div className="inspector-top">
                <h2 className="inspector-title">Dados da instalação</h2>
                <button
                  className="row-btn"
                  onClick={() => setActiveNav({ kind: "overview" })}
                >
                  Voltar para Visão geral
                </button>
              </div>
              <div className="inspector-grid">
                <div className="kv-card">
                  <div className="kv-label">Nome do projeto</div>
                  <div className="kv-value">{project?.name || "—"}</div>
                </div>
                <div className="kv-card">
                  <div className="kv-label">ID</div>
                  <div className="kv-value">{project?.project_id || "—"}</div>
                </div>
                <div className="kv-card">
                  <div className="kv-label">Schema</div>
                  <div className="kv-value">
                    {project?.schema_version || "—"}
                  </div>
                </div>
                <div className="kv-card">
                  <div className="kv-label">Barramentos BT / MT</div>
                  <div className="kv-value">
                    {btBusCount} BT · {mtBusCount} MT
                  </div>
                </div>
                <div className="kv-card">
                  <div className="kv-label">Total de circuitos</div>
                  <div className="kv-value">{totalCircuits}</div>
                </div>
              </div>

              {(project?.buses || []).length > 0 && (
                <table className="mini-table">
                  <thead>
                    <tr>
                      <th>Barramento</th>
                      <th>Nível</th>
                      <th>Tensão</th>
                      <th>Sistema</th>
                      <th>Carga total</th>
                      <th>Corrente</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(project?.buses || []).map((b) => {
                      const ld = busLoads[b.id];
                      return (
                        <tr key={b.id}>
                          <td>
                            <strong>{b.name}</strong>
                            <div className="fact-meta">{b.id}</div>
                          </td>
                          <td>{b.level}</td>
                          <td>{fmt(b.voltage_kv, 2)} kV</td>
                          <td>{b.system || "—"}</td>
                          <td>
                            {ld ? `${fmt(ld.s_total_kva, 1)} kVA` : "—"}
                          </td>
                          <td>{ld ? `${fmt(ld.i_total_a, 1)} A` : "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              )}
            </section>
          )}

          {/* Cenários e alternativas (M21a) */}
          {activeNav.kind === "scenarios" && (
            <ScenariosView
              baseProject={project}
              baseCalcMap={calcMap}
              baseSafetyMap={safetyMap}
              scenarios={activeScenarios}
              selectedScenarioId={selectedScenarioId}
              apiOk={apiOk}
              onSelectScenario={setSelectedScenarioId}
              onCreateScenario={handleCreateScenario}
              onUpdateScenarioCircuit={handleUpdateScenarioCircuit}
              onRecalculateScenario={handleRecalculateScenario}
              onPromoteScenario={handlePromoteScenario}
              onDeleteScenario={handleDeleteScenario}
              onBack={() => setActiveNav({ kind: "overview" })}
              scenarioEditNotice={scenarioEditNotice}
              onDismissScenarioEditNotice={() => setScenarioEditNotice(null)}
            />
          )}

          {/* Ferramenta rápida da Fase 1 conectada à API real (M19c) */}
          {activeNav.kind === "tool" && selectedTool && (
            <StandaloneToolView
              tool={selectedTool}
              apiOk={apiOk}
              onBack={() => setActiveNav({ kind: "overview" })}
              onExecuted={(toolId, status) =>
                pushHistory("API", `${toolId} executado → ${status}`)
              }
            />
          )}

          {/* Deep Emerald Central Stage */}
          {showStageAndList && (
            <section
              className={`stage-card ${!project ? "is-empty" : ""}`}
              aria-label="Diagrama unifilar interativo"
            >
            <div className="stage-grid-overlay" />

            {!project && (
              <>
                <svg
                  className="empty-stage-illustration"
                  viewBox="0 0 1000 520"
                  preserveAspectRatio="xMidYMid slice"
                  aria-hidden="true"
                >
                  <g
                    fill="none"
                    stroke="rgba(167, 243, 208, 0.28)"
                    strokeWidth="1.5"
                  >
                    <path d="M90 260H300M700 260H910M300 260H410M590 260H700" />
                    <path d="M220 260V145H340M780 260V375H660" />
                    <path d="M340 145H430M570 375H660" />
                    <path d="M250 145V105M750 375V415" />
                    <path d="M300 235V285M700 235V285" strokeWidth="4" />
                    <circle cx="220" cy="260" r="7" fill="#04251c" />
                    <circle cx="780" cy="260" r="7" fill="#04251c" />
                    <circle cx="340" cy="145" r="6" fill="#04251c" />
                    <circle cx="660" cy="375" r="6" fill="#04251c" />
                    <circle cx="250" cy="105" r="5" fill="#04251c" />
                    <circle cx="750" cy="415" r="5" fill="#04251c" />
                    <circle cx="462" cy="260" r="23" />
                    <circle cx="538" cy="260" r="23" />
                    <path d="M430 260H439M561 260H570" />
                  </g>
                </svg>
                <div className="empty-stage-content">
                  <span className="empty-stage-eyebrow">ENGCALC · BANCADA UNIFILAR</span>
                  <h2>Comece um novo projeto</h2>
                  <p>
                    Crie uma instalação do zero ou carregue uma planta para
                    visualizar e analisar o diagrama.
                  </p>
                  <div className="empty-stage-actions">
                    <button
                      type="button"
                      className="btn-lime"
                      onClick={handleNewProject}
                    >
                      Novo projeto
                    </button>
                    <button
                      type="button"
                      className="empty-stage-link"
                      onClick={handleLoadDemo}
                      disabled={busy}
                    >
                      {busy ? "Carregando planta demo…" : "Carregar planta demo"}
                    </button>
                    <button
                      type="button"
                      className="empty-stage-link"
                      onClick={() => fileInputRef.current?.click()}
                    >
                      Importar .engcalc.json
                    </button>
                  </div>
                </div>
              </>
            )}

            <svg
              viewBox={unifilarLayout.viewBox}
              className={`stage-svg ${project ? "" : "stage-svg-hidden"}`}
              role="img"
              aria-label="Diagrama unifilar MT e BT com indicadores"
              aria-hidden={!project}
            >
              <defs>
                <filter id="glow" x="-40%" y="-40%" width="180%" height="180%">
                  <feGaussianBlur stdDeviation="5" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
              </defs>

              {/* Center halo circle */}
              <circle
                cx={haloCx}
                cy={haloCy}
                r="138"
                fill="rgba(52, 211, 153, 0.08)"
                stroke="rgba(167, 243, 208, 0.14)"
                strokeWidth="1"
              />
              <circle
                cx={haloCx}
                cy={haloCy}
                r="92"
                fill="rgba(16, 185, 129, 0.07)"
              />

              {/* Arestas de alimentação entre barramentos */}
              {unifilarLayout.edges.map((edge) => {
                const color = circuitColor(edge.circuitId);
                const midY = (edge.y1 + edge.y2) / 2;
                return (
                  <g
                    key={edge.id}
                    className="svg-node"
                    style={{ opacity: nodeOpacity("circuit", edge.circuitId) }}
                    onClick={() => openInspectCircuit(edge.circuitId)}
                  >
                    {edge.isTrafo ? (
                      <>
                        <line
                          x1={edge.x1}
                          y1={edge.y1}
                          x2={edge.x2}
                          y2={midY - 22}
                          stroke={color}
                          strokeWidth="3.5"
                        />
                        <circle
                          cx={edge.x1}
                          cy={midY - 8}
                          r="15"
                          fill="#04251c"
                          stroke={color}
                          strokeWidth="2.8"
                        />
                        <circle
                          cx={edge.x1}
                          cy={midY + 8}
                          r="15"
                          fill="#04251c"
                          stroke={color}
                          strokeWidth="2.8"
                        />
                        <line
                          x1={edge.x1}
                          y1={midY + 22}
                          x2={edge.x2}
                          y2={edge.y2}
                          stroke={color}
                          strokeWidth="3.5"
                        />
                      </>
                    ) : (
                      <line
                        x1={edge.x1}
                        y1={edge.y1}
                        x2={edge.x2}
                        y2={edge.y2}
                        stroke={color}
                        strokeWidth="3.2"
                      />
                    )}
                  </g>
                );
              })}

              {/* Nós terminais de circuito / motor */}
              {unifilarLayout.circuitNodes.map((node) => {
                const color = circuitColor(node.id);
                return (
                  <g
                    key={node.id}
                    className="svg-node"
                    style={{ opacity: nodeOpacity("circuit", node.id) }}
                    onClick={() => openInspectCircuit(node.id)}
                  >
                    <line
                      x1={node.cx}
                      y1={node.lineY1}
                      x2={node.cx}
                      y2={node.lineY2}
                      stroke={color}
                      strokeWidth="3"
                    />
                    {node.isMotor ? (
                      <>
                        <circle
                          cx={node.cx}
                          cy={node.cy}
                          r="24"
                          fill="#04251c"
                          stroke={color}
                          strokeWidth="2.5"
                        />
                        <text
                          x={node.cx}
                          y={node.cy + 5}
                          textAnchor="middle"
                          fill="#ecfdf5"
                          fontSize="14"
                          fontWeight="800"
                        >
                          M
                        </text>
                        <text
                          x={node.cx}
                          y={node.cy + 40}
                          textAnchor="middle"
                          fill="#ecfdf5"
                          fontSize="10.5"
                          fontWeight="600"
                        >
                          {node.powerLabel || node.shortLabel}
                        </text>
                      </>
                    ) : (
                      <>
                        <rect
                          x={node.rectX}
                          y={node.rectY}
                          width={node.rectW}
                          height={node.rectH}
                          rx="11"
                          fill="#052e24"
                          stroke={color}
                          strokeWidth="2.2"
                        />
                        <text
                          x={node.cx}
                          y={node.cy - 2}
                          textAnchor="middle"
                          fill="#ecfdf5"
                          fontSize="11"
                          fontWeight="700"
                        >
                          {node.shortLabel}
                        </text>
                        {node.powerLabel && (
                          <text
                            x={node.cx}
                            y={node.cy + 13}
                            textAnchor="middle"
                            fill="rgba(209,250,229,0.72)"
                            fontSize="10"
                          >
                            {node.powerLabel}
                          </text>
                        )}
                      </>
                    )}
                  </g>
                );
              })}

              {/* Barramentos dinâmicos */}
              {unifilarLayout.busNodes.map((bus) => (
                <g
                  key={bus.id}
                  className="svg-node"
                  style={{ opacity: nodeOpacity("bus", bus.id) }}
                  onClick={() => openInspectBus(bus.id)}
                >
                  <rect
                    x={bus.x}
                    y={bus.y}
                    width={bus.width}
                    height={bus.height}
                    rx="5"
                    fill={bus.fill}
                    filter="url(#glow)"
                  />
                  <text
                    x={bus.cx}
                    y={bus.y - 11}
                    textAnchor="middle"
                    fill="#ecfdf5"
                    fontSize={bus.depth === 0 ? "12" : "10.5"}
                    fontWeight={bus.depth === 0 ? "700" : "600"}
                  >
                    {bus.label}
                  </text>
                </g>
              ))}

              {/* Estado vazio para projeto em branco */}
              {unifilarLayout.isEmpty && project && (
                <text
                  x="430"
                  y="207"
                  textAnchor="middle"
                  fill="rgba(209, 250, 229, 0.78)"
                  fontSize="11.5"
                  fontWeight="500"
                >
                  <tspan x="430" dy="0">
                    Barramento pronto — clique em + Circuito
                  </tspan>
                  <tspan x="430" dy="17">
                    para começar ou importe um .engcalc.json.
                  </tspan>
                </text>
              )}
            </svg>

            {/* Lens Bar (Desktop & Mobile) */}
            <div className="stage-lens-bar">
              {CATEGORIES.map((cat) => (
                <button
                  key={cat.id}
                  className={`stage-pill-btn ${
                    activeCategory === cat.id ? "active" : ""
                  }`}
                  onClick={() => setActiveCategory(cat.id)}
                >
                  <span>{cat.label}</span>
                  <span className="stage-pill-count">
                    {(allItemsByCategory[cat.id] || []).length}
                  </span>
                </button>
              ))}
            </div>

            <div className="stage-legend">
              <div className="legend-items">
                <span className="legend-item">
                  <span
                    className="legend-swatch"
                    style={{ background: "#d7f85a" }}
                  />
                  Atende
                </span>
                <span className="legend-item">
                  <span
                    className="legend-swatch"
                    style={{ background: "#fbbf24" }}
                  />
                  Premissas / Não verif.
                </span>
                <span className="legend-item">
                  <span
                    className="legend-swatch"
                    style={{ background: "#f87171" }}
                  />
                  Revisar
                </span>
              </div>
              <span>Use as lentes acima para destacar o escopo · clique em um nó para editar</span>
            </div>
          </section>
          )}

          {/* Inspected Circuit Workspace (M18c) */}
          {showStageAndList && selCircuit && (
            <CircuitWorkspace
              circuit={selCircuit}
              circuitLengthM={getCircuitLengthM(project, selCircuit)}
              parentBus={selParentBus}
              calcReport={selCalc}
              safetyReport={selSafety}
              editingLength={editingLength}
              onChangeLength={setEditingLength}
              onApplyLength={handleApplyLengthEdit}
              busy={busy}
              apiOk={apiOk}
              onClose={() => setInspected(null)}
              onEditCircuit={openEditCircuitModal}
              onDeleteCircuit={handleDeleteCircuit}
            />
          )}

          {/* Inspected Bus Summary */}
          {showStageAndList && selBus && (
            <section className="inspector-box">
              <div className="inspector-top">
                <h3 className="inspector-title">
                  {selBus.name} ·{" "}
                  <span style={{ color: "var(--ink-muted)", fontWeight: 500 }}>
                    {selBus.id}
                  </span>
                </h3>
                <div className="cw-header-actions">
                  <button
                    type="button"
                    className="row-btn"
                    onClick={() => openAddCircuitModal(selBus.id)}
                  >
                    + Circuito aqui
                  </button>
                  <button
                    type="button"
                    className="row-btn"
                    onClick={() => openEditBusModal(selBus)}
                  >
                    Editar barramento
                  </button>
                  <button
                    type="button"
                    className="row-btn danger"
                    onClick={() => handleDeleteBus(selBus.id)}
                  >
                    Excluir
                  </button>
                  <button
                    className="row-btn"
                    onClick={() => setInspected(null)}
                  >
                    Fechar
                  </button>
                </div>
              </div>

              {selBusLoad && (
                <div className="inspector-grid">
                  <div className="kv-card">
                    <div className="kv-label">Tensão nominal</div>
                    <div className="kv-value">
                      {fmt(selBus.voltage_kv, 2)} kV
                    </div>
                  </div>
                  <div className="kv-card">
                    <div className="kv-label">Potência ativa</div>
                    <div className="kv-value">
                      {fmt(selBusLoad.p_total_kw, 2)} kW
                    </div>
                  </div>
                  <div className="kv-card">
                    <div className="kv-label">Potência aparente</div>
                    <div className="kv-value">
                      {fmt(selBusLoad.s_total_kva, 2)} kVA
                    </div>
                  </div>
                  <div className="kv-card">
                    <div className="kv-label">Corrente equivalente</div>
                    <div className="kv-value">
                      {fmt(selBusLoad.i_total_a, 2)} A
                    </div>
                  </div>
                </div>
              )}
            </section>
          )}

          {/* Filtered Status-Pill Verification List */}
          {showStageAndList && project && (
          <section className="panel-card">
            <div className="panel-head">
              <div className="panel-title-wrap">
                <h2 className="panel-title">{activeCategoryObj?.label}</h2>
                <span className="panel-sub">
                  {filteredRows.length}{" "}
                  {filteredRows.length === 1 ? "item" : "itens"}
                </span>
              </div>
              <div className="filter-tabs" role="tablist">
                <button
                  className={`filter-tab ${rowFilter === "all" ? "active" : ""}`}
                  onClick={() => setRowFilter("all")}
                >
                  Todos
                </button>
                <button
                  className={`filter-tab ${
                    rowFilter === "attention" ? "active" : ""
                  }`}
                  onClick={() => setRowFilter("attention")}
                >
                  Atenção
                </button>
                <button
                  className={`filter-tab ${rowFilter === "ok" ? "active" : ""}`}
                  onClick={() => setRowFilter("ok")}
                >
                  Atende
                </button>
              </div>
            </div>

            <div className="fact-list">
              {filteredRows.length === 0 ? (
                <div className="empty-state">
                  Nenhum item corresponde ao filtro atual nesta categoria.
                </div>
              ) : (
                filteredRows.map((row) => {
                  const pill = statusPillInfo(row.status);
                  return (
                    <div className="fact-row" key={row.key}>
                      <div className="fact-main">
                        <span className="fact-text">{row.text}</span>
                        <span className="fact-meta">{row.meta}</span>
                      </div>
                      <span className={`status-pill ${pill.cls}`}>
                        {pill.text}
                      </span>
                      <div className="row-actions">
                        <button
                          className="row-btn"
                          onClick={() =>
                            row.kind === "bus"
                              ? openInspectBus(row.targetId)
                              : openInspectCircuit(row.targetId)
                          }
                        >
                          {row.kind === "circuit" ? "Editar" : "Ver"}
                        </button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </section>
          )}

          <BottomDock
            open={dockOpen}
            onToggleOpen={() => setDockOpen((v) => !v)}
            activeTab={dockTab}
            onSelectTab={setDockTab}
            project={project}
            calcMap={calcMap}
            safetyMap={safetyMap}
            error={error}
            historyLog={historyLog}
            onInspectCircuit={(cid) =>
              handleSelectNav({ kind: "circuit", id: cid })
            }
          />
        </main>
      </div>

      {newProjectModalOpen && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="new-project-modal-title"
          onClick={() => setNewProjectModalOpen(false)}
        >
          <form
            className="modal-card"
            onClick={(e) => e.stopPropagation()}
            onSubmit={handleCreateProject}
          >
            <h3 id="new-project-modal-title" className="modal-title">
              Novo projeto
            </h3>

            <label className="modal-field">
              <span className="modal-label">Nome do projeto</span>
              <input
                type="text"
                className="modal-input"
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                placeholder="Ex.: Galpão B — 380 V"
                autoFocus
                required
              />
            </label>

            <div className="modal-options">
              <button
                type="button"
                className={`modal-option-btn ${
                  newProjectMode === "empty" ? "active" : ""
                }`}
                onClick={() => setNewProjectMode("empty")}
              >
                <span className="modal-option-title">Projeto em branco</span>
                <span className="modal-option-desc">
                  1 barramento QGBT 380 V e zero circuitos demo.
                </span>
              </button>
              <button
                type="button"
                className={`modal-option-btn ${
                  newProjectMode === "clone" ? "active" : ""
                }`}
                onClick={() => setNewProjectMode("clone")}
                disabled={!project}
              >
                <span className="modal-option-title">Duplicar projeto atual</span>
                <span className="modal-option-desc">
                  Clona barramentos, cabos e circuitos de{" "}
                  {project?.name || "atual"}.
                </span>
              </button>
            </div>

            <div className="modal-actions">
              <button
                type="button"
                className="btn-ghost"
                onClick={() => setNewProjectModalOpen(false)}
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="btn-lime"
                disabled={!newProjectName.trim()}
              >
                Criar projeto
              </button>
            </div>
          </form>
        </div>
      )}
      <EntityEditorModal
        modal={entityModal}
        project={project}
        busy={busy}
        error={entityModalError}
        onCancel={() => {
          setEntityModal(null);
          setEntityModalError("");
        }}
        onSave={handleSaveEntity}
      />
    </div>
  );
}
