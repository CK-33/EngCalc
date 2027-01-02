/**
 * Conversor/layout determinístico do grafo unifilar `engcalc.project.v1`.
 * Puro JS, sem dependências externas.
 */

function fmtPowerLabel(circuit, motorMap) {
  if (circuit.kind === "motor" && circuit.motor_id && motorMap[circuit.motor_id]) {
    const kw = motorMap[circuit.motor_id].mechanical_power_kw;
    return `${kw} kW`;
  }
  if (typeof circuit.active_power_kw === "number" && circuit.active_power_kw > 0) {
    return `${circuit.active_power_kw} kW`;
  }
  return "";
}

function fmtVoltage(kv) {
  if (typeof kv !== "number" || Number.isNaN(kv)) return "";
  if (kv >= 1) return `${String(kv).replace(".", ",")} kV`;
  return `${Math.round(kv * 1000)} V`;
}

function busLabel(bus) {
  const voltage = fmtVoltage(bus.voltage_kv);
  const normalizedName = bus.name.replace(/\s+/g, "").toLocaleLowerCase("pt-BR");
  const normalizedVoltage = voltage.replace(/\s+/g, "").toLocaleLowerCase("pt-BR");
  return voltage && !normalizedName.includes(normalizedVoltage)
    ? `${bus.name} · ${voltage}`
    : bus.name;
}

function loadNodeCenters(count, centerX, feederXs) {
  const centers = [];
  const step = 124;
  const feederClearance = 64;

  for (let radius = 0; centers.length < count; radius += 1) {
    const offsets = radius === 0 ? [0] : [-radius * step, radius * step];
    offsets.forEach((offset) => {
      const candidate = centerX + offset;
      const nearFeeder = feederXs.some(
        (feederX) => Math.abs(candidate - feederX) < feederClearance
      );
      const nearNode = centers.some(
        (nodeX) => Math.abs(candidate - nodeX) < step
      );
      if (!nearFeeder && !nearNode && centers.length < count) {
        centers.push(candidate);
      }
    });
  }

  return centers;
}

