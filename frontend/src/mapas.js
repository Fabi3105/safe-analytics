/* Reconhecimento de estados e municipios. Espelha src/safe_analytics/mapas.py, e tests/test_mapas.py confere os dois. */
import { MUNICIPIOS } from "./municipios.js";

export const MIN_AREAS = 5;
const MIN_SHARE = 0.9;
export const UF_CODES = {
  RO: "11", AC: "12", AM: "13", RR: "14", PA: "15", AP: "16", TO: "17", MA: "21", PI: "22", CE: "23", RN: "24",
  PB: "25", PE: "26", AL: "27", SE: "28", BA: "29", MG: "31", ES: "32", RJ: "33", SP: "35", PR: "41", SC: "42",
  RS: "43", MS: "50", MT: "51", GO: "52", DF: "53",
};
const UF_NAMES = {
  rondonia: "11", acre: "12", amazonas: "13", roraima: "14", para: "15", amapa: "16", tocantins: "17", maranhao: "21",
  piaui: "22", ceara: "23", "rio grande do norte": "24", paraiba: "25", pernambuco: "26", alagoas: "27", sergipe: "28",
  bahia: "29", "minas gerais": "31", "espirito santo": "32", "rio de janeiro": "33", "sao paulo": "35", parana: "41",
  "santa catarina": "42", "rio grande do sul": "43", "mato grosso do sul": "50", "mato grosso": "51", goias: "52", "distrito federal": "53",
};
const CODE_PATTERN = /^\d{6,7}$/;
const UF_NUMBERS = new Set(Object.values(UF_CODES));
// Código numérico de UF (11 a 53) só vale quando o nome da coluna diz que é UF: 11 a 53 também podem ser idades.
const UF_COLUMN = /(^|_)(uf|estado|cod_?uf|co_?uf|sg_?uf|sigla_?uf|unidade_?federativa)(_|$)/i;
let codes = null;

function municipalityCodes() {
  if (!codes) {
    codes = new Map();
    for (const code of MUNICIPIOS) { codes.set(code, code); codes.set(code.slice(0, 6), code); }
  }
  return codes;
}

const plain = (text) => text.normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase().split(/\s+/).filter(Boolean).join(" ");

export function ufCode(label, numeric = false) {
  if (numeric && (typeof label === "number" || typeof label === "string")) {
    let text = String(label).trim();
    if (text.endsWith(".0")) text = text.slice(0, -2);
    if (UF_NUMBERS.has(text)) return text;
  }
  if (typeof label !== "string") return null;
  const text = label.trim();
  return UF_CODES[text.toUpperCase()] || UF_NAMES[plain(text)] || null;
}

export function municipalityCode(label) {
  if (typeof label === "boolean" || (typeof label !== "string" && typeof label !== "number")) return null;
  const text = String(label).trim();
  return CODE_PATTERN.test(text) ? municipalityCodes().get(text) || null : null;
}

/* Estado ou município: ao menos 5 áreas diferentes e 90% dos rótulos reconhecidos (o resto fica fora do mapa, como o exterior). */
export function mapLevel(labels, name = null) {
  const values = labels.filter((label) => label !== null && label !== undefined && label !== "");
  const numeric = !!name && UF_COLUMN.test(String(name));
  for (const [level, recognize] of [["uf", (label) => ufCode(label, numeric)], ["municipio", municipalityCode]]) {
    const found = values.map(recognize).filter(Boolean);
    if (new Set(found).size >= MIN_AREAS && found.length >= MIN_SHARE * values.length) return level;
  }
  return null;
}

// Com o nível já decidido, o código numérico de UF pode ser lido sem ambiguidade.
export const areaCode = (label, level) => (level === "uf" ? ufCode(label, true) : municipalityCode(label));
