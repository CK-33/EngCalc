/**
 * Wrapper com timeout para fetch.
 * Lança erro legível em PT-BR quando o tempo esgota.
 */

export function fetchWithTimeout(url, options = {}, timeoutMs = 8000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  return fetch(url, { ...options, signal: controller.signal })
    .then((res) => {
      clearTimeout(timer);
      return res;
    })
    .catch((err) => {
      clearTimeout(timer);
      if (err.name === "AbortError") {
        throw new Error("Tempo limite esgotado ao comunicar com a API");
      }
      throw err;
    });
}
