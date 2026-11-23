import { BarChart, LineChart, PieChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import React, { useEffect, useRef } from "react";
import { fmt, fmtCompact } from "./api.js";
import { MAX_SLICES, chartSeries, resolveChart } from "./chartRules.js";

echarts.use([BarChart, LineChart, PieChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);

const token = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const isNumber = (value) => typeof value === "number";
const labelText = (value) => (isNumber(value) ? fmt(value) : String(value ?? "–"));

function donut(labels, values) {
  let pairs = labels.map((label, index) => [labelText(label), values[index]]).sort((a, b) => b[1] - a[1]);
  if (pairs.length > MAX_SLICES) pairs = [...pairs.slice(0, MAX_SLICES - 1), ["Outros", pairs.slice(MAX_SLICES - 1).reduce((sum, item) => sum + item[1], 0)]];
  return pairs;
}

function option(panel, result) {
  const kind = resolveChart(panel, result);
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
  const tooltipBase = { backgroundColor: surface, borderColor: grid, textStyle: { color: ink, fontSize: 12 }, valueFormatter: fmt };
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
  const horizontal = kind === "barra";
  const lined = kind === "linha" || kind === "area";
  const tooltip = { ...tooltipBase, trigger: "axis", axisPointer: { type: lined ? "line" : "shadow", lineStyle: { color: axis }, shadowStyle: { color: "rgba(127,127,127,.10)" } } };
  const valueAxis = { type: "value", axisLabel: { color: muted, fontSize: 11, formatter: fmtCompact }, splitLine: { lineStyle: { color: grid, width: 1 } }, axisLine: { show: false }, axisTick: { show: false } };
  const categoryAxis = { type: "category", data: labels, axisLabel: { color: muted, fontSize: 11, hideOverlap: true, width: horizontal ? 130 : 96, overflow: "truncate" }, axisLine: { lineStyle: { color: axis } }, axisTick: { show: false } };
  const dataLabel = { show: showValues, position: horizontal ? "right" : "top", color: ink, fontSize: 11, formatter: (p) => fmtCompact(p.value) };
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

  useEffect(() => {
    chart.current?.setOption(option(panel, result), true);
  }, [panel, result, theme]);

  return <div ref={element} className="chart" role="img" aria-label={`Gráfico: ${panel.titulo}`} />;
}
