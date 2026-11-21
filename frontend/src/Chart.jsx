import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import React, { useEffect, useRef } from "react";
import { fmt, fmtCompact } from "./api.js";

echarts.use([BarChart, LineChart, GridComponent, TooltipComponent, CanvasRenderer]);

const token = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

function option(panel, result) {
  const rows = result.linhas.filter((row) => typeof row[1] === "number");
  const labels = rows.map((row) => String(row[0]));
  const values = rows.map((row) => row[1]);
  const color = token("--series-1");
  const muted = token("--text-muted");
  const grid = token("--grid");
  const axis = token("--axis");
  const surface = token("--surface");
  const ink = token("--text");
  const tooltip = {
    trigger: "axis",
    axisPointer: { type: panel.tipo === "linha" ? "line" : "shadow", lineStyle: { color: axis }, shadowStyle: { color: "rgba(127,127,127,.10)" } },
    backgroundColor: surface,
    borderColor: grid,
    textStyle: { color: ink, fontSize: 12 },
    valueFormatter: fmt,
  };
  const valueAxis = {
    type: "value",
    axisLabel: { color: muted, fontSize: 11, formatter: fmtCompact },
    splitLine: { lineStyle: { color: grid, width: 1 } },
    axisLine: { show: false },
    axisTick: { show: false },
  };
  const categoryAxis = {
    type: "category",
    data: labels,
    axisLabel: { color: muted, fontSize: 11, hideOverlap: true, width: 130, overflow: "truncate" },
    axisLine: { lineStyle: { color: axis } },
    axisTick: { show: false },
  };
  if (panel.tipo === "barra") {
    return {
      animationDuration: 250,
      tooltip,
      grid: { left: 8, right: 22, top: 8, bottom: 4, containLabel: true },
      xAxis: valueAxis,
      yAxis: { ...categoryAxis, inverse: true },
      series: [{ type: "bar", data: values, name: result.colunas[1], itemStyle: { color, borderRadius: [0, 4, 4, 0] }, barMaxWidth: 16 }],
    };
  }
  if (panel.tipo === "histograma") {
    return {
      animationDuration: 250,
      tooltip,
      grid: { left: 8, right: 12, top: 10, bottom: 4, containLabel: true },
      xAxis: { ...categoryAxis, axisLabel: { ...categoryAxis.axisLabel, formatter: (label) => fmt(Number(label)) } },
      yAxis: valueAxis,
      series: [{ type: "bar", data: values, name: result.colunas[1], barCategoryGap: "8%", itemStyle: { color, borderRadius: [3, 3, 0, 0] } }],
    };
  }
  return {
    animationDuration: 250,
    tooltip,
    grid: { left: 8, right: 16, top: 10, bottom: 4, containLabel: true },
    xAxis: { ...categoryAxis, boundaryGap: false },
    yAxis: valueAxis,
    series: [{ type: "line", data: values, name: result.colunas[1], showSymbol: values.length < 3, symbolSize: 8, lineStyle: { color, width: 2 }, itemStyle: { color } }],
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
