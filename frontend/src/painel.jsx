/* Painel exportado: uma fotografia interativa da analise, aberta sem servidor e sem internet. */
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import { fmt, fmtDate } from "./api.js";
import Chart from "./Chart.jsx";
import { setMeshSource } from "./malha.js";
import { chartSeries, columnValue, recentChange, resolveChart, smallGroups, targetStatus } from "./chartRules.js";
import "./styles.css";

const data = JSON.parse(document.getElementById("dados").textContent);
// O painel exportado leva a malha dos mapas dentro do arquivo: nenhuma chamada externa.
setMeshSource(async (level, states) => {
  const part = data.malhas?.[level];
  if (!part) throw new Error("Malha não incluída.");
  if (level === "uf") return part;
  const areas = Object.fromEntries(Object.entries(part.areas).filter(([code]) => states.includes(code.slice(0, 2))));
  return { ...part, areas };
});
const signed = (value) => `${value > 0 ? "+" : ""}${value.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}`;

function UnitValue({ value, visual = {} }) {
  if (value === null || value === undefined) return "–";
  const suffix = visual.sufixo || "";
  return <>{visual.prefixo && <span className="unit">{visual.prefixo} </span>}{fmt(value)}{suffix && <span className="unit">{suffix === "%" ? "%" : ` ${suffix}`}</span>}</>;
}

function Kpi({ panel, result, target }) {
  const visual = panel.visual || {};
  const value = columnValue(result, "valor");
  const margin = columnValue(result, "margem");
  const percent = visual.sufixo === "%";
  const moved = recentChange(result, percent);
  const better = target?.sentido || visual.melhor || "maior";
  const status = targetStatus(value, target);
  const tone = moved === null || Math.abs(moved) < 0.05 ? "flat" : (moved > 0) === (better === "maior") ? "up" : "down";
  return (
    <article className={`card kpi ${status ? `meta-${status.situacao}` : ""}`}>
      <span>{panel.titulo}</span>
      <strong>{result?.erro ? "Erro" : <UnitValue value={value} visual={visual} />}{margin !== null && <span className="margin"> ± {fmt(margin)}{percent ? "%" : ""}</span>}</strong>
      {moved !== null && visual.comparacao && <span className={`delta ${tone}`}><b>{tone === "flat" ? "= estável" : `${moved > 0 ? "▲" : "▼"} ${signed(moved)}${percent ? " p.p." : "%"}`}</b> {visual.comparacao}</span>}
      {status && <span className={`light ${status.situacao}`}><i aria-hidden="true" />{status.texto} · meta {target.sentido === "menor" ? "≤" : "≥"} <UnitValue value={target.valor} visual={visual} /></span>}
      {visual.legenda && <small>{visual.legenda}</small>}
    </article>
  );
}

function Table({ result }) {
  return (
    <div className="table-wrap"><table>
      <thead><tr>{result.colunas.map((c) => <th key={c}>{c}</th>)}</tr></thead>
      <tbody>{result.linhas.slice(0, 200).map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j} className={typeof v === "number" ? "num" : ""}>{fmt(v)}</td>)}</tr>)}</tbody>
    </table></div>
  );
}

function Panel({ panel, result, theme }) {
  const series = result && !result.erro ? chartSeries(panel, result) : null;
  const shown = result && !result.erro ? resolveChart(panel, result) : panel.tipo;
  const small = result && !result.erro ? smallGroups(panel, result) : 0;
  return (
    <article className={`card panel ${shown === "tabela" ? "span-2" : ""}`}>
      <header><h3>{panel.titulo}</h3></header>
      {panel.visual?.legenda && <p className="muted small caption">{panel.visual.legenda}</p>}
      {result?.erro && <p className="notice critical">Este painel não pôde ser calculado.</p>}
      {result && !result.erro && (series && shown !== "tabela" ? <Chart panel={{ ...panel, tipo: shown }} result={result} theme={theme} /> : <Table result={result} />)}
      {panel.comentario && <p className="analyst-note"><b>Comentário do analista:</b> {panel.comentario}</p>}
      {small > 0 && <p className="notice warning small-groups"><b>● Atenção:</b> {small} {small === 1 ? "grupo tem" : "grupos têm"} menos de 30 registros. Trate esses valores com cautela.</p>}
    </article>
  );
}

