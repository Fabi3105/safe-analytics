/* Progresso das tarefas longas: o servidor informa percentual e etapa, sem dados. */
import { IDIOMA_PADRAO, numero } from "./formato.js";
const listeners = new Set();
const running = new Map();
export const onProgress = (listener) => { listeners.add(listener); return () => listeners.delete(listener); };
const emit = () => { const items = [...running.values()].filter((item) => item.visivel); listeners.forEach((listener) => listener(items[items.length - 1] || null)); };
const newToken = () => (globalThis.crypto?.randomUUID ? crypto.randomUUID().replaceAll("-", "") : `${Date.now()}${Math.random().toString(36).slice(2)}`);

function track(token) {
  const state = { percentual: 0, etapa: "Processando", inicio: Date.now(), visivel: false };
  running.set(token, state);
  let timer = null;
  const poll = async () => {
    if (!running.has(token)) return;
    state.visivel = true;
    try {
      const response = await fetch(`/api/progresso/${token}`, { credentials: "same-origin" });
      if (response.ok) Object.assign(state, await response.json(), { visivel: true });
    } catch { /* a barra continua com a ultima etapa conhecida */ }
    if (running.has(token)) { emit(); timer = setTimeout(poll, 600); }
  };
  timer = setTimeout(poll, 400);
  return () => { clearTimeout(timer); running.delete(token); emit(); };
}

async function call(method, url, body, quiet = false) {
  // `quiet`: sem barra de progresso, para esperas que dependem do usuario, como a janela de pastas.
  const token = method === "GET" || quiet ? null : newToken();
  const stop = token ? track(token) : () => {};
  try {
    const headers = body === undefined ? {} : { "Content-Type": "application/json" };
    if (token) headers["X-Progresso"] = token;
    const response = await fetch(url, { method, credentials: "same-origin", headers, body: body === undefined ? undefined : JSON.stringify(body) });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = typeof data.detail === "string" ? data.detail : "Não foi possível concluir.";
      const error = new Error(detail);
      error.status = response.status;
      // Cofre fechado (por inatividade ou pelo botao Bloquear): a tela volta para a senha.
      if (response.status === 403 && detail === "Cofre bloqueado.") window.dispatchEvent(new Event("cofre-bloqueado"));
      throw error;
    }
    return data;
  } finally {
    stop();
  }
}

export const api = {
  get: (url) => call("GET", url),
  post: (url, body = {}, quiet = false) => call("POST", url, body, quiet),
  put: (url, body) => call("PUT", url, body),
  patch: (url, body) => call("PATCH", url, body),
  del: (url) => call("DELETE", url),
};

export const fileToBase64 = (file) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = () => reject(new Error("Não foi possível ler o arquivo."));
    reader.readAsDataURL(file);
  });

// A NOTACAO COMPACTA fica no `Intl` e nao no modulo de formato, declarado: a palavra da unidade
// ("mil", "mi", "bi") e TEXTO DE INTERFACE, e texto e o passo 6. O que o modulo de formato da a ela
// e o idioma, para a escolha do idioma continuar morando num lugar so.
const compact = new Intl.NumberFormat(IDIOMA_PADRAO, { notation: "compact", maximumFractionDigits: 1 });

export const fmt = (value) => {
  if (value === null || value === undefined) return "–";
  if (typeof value === "boolean") return value ? "Sim" : "Não";
  return typeof value === "number" ? numero(value, 2, { minimo: 0 }) : String(value);
};
export const fmtCompact = (value) => (typeof value === "number" ? compact.format(value) : String(value ?? "–"));
// `fmtDate` NAO passa por `formato.data_hora`, e isso foi MEDIDO, nao suposto: em pt-BR,
// `toLocaleString` com `dateStyle`/`timeStyle` escreve "31/12/2026, 20:45", com virgula entre a data
// e a hora, e o `%d/%m/%Y %H:%M` do documento escreve "31/12/2026 23:45", com espaco. Unificar as
// duas MUDARIA texto em portugues na tela, e esta PR nao muda texto em portugues. A divergencia tem
// caso executavel em `tests/test_formato.py` e e eixo do passo 6 ou 7, nao deste.
// O que o modulo de formato da aqui e o idioma, que deixa de estar escrito a mao.
export const fmtDate = (value) => (value ? new Date(value).toLocaleString(IDIOMA_PADRAO, { dateStyle: "short", timeStyle: "short" }) : "–");
export const fmtSize = (bytes) => {
  if (bytes === null || bytes === undefined) return "";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let size = bytes;
  let unit = 0;
  while (size >= 1024 && unit < units.length - 1) {
    size /= 1024;
    unit += 1;
  }
  return `${numero(size, 2, { minimo: 0 })} ${units[unit]}`;
};
