/* Regras de compatibilidade dos gráficos. Espelham analysis.py, e tests/test_graficos.py confere as duas. */
export const MAX_SLICES = 6;
const NOT_PART_OF_WHOLE = /\b(avg|mean|median|quantile\w*|approx_quantile|stddev\w*|var_\w+|corr|min|max)\s*\(/i;
const PERIOD_LABEL = /^\d{4}(-\d{2}(-\d{2})?)?([ T].*)?$/;
const NAMES = { barra: "Barras horizontais", coluna: "Colunas", linha: "Linha", area: "Área", histograma: "Histograma", rosca: "Rosca (partes do total)", tabela: "Tabela" };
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

export function isPartOfWhole(panel, values) {
  return values.length >= 2 && Math.min(...values) >= 0 && values.reduce((sum, value) => sum + value, 0) > 0 && !NOT_PART_OF_WHOLE.test(panel.sql || "");
}

export function labelKind(labels) {
  if (labels.length && labels.every(isNumber)) return "faixa";
  const temporal = (item) => { const text = String(item); const year = Number(text.slice(0, 4)); return PERIOD_LABEL.test(text) && year >= 1900 && year <= 2100; };
  return labels.length && labels.every(temporal) ? "tempo" : "categoria";
}

export function compatibleCharts(panel, result) {
  const series = chartSeries(panel, result, false);
  if (!series || series.valores.length < 2) return ["tabela"];
  const kind = labelKind(series.rotulos);
  if (kind === "tempo") return ["linha", "area", "coluna", "tabela"];
  if (kind === "faixa") return ["histograma", "coluna", "linha", "tabela"];
  const charts = ["barra", "coluna"];
  if (series.valores.length <= MAX_SLICES && isPartOfWhole(panel, series.valores)) charts.push("rosca");
  return [...charts, "tabela"];
}

export function resolveChart(panel, result) {
  const options = compatibleCharts(panel, result);
  return options.includes(panel.tipo) ? panel.tipo : options[0];
}

export const chartChoices = (panel, result) => compatibleCharts(panel, result).map((value) => ({ value, label: NAMES[value] }));
