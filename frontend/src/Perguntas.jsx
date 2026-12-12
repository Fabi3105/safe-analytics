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
  previsao: ["soma", "contagem", "media", "taxa"], chance: ["taxa"], ab: ["taxa", "media"],
};
const emptySpec = (tipo = "comparar") => ({ tipo, medida: { funcao: "contagem", coluna: null, condicao: null }, filtros: [], escopo: true });

function ColumnSelect({ label, value, options, onChange, testid }) {
  return (
    <label>{label}
      <select data-testid={testid} value={value || ""} onChange={(e) => onChange(e.target.value || null)}>
        <option value="">Selecione</option>
        {options.map((c) => <option key={c.nome} value={c.nome}>{c.rotulo}</option>)}
      </select>
    </label>
  );
}

function ConditionFields({ item, columns, operators, onChange }) {
  return (
    <>
      <ColumnSelect label="Coluna" testid="condicao-coluna" value={item.coluna} options={columns} onChange={(coluna) => onChange({ ...item, coluna })} />
      <label>Condição<select data-testid="condicao-op" value={item.op || "="} onChange={(e) => onChange({ ...item, op: e.target.value })}>{operators.map((op) => <option key={op} value={op}>{OPERATOR_LABELS[op]}</option>)}</select></label>
      {item.op !== "preenchido" && <label>Valor<input data-testid="condicao-valor" value={item.valor ?? ""} onChange={(e) => onChange({ ...item, valor: e.target.value })} /></label>}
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
          <select data-testid="pergunta-tipo" value={spec.tipo} onChange={(e) => changeType(e.target.value)}>
            {Object.entries(info.tipos).map(([key, item]) => <option key={key} value={key}>{item.nome}: {item.pergunta}</option>)}
          </select>
        </label>
        {type.campos.includes("medida") && (
          <label>O que medir
            <select data-testid="pergunta-medida" value={measure.funcao} onChange={(e) => setMeasure({ funcao: e.target.value })}>
              {functions.map((key) => <option key={key} value={key}>{MEASURE_LABELS[key]}</option>)}
            </select>
          </label>
        )}
        {type.campos.includes("medida") && ["soma", "media", "mediana"].includes(measure.funcao) && <ColumnSelect label="Coluna da medida" testid="pergunta-medida-coluna" value={measure.coluna} options={numeric} onChange={(coluna) => setMeasure({ coluna })} />}
        {fields.map((field) => <ColumnSelect key={field} label={fieldLabel(field)} testid={`pergunta-campo-${field}`} value={spec[field]} options={options[field]} onChange={(value) => setSpec({ ...spec, [field]: value })} />)}
        {spec.tipo === "ab" && <label>Grupo de controle (valor)<input value={spec.controle || ""} placeholder="Ex.: A. Vazio: o programa escolhe" onChange={(e) => setSpec({ ...spec, controle: e.target.value })} /></label>}
      </div>
      {type.campos.includes("medida") && measure.funcao === "taxa" && (
        <fieldset className="id-group"><legend>{spec.tipo === "chance" ? "O evento acontece quando" : "A taxa conta os registros em que"}</legend>
          <div className="grid-form"><ConditionFields item={measure.condicao || { op: "=" }} columns={columns} operators={info.operadores} onChange={(condicao) => setMeasure({ condicao })} /></div>
        </fieldset>
      )}
      {spec.tipo === "funil" && (
        <fieldset className="id-group" data-testid="funil-etapas"><legend>Etapas do funil, na ordem (de 2 a 8)</legend>
          {stages.map((item, index) => (
            <div key={index} className="stack">
              <div className="grid-form">
                <label>Nome da etapa {index + 1}<input value={item.nome || ""} placeholder="Opcional" onChange={(e) => setStages(stages.map((stage, i) => (i === index ? { ...stage, nome: e.target.value } : stage)))} /></label>
                <ConditionFields item={item} columns={columns} operators={info.operadores} onChange={(value) => setStages(stages.map((stage, i) => (i === index ? value : stage)))} />
              </div>
              <button type="button" className="link" onClick={() => setStages(stages.filter((_, i) => i !== index))}>Remover etapa {index + 1}</button>
            </div>
          ))}
          <button type="button" data-testid="funil-adicionar-etapa" disabled={stages.length >= 8} onClick={() => setStages([...stages, { op: "=" }])}>+ Adicionar etapa</button>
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
        <button type="button" className="primary" data-testid="pergunta-responder" disabled={busy} onClick={() => onAsk(spec)}>{busy ? "Analisando..." : "Responder"}</button>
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

// Calculadora de tamanho de amostra: antes de um teste A/B, quantos registros sao necessarios.
function SampleSize() {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ tipo: "taxa", base: 10, efeito: 2, desvio: 1, alfa: 5, poder: 80, proporcao_grupos: 1 });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const set = (key, value) => { setForm({ ...form, [key]: value }); setResult(null); };
  const calculate = async () => {
    setError("");
    try { setResult(await api.post("/api/amostra", { parametros: form })); } catch (failure) { setError(failure.message); }
  };
  const field = (key, label, step = "any") => <label>{label}<input type="number" step={step} value={form[key]} onChange={(e) => set(key, e.target.value)} /></label>;
  return (
    <section className="card stack" data-testid="amostra">
      <div className="actions"><h2 className="grow">Tamanho de amostra para um teste A/B</h2><button type="button" data-testid="amostra-abrir" onClick={() => setOpen(!open)}>{open ? "Fechar" : "Calcular"}</button></div>
      {open && (
        <>
          <p className="muted small">Quantos registros cada grupo precisa para detectar a diferença que importa para o negócio. Calcule antes de começar o teste.</p>
          <div className="grid-form">
            <label>O que medir<select value={form.tipo} onChange={(e) => set("tipo", e.target.value)}><option value="taxa">Taxa (conversão, cancelamento...)</option><option value="media">Média (valor, tempo...)</option></select></label>
            {form.tipo === "taxa" ? field("base", "Taxa atual (%)") : field("desvio", "Desvio-padrão da medida")}
            {field("efeito", form.tipo === "taxa" ? "Diferença a detectar (pontos percentuais)" : "Diferença a detectar na média")}
            {field("alfa", "Significância (%)")}
            {field("poder", "Poder (%)")}
            {field("proporcao_grupos", "Variante / controle (1 = metade cada)")}
          </div>
          <div className="actions"><button type="button" className="primary" data-testid="amostra-calcular" onClick={calculate}>Calcular</button></div>
          {error && <p className="notice critical">{error}</p>}
          {result && <><p className="notice good" data-testid="amostra-resultado">{result.texto}</p><p className="muted small">{result.cuidados.join(" ")}</p></>}
        </>
      )}
    </section>
  );
}

// Ficha tecnica: como o numero foi calculado, para quem revisa o metodo.
function Sheet({ value }) {
  if (!value) return null;
  const rows = [
    ["Tipo", value.tipo], ["Método", value.metodo], ["Significância", value.significancia],
    ["Registros na base", fmt(value.registros_base)], ["No recorte da pergunta", fmt(value.registros_recorte)],
    ["Fora do recorte", fmt(value.registros_fora)], ["n do cálculo", value.n_calculo ? fmt(value.n_calculo) : null],
    ["Grupo mínimo", value.grupo_minimo ? `${fmt(value.grupo_minimo)} registros` : null],
    ["Pesos", value.peso ? `coluna ${value.peso}` : "não usados"],
    ["Pergunta nesta versão dos dados", value.numero_pergunta ? `${value.numero_pergunta}ª` : null],
    ["Versão dos dados", value.versao_dados], ["Versão do programa", value.versao_programa], ["Reprodutível", value.reproduzivel],
  ].filter((row) => row[1] !== null && row[1] !== undefined && row[1] !== "");
  return (
    <div className="sheet small" data-testid="resposta-ficha-conteudo">
      <table><tbody>{rows.map(([key, val]) => <tr key={key}><th>{key}</th><td>{val}</td></tr>)}</tbody></table>
      {!!value.recorte?.length && <p><b>Recorte:</b> {value.recorte.join(" ")}</p>}
      {!!value.premissas?.length && <><b>Premissas</b><ul>{value.premissas.map((line) => <li key={line}>{line}</li>)}</ul></>}
      {!!value.limites?.length && <><b>Limites</b><ul>{value.limites.map((line) => <li key={line}>{line}</li>)}</ul></>}
      {value.filtro_sql && <><b>Filtro aplicado</b><pre className="sql-view">{value.filtro_sql}</pre></>}
    </div>
  );
}

function Answer({ item, theme, busy, level, onFollow, onPanel, onRemove, onReport, onScript }) {
  const [sql, setSql] = useState(false);
  const [sheet, setSheet] = useState(false);
  return (
    <article className="card answer" data-testid="resposta">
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
        {item.ficha && <button type="button" data-testid="resposta-ficha" onClick={() => setSheet(!sheet)}>Ficha técnica</button>}
        {level !== "guiado" && (item.painel?.sql || item.evidencia?.consulta_dados) && <button type="button" onClick={() => setSql(!sql)}>SQL</button>}
        {level !== "guiado" && <button type="button" disabled={busy} data-testid="resposta-script-python" onClick={() => onScript(item, "python")} title="Refaz a resposta com o teste estatístico (DuckDB e SciPy)">Script Python</button>}
        {level !== "guiado" && <button type="button" disabled={busy} data-testid="resposta-script-sql" onClick={() => onScript(item, "sql")} title="Refaz contagens, gráfico e números por grupo no DuckDB">Script SQL</button>}
        {item.painel?.sql && <button type="button" data-testid="resposta-adicionar-painel" disabled={busy} onClick={() => onPanel(item)}>Adicionar ao painel</button>}
        <button type="button" className="danger" disabled={busy} onClick={() => onRemove(item)}>Excluir</button>
      </div>
      {sheet && <Sheet value={item.ficha} />}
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
  if (!info) return <div className="page"><button className="link" data-testid="perguntas-voltar" onClick={onBack}>‹ Voltar ao painel</button>{error ? <p className="notice critical">{error}</p> : <p className="muted">Carregando...</p>}</div>;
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
  const downloadScript = (item, formato) => run(async () => {
    const bundle = await api.get(`/api/analises/${id}/perguntas/${item.id}/script?formato=${formato}`);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([bundle.texto], { type: formato === "sql" ? "application/sql;charset=utf-8" : "text/x-python;charset=utf-8" }));
    link.download = bundle.nome;
    link.click();
    URL.revokeObjectURL(link.href);
    setNote(`Script ${formato === "sql" ? "SQL" : "Python"} baixado. Exporte a base higienizada em Parquet e informe o caminho no início do script.`);
  });
  const addPanel = (item) => run(async () => { await api.post(`/api/analises/${id}/perguntas/${item.id}/painel`); setNote("Gráfico adicionado ao painel."); });
  const remove = (item) => { if (window.confirm("Excluir esta resposta?")) run(async () => { await api.del(`/api/analises/${id}/perguntas/${item.id}`); setHistory((old) => old.filter((entry) => entry.id !== item.id)); }); };
  const toggleReport = (item, value) => run(async () => { await api.patch(`/api/analises/${id}/perguntas/${item.id}`, { no_relatorio: value }); setHistory((old) => old.map((entry) => (entry.id === item.id ? { ...entry, no_relatorio: value } : entry))); });
  return (
    <div className="page" data-testid="tela-perguntas">
      <header className="page-head">
        <div><button className="link" data-testid="perguntas-voltar" onClick={onBack}>‹ Voltar ao painel</button><h1>Perguntar aos dados</h1><p className="muted">{name}. As respostas são calculadas neste computador, por regras estatísticas, sem IA.</p></div>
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
        {error && <p className="notice critical" data-testid="erro" role="alert">{error}</p>}
        {note && <p className="notice good">{note}</p>}
      </section>
      <SampleSize />
      {!!info.sugestoes.length && (
        <section className="card stack">
          <h2>Perguntas sugeridas para esta base</h2>
          <div className="suggestions">
            {info.sugestoes.map((item) => <button key={item.titulo} type="button" disabled={busy} onClick={() => ask(item.spec)}><small>{info.tipos[item.tipo].nome}</small>{item.titulo}</button>)}
          </div>
        </section>
      )}
      <div id="respostas" className="stack">
        {history.map((item) => <Answer key={item.id} item={item} theme={theme} busy={busy} level={level} onFollow={ask} onPanel={addPanel} onRemove={remove} onReport={toggleReport} onScript={downloadScript} />)}
      </div>
    </div>
  );
}
