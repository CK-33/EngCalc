import React, { useState } from "react";

const STATUS_DOT_COLOR = {
  atende: "#84cc16",
  atende_sob_premissas: "#f59e0b",
  nao_verificado: "#f59e0b",
  nao_atende: "#ef4444",
};

export const PHASE1_TOOLS = [
  {
    id: "bt-1.1",
    group: "BT (NBR 5410)",
    norm: "NBR 5410",
    label: "1.1 Condutores",
    targetModule: "M19a",
  },
  {
    id: "bt-1.2",
    group: "BT (NBR 5410)",
    norm: "NBR 5410",
    label: "1.2 Queda de tensão",
    targetModule: "M19a",
  },
  {
    id: "bt-1.3",
    group: "BT (NBR 5410)",
    norm: "NBR 5410",
    label: "1.3 Partida de motor",
    targetModule: "M19a",
  },
  {
    id: "bt-1.4",
    group: "BT (NBR 5410)",
    norm: "NBR 5410",
    label: "1.4 Proteção e curto adiabático",
    targetModule: "M19a",
  },
  {
    id: "mt-2.1",
    group: "MT (NBR 14039)",
    norm: "NBR 14039",
    label: "2.1 Condutores MT",
    targetModule: "M19b",
  },
  {
    id: "mt-2.2",
    group: "MT (NBR 14039)",
    norm: "NBR 14039",
    label: "2.2 Queda de tensão MT",
    targetModule: "M19b",
  },
  {
    id: "mt-2.3",
    group: "MT (NBR 14039)",
    norm: "NBR 14039",
    label: "2.3 Proteção 50/51 e curto MT",
    targetModule: "M19b",
  },
];

function circuitDotColor(cid, calcMap, safetyMap) {
  const status = safetyMap?.[cid]?.status || calcMap?.[cid]?.status;
  return STATUS_DOT_COLOR[status] || "#94a3b8";
}

