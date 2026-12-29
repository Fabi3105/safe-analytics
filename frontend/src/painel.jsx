/* Painel exportado: uma fotografia interativa da analise, aberta sem servidor e sem internet.
 *
 * O CROMO DESTE ARQUIVO SAI DO CATALOGO desde a E2a do plano do pos-passo 7. O catalogo vem DENTRO do
 * proprio arquivo, ao lado do dado (`data.catalogo`), e e por isso que `mensagens.t` recebe o catalogo
 * POR ARGUMENTO: ler um `.json` daqui exigiria `fetch`, e o painel exportado e autocontido -- ele e o
 * unico entregavel que o cliente abre FORA do programa, e o unico que roda codigo na maquina de quem
 * le. Veja `exportacao.catalogo_do_painel` para o RECORTE: so a familia do cromo, so no idioma da
 * analise, derivada do catalogo e nunca escrita a mao.
 *
 * O CONTEUDO NAO PASSA POR AQUI, e a divisao e deliberada. Titulo de painel, legenda, conclusoes e
 * limites chegam ao payload JA RENDERIZADOS, no idioma da analise, pelo irmao `{chave, args}` que o
 * cofre guarda desde o passo 6 e a PR D (`service._readable`), com a porta de tras de la: painel ou
 * conclusao gravados sem irmao saem como estao, e texto editado pelo analista fica por cima de tudo.
 * Renderizar aquilo DE NOVO aqui seria uma segunda implementacao de `mensagens.render` -- com juncao,
 * especificacao de numero e rotulo de coluna --, e duas implementacoes da mesma coisa divergem em
 * silencio, que e a licao que esta serie ja pagou tres vezes.
 *
 * CHAVE QUE FALTA ESTOURA, de proposito: `t` nao tem queda para o portugues, e o recorte e completo
 * por construcao (ele e a familia inteira). Queda calada faria um painel meio traduzido parecer certo.
 */
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import { fmt, fmtDate } from "./api.js";
import Chart from "./Chart.jsx";
import { setMeshSource } from "./malha.js";
import { chartSeries, columnValue, recentChange, resolveChart, smallGroups, targetStatus } from "./chartRules.js";
import { numero } from "./formato.js";
import { IDIOMA_PADRAO, t } from "./mensagens.js";
import "./styles.css";

