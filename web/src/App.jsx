import React, { useEffect, useMemo, useRef, useState } from "react";
import ProjectExplorer, { PHASE1_TOOLS } from "./components/ProjectExplorer.jsx";
import CircuitWorkspace from "./components/CircuitWorkspace.jsx";
import BottomDock from "./components/BottomDock.jsx";
import StandaloneToolView from "./components/StandaloneToolView.jsx";

const STORAGE_KEY = "engcalc_projects_v17b";

const STATUS_COLOR = {
  atende: "#d7f85a",
  atende_sob_premissas: "#fbbf24",
  nao_verificado: "#fbbf24",
  nao_atende: "#f87171",
};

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

function statusPillInfo(status) {
  if (status === "atende") return { cls: "ok", text: "Atende" };
  if (status === "atende_sob_premissas")
    return { cls: "warn", text: "Premissas" };
  if (status === "nao_verificado")
    return { cls: "warn", text: "Não verif." };
  if (status === "nao_atende") return { cls: "fail", text: "Revisar" };
  return { cls: "idle", text: "Pendente" };
}

function slugProjectId(name) {
  return (
    "PRJ-" +
    name
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 18) +
    "-" +
    Math.random().toString(36).slice(2, 5)
  );
}

function loadSavedProjects() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export default function App() {
  const fileInputRef = useRef(null);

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
      } catch {
        // Ignore quota errors on restricted environments.
      }
    }
  }, [projects]);

  async function runCascadeAndSafety(targetProj, { force = false } = {}) {
    if (!targetProj) return;
    setBusy(true);
    setError("");
    try {
      const calcRes = await fetch("/api/recalculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project: targetProj, force }),
      });
      const calcData = await calcRes.json();
      if (!calcRes.ok) {
        throw new Error(calcData.detail || "Falha no recálculo (M15)");
      }

      const safRes = await fetch("/api/safety", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project: calcData.project }),
      });
      const safData = await safRes.json();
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
      setProjects((prev) =>
        prev.map((item) =>
          item.uid === activeId
            ? {
                ...item,
                name: calcData.project.name || item.name,
                data: calcData.project,
              }
            : item
        )
      );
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
      setError(String(err.message || err));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    async function boot() {
      const saved = loadSavedProjects();
      try {
        const h = await fetch("/health");
        if (!h.ok) throw new Error("API offline");
        setApiOk(true);

        if (saved.length > 0) {
          setProjects(saved);
          setActiveId(saved[0].uid);
          return;
        }

        const d = await fetch("/api/demo");
        const demo = await d.json();
        const entry = {
          uid: "demo-industrial",
          name: demo.project.name || "Planta Industrial",
          data: demo.project,
        };
        setProjects([entry]);
        setActiveId(entry.uid);
        setBusLoads(demo.bus_loads || {});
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
    runCascadeAndSafety(project, { force: false });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, apiOk]);

  function handleSelectProject(uid) {
    if (uid === activeId) return;
    setActiveId(uid);
  }

  function handleNewProject() {
    if (!project) return;
    const label = window.prompt(
      "Nome do novo projeto (clona a topologia atual):",
      `Projeto ${projects.length + 1}`
    );
    if (!label || !label.trim()) return;
    const clean = label.trim();
    const cloned = JSON.parse(JSON.stringify(project));
    cloned.id = slugProjectId(clean);
    cloned.name = clean;
    const entry = { uid: cloned.id, name: clean, data: cloned };
    setProjects((prev) => [...prev, entry]);
    setActiveId(entry.uid);
    pushHistory("Projeto", `Projeto criado: ${clean}`);
  }

  function handleExportJson() {
    if (!project) return;
    const blob = new Blob([JSON.stringify(project, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(project.id || "projeto").toLowerCase()}.engcalc.json`;
    a.click();
    URL.revokeObjectURL(url);
    pushHistory("Projeto", `Cópia exportada: ${a.download}`);
  }

  async function handleImportJson(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      if (apiOk) {
        const valRes = await fetch("/api/validate", {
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
    setInspected({ type: "circuit", id: cid });
    setEditingLength(String(c.length_m ?? ""));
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
    target.length_m = val;
    pushHistory("Edição", `${inspected.id} alterado para ${val} m`);
    await runCascadeAndSafety(updated, { force: false });
  }

  function circuitColor(cid) {
    const saf = safetyMap[cid];
    if (saf) return STATUS_COLOR[saf.status] || "#94a3b8";
    const cal = calcMap[cid];
    if (cal) return STATUS_COLOR[cal.status] || "#94a3b8";
    return "#6ee7b7";
  }

  function nodeOpacity(kind, id) {
    if (activeCategory === "barramentos") {
      return kind === "bus" ? 1 : 0.26;
    }
    if (activeCategory === "partida") {
      if (id === "CT-CCM-M75" || id === "CT-CCM-M15") return 1;
      if (id === "BUS-CCM-01") return 0.55;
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
      return {
        key: `amp-${c.id}`,
        kind: "circuit",
        targetId: c.id,
        text: `${c.name} · seção ${cal?.summary?.selected_section_mm2 ?? "—"} mm²`,
        meta: `${c.id} · Ib ${fmt(cal?.design_current_a, 2)} A · ${fmt(
          c.length_m,
          1
        )} m`,
        status: cal?.status || "idle",
      };
    });

    const dvRows = circuits.map((c) => {
      const cal = calcMap[c.id];
      return {
        key: `dv-${c.id}`,
        kind: "circuit",
        targetId: c.id,
        text: `${c.name} · queda de tensão ${fmt(cal?.summary?.dv_pct, 3)}%`,
        meta: `${c.id} · L máx ${fmt(cal?.summary?.l_max_m, 1)} m · comp. ${fmt(
          c.length_m,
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
        meta: `${c.id} · ${c.level || ""}`,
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
          onSelectNav={handleSelectNav}
          onExportJson={handleExportJson}
          onTriggerImport={() => fileInputRef.current?.click()}
        />

        <input
          ref={fileInputRef}
          type="file"
          accept=".json"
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
              <h1>{project?.name || "Carregando projeto…"}</h1>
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
                  <div className="kv-value">{project?.id || "—"}</div>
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
            <section className="stage-card" aria-label="Diagrama unifilar interativo">
            <div className="stage-grid-overlay" />

            <svg
              viewBox="210 24 440 352"
              className="stage-svg"
              role="img"
              aria-label="Diagrama unifilar MT e BT com indicadores"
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
                cx="430"
                cy="200"
                r="138"
                fill="rgba(52, 211, 153, 0.08)"
                stroke="rgba(167, 243, 208, 0.14)"
                strokeWidth="1"
              />
              <circle
                cx="430"
                cy="200"
                r="92"
                fill="rgba(16, 185, 129, 0.07)"
              />

              {/* Stylized Unifilar Core */}
              {/* BUS-MT-13K8 */}
              <g
                className="svg-node"
                style={{ opacity: nodeOpacity("bus", "BUS-MT-13K8") }}
                onClick={() => openInspectBus("BUS-MT-13K8")}
              >
                <rect
                  x="335"
                  y="60"
                  width="190"
                  height="10"
                  rx="5"
                  fill="#6ee7b7"
                  filter="url(#glow)"
                />
                <text
                  x="430"
                  y="48"
                  textAnchor="middle"
                  fill="#ecfdf5"
                  fontSize="12"
                  fontWeight="700"
                >
                  SE 13,8 kV · BUS-MT-13K8
                </text>
              </g>

              {/* CT-MT-QGBT + Trafo */}
              <g
                className="svg-node"
                style={{ opacity: nodeOpacity("circuit", "CT-MT-QGBT") }}
                onClick={() => openInspectCircuit("CT-MT-QGBT")}
              >
                <line
                  x1="430"
                  y1="70"
                  x2="430"
                  y2="108"
                  stroke={circuitColor("CT-MT-QGBT")}
                  strokeWidth="3.5"
                />
                <circle
                  cx="430"
                  cy="121"
                  r="15"
                  fill="#04251c"
                  stroke={circuitColor("CT-MT-QGBT")}
                  strokeWidth="2.8"
                />
                <circle
                  cx="430"
                  cy="137"
                  r="15"
                  fill="#04251c"
                  stroke={circuitColor("CT-MT-QGBT")}
                  strokeWidth="2.8"
                />
                <line
                  x1="430"
                  y1="152"
                  x2="430"
                  y2="177"
                  stroke={circuitColor("CT-MT-QGBT")}
                  strokeWidth="3.5"
                />
              </g>

              {/* BUS-QGBT-380 */}
              <g
                className="svg-node"
                style={{ opacity: nodeOpacity("bus", "BUS-QGBT-380") }}
                onClick={() => openInspectBus("BUS-QGBT-380")}
              >
                <rect
                  x="278"
                  y="177"
                  width="304"
                  height="10"
                  rx="5"
                  fill="#34d399"
                  filter="url(#glow)"
                />
                <text
                  x="430"
                  y="169"
                  textAnchor="end"
                  dx="-16"
                  fill="rgba(209,250,229,0.85)"
                  fontSize="10.5"
                  fontWeight="600"
                >
                  QGBT 380 V
                </text>
              </g>

              {/* CT-QGBT-ILUM */}
              <g
                className="svg-node"
                style={{ opacity: nodeOpacity("circuit", "CT-QGBT-ILUM") }}
                onClick={() => openInspectCircuit("CT-QGBT-ILUM")}
              >
                <line
                  x1="316"
                  y1="187"
                  x2="316"
                  y2="246"
                  stroke={circuitColor("CT-QGBT-ILUM")}
                  strokeWidth="3"
                />
                <rect
                  x="266"
                  y="246"
                  width="100"
                  height="46"
                  rx="11"
                  fill="rgba(5, 46, 36, 0.9)"
                  stroke={circuitColor("CT-QGBT-ILUM")}
                  strokeWidth="2.2"
                />
                <text
                  x="316"
                  y="267"
                  textAnchor="middle"
                  fill="#ecfdf5"
                  fontSize="11.5"
                  fontWeight="700"
                >
                  Iluminação
                </text>
                <text
                  x="316"
                  y="282"
                  textAnchor="middle"
                  fill="rgba(209,250,229,0.72)"
                  fontSize="10"
                >
                  18 kW
                </text>
              </g>

              {/* CT-QGBT-CCM */}
              <g
                className="svg-node"
                style={{ opacity: nodeOpacity("circuit", "CT-QGBT-CCM") }}
                onClick={() => openInspectCircuit("CT-QGBT-CCM")}
              >
                <line
                  x1="505"
                  y1="187"
                  x2="505"
                  y2="244"
                  stroke={circuitColor("CT-QGBT-CCM")}
                  strokeWidth="3.2"
                />
              </g>

              {/* BUS-CCM-01 */}
              <g
                className="svg-node"
                style={{ opacity: nodeOpacity("bus", "BUS-CCM-01") }}
                onClick={() => openInspectBus("BUS-CCM-01")}
              >
                <rect
                  x="412"
                  y="244"
                  width="186"
                  height="9"
                  rx="4.5"
                  fill="#6ee7b7"
                />
                <text
                  x="516"
                  y="236"
                  textAnchor="start"
                  fill="rgba(209,250,229,0.88)"
                  fontSize="10.5"
                  fontWeight="600"
                >
                  CCM-01 · 380 V
                </text>
              </g>

              {/* CT-CCM-M75 */}
              <g
                className="svg-node"
                style={{ opacity: nodeOpacity("circuit", "CT-CCM-M75") }}
                onClick={() => openInspectCircuit("CT-CCM-M75")}
              >
                <line
                  x1="452"
                  y1="253"
                  x2="452"
                  y2="294"
                  stroke={circuitColor("CT-CCM-M75")}
                  strokeWidth="3"
                />
                <circle
                  cx="452"
                  cy="318"
                  r="24"
                  fill="#04251c"
                  stroke={circuitColor("CT-CCM-M75")}
                  strokeWidth="2.5"
                />
                <text
                  x="452"
                  y="323"
                  textAnchor="middle"
                  fill="#ecfdf5"
                  fontSize="14"
                  fontWeight="800"
                >
                  M
                </text>
                <text
                  x="452"
                  y="358"
                  textAnchor="middle"
                  fill="#ecfdf5"
                  fontSize="10.5"
                  fontWeight="600"
                >
                  75 kW
                </text>
              </g>

              {/* CT-CCM-M15 */}
              <g
                className="svg-node"
                style={{ opacity: nodeOpacity("circuit", "CT-CCM-M15") }}
                onClick={() => openInspectCircuit("CT-CCM-M15")}
              >
                <line
                  x1="556"
                  y1="253"
                  x2="556"
                  y2="294"
                  stroke={circuitColor("CT-CCM-M15")}
                  strokeWidth="3"
                />
                <circle
                  cx="556"
                  cy="318"
                  r="24"
                  fill="#04251c"
                  stroke={circuitColor("CT-CCM-M15")}
                  strokeWidth="2.5"
                />
                <text
                  x="556"
                  y="323"
                  textAnchor="middle"
                  fill="#ecfdf5"
                  fontSize="14"
                  fontWeight="800"
                >
                  M
                </text>
                <text
                  x="556"
                  y="358"
                  textAnchor="middle"
                  fill="#ecfdf5"
                  fontSize="10.5"
                  fontWeight="600"
                >
                  15 kW
                </text>
              </g>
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
              parentBus={selParentBus}
              calcReport={selCalc}
              safetyReport={selSafety}
              editingLength={editingLength}
              onChangeLength={setEditingLength}
              onApplyLength={handleApplyLengthEdit}
              busy={busy}
              apiOk={apiOk}
              onClose={() => setInspected(null)}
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
                <button
                  className="row-btn"
                  onClick={() => setInspected(null)}
                >
                  Fechar
                </button>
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
          {showStageAndList && (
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
    </div>
  );
}
