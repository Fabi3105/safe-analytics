import React, { useCallback, useEffect, useState } from "react";
import { api, fmt, fmtDate } from "./api.js";
import Chart from "./Chart.jsx";
import { chartSeries, resolveChart } from "./chartRules.js";

const OPERATOR_LABELS = { "=": "igual a", "!=": "diferente de", ">": "maior que", ">=": "maior ou igual a", "<": "menor que", "<=": "menor ou igual a", contem: "contém", preenchido: "preenchido (não vazio)" };
const FIELD_LABELS = { grupo: "Comparar por", grupo2: "E também por", x: "Medida a relacionar", data: "Coluna de data", entidade: "Quem acompanhar", valor: "Coluna de valores" };
const MEASURE_LABELS = { contagem: "Quantidade de registros", soma: "Soma", media: "Média", mediana: "Mediana", taxa: "Taxa (% que atende a uma condição)" };
const TYPE_MEASURES = {
  modelo: ["media", "mediana", "taxa"],
  concentracao: ["soma", "contagem"], segmentos: ["media", "mediana", "taxa"], fatores: ["media", "mediana", "taxa"],
  relacao: ["media", "mediana", "soma"], variacao: ["soma", "contagem", "media", "taxa"],
  previsao: ["soma", "contagem", "media", "taxa"], chance: ["taxa"],
};
const emptySpec = (tipo = "comparar") => ({ tipo, medida: { funcao: "contagem", coluna: null, condicao: null }, filtros: [], escopo: true });

function ColumnSelect({ label, value, options, onChange }) {
  return (
    <label>{label}
      <select value={value || ""} onChange={(e) => onChange(e.target.value || null)}>
        <option value="">Selecione</option>
        {options.map((c) => <option key={c.nome} value={c.nome}>{c.rotulo}</option>)}
      </select>
    </label>
  );
}

function ConditionFields({ item, columns, operators, onChange }) {
  return (
    <>
      <ColumnSelect label="Coluna" value={item.coluna} options={columns} onChange={(coluna) => onChange({ ...item, coluna })} />
      <label>Condição<select value={item.op || "="} onChange={(e) => onChange({ ...item, op: e.target.value })}>{operators.map((op) => <option key={op} value={op}>{OPERATOR_LABELS[op]}</option>)}</select></label>
      {item.op !== "preenchido" && <label>Valor<input value={item.valor ?? ""} onChange={(e) => onChange({ ...item, valor: e.target.value })} /></label>}
    </>
  );
}