export function buildUnifilarLayout(project) {
  const buses = Array.isArray(project?.buses) ? project.buses : [];
  const circuits = Array.isArray(project?.circuits) ? project.circuits : [];
  const motors = Array.isArray(project?.motors) ? project.motors : [];

  if (buses.length === 0) {
    return {
      busNodes: [],
      circuitNodes: [],
      edges: [],
      viewBox: "210 24 440 352",
      isEmpty: true,
    };
  }

  const busMap = {};
  buses.forEach((b) => {
    busMap[b.id] = b;
  });

  const motorMap = {};
  motors.forEach((m) => {
    motorMap[m.id] = m;
  });

  // Agrupa circuitos que saem de cada barramento
  const outgoing = {};
  buses.forEach((b) => {
    outgoing[b.id] = [];
  });
  circuits.forEach((c) => {
    if (outgoing[c.from_bus_id]) {
      outgoing[c.from_bus_id].push(c);
    }
  });

  // Calcula profundidade (levelDepth) a partir de upstream_bus_id
  const depthMemo = {};
  const visiting = new Set();
  function getDepth(busId) {
    if (depthMemo[busId] !== undefined) return depthMemo[busId];
    if (visiting.has(busId)) return 0;
    visiting.add(busId);
    const bus = busMap[busId];
    const parentId = bus?.upstream_bus_id;
    const d = parentId && busMap[parentId] ? getDepth(parentId) + 1 : 0;
    visiting.delete(busId);
    depthMemo[busId] = d;
    return d;
  }

  buses.forEach((b) => getDepth(b.id));

  // Agrupa barramentos por camada
  const layers = {};
  buses.forEach((b) => {
    const d = depthMemo[b.id];
    if (!layers[d]) layers[d] = [];
    layers[d].push(b);
  });

  const sortedDepths = Object.keys(layers)
    .map(Number)
    .sort((a, b) => a - b);

  const centerX = 430;
  const topY = 64;
  const layerGap = 118;
  const busHeight = 10;

  // Caso especial: projeto em branco (1 barramento, 0 circuitos)
  if (buses.length === 1 && circuits.length === 0) {
    const only = buses[0];
    return {
      busNodes: [
        {
          id: only.id,
          name: only.name,
          label: busLabel(only),
          level: only.level,
          depth: 0,
          x: centerX - 120,
          y: 170,
          cx: centerX,
          width: 240,
          height: busHeight,
          fill: only.level === "MT" ? "#6ee7b7" : "#34d399",
        },
      ],
      circuitNodes: [],
      edges: [],
      viewBox: "210 24 440 352",
      isEmpty: true,
    };
  }

  // Posiciona barramentos por camada
  const busPos = {};
  const busNodes = [];

  sortedDepths.forEach((depth) => {
    const layerBuses = layers[depth];
    const y = topY + depth * layerGap;
    const count = layerBuses.length;

    layerBuses.forEach((bus, idx) => {
      const outList = outgoing[bus.id] || [];
      const busWidth = Math.max(180, Math.min(340, 120 + outList.length * 90));
      const span = count > 1 ? 260 : 0;
      const cx =
        count === 1
          ? centerX
          : centerX + (idx - (count - 1) / 2) * span;
      const x = cx - busWidth / 2;

      const node = {
        id: bus.id,
        name: bus.name,
        label: busLabel(bus),
        level: bus.level,
        depth,
        x,
        y,
        cx,
        width: busWidth,
        height: busHeight,
        fill: bus.level === "MT" ? "#6ee7b7" : "#34d399",
      };
      busPos[bus.id] = node;
      busNodes.push(node);
    });
  });

  // Posiciona arestas (alimentadores entre barramentos) e nós de carga/motor
  const edges = [];
  const circuitNodes = [];
  const feederXs = circuits
    .filter((c) => c.to_bus_id && busPos[c.to_bus_id])
    .map((c) => busPos[c.to_bus_id].cx);
  let maxY = topY + sortedDepths[sortedDepths.length - 1] * layerGap + 90;

  buses.forEach((bus) => {
    const fromNode = busPos[bus.id];
    const outList = outgoing[bus.id] || [];
    const feederList = outList.filter((c) => c.to_bus_id && busPos[c.to_bus_id]);
    const loadList = outList.filter((c) => !(c.to_bus_id && busPos[c.to_bus_id]));

    // Arestas de alimentação entre barramentos
    feederList.forEach((ct) => {
      const toNode = busPos[ct.to_bus_id];
      const isTrafo =
        fromNode.level === "MT" && toNode.level === "BT";
      edges.push({
        id: ct.id,
        circuitId: ct.id,
        name: ct.name,
        fromBusId: bus.id,
        toBusId: ct.to_bus_id,
        x1: toNode.cx,
        y1: fromNode.y + fromNode.height,
        x2: toNode.cx,
        y2: toNode.y,
        isTrafo,
      });
    });

    // Nós terminais (motores e demais cargas)
    const loadCount = loadList.length;
    if (loadCount > 0) {
      const loadCenters = loadNodeCenters(loadCount, fromNode.cx, feederXs);

      loadList.forEach((ct, idx) => {
        const cx = loadCenters[idx];
        const lineY1 = fromNode.y + fromNode.height;
        const isMotor = ct.kind === "motor";
        const nodeY = lineY1 + (isMotor ? 66 : 62);
        if (nodeY + 46 > maxY) maxY = nodeY + 46;

        circuitNodes.push({
          id: ct.id,
          name: ct.name,
          shortLabel: ct.name.length > 16 ? `${ct.name.slice(0, 15)}…` : ct.name,
          powerLabel: fmtPowerLabel(ct, motorMap),
          kind: ct.kind,
          fromBusId: bus.id,
          isMotor,
          cx,
          lineY1,
          lineY2: isMotor ? nodeY - 24 : nodeY - 22,
          cy: nodeY,
          rectX: cx - 52,
          rectY: nodeY - 22,
          rectW: 104,
          rectH: 44,
        });
      });
    }
  });

  // Ajusta viewBox dinamicamente mantendo largura mínima agradável
  let minX = centerX - 220;
  let maxX = centerX + 220;
  busNodes.forEach((n) => {
    if (n.x - 40 < minX) minX = n.x - 40;
    if (n.x + n.width + 40 > maxX) maxX = n.x + n.width + 40;
  });
  circuitNodes.forEach((n) => {
    if (n.cx - 72 < minX) minX = n.cx - 72;
    if (n.cx + 72 > maxX) maxX = n.cx + 72;
  });

  const vbWidth = Math.max(440, Math.round(maxX - minX));
  const vbHeight = Math.max(352, Math.round(maxY - 24));

  return {
    busNodes,
    circuitNodes,
    edges,
    viewBox: `${Math.round(minX)} 24 ${vbWidth} ${vbHeight}`,
    isEmpty: circuits.length === 0,
  };
}
