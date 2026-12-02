/* Regras de compatibilidade dos gráficos. Espelham analysis.py, e tests/test_graficos.py confere as duas. */
import { mapLevel } from "./mapas.js";
export const MAX_SLICES = 6;
const NOT_PART_OF_WHOLE = /\b(avg|mean|median|quantile\w*|approx_quantile|stddev\w*|var_\w+|corr|min|max)\s*\(/i;
const PERIOD_LABEL = /^\d{4}(-\d{2}(-\d{2})?)?([ T].*)?$/;
const NAMES = {
  barra: "Barras horizontais", coluna: "Colunas", linha: "Linha", area: "Área", histograma: "Histograma", rosca: "Rosca (partes do total)", tabela: "Tabela",
  mosaico: "Mosaico (partes do total)", dispersao: "Dispersão com tendência", calor: "Mapa de calor", caixa: "Caixa (distribuição por grupo)",
  pareto: "Pareto (barras e % acumulado)", mapa: "Mapa do Brasil", cascata: "Cascata (o que somou e o que tirou)", degrau: "Curva em degraus", referencia: "Colunas com o esperado", funil: "Funil de etapas",
};
/* Formas especiais: definidas pela analise que gerou o painel. Espelha SHAPES em analysis.py. */
export const SHAPES = {
  dispersao: { colunas: 2, outros: [] },
  calor: { colunas: 3, outros: [] },
  caixa: { exige: ["p5", "q1", "mediana", "q3", "p95"], outros: ["barra"] },
  pareto: { exige: ["acumulado_pct"], outros: ["barra", "coluna"] },
  cascata: { exige: ["etapa"], outros: [] },
  degrau: { colunas: 2, outros: ["linha"] },
  referencia: { colunas: 3, outros: ["coluna"] },
  funil: { exige: ["pct_inicio", "pct_anterior"], outros: ["barra"] },
};

export function shapeOf(panel, result) {
  const shape = panel.visual?.forma;
  if (!SHAPES[shape]) return null;
  const rule = SHAPES[shape];
  const columns = result?.colunas || [];
  const rows = result?.linhas || [];
  if ((rule.exige || []).some((name) => !columns.includes(name))) return null;
  if (rule.colunas) {
    const numeric = (index) => rows.some((row) => isNumber(row[index]));
    if (columns.length < rule.colunas || !numeric(rule.colunas - 1)) return null;
    if ((shape === "dispersao" || shape === "degrau") && !numeric(0)) return null;
    if (shape === "referencia" && !numeric(1)) return null;
  }
  return shape;
}
const isNumber = (value) => typeof value === "number";

export function chartSeries(panel, result, applyLimit = true) {
  const columns = result?.colunas || [];
  if (columns.length < 2 || !result?.linhas?.length) return null;
  const visual = panel.visual || {};
  const x = columns.includes(visual.x) ? columns.indexOf(visual.x) : 0;
  const numeric = columns.map((_, index) => index).filter((index) => index !== x && result.linhas.some((row) => isNumber(row[index])));
  if (!numeric.length) return null;
  const wanted = columns.indexOf(visual.y);
  const y = numeric.includes(wanted) ? wanted : numeric[0];
  let rows = result.linhas.filter((row) => isNumber(row[y])).map((row) => [row[x], row[y], row]);
  if (visual.ordem === "maior") rows = [...rows].sort((a, b) => b[1] - a[1]);
  if (visual.ordem === "menor") rows = [...rows].sort((a, b) => a[1] - b[1]);
  if (visual.ordem === "rotulo") rows = [...rows].sort((a, b) => (isNumber(a[0]) && isNumber(b[0]) ? a[0] - b[0] : String(a[0]).localeCompare(String(b[0]), "pt-BR", { numeric: true })));
  const total = rows.length;
  if (applyLimit && visual.limite) rows = rows.slice(0, visual.limite);
  return { rotulos: rows.map((row) => row[0]), valores: rows.map((row) => row[1]), linhas: rows.map((row) => row[2]), total, x: columns[x], y: columns[y], numericas: numeric.map((index) => columns[index]) };
}

export const isPercentColumn = (name) => /(^|_)(percentual|pct)$/.test(String(name || ""));
// Contagens nunca levam o simbolo da moeda: 120 clientes, e nao R$ 120.
export const isCountColumn = (name) => /^(registros|itens|clientes|pedidos|comentarios|ocorrencias|recencia_dias)$/.test(String(name || ""));
export const MIN_GROUP = 30;

/* Grupos pequenos demais para confiar na media. Espelha small_groups em report.py. */
export function smallGroups(panel, result) {
  const columns = result?.colunas || [];
  const index = columns.indexOf("registros");
  if (index < 0 || panel.visual?.y === "registros") return 0;
  return (result.linhas || []).filter((row) => isNumber(row[index]) && row[index] < MIN_GROUP).length;
}

/* Meta com semaforo. Espelha target_status em acompanhamento.py. */
export function targetStatus(value, target) {
  if (!isNumber(value) || !target) return null;
  const margin = Math.abs(target.valor) * (target.tolerancia ?? 5) / 100;
  const state = target.sentido === "menor"
    ? (value <= target.valor ? "verde" : value <= target.valor + margin ? "amarelo" : "vermelho")
    : (value >= target.valor ? "verde" : value >= target.valor - margin ? "amarelo" : "vermelho");
  return { situacao: state, texto: { verde: "Na meta", amarelo: "Perto da meta", vermelho: "Fora da meta" }[state] };
}

export function columnValue(result, name) {
  const columns = result?.colunas || [];
  const index = columns.includes(name) ? columns.indexOf(name) : name === "valor" ? 0 : -1;
  const value = index >= 0 ? result?.linhas?.[0]?.[index] : null;
  return isNumber(value) ? value : null;
}

/* Meses recentes contra a referencia: pontos percentuais para %, variacao relativa para o resto. */
export function recentChange(result, percent) {
  const recent = columnValue(result, "recente");
  const before = columnValue(result, "anterior");
  if (recent === null || before === null) return null;
  if (percent) return recent - before;
  return before === 0 ? null : ((recent - before) / Math.abs(before)) * 100;
}

export function isPartOfWhole(panel, values) {
  // Sem consulta (resultado de um modelo), nao ha como saber se os valores somam um todo.
  return values.length >= 2 && Math.min(...values) >= 0 && values.reduce((sum, value) => sum + value, 0) > 0 && !!panel.sql && !NOT_PART_OF_WHOLE.test(panel.sql || "");
}

export function labelKind(labels) {
  if (labels.length && labels.every(isNumber)) return "faixa";
  const temporal = (item) => { const text = String(item); const year = Number(text.slice(0, 4)); return PERIOD_LABEL.test(text) && year >= 1900 && year <= 2100; };
  return labels.length && labels.every(temporal) ? "tempo" : "categoria";
}

export function compatibleCharts(panel, result) {
  const series = chartSeries(panel, result, false);
  if (!series || series.valores.length < 2) return ["tabela"];
  const shape = shapeOf(panel, result);
  if (shape) return [shape, ...SHAPES[shape].outros, "tabela"];
  if (Array.isArray(panel.visual?.series) && panel.visual.series.length >= 2) return ["linha", "tabela"];
  const kind = labelKind(series.rotulos);
  if (kind === "tempo") return ["linha", "area", "coluna", "tabela"];
  // Estados ou códigos IBGE de município: mapa. Códigos numéricos não são faixa, então nada de histograma.
  const area = mapLevel(series.rotulos, series.x);
  if (area && kind === "faixa") return ["barra", "coluna", "mapa", "tabela"];
  if (kind === "faixa") return ["histograma", "coluna", "linha", "tabela"];
  const charts = ["barra", "coluna"];
  const whole = isPartOfWhole(panel, series.valores);
  if (series.valores.length <= MAX_SLICES && whole) charts.push("rosca");
  // Mosaico: partes de um todo com mais fatias do que a rosca comporta.
  if (whole && series.valores.length >= 3) charts.push("mosaico");
  if (area) charts.push("mapa");
  return [...charts, "tabela"];
}

export function resolveChart(panel, result) {
  const options = compatibleCharts(panel, result);
  return options.includes(panel.tipo) ? panel.tipo : options[0];
}

export const chartChoices = (panel, result) => compatibleCharts(panel, result).map((value) => ({ value, label: NAMES[value] }));