function Builder({ info, spec, setSpec, busy, onAsk }) {
  const type = info.tipos[spec.tipo];
  const columns = info.colunas;
  const numeric = columns.filter((c) => c.numerica);
  const dates = columns.filter((c) => c.data);
  const groups = columns.filter((c) => !c.data && !c.numerica);
  const options = { grupo: groups, grupo2: groups, x: numeric, data: dates, entidade: groups, valor: numeric };
  const fieldLabel = (field) => type.rotulos?.[field] || FIELD_LABELS[field];
  const fields = [...type.campos.filter((field) => field !== "medida" && field !== "etapas"), ...(type.opcionais || [])];
  const functions = TYPE_MEASURES[spec.tipo] || Object.keys(MEASURE_LABELS);
  const measure = spec.medida || { funcao: "contagem" };
  const setMeasure = (change) => setSpec({ ...spec, medida: { ...measure, ...change } });
  const changeType = (tipo) => {
    const allowed = TYPE_MEASURES[tipo] || Object.keys(MEASURE_LABELS);
    const funcao = allowed.includes(measure.funcao) ? measure.funcao : allowed[0];
    // O funil comeca pelas etapas sugeridas para esta base, quando houver.
    const suggested = tipo === "funil" && !(spec.etapas || []).length ? (info.sugestoes || []).find((item) => item.tipo === "funil")?.spec : null;
    setSpec({ ...spec, tipo, medida: { ...measure, funcao }, ...(suggested ? { etapas: suggested.etapas, entidade: suggested.entidade } : {}) });
  };
  const stages = spec.etapas || [];
  const setStages = (etapas) => setSpec({ ...spec, etapas });
  const filters = spec.filtros || [];
  const setFilter = (index, value) => setSpec({ ...spec, filtros: filters.map((item, i) => (i === index ? value : item)) });
  return (
    <div className="stack">
      <div className="grid-form">
        <label>Tipo de pergunta
          <select value={spec.tipo} onChange={(e) => changeType(e.target.value)}>
            {Object.entries(info.tipos).map(([key, item]) => <option key={key} value={key}>{item.nome}: {item.pergunta}</option>)}
          </select>
        </label>
        {type.campos.includes("medida") && (
          <label>O que medir
            <select value={measure.funcao} onChange={(e) => setMeasure({ funcao: e.target.value })}>
              {functions.map((key) => <option key={key} value={key}>{MEASURE_LABELS[key]}</option>)}
            </select>
          </label>
        )}
        {type.campos.includes("medida") && ["soma", "media", "mediana"].includes(measure.funcao) && <ColumnSelect label="Coluna da medida" value={measure.coluna} options={numeric} onChange={(coluna) => setMeasure({ coluna })} />}
        {fields.map((field) => <ColumnSelect key={field} label={fieldLabel(field)} value={spec[field]} options={options[field]} onChange={(value) => setSpec({ ...spec, [field]: value })} />)}
      </div>
      {type.campos.includes("medida") && measure.funcao === "taxa" && (
        <fieldset className="id-group"><legend>{spec.tipo === "chance" ? "O evento acontece quando" : "A taxa conta os registros em que"}</legend>
          <div className="grid-form"><ConditionFields item={measure.condicao || { op: "=" }} columns={columns} operators={info.operadores} onChange={(condicao) => setMeasure({ condicao })} /></div>
        </fieldset>
      )}
      {spec.tipo === "funil" && (
        <fieldset className="id-group"><legend>Etapas do funil, na ordem (de 2 a 8)</legend>
          {stages.map((item, index) => (
            <div key={index} className="stack">
              <div className="grid-form">
                <label>Nome da etapa {index + 1}<input value={item.nome || ""} placeholder="Opcional" onChange={(e) => setStages(stages.map((stage, i) => (i === index ? { ...stage, nome: e.target.value } : stage)))} /></label>
                <ConditionFields item={item} columns={columns} operators={info.operadores} onChange={(value) => setStages(stages.map((stage, i) => (i === index ? value : stage)))} />
              </div>
              <button type="button" className="link" onClick={() => setStages(stages.filter((_, i) => i !== index))}>Remover etapa {index + 1}</button>
            </div>
          ))}
          <button type="button" disabled={stages.length >= 8} onClick={() => setStages([...stages, { op: "=" }])}>+ Adicionar etapa</button>
          <p className="muted small">Cada etapa conta só quem também cumpriu as anteriores. Para contar pessoas ou sessões em vez de registros, escolha "Contar por".</p>
        </fieldset>
      )}
      {filters.map((item, index) => (
        <fieldset className="id-group" key={index}><legend>Recorte {index + 1}</legend>
          <div className="grid-form"><ConditionFields item={item} columns={columns} operators={info.operadores} onChange={(value) => setFilter(index, value)} /></div>
          <button type="button" className="link" onClick={() => setSpec({ ...spec, filtros: filters.filter((_, i) => i !== index) })}>Remover recorte</button>
        </fieldset>
      ))}
      <label className="check"><input type="checkbox" checked={spec.escopo !== false} onChange={(e) => setSpec({ ...spec, escopo: e.target.checked })} />Usar só registros válidos e meses completos</label>
      <div className="actions">
        <button type="button" disabled={filters.length >= 8} onClick={() => setSpec({ ...spec, filtros: [...filters, { op: "=" }] })}>+ Adicionar recorte</button>
        <button type="button" className="primary" disabled={busy} onClick={() => onAsk(spec)}>{busy ? "Analisando..." : "Responder"}</button>
      </div>
    </div>
  );
}

function AnswerChart({ item, theme }) {
  if (!item.painel || !item.resultado?.linhas?.length) return null;
  const panel = { ...item.painel, id: item.id };
  const kind = resolveChart(panel, item.resultado);
  if (kind !== "tabela" && chartSeries(panel, item.resultado)) return <Chart panel={{ ...panel, tipo: kind }} result={item.resultado} theme={theme} />;
  return (
    <div className="table-wrap"><table>
      <thead><tr>{item.resultado.colunas.map((c) => <th key={c}>{c}</th>)}</tr></thead>
      <tbody>{item.resultado.linhas.slice(0, 25).map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j}>{fmt(v)}</td>)}</tr>)}</tbody>
    </table></div>
  );
}