function Chevron({ open }) {
  return (
    <svg
      width="12"
      height="12"
      viewBox="0 0 12 12"
      fill="none"
      className={`explorer-chevron ${open ? "open" : ""}`}
      aria-hidden="true"
    >
      <path
        d="M4.5 2.5L8 6L4.5 9.5"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export default function ProjectExplorer({
  projects,
  activeId,
  project,
  calcMap,
  safetyMap,
  activeNav,
  collapsed,
  mobileOpen,
  onToggleCollapse,
  onSelectProject,
  onNewProject,
  onRenameProject,
  onDeleteProject,
  lastSavedAt,
  onSelectNav,
  onExportJson,
  onTriggerImport,
  onAddBus,
  onEditBus,
  onDeleteBus,
  onAddCircuit,
  onEditCircuit,
  onDeleteCircuit,
  scenarioCount = 0,
}) {
  const [openGroups, setOpenGroups] = useState({
    bt: true,
    mt: true,
    quick: true,
  });
  const [openBuses, setOpenBuses] = useState({});

  function toggleGroup(key) {
    setOpenGroups((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  function isBusOpen(bid) {
    return openBuses[bid] !== false;
  }

  function toggleBus(bid) {
    setOpenBuses((prev) => ({ ...prev, [bid]: !isBusOpen(bid) }));
  }

  const buses = project?.buses || [];
  const circuits = project?.circuits || [];
  const btBuses = buses.filter((b) => b.level === "BT");
  const mtBuses = buses.filter((b) => b.level === "MT");
  const btTools = PHASE1_TOOLS.filter((t) => t.group === "BT (NBR 5410)");
  const mtTools = PHASE1_TOOLS.filter((t) => t.group === "MT (NBR 14039)");

  function renderBusBranch(bus) {
    const children = circuits.filter((c) => c.from_bus_id === bus.id);
    const expanded = isBusOpen(bus.id);
    const isActive = activeNav?.kind === "bus" && activeNav?.id === bus.id;

    return (
      <div key={bus.id} className="explorer-bus-branch">
        <div className={`explorer-node-row ${isActive ? "active" : ""}`}>
          <button
            type="button"
            className="explorer-caret-btn"
            onClick={() => toggleBus(bus.id)}
            aria-label={expanded ? `Recolher ${bus.name}` : `Expandir ${bus.name}`}
          >
            <Chevron open={expanded} />
          </button>
          <button
            type="button"
            className="explorer-node"
            onClick={() => onSelectNav({ kind: "bus", id: bus.id })}
            title={bus.id}
          >
            <span className="explorer-bus-tag">{bus.level}</span>
            <span className="explorer-node-label">{bus.name}</span>
          </button>
          <div className="tree-row-actions">
            <button
              type="button"
              className="project-icon-btn"
              onClick={() => onAddCircuit?.(bus.id)}
              title={`Novo circuito em ${bus.name}`}
              aria-label={`Novo circuito em ${bus.name}`}
            >
              +
            </button>
            <button
              type="button"
              className="project-icon-btn"
              onClick={() => onEditBus?.(bus)}
              title={`Editar ${bus.name}`}
              aria-label={`Editar ${bus.name}`}
            >
              ✎
            </button>
            <button
              type="button"
              className="project-icon-btn danger"
              onClick={() => onDeleteBus?.(bus.id)}
              title={`Excluir ${bus.name}`}
              aria-label={`Excluir ${bus.name}`}
            >
              ×
            </button>
          </div>
        </div>

        {expanded && children.length > 0 && (
          <div className="explorer-children">
            {children.map((c) => {
              const cActive =
                activeNav?.kind === "circuit" && activeNav?.id === c.id;
              return (
                <div
                  key={c.id}
                  className={`explorer-leaf-row ${cActive ? "active" : ""}`}
                >
                  <button
                    type="button"
                    className={`explorer-node explorer-leaf ${
                      cActive ? "active" : ""
                    }`}
                    onClick={() => onSelectNav({ kind: "circuit", id: c.id })}
                    title={c.id}
                  >
                    <span
                      className="status-dot"
                      style={{
                        background: circuitDotColor(c.id, calcMap, safetyMap),
                      }}
                    />
                    <span className="explorer-node-label">{c.name}</span>
                  </button>
                  <div className="tree-row-actions">
                    <button
                      type="button"
                      className="project-icon-btn"
                      onClick={() => onEditCircuit?.(c)}
                      title={`Editar ${c.name}`}
                      aria-label={`Editar ${c.name}`}
                    >
                      ✎
                    </button>
                    <button
                      type="button"
                      className="project-icon-btn danger"
                      onClick={() => onDeleteCircuit?.(c.id)}
                      title={`Excluir ${c.name}`}
                      aria-label={`Excluir ${c.name}`}
                    >
                      ×
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  return (
    <aside
      className={`sidebar ${collapsed ? "is-collapsed" : ""} ${
        mobileOpen ? "mobile-open" : ""
      }`}
      aria-label="Explorador do projeto"
    >
      {collapsed ? (
        <div className="sidebar-collapsed-rail">
          <button
            type="button"
            className="collapse-btn"
            onClick={onToggleCollapse}
            title="Expandir explorador"
            aria-label="Expandir explorador"
          >
            ›
          </button>
        </div>
      ) : (
        <>
          <div className="sidebar-top">
            <div className="sidebar-header-row">
              <div className="brand-block">
                <div className="brand-eyebrow">EngCalc · Web</div>
                <div className="brand-title">Bancada Unifilar</div>
              </div>
              <button
                type="button"
                className="collapse-btn"
                onClick={onToggleCollapse}
                title="Recolher explorador"
                aria-label="Recolher explorador"
              >
                ‹
              </button>
            </div>

            <nav className="project-list" aria-label="Projetos">
              {projects.map((item) => {
                const isActive = item.uid === activeId;
                return (
                  <div
                    key={item.uid}
                    className={`project-item-row ${isActive ? "active" : ""}`}
                  >
                    <button
                      type="button"
                      className={`project-item ${isActive ? "active" : ""}`}
                      onClick={() => onSelectProject(item.uid)}
                      title={item.name}
                    >
                      <span className="project-orb" />
                      <span className="project-name">{item.name}</span>
                    </button>
                    <div className="project-row-actions">
                      <button
                        type="button"
                        className="project-icon-btn"
                        onClick={() => onRenameProject(item.uid)}
                        title="Renomear projeto"
                        aria-label={`Renomear ${item.name}`}
                      >
                        ✎
                      </button>
                      <button
                        type="button"
                        className="project-icon-btn danger"
                        onClick={() => onDeleteProject(item.uid)}
                        disabled={projects.length <= 1}
                        title={
                          projects.length <= 1
                            ? "Mantenha ao menos 1 projeto"
                            : "Excluir projeto"
                        }
                        aria-label={`Excluir ${item.name}`}
                      >
                        ×
                      </button>
                    </div>
                  </div>
                );
              })}
              <button
                type="button"
                className="new-project-btn"
                onClick={onNewProject}
              >
                + Novo projeto
              </button>
            </nav>

            <nav className="explorer-tree" aria-label="Estrutura da instalação">
              <button
                type="button"
                className={`explorer-node explorer-root-link ${
                  activeNav?.kind === "overview" ? "active" : ""
                }`}
                onClick={() => onSelectNav({ kind: "overview" })}
              >
                <span className="explorer-node-label">Visão geral</span>
              </button>

              <button
                type="button"
                className={`explorer-node explorer-root-link ${
                  activeNav?.kind === "installation" ? "active" : ""
                }`}
                onClick={() => onSelectNav({ kind: "installation" })}
              >
                <span className="explorer-node-label">Dados da instalação</span>
              </button>

              <button
                type="button"
                className={`explorer-node explorer-root-link ${
                  activeNav?.kind === "scenarios" ? "active" : ""
                }`}
                onClick={() => onSelectNav({ kind: "scenarios" })}
              >
                <span className="explorer-node-label">Cenários</span>
                {scenarioCount > 0 && (
                  <span className="explorer-group-count">{scenarioCount}</span>
                )}
              </button>

              {/* BT */}
              <div className="explorer-group">
                <div className="explorer-group-header-row">
                  <button
                    type="button"
                    className="explorer-group-btn"
                    onClick={() => toggleGroup("bt")}
                  >
                    <Chevron open={openGroups.bt} />
                    <span>BT — Baixa tensão</span>
                    <span className="explorer-group-count">{btBuses.length}</span>
                  </button>
                  <button
                    type="button"
                    className="explorer-add-bus-btn"
                    onClick={() => onAddBus?.()}
                    title="Adicionar novo barramento"
                  >
                    + Barramento
                  </button>
                </div>
                {openGroups.bt && (
                  <div className="explorer-children">
                    {btBuses.length === 0 ? (
                      <div className="explorer-empty">Sem barramentos BT</div>
                    ) : (
                      btBuses.map(renderBusBranch)
                    )}
                  </div>
                )}
              </div>

              {/* MT */}
              <div className="explorer-group">
                <button
                  type="button"
                  className="explorer-group-btn"
                  onClick={() => toggleGroup("mt")}
                >
                  <Chevron open={openGroups.mt} />
                  <span>MT — Média tensão</span>
                  <span className="explorer-group-count">{mtBuses.length}</span>
                </button>
                {openGroups.mt && (
                  <div className="explorer-children">
                    {mtBuses.length === 0 ? (
                      <div className="explorer-empty">Sem barramentos MT</div>
                    ) : (
                      mtBuses.map(renderBusBranch)
                    )}
                  </div>
                )}
              </div>

              {/* Acesso rápido (Fase 1) */}
              <div className="explorer-group">
                <button
                  type="button"
                  className="explorer-group-btn"
                  onClick={() => toggleGroup("quick")}
                >
                  <Chevron open={openGroups.quick} />
                  <span>Acesso rápido (Fase 1)</span>
                </button>
                {openGroups.quick && (
                  <div className="explorer-children">
                    <div className="explorer-sublabel">BT (NBR 5410)</div>
                    {btTools.map((tool) => {
                      const tActive =
                        activeNav?.kind === "tool" && activeNav?.id === tool.id;
                      return (
                        <button
                          key={tool.id}
                          type="button"
                          className={`explorer-node explorer-leaf ${
                            tActive ? "active" : ""
                          }`}
                          onClick={() =>
                            onSelectNav({ kind: "tool", id: tool.id })
                          }
                        >
                          <span className="explorer-node-label">
                            {tool.label}
                          </span>
                        </button>
                      );
                    })}

                    <div className="explorer-sublabel">MT (NBR 14039)</div>
                    {mtTools.map((tool) => {
                      const tActive =
                        activeNav?.kind === "tool" && activeNav?.id === tool.id;
                      return (
                        <button
                          key={tool.id}
                          type="button"
                          className={`explorer-node explorer-leaf ${
                            tActive ? "active" : ""
                          }`}
                          onClick={() =>
                            onSelectNav({ kind: "tool", id: tool.id })
                          }
                        >
                          <span className="explorer-node-label">
                            {tool.label}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            </nav>
          </div>

          <div className="sidebar-footer">
            <div
              className="sidebar-save-status"
              title="Use Baixar cópia para salvar em arquivo"
            >
              <span className="save-status-dot" />
              <span>
                Salvo localmente{lastSavedAt ? ` · ${lastSavedAt}` : ""}
              </span>
            </div>
            <button
              type="button"
              className="footer-link"
              onClick={onExportJson}
              disabled={!project}
            >
              Baixar cópia (.json)
            </button>
            <button
              type="button"
              className="footer-link"
              onClick={onTriggerImport}
            >
              Importar cópia
            </button>
          </div>
        </>
      )}
    </aside>
  );
}
