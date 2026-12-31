/**
 * Fonte única dos 5 estados normativos do EngCalc (M19+).
 *
 * Estados: atende | atende_sob_premissas | nao_atende | nao_verificado | indeterminado
 * Qualquer entrada vazia/desconhecida vira "idle" (pendente).
 */

export const STATUS_COLOR = {
  atende: "#d7f85a",
  atende_sob_premissas: "#fbbf24",
  nao_verificado: "#fbbf24",
  nao_atende: "#f87171",
  indeterminado: "#94a3b8",
};

export const STATUS_DOT_COLOR = {
  atende: "#84cc16",
  atende_sob_premissas: "#f59e0b",
  nao_verificado: "#f59e0b",
  nao_atende: "#ef4444",
  indeterminado: "#94a3b8",
};

export function normalizeStatus(raw) {
  if (raw == null || raw === "") return "idle";
  const cleaned = String(raw).trim().toLowerCase();
  if (
    cleaned === "indeterminado" ||
    cleaned === "indeterminado_tolerancia" ||
    cleaned === "indeterminado_por_tolerancia"
  ) {
    return "indeterminado";
  }
  if (
    cleaned === "atende" ||
    cleaned === "atende_sob_premissas" ||
    cleaned === "nao_atende" ||
    cleaned === "nao_verificado"
  ) {
    return cleaned;
  }
  return "idle";
}

export function statusPillInfo(raw) {
  const status = normalizeStatus(raw);
  if (status === "atende") return { cls: "ok", text: "Atende" };
  if (status === "atende_sob_premissas")
    return { cls: "warn", text: "Premissas" };
  if (status === "nao_atende") return { cls: "fail", text: "Revisar" };
  if (status === "nao_verificado")
    return { cls: "neutral", text: "Não verificado" };
  if (status === "indeterminado")
    return { cls: "indeterminate", text: "Indeterminado" };
  return { cls: "idle", text: "Pendente" };
}