// Leitura em linguagem simples, para quem nao usa estatistica no dia a dia.
function plainReading(value) {
  if (value.valor_p === null || value.valor_p === undefined) return "";
  if (value.valor_p < 0.01) return "A diferença dificilmente é obra do acaso.";
  if (value.valor_p < 0.05) return "A diferença provavelmente é real, mas confirme com mais dados se a decisão for cara.";
  return "A diferença pode ser só acaso: não decida com base nela sozinha.";
}

const CAUSAL_TYPES = new Set(["relacao", "fatores", "modelo", "segmentos", "chance", "cesta"]);

function Evidence({ value, tipo }) {
  if (!value) return null;
  const reading = plainReading(value);
  const pValue = value.valor_p === null || value.valor_p === undefined ? null : value.valor_p < 0.001 ? "menor que 0,001" : fmt(Number(value.valor_p.toFixed(3)));
  return (
    <p className="muted small">
      <b>Método:</b> {value.teste}{pValue && ` · valor-p ${pValue}`}{value.efeito !== null && value.efeito !== undefined && value.efeito_nome && ` · ${value.efeito_nome} ${fmt(Number(value.efeito.toFixed(3)))}`}{value.leitura && ` (${value.leitura})`}{value.n ? ` · n = ${fmt(value.n)}` : ""}
      {reading && <><br /><b>Em palavras simples:</b> {reading}</>}
      {CAUSAL_TYPES.has(tipo) && <><br /><b>Atenção:</b> esta resposta mostra associação, não causa. Duas medidas podem andar juntas porque uma terceira influencia as duas.</>}
    </p>
  );
}

function Answer({ item, theme, busy, level, onFollow, onPanel, onRemove, onReport }) {
  const [sql, setSql] = useState(false);
  return (
    <article className="card answer">
      <span className="eyebrow-dark">{fmtDate(item.criado_em)}</span>
      <h3>{item.pergunta}</h3>
      {item.desatualizada && <p className="notice warning"><b>● Dados alterados:</b> refaça esta pergunta antes de usar a resposta.</p>}
      <p className="answer-main">{item.resposta}</p>
      {!!item.detalhes?.length && <ul>{item.detalhes.map((line) => <li key={line}>{line}</li>)}</ul>}
      <AnswerChart item={item} theme={theme} />
      <Evidence value={item.evidencia} tipo={item.spec?.tipo} />
      {!!item.cuidados?.length && <p className="muted small"><b>Cuidado:</b> {item.cuidados.join(" ")}</p>}
      {!!item.proximas?.length && (
        <div className="follow-ups"><b>Aprofundar:</b>
          {item.proximas.map((next) => <button key={next.titulo} type="button" disabled={busy} onClick={() => onFollow(next.spec)}>{next.titulo}</button>)}
        </div>
      )}
      <div className="actions answer-actions">
        <label className="check"><input type="checkbox" checked={item.no_relatorio !== false} onChange={(e) => onReport(item, e.target.checked)} />Incluir no relatório</label>
        <span className="grow" />
        {level !== "guiado" && (item.painel?.sql || item.evidencia?.consulta_dados) && <button type="button" onClick={() => setSql(!sql)}>SQL</button>}
        {item.painel?.sql && <button type="button" disabled={busy} onClick={() => onPanel(item)}>Adicionar ao painel</button>}
        <button type="button" className="danger" disabled={busy} onClick={() => onRemove(item)}>Excluir</button>
      </div>
      {sql && <pre className="sql-view">{item.painel?.sql || `-- Dados usados no modelo\n${item.evidencia.consulta_dados}`}</pre>}
    </article>
  );
}