function Viewer() {
  const [theme, setTheme] = useState("auto");
  const identity = data.identificacao || {};
  const business = data.negocio || {};
  const results = data.resultados || {};
  const indicators = data.paineis.filter((p) => p.tipo === "indicador");
  const others = data.paineis.filter((p) => p.tipo !== "indicador");
  const changeTheme = (value) => {
    setTheme(value);
    if (value === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", value);
  };
  return (
    <div className="shell exported">
      <div className="page">
        <section className="hero">
          <div className="hero-main">
            <span className="eyebrow">{identity.empresa || ""}</span>
            <h1>{data.nome}</h1>
            {identity.analista && <p>Analista: {identity.analista}{identity.cargo ? ` · ${identity.cargo}` : ""}</p>}
            {data.objetivo && <p className="objective"><b>Pergunta do negócio:</b> {data.objetivo}</p>}
            <p className="hero-meta">{fmt(data.linhas)} registros · dados de {fmtDate(data.atualizado_em)} · versão {data.versao}{business.periodo ? ` · período ${business.periodo.rotulo}` : ""}</p>
          </div>
          <div className="hero-side">
            {identity.logo && <div className="client-logo"><img src={`data:image/png;base64,${identity.logo}`} alt={`Logo de ${identity.empresa}`} /></div>}
            <div className="actions no-print">
              <select aria-label="Tema" value={theme} onChange={(e) => changeTheme(e.target.value)}><option value="auto">Sistema</option><option value="light">Claro</option><option value="dark">Escuro</option></select>
              <button onClick={() => window.print()}>Imprimir</button>
            </div>
          </div>
        </section>
        <p className="notice warning">Fotografia do painel em {fmtDate(data.exportado_em)}. Os números não se atualizam sozinhos e os filtros não estão disponíveis; para outro recorte, peça uma nova exportação.</p>
        <div className="kpis">{indicators.map((p) => <Kpi key={p.id} panel={p} result={results[p.id]} target={data.metas?.[p.id]} />)}</div>
        {!!business.conclusoes?.length && (
          <section className="card executive">
            <div className="executive-head"><div><h2>Resumo executivo</h2>{business.periodo && <p className="muted small">Período analisado: {business.periodo.rotulo}, {business.periodo.meses} meses</p>}</div></div>
            <ol className="conclusions">
              {business.conclusoes.slice(0, 5).map((item) => (
                <li key={item.id}><h3>{item.titulo}</h3><p>{item.o_que}</p><p><b>Por que importa:</b> {item.por_que}</p><p><b>Próximo passo sugerido:</b> {item.acao}</p>{item.limite && <p className="muted small">Cuidado: {item.limite}</p>}</li>
              ))}
            </ol>
            {!!business.limites?.length && <details><summary>Limites desta leitura</summary><ul>{business.limites.map((line) => <li key={line}>{line}</li>)}</ul></details>}
          </section>
        )}
        <div className="panels">{others.map((p, index) => {
          const card = <Panel key={p.id} panel={p} result={results[p.id]} theme={theme} />;
          return p.secao && p.secao !== others[index - 1]?.secao ? [<h2 key={`s_${p.id}`} className="section-title">{p.secao}</h2>, card] : card;
        })}</div>
        <footer className="signature">
          <span>Gerado com <b>Safe Analytics</b>{identity.empresa ? ` · Preparado para ${identity.empresa}` : ""}</span><span className="grow" />
          <span>Documento confidencial · fonte SHA-256 {String(data.fonte_hash || "").slice(0, 16)}…</span>
        </footer>
      </div>
    </div>
  );
}

createRoot(document.getElementById("raiz")).render(<Viewer />);
