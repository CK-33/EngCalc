import { normalizeStatus, statusPillInfo } from "./status.js";

const DASH = "—";

export function escapeHtml(value) {
  return String(value ?? DASH).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[char]);
}

function value(obj, ...keys) {
  for (const key of keys) {
    const current = obj?.[key];
    if (current !== null && current !== undefined && current !== "") return current;
  }
  return DASH;
}

function format(valueToFormat, digits = 2) {
  if (typeof valueToFormat !== "number" || !Number.isFinite(valueToFormat)) return valueToFormat === DASH ? DASH : DASH;
  return valueToFormat.toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function cell(content) { return `<td>${escapeHtml(content)}</td>`; }
function row(cells) { return `<tr>${cells.map(cell).join("")}</tr>`; }
function table(headers, rows, empty = "Sem dados calculados.") {
  return `<div class="table-wrap"><table><thead><tr>${headers.map((h) => `<th>${escapeHtml(h)}</th>`).join("")}</tr></thead><tbody>${rows.length ? rows.join("") : `<tr><td colspan="${headers.length}" class="empty">${escapeHtml(empty)}</td></tr>`}</tbody></table></div>`;
}

function statusText(raw) { return statusPillInfo(raw).text; }

export function buildCalculationReportHtml({ project = {}, busLoads = {}, calcMap = {}, safetyMap = {}, scenarios = [] } = {}) {
  const buses = Array.isArray(project?.buses) ? project.buses : [];
  const circuits = Array.isArray(project?.circuits) ? project.circuits : [];
  const cables = Array.isArray(project?.cables) ? project.cables : [];
  const busById = Object.fromEntries(buses.map((bus) => [bus.id, bus]));
  const cableById = Object.fromEntries(cables.map((cable) => [cable.id, cable]));
  const states = ["atende", "atende_sob_premissas", "nao_atende", "nao_verificado", "indeterminado"];
  const counts = Object.fromEntries(states.map((state) => [state, 0]));
  const circuitStatus = (id) => safetyMap?.[id]?.status || calcMap?.[id]?.status || "nao_verificado";
  circuits.forEach((circuit) => { const state = normalizeStatus(circuitStatus(circuit.id)); if (state in counts) counts[state] += 1; });

  const busRows = buses.map((bus) => {
    const load = busLoads?.[bus.id];
    return row([bus.id, bus.name, bus.level, format(bus.voltage_kv, 3), bus.system,
      format(load?.p_total_kw), format(load?.q_total_kvar), format(load?.s_total_kva),
      format(load?.power_factor), format(load?.i_total_a)]);
  });
  const calcRows = circuits.map((circuit) => {
    const calc = calcMap?.[circuit.id];
    const summary = calc?.summary || {};
    const cable = cableById[circuit.cable_id];
    const origin = busById[circuit.from_bus_id]?.name || circuit.from_bus_id || DASH;
    return row([circuit.name || circuit.id, value(calc, "level") === DASH ? (busById[circuit.from_bus_id]?.level || DASH) : calc.level,
      origin, format(value(calc, "design_current_a")), format(value(summary, "selected_section_mm2", "cable_section_mm2") === DASH ? value(cable, "section_mm2") : value(summary, "selected_section_mm2", "cable_section_mm2")),
      format(value(summary, "dv_pct")), format(value(summary, "l_max_m")), format(cable?.length_m ?? DASH), statusText(circuitStatus(circuit.id))]);
  });

  const safetyRows = circuits.map((circuit) => {
    const report = safetyMap?.[circuit.id];
    const checks = report?.checks && Object.keys(report.checks).length
      ? Object.entries(report.checks).map(([key, val]) => `${key}: ${typeof val === "object" ? JSON.stringify(val) : val}`).join("; ")
      : "não verificado no motor atual";
    return row([circuit.name || circuit.id, statusText(circuitStatus(circuit.id)), checks]);
  });
  const starts = circuits.flatMap((circuit) => (safetyMap?.[circuit.id]?.starting_scenarios || []).map((scenario) => {
    const hasFlags = typeof scenario?.voltage_ok === "boolean" && typeof scenario?.torque_ok === "boolean";
    const startStatus = hasFlags
      ? (scenario.voltage_ok && scenario.torque_ok ? "Atende" : "Não atende")
      : "Pendente";
    return row([
      circuit.name || circuit.id,
      value(scenario, "method", "method_name"),
      format(value(scenario, "delta_v_exact_pct")),
      format(value(scenario, "est_accel_time_s")),
      startStatus,
    ]);
  }));

  const scenarioRows = scenarios.map((scenario) => row([
    scenario.name || DASH, statusText(scenario.overallStatus), scenario.lastRunAt || DASH,
  ]));
  const pendingCircuits = circuits.filter((c) => ["nao_verificado", "atende_sob_premissas"].includes(normalizeStatus(circuitStatus(c.id))));
  const pendingList = pendingCircuits.length
    ? `<ul>${pendingCircuits.map((c) => `<li>${escapeHtml(c.name || c.id)} — ${escapeHtml(statusText(circuitStatus(c.id)))}</li>`).join("")}</ul>`
    : `<p>Nenhum circuito classificado como não verificado ou atendido sob premissas nos resultados disponíveis.</p>`;
  const emittedAt = new Date().toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "medium" });
  const summary = states.map((state) => `<span class="state"><b>${escapeHtml(statusText(state))}</b><strong>${counts[state]}</strong></span>`).join("");

  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Memória de cálculo — ${escapeHtml(project.name || DASH)}</title><style>
