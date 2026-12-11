import { BarChart, BoxplotChart, HeatmapChart, LineChart, MapChart, PieChart, ScatterChart, TreemapChart } from "echarts/charts";
import { GraphicComponent, GridComponent, LegendComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import React, { useEffect, useRef, useState } from "react";
import { fmt, fmtCompact } from "./api.js";
import { MAX_SLICES, chartSeries, isCountColumn, isPercentColumn, resolveChart } from "./chartRules.js";
import { loadMesh } from "./malha.js";
import { UF_CODES, areaCode, mapLevel } from "./mapas.js";

echarts.use([BarChart, BoxplotChart, HeatmapChart, LineChart, MapChart, PieChart, ScatterChart, TreemapChart, GraphicComponent, GridComponent, LegendComponent, TooltipComponent, VisualMapComponent, CanvasRenderer]);

const token = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const isNumber = (value) => typeof value === "number";
const labelText = (value) => (isNumber(value) ? fmt(value) : String(value ?? "–"));

const SERIES_NAMES = { realizado: "Realizado", projecao: "Projeção", minimo: "Mínimo provável", maximo: "Máximo provável", valor: "Valor", tendencia: "Tendência", esperado: "Esperado" };
const COLUMN_NAMES = {
  valor: "Valor", registros: "Registros", itens: "Itens", itens_pct: "% dos itens", faturamento: "Faturamento", faturamento_pct: "% do faturamento",
  clientes: "Clientes", recencia_dias: "Recência (dias)", nota_media: "Nota média", atraso_pct: "Atraso (%)", comentarios: "Comentários",
};

function donut(labels, values) {
  let pairs = labels.map((label, index) => [labelText(label), values[index]]).sort((a, b) => b[1] - a[1]);
  if (pairs.length > MAX_SLICES) pairs = [...pairs.slice(0, MAX_SLICES - 1), ["Outros", pairs.slice(MAX_SLICES - 1).reduce((sum, item) => sum + item[1], 0)]];
  return pairs;
}

/* Graficos das analises avancadas: o desenho depende do formato do resultado, conferido por shapeOf. */
function special(kind, panel, result) {
  const columns = result.colunas || [];
  const rows = result.linhas || [];
  const color = token("--series-1");
  const second = token("--series-2");
  const muted = token("--text-muted");
  const grid = token("--grid");
  const axis = token("--axis");
  const surface = token("--surface");
  const ink = token("--text");
  const tooltipBase = { backgroundColor: surface, borderColor: grid, textStyle: { color: ink, fontSize: 12 } };
  const valueAxis = (extra = {}) => ({ type: "value", axisLabel: { color: muted, fontSize: 11, formatter: fmtCompact }, splitLine: { lineStyle: { color: grid } }, nameTextStyle: { color: muted, fontSize: 11 }, ...extra });
  const categoryAxis = (data, extra = {}) => ({ type: "category", data: data.map(labelText), axisLabel: { color: muted, fontSize: 11, hideOverlap: true, width: 96, overflow: "truncate" }, axisLine: { lineStyle: { color: axis } }, axisTick: { show: false }, ...extra });
  const tilted = (count, extra = {}) => ({ axisLabel: { color: muted, fontSize: 11, rotate: count > 6 ? 30 : 0, width: 96, overflow: "truncate" }, ...extra });
  const base = { animationDuration: 250 };
  if (kind === "funil") {
    // Barras centralizadas: a largura e proporcional a quantidade, e o texto diz quanto passou da etapa anterior.
    const at = (name) => columns.indexOf(name);
    const y = panel.visual?.y && at(panel.visual.y) >= 0 ? at(panel.visual.y) : 1;
    const values = rows.map((row) => (isNumber(row[y]) ? row[y] : 0));
    const top = Math.max(...values, 0);
    const previous = at("pct_anterior");
    const start = at("pct_inicio");
    return {
      ...base,
      tooltip: { ...tooltipBase, trigger: "axis", axisPointer: { type: "shadow" },
        formatter: (items) => { const index = items[0].dataIndex; const row = rows[index]; return `${labelText(row[0])}<br/><b>${fmt(row[y])}</b><br/>${fmt(row[start])}% do início · ${fmt(row[previous])}% da etapa anterior`; } },
      grid: { left: 8, right: 150, top: 8, bottom: 8, containLabel: true },
      xAxis: { type: "value", show: false, max: top || 1 },
      yAxis: { ...categoryAxis(rows.map((row) => row[0])), inverse: true, axisLine: { show: false }, axisLabel: { color: ink, fontSize: 11, width: 170, overflow: "break" } },
      series: [
        { type: "bar", stack: "funil", silent: true, itemStyle: { color: "transparent" }, data: values.map((value) => (top - value) / 2) },
        { type: "bar", stack: "funil", barCategoryGap: "18%", itemStyle: { color, borderRadius: 2 }, data: values,
          label: { show: true, position: "right", distance: 0, color: ink, fontSize: 11,
            formatter: (p) => `${fmtCompact(p.value)}${p.dataIndex ? ` · ${fmt(rows[p.dataIndex][previous])}% da anterior` : ""}` } },
      ],
    };
  }
  if (kind === "dispersao") {
    const points = rows.filter((row) => isNumber(row[0]) && isNumber(row[1])).map((row) => [row[0], row[1]]);
    const n = points.length || 1;
    const mx = points.reduce((sum, p) => sum + p[0], 0) / n;
    const my = points.reduce((sum, p) => sum + p[1], 0) / n;
    const sxx = points.reduce((sum, p) => sum + (p[0] - mx) ** 2, 0);
    const slope = sxx ? points.reduce((sum, p) => sum + (p[0] - mx) * (p[1] - my), 0) / sxx : 0;
    const xs = points.map((p) => p[0]);
    const low = Math.min(...xs);
    const high = Math.max(...xs);
    return {
      ...base,
      tooltip: { ...tooltipBase, trigger: "item", formatter: (p) => (p.seriesType === "scatter" ? `${columns[0]}: <b>${fmt(p.value[0])}</b><br/>${columns[1]}: <b>${fmt(p.value[1])}</b>` : "Tendência linear") },
      grid: { left: 8, right: 24, top: 28, bottom: 24, containLabel: true },
      xAxis: valueAxis({ name: columns[0], nameLocation: "middle", nameGap: 26, scale: true }),
      yAxis: valueAxis({ name: columns[1], scale: true }),
      series: [
        { type: "scatter", data: points, symbolSize: 5, itemStyle: { color, opacity: 0.45 } },
        { type: "line", data: [[low, my + slope * (low - mx)], [high, my + slope * (high - mx)]], showSymbol: false, lineStyle: { color: ink, width: 1.5, type: "dashed" } },
      ],
    };
  }
  if (kind === "calor") {
    const ys = [...new Set(rows.map((row) => row[0]))];
    const xs = [...new Set(rows.map((row) => row[1]))];
    const data = rows.filter((row) => isNumber(row[2])).map((row) => [xs.indexOf(row[1]), ys.indexOf(row[0]), row[2], row]);
    const values = data.map((item) => item[2]);
    const low = Math.min(...values);
    const high = Math.max(...values);
    const diverging = low < 0 && high > 0;
    const limit = Math.max(Math.abs(low), Math.abs(high));
    const extra = columns.slice(3);
    return {
      ...base,
      tooltip: { ...tooltipBase, trigger: "item", formatter: (p) => `${labelText(p.data[3][0])} · ${labelText(p.data[3][1])}<br/>${columns[2]}: <b>${fmt(p.data[2])}</b>`
        + extra.map((name, index) => (isNumber(p.data[3][index + 3]) ? `<br/>${COLUMN_NAMES[name] || name}: <b>${fmt(p.data[3][index + 3])}</b>` : "")).join("") },
      grid: { left: 8, right: 16, top: 8, bottom: 52, containLabel: true },
      xAxis: categoryAxis(xs, { axisLabel: { color: muted, fontSize: 11, rotate: xs.length > 6 ? 30 : 0, width: 110, overflow: "truncate", interval: 0 } }),
      yAxis: categoryAxis(ys, { inverse: true, axisLabel: { color: muted, fontSize: 11, width: 130, overflow: "truncate", interval: 0 } }),
      visualMap: { dimension: 2, min: diverging ? -limit : low, max: diverging ? limit : high, calculable: false, orient: "horizontal", left: "center", bottom: 0, itemHeight: 120, itemWidth: 10,
        textStyle: { color: muted, fontSize: 10 }, formatter: (value) => fmtCompact(value), inRange: { color: diverging ? ["#2f6db5", "#f2f1ec", "#c4472f"] : ["#eef3f9", color] } },
      series: [{ type: "heatmap", data, label: { show: data.length <= 120, fontSize: 10, color: "#1b1b1b", formatter: (p) => fmtCompact(p.data[2]) }, itemStyle: { borderColor: surface, borderWidth: 1 } }],
    };
  }
  if (kind === "caixa") {
    const at = (name) => columns.indexOf(name);
    const keys = ["p5", "q1", "mediana", "q3", "p95"].map(at);
    const valid = rows.filter((row) => keys.every((index) => isNumber(row[index])));
    const names = ["5%", "1º quartil", "Mediana", "3º quartil", "95%"];
    return {
      ...base,
      tooltip: { ...tooltipBase, trigger: "item", formatter: (p) => { const row = valid[p.dataIndex]; return `${labelText(row[0])}` + keys.map((index, n) => `<br/>${names[n]}: <b>${fmt(row[index])}</b>`).join("") + (at("registros") >= 0 ? `<br/>Registros: <b>${fmt(row[at("registros")])}</b>` : ""); } },
      grid: { left: 8, right: 12, top: 10, bottom: 4, containLabel: true },
      xAxis: categoryAxis(valid.map((row) => row[0]), tilted(valid.length)),
      yAxis: valueAxis(),
      series: [{ type: "boxplot", data: valid.map((row) => keys.map((index) => row[index])), itemStyle: { color: "rgba(127,127,127,.08)", borderColor: color, borderWidth: 1.5 }, boxWidth: [6, 30] }],
    };
  }
  if (kind === "pareto") {
    const at = (name) => columns.indexOf(name);
    const y = at(panel.visual?.y) > 0 ? at(panel.visual.y) : 1;
    const percent = isPercentColumn(columns[y]);
    return {
      ...base, legend: { top: 0, textStyle: { color: ink, fontSize: 11 }, itemWidth: 14, itemHeight: 8 },
      tooltip: { ...tooltipBase, trigger: "axis", valueFormatter: (value) => `${fmt(value)}${percent ? "%" : ""}` },
      grid: { left: 8, right: 8, top: 30, bottom: 4, containLabel: true },
      xAxis: categoryAxis(rows.map((row) => row[0]), tilted(rows.length)),
      yAxis: [valueAxis(), valueAxis({ min: 0, max: 100, splitLine: { show: false }, axisLabel: { color: muted, fontSize: 11, formatter: (value) => `${value}%` } })],
      series: [
        { type: "bar", name: percent ? "% do total" : (COLUMN_NAMES[columns[y]] || columns[y]), data: rows.map((row) => row[y]), itemStyle: { color, borderRadius: [3, 3, 0, 0] }, barMaxWidth: 34 },
        { type: "line", name: "% acumulado", yAxisIndex: 1, data: rows.map((row) => row[at("acumulado_pct")]), symbolSize: 5, lineStyle: { color: second, width: 2 }, itemStyle: { color: second } },
      ],
    };
  }
  if (kind === "cascata") {
    const step = columns.indexOf("etapa");
    let running = 0;
    const floating = rows.map((row) => {
      const value = isNumber(row[1]) ? row[1] : 0;
      if (row[step] === "total") { running = value; return { base: Math.min(0, value), size: Math.abs(value), tone: "total", value }; }
      const start = running;
      running += value;
      return { base: Math.min(start, running), size: Math.abs(value), tone: value >= 0 ? "up" : "down", value };
    });
    const tones = { total: color, up: token("--good-ink") || "#2e7d4f", down: token("--crit-ink") || "#b3261e" };
    const signed = (info) => `${info.tone === "total" ? "" : info.value >= 0 ? "+" : "−"}`;
    // Importam as diferencas: se sao pequenas perto dos totais, o eixo comeca perto do menor nivel. Espelha waterfall_floor em report.py.
    const levels = [];
    floating.reduce((level, item) => { const next = item.tone === "total" ? item.value : level + item.value; levels.push(next); return next; }, 0);
    const lowest = Math.min(...levels);
    const highest = Math.max(...levels);
    const floor = lowest > 0 && highest - lowest < 0.5 * highest ? Math.max(0, lowest - (highest - lowest) * 0.4) : null;
    return {
      ...base,
      tooltip: { ...tooltipBase, trigger: "axis", axisPointer: { type: "shadow" }, formatter: (items) => { const item = (Array.isArray(items) ? items : [items]).find((entry) => entry.seriesIndex === 1) || items[0]; const info = floating[item.dataIndex]; return `${item.name}<br/><b>${signed(info)}${fmt(Math.abs(info.value))}</b>`; } },
      grid: { left: 8, right: 12, top: 18, bottom: 4, containLabel: true },
      xAxis: categoryAxis(rows.map((row) => row[0]), tilted(rows.length)),
      yAxis: valueAxis(floor === null ? {} : { min: Math.floor(floor) }),
      series: [
        { type: "bar", stack: "c", data: floating.map((item) => item.base), itemStyle: { color: "transparent" }, emphasis: { disabled: true }, silent: true },
        { type: "bar", stack: "c", data: floating.map((item) => ({ value: item.size, itemStyle: { color: tones[item.tone] } })), barMaxWidth: 34,
          label: { show: rows.length <= 16, position: "top", fontSize: 10, color: ink, formatter: (p) => { const info = floating[p.dataIndex]; return `${signed(info)}${fmtCompact(Math.abs(info.value))}`; } } },
      ],
    };
  }
  if (kind === "degrau") {
    const extra = columns.slice(2);
    const percent = isPercentColumn(columns[1]);
    return {
      ...base,
      tooltip: { ...tooltipBase, trigger: "axis", formatter: (items) => { const item = Array.isArray(items) ? items[0] : items; const row = rows[item.dataIndex]; return `${columns[0]}: ${labelText(row[0])}<br/><b>${fmt(row[1])}${percent ? "%" : ""}</b>` + extra.map((name, index) => (isNumber(row[index + 2]) ? `<br/>${name.replace("_", " ")}: ${fmt(row[index + 2])}` : "")).join(""); } },
      grid: { left: 8, right: 16, top: 10, bottom: 22, containLabel: true },
      xAxis: categoryAxis(rows.map((row) => row[0]), { boundaryGap: false, name: columns[0], nameLocation: "middle", nameGap: 24, nameTextStyle: { color: muted, fontSize: 11 } }),
      yAxis: valueAxis(percent ? { min: 0, max: 100, axisLabel: { color: muted, fontSize: 11, formatter: (value) => `${value}%` } } : {}),
      series: [{ type: "line", step: "end", data: rows.map((row) => row[1]), showSymbol: false, lineStyle: { color, width: 2 }, areaStyle: { color, opacity: 0.08 } }],
    };
  }
  if (kind === "referencia") {
    const percent = isPercentColumn(columns[1]);
    const name = (column) => (/^observado/.test(column) ? "Observado" : /^esperado/.test(column) ? "Esperado" : column);
    return {
      ...base, legend: { top: 0, textStyle: { color: ink, fontSize: 11 }, itemWidth: 14, itemHeight: 8 },
      tooltip: { ...tooltipBase, trigger: "axis", valueFormatter: (value) => `${fmt(value)}${percent ? "%" : ""}` },
      grid: { left: 8, right: 12, top: 30, bottom: 4, containLabel: true },
      xAxis: categoryAxis(rows.map((row) => row[0])),
      yAxis: valueAxis(),
      series: [
        { type: "bar", name: name(columns[1]), data: rows.map((row) => row[1]), itemStyle: { color, borderRadius: [3, 3, 0, 0] }, barMaxWidth: 34 },
        { type: "line", name: name(columns[2]), data: rows.map((row) => row[2]), symbol: "circle", symbolSize: 7, lineStyle: { color: ink, width: 1, type: "dotted" }, itemStyle: { color: ink } },
      ],
    };
  }
  return null;
}

/* Mosaico: partes de um todo com muitas fatias. Cada retangulo e proporcional ao valor. */
function treemap(panel, result) {
  const series = chartSeries(panel, result, false);
  const slots = ["--series-1", "--series-2", "--series-3", "--series-4", "--series-5", "--series-6"].map(token);
  const total = series.valores.reduce((sum, value) => sum + value, 0) || 1;
  const prefix = isPercentColumn(series.y) || isCountColumn(series.y) ? "" : panel.visual?.prefixo ? `${panel.visual.prefixo} ` : "";
  const share = (value) => fmt(Math.round((1000 * value) / total) / 10);
  return {
    animationDuration: 250,
    tooltip: { backgroundColor: token("--surface"), borderColor: token("--grid"), textStyle: { color: token("--text"), fontSize: 12 }, formatter: (p) => `${p.name}<br/><b>${prefix}${fmt(p.value)}</b> (${share(p.value)}%)` },
    series: [{
      type: "treemap", roam: false, nodeClick: false, breadcrumb: { show: false }, width: "100%", height: "100%", top: 0, left: 0,
      data: series.rotulos.map((label, index) => ({ name: labelText(label), value: series.valores[index], itemStyle: { color: slots[index % slots.length], borderColor: token("--surface"), borderWidth: 2 } })),
      label: { show: true, fontSize: 11, color: "#ffffff", formatter: (p) => `${p.name}\n${share(p.value)}%` },
    }],
  };
}

/* Mapa: estados ou municipios pintados pelo valor. Municipios: so os estados que aparecem nos dados. */
function mapRequest(panel, result) {
  const series = chartSeries(panel, result, false);
  const level = mapLevel(series.rotulos, series.x);
  if (!level) return null;
  const states = level === "uf" ? Object.values(UF_CODES) : series.rotulos.map((label) => areaCode(label, level)?.slice(0, 2)).filter(Boolean);
  return { series, level, states, truncated: !!result.truncado };
}

function mapOption(panel, request, mesh) {
  const { series, level } = request;
  const percent = isPercentColumn(series.y);
  const prefix = percent || isCountColumn(series.y) ? "" : panel.visual?.prefixo ? `${panel.visual.prefixo} ` : "";
  const valueText = (value) => (percent ? `${fmt(value)}%` : `${prefix}${fmt(value)}`);
  const data = series.rotulos.map((label, index) => ({ name: areaCode(label, level), value: series.valores[index] })).filter((item) => item.name);
  const leftOut = series.rotulos.length - data.length;
  const values = data.map((item) => item.value);
  const low = Math.min(...values);
  const high = Math.max(...values);
  const muted = token("--text-muted");
  return {
    animationDuration: 250,
    tooltip: { trigger: "item", backgroundColor: token("--surface"), borderColor: token("--grid"), textStyle: { color: token("--text"), fontSize: 12 },
      formatter: (p) => `${mesh.nomes[p.name] || p.name}<br/><b>${Number.isFinite(p.value) ? valueText(p.value) : "sem dados"}</b>` },
    visualMap: { min: low, max: high === low ? low + 1 : high, calculable: false, orient: "horizontal", left: "center", bottom: 0, itemHeight: 140, itemWidth: 10,
      text: [valueText(high), valueText(low)], textGap: 6, textStyle: { color: muted, fontSize: 10 }, inRange: { color: ["#eef3f9", token("--series-1")] } },
    graphic: leftOut || request.truncated ? [{ type: "text", left: 0, bottom: 2, style: { fill: muted, fontSize: 10,
      text: [leftOut ? `${leftOut} ${leftOut === 1 ? "item" : "itens"} fora do mapa` : "", request.truncated ? "resultado cortado: faltam áreas" : ""].filter(Boolean).join(" · ") } }] : [],
    series: [{
      type: "map", map: mesh.key, roam: false, data, top: 4, bottom: 34, left: "center", aspectScale: Math.cos((Math.abs(mesh.lat) * Math.PI) / 180),
      itemStyle: { areaColor: token("--grid"), borderColor: token("--surface"), borderWidth: level === "uf" ? 1 : 0.2 },
      emphasis: { label: { show: false }, itemStyle: { areaColor: token("--series-2") } }, select: { disabled: true }, label: { show: false },
    }],
  };
}

function option(panel, result) {
  const kind = resolveChart(panel, result);
  const advanced = special(kind, panel, result);
  if (advanced) return advanced;
  if (kind === "mosaico") return treemap(panel, result);
  const series = chartSeries(panel, result, kind !== "rosca");
  const labels = series.rotulos.map(labelText);
  const values = series.valores;
  const showValues = !!panel.visual?.rotulos;
  const color = token("--series-1");
  const muted = token("--text-muted");
  const grid = token("--grid");
  const axis = token("--axis");
  const surface = token("--surface");
  const ink = token("--text");
  const percent = isPercentColumn(series.y);
  const moneyPrefix = panel.visual?.prefixo ? `${panel.visual.prefixo} ` : "";
  const prefix = percent || isCountColumn(series.y) ? "" : moneyPrefix;
  const valueText = (value) => (percent ? `${fmt(value)}%` : `${prefix}${fmt(value)}`);
  // Correlacoes e outras medidas entre -1 e 1 precisam de duas casas: -0,31 e nao -0,3.
  const small = !percent && values.every((v) => Math.abs(v) <= 1);
  const shortText = (value) => (percent ? `${fmt(Math.round(value * 10) / 10)}%` : small ? (Math.round(value * 100) / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : fmtCompact(value));
  const columnName = (name) => COLUMN_NAMES[name] || (isPercentColumn(name) ? "% do total" : name);
  const money = (name) => (isCountColumn(name) ? "" : moneyPrefix);
  // A dica mostra todas as medidas da linha: 69 mil vendas e 42% do total juntos.
  const detail = (index) => (result.colunas || []).map((name, position) => [name, series.linhas[index]?.[position]])
    .filter(([name, value]) => isNumber(value) && name !== series.x)
    .map(([name, value]) => `${columnName(name)}: <b>${isPercentColumn(name) ? `${fmt(value)}%` : `${money(name)}${fmt(value)}`}</b>`).join("<br/>");
  const tooltipBase = { backgroundColor: surface, borderColor: grid, textStyle: { color: ink, fontSize: 12 }, valueFormatter: valueText };
  if (kind === "rosca") {
    const slots = ["--series-1", "--series-2", "--series-3", "--series-4", "--series-5", "--series-6"].map(token);
    const data = donut(series.rotulos, values).map(([name, value], index) => ({
      name, value,
      itemStyle: { color: name === "Outros" ? token("--text-muted") : slots[index], borderColor: surface, borderWidth: 2 },
      label: { color: index === 3 && name !== "Outros" ? "#0b0b0b" : "#ffffff" },
    }));
    return {
      animationDuration: 250,
      tooltip: { ...tooltipBase, trigger: "item", formatter: (p) => `${p.name}<br/><b>${fmt(p.value)}</b> (${fmt(p.percent)}%)` },
      legend: { type: "plain", orient: "vertical", right: 4, top: "middle", itemWidth: 10, itemHeight: 10, textStyle: { color: ink, fontSize: 12, width: 140, overflow: "truncate" } },
      series: [{ type: "pie", radius: ["46%", "76%"], center: ["34%", "50%"], data, name: series.y, label: { position: "inside", fontSize: 11, formatter: (p) => (p.percent >= 6 ? `${fmt(Math.round(p.percent * 10) / 10)}%` : "") }, labelLine: { show: false } }],
    };
  }
  if (kind === "linha" && Array.isArray(panel.visual?.series) && panel.visual.series.length >= 2) {
    // Realizado em linha cheia, projecao tracejada e a faixa provavel pontilhada.
    const columns = result.colunas || [];
    const names = panel.visual.series.filter((name) => columns.includes(name));
    const rows = result.linhas || [];
    const muted2 = token("--text-muted");
    const styles = [{ color, type: "solid", width: 2 }, { color, type: "dashed", width: 2 }, { color: muted2, type: "dotted", width: 1 }];
    return {
      animationDuration: 250,
      tooltip: { ...tooltipBase, trigger: "axis", valueFormatter: (value) => (isNumber(value) ? `${moneyPrefix}${fmt(value)}` : "–") },
      legend: { top: 0, textStyle: { color: ink, fontSize: 11 }, itemWidth: 14, itemHeight: 8 },
      grid: { left: 8, right: 16, top: 30, bottom: 4, containLabel: true },
      xAxis: { type: "category", data: rows.map((row) => labelText(row[0])), boundaryGap: false, axisLabel: { color: muted, fontSize: 11, hideOverlap: true }, axisLine: { lineStyle: { color: axis } }, axisTick: { show: false } },
      yAxis: { type: "value", axisLabel: { color: muted, fontSize: 11, formatter: fmtCompact }, splitLine: { lineStyle: { color: grid, width: 1 } } },
      series: names.map((name, number) => {
        const style = styles[Math.min(number, 2)];
        return { type: "line", name: SERIES_NAMES[name] || name, data: rows.map((row) => (isNumber(row[columns.indexOf(name)]) ? row[columns.indexOf(name)] : null)),
          connectNulls: false, showSymbol: rows.length < 30, symbolSize: 5, lineStyle: { color: style.color, type: style.type, width: style.width }, itemStyle: { color: style.color } };
      }),
    };
  }
  const horizontal = kind === "barra";
  const lined = kind === "linha" || kind === "area";
  const tooltip = {
    ...tooltipBase, trigger: "axis", axisPointer: { type: lined ? "line" : "shadow", lineStyle: { color: axis }, shadowStyle: { color: "rgba(127,127,127,.10)" } },
    formatter: (items) => { const item = Array.isArray(items) ? items[0] : items; return `${item.name}<br/>${detail(item.dataIndex) || valueText(item.value)}`; },
  };
  const valueAxis = { type: "value", axisLabel: { color: muted, fontSize: 11, formatter: shortText }, splitLine: { lineStyle: { color: grid, width: 1 } }, axisLine: { show: false }, axisTick: { show: false } };
  const categoryAxis = { type: "category", data: labels, axisLabel: { color: muted, fontSize: 11, hideOverlap: true, width: horizontal ? 130 : 96, overflow: "truncate" }, axisLine: { lineStyle: { color: axis } }, axisTick: { show: false } };
  const dataLabel = { show: showValues, position: horizontal ? "right" : "top", color: ink, fontSize: 11, formatter: (p) => shortText(p.value) };
  if (horizontal) {
    return {
      animationDuration: 250, tooltip, grid: { left: 8, right: showValues ? 46 : 22, top: 8, bottom: 4, containLabel: true },
      xAxis: valueAxis, yAxis: { ...categoryAxis, inverse: true },
      series: [{ type: "bar", data: values, name: series.y, itemStyle: { color, borderRadius: [0, 4, 4, 0] }, barMaxWidth: 16, label: dataLabel }],
    };
  }
  if (lined) {
    return {
      animationDuration: 250, tooltip, grid: { left: 8, right: 16, top: showValues ? 24 : 10, bottom: 4, containLabel: true },
      xAxis: { ...categoryAxis, boundaryGap: false }, yAxis: valueAxis,
      series: [{ type: "line", data: values, name: series.y, showSymbol: showValues || values.length < 3, symbolSize: 8, lineStyle: { color, width: 2 }, itemStyle: { color }, label: dataLabel, areaStyle: kind === "area" ? { color, opacity: 0.16 } : undefined }],
    };
  }
  return {
    animationDuration: 250, tooltip, grid: { left: 8, right: 12, top: showValues ? 24 : 10, bottom: 4, containLabel: true },
    xAxis: categoryAxis, yAxis: valueAxis,
    series: [{ type: "bar", data: values, name: series.y, barCategoryGap: kind === "histograma" ? "8%" : "38%", barMaxWidth: kind === "histograma" ? undefined : 34, itemStyle: { color, borderRadius: [3, 3, 0, 0] }, label: dataLabel }],
  };
}

export default function Chart({ panel, result, theme }) {
  const element = useRef(null);
  const chart = useRef(null);

  useEffect(() => {
    chart.current = echarts.init(element.current, null, { renderer: "canvas" });
    const observer = new ResizeObserver(() => chart.current?.resize());
    observer.observe(element.current);
    return () => {
      observer.disconnect();
      chart.current?.dispose();
    };
  }, []);

  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true;
    setFailed(false);
    const request = resolveChart(panel, result) === "mapa" ? mapRequest(panel, result) : null;
    if (!request) {
      chart.current?.setOption(option(panel, result), true);
      return undefined;
    }
    chart.current?.clear();
    loadMesh(request.level, request.states).then((mesh) => {
      if (!current || !chart.current) return;
      if (!echarts.getMap(mesh.key)) echarts.registerMap(mesh.key, mesh.geo);
      chart.current.setOption(mapOption(panel, request, mesh), true);
    }).catch(() => current && setFailed(true));
    return () => { current = false; };
  }, [panel, result, theme]);

  return (
    <>
      <div ref={element} className="chart" role="img" aria-label={`Gráfico: ${panel.titulo}`} />
      {failed && <p className="muted small" data-testid="mapa-falhou">O mapa não pôde ser desenhado. Escolha barras ou tabela.</p>}
    </>
  );
}