const data = JSON.parse(document.getElementById("dados").textContent);
// O IDIOMA E O CATALOGO, os dois do payload. `idioma` tambem governa o `lang` do `<html>`, que
// `exportacao.dashboard_html` escreve do mesmo valor -- veja `test_painel_html_por_idioma.py`.
const idioma = data.idioma || IDIOMA_PADRAO;
const txt = (chave, args) => t(data.catalogo, chave, idioma, args);
// O painel exportado leva a malha dos mapas dentro do arquivo: nenhuma chamada externa.
setMeshSource(async (level, states) => {
  const part = data.malhas?.[level];
  if (!part) throw new Error(txt("painel_html.malha_ausente"));
  if (level === "uf") return part;
  const areas = Object.fromEntries(Object.entries(part.areas).filter(([code]) => states.includes(code.slice(0, 2))));
  return { ...part, areas };
});
const signed = (value) => `${value > 0 ? "+" : ""}${numero(value, 1)}`;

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
      <strong>{result?.erro ? txt("painel_html.erro") : <UnitValue value={value} visual={visual} />}{margin !== null && <span className="margin"> ± {fmt(margin)}{percent ? "%" : ""}</span>}</strong>
      {moved !== null && visual.comparacao && <span className={`delta ${tone}`}><b>{tone === "flat" ? `= ${txt("painel_html.estavel")}` : `${moved > 0 ? "▲" : "▼"} ${signed(moved)}${percent ? ` ${txt("painel_html.pontos_percentuais")}` : "%"}`}</b> {visual.comparacao}</span>}
      {status && <span className={`light ${status.situacao}`}><i aria-hidden="true" />{status.texto} · {txt("painel_html.meta")} {target.sentido === "menor" ? "≤" : "≥"} <UnitValue value={target.valor} visual={visual} /></span>}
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
      {result?.erro && <p className="notice critical">{txt("painel_html.sem_calculo")}</p>}
      {result && !result.erro && (series && shown !== "tabela" ? <Chart panel={{ ...panel, tipo: shown }} result={result} theme={theme} /> : <Table result={result} />)}
      {panel.comentario && <p className="analyst-note"><b>{txt("painel_html.comentario_do_analista")}</b> {panel.comentario}</p>}
      {small > 0 && <p className="notice warning small-groups"><b>{txt("painel_html.atencao")}</b> {small} {txt("painel_html.grupos_pequenos", { n_grupos: small })}</p>}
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
  // A LINHA DE CABECALHO E UMA JUNCAO, e nao uma frase so: cada pedaco e uma mensagem propria, porque
  // o `periodo` e opcional. Montar a frase inteira numa chave exigiria duas chaves quase iguais (com e
  // sem periodo), e o separador ` · ` nao e texto de leitor -- ele nao tem letra nenhuma.
  const meta = [
    txt("painel_html.registros", { dado_linhas: fmt(data.linhas) }),
    txt("painel_html.dados_de", { dado_data: fmtDate(data.atualizado_em) }),
    txt("painel_html.versao", { dado_versao: String(data.versao) }),
    business.periodo ? txt("painel_html.periodo", { dado_rotulo: business.periodo.rotulo }) : "",
  ].filter(Boolean).join(" · ");
  return (
    <div className="shell exported">
      <div className="page">
        <section className="hero">
          <div className="hero-main">
            <span className="eyebrow">{identity.empresa || ""}</span>
            <h1>{data.nome}</h1>
            {identity.analista && <p>{txt("painel_html.analista")} {identity.analista}{identity.cargo ? ` · ${identity.cargo}` : ""}</p>}
            {data.objetivo && <p className="objective"><b>{txt("painel_html.objetivo")}</b> {data.objetivo}</p>}
            <p className="hero-meta">{meta}</p>
          </div>
          <div className="hero-side">
            {identity.logo && <div className="client-logo"><img src={`data:image/png;base64,${identity.logo}`} alt={txt("painel_html.logo_de", { dado_empresa: identity.empresa })} /></div>}
            <div className="actions no-print">
              <select aria-label={txt("painel_html.tema")} value={theme} onChange={(e) => changeTheme(e.target.value)}><option value="auto">{txt("painel_html.tema_sistema")}</option><option value="light">{txt("painel_html.tema_claro")}</option><option value="dark">{txt("painel_html.tema_escuro")}</option></select>
              <button onClick={() => window.print()}>{txt("painel_html.imprimir")}</button>
            </div>
          </div>
        </section>
        <p className="notice warning">{txt("painel_html.fotografia", { dado_momento: fmtDate(data.exportado_em) })}</p>
        <div className="kpis">{indicators.map((p) => <Kpi key={p.id} panel={p} result={results[p.id]} target={data.metas?.[p.id]} />)}</div>
        {!!business.conclusoes?.length && (
          <section className="card executive">
            <div className="executive-head"><div><h2>{txt("painel_html.resumo_executivo")}</h2>{business.periodo && <p className="muted small">{txt("painel_html.periodo_analisado", { dado_rotulo: business.periodo.rotulo, dado_meses: String(business.periodo.meses) })}</p>}</div></div>
            <ol className="conclusions">
              {business.conclusoes.slice(0, 5).map((item) => (
                <li key={item.id}><h3>{item.titulo}</h3><p>{item.o_que}</p><p><b>{txt("painel_html.conclusao_por_que")}</b> {item.por_que}</p><p><b>{txt("painel_html.conclusao_acao")}</b> {item.acao}</p>{item.limite && <p className="muted small">{txt("painel_html.conclusao_limite")} {item.limite}</p>}</li>
              ))}
            </ol>
            {!!business.limites?.length && <details><summary>{txt("painel_html.limites")}</summary><ul>{business.limites.map((line) => <li key={line}>{line}</li>)}</ul></details>}
          </section>
        )}
        <div className="panels">{others.map((p, index) => {
          const card = <Panel key={p.id} panel={p} result={results[p.id]} theme={theme} />;
          return p.secao && p.secao !== others[index - 1]?.secao ? [<h2 key={`s_${p.id}`} className="section-title">{p.secao}</h2>, card] : card;
        })}</div>
        <footer className="signature">
          <span>{txt("painel_html.gerado_com")} <b>Safe Analytics</b>{identity.empresa ? ` · ${txt("painel_html.preparado_para", { dado_empresa: identity.empresa })}` : ""}</span><span className="grow" />
          <span>{txt("painel_html.confidencial", { dado_hash: String(data.fonte_hash || "").slice(0, 16) })}</span>
        </footer>
      </div>
    </div>
  );
}

createRoot(document.getElementById("raiz")).render(<Viewer />);