@page { size: A4; margin: 16mm 14mm; }
:root{color-scheme:light;font-family:Arial,Helvetica,sans-serif;color:#182521;background:#fff;font-variant-numeric:tabular-nums}*{box-sizing:border-box}body{margin:0;font-size:10pt;line-height:1.45}.toolbar{position:sticky;top:0;z-index:2;background:#f5f8f6;border-bottom:1px solid #dfe8e3;padding:12px 5vw;display:flex;justify-content:flex-end}.toolbar button{border:0;border-radius:9px;background:#d7f85a;color:#063528;font-weight:700;padding:11px 16px;cursor:pointer}.cover{background:#063528;color:#fff;padding:30px 28px 24px;border-bottom:7px solid #d7f85a;margin-bottom:22px}.eyebrow{font-size:9pt;letter-spacing:.12em;text-transform:uppercase;color:#d7f85a;font-weight:700}.cover h1{font-size:25pt;line-height:1.12;margin:10px 0}.cover p{margin:4px 0;color:#dce9e3}.meta-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:20px}.meta{background:#ffffff12;border:1px solid #ffffff26;border-radius:7px;padding:8px}.meta b{display:block;color:#c8d8d0;font-size:8pt;margin-bottom:3px}.states{display:flex;flex-wrap:wrap;gap:7px;margin:10px 0 20px}.state{display:inline-flex;align-items:center;gap:10px;padding:6px 9px;border:1px solid #dce6e0;border-radius:7px;background:#f7faf8}.state strong{color:#063528}.section{margin:20px 0;break-inside:avoid;page-break-inside:avoid}.section h2{font-size:14pt;color:#063528;border-bottom:2px solid #d7f85a;padding-bottom:6px;margin:0 0 10px}.section p{margin:7px 0}.table-wrap{width:100%;overflow:visible}table{border-collapse:collapse;width:100%;font-size:8pt}th{background:#e9f1ed;color:#063528;text-align:left;font-weight:700}th,td{border:1px solid #dce5df;padding:6px 5px;vertical-align:top;overflow-wrap:anywhere}tbody tr:nth-child(even){background:#fafcfb}.empty{text-align:center;color:#64756c;padding:12px}.note{background:#f3f7f4;border-left:4px solid #d7f85a;padding:10px 12px}.footer{border-top:1px solid #dce5df;margin-top:24px;padding-top:10px;color:#617168;font-size:8pt}@media print{.no-print{display:none!important}body{font-size:9pt}.cover{break-inside:avoid;page-break-inside:avoid}table{font-size:7.5pt}thead{display:table-header-group}tr{break-inside:avoid;page-break-inside:avoid}.table-wrap{overflow:visible}}
</style></head><body><div class="toolbar no-print"><button onclick="window.print()">Imprimir / Salvar em PDF</button></div><header class="cover"><div class="eyebrow">EngCalc · Memória de cálculo</div><h1>${escapeHtml(project.name || DASH)}</h1><p>Relatório técnico rastreável · emissão ${escapeHtml(emittedAt)}</p><div class="meta-grid"><div class="meta"><b>project_id</b>${escapeHtml(project.project_id || DASH)}</div><div class="meta"><b>schema_version</b>${escapeHtml(project.schema_version || DASH)}</div><div class="meta"><b>Instalação</b>${buses.filter((b) => b.level === "BT").length} BT · ${buses.filter((b) => b.level === "MT").length} MT · ${circuits.length} circuitos</div></div></header><main><section class="section"><h2>Resumo dos estados normativos</h2><div class="states">${summary}</div><p>Estados exibidos conforme classificação retornada pelos resultados disponíveis.</p></section><section class="section"><h2>Barramentos e Agregação P + jQ</h2>${table(["ID", "Nome", "Nível", "Tensão (kV)", "Sistema", "P (kW)", "Q (kVAR)", "S (kVA)", "FP", "Corrente (A)"], busRows)}</section><section class="section"><h2>Dimensionamento &amp; Queda de Tensão (M15)</h2>${table(["Circuito", "Nível", "Origem", "Ib (A)", "Seção (mm²)", "ΔV (%)", "L máx (m)", "Comprimento (m)", "Estado"], calcRows)}</section><section class="section"><h2>Segurança, Partida &amp; Proteção (M16)</h2>${table(["Circuito", "Estado", "Verificações (checks)"], safetyRows)}<h3>Partida de motores</h3>${table(["Circuito", "Método", "ΔV Fasorial (%)", "t_acc (s)", "Resultado"], starts, "Sem cenários de partida disponíveis no motor atual.")}</section>${scenarios.length ? `<section class="section"><h2>Cenários salvos</h2>${table(["Nome", "Status geral", "Última execução"], scenarioRows)}</section>` : ""}<section class="section"><h2>Premissas, Limitações &amp; Rastreabilidade</h2><div class="note"><p>Este relatório reflete os resultados calculados pelo motor Python EngCalc (M14–M16) disponíveis nesta sessão. A completude documental não equivale a conformidade normativa; a classificação apresentada é a retornada pelos módulos e não substitui verificação técnica.</p><p>Campos sem resultado são apresentados como “—”; verificações sem dados são identificadas como “não verificado no motor atual”.</p></div><h3>Circuitos a acompanhar</h3>${pendingList}</section></main><footer class="footer">EngCalc · Relatório emitido em ${escapeHtml(emittedAt)} · Dados de projeto e resultados disponíveis na bancada</footer></body></html>`;
}

function reportFilename(project) {
  const slug = String(project?.name || project?.project_id || "projeto").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return `memoria-calculo-${slug || "projeto"}.html`;
}

export function downloadReportHtml(params = {}) {
  const html = buildCalculationReportHtml(params);
  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = reportFilename(params.project);
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  return link.download;
}

export function openPrintableReport(params = {}) {
  const html = buildCalculationReportHtml(params);
  const popup = window.open("", "_blank");
  if (!popup) {
    downloadReportHtml(params);
    window.alert("O navegador bloqueou a janela de impressão. A memória de cálculo foi baixada em HTML para abrir e imprimir.");
    return false;
  }
  popup.document.open();
  popup.document.write(html);
  popup.document.close();
  return true;
}