export default function Perguntas({ id, name, theme, onBack, level = "analista", initial = null }) {
  const [info, setInfo] = useState(null);
  const [text, setText] = useState("");
  const [spec, setSpec] = useState(emptySpec());
  const [understood, setUnderstood] = useState(null);
  const [history, setHistory] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const run = useCallback(async (action) => {
    setBusy(true);
    setError("");
    try { return await action(); } catch (failure) { setError(failure.message); return null; } finally { setBusy(false); }
  }, []);
  useEffect(() => {
    run(async () => {
      const loaded = await api.get(`/api/analises/${id}/perguntas`);
      setInfo(loaded);
      setHistory(loaded.historico);
      // Vindo de um painel ou de um recorte, a pergunta ja chega montada.
      if (initial) setSpec({ ...emptySpec(initial.tipo), ...initial });
      else if (loaded.sugestoes[0]) setSpec(loaded.sugestoes[0].spec);
    });
  }, [id, run]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!info) return <div className="page"><button className="link" onClick={onBack}>‹ Voltar ao painel</button>{error ? <p className="notice critical">{error}</p> : <p className="muted">Carregando...</p>}</div>;
  const ask = (question) => run(async () => {
    setNote("");
    const answer = await api.post(`/api/analises/${id}/perguntas`, { spec: question });
    setSpec(answer.spec);
    setUnderstood(null);
    setHistory((old) => [answer, ...old]);
    window.scrollTo({ top: document.getElementById("respostas")?.offsetTop - 12 || 0, behavior: "smooth" });
  });
  const interpret = () => run(async () => {
    const result = await api.post(`/api/analises/${id}/perguntas/interpretar`, { texto: text });
    setSpec({ ...emptySpec(result.spec.tipo), ...result.spec });
    setUnderstood(result);
  });
  const addPanel = (item) => run(async () => { await api.post(`/api/analises/${id}/perguntas/${item.id}/painel`); setNote("Gráfico adicionado ao painel."); });
  const remove = (item) => { if (window.confirm("Excluir esta resposta?")) run(async () => { await api.del(`/api/analises/${id}/perguntas/${item.id}`); setHistory((old) => old.filter((entry) => entry.id !== item.id)); }); };
  const toggleReport = (item, value) => run(async () => { await api.patch(`/api/analises/${id}/perguntas/${item.id}`, { no_relatorio: value }); setHistory((old) => old.map((entry) => (entry.id === item.id ? { ...entry, no_relatorio: value } : entry))); });
  return (
    <div className="page">
      <header className="page-head">
        <div><button className="link" onClick={onBack}>‹ Voltar ao painel</button><h1>Perguntar aos dados</h1><p className="muted">{name}. As respostas são calculadas neste computador, por regras estatísticas, sem IA.</p></div>
      </header>
      {info.precisa_senha && <p className="notice warning">Volte ao painel e informe a senha do banco para fazer perguntas.</p>}
      <section className="card stack">
        <label>Escreva o que você quer descobrir
          <div className="ask-row">
            <input value={text} maxLength={300} placeholder="Ex.: o que mais explica a nota da avaliação?" onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && text.trim()) interpret(); }} />
            <button type="button" disabled={busy || !text.trim()} onClick={interpret}>Interpretar</button>
          </div>
        </label>
        {understood && <p className={`notice ${understood.entendido ? "good" : "warning"}`}>{understood.entendido ? <><b>Entendi assim:</b> {understood.entendido} Confira os campos abaixo e clique em Responder.</> : <><b>Preciso de ajuda:</b> complete os campos abaixo.</>}</p>}
        <Builder info={info} spec={spec} setSpec={setSpec} busy={busy} onAsk={ask} />
        {error && <p className="notice critical" role="alert">{error}</p>}
        {note && <p className="notice good">{note}</p>}
      </section>
      {!!info.sugestoes.length && (
        <section className="card stack">
          <h2>Perguntas sugeridas para esta base</h2>
          <div className="suggestions">
            {info.sugestoes.map((item) => <button key={item.titulo} type="button" disabled={busy} onClick={() => ask(item.spec)}><small>{info.tipos[item.tipo].nome}</small>{item.titulo}</button>)}
          </div>
        </section>
      )}
      <div id="respostas" className="stack">
        {history.map((item) => <Answer key={item.id} item={item} theme={theme} busy={busy} level={level} onFollow={ask} onPanel={addPanel} onRemove={remove} onReport={toggleReport} />)}
      </div>
    </div>
  );
}
