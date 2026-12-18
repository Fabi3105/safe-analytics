import React, { useCallback, useEffect, useMemo, useState } from "react";
import LogoEditor from "./LogoEditor.jsx";
import { api, fileToBase64, fmt, fmtDate, fmtSize, onProgress } from "./api.js";
import AuditPage from "./AuditPage.jsx";
import Chart from "./Chart.jsx";
import { SHAPES, chartChoices, chartSeries, columnValue, recentChange, resolveChart, smallGroups, targetStatus } from "./chartRules.js";
import { numero } from "./formato.js";
import Perguntas from "./Perguntas.jsx";

export const LevelContext = React.createContext("analista");
const useLevel = () => React.useContext(LevelContext);
const RANK = { guiado: 0, analista: 1, avancado: 2 };
const atLeast = (level, wanted) => RANK[level] >= RANK[wanted];
const LEVELS = [["guiado", "Guiado"], ["analista", "Analista"], ["avancado", "Avançado"]];

export const GLOSSARY = {
  "mediana": "O valor do meio: metade dos casos fica abaixo e metade acima. Poucos valores extremos não a distorcem, ao contrário da média.",
  "margem de erro": "Quanto o número pode variar só pelo acaso. Com 95% de confiança, o valor real fica dentro de mais ou menos essa margem.",
  "correlação": "Mede se duas medidas sobem e descem juntas, de -1 a 1. Perto de 0, não há relação. Correlação não prova causa.",
  "spearman": "Correlação que compara as posições (do menor para o maior), e não os valores. Funciona bem com notas de 1 a 5 e valores muito desiguais.",
  "curva abc": "Ordena os itens do que mais fatura para o que menos fatura. A: os que somam 80% do faturamento. B: os 15% seguintes. C: os 5% finais.",
  "recência": "Dias desde a última compra do cliente até o fim do período.",
  "frequência": "Quantas vezes o cliente comprou no período.",
  "projeção": "Estimativa dos próximos meses pela tendência dos meses anteriores. A faixa mostra a incerteza: quanto mais larga, menos previsível.",
  "p.p.": "Pontos percentuais: a diferença entre dois percentuais. De 5% para 7% são 2 p.p., que equivalem a 40% a mais.",
  "ticket médio": "Valor médio gasto por pedido.",
  "valor-p": "Chance de ver uma diferença assim só por acaso, se na verdade não houvesse diferença. Abaixo de 0,05, costuma-se considerar a diferença real.",
  "meta": "Valor que o indicador deve atingir. Verde cumpre, amarelo está perto (dentro da tolerância) e vermelho está longe.",
  "pseudonimizar": "Troca o valor por um código que não revela a pessoa, mas repete o mesmo código para o mesmo valor. Permite contar clientes sem expor quem são.",
  "mascarar": "Esconde parte do valor, como ***.456.789-**.",
  "higienização": "Limpeza da base: padroniza nomes, trata vazios e converte números e datas gravados como texto. O arquivo original não muda.",
  "recompra": "Clientes que fizeram dois pedidos ou mais no período.",
  "atraso": "Entrega feita depois da data prometida ao cliente.",
};

function Help({ term }) {
  const text = GLOSSARY[term];
  if (!text) return null;
  return <details className="help no-present"><summary aria-label={`O que é ${term}?`} title={`O que é ${term}?`}>?</summary><p><b>{term[0].toUpperCase() + term.slice(1)}:</b> {text}</p></details>;
}

function HelpFor({ text }) {
  const lower = String(text || "").toLowerCase();
  return Object.keys(GLOSSARY).filter((key) => lower.includes(key)).slice(0, 2).map((key) => <Help key={key} term={key} />);
}

const plain = (text) => String(text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const STOP = new Set(["para", "como", "qual", "quais", "quanto", "quantos", "porque", "sobre", "entre", "mais", "menos", "esta", "este", "isso", "pelo", "pela", "dos", "das", "com", "que", "nos", "nas", "uma", "por", "ter", "tem", "foi", "sao", "estao"]);
const keywords = (text) => [...new Set(plain(text).split(/[^a-z0-9]+/).filter((word) => word.length >= 4 && !STOP.has(word)).map((word) => word.slice(0, 5)))];

const ACTIONS = [
  ["manter", "Manter original"],
  ["mascarar", "Mascarar"],
  ["pseudonimizar", "Pseudonimizar"],
  ["remover", "Remover"],
];
const PANEL_TYPES = [
  ["indicador", "Indicador"],
  ["linha", "Linha"],
  ["barra", "Barras"],
  ["histograma", "Histograma"],
  ["tabela", "Tabela"],
];

function Mark({ dark = false, size = 26 }) {
  return (
    <svg className="mark" width={size} height={size} viewBox="0 0 100 100" aria-hidden="true">
      <path fill={dark ? "#ffffff" : "#0f2747"} d="M50 4 88 16V48C88 72 71 88 50 96 29 88 12 72 12 48V16Z" />
      <rect x="29" y="57" width="11" height="17" rx="2" fill={dark ? "#0f2747" : "#ffffff"} />
      <rect x="44.5" y="45" width="11" height="29" rx="2" fill={dark ? "#0f2747" : "#ffffff"} />
      <rect x="60" y="31" width="11" height="43" rx="2" fill="#22b8cf" />
    </svg>
  );
}

function Logo({ dark = false }) {
  return <span className={`logo ${dark ? "on-dark" : ""}`}><Mark dark={dark} /><span><b>Safe</b> Analytics</span></span>;
}

function IdentityForm({ initial, submitLabel, onSubmit, onCancel, busy, error }) {
  const [data, setData] = useState({ analista: "", cargo: "", contato: "", empresa: "", ...initial });
  const [logo, setLogo] = useState(initial?.logo || null);
  const [upload, setUpload] = useState(null);
  const [removed, setRemoved] = useState(false);
  const [editing, setEditing] = useState(null);
  const set = (key) => (event) => setData((old) => ({ ...old, [key]: event.target.value }));
  // A imagem escolhida abre no editor: o analista enquadra o logo na area que vai ao painel e ao relatorio.
  const pick = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setEditing(`data:${file.type || "image/png"};base64,${await fileToBase64(file)}`);
  };
  const applyLogo = (encoded) => {
    setUpload(encoded);
    setLogo(encoded);
    setRemoved(false);
    setEditing(null);
  };
  const submit = (event) => {
    event.preventDefault();
    const { logo: _ignored, ...fields } = data;
    onSubmit({ ...fields, ...(upload ? { logo: upload } : {}), ...(removed ? { remover_logo: true } : {}) });
  };
  return (
    <form className="stack" onSubmit={submit}>
      <fieldset className="id-group">
        <legend>Analista responsável</legend>
        <div className="grid-form">
          <label>Nome *<input data-testid="identificacao-analista" value={data.analista} required maxLength={120} autoFocus onChange={set("analista")} /></label>
          <label>Cargo<input value={data.cargo} maxLength={120} onChange={set("cargo")} /></label>
          <label className="wide">Contato<input value={data.contato} maxLength={160} placeholder="E-mail ou telefone profissional" onChange={set("contato")} /></label>
        </div>
      </fieldset>
      <fieldset className="id-group">
        <legend>Empresa a que a análise se destina</legend>
        <label>Nome da empresa *<input data-testid="identificacao-empresa" value={data.empresa} required maxLength={160} onChange={set("empresa")} /></label>
        <div className="logo-pick">
          <div className="logo-slot">{logo ? <img src={`data:image/png;base64,${logo}`} alt="Logo da empresa" /> : <span className="muted">Sem logo</span>}</div>
          <div className="actions start">
            <label className="file-btn">{logo ? "Trocar logo" : "Enviar logo (opcional)"}<input type="file" accept="image/png,image/jpeg,image/webp" onChange={pick} /></label>
            {logo && <button type="button" onClick={() => setEditing(`data:image/png;base64,${logo}`)}>Ajustar logo</button>}
            {logo && <button type="button" onClick={() => { setLogo(null); setUpload(null); setRemoved(true); }}>Remover</button>}
          </div>
        </div>
        {editing && <LogoEditor source={editing} onApply={applyLogo} onCancel={() => setEditing(null)} />}
      </fieldset>
      <Notice error={error} />
      <div className="actions">
        {onCancel && <button type="button" onClick={onCancel}>Cancelar</button>}
        <button className="primary" data-testid="identificacao-enviar" disabled={busy}>{busy ? "Salvando..." : submitLabel}</button>
      </div>
    </form>
  );
}

function IdentityStart({ onDone }) {
  const [initial, setInitial] = useState(null);
  const { busy, error, run } = useAction();
  useEffect(() => { run(async () => setInitial(await api.get("/api/identificacao"))); }, [run]);
  const save = (dados) => run(async () => { await api.put("/api/identificacao", { dados }); onDone(); });
  return (
    <main className="welcome">
      <aside className="welcome-brand">
        <Logo dark />
        <div>
          <h1>Análise de dados sigilosos, do dado ao relatório.</h1>
          <p>Tudo roda neste computador. Nenhum dado sai daqui.</p>
        </div>
      </aside>
      <section className="welcome-form">
        <h2>Identificação da análise</h2>
        <p className="muted">Estes dados aparecem no dashboard e no relatório final. Confira ao trocar de cliente.</p>
        {initial && <IdentityForm initial={initial} submitLabel="Continuar" busy={busy} error={error} onSubmit={save} />}
      </section>
    </main>
  );
}

function Notice({ error }) {
  return error ? <p className="notice critical" data-testid="erro" role="alert"><b>Erro:</b> {error}</p> : null;
}

function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = useCallback(async (action) => {
    setBusy(true);
    setError("");
    try {
      return await action();
    } catch (failure) {
      setError(failure.message);
      return undefined;
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, error, run, setError };
}

function Unlock({ exists, onDone, idle = false }) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const { busy, error, run, setError } = useAction();
  const submit = (event) => {
    event.preventDefault();
    if (!exists && password !== confirm) return setError("As senhas não coincidem.");
    run(async () => {
      await api.post("/api/desbloquear", { senha: password });
      onDone();
    });
  };
  return (
    <main className="unlock">
      <form className="card unlock-card" onSubmit={submit}>
        <div className="brand large"><Logo /></div>
        <h1 data-testid="tela-cofre">{exists ? "Abrir o cofre" : "Criar o cofre"}</h1>
        {idle && <p className="notice warning">O cofre foi fechado por inatividade. Nada foi perdido: digite a senha para continuar.</p>}
        <p className="muted">
          {exists ? "Digite a senha para acessar as análises." : "Tudo que for salvo neste drive será criptografado com esta senha. Ela não pode ser recuperada."}
        </p>
        <label>Senha<input data-testid="senha" type="password" value={password} autoFocus minLength={10} required autoComplete="off" onChange={(e) => setPassword(e.target.value)} /></label>
        {!exists && <label>Confirmar senha<input data-testid="senha-confirmar" type="password" value={confirm} minLength={10} required autoComplete="off" onChange={(e) => setConfirm(e.target.value)} /></label>}
        <Notice error={error} />
        <button className="primary" data-testid="cofre-enviar" disabled={busy}>{busy ? "Abrindo..." : exists ? "Abrir" : "Criar cofre"}</button>
        {!exists && <BringVault onDone={onDone} />}
      </form>
    </main>
  );
}

// Programa novo, sem cofre: trazer o cofre da versao anterior ou de um backup. Nada e sobrescrito.
function BringVault({ onDone }) {
  const [mode, setMode] = useState("");
  const [folder, setFolder] = useState("");
  const [backups, setBackups] = useState(null);
  const [chosen, setChosen] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, run, setError } = useAction();
  const pick = () => run(async () => {
    const { pasta } = await api.post("/api/pastas/escolher", {}, true);
    if (!pasta) return;
    setFolder(pasta);
    if (mode === "backup") {
      const found = await api.get(`/api/cofre/backups?pasta=${encodeURIComponent(pasta)}`);
      setBackups(found);
      setChosen(found[0]?.caminho || "");
    }
  });
  const submit = () => run(async () => {
    if (mode === "anterior") await api.post("/api/cofre/importar", { pasta: folder, senha: password });
    else await api.post("/api/cofre/restaurar", { caminho: chosen, senha: password });
    onDone();
  });
  const choose = (value) => { setMode(value); setFolder(""); setBackups(null); setChosen(""); setPassword(""); setError(""); };
  return (
    <div className="stack bring-vault">
      <p className="muted small"><b>Já usava o Safe Analytics?</b> Traga as análises em vez de criar um cofre vazio.</p>
      <div className="actions">
        <button type="button" className={mode === "anterior" ? "primary" : ""} onClick={() => choose("anterior")}>Trazer da versão anterior</button>
        <button type="button" className={mode === "backup" ? "primary" : ""} onClick={() => choose("backup")}>Restaurar um backup</button>
      </div>
      {mode && (
        <div className="stack">
          <p className="muted small">{mode === "anterior"
            ? "Escolha a pasta do programa antigo (a que tem o SafeAnalytics.exe). O cofre é copiado e o original fica intacto."
            : "Escolha a pasta onde estão os backups (.sabk). Cada arquivo é conferido antes de ser restaurado."}</p>
          <div className="actions"><button type="button" disabled={busy} onClick={pick}>Escolher pasta</button>{folder && <code className="grow">{folder}</code>}</div>
          {mode === "backup" && backups && (backups.length
            ? <label>Backup<select value={chosen} onChange={(e) => setChosen(e.target.value)}>{backups.map((item) => <option key={item.caminho} value={item.caminho}>{item.nome} · {fmtDate(item.modificado_em)} · {fmtSize(item.bytes)}</option>)}</select></label>
            : <p className="notice warning">Nenhum backup (.sabk) nesta pasta.</p>)}
          {folder && (mode === "anterior" || chosen) && (
            <>
              <label>Senha do cofre {mode === "anterior" ? "antigo" : "do backup"}<input type="password" value={password} minLength={10} autoComplete="off" onChange={(e) => setPassword(e.target.value)} /></label>
              <button type="button" className="primary" disabled={busy || password.length < 10} onClick={submit}>{busy ? "Conferindo..." : mode === "anterior" ? "Trazer o cofre" : "Restaurar"}</button>
            </>
          )}
          <Notice error={error} />
        </div>
      )}
    </div>
  );
}

// Backup do cofre: um arquivo cifrado com a mesma senha. Sem a senha, nem o backup abre.
function VaultBackup() {
  const [status, setStatus] = useState(null);
  const [done, setDone] = useState(null);
  const { busy, error, run } = useAction();
  const load = useCallback(() => api.get("/api/cofre/backup").then(setStatus).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  if (!status) return null;
  const save = () => run(async () => {
    const { pasta } = await api.post("/api/pastas/escolher", {}, true);
    if (!pasta) return;
    setDone(await api.post("/api/cofre/backup", { pasta }));
    await load();
  });
  return (
    <section className={`card stack ${status.lembrar ? "backup-due" : ""}`}>
      <div className="actions">
        <div className="grow">
          <b>Backup do cofre</b>
          <p className="muted small">{status.ultimo ? `Último backup: ${fmtDate(status.ultimo)} (${status.dias} ${status.dias === 1 ? "dia" : "dias"} atrás).` : "Nenhum backup feito ainda."}
            {" "}A senha não pode ser recuperada: guarde o backup em outro lugar (outro pen drive ou pasta da rede da equipe). Ele continua cifrado com a mesma senha.</p>
        </div>
        <button type="button" className={status.lembrar ? "primary" : ""} disabled={busy} onClick={save}>{busy ? "Gravando..." : "Fazer backup agora"}</button>
      </div>
      {status.lembrar && !done && <p className="notice warning">{status.ultimo ? `Faz mais de ${status.dias_lembrete} dias desde o último backup.` : "Ainda não há backup das análises."} Se o pen drive se perder ou estragar, as análises vão junto.</p>}
      {done && <p className="notice good">Backup gravado e conferido: {done.analises} {done.analises === 1 ? "análise" : "análises"}, {fmtSize(done.bytes)}.</p>}
      <Notice error={error} />
    </section>
  );
}

function FileBrowser({ onSelect, onPickFolder, selected = [], extensions = "" }) {
  const [folder, setFolder] = useState({ caminho: "", pai: null, itens: [] });
  const { busy, error, run } = useAction();
  const open = useCallback((path) => run(async () => setFolder(await api.get(`/api/arquivos?caminho=${encodeURIComponent(path)}&extensoes=${encodeURIComponent(extensions)}`))), [run, extensions]);
  useEffect(() => { open(""); }, [open]);
  const visible = folder.itens.filter((item) => !item.pasta).map((item) => item.caminho);
  const allMarked = visible.length > 0 && visible.every((item) => selected.includes(item));
  const toggle = (path) => onSelect(selected.includes(path) ? selected.filter((item) => item !== path) : [...selected, path]);
  const toggleAll = () => onSelect(allMarked ? selected.filter((item) => !visible.includes(item)) : [...new Set([...selected, ...visible])]);
  return (
    <div className="browser">
      <div className="browser-path">
        <button type="button" data-testid="navegador-voltar" disabled={folder.pai === null || busy} onClick={() => open(folder.pai)}>Voltar</button>
        <code className="grow">{folder.caminho || "Unidades deste computador"}</code>
        {visible.length > 1 && <button type="button" onClick={toggleAll}>{allMarked ? "Desmarcar todos" : "Marcar todos"}</button>}
        {onPickFolder && folder.caminho && <button type="button" onClick={() => onPickFolder(folder.caminho)}>Usar esta pasta</button>}
      </div>
      <Notice error={error} />
      <ul>
        {folder.itens.map((item) => (
          <li key={item.caminho}>
            {item.pasta ? (
              <button type="button" data-testid={`navegador-item-${item.caminho.toLowerCase()}`} onClick={() => open(item.caminho)}>
                <span className="ico folder" aria-hidden="true" />
                <span className="grow">{item.nome}</span>
                <span className="muted">Pasta</span>
              </button>
            ) : (
              <label className={`file-row ${selected.includes(item.caminho) ? "on" : ""}`}>
                <input data-testid={`navegador-marcar-${item.caminho.toLowerCase()}`} type="checkbox" checked={selected.includes(item.caminho)} onChange={() => toggle(item.caminho)} />
                <span className="ico file" aria-hidden="true" />
                <span className="grow">{item.nome}</span>
                <span className="muted">{fmtSize(item.tamanho)}</span>
              </label>
            )}
          </li>
        ))}
        {!folder.itens.length && !busy && <li className="muted pad">Nenhum arquivo compatível nesta pasta.</li>}
      </ul>
    </div>
  );
}

function SelectionNotice({ folder, files }) {
  if (folder) return <p className="notice good"><b>Pasta selecionada:</b> <code>{folder}</code></p>;
  if (!files.length) return null;
  const names = files.map((item) => item.split(/[\\/]/).pop());
  return <p className="notice good"><b>{files.length === 1 ? "1 arquivo selecionado" : `${files.length} arquivos selecionados`}:</b> <code>{names.slice(0, 6).join(", ")}{names.length > 6 ? ` e mais ${names.length - 6}` : ""}</code></p>;
}

const normalizeName = (text) => String(text).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
const KEY_HINT = /(^|_)(id|cod|codigo|chave|cpf|cnpj|key)($|_)/;

function suggestLink(leftTable, rightTable) {
  const pairs = [];
  leftTable.colunas.forEach((left) => rightTable.colunas.forEach((right) => {
    const a = normalizeName(left);
    const b = normalizeName(right);
    if (a === b) pairs.push({ left, right, score: KEY_HINT.test(a) ? 3 : 1 });
    else if (KEY_HINT.test(a) && KEY_HINT.test(b) && (a.endsWith(b) || b.endsWith(a))) pairs.push({ left, right, score: 2 });
  }));
  pairs.sort((x, y) => y.score - x.score);
  const best = pairs[0];
  const digits = best && /(cpf|cnpj|cep|telefone)/.test(normalizeName(best.left));
  return {
    esquerda: leftTable.apelido, direita: rightTable.apelido, coluna_esquerda: best?.left || leftTable.colunas[0],
    coluna_direita: best?.right || rightTable.colunas[0], tipo: "esquerda", normalizacao: digits ? "digitos" : "texto",
  };
}

const CARDINALITY = { "1:1": "um para um", "1:N": "um para muitos, agregada", "N:1": "muitos para um" };

const LEVEL_NORMALIZERS = [["ibge6", "Código IBGE (6 ou 7 dígitos viram o mesmo)"], ["digitos", "Só números (códigos, CNPJ)"], ["nome", "Nome (ignora acentos, maiúsculas e pontuação)"], ["texto", "Texto (ignora maiúsculas e espaços)"]];

// Fontes de origens diferentes ligadas por um campo comum, como o município. Cada fonte é somada nesse nível antes de juntar.
function LevelSetup({ tables, level, setLevel, invalidate, tablePayload }) {
  const sources = level.fontes || {};
  const [hints, setHints] = useState([]);
  const { busy, error, run } = useAction();
  const suggest = () => run(async () => {
    const result = await api.post("/api/cruzamento/nivel/sugerir", { tabelas: tablePayload() });
    setHints(result.explicacao);
    if (!result.nivel) return;
    const fontes = { ...sources };
    result.nivel.fontes.forEach(({ apelido, ...rest }) => { fontes[apelido] = rest; });
    setLevel({ ...level, nome: result.nivel.nome, fontes });
    invalidate();
  });
  const set = (name, change) => { setLevel({ ...level, fontes: { ...sources, [name]: { ...sources[name], ...change } } }); invalidate(); };
  const byName = (name) => tables.find((t) => t.apelido === name);
  const columnSelect = (table, value, onChange, label, optional = false, testid = undefined) => (
    <label>{label}<select data-testid={testid} value={value || ""} onChange={(e) => onChange(e.target.value)}>{optional && <option value="">Nenhuma</option>}{table.colunas.map((c) => <option key={c}>{c}</option>)}</select></label>
  );
  return (
    <div className="stack">
      <div className="actions start">
        <button type="button" data-testid="nivel-sugerir" disabled={busy} onClick={suggest}>{busy ? "Reconhecendo colunas..." : "Sugerir automaticamente"}</button>
        <span className="muted small">Reconhece código IBGE, nome do município com UF e CNPJ pelo formato dos valores, sem mostrar nenhum valor.</span>
      </div>
      <Notice error={error} />
      {!!hints.length && <ul className="notice good small" data-testid="nivel-explicacao">{hints.map((text) => <li key={text}>{text}</li>)}</ul>}
      <div className="grid-form">
        <label>Nome do campo comum<input value={level.nome} maxLength={30} placeholder="municipio" onChange={(e) => { setLevel({ ...level, nome: e.target.value }); invalidate(); }} /></label>
        <label>Dividir os totais por (opcional)
          <select value={level.denominador ? `${level.denominador.fonte}|${level.denominador.coluna}` : ""} onChange={(e) => { const [fonte, coluna] = e.target.value.split("|"); setLevel({ ...level, denominador: e.target.value ? { fonte, coluna } : null }); invalidate(); }}>
            <option value="">Não dividir</option>
            {tables.flatMap((t) => t.colunas.map((c) => <option key={`${t.apelido}|${c}`} value={`${t.apelido}|${c}`}>{t.apelido}: {c}</option>))}
          </select>
        </label>
      </div>
      <p className="muted small">O denominador, como o total de eleitores ou de habitantes, cria colunas "por mil" para comparar lugares de tamanhos diferentes. Totais sem divisão crescem com o tamanho do lugar.</p>
      {tables.map((t) => {
        const item = sources[t.apelido] || {};
        const bridge = item.traducao ? byName(item.traducao.fonte) : null;
        return (
          <fieldset className="id-group" data-testid={`nivel-fonte-${t.apelido}`} key={t.apelido}>
            <legend>Campo comum em {t.apelido}</legend>
            <div className="join-grid">
              {columnSelect(t, item.colunas?.[0], (value) => set(t.apelido, { colunas: [value, ...(item.colunas || []).slice(1)].filter(Boolean) }), "Coluna")}
              {columnSelect(t, item.colunas?.[1], (value) => set(t.apelido, { colunas: [item.colunas?.[0], value].filter(Boolean) }), "E também (ex.: UF)", true)}
              <label>Comparar como<select value={item.normalizacao || "texto"} onChange={(e) => set(t.apelido, { normalizacao: e.target.value })}>{LEVEL_NORMALIZERS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
              {columnSelect(t, item.rotulos?.nome, (value) => set(t.apelido, { rotulos: { ...(item.rotulos || {}), nome: value || undefined } }), "Nome do lugar (opcional)", true)}
            </div>
            <label className="check"><input type="checkbox" checked={!!item.traducao} onChange={(e) => set(t.apelido, { traducao: e.target.checked ? { fonte: tables.find((o) => o.apelido !== t.apelido)?.apelido, colunas: [], para: "", normalizacao_para: "ibge6" } : null })} />Esta fonte não tem o mesmo código: traduzir pelo dicionário de outra fonte (ex.: nome e UF → código)</label>
            {item.traducao && bridge && (
              <div className="join-grid">
                <label>Fonte com código e nome<select value={item.traducao.fonte} onChange={(e) => set(t.apelido, { traducao: { ...item.traducao, fonte: e.target.value, colunas: [], para: "" } })}>{tables.filter((o) => o.apelido !== t.apelido).map((o) => <option key={o.apelido}>{o.apelido}</option>)}</select></label>
                {(item.colunas || []).map((_c, index) => columnSelect(bridge, item.traducao.colunas[index], (value) => { const cols = [...item.traducao.colunas]; cols[index] = value; set(t.apelido, { traducao: { ...item.traducao, colunas: cols } }); }, `Equivale a ${item.colunas[index]} em`))}
                {columnSelect(bridge, item.traducao.para, (value) => set(t.apelido, { traducao: { ...item.traducao, para: value } }), "Código usado no campo comum")}
                <label>Comparar o código como<select value={item.traducao.normalizacao_para} onChange={(e) => set(t.apelido, { traducao: { ...item.traducao, normalizacao_para: e.target.value } })}>{LEVEL_NORMALIZERS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
              </div>
            )}
            <details>
              <summary data-testid="nivel-filtro-abrir">Filtrar linhas ou abrir por categoria (opcional)</summary>
              <div className="join-grid">
                {columnSelect(t, item.filtro?.coluna, (value) => set(t.apelido, { filtro: value ? { ...(item.filtro || {}), coluna: value } : null }), "Usar só as linhas em que", true)}
                {item.filtro?.coluna && <label>for igual a<input value={item.filtro.valor || ""} placeholder="ex.: 2 (segundo turno)" onChange={(e) => set(t.apelido, { filtro: { ...item.filtro, valor: e.target.value } })} /></label>}
                {columnSelect(t, item.abrir?.coluna, (value) => set(t.apelido, { abrir: value ? { ...(item.abrir || {}), coluna: value, medida: item.abrir?.medida || t.colunas[0] } : null }), "Abrir em % por categoria de", true, "nivel-abrir-coluna")}
                {item.abrir?.coluna && columnSelect(t, item.abrir.medida, (value) => set(t.apelido, { abrir: { ...item.abrir, medida: value } }), "Somando a coluna", false, "nivel-abrir-medida")}
              </div>
              <p className="muted small">Exemplo: na eleição, use só o 2º turno e abra os votos por candidato. Cada candidato vira uma coluna com o percentual dos votos em cada lugar.</p>
            </details>
          </fieldset>
        );
      })}
    </div>
  );
}

// Nomes que nao acharam o cadastro: o analista decide quais grafias equivalem. Nada e ligado sozinho.
function NameMatches({ item, onAccept, busy }) {
  const gaps = item.sem_traducao;
  const [marked, setMarked] = useState(() => new Set(gaps.sugestoes.filter((s) => s.similaridade >= 0.95).map((s) => s.origem)));
  if (!gaps.chaves) return null;
  const toggle = (origem) => setMarked((old) => { const next = new Set(old); if (next.has(origem)) next.delete(origem); else next.add(origem); return next; });
  return (
    <div className="notice warning stack" data-testid="nivel-sem-traducao">
      <p><b>● {fmt(gaps.chaves)} {gaps.chaves === 1 ? "nome" : "nomes"} de {item.fonte} sem tradução</b> ({fmt(gaps.linhas)} linhas). {gaps.sugestoes.length ? "Confira as grafias parecidas no cadastro e marque só as que são o mesmo lugar." : "Nenhuma grafia parecida no cadastro."}</p>
      {!!gaps.sugestoes.length && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Usar</th><th>Em {item.fonte}</th><th>No cadastro</th><th className="num">Semelhança</th><th className="num">Linhas</th></tr></thead>
            <tbody>{gaps.sugestoes.map((s) => (
              <tr key={s.origem}>
                <td><input data-testid="nivel-equivalencia" type="checkbox" aria-label={`Usar ${s.destino} para ${s.origem}`} checked={marked.has(s.origem)} onChange={() => toggle(s.origem)} /></td>
                <td>{s.origem}</td><td>{s.destino}</td><td className="num">{fmt(Math.round(s.similaridade * 100))}%</td><td className="num">{fmt(s.linhas)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {!!gaps.sugestoes.length && <div className="actions start"><button type="button" disabled={busy || !marked.size} data-testid="nivel-aceitar-equivalencias" onClick={() => onAccept(Object.fromEntries(gaps.sugestoes.filter((s) => marked.has(s.origem)).map((s) => [s.origem, s.destino])))}>Aceitar marcadas e verificar de novo</button></div>}
    </div>
  );
}

function JoinBuilder({ onNext }) {
  const [mode, setMode] = useState("chave");
  const [level, setLevel] = useState({ nome: "municipio", fontes: {}, denominador: null });
  const [tables, setTables] = useState([]);
  const [links, setLinks] = useState({});
  const [draft, setDraft] = useState(null);
  const [browsing, setBrowsing] = useState(true);
  const [preview, setPreview] = useState(null);
  const [accepted, setAccepted] = useState(false);
  const [unlinked, setUnlinked] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [templateName, setTemplateName] = useState("");
  const [templateNote, setTemplateNote] = useState(null);
  const [replacing, setReplacing] = useState(null);
  const { busy, error, run } = useAction();
  const loadTemplates = useCallback(() => api.get("/api/cruzamento/modelos").then(setTemplates).catch(() => setTemplates([])), []);
  useEffect(() => { loadTemplates(); }, [loadTemplates]);
  const invalidate = () => { setPreview(null); setAccepted(false); };
  const baseName = (caminho) => normalizeName(caminho.split(/[\\/]/).filter(Boolean).pop().replace(/\.[^.]+$/, "")).slice(0, 30) || "fonte";
  const pickFolder = (caminho) => setDraft({ caminho, pasta: true, arquivos: [], apelido: baseName(caminho), padrao: "", linhas_ignoradas: 0, aba: "" });
  const pickFiles = (arquivos) => {
    if (!arquivos.length) { setDraft(null); return; }
    setDraft((old) => ({
      padrao: "", linhas_ignoradas: 0, aba: "", ...(old?.pasta ? {} : old), pasta: false, caminho: arquivos[0], arquivos,
      // Com vários arquivos, tira o final numérico: vendas_2025_01 vira vendas.
      apelido: old?.nomeEditado ? old.apelido : arquivos.length > 1 ? baseName(arquivos[0]).replace(/(_\d+)+$/, "") || "fonte" : baseName(arquivos[0]),
    }));
  };
  const add = () => run(async () => {
    if (replacing) {
      // Troca o arquivo de uma fonte e mantém o nome e a configuração dela, como no mês seguinte de um modelo.
      const info = await api.post("/api/cruzamento/colunas", { tabela: { ...draft, apelido: replacing, linhas_ignoradas: Number(draft.linhas_ignoradas) || 0 } });
      setTables((old) => old.map((t) => (t.apelido === replacing ? { ...t, ...draft, apelido: replacing, colunas: info.colunas, linhas: info.linhas, linhas_ignoradas: Number(draft.linhas_ignoradas) || 0 } : t)));
      setReplacing(null);
      setDraft(null);
      setBrowsing(false);
      setTemplateNote(null);
      invalidate();
      return;
    }
    if (tables.some((t) => t.apelido === normalizeName(draft.apelido))) throw new Error("Use um nome diferente para cada fonte.");
    const info = await api.post("/api/cruzamento/colunas", { tabela: { ...draft, linhas_ignoradas: Number(draft.linhas_ignoradas) || 0 } });
    const table = { ...draft, apelido: info.apelido, colunas: info.colunas, linhas: info.linhas, linhas_ignoradas: Number(draft.linhas_ignoradas) || 0 };
    if (tables.length) setLinks((old) => ({ ...old, [table.apelido]: suggestLink(tables[0], table) }));
    const guess = table.colunas.find((c) => /mun|ibge|cidade/i.test(c) && /(cod|^co_|^cd_|ibge|^id)/i.test(c)) || table.colunas.find((c) => /munic|cidade/i.test(c)) || table.colunas[0];
    setLevel((old) => ({ ...old, fontes: { ...old.fontes, [table.apelido]: { colunas: [guess], normalizacao: /ibge|mun/i.test(guess) && !/^(nm|no|nom)_?/i.test(guess) ? "ibge6" : "nome" } } }));
    setTables((old) => [...old, table]);
    setDraft(null);
    setBrowsing(false);
    invalidate();
  });
  const detect = () => run(async () => {
    const model = await api.post("/api/cruzamento/sugerir", { arquivos: draft.arquivos });
    if (!model.ligacoes.length) throw new Error("Não encontramos colunas-chave em comum entre os arquivos. Adicione as fontes e escolha as ligações manualmente.");
    setTables(model.tabelas.map((t) => ({ ...t, pasta: false, padrao: "", aba: "", linhas_ignoradas: 0 })));
    setLinks(Object.fromEntries(model.ligacoes.map((link) => [link.direita, link])));
    setUnlinked(model.nao_ligadas);
    setDraft(null);
    setBrowsing(false);
    invalidate();
  });
  const remove = (name) => {
    const rest = tables.filter((t) => t.apelido !== name);
    const next = {};
    rest.slice(1).forEach((t) => {
      const current = links[t.apelido];
      next[t.apelido] = current && current.esquerda !== name && rest[0].apelido !== t.apelido ? current : suggestLink(rest[0], t);
    });
    setTables(rest);
    setLinks(next);
    invalidate();
  };
  const setLink = (name, change) => { setLinks((old) => ({ ...old, [name]: { ...old[name], ...change } })); invalidate(); };
  const payload = () => ({
    tabelas: tables.map(({ apelido, caminho, arquivos, padrao, linhas_ignoradas, aba }) => ({ apelido, caminho, arquivos, padrao, linhas_ignoradas, aba })),
    ligacoes: tables.slice(1).map((t) => links[t.apelido]),
  });
  const levelPayload = () => ({
    tabelas: payload().tabelas,
    nivel: { nome: level.nome || "chave", denominador: level.denominador, fontes: tables.map((t) => ({ apelido: t.apelido, ...(level.fontes[t.apelido] || {}) })) },
  });
  const check = (override) => run(async () => {
    if (mode === "nivel") setPreview({ nivel: true, ...(await api.post("/api/cruzamento/nivel/previa", override || levelPayload())) });
    else setPreview(await api.post("/api/cruzamento/previa", payload()));
    setAccepted(false);
  });
  const ready = preview && !preview.sem_correspondencia && (!preview.multiplica || accepted);
  const acceptMatches = (fonte, pairs) => {
    const current = level.fontes[fonte] || {};
    const traducao = { ...current.traducao, equivalencias: { ...(current.traducao?.equivalencias || {}), ...pairs } };
    const next = { ...level, fontes: { ...level.fontes, [fonte]: { ...current, traducao } } };
    setLevel(next);
    check({ tabelas: payload().tabelas, nivel: { nome: next.nome || "chave", denominador: next.denominador, fontes: tables.map((t) => ({ apelido: t.apelido, ...(next.fontes[t.apelido] || {}) })) } });
  };
  const tableFields = ({ apelido, caminho, arquivos, padrao, linhas_ignoradas, aba }) => ({ apelido, caminho, arquivos, padrao, linhas_ignoradas, aba });
  const applyTemplate = (id) => run(async () => {
    const template = await api.get(`/api/cruzamento/modelos/${id}`);
    const loaded = [];
    const absent = [];
    for (const table of template.tabelas) {
      try {
        const info = await api.post("/api/cruzamento/colunas", { tabela: table }, true);
        loaded.push({ ...table, pasta: false, colunas: info.colunas, linhas: info.linhas });
      } catch {
        absent.push(table.apelido);
        loaded.push({ ...table, pasta: false, colunas: [], linhas: 0 });
      }
    }
    setMode(template.modo);
    setTables(loaded);
    if (template.modo === "nivel") setLevel({ ...template.nivel, fontes: Object.fromEntries(template.nivel.fontes.map(({ apelido, ...rest }) => [apelido, rest])) });
    else setLinks(Object.fromEntries(template.ligacoes.map((link) => [link.direita, link])));
    setBrowsing(false);
    setDraft(null);
    invalidate();
    const conferencia = absent.length ? { faltando: {} } : await api.post(`/api/cruzamento/modelos/${id}/conferir`, { tabelas: loaded.map(tableFields) }, true);
    setTemplateNote({ nome: template.nome, ausentes: absent, faltando: conferencia.faltando || {} });
  });
  const saveTemplate = () => run(async () => {
    const body = mode === "nivel" ? { nome: templateName, modo: "nivel", ...levelPayload() } : { nome: templateName, modo: "chave", ...payload() };
    await api.post("/api/cruzamento/modelos", body, true);
    setTemplateName("");
    setTemplateNote({ salvo: body.nome });
    loadTemplates();
  });
  const dropTemplate = (id) => run(async () => { await api.del(`/api/cruzamento/modelos/${id}`); loadTemplates(); });
  const byName = (name) => tables.find((t) => t.apelido === name);
  return (
    <div className="stack">
      {!!templates.length && (
        <fieldset className="id-group">
          <legend>Modelos de cruzamento salvos</legend>
          <ul className="template-list">
            {templates.map((t) => (
              <li key={t.id}>
                <span className="grow"><b>{t.nome}</b><small>{t.modo === "nivel" ? "Por um campo comum" : "Por chave"} · {t.fontes.join(", ")}</small></span>
                <button type="button" data-testid="modelo-usar" disabled={busy} onClick={() => applyTemplate(t.id)}>Usar</button>
                <button type="button" disabled={busy} aria-label={`Excluir modelo ${t.nome}`} onClick={() => dropTemplate(t.id)}>Excluir</button>
              </li>
            ))}
          </ul>
          <p className="muted small">O modelo traz as fontes, colunas, traduções e filtros. Use <b>Trocar arquivo</b> em cada fonte para os dados do novo período.</p>
        </fieldset>
      )}
      {templateNote?.nome && (
        <div className={`notice ${templateNote.ausentes.length || Object.keys(templateNote.faltando).length ? "warning" : "good"}`} data-testid="modelo-carregado">
          <b>Modelo "{templateNote.nome}" carregado.</b>
          {!!templateNote.ausentes.length && <> Arquivos não encontrados em: {templateNote.ausentes.join(", ")}. Use Trocar arquivo.</>}
          {Object.entries(templateNote.faltando).map(([fonte, cols]) => <div key={fonte}>{fonte}: faltam as colunas {cols.join(", ")}.</div>)}
          {!templateNote.ausentes.length && !Object.keys(templateNote.faltando).length && " Todas as colunas usadas pelo modelo existem nos arquivos."}
        </div>
      )}
      {templateNote?.salvo && <p className="notice good" data-testid="modelo-salvo"><b>✓ Modelo "{templateNote.salvo}" salvo no cofre.</b></p>}
      <fieldset className="options">
        <legend>Como cruzar</legend>
        <div className="choice">
          <button type="button" data-testid="cruzar-modo-chave" aria-pressed={mode === "chave"} onClick={() => { setMode("chave"); invalidate(); }}><b>Por chave</b><span>Uma fonte principal e as que a completam, como pedidos, itens e clientes do mesmo sistema.</span></button>
          <button type="button" data-testid="cruzar-modo-nivel" aria-pressed={mode === "nivel"} onClick={() => { setMode("nivel"); invalidate(); }}><b>Por um campo comum</b><span>Fontes de órgãos ou sistemas diferentes, ligadas por município, CNPJ ou mês. Cada fonte é somada nesse nível antes de juntar.</span></button>
        </div>
      </fieldset>
      <p className="muted">{mode === "nivel" ? "Adicione as fontes. Depois diga, em cada uma, qual coluna identifica o campo comum." : <>Adicione a <b>fonte principal</b> primeiro: cada linha dela será uma linha da análise. Depois adicione as fontes que completam essas informações.</>}</p>
      {!!tables.length && (
        <ol className="join-sources">
          {tables.map((t, index) => (
            <li key={t.apelido} data-testid={`cruzar-fonte-${t.apelido}`}>
              <span className="join-index">{index + 1}</span>
              <span className="grow"><b>{t.apelido}</b>{index === 0 && mode === "chave" && <span className="tag good">Principal</span>}<small>{fmt(t.linhas)} linhas · {t.colunas.length} colunas{t.pasta ? " · pasta" : t.arquivos?.length > 1 ? ` · ${t.arquivos.length} arquivos` : ""}</small></span>
              <button type="button" data-testid={`cruzar-trocar-${t.apelido}`} aria-label={`Trocar arquivo de ${t.apelido}`} onClick={() => { setReplacing(t.apelido); setDraft(null); setBrowsing(true); }}>Trocar arquivo</button>
              <button type="button" aria-label={`Remover ${t.apelido}`} onClick={() => remove(t.apelido)}>Remover</button>
            </li>
          ))}
        </ol>
      )}
      {browsing ? (
        <div className="stack join-add">
          {replacing && <p className="notice warning"><b>Trocando o arquivo de {replacing}.</b> O nome e a configuração da fonte continuam. <button type="button" onClick={() => { setReplacing(null); setDraft(null); setBrowsing(false); }}>Cancelar</button></p>}
          <FileBrowser selected={draft?.arquivos || []} onSelect={pickFiles} onPickFolder={pickFolder} />
          {draft && (
            <div className="stack">
              <SelectionNotice folder={draft.pasta ? draft.caminho : ""} files={draft.arquivos || []} />
              <div className="grid-form">
                <label>Nome desta fonte<input value={draft.apelido} maxLength={30} onChange={(e) => setDraft({ ...draft, apelido: e.target.value, nomeEditado: true })} /></label>
                <label>Linhas antes do cabeçalho<input type="number" min="0" max="1000" value={draft.linhas_ignoradas} onChange={(e) => setDraft({ ...draft, linhas_ignoradas: e.target.value })} /></label>
                {draft.pasta && <label>Padrão de nome (opcional)<input value={draft.padrao} placeholder="vendas_*.csv" onChange={(e) => setDraft({ ...draft, padrao: e.target.value })} /></label>}
                {/\.xls[xm]$/i.test(draft.caminho) && <label>Aba do Excel (vazio usa a primeira; * empilha todas)<input value={draft.aba} onChange={(e) => setDraft({ ...draft, aba: e.target.value })} /></label>}
              </div>
              {!tables.length && draft.arquivos?.length > 1 && <p className="muted small">Arquivos com colunas diferentes, como pedidos, itens e clientes, devem ser cruzados. Use <b>Detectar relações</b>. Partes da mesma tabela, como um arquivo por mês, podem ser adicionadas como uma fonte.</p>}
              <div className="actions start">
                {!tables.length && draft.arquivos?.length > 1 && <button type="button" className="primary" disabled={busy} onClick={detect}>{busy ? "Analisando..." : "Detectar relações"}</button>}
                <button type="button" data-testid="cruzar-confirmar-fonte" className={!tables.length && draft.arquivos?.length > 1 ? "" : "primary"} disabled={busy || !draft.apelido.trim()} onClick={add}>{busy ? "Lendo colunas..." : replacing ? `Usar este arquivo em ${replacing}` : tables.length ? "Adicionar fonte" : draft.arquivos?.length > 1 ? "Empilhar como uma fonte" : "Adicionar fonte principal"}</button>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="actions start"><button type="button" data-testid="cruzar-adicionar-fonte" disabled={tables.length >= 16} onClick={() => setBrowsing(true)}>+ Adicionar outra fonte</button></div>
      )}
      {mode === "nivel" && tables.length >= 2 && <LevelSetup tables={tables} level={level} setLevel={setLevel} invalidate={invalidate} tablePayload={() => payload().tabelas} />}
      {mode === "chave" && tables.slice(1).map((t) => {
        const link = links[t.apelido];
        const options = tables.filter((other) => other.apelido !== t.apelido && tables.indexOf(other) < tables.indexOf(t));
        return (
          <fieldset className="id-group" key={t.apelido}>
            <legend>Como ligar {t.apelido}{link.cardinalidade && <span className="tag good">{CARDINALITY[link.cardinalidade]}</span>}</legend>
            <div className="join-grid">
              <label>Ligar à fonte<select value={link.esquerda} onChange={(e) => setLink(t.apelido, { esquerda: e.target.value, coluna_esquerda: byName(e.target.value).colunas[0] })}>{options.map((o) => <option key={o.apelido}>{o.apelido}</option>)}</select></label>
              <label>Coluna em {link.esquerda}<select value={link.coluna_esquerda} onChange={(e) => setLink(t.apelido, { coluna_esquerda: e.target.value })}>{byName(link.esquerda).colunas.map((c) => <option key={c}>{c}</option>)}</select></label>
              <label>Coluna em {t.apelido}<select value={link.coluna_direita} onChange={(e) => setLink(t.apelido, { coluna_direita: e.target.value })}>{t.colunas.map((c) => <option key={c}>{c}</option>)}</select></label>
              <label>Comparar como<select value={link.normalizacao} onChange={(e) => setLink(t.apelido, { normalizacao: e.target.value })}><option value="texto">Texto (ignora maiúsculas e espaços)</option><option value="digitos">Só números (CPF, CNPJ, códigos)</option></select></label>
              <label className="join-wide">Linhas sem correspondência<select value={link.tipo} onChange={(e) => setLink(t.apelido, { tipo: e.target.value })}><option value="esquerda">Manter todas as linhas (recomendado)</option><option value="interna">Manter só as que encontraram correspondência</option></select></label>
            </div>
            {(link.colunas_extras || []).map((extra, index) => (
              <div className="join-grid" key={index}>
                <label>E também: coluna em {link.esquerda}<select value={extra.esquerda} onChange={(e) => setLink(t.apelido, { colunas_extras: link.colunas_extras.map((item, i) => (i === index ? { ...item, esquerda: e.target.value } : item)) })}>{byName(link.esquerda).colunas.map((c) => <option key={c}>{c}</option>)}</select></label>
                <label>Coluna em {t.apelido}<select value={extra.direita} onChange={(e) => setLink(t.apelido, { colunas_extras: link.colunas_extras.map((item, i) => (i === index ? { ...item, direita: e.target.value } : item)) })}>{t.colunas.map((c) => <option key={c}>{c}</option>)}</select></label>
                <button type="button" className="link" onClick={() => setLink(t.apelido, { colunas_extras: link.colunas_extras.filter((_, i) => i !== index) })}>Remover esta coluna da chave</button>
              </div>
            ))}
            {(link.colunas_extras || []).length < 3 && <button type="button" className="link" onClick={() => setLink(t.apelido, { colunas_extras: [...(link.colunas_extras || []), { esquerda: byName(link.esquerda).colunas[0], direita: t.colunas[0] }] })}>+ Chave com mais de uma coluna (ex.: loja e data)</button>}
          </fieldset>
        );
      })}
      {!!unlinked.length && <p className="notice warning"><b>● Fora do modelo:</b> {unlinked.join(", ")} não tem chave em comum com as demais fontes e não será usada.</p>}
      <Notice error={error} />
      {tables.length >= 2 && <div className="actions start"><button type="button" data-testid="cruzar-verificar" disabled={busy} onClick={() => check()}>{busy ? "Verificando..." : "Verificar cruzamento"}</button></div>}
      {preview?.nivel && (
        <section className="join-result" data-testid="cruzar-resultado">
          <h3>Resultado da verificação</h3>
          <p><b>{fmt(preview.chaves)} valores de {preview.nivel}</b> no total; {fmt(preview.chaves_em_todas)} aparecem em todas as fontes. A análise terá uma linha por valor.</p>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Fonte</th><th className="num">Linhas</th><th className="num">Com o campo comum</th><th className="num">Cobertura</th><th className="num">Valores distintos</th></tr></thead>
              <tbody>{preview.fontes.map((item) => <tr key={item.fonte} data-testid={`cruzar-linha-${item.fonte}`}><td>{item.fonte}{item.traduzida ? " (traduzida)" : ""}</td><td className="num">{fmt(item.linhas)}</td><td className="num">{fmt(item.com_chave)}</td><td className="num">{fmt(Math.round(item.taxa * 1000) / 10)}%</td><td className="num">{fmt(item.chaves)}</td></tr>)}</tbody>
            </table>
          </div>
          {preview.avisos.map((item) => <p className={`notice ${item.severidade === "critico" ? "critical" : "warning"}`} key={item.texto}><b>{item.severidade === "critico" ? "▲ Crítico:" : "● Atenção:"}</b> {item.texto}</p>)}
          {preview.fontes.filter((item) => item.sem_traducao?.chaves).map((item) => <NameMatches key={`${item.fonte}-${item.sem_traducao.chaves}`} item={item} busy={busy} onAccept={(pairs) => acceptMatches(item.fonte, pairs)} />)}
          {!preview.avisos.length && <p className="notice good"><b>✓ Todas as fontes encontraram o campo comum.</b> Cada uma será somada por {preview.nivel}, sem multiplicar linhas.</p>}
        </section>
      )}
      {preview && !preview.nivel && (
        <section className="join-result" data-testid="cruzar-resultado">
          <h3>Resultado da verificação</h3>
          <p>{fmt(preview.linhas_principal)} linhas na fonte principal → <b>{fmt(preview.linhas_resultado)} linhas</b> após o cruzamento.</p>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Ligação</th><th className="num">Encontraram</th><th className="num">Cobertura</th><th className="num">Chaves repetidas</th></tr></thead>
              <tbody>{preview.ligacoes.map((item) => <tr key={item.direita}><td>{item.esquerda} → {item.direita}</td><td className="num">{fmt(item.com_correspondencia)} de {fmt(item.linhas_esquerda)}</td><td className="num">{fmt(item.taxa * 100)}%</td><td className="num">{fmt(item.chaves_repetidas_direita)}</td></tr>)}</tbody>
            </table>
          </div>
          {preview.avisos.map((item) => <p className={`notice ${item.severidade === "critico" ? "critical" : "warning"}`} key={item.texto}><b>{item.severidade === "critico" ? "▲ Crítico:" : "● Atenção:"}</b> {item.texto}</p>)}
          {!!preview.regras?.length && <p className="muted small">Para não inflar totais: {preview.regras.map((item) => `${item.fonte} entra por ${item.regra === "soma" ? "soma" : "registro mais recente"} em cada linha de ${item.ligada_a}`).join("; ")}.</p>}
          {!preview.avisos.length && <p className="notice good"><b>✓ Ligações consistentes.</b> Nenhuma linha será multiplicada.</p>}
          {preview.multiplica && <p className="notice critical"><b>▲ O que isso significa:</b> uma linha da tabela principal vira várias. Somar valores depois deste cruzamento contaria o mesmo pedido mais de uma vez: um pedido com 2 itens e 2 pagamentos viraria 4 linhas, e o faturamento sairia 4 vezes maior.</p>}
          {preview.multiplica && <label className="check"><input type="checkbox" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />Entendo que linhas serão multiplicadas e quero continuar</label>}
        </section>
      )}
      {ready && (
        <div className="actions start template-save">
          <label>Salvar esta configuração como modelo<input data-testid="modelo-nome" value={templateName} maxLength={80} placeholder="ex.: Municípios mensal" onChange={(e) => setTemplateName(e.target.value)} /></label>
          <button type="button" data-testid="modelo-salvar" disabled={busy || !templateName.trim()} onClick={saveTemplate}>Salvar modelo</button>
        </div>
      )}
      <div className="actions"><button type="button" data-testid="cruzar-continuar" className="primary" disabled={!ready} onClick={() => onNext(mode === "nivel" ? { tipo: "cruzamento", ...levelPayload() } : { tipo: "cruzamento", ...payload(), aceitar_multiplicacao: accepted })}>Continuar</button></div>
    </div>
  );
}

function PreviewTable({ preview }) {
  if (!preview) return null;
  return (
    <div className="stack preview-box">
      <p className="muted small"><b>{fmt(preview.total)} linhas</b> e {preview.colunas.length} colunas. Primeiras {preview.linhas.length} linhas abaixo{Object.keys(preview.pessoais).length ? "; colunas com possíveis dados pessoais aparecem como •••" : ""}.</p>
      {preview.tamanho && <p className={`notice ${preview.tamanho.severidade === "critico" ? "critical" : "warning"}`}><b>{preview.tamanho.severidade === "critico" ? "▲ Base muito grande para a memória livre:" : "● Base grande:"}</b> {preview.tamanho.texto}</p>}
      {preview.avisos.map((text) => <p key={text} className="notice warning"><b>● Atenção:</b> {text}</p>)}
      <div className="table-wrap"><table>
        <thead><tr>{preview.colunas.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{preview.linhas.map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j}>{v === null || v === undefined ? <span className="muted">vazio</span> : String(v)}</td>)}</tr>)}</tbody>
      </table></div>
    </div>
  );
}

function SourceStep({ onNext }) {
  const [mode, setMode] = useState("arquivo");
  const [file, setFile] = useState("");
  const [sheet, setSheet] = useState("");
  const [isFolder, setIsFolder] = useState(false);
  const [pickedFiles, setPickedFiles] = useState([]);
  const [pattern, setPattern] = useState("");
  const [skipLines, setSkipLines] = useState(0);
  const [types, setTypes] = useState([]);
  // A postura inicial fica VAZIA e e preenchida pelo padrao que o produto publica (`canal.padrao`),
  // no efeito abaixo. Escreve-la aqui era um literal sem ligacao com a constante do produto.
  const [conn, setConn] = useState({ tipo: "postgresql", host: "localhost", porta: 5432, banco: "", usuario: "", senha: "", caminho: "", odbc: "", canal: "", ca: "" });
  const [tables, setTables] = useState(null);
  const [picked, setPicked] = useState("");
  const [sql, setSql] = useState("");
  const [preview, setPreview] = useState(null);
  const { busy, error, run } = useAction();
  useEffect(() => { api.get("/api/bancos").then(setTypes); }, []);
  // O padrao do canal vem do produto, nunca escrito na tela: assim que os tipos chegam, a postura
  // ainda nao escolhida recebe o padrao PUBLICADO para aquele tipo.
  useEffect(() => {
    const atual = types.find((item) => item.tipo === conn.tipo);
    if (!conn.canal && atual?.canal?.aplica && (atual.canal.opcoes || []).some((o) => o.codigo === atual.canal.padrao)) {
      setConn((old) => ({ ...old, canal: atual.canal.padrao }));
    }
  }, [types, conn.tipo, conn.canal]);
  useEffect(() => { setPreview(null); }, [file, skipLines, pickedFiles, picked, sql, mode]);
  const type = types.find((item) => item.tipo === conn.tipo);
  const set = (key, value) => { setConn((old) => ({ ...old, [key]: value })); setTables(null); };
  const connect = () => run(async () => setTables(await api.post("/api/tabelas", { conexao: conn })));
  const describe = () => (mode === "arquivo"
    ? { tipo: "arquivo", caminho: file, ...(isFolder ? {} : { arquivos: pickedFiles }), linhas_ignoradas: Number(skipLines) || 0, ...(sheet ? { aba: sheet } : {}), ...(isFolder && pattern ? { padrao: pattern } : {}) }
    : { tipo: "banco", conexao: conn, ...(sql.trim() ? { sql } : { tabela: tables[Number(picked)].tabela, esquema: tables[Number(picked)].esquema }) });
  const look = () => run(async () => setPreview(await api.post("/api/previa", { fonte: describe() })));
  const next = () => {
    if (mode === "arquivo") return forward({ tipo: "arquivo", caminho: file, ...(isFolder ? {} : { arquivos: pickedFiles }), linhas_ignoradas: Number(skipLines) || 0, ...(sheet ? { aba: sheet } : {}), ...(isFolder && pattern ? { padrao: pattern } : {}) });
    const base = { tipo: "banco", conexao: conn };
    if (sql.trim()) return forward({ ...base, sql });
    const table = tables[Number(picked)];
    return forward({ ...base, tabela: table.tabela, esquema: table.esquema });
  };
  const ready = mode === "arquivo" ? !!file : !!tables && (picked !== "" || !!sql.trim());
  const forward = (chosen) => onNext(chosen, preview);
  return (
    <section className="card stack">
      <h2>1. Escolha a fonte de dados</h2>
      <div className="segmented" role="tablist">
        <button role="tab" data-testid="fonte-aba-arquivo" aria-selected={mode === "arquivo"} onClick={() => setMode("arquivo")}>Arquivo</button>
        <button role="tab" data-testid="fonte-aba-cruzar" aria-selected={mode === "cruzar"} onClick={() => setMode("cruzar")}>Cruzar arquivos</button>
        <button role="tab" data-testid="fonte-aba-banco" aria-selected={mode === "banco"} onClick={() => setMode("banco")}>Banco de dados</button>
      </div>
      {mode === "cruzar" ? <JoinBuilder onNext={onNext} /> : mode === "arquivo" ? (
        <>
          <p className="muted small">Marque um ou vários arquivos, ou use a pasta inteira. Arquivos marcados precisam ter o mesmo formato e colunas parecidas.</p>
          <FileBrowser selected={pickedFiles} onSelect={(list) => { setPickedFiles(list); setFile(list[0] || ""); setIsFolder(false); }} onPickFolder={(path) => { setPickedFiles([]); setFile(path); setIsFolder(true); }} />
          <SelectionNotice folder={isFolder ? file : ""} files={pickedFiles} />
          {file && (
            <div className="grid-form">
              {isFolder && <label>Padrão de nome (opcional)<input value={pattern} placeholder="vendas_*.csv" onChange={(e) => setPattern(e.target.value)} /></label>}
              <label>Linhas antes do cabeçalho<input type="number" min="0" max="1000" value={skipLines} onChange={(e) => setSkipLines(e.target.value)} /></label>
            </div>
          )}
          {/\.xls[xm]$/i.test(file) && !(preview?.abas?.length > 1) && <label>Aba do Excel (vazio usa a primeira; * empilha todas)<input value={sheet} onChange={(e) => { setSheet(e.target.value); setPreview(null); }} /></label>}
        </>
      ) : (
        <>
          <div className="grid-form">
            <label>Banco
              {/* Trocar de banco NAO carrega a postura para um tipo que nao a cumpre: quando ela nao
                  existe no tipo novo, a escolha volta a vazio e o analista escolhe de novo. Cair
                  para a postura mais forte DISPONIVEL seria o produto escolhendo "sem verificar"
                  sozinho, que e exatamente o que esta PR proibe. */}
              <select value={conn.tipo} onChange={(e) => { const t = types.find((i) => i.tipo === e.target.value); setConn((o) => ({ ...o, tipo: t.tipo, porta: t.porta, canal: (t.canal?.opcoes || []).some((x) => x.codigo === o.canal) ? o.canal : "" })); setTables(null); }}>
                {types.map((t) => <option key={t.tipo} value={t.tipo}>{t.nome}</option>)}
              </select>
            </label>
            {type?.arquivo ? (
              <label className="wide">Arquivo do banco<input value={conn.caminho} onChange={(e) => set("caminho", e.target.value)} placeholder="Caminho completo" /></label>
            ) : conn.tipo === "odbc" ? (
              <label className="wide">Texto de conexão ODBC<input type="password" value={conn.odbc} autoComplete="off" onChange={(e) => set("odbc", e.target.value)} /></label>
            ) : (
              <>
                <label>Servidor<input value={conn.host} onChange={(e) => set("host", e.target.value)} /></label>
                <label>Porta<input type="number" value={conn.porta ?? ""} onChange={(e) => set("porta", e.target.value)} /></label>
                <label>{conn.tipo === "oracle" ? "Serviço" : "Base"}<input value={conn.banco} onChange={(e) => set("banco", e.target.value)} /></label>
                <label>Usuário<input value={conn.usuario} autoComplete="off" onChange={(e) => set("usuario", e.target.value)} /></label>
                <label>Senha<input type="password" value={conn.senha} autoComplete="off" onChange={(e) => set("senha", e.target.value)} /></label>
                {/* A postura do canal, e nao mais uma caixa de marcar. Os rotulos, os avisos e o que
                    cada postura CUMPRE vem do produto (`/api/bancos` -> `canal`), nunca escritos aqui:
                    a caixa antiga dizia "Exigir conexão criptografada (TLS)" e o produto nao conferia
                    certificado nenhum em nenhum dos dois estados dela. */}
                {type?.canal?.aplica && (
                  <label className="wide">Conexão com o servidor
                    <select data-testid="fonte-canal" value={conn.canal} onChange={(e) => set("canal", e.target.value)}>
                      <option value="">Selecione...</option>
                      {type.canal.opcoes.map((o) => <option key={o.codigo} value={o.codigo}>{o.rotulo}</option>)}
                    </select>
                  </label>
                )}
                {type?.canal?.aplica && conn.canal === type.canal.padrao && (
                  <label className="wide">Certificado da autoridade (CA), se o servidor usar um próprio
                    <input value={conn.ca} onChange={(e) => set("ca", e.target.value)} placeholder="Caminho do arquivo .pem (vazio usa os certificados do Windows)" />
                  </label>
                )}
              </>
            )}
          </div>
          {type?.canal?.aplica && (type.canal.opcoes.find((o) => o.codigo === conn.canal)?.aviso
            ? <p className="notice warning"><b>Atenção:</b> {type.canal.opcoes.find((o) => o.codigo === conn.canal).aviso}</p>
            : null)}
          {type?.canal?.aplica && type.canal.indisponivel.map((item) => (
            <p key={item.codigo} className="notice small">Neste banco não é possível {item.rotulo.toLowerCase()}: {item.porque}</p>
          ))}
          {type && !type.canal?.aplica && conn.tipo !== "sqlite" && conn.tipo !== "duckdb" && <p className="notice small">{type.canal?.porque}</p>}
          {type && !type.leitura_no_banco && <p className="notice warning"><b>Atenção:</b> neste banco, a proteção de somente leitura é feita pelo programa. Use um usuário com permissão apenas de leitura.</p>}
          <div><button onClick={connect} disabled={busy || (type?.canal?.aplica && !conn.canal)}>{busy ? "Conectando..." : "Conectar e listar tabelas"}</button></div>
          {tables && (
            <div className="grid-form">
              <label className="wide">Tabela ({tables.length})
                <select value={picked} onChange={(e) => setPicked(e.target.value)}>
                  <option value="">Selecione...</option>
                  {tables.map((t, i) => <option key={`${t.esquema}.${t.tabela}`} value={i}>{t.esquema ? `${t.esquema}.` : ""}{t.tabela}</option>)}
                </select>
              </label>
              <label className="wide">Ou uma consulta SELECT
                <textarea rows={4} spellCheck={false} value={sql} onChange={(e) => setSql(e.target.value)} />
              </label>
            </div>
          )}
        </>
      )}
      {mode !== "cruzar" && <Notice error={error} />}
      {mode !== "cruzar" && preview?.abas?.length > 1 && <label>Aba do Excel<select value={sheet || preview.abas[0]} onChange={(e) => { const chosen = e.target.value; setSheet(chosen); run(async () => setPreview(await api.post("/api/previa", { fonte: { ...describe(), aba: chosen } }))); }}>{preview.abas.map((name) => <option key={name} value={name}>{name}</option>)}<option value="*">Todas as abas (empilhar)</option></select><small className="muted">Escolha Todas as abas quando cada aba for um período ou uma parte da mesma tabela. As abas precisam ter as mesmas colunas.</small></label>}
      {mode !== "cruzar" && <PreviewTable preview={preview} />}
      {mode !== "cruzar" && (
        <div className="actions">
          <button type="button" data-testid="fonte-previa" disabled={!ready || busy} onClick={look}>{busy ? "Lendo..." : preview ? "Atualizar prévia" : "Ver prévia dos dados"}</button>
          <button className="primary" data-testid="fonte-continuar" disabled={!ready} onClick={next}>Continuar</button>
        </div>
      )}
    </section>
  );
}

function PrivacyStep({ source, initial, onBack, onNext }) {
  const [columns, setColumns] = useState(null);
  const [choice, setChoice] = useState(null);
  const [decisions, setDecisions] = useState({});
  const [aware, setAware] = useState(false);
  useEffect(() => {
    // Com modelo, as decisoes anteriores valem para as colunas de mesmo nome.
    if (!columns || !initial || choice) return;
    setChoice("proteger");
    setDecisions(Object.fromEntries(columns.map((c) => [c.coluna, initial[c.coluna] || (c.categoria ? c.sugestao : "manter")])));
  }, [columns, initial, choice]);
  const { busy, error, run } = useAction();
  useEffect(() => { run(async () => setColumns(await api.post("/api/privacidade", { fonte: source }))); }, [source, run]);
  const flagged = useMemo(() => (columns || []).filter((c) => c.categoria), [columns]);
  const decide = (mode) => {
    setChoice(mode);
    const next = {};
    (columns || []).forEach((c) => { next[c.coluna] = mode === "proteger" && c.categoria ? c.sugestao : "manter"; });
    setDecisions(next);
  };
  return (
    <section className="card stack">
      <h2>2. Proteção de dados pessoais</h2>
      <Notice error={error} />
      {busy && <p className="muted">Verificando as colunas neste computador...</p>}
      {columns && (
        <>
          <p>{flagged.length ? <><b>{flagged.length} de {columns.length} colunas</b> parecem conter dados pessoais.</> : "Nenhuma coluna com dado pessoal evidente foi encontrada. Revise se a base tiver campos específicos."} Deseja aplicar máscara nesta análise?</p>
          <div className="choice">
            <button data-testid="privacidade-proteger" aria-pressed={choice === "proteger"} onClick={() => decide("proteger")}><b>Sim, proteger</b><span>Aplica a sugestão por coluna. Você pode ajustar abaixo.</span></button>
            <button data-testid="privacidade-sem" aria-pressed={choice === "sem"} onClick={() => decide("sem")}><b>Não, manter originais</b><span>Resultados e relatórios podem exibir os dados reais.</span></button>
          </div>
          {choice && !flagged.length && (
            <p className="notice">Como nenhuma coluna foi reconhecida como dado pessoal, as duas opções deixam todas as colunas como estão. Se alguma coluna identificar pessoas, como um código de cliente, escolha a ação dela na tabela abaixo.</p>
          )}
          {choice && (
            <div className="table-wrap tall">
              <table>
                <thead><tr><th>Coluna</th><th>Tipo</th><th>Detectado</th><th>Ação</th></tr></thead>
                <tbody>
                  {columns.map((c) => (
                    <tr key={c.coluna}>
                      <td>{c.coluna}</td>
                      <td className="muted">{c.tipo}</td>
                      <td>{c.categoria ? <span className="tag warning">{c.categoria}</span> : <span className="muted">–</span>}</td>
                      <td><select aria-label={`Ação para ${c.coluna}`} value={decisions[c.coluna]} onChange={(e) => setDecisions((d) => ({ ...d, [c.coluna]: e.target.value }))}>{ACTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
      {choice === "sem" && flagged.length > 0 && (
        <div className="notice critical stack">
          <p><b>▲ Dados pessoais sem proteção.</b> {flagged.length} colunas parecem identificar pessoas. Pela LGPD, use só o necessário para a finalidade da análise. Gráficos, relatórios e a base exportada poderão mostrar esses dados.</p>
          <label className="check"><input type="checkbox" checked={aware} onChange={(e) => setAware(e.target.checked)} />Tenho base legal e autorização para usar esses dados sem máscara</label>
        </div>
      )}
      <div className="actions"><button onClick={onBack}>Voltar</button><button className="primary" data-testid="privacidade-continuar" disabled={!choice || (choice === "sem" && flagged.length > 0 && !aware)} onClick={() => onNext(decisions)}>Continuar</button></div>
    </section>
  );
}

// O NOME DE CADA IDIOMA NA TELA, em portugues: a INTERFACE e portuguesa, e so o CONTEUDO da analise
// muda de idioma. Codigo sem nome aqui aparece como o proprio codigo, em vez de sumir da lista -- a
// lista de idiomas vem da API, e uma tela que escondesse o que nao conhece esconderia o idioma novo.
const IDIOMA_NA_TELA = { "pt-BR": "Português (Brasil)", "en-US": "Inglês (Estados Unidos)" };

const CLEANING = [
  ["padronizar_nomes", "Padronizar nomes de colunas", true, "Data de Venda vira data_de_venda. Facilita as consultas e não muda os valores."],
  ["aparar_espacos", "Remover espaços sobrando", true, "\" SP\" e \"SP\" passam a ser o mesmo valor nos agrupamentos. Inclui espaços invisíveis e espaços repetidos no meio do texto."],
  ["vazios_para_nulo", "Tratar textos vazios como nulos", true, "Células vazias deixam de contar como uma categoria própria."],
  ["placeholders_para_nulo", "Tratar N/A, null, #N/D e similares como nulos", true, "Evita que \"N/A\" ou erros do Excel (#VALOR!, #DIV/0!) apareçam como um valor real nos gráficos."],
  ["corrigir_acentos", "Corrigir acentos quebrados", true, "\"SÃ£o Paulo\" volta a ser \"São Paulo\". Acontece quando o arquivo foi salvo numa codificação e lido em outra."],
  ["converter_tipos", "Converter números e datas gravados como texto", true, "Sem isso, \"1.234,50\" não soma e datas não ordenam. Aceita R$, % e negativos entre parênteses. Só converte quando os valores convertem sem perda."],
  ["tolerar_valores_invalidos", "Aceitar poucos valores inválidos na conversão", true, "Até 0,5% de valores sem número (como \"erro\") ou datas que não existem (31/02) viram vazios e são contados, em vez de a coluna inteira ficar como texto."],
  ["datas_sentinela_para_nulo", "Tratar 01/01/1900 e 31/12/9999 como datas ausentes", true, "Sistemas gravam essas datas no lugar de \"sem data\". Sem isso, períodos e prazos ficam distorcidos."],
  ["unificar_grafias", "Unificar grafias da mesma categoria", true, "\"SAO PAULO\", \"Sao Paulo\" e \"São Paulo\" viram a grafia mais comum, para não dividir o mesmo grupo em três."],
  ["remover_linhas_vazias", "Remover linhas totalmente vazias", true, "Comuns no fim de planilhas. Não têm nenhum valor e só aumentam a contagem de registros."],
  ["remover_cabecalhos_repetidos", "Remover cabeçalhos repetidos no meio dos dados", true, "Acontece quando vários arquivos exportados foram colados um depois do outro."],
  ["remover_duplicatas", "Remover linhas totalmente duplicadas", false, "Ligue quando a mesma linha foi exportada duas vezes por engano. Desligue se repetições são legítimas, como duas compras iguais no mesmo dia."],
  ["remover_colunas_vazias", "Remover colunas totalmente vazias", false, "Deixa a base mais limpa. Não afeta nenhum cálculo."],
  ["calcular_valor_total", "Calcular o valor da linha (preço × quantidade)", true, "Quando a base tem preço unitário e quantidade, cria a coluna valor_total_calculado. Sem ela, o faturamento somaria só os preços e ficaria subestimado."],
];

function NewAnalysis({ onCreated, onCancel, modelId = "" }) {
  const [step, setStep] = useState(1);
  const [source, setSource] = useState(null);
  const [preview, setPreview] = useState(null);
  const [decisions, setDecisions] = useState({});
  const [name, setName] = useState("");
  const [goal, setGoal] = useState("");
  const [models, setModels] = useState([]);
  const [model, setModel] = useState(null);
  const [cleaning, setCleaning] = useState(() => Object.fromEntries(CLEANING.map(([key, , value]) => [key, value])));
  // O IDIOMA DO CONTEUDO DA ANALISE. A lista vem de `GET /api/idiomas`, que a deriva dos catalogos em
  // disco -- a tela nao conhece idioma nenhum por conta propria, e nao ha lista escrita aqui.
  const [languages, setLanguages] = useState({ idiomas: [], padrao: "" });
  const [language, setLanguage] = useState("");
  const { busy, error, run } = useAction();
  useEffect(() => { api.get("/api/analises").then(setModels).catch(() => {}); }, []);
  useEffect(() => {
    api.get("/api/idiomas").then((got) => {
      setLanguages(got);
      // O PADRAO VEM DA API, e nao de um literal: quem decide qual e o padrao e o produto.
      setLanguage((old) => old || got.padrao || "");
    }).catch(() => {});
  }, []);
  const pickModel = (id) => run(async () => {
    if (!id) { setModel(null); return; }
    const loaded = await api.get(`/api/analises/${id}`);
    setModel(loaded);
    if (loaded.higienizacao) setCleaning((old) => ({ ...old, ...loaded.higienizacao }));
    if (loaded.objetivo) setGoal(loaded.objetivo);
    setName(`${loaded.nome} (nova fonte)`);
  });
  useEffect(() => { if (modelId) pickModel(modelId); }, [modelId]); // eslint-disable-line react-hooks/exhaustive-deps
  const create = () => run(async () => {
    const doc = await api.post("/api/analises", { nome: name, fonte: source, decisoes: decisions, higienizacao: cleaning, objetivo: goal || null, modelo: model?.id || null, idioma: language || null });
    onCreated(doc.id);
  });
  return (
    <div className="page narrow">
      <header className="page-head"><h1>Nova análise</h1><button onClick={onCancel}>Cancelar</button></header>
      {step === 1 && models.length > 0 && (
        <section className="card stack">
          <label>Partir de uma análise anterior (opcional)
            <select value={model?.id || ""} onChange={(e) => pickModel(e.target.value)}>
              <option value="">Não, começar do zero</option>
              {models.map((item) => <option key={item.id} value={item.id}>{item.nome}</option>)}
            </select>
          </label>
          {model && <p className="muted small">Serão reaproveitados: significado das colunas, proteção, limpeza, temas, metas, moeda, nomes de colunas e cruzamentos próprios de <b>{model.nome}</b>. Colunas que não existirem na nova fonte são ignoradas.</p>}
        </section>
      )}
      {step === 1 && <SourceStep onNext={(s, seen) => { setSource(s); setPreview(seen || null); setStep(2); }} />}
      {step === 2 && <PrivacyStep source={source} initial={model?.decisoes} onBack={() => setStep(1)} onNext={(d) => { setDecisions(d); setStep(3); }} />}
      {step === 3 && (
        <section className="card stack">
          <h2>3. Objetivo, higienização e execução</h2>
          <label>Nome da análise<input data-testid="analise-nome" value={name} autoFocus maxLength={120} onChange={(e) => setName(e.target.value)} /></label>
          {languages.idiomas.length > 1 && (
            <label>Idioma do relatório
              <select data-testid="idioma" value={language} onChange={(e) => setLanguage(e.target.value)}>
                {languages.idiomas.map((code) => <option key={code} value={code}>{IDIOMA_NA_TELA[code] || code}</option>)}
              </select>
            </label>
          )}
          {languages.idiomas.length > 1 && (
            <p className="muted small">Vale para o resumo executivo entregue ao gestor. O relatório completo e o dossiê de auditoria continuam em português. O <b>nome da análise</b> acima sai como você escrever, em qualquer idioma: ele é seu, não é texto do programa.</p>
          )}
          <label>O que você precisa responder? <span className="muted small">(recomendado)</span>
            <textarea rows={2} maxLength={500} value={goal} placeholder="Ex.: por que a nota dos clientes caiu em 2018 e onde agir primeiro?" onChange={(e) => setGoal(e.target.value)} />
          </label>
          <p className="muted small">A pergunta abre o relatório e destaca os pontos de foco ligados a ela.</p>
          <fieldset className="options">
            <legend>Regras aplicadas à base da análise <Help term="higienização" /></legend>
            {CLEANING.map(([key, label, , hint]) => (
              <div key={key} className="option-line">
                <label className="check"><input type="checkbox" checked={cleaning[key]} onChange={(e) => setCleaning((old) => ({ ...old, [key]: e.target.checked }))} />{label}</label>
                <span className="muted small">{hint}{key === "remover_duplicatas" && preview?.duplicadas != null ? ` Nesta fonte: ${fmt(preview.duplicadas)} linhas repetidas.` : ""}</span>
              </div>
            ))}
          </fieldset>
          {preview?.duplicadas > 0 && !cleaning.remover_duplicatas && <p className="notice warning"><b>● Atenção:</b> a fonte tem {fmt(preview.duplicadas)} linhas totalmente repetidas e elas serão mantidas. Se forem exportação em dobro, ligue Remover linhas totalmente duplicadas.</p>}
          <p className="muted">O arquivo original nunca é alterado. Uma coluna só muda de tipo quando todos os valores convertem sem perda.</p>
          <p className="muted">O painel será atualizado automaticamente a cada 15 minutos enquanto o programa estiver aberto.</p>
          <Notice error={error} />
          <div className="actions"><button disabled={busy} onClick={() => setStep(2)}>Voltar</button><button className="primary" data-testid="analise-executar" disabled={busy || !name.trim()} onClick={create}>{busy ? "Analisando..." : "Executar análise"}</button></div>
        </section>
      )}
    </div>
  );
}

function ResultTable({ result }) {
  return (
    <div className="table-wrap">
      <table>
        <thead><tr>{result.colunas.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{result.linhas.slice(0, 200).map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j} className={typeof v === "number" ? "num" : ""}>{fmt(v)}</td>)}</tr>)}</tbody>
      </table>
      {result.linhas.length > 200 && <p className="muted pad">Mostrando 200 de {fmt(result.linhas.length)} linhas.</p>}
    </div>
  );
}

const AUTOMATIC = /^(n_|f_|p_(total|soma|tempo|dim|hist|correlacao))/;

function PanelEditor({ panel, onSave, onDelete, onClose, busy }) {
  const [draft, setDraft] = useState(panel);
  const [reason, setReason] = useState("");
  const automatic = AUTOMATIC.test(panel.id);
  const sqlChanged = draft.sql.trim() !== panel.sql.trim();
  return (
    <div className="editor stack">
      {automatic && sqlChanged && <p className="notice warning"><b>● Atenção:</b> este painel vem das regras automáticas. Ao mudar a consulta, ele passa a constar como alteração manual no dossiê de auditoria.</p>}
      <div className="grid-form">
        <label>Título<input value={draft.titulo} onChange={(e) => setDraft({ ...draft, titulo: e.target.value })} /></label>
        <label>Visual<select value={draft.tipo} onChange={(e) => setDraft({ ...draft, tipo: e.target.value })}>{PANEL_TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
      </div>
      <label>Consulta SQL (somente leitura, tabela <code>dados</code>)
        <textarea rows={6} spellCheck={false} value={draft.sql} onChange={(e) => setDraft({ ...draft, sql: e.target.value })} />
      </label>
      {(onDelete || (automatic && sqlChanged)) && <label>Por que alterar ou excluir? <span className="muted small">(vai para o relatório e para a auditoria)</span><input value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} /></label>}
      <div className="actions">
        {onDelete && <button className="danger" disabled={busy} onClick={() => onDelete(reason)}>Excluir</button>}
        <span className="grow" />
        <button onClick={onClose}>Cancelar</button>
        <button className="primary" disabled={busy || !draft.sql.trim()} onClick={() => onSave(draft, reason)}>Salvar e executar</button>
      </div>
    </div>
  );
}

function UnitValue({ value, visual = {} }) {
  if (value === null || value === undefined) return "–";
  const suffix = visual.sufixo || "";
  return (
    <>
      {visual.prefixo && <span className="unit">{visual.prefixo} </span>}
      {fmt(value)}
      {suffix && <span className="unit">{suffix === "%" ? "%" : ` ${suffix}`}</span>}
    </>
  );
}

const signed = (value) => `${value > 0 ? "+" : ""}${numero(value, 1)}`;
// Aceita 1.234,5, 14.000.000 e 1234.5: com virgula ou em grupos de 3, o ponto e separador de milhar.
const parseNumber = (value) => {
  const text = String(value).trim().replace(/\s/g, "");
  if (text.includes(",")) return Number(text.replace(/\./g, "").replace(",", "."));
  return Number(/^-?\d{1,3}(\.\d{3})+$/.test(text) ? text.replace(/\./g, "") : text);
};

function TargetEditor({ target, better, current, busy, onSave, onClose }) {
  const [valor, setValor] = useState(target ? String(target.valor).replace(".", ",") : "");
  const [sentido, setSentido] = useState(target?.sentido || better || "maior");
  const [tolerancia, setTolerancia] = useState(String(target?.tolerancia ?? 5).replace(".", ","));
  const ready = valor.trim() && Number.isFinite(parseNumber(valor)) && Number.isFinite(parseNumber(tolerancia));
  return (
    <div className="target-form no-present">
      <label>Meta<input inputMode="decimal" value={valor} onChange={(e) => setValor(e.target.value)} /></label>
      <label>Melhor quando<select value={sentido} onChange={(e) => setSentido(e.target.value)}><option value="maior">Maior</option><option value="menor">Menor</option></select></label>
      <label>Tolerância (%)<input inputMode="decimal" value={tolerancia} onChange={(e) => setTolerancia(e.target.value)} /></label>
      <p className="muted small">Verde quando cumpre a meta, amarelo até {tolerancia || 0}% longe dela e vermelho além disso.</p>
      {ready && typeof current === "number" && current > 0 && (parseNumber(valor) > current * 3 || parseNumber(valor) < current / 3) && <p className="notice warning"><b>● Confira:</b> a meta está muito distante do valor atual ({fmt(current)}). Veja se não sobrou ou faltou um zero.</p>}
      <div className="actions">
        {target && <button type="button" disabled={busy} onClick={() => onSave(null)}>Remover meta</button>}
        <button type="button" onClick={onClose}>Cancelar</button>
        <button type="button" className="primary" disabled={busy || !ready} onClick={() => onSave({ valor: parseNumber(valor), sentido, tolerancia: parseNumber(tolerancia) })}>Salvar meta</button>
      </div>
    </div>
  );
}

// Textos que o analista pode reescrever. Vale no painel, nos relatorios e no painel exportado.
const TEXT_FORMS = {
  painel: [["titulo", "Título", 120, false], ["legenda", "Explicação abaixo do título", 600, true], ["comentario", "Comentário do analista (aparece abaixo do gráfico)", 1000, true], ["secao", "Seção (agrupa painéis, como Vendas, Entrega ou Clientes)", 60, false]],
  indicador: [["titulo", "Título", 120, false], ["legenda", "Explicação abaixo do valor", 600, true]],
  conclusao: [["titulo", "Título", 160, false], ["o_que", "O que os dados mostram", 1200, true], ["por_que", "Por que importa", 1200, true], ["acao", "Próximo passo sugerido", 800, true], ["limite", "Cuidado", 600, true]],
};

function TextEditor({ kind, item, busy, onSave, onClose }) {
  const fields = TEXT_FORMS[kind];
  const initial = Object.fromEntries(fields.map(([key]) => [key, key === "legenda" ? item.visual?.legenda || "" : item[key] || ""]));
  const sections = [...new Set((window.__secoes || []).filter(Boolean))];
  const [draft, setDraft] = useState(initial);
  const changed = fields.some(([key]) => draft[key] !== initial[key]);
  return (
    <div className="text-editor no-present stack">
      {fields.map(([key, label, max, long]) => (
        <label key={key}>{label}
          {long ? <textarea rows={key === "legenda" ? 2 : 3} maxLength={max} value={draft[key]} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
            : <input maxLength={max} value={draft[key]} list={key === "secao" ? "secoes-usadas" : undefined} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />}
        </label>
      ))}
      {kind === "painel" && <datalist id="secoes-usadas">{sections.map((name) => <option key={name} value={name} />)}</datalist>}
      <p className="muted small">O texto vale no painel, no PDF, no Word e no painel exportado. Os números do gráfico não mudam. Se os dados forem atualizados, o programa avisa para você conferir o texto.</p>
      <div className="actions">
        {item.texto_editado && <button type="button" disabled={busy} onClick={() => onSave(null)}>Voltar ao texto automático</button>}
        <span className="grow" />
        <button type="button" onClick={onClose}>Cancelar</button>
        <button type="button" className="primary" disabled={busy || !changed} onClick={() => onSave(draft)}>Salvar texto</button>
      </div>
    </div>
  );
}

const EditedMark = ({ item }) => (item.texto_editado ? <span className={`edited-mark no-present ${item.texto_desatualizado ? "stale" : ""}`} title={item.texto_desatualizado ? "Os dados mudaram depois desta edição. Confira os números do texto." : "Texto escrito pelo analista"}>{item.texto_desatualizado ? "● texto editado: confira os números" : "texto editado"}</span> : null);

// Confirma a remocao. O motivo e opcional e vai para o relatorio e para a auditoria.
function RemoveConfirm({ title, busy, onConfirm, onClose, linked = [], initialReason = "" }) {
  const [reason, setReason] = useState(initialReason);
  // Conclusao do resumo apoiada neste painel: sem ele, ela ficaria sem o grafico de apoio.
  const [alsoHide, setAlsoHide] = useState(true);
  return (
    <div className="remove-confirm no-present" data-testid="remover-confirmacao" role="group" aria-label={`Remover ${title}`}>
      <p><b>Remover “{title}” do painel?</b> Ele sai também do PDF, do Word e do painel exportado. Dá para restaurar depois em Painéis removidos.</p>
      <label>Motivo (opcional)<input value={reason} maxLength={500} placeholder="Ex.: repete o gráfico de vendas por mês" onChange={(e) => setReason(e.target.value)} /></label>
      {!!linked.length && <label className="check"><input type="checkbox" checked={alsoHide} onChange={(e) => setAlsoHide(e.target.checked)} />Retirar também do resumo executivo a conclusão que usa este painel: {linked.map((item) => `“${item.titulo}”`).join(", ")}</label>}
      <div className="actions">
        <button type="button" onClick={onClose}>Cancelar</button>
        <button type="button" className="danger" data-testid="remover-confirmar" disabled={busy} onClick={() => onConfirm(reason, alsoHide ? linked.map((item) => item.id) : [])}>Remover</button>
      </div>
    </div>
  );
}

function KpiCard({ panel, result, target, busy, onTarget, onRemove, linked, onText }) {
  const [editing, setEditing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [writing, setWriting] = useState(false);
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
      <span>{panel.titulo} <HelpFor text={`${panel.titulo} ${margin !== null ? "margem de erro" : ""}`} /></span>
      <strong>
        {result?.erro ? "Erro" : <UnitValue value={value} visual={visual} />}
        {margin !== null && <span className="margin" title="Margem de erro de 95%"> ± {fmt(margin)}{percent ? "%" : ""}</span>}
      </strong>
      {moved !== null && visual.comparacao && (
        <span className={`delta ${tone}`}>
          <b>{tone === "flat" ? "= estável" : `${moved > 0 ? "▲" : "▼"} ${signed(moved)}${percent ? " p.p." : "%"}`}</b> {visual.comparacao}
        </span>
      )}
      {status && <span className={`light ${status.situacao}`}><i aria-hidden="true" />{status.texto} · meta {target.sentido === "menor" ? "≤" : "≥"} <UnitValue value={target.valor} visual={visual} /></span>}
      {visual.legenda && <small>{visual.legenda}</small>}
      {(onTarget || onRemove || onText) && (
        <span className="kpi-actions no-present">
          {onTarget && <button type="button" className="link small" onClick={() => setEditing(!editing)}>{target ? "Alterar meta" : "Definir meta"}</button>}
          {onText && <button type="button" className="link small" onClick={() => setWriting(!writing)}>Editar texto</button>}
          {onRemove && <button type="button" className="link small" onClick={() => setRemoving(!removing)}>Remover</button>}
        </span>
      )}
      <EditedMark item={panel} />
      {writing && <TextEditor kind="indicador" item={panel} busy={busy} onClose={() => setWriting(false)} onSave={async (campos) => { if (await onText("painel", panel.id, campos)) setWriting(false); }} />}
      {removing && <RemoveConfirm title={panel.titulo} linked={linked} busy={busy} onClose={() => setRemoving(false)} onConfirm={(reason, hide) => onRemove(panel.id, reason, hide)} />}
      {editing && <TargetEditor target={target} better={visual.melhor} current={value} busy={busy} onClose={() => setEditing(false)} onSave={async (next) => { if (await onTarget(panel.id, next)) setEditing(false); }} />}
    </article>
  );
}

function Alerts({ items, busy, onRead }) {
  const unread = (items || []).filter((item) => !item.lido);
  if (!unread.length) return null;
  const mark = { critico: "▲", atencao: "●", bom: "✓" };
  return (
    <section className="card alerts no-present" aria-live="polite">
      <div className="executive-head">
        <div><h2>Alertas da atualização</h2><p className="muted small">{unread.length} {unread.length === 1 ? "novidade" : "novidades"} desde a última leitura: variações de 10% ou mais (2 p.p. nos percentuais) e mudanças de meta.</p></div>
        <button type="button" disabled={busy} onClick={onRead}>Marcar como lidos</button>
      </div>
      <ul>{unread.slice(0, 10).map((item) => <li key={item.id} className={`alert ${item.severidade}`}><b aria-hidden="true">{mark[item.severidade] || "●"}</b> {item.texto} <span className="muted small">{fmtDate(item.criado_em)}</span></li>)}</ul>
    </section>
  );
}

const themesToText = (items) => (items || []).map((item) => `${item.tema}: ${item.palavras.join(", ")}`).join("\n");
const textToThemes = (text) => text.split("\n").map((line) => line.trim()).filter(Boolean).map((line) => {
  const [name, ...rest] = line.split(":");
  const words = rest.length ? rest.join(":") : name;
  return { tema: name.trim(), palavras: words.split(/[,;]/).map((word) => word.trim()).filter(Boolean) };
});

const THEME_TEMPLATES = {
  "E-commerce": "Atraso: atras*, demor*\nNão recebeu: nao recebi, nao chegou, nao entregue\nDefeito ou avaria: defeito, quebrado, danificado, avariado\nProduto errado: errado, diferente\nAtendimento: atendimento, resposta, contato\nElogio: otimo, excelente, recomendo, perfeito",
  "Atendimento ao cliente": "Demora: demor*, espera, aguardando\nSem solução: nao resolv*, sem solucao, continua\nAtendente: atendente, educad*, grosseir*\nCobrança: cobranc*, fatura, boleto\nElogio: otimo, excelente, resolveu, agradeco",
  "Serviços": "Prazo: prazo, atras*, demor*\nQualidade: qualidade, mal feito, refazer\nPreço: caro, preco, valor\nComunicação: retorno, contato, resposta\nElogio: otimo, excelente, recomendo",
};

function Themes({ doc, busy, onSave }) {
  const [text, setText] = useState(themesToText(doc.termos));
  const [open, setOpen] = useState(!doc.termos?.length);
  const column = doc.negocio?.papeis?.comentario;
  useEffect(() => { setText(themesToText(doc.termos)); }, [doc.termos]);
  if (!column) return null;
  return (
    <section className="card stack no-present">
      <div className="executive-head">
        <div>
          <h2>Temas nos comentários</h2>
          <p className="muted small">Coluna analisada: {doc.rotulos?.[column] || column}. {doc.termos?.length ? `${doc.termos.length} ${doc.termos.length === 1 ? "tema definido" : "temas definidos"}.` : "Nenhum tema definido ainda."}</p>
        </div>
        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Recolher" : "Editar temas"}</button>
      </div>
      {open && (
        <>
          <p className="muted small">Escreva um tema por linha, no formato <b>Tema: palavra, palavra</b>. A busca ignora acentos e maiúsculas e aceita pequenos erros de digitação: atraso também encontra atrazo e atrasso. Use * no fim para pegar variações (atras* encontra atraso, atrasou e atrasado). Palavras juntas formam uma expressão: nao chegou exige as duas palavras juntas e nessa ordem. A primeira letra precisa estar certa. Confira o painel de palavras encontradas: uma palavra como prazo também aparece em elogios (chegou antes do prazo).</p>
          <label className="inline-select">Começar de um modelo (editável)
            <select value="" onChange={(e) => { if (e.target.value) setText(THEME_TEMPLATES[e.target.value]); }}>
              <option value="">Escolha...</option>
              {Object.keys(THEME_TEMPLATES).map((key) => <option key={key}>{key}</option>)}
            </select>
          </label>
          <textarea rows={6} aria-label="Temas e palavras" value={text} placeholder={"Atraso: atras*, demora, demorou\nProduto com defeito: quebrado, defeito, danificado\nNão recebeu: nao chegou, nao recebi"} onChange={(e) => setText(e.target.value)} />
          <div className="actions start"><button type="button" className="primary" disabled={busy} onClick={async () => { if (await onSave(textToThemes(text))) setOpen(false); }}>{busy ? "Buscando..." : "Salvar e buscar"}</button></div>
        </>
      )}
    </section>
  );
}

function PanelCard({ panel, result, onSave, onDelete, onVisual, busy, theme, onDeepen, presenting, linked, onText, repeat, onMove }) {
  const level = useLevel();
  const [editing, setEditing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [writing, setWriting] = useState(false);
  const [tuning, setTuning] = useState(false);
  const series = result && !result.erro ? chartSeries(panel, result) : null;
  const shown = result && !result.erro ? resolveChart(panel, result) : panel.tipo;
  const isChart = !!series && shown !== "tabela";
  // Graficos especiais desenham o resultado inteiro: ordem, limite e eixos nao se aplicam.
  const fixedShape = !!SHAPES[shown] || shown === "mosaico" || shown === "mapa";
  const visual = panel.visual || {};
  const choices = result && !result.erro ? chartChoices(panel, result) : [];
  const change = (patch) => {
    const next = { ...visual, ...patch };
    onVisual(panel.id, resolveChart({ ...panel, tipo: shown, visual: next }, result), next);
  };
  return (
    <article className={`card panel ${shown === "tabela" ? "span-2" : ""}`} data-testid="painel">
      <header>
        <h3>{panel.titulo} <HelpFor text={panel.titulo} /></h3>
        <div className="mini no-present">
          {choices.length > 1 && (
            <select data-testid="painel-tipo-grafico" aria-label={`Tipo de gráfico: ${panel.titulo}`} value={shown} onChange={(e) => onVisual(panel.id, e.target.value, visual)}>
              {choices.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
            </select>
          )}
          {isChart && !fixedShape && <button aria-expanded={tuning} onClick={() => setTuning(!tuning)}>Ajustar</button>}
          {onDeepen && <button onClick={onDeepen} title="Abrir em Perguntar aos dados">Aprofundar</button>}
          {atLeast(level, "analista") && <button onClick={() => setEditing(!editing)}>SQL</button>}
          {onText && <button onClick={() => setWriting(!writing)}>Editar texto</button>}
          {onMove && <button aria-label={`Mover ${panel.titulo} para cima`} title="Mover para cima" disabled={busy || !onMove.up} onClick={() => onMove.up()}>↑</button>}
          {onMove && <button aria-label={`Mover ${panel.titulo} para baixo`} title="Mover para baixo" disabled={busy || !onMove.down} onClick={() => onMove.down()}>↓</button>}
          {!presenting && <button className="remove" data-testid="painel-remover" aria-label={`Remover ${panel.titulo}`} title="Remover este painel" onClick={() => setRemoving(!removing)}>Remover</button>}
        </div>
      </header>
      {repeat && !presenting && <p className="notice warning repeat no-present"><b>● Parece repetir “{repeat.titulo}”:</b> {repeat.motivo}. Se não acrescenta nada, remova um dos dois antes de apresentar. <button type="button" className="link" onClick={() => setRemoving(true)}>Remover este painel</button></p>}
      {removing && <RemoveConfirm title={panel.titulo} linked={linked} busy={busy} initialReason={repeat ? `Repete “${repeat.titulo}”.` : ""} onClose={() => setRemoving(false)} onConfirm={(reason, hide) => onDelete(panel.id, reason, hide)} />}
      <EditedMark item={panel} />
      {writing && <TextEditor kind="painel" item={panel} busy={busy} onClose={() => setWriting(false)} onSave={async (campos) => { if (await onText("painel", panel.id, campos)) setWriting(false); }} />}
      {tuning && isChart && !fixedShape && (
        <div className="tune no-present">
          <label>Ordenar
            <select value={visual.ordem || "original"} onChange={(e) => change({ ordem: e.target.value })}>
              <option value="original">Original</option><option value="maior">Maior para menor</option><option value="menor">Menor para maior</option><option value="rotulo">Por nome ou período</option>
            </select>
          </label>
          {shown !== "rosca" && (
            <label>Mostrar
              <select value={visual.limite || 0} onChange={(e) => change({ limite: Number(e.target.value) })}>
                <option value={0}>Todos</option><option value={5}>Primeiros 5</option><option value={10}>Primeiros 10</option><option value={15}>Primeiros 15</option><option value={20}>Primeiros 20</option>
              </select>
            </label>
          )}
          {result.colunas.length > 2 && (
            <>
              <label>Categoria<select value={series.x} onChange={(e) => change({ x: e.target.value })}>{result.colunas.map((c) => <option key={c}>{c}</option>)}</select></label>
              <label>Valor<select value={series.y} onChange={(e) => change({ y: e.target.value })}>{series.numericas.map((c) => <option key={c}>{c}</option>)}</select></label>
            </>
          )}
          {shown !== "rosca" && <label className="check"><input type="checkbox" checked={!!visual.rotulos} onChange={(e) => change({ rotulos: e.target.checked })} />Mostrar valores</label>}
          {result.colunas.includes("percentual") && (
            <label className="check"><input type="checkbox" checked={series.y === "percentual"} onChange={(e) => change({ y: e.target.checked ? "percentual" : series.numericas.find((c) => c !== "percentual") })} />Mostrar como % do total</label>
          )}
        </div>
      )}
      {visual.legenda && <p className="muted small caption">{visual.legenda}</p>}
      {result?.erro && <p className="notice critical"><b>Erro:</b> {result.erro}</p>}
      {result && !result.erro && (isChart ? <Chart panel={{ ...panel, tipo: shown }} result={result} theme={theme} /> : <ResultTable result={result} />)}
      {isChart && shown !== "rosca" && series.valores.length < series.total && <p className="muted small">Mostrando {series.valores.length} de {series.total} itens.</p>}
      {panel.comentario && <p className="analyst-note"><b>Comentário do analista:</b> {panel.comentario}</p>}
      {result && !result.erro && smallGroups(panel, result) > 0 && <p className="notice warning small-groups"><b>● Atenção:</b> {smallGroups(panel, result)} {smallGroups(panel, result) === 1 ? "grupo tem" : "grupos têm"} menos de 30 registros. Trate esses valores com cautela.</p>}
      {result?.sha256 && atLeast(level, "analista") && <p className="hash" title={result.sha256}>SHA-256 {result.sha256.slice(0, 16)}…</p>}
      {editing && <PanelEditor panel={panel} busy={busy} onClose={() => setEditing(false)} onDelete={(reason) => onDelete(panel.id, reason)} onSave={async (draft, reason) => { if (await onSave(draft, reason)) setEditing(false); }} />}
    </article>
  );
}

const BASE_FORMATS = [["parquet", "Parquet"], ["csv", "CSV"], ["xlsx", "Excel"], ["sqlite", "SQLite"], ["duckdb", "DuckDB"]];

function Checklist({ id, onState }) {
  const [data, setData] = useState(null);
  const [reviewed, setReviewed] = useState(false);
  useEffect(() => { api.get(`/api/analises/${id}/conferencia`).then(setData).catch(() => setData({ itens: [], pendentes: 0, criticos: 0 })); }, [id]);
  useEffect(() => { onState(!!data && (data.pendentes === 0 || reviewed)); }, [data, reviewed, onState]);
  if (!data) return <p className="muted small">Conferindo a análise...</p>;
  const mark = { ok: "✓", atencao: "●", critico: "▲" };
  return (
    <div className="checklist">
      <p className="risk-title"><b>Antes de entregar</b> · {data.pendentes ? `${data.pendentes} ${data.pendentes === 1 ? "ponto pede" : "pontos pedem"} atenção` : "tudo conferido"}</p>
      <ul>{data.itens.map((item) => <li key={item.id} className={item.situacao}><b aria-hidden="true">{mark[item.situacao]}</b> {item.texto}{item.detalhe && <span className="muted small"> {item.detalhe}</span>}</li>)}</ul>
      {data.pendentes > 0 && <label className="check"><input type="checkbox" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} />Conferi os pontos acima e quero gerar mesmo assim</label>}
    </div>
  );
}

function ExportDialog({ id, job, onClose, onDone }) {
  const isBase = job.tipo === "base";
  const [checked, setChecked] = useState(!["relatorio", "resumo", "painel"].includes(job.tipo));
  const exportsPanel = job.tipo === "painel" || job.tipo === "powerbi";
  const [formato, setFormato] = useState(job.formato);
  const [pasta, setPasta] = useState("");
  const [typed, setTyped] = useState("");
  const [folder, setFolder] = useState(null);
  const [nome, setNome] = useState("");
  const [check, setCheck] = useState(null);
  const [problem, setProblem] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [overwrite, setOverwrite] = useState(false);
  const [newFolder, setNewFolder] = useState("");
  const { busy, error, run } = useAction();
  const go = useCallback(async (path) => {
    setProblem("");
    try {
      const listed = await api.get(`/api/arquivos?caminho=${encodeURIComponent(path)}&extensoes=__nenhuma__`);
      setFolder(listed);
      setPasta(listed.caminho);
      setTyped(listed.caminho);
      setConfirmed(false);
    } catch (failure) {
      setProblem(failure.message);
    }
  }, []);
  useEffect(() => { api.get("/api/destino/padrao").then((d) => go(d.pasta)).catch((e) => setProblem(e.message)); }, [go]);
  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  useEffect(() => {
    if (!pasta) { setCheck(null); return undefined; }
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const info = await api.post(`/api/analises/${id}/destino`, { pasta, tipo: job.tipo, formato, nome: nome || null });
        if (!active) return;
        setCheck(info);
        setProblem("");
        if (!nome) setNome(info.nome.replace(/\.[^.]+$/, ""));
      } catch (failure) {
        if (active) { setCheck(null); setProblem(failure.message); }
      }
    }, 220);
    return () => { active = false; clearTimeout(timer); };
  }, [id, job.tipo, pasta, formato, nome]);
  const create = () => run(async () => { const made = await api.post("/api/pastas", { pai: pasta, nome: newFolder }); setNewFolder(""); await go(made.pasta); });
  // Janela "Selecionar pasta" do proprio Windows. Cancelar mantem a pasta atual.
  const [picking, setPicking] = useState(false);
  const pick = async () => {
    setPicking(true);
    setProblem("");
    try {
      const chosen = await api.post("/api/pastas/escolher", { inicial: pasta || null }, true);
      if (chosen.pasta) await go(chosen.pasta);
    } catch (failure) {
      setProblem(failure.message);
    } finally {
      setPicking(false);
    }
  };
  const save = () => run(async () => {
    const url = job.tipo === "auditoria" ? `/api/auditoria/${id}/exportar` : exportsPanel ? `/api/analises/${id}/painel` : `/api/analises/${id}/${isBase ? "base" : "relatorio"}`;
    const sent = job.tipo === "powerbi" ? "powerbi" : formato;
    const extra = job.tipo === "resumo" ? { resumo: true } : {};
    onDone(job.tipo, await api.post(url, { formato: sent, destino: pasta, nome, confirmado: confirmed, sobrescrever: overwrite, ...extra }));
  });
  const blocked = !check || !check.gravavel || (check.exige_confirmacao && !confirmed) || (check.existe && !overwrite) || !nome.trim() || !checked;
  return (
    <div className="modal-back" role="presentation">
      <section className="modal" role="dialog" aria-modal="true" aria-labelledby="export-title">
        <header><h2 id="export-title">{isBase ? "Exportar base higienizada" : job.tipo === "painel" ? "Exportar painel em HTML" : job.tipo === "powerbi" ? "Exportar pacote para Power BI" : `Salvar ${job.tipo === "auditoria" ? "dossiê de auditoria" : job.tipo === "resumo" ? "resumo executivo" : "relatório"} ${formato === "pdf" ? "PDF" : "Word"}`}</h2><button aria-label="Fechar" onClick={onClose}>×</button></header>
        <div className="modal-body">
          {["relatorio", "resumo", "painel"].includes(job.tipo) && <Checklist id={id} onState={setChecked} />}
          {job.tipo === "resumo" && <p className="muted small">Só a capa, os indicadores e as conclusões do resumo executivo, cada uma com o gráfico que a sustenta. Feito para encaminhar ao gestor. Os resultados detalhados, a qualidade dos dados e as consultas ficam no relatório completo.</p>}
          {job.tipo === "painel" && <p className="muted small">Um arquivo único que abre em qualquer navegador, sem instalar nada e sem internet. Leva os gráficos, indicadores e conclusões desta versão dos dados, mas não a base: os filtros ficam de fora.</p>}
          {job.tipo === "powerbi" && <p className="muted small">Um .zip com a base higienizada em Parquet, o dicionário, a consulta do Power Query, as medidas em DAX equivalentes aos indicadores, os valores de referência para conferir e o painel em HTML. Siga o LEIA-ME.txt dentro do pacote.</p>}
          <label>Pasta ou servidor
            <span className="path-row">
              <input value={typed} placeholder="D:\Relatorios ou \\servidor\pasta" onChange={(e) => setTyped(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") go(typed); }} />
              <button type="button" onClick={() => go(typed)}>Ir</button>
              <button type="button" className="primary" disabled={picking} onClick={pick}>{picking ? "Aguardando..." : "Procurar pasta..."}</button>
            </span>
          </label>
          {picking && <p className="muted small">A janela de pastas do Windows foi aberta. Se não aparecer, procure por ela na barra de tarefas.</p>}
          <div className="browser">
            <div className="browser-path">
              <button type="button" disabled={!folder || folder.pai === null} onClick={() => (folder.pai ? go(folder.pai) : api.get("/api/arquivos?extensoes=__nenhuma__").then((d) => { setFolder(d); setPasta(""); setTyped(""); }))}>Voltar</button>
              <code className="grow">{folder?.caminho || "Unidades deste computador"}</code>
            </div>
            <ul className="short">
              {folder?.itens.map((item) => <li key={item.caminho}><button type="button" onClick={() => go(item.caminho)}><span className="ico folder" aria-hidden="true" /><span className="grow">{item.nome}</span></button></li>)}
              {folder && !folder.itens.length && <li className="muted pad">Nenhuma subpasta.</li>}
            </ul>
          </div>
          {pasta && (
            <div className="path-row">
              <input aria-label="Nome da nova pasta" value={newFolder} placeholder="Nova pasta" maxLength={80} onChange={(e) => setNewFolder(e.target.value)} />
              <button type="button" disabled={!newFolder.trim() || busy} onClick={create}>Criar pasta</button>
            </div>
          )}
          <div className="grid-form">
            <label>Nome do arquivo<input value={nome} maxLength={120} onChange={(e) => { setNome(e.target.value); setOverwrite(false); }} /></label>
            {isBase ? (
              <label>Formato<select value={formato} onChange={(e) => { setFormato(e.target.value); setOverwrite(false); }}>{BASE_FORMATS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
            ) : <label>Formato<input value={{ pdf: "PDF", docx: "Word (.docx)", html: "HTML (abre no navegador)", zip: "Pacote .zip para Power BI" }[formato]} readOnly /></label>}
          </div>
          {check && (
            <div className="risk" aria-live="polite">
              <p className="risk-title"><b>Destino:</b> {check.tipo_nome}{check.espaco_livre != null ? ` · ${fmtSize(check.espaco_livre)} livres` : ""}</p>
              {check.avisos.map((item) => <p key={item.texto} className={`notice ${item.severidade === "critico" ? "critical" : "warning"}`}><b>{item.severidade === "critico" ? "▲ Crítico:" : "● Atenção:"}</b> {item.texto}</p>)}
              {isBase && <p className="muted small">Um dicionário de dados será salvo junto com a base.</p>}
              {check.existe && <label className="check"><input type="checkbox" checked={overwrite} onChange={(e) => setOverwrite(e.target.checked)} />Já existe um arquivo com este nome. Substituir</label>}
              {check.exige_confirmacao && check.gravavel && <label className="check"><input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />Li os avisos e autorizo salvar neste destino</label>}
            </div>
          )}
          <Notice error={problem || error} />
        </div>
        <footer><button onClick={onClose}>Cancelar</button><button className="primary" disabled={blocked || busy} onClick={save}>{busy ? "Salvando..." : "Salvar aqui"}</button></footer>
      </section>
    </div>
  );
}

// Grupos com poucos registros podem identificar pessoas: nas entregas, os numeros deles sao ocultados.
function SmallGroups({ value = 0, busy, onChange }) {
  return (
    <section className="card small-groups">
      <label>Proteção de grupos pequenos nas entregas
        <select data-testid="sigilo-minimo" value={value} disabled={busy} onChange={(e) => onChange(Number(e.target.value))}>
          <option value={0}>Desligada</option>
          {[3, 5, 10, 20].map((n) => <option key={n} value={n}>Ocultar grupos com menos de {n} registros</option>)}
        </select>
      </label>
      <p className="muted small">Vale para PDF, Word, resumo e painel exportado. Um grupo de 1 ou 2 pessoas, como "diretores da filial X", pode revelar quem é. A tela continua completa para o analista.</p>
    </section>
  );
}

// Dicionario oficial da base (INEP, MTE, TSE...): as descricoes viram os nomes das colunas na apresentacao.
function DictionaryPicker({ onApply, onClear, hasDictionary, busy }) {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState([]);
  const [note, setNote] = useState("");
  const apply = async () => {
    const result = await onApply(file[0]);
    if (result) { setNote(`${result.colunas_descritas} de ${result.colunas} colunas ganharam a descrição do dicionário.`); setOpen(false); setFile([]); }
  };
  return (
    <div className="stack">
      <div className="actions start">
        <button type="button" data-testid="dicionario-abrir" onClick={() => setOpen(!open)} aria-expanded={open}>Carregar dicionário de dados</button>
        {hasDictionary && <button type="button" disabled={busy} onClick={async () => { if (await onClear()) setNote("Dicionário retirado: voltaram os nomes automáticos."); }}>Retirar dicionário</button>}
        <span className="muted small">Use o dicionário oficial que acompanha a base, em Excel ou CSV. Muda só os nomes exibidos.</span>
      </div>
      {note && <p className="notice good" data-testid="dicionario-aviso">{note}</p>}
      {open && (
        <div className="stack">
          <FileBrowser selected={file} onSelect={(items) => setFile(items.slice(-1))} />
          <div className="actions start"><button type="button" className="primary" data-testid="dicionario-aplicar" disabled={busy || !file.length} onClick={apply}>{busy ? "Lendo..." : "Usar este dicionário"}</button></div>
        </div>
      )}
    </div>
  );
}

function Quality({ profile, labels = {}, custom = {}, busy, onSaveLabels, dictionary }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState({});
  const start = () => { setDraft(Object.fromEntries(profile.detalhe_colunas.map((c) => [c.nome, labels[c.nome] || c.nome]))); setEditing(true); };
  const save = async () => {
    const changed = Object.fromEntries(Object.entries(draft).filter(([name, value]) => value.trim() && (value.trim() !== labels[name] || custom[name])));
    if (await onSaveLabels(changed)) setEditing(false);
  };
  return (
    <section className="card panel">
      <header>
        <h3>Qualidade dos dados</h3>
        <div className="mini">
          {editing ? <><button onClick={() => setEditing(false)}>Cancelar</button><button className="primary" disabled={busy} onClick={save}>Salvar nomes</button></> : <button onClick={start}>Renomear colunas</button>}
        </div>
      </header>
      {dictionary && <DictionaryPicker {...dictionary} busy={busy} />}
      <div className="table-wrap tall">
        <table>
          <thead><tr><th>Coluna</th><th>Classe</th><th className="num">Nulos</th><th className="num">Distintos</th><th>Apontamentos</th></tr></thead>
          <tbody>
            {profile.detalhe_colunas.map((c) => (
              <tr key={c.nome}>
                <td title={c.nome}>{editing ? <input aria-label={`Nome de ${c.nome}`} maxLength={80} value={draft[c.nome] || ""} onChange={(e) => setDraft((old) => ({ ...old, [c.nome]: e.target.value }))} /> : labels[c.nome] || c.nome}</td><td className="muted">{c.classe}</td>
                <td className="num">{fmt(c.taxa_nulos * 100)}%</td><td className="num">{fmt(c.distintos)}</td>
                <td>{c.problemas.length ? c.problemas.map((p) => <span key={p.codigo} className={`tag ${p.severidade === "alerta" ? "critical" : "warning"}`}>{p.severidade === "alerta" ? "▲ " : "● "}{p.codigo.replaceAll("_", " ")}</span>) : <span className="tag good">✓ sem apontamentos</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function RolesEditor({ business, columns, labels = {}, busy, onSave, onClose }) {
  const [roles, setRoles] = useState(business.papeis || {});
  const [currency, setCurrency] = useState(business.moeda ?? "R$");
  const options = columns.filter((c) => c.classe !== "protegida");
  return (
    <div className="stack">
      <p className="muted small">Confirme o que cada coluna representa. Os indicadores e as conclusões serão recalculados.</p>
      <div className="grid-form">
        {Object.entries(business.rotulos_papeis || {}).map(([role, label]) => (
          <label key={role}>{label}
            <select value={roles[role] || ""} onChange={(e) => setRoles((old) => ({ ...old, [role]: e.target.value }))}>
              <option value="">Não existe nesta base</option>
              {options.filter((c) => !role.startsWith("data_") || c.classe === "temporal").map((c) => <option key={c.nome} value={c.nome}>{labels[c.nome] || c.nome}</option>)}
            </select>
          </label>
        ))}
        <label>Moeda dos valores
          <select value={currency} onChange={(e) => setCurrency(e.target.value)}>
            {Object.entries(business.moedas || { "R$": "Real (R$)" }).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
        </label>
      </div>
      <div className="actions"><button type="button" onClick={onClose}>Cancelar</button><button type="button" className="primary" disabled={busy} onClick={() => onSave({ ...roles, _moeda: currency })}>{busy ? "Recalculando..." : "Salvar e recalcular"}</button></div>
    </div>
  );
}

function ExecutiveSummary({ business, columns, labels, busy, onSaveRoles, retired = [], onHide, onText, level = false }) {
  const [writing, setWriting] = useState(null);
  const retiredIds = retired.map((item) => item.id);
  const [editing, setEditing] = useState(false);
  const items = business?.conclusoes || [];
  if (!business) return null;
  return (
    <section className="card executive">
      <div className="executive-head">
        <div><h2>Resumo executivo</h2>{business.periodo && <p className="muted small">Período analisado: {business.periodo.rotulo}, {business.periodo.meses} meses completos</p>}</div>
        {!level && <button className="no-present" onClick={() => setEditing(!editing)}>Ajustar colunas</button>}
      </div>
      {editing && <RolesEditor business={business} columns={columns} labels={labels} busy={busy} onClose={() => setEditing(false)} onSave={async (papeis) => { if (await onSaveRoles(papeis)) setEditing(false); }} />}
      {!items.length && (level
        ? <p className="muted">Nenhuma relação moderada ou forte (correlação de 0,3 ou mais) entre medidas de fontes diferentes. Veja o painel de correlações: a ausência de relação também é um resultado.</p>
        : <p className="muted">Não há colunas suficientes para conclusões de negócio. Use Ajustar colunas para indicar valor, data e cliente.</p>)}
      <ol className="conclusions">
        {items.slice(0, 5).map((item) => (
          <li key={item.id}>
            <h3>{item.titulo}</h3>
            <p>{item.o_que}</p>
            <p><b>Por que importa:</b> {item.por_que}</p>
            <p><b>Próximo passo sugerido:</b> {item.acao}</p>
            {item.limite && <p className="muted small">Cuidado: {item.limite}</p>}
            <span className="kpi-actions no-present">
              {onText && <button type="button" className="link small" onClick={() => setWriting(writing === item.id ? null : item.id)}>Editar texto</button>}
              {onHide && <button type="button" className="link small" disabled={busy} onClick={() => onHide([...retiredIds, item.id])}>Retirar do resumo</button>}
              <EditedMark item={item} />
            </span>
            {writing === item.id && <TextEditor kind="conclusao" item={item} busy={busy} onClose={() => setWriting(null)} onSave={async (campos) => { if (await onText("conclusao", item.id, campos)) setWriting(null); }} />}
          </li>
        ))}
      </ol>
      {onHide && !!retired.length && (
        <details className="no-present"><summary>Conclusões retiradas do resumo ({retired.length})</summary>
          <ul className="crossing-list">{retired.map((item) => <li key={item.id}><span>{item.titulo}</span><button type="button" disabled={busy} onClick={() => onHide(retiredIds.filter((other) => other !== item.id))}>Voltar ao resumo</button></li>)}</ul>
        </details>
      )}
      {!!business.limites?.length && <details className="no-present"><summary>Limites desta leitura</summary><ul>{business.limites.map((line) => <li key={line}>{line}</li>)}</ul></details>}
    </section>
  );
}

const ROLE_HINTS = {
  valor: "Base do faturamento e do ticket. Deve ser dinheiro por venda, não preço de tabela nem quantidade.",
  data_evento: "Define os meses, a comparação de períodos e a projeção. Use a data da compra.",
  pedido: "Conta pedidos e calcula o ticket por pedido.",
  cliente: "Conta clientes, recompra e segmentos. Use o código que identifica a mesma pessoa em compras diferentes.",
  nota: "Avaliação do cliente, usada nas relações com atraso e comentários.",
  comentario: "Texto livre para a busca de temas.",
};
const SEVERITY = { critico: ["critical", "▲ Crítico:"], atencao: ["warning", "● Atenção:"], info: ["", "Observação:"] };

const MONTH_NAMES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const monthLabel = (text) => (text ? `${MONTH_NAMES[Number(text.slice(5, 7)) - 1]}/${text.slice(0, 4)}` : "–");

function PeriodPicker({ doc, busy, onSave, onDraft }) {
  const period = doc.negocio?.periodo;
  const initialStart = period?.inicio?.slice(0, 7) || "";
  const initialEnd = (() => { if (!period?.fim) return ""; const [y, m] = period.fim.split("-").map(Number); return m === 1 ? `${y - 1}-12` : `${y}-${String(m - 1).padStart(2, "0")}`; })();
  const [start, setStart] = useState(initialStart);
  const [end, setEnd] = useState(initialEnd);
  const [reason, setReason] = useState("");
  const pending = !!start && !!end && (start !== initialStart || end !== initialEnd);
  // A tela de colunas aplica o periodo alterado ao salvar, mesmo sem clicar em Usar este periodo.
  useEffect(() => { onDraft?.(pending ? { periodo: { inicio: start, fim: end }, justificativa: reason } : null); }, [pending, start, end, reason, onDraft]);
  if (!doc.negocio?.papeis?.data_evento) return null;
  const first = period?.primeiro_dado?.slice(0, 7), last = period?.ultimo_dado?.slice(0, 7);
  const outside = (first && start && start < first) || (last && end && end > last);
  return (
    <fieldset className="options">
      <legend>Período analisado</legend>
      <p className="muted small">{period?.manual ? "Escolhido à mão" : "Encontrado pelo programa: só meses completos"}: <b>{period?.rotulo || "–"}</b>{period?.meses ? `, ${period.meses} meses` : ""}. {first && <>A base tem dados de <b>{monthLabel(first)}</b> a <b>{monthLabel(last)}</b>.</>}</p>
      {outside && <p className="notice warning">O período escolhido passa dos dados desta base, que vão de {monthLabel(first)} a {monthLabel(last)}. Meses sem dados não entram na análise. Se o restante está em outra aba do Excel ou em outro arquivo, crie a análise de novo escolhendo Todas as abas ou a pasta inteira.</p>}
      <div className="grid-form">
        <label>Mês inicial<input type="month" value={start} min={first} max={last} onChange={(e) => setStart(e.target.value)} /></label>
        <label>Mês final<input type="month" value={end} min={first} max={last} onChange={(e) => setEnd(e.target.value)} /></label>
        <label className="wide">Por que mudar? <span className="muted small">(opcional, vai para o relatório)</span><input value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} /></label>
      </div>
      <div className="actions start">
        <button type="button" disabled={busy || !start || !end} onClick={() => onSave({ inicio: start, fim: end }, reason)}>Usar este período</button>
        {period?.manual && <button type="button" disabled={busy} onClick={() => onSave(null, reason)}>Voltar ao automático</button>}
      </div>
    </fieldset>
  );
}

function ConfirmColumns({ id, onDone }) {
  const level = useLevel();
  const [doc, setDoc] = useState(null);
  const [roles, setRoles] = useState({});
  const [currency, setCurrency] = useState("R$");
  const [reason, setReason] = useState("");
  const { busy, error, run } = useAction();
  const [periodDraft, setPeriodDraft] = useState(null);
  const adopt = (loaded) => { setDoc(loaded); setRoles(loaded.negocio?.papeis || {}); setCurrency(loaded.negocio?.moeda ?? "R$"); };
  useEffect(() => { run(async () => adopt(await api.get(`/api/analises/${id}`))); }, [id, run]);
  if (!doc) return <div className="page narrow"><Notice error={error} /><p className="muted">Carregando...</p></div>;
  const business = doc.negocio;
  const columns = doc.resultado.perfil.detalhe_colunas.filter((c) => c.classe !== "protegida");
  const byName = Object.fromEntries(columns.map((c) => [c.nome, c]));
  const labels = doc.rotulos || {};
  const changed = Object.keys({ ...(business?.papeis || {}), ...roles }).some((key) => (business?.papeis?.[key] || "") !== (roles[key] || ""));
  const confirm = () => run(async () => {
    // Periodo alterado e ainda nao aplicado entra junto, para a mudanca nao se perder.
    if (periodDraft) await api.put(`/api/analises/${id}/periodo`, { periodo: periodDraft.periodo, justificativa: periodDraft.justificativa || null });
    adopt(await api.put(`/api/analises/${id}/papeis`, { papeis: { ...roles, _moeda: currency, _conferido: true, _justificativa: reason || null } }));
    onDone();
  });
  const savePeriod = (periodo, justificativa) => run(async () => adopt(await api.put(`/api/analises/${id}/periodo`, { periodo, justificativa: justificativa || null })));
  const warnings = business?.avisos_papeis || [];
  return (
    <div className="page narrow" data-testid="tela-colunas">
      <header className="page-head"><div><span className="step-label">Antes do painel</span><h1>Confirme o que cada coluna significa</h1>
        <p className="muted">Os indicadores dependem destas escolhas. O programa sugeriu pelo nome das colunas; confira os exemplos de valores ao lado.</p></div></header>
      <Notice error={error} />
      {warnings.filter((w) => w.severidade !== "info").map((w) => <p key={w.texto} className={`notice ${SEVERITY[w.severidade][0]}`}><b>{SEVERITY[w.severidade][1]}</b> {w.texto}</p>)}
      {!business && <section className="card"><p>Esta base não tem colunas de negócio reconhecidas. Indique abaixo, se existirem, ou siga para o painel padrão.</p></section>}
      <section className="card stack">
        <div className="roles-table">
          {Object.entries(business?.rotulos_papeis || {}).map(([role, label]) => {
            const column = byName[roles[role]];
            return (
              <div className="role-row" key={role}>
                <label>{label}
                  <select value={roles[role] || ""} onChange={(e) => setRoles((old) => ({ ...old, [role]: e.target.value }))}>
                    <option value="">Não existe nesta base</option>
                    {columns.filter((c) => !role.startsWith("data_") || c.classe === "temporal").map((c) => <option key={c.nome} value={c.nome}>{labels[c.nome] || c.nome}</option>)}
                  </select>
                </label>
                <span className="muted small">{column ? columnSummary(column, doc.resultado.perfil.linhas) : ROLE_HINTS[role] || ""}</span>
              </div>
            );
          })}
        </div>
        {warnings.filter((w) => w.severidade === "info").map((w) => <p key={w.texto} className="muted small">{w.texto}</p>)}
        <label>Moeda dos valores
          <select value={currency} onChange={(e) => setCurrency(e.target.value)}>{Object.entries(business?.moedas || { "R$": "Real (R$)" }).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
        </label>
        {changed && <label>Por que mudar a sugestão? <span className="muted small">(opcional, vai para o relatório)</span><input value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} /></label>}
      </section>
      {atLeast(level, "analista") && <section className="card"><PeriodPicker key={business?.periodo?.rotulo} doc={doc} busy={busy} onSave={savePeriod} onDraft={setPeriodDraft} /></section>}
      <div className="actions sticky-actions">
        <button disabled={busy} onClick={onDone}>Pular por agora</button>
        <button className="primary" data-testid="colunas-continuar" disabled={busy} onClick={confirm}>{busy ? "Recalculando..." : changed || periodDraft ? "Salvar e continuar" : "Está correto, continuar"}</button>
      </div>
    </div>
  );
}

function NextStep({ doc, onAction }) {
  const level = useLevel();
  let step;
  if (doc.negocio?.papeis && !doc.papeis_conferidos) step = ["Confirme o significado das colunas. Todos os indicadores dependem disso.", "Conferir colunas", "colunas"];
  else if (!doc.objetivo) step = ["Registre a pergunta do negócio: o que o cliente precisa responder com esta análise?", "Registrar pergunta", "objetivo"];
  else if (doc.focos?.length && !doc.focos_escolhidos?.length) step = ["Escolha os pontos de foco ligados à pergunta do negócio.", "Escolher foco", "foco"];
  else if (!doc.entregas) step = ["Leia o resumo executivo e gere o relatório. Uma conferência automática aparece antes de salvar.", "Gerar relatório", "relatorio"];
  else step = ["Relatório entregue. Revise as 3 primeiras conclusões antes de enviar e acompanhe os alertas nas próximas atualizações.", null, null];
  if (!atLeast(level, "avancado") || step[2]) {
    return (
      <section className={`card next-step no-present ${level === "guiado" ? "big" : ""}`}>
        <span className="step-label">Próximo passo</span>
        <p>{step[0]}</p>
        {step[1] && <button className="primary" onClick={() => onAction(step[2])}>{step[1]}</button>}
      </section>
    );
  }
  return null;
}

function Objective({ doc, busy, onSave, editing, setEditing }) {
  const [text, setText] = useState(doc.objetivo || "");
  useEffect(() => { setText(doc.objetivo || ""); }, [doc.objetivo]);
  if (editing) {
    return (
      <div className="objective-edit no-present">
        <textarea rows={2} maxLength={500} autoFocus value={text} placeholder="O que o cliente precisa responder com esta análise?" onChange={(e) => setText(e.target.value)} />
        <div className="actions start"><button onClick={() => setEditing(false)}>Cancelar</button><button className="primary" disabled={busy} onClick={async () => { if (await onSave(text)) setEditing(false); }}>Salvar pergunta</button></div>
      </div>
    );
  }
  return doc.objetivo ? <p className="objective"><b>Pergunta do negócio:</b> {doc.objetivo} <button className="link no-present" onClick={() => setEditing(true)}>Editar</button></p> : null;
}

function CompareCuts({ id, doc }) {
  const options = doc.resultado.filtros || [];
  const [column, setColumn] = useState(options[0]?.coluna || "");
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const [rows, setRows] = useState(null);
  const { busy, error, run } = useAction();
  if (!options.length) return null;
  const values = options.find((item) => item.coluna === column)?.valores || [];
  const show = (value, row) => (value === null || value === undefined ? "–" : `${row.visual.prefixo ? `${row.visual.prefixo} ` : ""}${fmt(value)}${row.visual.sufixo === "%" ? "%" : row.visual.sufixo ? ` ${row.visual.sufixo}` : ""}`);
  return (
    <details className="card stack no-present tool">
      <summary><b>Comparar dois recortes</b> <span className="muted small">Os mesmos indicadores lado a lado, como duas regiões ou dois canais.</span></summary>
      <div className="grid-form">
        <label>Coluna<select value={column} onChange={(e) => { setColumn(e.target.value); setA(""); setB(""); setRows(null); }}>{options.map((item) => <option key={item.coluna} value={item.coluna}>{doc.rotulos?.[item.coluna] || item.coluna}</option>)}</select></label>
        <label>Recorte A<select value={a} onChange={(e) => setA(e.target.value)}><option value="">Escolha</option>{values.map((v) => <option key={v}>{v}</option>)}</select></label>
        <label>Recorte B<select value={b} onChange={(e) => setB(e.target.value)}><option value="">Escolha</option>{values.map((v) => <option key={v}>{v}</option>)}</select></label>
      </div>
      <div className="actions start"><button className="primary" disabled={busy || !a || !b || a === b} onClick={() => run(async () => setRows((await api.post(`/api/analises/${id}/comparar`, { coluna: column, a, b })).linhas))}>{busy ? "Comparando..." : "Comparar"}</button></div>
      <Notice error={error} />
      {rows && (
        <div className="table-wrap"><table>
          <thead><tr><th>Indicador</th><th className="num">{a}</th><th className="num">{b}</th><th className="num">Diferença de B</th></tr></thead>
          <tbody>{rows.map((row) => <tr key={row.painel}><td>{row.titulo}</td><td className="num">{show(row.a, row)}</td><td className="num">{show(row.b, row)}</td><td className="num">{row.diferenca === null ? "–" : `${signed(row.diferenca)}${row.pontos ? " p.p." : "%"}`}</td></tr>)}</tbody>
        </table></div>
      )}
    </details>
  );
}

function Changes({ id, doc }) {
  const [data, setData] = useState(null);
  const [version, setVersion] = useState("");
  const { error, run } = useAction();
  const count = (doc.historico || []).length;
  useEffect(() => { if (count > 1) run(async () => setData(await api.get(`/api/analises/${id}/diferencas${version ? `?versao=${version}` : ""}`))); }, [id, count, version, run, doc.resultado.versao]);
  if (count < 2) return null;
  return (
    <details className="card stack no-present tool">
      <summary><b>O que mudou entre versões dos dados</b> <span className="muted small">{count} versões guardadas.</span></summary>
      {data && (
        <>
          <label className="inline-select">Comparar a versão {data.atual} com a versão
            <select value={version || data.comparada} onChange={(e) => setVersion(e.target.value)}>{data.versoes.filter((v) => v !== data.atual).map((v) => <option key={v} value={v}>{v}</option>)}</select>
          </label>
          <div className="table-wrap"><table>
            <thead><tr><th>Indicador</th><th className="num">Antes</th><th className="num">Agora</th><th className="num">Variação</th></tr></thead>
            <tbody>{data.linhas.map((row) => <tr key={row.painel}><td>{row.titulo}</td><td className="num">{fmt(row.antes)}</td><td className="num">{fmt(row.depois)}</td><td className="num">{row.variacao === null ? "–" : `${signed(row.variacao)}${row.pontos ? " p.p." : "%"}`}</td></tr>)}</tbody>
          </table></div>
        </>
      )}
      <Notice error={error} />
    </details>
  );
}

function deepenSpec(panel, doc, filters) {
  const roles = doc.negocio?.papeis || {};
  const filtros = Object.entries(filters).filter(([, v]) => v).map(([coluna, valor]) => ({ coluna, op: "=", valor }));
  const measure = roles.valor ? { funcao: "soma", coluna: roles.valor } : { funcao: "contagem" };
  const group = { n_regiao: roles.regiao, n_categoria: roles.categoria, n_regiao_atraso: roles.regiao }[panel.id];
  if (group) return { tipo: "comparar", medida: panel.id === "n_regiao_atraso" && roles.nota ? { funcao: "media", coluna: roles.nota } : measure, grupo: group, filtros, escopo: true };
  if (panel.id === "n_mensal" && roles.data_evento) return { tipo: "evolucao", medida: measure, data: roles.data_evento, filtros, escopo: true };
  if (panel.id === "n_atraso_nota" && roles.nota) return { tipo: "fatores", medida: { funcao: "media", coluna: roles.nota }, filtros, escopo: true };
  return null;
}

function Dashboard({ id, onBack, theme, onFocus, onColumns, onModel }) {
  const level = useLevel();
  const [doc, setDoc] = useState(null);
  const [filters, setFilters] = useState({});
  const [sliced, setSliced] = useState(null);
  const [adding, setAdding] = useState(false);
  const [report, setReport] = useState(null);
  const [exportJob, setExportJob] = useState(null);
  const [exported, setExported] = useState(null);
  const [editingIdentity, setEditingIdentity] = useState(false);
  const [presenting, setPresenting] = useState(false);
  const [password, setPassword] = useState("");
  const [asking, setAsking] = useState(false);
  const [editingGoal, setEditingGoal] = useState(false);
  const { busy, error, run } = useAction();
  const load = useCallback(() => run(async () => setDoc(await api.get(`/api/analises/${id}`))), [id, run]);
  useEffect(() => { load(); }, [load, asking]);
  useEffect(() => {
    if (!doc) return undefined;
    const timer = setInterval(async () => {
      try {
        const state = await api.get(`/api/analises/${id}/versao`);
        if (state.versao !== doc.resultado?.versao || state.verificado_em !== doc.verificado_em) setDoc(await api.get(`/api/analises/${id}`));
      } catch { /* mantem a ultima tela valida */ }
    }, 30000);
    return () => clearInterval(timer);
  }, [doc, id]);
  useEffect(() => {
    const active = Object.fromEntries(Object.entries(filters).filter(([, v]) => v));
    if (!Object.keys(active).length) { setSliced(null); return; }
    run(async () => setSliced(await api.post(`/api/analises/${id}/filtrar`, { filtros: active })));
  }, [filters, id, run, doc?.resultado?.versao]);
  useEffect(() => {
    const sync = () => { if (!document.fullscreenElement) setPresenting(false); };
    document.addEventListener("fullscreenchange", sync);
    return () => document.removeEventListener("fullscreenchange", sync);
  }, []);
  useEffect(() => {
    document.body.classList.toggle("presenting", presenting);
    return () => document.body.classList.remove("presenting");
  }, [presenting]);
  const [preparing, setPreparing] = useState(false);
  const [correcting, setCorrecting] = useState(false);
  const [updating, setUpdating] = useState(false);
  if (asking) return <Perguntas id={id} name={doc?.nome || ""} theme={theme} level={level} initial={asking === true ? null : asking} onBack={() => setAsking(false)} />;
  if (!doc) return <div className="page"><Notice error={error} /><p className="muted">Carregando...</p></div>;
  const data = doc.resultado;
  const identity = doc.identificacao || {};
  const present = async () => {
    setPresenting(true);
    try { await document.documentElement.requestFullscreen(); } catch { /* segue sem tela cheia */ }
  };
  const leave = async () => {
    setPresenting(false);
    if (document.fullscreenElement) await document.exitFullscreen().catch(() => {});
  };
  const saveIdentity = (dados) => run(async () => { setDoc(await api.put(`/api/analises/${id}/identificacao`, { dados })); setEditingIdentity(false); });
  const results = sliced || data.paineis;
  const save = (list, justificativa) => run(async () => { setDoc(await api.put(`/api/analises/${id}/paineis`, { paineis: list, justificativa: justificativa || null })); return true; });
  const indicators = doc.paineis.filter((p) => p.tipo === "indicador");
  const others = doc.paineis.filter((p) => p.tipo !== "indicador");
  window.__secoes = others.map((p) => p.secao);
  // Muda so a ordem de apresentacao: nada e recalculado.
  const movePanel = (panelId, step) => run(async () => {
    const list = others.map((p) => p.id);
    const at = list.indexOf(panelId);
    [list[at], list[at + step]] = [list[at + step], list[at]];
    setDoc(await api.put(`/api/analises/${id}/paineis/ordem`, { ids: [...indicators.map((p) => p.id), ...list] }));
  });
  const savePanel = (draft, reason) => save(doc.paineis.some((p) => p.id === draft.id) ? doc.paineis.map((p) => (p.id === draft.id ? draft : p)) : [...doc.paineis, draft], reason);
  const hidden = (doc.conclusoes_retiradas || []).map((item) => item.id);
  const saveText = (alvo, itemId, campos) => run(async () => { setDoc(await api.put(`/api/analises/${id}/textos/${alvo}/${itemId}`, { campos })); return true; });
  const hideConclusions = (ids, justificativa) => run(async () => { setDoc(await api.put(`/api/analises/${id}/conclusoes/ocultas`, { ocultas: ids, justificativa: justificativa || null })); return true; });
  const linkedTo = (panelId) => (doc.negocio?.conclusoes || []).filter((item) => item.painel === panelId || item.painel_correlacao === panelId);
  const deletePanel = async (panelId, reason, hide = []) => {
    // Retira a conclusao antes: o painel removido nao pode continuar citado no resumo.
    if (hide.length && !(await hideConclusions([...hidden, ...hide], reason))) return false;
    return save(doc.paineis.filter((p) => p.id !== panelId), reason);
  };
  // Volta para a posicao em que estava. O servidor tira o painel da lista de removidos.
  const restorePanel = async (item) => {
    const list = [...doc.paineis];
    // Volta logo depois do painel que vinha antes dele; se esse tambem saiu, usa a posicao antiga.
    const after = item.depois_de ? list.findIndex((p) => p.id === item.depois_de) : -1;
    const at = !item.depois_de ? 0 : after >= 0 ? after + 1 : Math.min(item.posicao ?? list.length, list.length);
    list.splice(at, 0, item);
    if (!(await save(list))) return false;
    // A conclusao retirada junto com o painel volta com ele.
    const back = (doc.conclusoes_retiradas || []).filter((c) => c.painel === item.id).map((c) => c.id);
    return back.length ? hideConclusions(hidden.filter((other) => !back.includes(other))) : true;
  };
  const saveGoal = (objetivo) => run(async () => { setDoc(await api.put(`/api/analises/${id}/objetivo`, { objetivo })); return true; });
  const downloadSql = () => run(async () => {
    const bundle = await api.get(`/api/analises/${id}/sql`);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([bundle.texto], { type: "text/plain;charset=utf-8" }));
    link.download = bundle.nome;
    link.click();
    URL.revokeObjectURL(link.href);
  });
  const act = (target) => {
    if (target === "colunas") onColumns();
    else if (target === "objetivo") setEditingGoal(true);
    else if (target === "foco") onFocus();
    else if (target === "relatorio") setExportJob({ tipo: "relatorio", formato: "pdf" });
  };
  const period = doc.negocio?.periodo;
  const refresh = () => run(async () => { setDoc(await api.post(`/api/analises/${id}/atualizar`, { senha: password || null })); setPassword(""); });
  const finishExport = (tipo, result) => { if (tipo === "base") setExported(result); else setReport({ ...result, tipo }); setExportJob(null); };
  const changeVisual = async (panelId, tipo, visual) => {
    setDoc((old) => ({ ...old, paineis: old.paineis.map((p) => (p.id === panelId ? { ...p, tipo, visual } : p)) }));
    await run(async () => {
      const saved = await api.patch(`/api/analises/${id}/paineis/${panelId}/visual`, { tipo, visual });
      setDoc((old) => ({ ...old, paineis: old.paineis.map((p) => (p.id === panelId ? { ...p, tipo: saved.tipo, visual: saved.visual } : p)) }));
    });
  };
  const cleaningLog = doc.higienizacao_registro;
  const saveRoles = (papeis) => run(async () => { setDoc(await api.put(`/api/analises/${id}/papeis`, { papeis })); return true; });
  const saveLabels = (rotulos) => run(async () => { setDoc(await api.put(`/api/analises/${id}/rotulos`, { rotulos })); return true; });
  const saveSmallGroups = (minimo) => run(async () => { setDoc(await api.put(`/api/analises/${id}/sigilo`, { minimo })); return true; });
  const applyDictionary = (caminho) => run(async () => { const result = await api.post(`/api/analises/${id}/dicionario`, { caminho }); setDoc(result.analise); return result; });
  const clearDictionary = () => run(async () => { setDoc(await api.del(`/api/analises/${id}/dicionario`)); return true; });
  const saveTarget = (panelId, next) => run(async () => {
    const metas = { ...(doc.metas || {}) };
    if (next) metas[panelId] = next; else delete metas[panelId];
    setDoc(await api.put(`/api/analises/${id}/metas`, { metas }));
    return true;
  });
  const saveThemes = (temas) => run(async () => { setDoc(await api.put(`/api/analises/${id}/termos`, { temas })); return true; });
  const readAlerts = () => run(async () => setDoc(await api.post(`/api/analises/${id}/alertas/lidos`, {})));
  return (
    <div className="page">
      <section className="hero">
        <div className="hero-main">
          <button className="link no-present" onClick={onBack}>‹ Análises</button>
          <span className="eyebrow">{identity.empresa || "Empresa não informada"}</span>
          <h1>{doc.nome}</h1>
          <p>{identity.analista ? `Analista: ${identity.analista}${identity.cargo ? ` · ${identity.cargo}` : ""}` : "Analista não informado"}</p>
          <Objective doc={doc} busy={busy} onSave={saveGoal} editing={editingGoal} setEditing={setEditingGoal} />
          {doc.modelo && <p className="hero-meta">Criada a partir do modelo {doc.modelo.nome}</p>}
          <p className="hero-meta">{fmt(data.perfil.linhas)} registros · dados de {fmtDate(data.atualizado_em)} · versão {data.versao} · próxima verificação {fmtDate(doc.proxima)}</p>
        </div>
        <div className="hero-side">
          <div className="hero-logos">
            {presenting && <Logo dark />}
            {identity.logo && <div className="client-logo"><img src={`data:image/png;base64,${identity.logo}`} alt={`Logo de ${identity.empresa}`} /></div>}
          </div>
          <button className="ghost no-present" onClick={() => setEditingIdentity(!editingIdentity)}>Editar identificação</button>
        </div>
      </section>
      {presenting && <button className="exit-present" onClick={leave}>Sair da apresentação</button>}
      {editingIdentity && <section className="card no-present"><IdentityForm initial={identity} submitLabel="Salvar nesta análise" busy={busy} error={error} onSubmit={saveIdentity} onCancel={() => setEditingIdentity(false)} /></section>}
      <header className="page-head no-present">
        <div />
        <div className="actions">
          <button className="primary" data-testid="perguntar" onClick={() => setAsking(true)}>Perguntar aos dados</button>
          {Object.values(filters).some(Boolean) && <button onClick={() => setAsking({ tipo: "comparar", medida: { funcao: "contagem" }, filtros: Object.entries(filters).filter(([, v]) => v).map(([coluna, valor]) => ({ coluna, op: "=", valor })), escopo: true })}>Perguntar sobre este recorte</button>}
          <button onClick={onColumns}>Colunas e período</button>
          <button onClick={onFocus}>Foco da análise</button>
          <button onClick={present}>Apresentar</button>
          <button disabled={busy} onClick={refresh}>{busy ? "Processando..." : "Atualizar agora"}</button>
          <button disabled={busy} onClick={() => setExportJob({ tipo: "relatorio", formato: "pdf" })}>Gerar PDF</button>
          <button disabled={busy} onClick={() => setExportJob({ tipo: "relatorio", formato: "docx" })}>Gerar Word</button>
          {!!doc.negocio?.conclusoes?.length && <button disabled={busy} onClick={() => setExportJob({ tipo: "resumo", formato: "pdf" })}>Resumo em PDF</button>}
          {!!doc.negocio?.conclusoes?.length && <button disabled={busy} onClick={() => setExportJob({ tipo: "resumo", formato: "docx" })}>Resumo em Word</button>}
          <button disabled={busy} onClick={() => setExportJob({ tipo: "painel", formato: "html" })}>Exportar painel</button>
          {atLeast(level, "analista") && <button disabled={busy} onClick={() => setExportJob({ tipo: "powerbi", formato: "zip" })}>Pacote Power BI</button>}
          {atLeast(level, "analista") && <button disabled={busy} onClick={() => setExportJob({ tipo: "base", formato: "parquet" })}>Exportar base</button>}
          {atLeast(level, "analista") && <button onClick={() => setAdding(!adding)}>Novo painel</button>}
          {atLeast(level, "analista") && <button onClick={() => onModel(id)}>Usar como modelo</button>}
          {atLeast(level, "analista") && <button data-testid="preparar-abrir" onClick={() => setPreparing(!preparing)}>Preparar dados</button>}
          {atLeast(level, "analista") && <button data-testid="corrigir-abrir" onClick={() => setCorrecting(!correcting)}>Corrigir dados</button>}
          {atLeast(level, "analista") && <button data-testid="atualizar-abrir" onClick={() => setUpdating(!updating)}>Atualizar com dados novos</button>}
          {atLeast(level, "avancado") && <button disabled={busy} onClick={downloadSql}>Baixar SQL</button>}
        </div>
      </header>
      {cleaningLog && <p className="muted small">Base higienizada: {fmt(cleaningLog.valores_ajustados)} valores ajustados · {fmt(cleaningLog.valores_anulados)} anulados · {fmt(cleaningLog.colunas_convertidas)} colunas convertidas · {fmt(cleaningLog.duplicatas_removidas)} duplicatas removidas{cleaningLog.grafias_unificadas ? ` · ${fmt(cleaningLog.grafias_unificadas)} grafias unificadas` : ""}{cleaningLog.acentos_corrigidos ? ` · ${fmt(cleaningLog.acentos_corrigidos)} acentos corrigidos` : ""}{cleaningLog.datas_sentinela ? ` · ${fmt(cleaningLog.datas_sentinela)} datas-sentinela` : ""}{cleaningLog.linhas_vazias_removidas ? ` · ${fmt(cleaningLog.linhas_vazias_removidas)} linhas vazias removidas` : ""}{cleaningLog.cabecalhos_repetidos_removidos ? ` · ${fmt(cleaningLog.cabecalhos_repetidos_removidos)} cabeçalhos repetidos removidos` : ""}{cleaningLog.correcoes ? ` · correções do analista: ${fmt(cleaningLog.correcoes.valores_alterados)} valores alterados e ${fmt(cleaningLog.correcoes.linhas_excluidas)} registros excluídos` : ""}</p>}
      {doc.aviso_nivel && <p className="notice warning no-present"><b>● Uma linha por {doc.fonte?.nivel?.nome || "valor do campo comum"}, com {doc.fonte?.nivel?.fontes?.length || 0} fontes.</b> {doc.aviso_nivel}</p>}
      {!!cleaningLog?.linhas_defeituosas && <p className="notice warning"><b>{fmt(cleaningLog.linhas_defeituosas)} linha(s) malformada(s) do arquivo ficaram fora da análise.</b> Elas têm aspas sem fechar ou colunas a mais, e o programa não consegue separar os campos com segurança. As demais linhas foram lidas normalmente. Se o total precisar fechar com a fonte, corrija essas linhas no sistema de origem e atualize a análise.</p>}
      {preparing && <Preparation doc={doc} busy={busy} onClose={() => setPreparing(false)} onSave={(preparo, justificativa) => run(async () => { setDoc(await api.put(`/api/analises/${id}/preparo`, { preparo, justificativa: justificativa || null })); return true; })} />}
      {correcting && <Corrections id={id} doc={doc} busy={busy} onClose={() => setCorrecting(false)} onSave={(regras, justificativa) => run(async () => { setDoc(await api.put(`/api/analises/${id}/correcoes`, { regras, justificativa: justificativa || null })); return true; })} />}
      {updating && <GuidedUpdate id={id} doc={doc} onClose={() => setUpdating(false)} onDone={setDoc} />}
      {!!cleaningLog?.preparo && <PreparationLog log={cleaningLog.preparo} />}
      {exportJob && <ExportDialog id={id} job={exportJob} onClose={() => setExportJob(null)} onDone={finishExport} />}
      {exported && <p className="notice good"><b>Base salva em:</b> <code>{exported.caminho}</code><br /><b>Dicionário:</b> <code>{exported.dicionario}</code></p>}
      <Notice error={error || doc.erro_atualizacao} />
      <Alerts items={doc.alertas} busy={busy} onRead={readAlerts} />
      {doc.precisa_senha && (
        <p className="notice warning inline"><b>Atualização pausada:</b> a senha do banco não é salva.
          <input type="password" aria-label="Senha do banco" value={password} autoComplete="off" onChange={(e) => setPassword(e.target.value)} />
          <button disabled={!password || busy} onClick={refresh}>Reconectar</button>
        </p>
      )}
      {report && <p className="notice good"><b>{{ painel: "Painel salvo em", powerbi: "Pacote para Power BI salvo em", resumo: "Resumo executivo salvo em" }[report.tipo] || "Relatório salvo em"}:</b> <code>{report.caminho}</code><br />{report.tipo === "powerbi" ? "Abra o LEIA-ME.txt do pacote para montar o painel no Power BI e conferir os valores." : "Antes de enviar, leia as 3 primeiras conclusões e confira se respondem à pergunta do negócio."}</p>}
      <NextStep doc={doc} onAction={act} />
      {period?.meses_excluidos?.length > 0 && (
        <p className="notice warning no-present"><b>● Período analisado: {period.rotulo}.</b> {fmt(period.linhas_excluidas)} registros de {period.meses_excluidos.length} {period.meses_excluidos.length === 1 ? "mês ficaram" : "meses ficaram"} fora ({period.manual ? "fora do período escolhido" : "incompletos ou com volume residual"}). <button className="link" onClick={onColumns}>Ver ou mudar o período</button></p>
      )}
      {adding && <section className="card"><PanelEditor busy={busy} panel={{ id: `p_${Date.now()}`, titulo: "Novo painel", tipo: "tabela", sql: "SELECT * FROM dados LIMIT 50" }} onClose={() => setAdding(false)} onSave={async (d) => { if (await savePanel(d)) setAdding(false); }} /></section>}
      {!!data.filtros?.length && (
        <div className="filters" role="group" aria-label="Filtros">
          {data.filtros.map((f) => (
            <label key={f.coluna}>{doc.rotulos?.[f.coluna] || f.coluna}
              <select value={filters[f.coluna] || ""} onChange={(e) => setFilters((old) => ({ ...old, [f.coluna]: e.target.value }))}>
                <option value="">Todos</option>
                {f.valores.map((v) => <option key={v} value={v}>{v}</option>)}
              </select>
            </label>
          ))}
          {Object.values(filters).some(Boolean) && <button className="link" onClick={() => setFilters({})}>Limpar filtros</button>}
        </div>
      )}
      <div className={`kpis ${busy ? "dim" : ""}`}>
        {indicators.map((p) => <KpiCard key={p.id} panel={p} result={results[p.id]} target={doc.metas?.[p.id]} busy={busy} onTarget={presenting ? null : saveTarget} onRemove={presenting ? null : deletePanel} linked={linkedTo(p.id)} onText={presenting ? null : saveText} />)}
      </div>
      <ExecutiveSummary level={!!doc.aviso_nivel} business={doc.negocio} columns={data.perfil.detalhe_colunas} labels={doc.rotulos} busy={busy} onSaveRoles={saveRoles} retired={doc.conclusoes_retiradas || []} onHide={presenting ? null : (ids) => hideConclusions(ids)} onText={presenting ? null : saveText} />
      <Themes doc={doc} busy={busy} onSave={saveThemes} />
      <div className={`panels ${busy ? "dim" : ""}`}>
        {others.map((p, index) => {
          const spec = deepenSpec(p, doc, filters);
          const heading = p.secao && p.secao !== others[index - 1]?.secao ? <h2 key={`s_${p.id}`} className="section-title">{p.secao}</h2> : null;
          const sameGroup = (other) => other && (other.secao || "") === (p.secao || "");
          const move = presenting ? null : { up: sameGroup(others[index - 1]) ? () => movePanel(p.id, -1) : null, down: sameGroup(others[index + 1]) ? () => movePanel(p.id, 1) : null };
          const card = <PanelCard key={p.id} panel={p} result={results[p.id]} theme={theme} busy={busy} onSave={savePanel} onDelete={deletePanel} onVisual={changeVisual} presenting={presenting} linked={linkedTo(p.id)} onText={presenting ? null : saveText} repeat={doc.repeticoes?.[p.id]} onMove={move} onDeepen={spec && !presenting ? () => setAsking(spec) : null} />;
          return heading ? [heading, card] : card;
        })}
      </div>
      {!presenting && <RemovedPanels doc={doc} busy={busy} onRestore={restorePanel} />}
      {!presenting && <ValueNames id={id} doc={doc} onSaved={setDoc} />}
      {atLeast(level, "analista") && <CompareCuts id={id} doc={doc} />}
      {atLeast(level, "analista") && <Changes id={id} doc={doc} />}
      <div className="no-present"><SmallGroups value={doc.minimo_celula || 0} busy={busy} onChange={saveSmallGroups} /></div>
      <div className="no-present"><Quality profile={data.perfil} labels={doc.rotulos} custom={doc.rotulos_personalizados} busy={busy} onSaveLabels={saveLabels} dictionary={{ onApply: applyDictionary, onClear: clearDictionary, hasDictionary: !!doc.dicionario && Object.keys(doc.dicionario).length > 0 }} /></div>
      <footer className="signature"><Mark size={18} /><span>Gerado com <b>Safe Analytics</b></span>{identity.empresa && <span>· Preparado para {identity.empresa}</span>}<span className="grow" /><span>Documento confidencial</span></footer>
    </div>
  );
}

// Nomes legiveis para os valores das categorias. Muda so a exibicao: consultas e hashes continuam iguais.
function ValueNames({ id, doc, onSaved }) {
  const columns = doc.resultado.perfil.detalhe_colunas.filter((c) => ["dimensao", "booleano"].includes(c.classe) && c.distintos >= 2 && c.distintos <= 300);
  const [open, setOpen] = useState(false);
  const [column, setColumn] = useState("");
  const [values, setValues] = useState(null);
  const [names, setNames] = useState({});
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  const load = (name) => {
    setColumn(name);
    setValues(null);
    setSaved(false);
    if (!name) return;
    run(async () => {
      const data = await api.get(`/api/analises/${id}/valores?coluna=${encodeURIComponent(name)}`);
      setValues(data.valores);
      setNames(Object.fromEntries(data.valores.map((item) => [item.valor, item.rotulo])));
    });
  };
  const suggest = () => setNames((old) => Object.fromEntries(values.map((item) => [item.valor, old[item.valor] || (item.sugestao !== item.valor ? item.sugestao : "")])));
  const save = () => run(async () => { onSaved(await api.put(`/api/analises/${id}/rotulos-valores`, { coluna: column, rotulos: names })); setSaved(true); });
  if (!columns.length) return null;
  const count = Object.values(doc.rotulos_valores || {}).reduce((total, item) => total + Object.keys(item).length, 0);
  return (
    <section className="card stack no-present">
      <div className="executive-head">
        <div><h2>Nomes nos gráficos</h2><p className="muted small">Troque códigos como cama_mesa_banho por nomes para apresentar, como Cama, mesa e banho. Muda só o que aparece no painel e nos relatórios: as consultas e os dados continuam iguais. {count ? `${count} ${count === 1 ? "nome definido" : "nomes definidos"}.` : ""}</p></div>
        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Recolher" : "Renomear valores"}</button>
      </div>
      {open && (
        <>
          <label className="inline-select">Coluna
            <select value={column} onChange={(e) => load(e.target.value)}>
              <option value="">Escolha...</option>
              {columns.map((c) => <option key={c.nome} value={c.nome}>{doc.rotulos?.[c.nome] || c.nome}</option>)}
            </select>
          </label>
          <Notice error={error} />
          {values && (
            <>
              <div className="actions start"><button type="button" onClick={suggest}>Sugerir nomes</button><span className="muted small">Troca sublinhados por espaços e põe a primeira letra maiúscula. Acentos e vírgulas ficam por sua conta.</span></div>
              <div className="table-wrap tall">
                <table>
                  <thead><tr><th>Valor na base</th><th className="num">Registros</th><th>Nome na apresentação</th></tr></thead>
                  <tbody>{values.map((item) => (
                    <tr key={item.valor}><td><code>{item.valor}</code></td><td className="num">{fmt(item.registros)}</td>
                      <td><input aria-label={`Nome para ${item.valor}`} maxLength={80} value={names[item.valor] || ""} placeholder={item.valor} onChange={(e) => { setSaved(false); setNames({ ...names, [item.valor]: e.target.value }); }} /></td></tr>
                  ))}</tbody>
                </table>
              </div>
              {saved && <p className="notice good"><b>✓ Nomes salvos.</b> Já valem no painel e nos próximos relatórios.</p>}
              <div className="actions start"><button type="button" className="primary" disabled={busy} onClick={save}>{busy ? "Salvando..." : "Salvar nomes"}</button></div>
            </>
          )}
        </>
      )}
    </section>
  );
}

function RemovedPanels({ doc, busy, onRestore }) {
  const [open, setOpen] = useState(false);
  const items = doc.paineis_removidos || [];
  if (!items.length) return null;
  return (
    <section className="card stack removed-panels">
      <div className="executive-head">
        <div><h2>Painéis removidos ({items.length})</h2><p className="muted small">Não aparecem no painel nem nos relatórios. Restaure os que fizerem falta.</p></div>
        <button type="button" data-testid="removidos-abrir" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Recolher" : "Ver removidos"}</button>
      </div>
      {open && (
        <ul className="crossing-list">
          {items.map((item) => (
            <li key={item.id}>
              <span>{item.titulo}<span className="muted small"> · removido em {fmtDate(item.removido_em)}{item.motivo ? ` · ${item.motivo}` : ""}</span></span>
              <button type="button" data-testid="removidos-restaurar" disabled={busy} onClick={() => onRestore(item)}>Restaurar</button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

const relevanceLabel = (score) => (score >= 70 ? "Alta" : score >= 40 ? "Média" : "Baixa");
const CLASS_NAMES = { metrica: "Número", dimensao: "Categoria", temporal: "Data", identificador: "Código", texto: "Texto livre", booleano: "Sim ou não", protegida: "Protegida", estrutural: "Estrutura" };
const isNumericColumn = (c) => c.estatisticas?.media !== undefined && c.estatisticas?.media !== null && c.classe !== "identificador";
const isDateColumn = (c) => c.classe === "temporal" && /^(DATE|TIMESTAMP)/.test(c.tipo);

function columnSummary(c, rows) {
  const s = c.estatisticas || {};
  if (c.classe === "protegida") return "Valores protegidos";
  if (isNumericColumn(c)) return `mín. ${fmt(s.min)} · mediana ${fmt(s.mediana)} · máx. ${fmt(s.max)}`;
  if (c.classe === "temporal" && s.min) return `${String(s.min).slice(0, 10)} a ${String(s.max).slice(0, 10)}`;
  if (c.classe === "identificador") return `${fmt(c.distintos)} códigos diferentes`;
  const filled = rows - c.nulos;
  const top = (c.mais_frequentes || []).slice(0, 3).map((item) => `${item.valor} (${fmt(Math.round((1000 * item.contagem) / (filled || 1)) / 10)}%)`);
  return top.length ? `Mais comuns: ${top.join(", ")}` : "–";
}

function possibilities(columns, business) {
  const has = (test) => columns.some(test);
  const list = [];
  if (has(isDateColumn)) list.push("Evolução no tempo e meses atípicos");
  if (has((c) => c.classe === "dimensao")) list.push("Comparação entre grupos e participação no total");
  if (has(isNumericColumn)) list.push("Distribuição, médias e relação entre medidas");
  if (has((c) => c.classe === "dimensao") && has(isNumericColumn)) list.push("Peso de cada fator, descontando os demais");
  if (has((c) => c.classe === "identificador") && has(isDateColumn)) list.push("Retorno e permanência de clientes ou fornecedores");
  if (business?.papeis?.valor) list.push("Indicadores de vendas, ticket e concentração");
  if (business?.papeis?.data_prometida) list.push("Prazo, atraso e impacto na satisfação");
  if (business?.papeis?.valor && (business?.papeis?.produto || business?.papeis?.categoria)) list.push("Curva ABC: os itens que concentram o faturamento");
  if (business?.papeis?.cliente && business?.papeis?.pedido) list.push("Segmentos de clientes por recência, frequência e valor");
  if (business?.papeis?.valor && business?.periodo?.meses >= 6) list.push("Comparação com o período anterior e projeção de 3 meses");
  if (business?.papeis?.comentario) list.push("Temas citados nos comentários, com as palavras que você escolher");
  return list;
}

function DataSummary({ doc }) {
  const [open, setOpen] = useState(true);
  const profile = doc.resultado.perfil;
  const labels = doc.rotulos || {};
  const log = doc.higienizacao_registro || {};
  const removed = (log.colunas || []).filter((c) => !c.final).length;
  const period = doc.negocio?.periodo;
  const counts = Object.entries(profile.classes || {}).map(([key, value]) => `${value} ${CLASS_NAMES[key]?.toLowerCase() || key}`).join(" · ");
  return (
    <section className="card stack data-summary">
      <div className="executive-head">
        <div><h2>Conheça a base</h2><p className="muted small">Dados já protegidos e higienizados, prontos para a análise.</p></div>
        <button type="button" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? "Recolher" : "Ver colunas"}</button>
      </div>
      <div className="summary-stats">
        <div><span>Linhas</span><strong>{fmt(profile.linhas)}</strong></div>
        <div><span>Colunas</span><strong>{fmt(profile.colunas)}</strong>{removed > 0 && <small>{removed} vazias removidas</small>}</div>
        <div><span>Período</span><strong>{period ? period.rotulo : "–"}</strong>{period && <small>{period.meses} meses completos</small>}</div>
        <div><span>Ajustes da limpeza</span><strong>{fmt(log.valores_ajustados || 0)}</strong><small>{fmt(log.colunas_convertidas || 0)} colunas convertidas</small></div>
      </div>
      <p className="muted small">{counts}</p>
      <div><b>O que dá para analisar:</b><ul className="possibilities">{possibilities(profile.detalhe_colunas, doc.negocio).map((line) => <li key={line}>{line}</li>)}</ul></div>
      {open && (
        <div className="table-wrap tall">
          <table>
            <thead><tr><th>Coluna</th><th>Tipo</th><th className="num">Preenchida</th><th className="num">Valores diferentes</th><th>Resumo</th></tr></thead>
            <tbody>
              {profile.detalhe_colunas.map((c) => (
                <tr key={c.nome}>
                  <td title={c.nome}>{labels[c.nome] || c.nome}</td><td>{CLASS_NAMES[c.classe] || c.classe}</td>
                  <td className="num">{fmt(Math.round((1 - c.taxa_nulos) * 1000) / 10)}%</td><td className="num">{fmt(c.distintos)}</td>
                  <td className="muted">{columnSummary(c, profile.linhas)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

const PREP_TYPES = { numero: "Número", inteiro: "Número inteiro", texto: "Texto", data: "Data", data_hora: "Data e hora" };
const DATE_FORMATS = ["dd/mm/aaaa", "aaaa-mm-dd", "mm/dd/aaaa", "dd-mm-aaaa", "dd/mm/aaaa hh:mm", "aaaa-mm-dd hh:mm:ss", "aaaammdd"];
const PREP_FUNCTIONS = "abs, arredondar(x, casas), raiz, ln, log10, minimo, maximo, se_vazio(x, troca), se(condição, sim, não), dias_entre(início, fim), meses_entre, ano, mes, dia_semana, maiusculas, juntar";

// Preparacao feita pelo analista: corrigir tipos, remover duplicatas por regra e criar colunas por formula.
function Preparation({ doc, busy, onClose, onSave }) {
  const labels = doc.rotulos || {};
  const current = doc.preparo || {};
  const calculated = new Set((current.calculadas || []).map((item) => item.nome));
  const columns = doc.resultado.perfil.detalhe_colunas.filter((c) => c.classe !== "protegida" && !calculated.has(c.nome));
  const [types, setTypes] = useState(Object.entries(current.tipos || {}).map(([coluna, spec]) => ({ coluna, ...spec })));
  const [dedup, setDedup] = useState(current.duplicatas || null);
  const [formulas, setFormulas] = useState(current.calculadas || []);
  const [reason, setReason] = useState("");
  const name = (c) => labels[c.nome] || c.nome;
  const save = async () => {
    const preparo = {
      tipos: Object.fromEntries(types.filter((item) => item.coluna).map((item) => [item.coluna, { tipo: item.tipo, formato: item.formato || null }])),
      duplicatas: dedup && dedup.chaves?.length ? dedup : null,
      calculadas: formulas.filter((item) => item.nome && item.formula),
    };
    if (await onSave(preparo, reason)) onClose();
  };
  return (
    <section className="card stack" data-testid="preparar">
      <div className="actions"><h2 className="grow">Preparar dados</h2><button type="button" data-testid="preparar-fechar" onClick={onClose}>Fechar</button></div>
      <p className="muted small">Aplicado depois da proteção e da limpeza automática, sempre na mesma ordem: tipos, duplicatas e colunas calculadas. O arquivo original não muda; tudo fica registrado no relatório e no dossiê.</p>
      <fieldset className="id-group"><legend>1. Corrigir o tipo de uma coluna</legend>
        {types.map((item, index) => (
          <div className="grid-form" key={index}>
            <label>Coluna<select value={item.coluna} onChange={(e) => setTypes(types.map((t, i) => (i === index ? { ...t, coluna: e.target.value } : t)))}><option value="">Selecione</option>{columns.map((c) => <option key={c.nome} value={c.nome}>{name(c)}</option>)}</select></label>
            <label>Tratar como<select value={item.tipo} onChange={(e) => setTypes(types.map((t, i) => (i === index ? { ...t, tipo: e.target.value } : t)))}>{Object.entries(PREP_TYPES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
            {["data", "data_hora"].includes(item.tipo) && <label>Formato<select value={item.formato || ""} onChange={(e) => setTypes(types.map((t, i) => (i === index ? { ...t, formato: e.target.value || null } : t)))}><option value="">Automático</option>{DATE_FORMATS.map((f) => <option key={f}>{f}</option>)}</select></label>}
            <button type="button" className="link" onClick={() => setTypes(types.filter((_, i) => i !== index))}>Remover</button>
          </div>
        ))}
        <button type="button" onClick={() => setTypes([...types, { coluna: "", tipo: "numero" }])}>+ Corrigir uma coluna</button>
        <p className="muted small">Números aceitam 1.234,56 e 1234.56. O que não puder ser convertido fica vazio e é contado.</p>
      </fieldset>
      <fieldset className="id-group"><legend>2. Remover duplicatas por regra</legend>
        {dedup ? (
          <div className="stack">
            <label>Um registro é o mesmo quando estas colunas são iguais
              <select multiple size={Math.min(6, columns.length)} value={dedup.chaves || []} onChange={(e) => setDedup({ ...dedup, chaves: [...e.target.selectedOptions].map((o) => o.value) })}>{columns.map((c) => <option key={c.nome} value={c.nome}>{name(c)}</option>)}</select>
            </label>
            <div className="grid-form">
              <label>Ordenar por (opcional)<select value={dedup.ordem || ""} onChange={(e) => setDedup({ ...dedup, ordem: e.target.value || null })}><option value="">Sem ordem (desempate fixo pelo conteúdo)</option>{columns.map((c) => <option key={c.nome} value={c.nome}>{name(c)}</option>)}</select></label>
              <label>Manter<select value={dedup.manter} onChange={(e) => setDedup({ ...dedup, manter: e.target.value })}><option value="primeiro">O primeiro (menor valor da ordem)</option><option value="ultimo">O último (maior valor, como a data mais recente)</option></select></label>
            </div>
            <button type="button" className="link" onClick={() => setDedup(null)}>Não remover duplicatas</button>
          </div>
        ) : <button type="button" onClick={() => setDedup({ chaves: [], manter: "ultimo", ordem: null })}>+ Definir regra de duplicatas</button>}
      </fieldset>
      <fieldset className="id-group"><legend>3. Colunas calculadas</legend>
        {formulas.map((item, index) => (
          <div className="grid-form" key={index}>
            <label>Nome da coluna<input data-testid="preparar-calculada-nome" value={item.nome} maxLength={60} onChange={(e) => setFormulas(formulas.map((f, i) => (i === index ? { ...f, nome: e.target.value } : f)))} /></label>
            <label className="join-wide">Fórmula<input data-testid="preparar-calculada-formula" value={item.formula} maxLength={300} placeholder="Ex.: receita - custo   ou   dias_entre(data_pedido, data_entrega)" onChange={(e) => setFormulas(formulas.map((f, i) => (i === index ? { ...f, formula: e.target.value } : f)))} /></label>
            <button type="button" className="link" onClick={() => setFormulas(formulas.filter((_, i) => i !== index))}>Remover</button>
          </div>
        ))}
        <button type="button" data-testid="preparar-nova-calculada" disabled={formulas.length >= 20} onClick={() => setFormulas([...formulas, { nome: "", formula: "" }])}>+ Nova coluna calculada</button>
        <p className="muted small">Use os nomes das colunas (ou [Nome com espaço]), números, + - * /, parênteses, comparações (&gt;, &lt;, =, &lt;&gt;) e as funções: {PREP_FUNCTIONS}. Divisão por zero fica vazia. Colunas disponíveis: {columns.slice(0, 40).map((c) => c.nome).join(", ")}{columns.length > 40 ? "…" : ""}.</p>
      </fieldset>
      <label>Justificativa (vai para o relatório)<input data-testid="preparar-justificativa" value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} /></label>
      <div className="actions"><button type="button" className="primary" data-testid="preparar-aplicar" disabled={busy} onClick={save}>{busy ? "Aplicando..." : "Aplicar e refazer a análise"}</button></div>
    </section>
  );
}

const UPDATE_STATES = { virou: "Mudou a conclusão", mudou: "Números mudaram", falhou: "Não foi possível refazer", igual: "Igual" };

// Atualizacao do mes: troca o arquivo (ou rele a mesma fonte), refaz as perguntas salvas e mostra o que mudou.
function GuidedUpdate({ id, doc, onClose, onDone }) {
  const isFile = doc.fonte?.tipo === "arquivo";
  const [mode, setMode] = useState("mesma");
  const [picked, setPicked] = useState([]);
  const [check, setCheck] = useState(null);
  const { busy, error, run } = useAction();
  const result = doc.atualizacao_guiada;
  const fonte = mode === "trocar" && picked.length ? { tipo: "arquivo", caminho: picked[0], arquivos: picked.length > 1 ? picked : [], aba: doc.fonte?.aba || null, linhas_ignoradas: doc.fonte?.linhas_ignoradas || 0 } : null;
  const verify = () => run(async () => setCheck(await api.post(`/api/analises/${id}/atualizacao/conferir`, { fonte })));
  const start = () => run(async () => { onDone(await api.post(`/api/analises/${id}/atualizacao`, { fonte, confirmado: !!check?.faltando?.length })); setCheck(null); setPicked([]); });
  return (
    <section className="card stack" data-testid="atualizar">
      <div className="actions"><h2 className="grow">Atualizar com dados novos</h2><button type="button" data-testid="atualizar-fechar" onClick={onClose}>Fechar</button></div>
      <p className="muted small">Relê os dados, refaz as {Math.min((doc.investigacoes || []).length, 40)} perguntas salvas mais recentes com a mesma configuração e mostra, de uma vez, o que mudou. Painéis e alertas também são atualizados.</p>
      {isFile && (
        <div className="actions start">
          <label className="check"><input type="radio" checked={mode === "mesma"} onChange={() => setMode("mesma")} />Reler o mesmo arquivo (já atualizado)</label>
          <label className="check"><input type="radio" checked={mode === "trocar"} onChange={() => setMode("trocar")} />Trocar pelo arquivo do novo período</label>
        </div>
      )}
      {mode === "trocar" && <FileBrowser selected={picked} onSelect={(list) => { setPicked(list); setCheck(null); }} />}
      {check && (
        <div className={`notice ${check.faltando.length ? "warning" : "good"}`}>
          Arquivo novo: {fmt(check.linhas)} linhas e {fmt(check.colunas)} colunas.
          {check.faltando.length ? <> Faltam {check.faltando.length} coluna(s) da análise: {check.faltando.slice(0, 8).join(", ")}. Perguntas que usam essas colunas não poderão ser refeitas.</> : " Tem todas as colunas da análise."}
          {!!check.novas.length && <> Colunas novas (não usadas ainda): {check.novas.slice(0, 8).join(", ")}.</>}
        </div>
      )}
      <Notice error={error} />
      <div className="actions">
        {mode === "trocar" && <button type="button" disabled={busy || !picked.length} onClick={verify}>Conferir colunas</button>}
        <button type="button" className="primary" data-testid="atualizar-executar" disabled={busy || (mode === "trocar" && !check)} onClick={start}>{busy ? "Atualizando..." : check?.faltando?.length ? "Atualizar mesmo assim" : "Atualizar e comparar"}</button>
      </div>
      {result && (
        <div className="stack">
          <h3 data-testid="atualizar-resultado">Última atualização: {fmtDate(result.quando)}</h3>
          <p className="muted small">Dados da versão {result.versao_antes} para a {result.versao_depois}: {fmt(result.linhas_antes)} → {fmt(result.linhas_depois)} registros{result.trocou_arquivo ? ", com arquivo novo" : ""}. {result.resumo.virou} mudaram a conclusão, {result.resumo.mudou} mudaram os números, {result.resumo.igual} ficaram iguais{result.resumo.falhou ? `, ${result.resumo.falhou} não puderam ser refeitas` : ""}.{result.alertas ? ` ${result.alertas} alerta(s) nos painéis.` : ""}</p>
          {!!(result.correcoes?.sem_efeito?.length || result.correcoes?.com_erro?.length) && (
            <div className="notice warning"><b>Correções que precisam de atenção nos dados novos:</b><ul>
              {result.correcoes.com_erro.map((line) => <li key={line}>Não aplicada: {line}</li>)}
              {result.correcoes.sem_efeito.map((line) => <li key={line}>Sem efeito (o problema pode ter sido corrigido na origem): {line}</li>)}
            </ul>Revise em Corrigir dados.</div>
          )}
          <div className="table-wrap"><table>
            <thead><tr><th>Pergunta</th><th>Situação</th><th>Antes</th><th>Agora</th></tr></thead>
            <tbody>{result.perguntas.map((item) => (
              <tr key={item.id} data-testid="atualizar-pergunta" className={item.situacao === "virou" ? "row-warning" : ""}>
                <td>{item.pergunta}</td><td><b>{UPDATE_STATES[item.situacao]}</b>{item.motivo ? `: ${item.motivo}` : ""}</td>
                <td className="small">{item.antes?.resposta}</td><td className="small">{item.depois?.resposta || "–"}</td>
              </tr>
            ))}</tbody>
          </table></div>
        </div>
      )}
    </section>
  );
}

const RULE_KINDS = { trocar: "Trocar valores de uma coluna", definir: "Definir um valor quando uma condição vale", registro: "Corrigir um registro pela chave", excluir: "Excluir registros" };
const RULE_OPS = { "=": "igual a", "<>": "diferente de", ">": "maior que", "<": "menor que", ">=": "maior ou igual a", "<=": "menor ou igual a", contem: "contém", vazio: "está vazio", preenchido: "está preenchido" };
const newRuleId = () => Math.random().toString(36).slice(2, 12);

const blankRule = (tipo) => ({
  id: newRuleId(), tipo, ativa: true, nota: "",
  ...(tipo === "trocar" ? { coluna: "", pares: [{ de: "", para: "" }] } : {}),
  ...(tipo === "definir" ? { coluna: "", valor: "", condicoes: [{ coluna: "", op: "=", valor: "" }] } : {}),
  ...(tipo === "registro" ? { coluna: "", valor: "", chave: [{ coluna: "", valor: "" }] } : {}),
  ...(tipo === "excluir" ? { condicoes: [{ coluna: "", op: "=", valor: "" }] } : {}),
});

// Linhas coladas do Excel: valor atual e valor novo separados por tabulacao (ou ponto e virgula).
const parsePairs = (text) => text.split(/\r?\n/).map((line) => line.split(line.includes("\t") ? "\t" : ";")).filter((cells) => cells[0]?.trim()).map((cells) => ({ de: cells[0].trim(), para: (cells[1] || "").trim() }));

function ColumnSelect({ columns, value, onChange, label = "Coluna", name }) {
  return <label>{label}<select value={value || ""} onChange={(e) => onChange(e.target.value)}><option value="">Selecione</option>{columns.map((c) => <option key={c.nome} value={c.nome}>{name(c)}</option>)}</select></label>;
}

function ConditionsEditor({ items, columns, name, onChange }) {
  const set = (index, changes) => onChange(items.map((item, i) => (i === index ? { ...item, ...changes } : item)));
  return (
    <div className="stack">
      {items.map((item, index) => (
        <div className="grid-form" key={index}>
          <ColumnSelect columns={columns} name={name} value={item.coluna} onChange={(coluna) => set(index, { coluna })} label={index ? "E também a coluna" : "Quando a coluna"} />
          <label>Condição<select value={item.op} onChange={(e) => set(index, { op: e.target.value })}>{Object.entries(RULE_OPS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
          {!["vazio", "preenchido"].includes(item.op) && <label>Valor<input value={item.valor ?? ""} maxLength={500} onChange={(e) => set(index, { valor: e.target.value })} /></label>}
          {items.length > 1 && <button type="button" className="link" onClick={() => onChange(items.filter((_, i) => i !== index))}>Remover condição</button>}
        </div>
      ))}
      {items.length < 6 && <button type="button" onClick={() => onChange([...items, { coluna: "", op: "=", valor: "" }])}>+ Condição</button>}
    </div>
  );
}

function PairsEditor({ id, rule, onChange }) {
  const [paste, setPaste] = useState("");
  const [search, setSearch] = useState("");
  const [values, setValues] = useState(null);
  const { busy, error, run } = useAction();
  const pairs = rule.pares || [];
  const set = (index, changes) => onChange(pairs.map((item, i) => (i === index ? { ...item, ...changes } : item)));
  const load = () => run(async () => setValues(await api.post(`/api/analises/${id}/valores-coluna`, { coluna: rule.coluna, busca: search || null })));
  const used = new Set(pairs.map((pair) => pair.de));
  return (
    <div className="stack">
      <div className="table-wrap"><table>
        <thead><tr><th>Valor atual</th><th>Trocar por (vazio = deixar em branco)</th><th /></tr></thead>
        <tbody>{pairs.map((pair, index) => (
          <tr key={index}>
            <td><input value={pair.de} maxLength={500} onChange={(e) => set(index, { de: e.target.value })} /></td>
            <td><input value={pair.para ?? ""} maxLength={500} onChange={(e) => set(index, { para: e.target.value })} /></td>
            <td><button type="button" className="link" onClick={() => onChange(pairs.filter((_, i) => i !== index))}>Remover</button></td>
          </tr>
        ))}</tbody>
      </table></div>
      <div className="actions start">
        <button type="button" onClick={() => onChange([...pairs, { de: "", para: "" }])}>+ Par de valores</button>
        <input placeholder="Buscar valores da coluna" value={search} maxLength={100} onChange={(e) => setSearch(e.target.value)} />
        <button type="button" disabled={busy || !rule.coluna} onClick={load}>{busy ? "Buscando..." : "Ver valores da coluna"}</button>
      </div>
      <Notice error={error} />
      {values && (
        <div className="table-wrap">
          <p className="muted small">{fmt(values.distintos)} valores diferentes{values.distintos > values.valores.length ? `; mostrando os ${values.valores.length} mais frequentes` : ""}. Clique para trocar.</p>
          <table><tbody>{values.valores.map((item) => (
            <tr key={String(item.valor)}><td>{item.valor === null ? <i>vazio</i> : item.valor}</td><td className="num">{fmt(item.registros)}</td>
              <td>{item.valor !== null && !used.has(item.valor) && <button type="button" className="link" onClick={() => onChange([...pairs.filter((p) => p.de), { de: item.valor, para: "" }])}>Trocar este</button>}</td></tr>
          ))}</tbody></table>
        </div>
      )}
      <label>Colar do Excel (duas colunas: valor atual e valor novo)<textarea rows={3} value={paste} onChange={(e) => setPaste(e.target.value)} /></label>
      <div className="actions start"><button type="button" disabled={!paste.trim()} onClick={() => { onChange([...pairs.filter((p) => p.de), ...parsePairs(paste)].slice(0, 5000)); setPaste(""); }}>Acrescentar os pares colados</button></div>
    </div>
  );
}

function RuleEditor({ id, rule, index, total, columns, editable, name, result, onChange, onMove, onRemove }) {
  const set = (changes) => onChange({ ...rule, ...changes });
  return (
    <fieldset className="id-group">
      <legend>{index + 1}. {RULE_KINDS[rule.tipo]}</legend>
      <div className="actions start">
        <label className="check"><input type="checkbox" checked={rule.ativa !== false} onChange={(e) => set({ ativa: e.target.checked })} />Ativa</label>
        <button type="button" className="link" disabled={!index} onClick={() => onMove(-1)}>Subir</button>
        <button type="button" className="link" disabled={index === total - 1} onClick={() => onMove(1)}>Descer</button>
        <button type="button" className="link" onClick={onRemove}>Remover regra</button>
        {result && <span className={`tag ${result.erro ? "critical" : result.afetados ? "good" : "warning"}`}>{!result.ativa ? "Inativa" : result.erro ? `Não aplicada: ${result.erro}` : result.afetados ? `${fmt(result.afetados)} registro(s) na última aplicação` : "Sem efeito na última aplicação"}</span>}
      </div>
      {rule.tipo === "trocar" && (
        <>
          <div className="grid-form"><ColumnSelect columns={editable} name={name} value={rule.coluna} onChange={(coluna) => set({ coluna })} /></div>
          <PairsEditor id={id} rule={rule} onChange={(pares) => set({ pares })} />
        </>
      )}
      {["definir", "registro"].includes(rule.tipo) && (
        <div className="grid-form">
          <ColumnSelect columns={editable} name={name} value={rule.coluna} onChange={(coluna) => set({ coluna })} label="Coluna a corrigir" />
          <label>Novo valor (vazio = deixar em branco)<input value={rule.valor ?? ""} maxLength={500} onChange={(e) => set({ valor: e.target.value })} /></label>
        </div>
      )}
      {["definir", "excluir"].includes(rule.tipo) && <ConditionsEditor items={rule.condicoes} columns={columns} name={name} onChange={(condicoes) => set({ condicoes })} />}
      {rule.tipo === "registro" && (
        <div className="stack">
          {rule.chave.map((key, keyIndex) => (
            <div className="grid-form" key={keyIndex}>
              <ColumnSelect columns={columns} name={name} value={key.coluna} label={keyIndex ? "E a coluna" : "Registro em que a coluna"} onChange={(coluna) => set({ chave: rule.chave.map((k, i) => (i === keyIndex ? { ...k, coluna } : k)) })} />
              <label>É igual a<input value={key.valor ?? ""} maxLength={500} onChange={(e) => set({ chave: rule.chave.map((k, i) => (i === keyIndex ? { ...k, valor: e.target.value } : k)) })} /></label>
            </div>
          ))}
          {rule.chave.length < 6 && <button type="button" onClick={() => set({ chave: [...rule.chave, { coluna: "", valor: "" }] })}>+ Coluna na chave</button>}
          <p className="muted small">A chave acha o registro pelo conteúdo (número do pedido, por exemplo), e não pela posição da linha. Se a chave achar mais de um registro, a regra não é aplicada.</p>
        </div>
      )}
      <label>Nota (opcional, fica só no cofre)<input value={rule.nota || ""} maxLength={200} onChange={(e) => set({ nota: e.target.value })} /></label>
    </fieldset>
  );
}

// Correcoes do analista: regras guardadas no cofre e uma tela para navegar pelos registros. A base nao sai do programa.
function Corrections({ id, doc, busy, onClose, onSave }) {
  const labels = doc.rotulos || {};
  const name = (c) => labels[c.nome] || c.nome;
  const columns = doc.resultado.perfil.detalhe_colunas;
  const editable = columns.filter((c) => c.classe !== "protegida");
  const [tab, setTab] = useState("navegar");
  const [rules, setRules] = useState(doc.correcoes || []);
  const [reason, setReason] = useState("");
  const [filters, setFilters] = useState([]);
  const [order, setOrder] = useState(null);
  const [page, setPage] = useState(0);
  const [data, setData] = useState(null);
  const [cell, setCell] = useState(null);
  const [notice, setNotice] = useState("");
  const { busy: loading, error, run } = useAction();
  const results = Object.fromEntries((doc.higienizacao_registro?.correcoes?.regras || []).map((item) => [item.id, item]));
  const changed = JSON.stringify(rules) !== JSON.stringify(doc.correcoes || []);
  const load = (nextPage = page, nextOrder = order, list = filters) => run(async () => {
    const valid = list.filter((f) => f.coluna && (["vazio", "preenchido"].includes(f.op) || f.valor !== ""));
    setData(await api.post(`/api/analises/${id}/registros`, { filtros: valid, ordem: nextOrder, pagina: nextPage }));
    setPage(nextPage);
  });
  useEffect(() => { load(0); }, [doc.resultado?.fonte_hash]); // eslint-disable-line react-hooks/exhaustive-deps
  const sortBy = (coluna) => {
    const next = order?.coluna === coluna ? (order.desc ? null : { coluna, desc: true }) : { coluna, desc: false };
    setOrder(next);
    load(0, next);
  };
  const addRule = (rule) => { setRules([...rules, rule]); setNotice("Regra acrescentada. Confira na aba Regras e clique em Aplicar."); setCell(null); };
  const fixCell = (scope) => {
    const row = data.linhas[cell.linha];
    const names = data.colunas.map((c) => c.nome);
    if (scope === "registro") {
      addRule({ ...blankRule("registro"), coluna: cell.coluna, valor: cell.novo, chave: [{ coluna: data.chaves[0], valor: row[names.indexOf(data.chaves[0])] }] });
    } else {
      addRule({ ...blankRule("trocar"), coluna: cell.coluna, pares: [{ de: cell.atual, para: cell.novo }] });
    }
  };
  const move = (index, step) => {
    const next = [...rules];
    [next[index], next[index + step]] = [next[index + step], next[index]];
    setRules(next);
  };
  const apply = async () => { if (await onSave(rules, reason)) { setReason(""); setNotice(""); } };
  const last = doc.higienizacao_registro?.correcoes;
  const columnInfo = data ? Object.fromEntries(data.colunas.map((c) => [c.nome, c])) : {};
  return (
    <section className="card stack" data-testid="corrigir">
      <div className="actions"><h2 className="grow">Corrigir dados</h2><button type="button" data-testid="corrigir-fechar" onClick={onClose}>Fechar</button></div>
      <p className="muted small">Para problemas que só quem conhece o negócio enxerga. Cada correção vira uma regra guardada no cofre e é refeita sozinha a cada atualização, sobre a base já protegida, limpa e preparada. O arquivo original não muda e a base não sai do programa. O dossiê mostra o que cada regra faz e quantos registros alcançou.</p>
      <div className="tabs" role="tablist">
        <button type="button" data-testid="corrigir-aba-navegar" aria-current={tab === "navegar" ? "page" : undefined} onClick={() => setTab("navegar")}>Navegar pelos registros</button>
        <button type="button" data-testid="corrigir-aba-regras" aria-current={tab === "regras" ? "page" : undefined} onClick={() => setTab("regras")}>Regras ({rules.length}){changed ? " · não aplicadas" : ""}</button>
      </div>
      {notice && <p className="notice good">{notice}</p>}
      {last && !changed && <p className="muted small" data-testid="corrigir-ultima-aplicacao">Última aplicação: {fmt(last.valores_alterados)} valores alterados · {fmt(last.linhas_excluidas)} registros excluídos{last.sem_efeito ? ` · ${fmt(last.sem_efeito)} regra(s) sem efeito` : ""}{last.com_erro ? ` · ${fmt(last.com_erro)} não aplicada(s)` : ""}.</p>}
      {tab === "navegar" && (
        <div className="stack">
          <ConditionsEditor items={filters.length ? filters : [{ coluna: "", op: "=", valor: "" }]} columns={columns} name={name} onChange={setFilters} />
          <div className="actions start">
            <button type="button" className="primary" disabled={loading} onClick={() => load(0)}>{loading ? "Buscando..." : "Filtrar"}</button>
            <button type="button" disabled={loading} onClick={() => { setFilters([]); load(0, order, []); }}>Limpar filtros</button>
          </div>
          <Notice error={error} />
          {data && (
            <>
              <p className="muted small">{fmt(data.total)} registro(s){data.total ? `; mostrando ${fmt(data.pagina * data.por_pagina + 1)} a ${fmt(Math.min(data.total, (data.pagina + 1) * data.por_pagina))}` : ""}. Clique no título para ordenar e numa célula para corrigir.{data.chaves.length ? ` Chave de registro: ${data.chaves.map((key) => labels[key] || key).join(", ")}.` : " A base não tem uma coluna que identifique cada registro sozinha; a correção vale para todos os registros com o mesmo valor."}</p>
              <div className="table-wrap tall"><table>
                <thead><tr>{data.colunas.map((c) => <th key={c.nome}><button type="button" className="link" onClick={() => sortBy(c.nome)}>{labels[c.nome] || c.nome}{order?.coluna === c.nome ? (order.desc ? " ↓" : " ↑") : ""}</button></th>)}</tr></thead>
                <tbody>{data.linhas.map((row, rowIndex) => (
                  <tr key={rowIndex}>{row.map((value, colIndex) => {
                    const column = data.colunas[colIndex];
                    return <td key={colIndex} data-testid={column.protegida ? "corrigir-celula-protegida" : "corrigir-celula"} className={column.protegida ? "muted" : "clickable"} title={column.protegida ? "Coluna protegida: não pode ser corrigida" : "Corrigir este valor"}
                      onClick={() => !column.protegida && setCell({ linha: rowIndex, coluna: column.nome, atual: value, novo: value ?? "" })}>{value === null ? <i className="muted">vazio</i> : value}</td>;
                  })}</tr>
                ))}</tbody>
              </table></div>
              <div className="actions start">
                <button type="button" disabled={loading || !data.pagina} onClick={() => load(data.pagina - 1)}>Anterior</button>
                <button type="button" disabled={loading || (data.pagina + 1) * data.por_pagina >= data.total} onClick={() => load(data.pagina + 1)}>Próxima</button>
              </div>
            </>
          )}
          {cell && (
            <div className="notice stack">
              <b>Corrigir {labels[cell.coluna] || cell.coluna} ({columnInfo[cell.coluna]?.tipo})</b>
              <p className="small">Valor atual: {cell.atual === null ? <i>vazio</i> : <code>{cell.atual}</code>}</p>
              <label>Novo valor (vazio = deixar em branco; números como 1234.56 e datas como aaaa-mm-dd)<input autoFocus value={cell.novo} maxLength={500} onChange={(e) => setCell({ ...cell, novo: e.target.value })} /></label>
              <div className="actions start">
                {!!data.chaves.length && data.chaves[0] !== cell.coluna && <button type="button" className="primary" data-testid="corrigir-registro" onClick={() => fixCell("registro")}>Só neste registro</button>}
                {cell.atual !== null && <button type="button" data-testid="corrigir-todos" onClick={() => fixCell("trocar")}>Em todos os registros com este valor</button>}
                <button type="button" className="link" onClick={() => setCell(null)}>Cancelar</button>
              </div>
            </div>
          )}
        </div>
      )}
      {tab === "regras" && (
        <div className="stack">
          {!rules.length && <p className="muted">Nenhuma regra. Crie uma abaixo ou clique numa célula na aba Navegar.</p>}
          {rules.map((rule, index) => (
            <RuleEditor key={rule.id} id={id} rule={rule} index={index} total={rules.length} columns={columns} editable={editable} name={name} result={changed ? null : results[rule.id]}
              onChange={(next) => setRules(rules.map((r, i) => (i === index ? next : r)))} onMove={(step) => move(index, step)} onRemove={() => setRules(rules.filter((_, i) => i !== index))} />
          ))}
          <div className="actions start">{Object.entries(RULE_KINDS).map(([kind, label]) => <button type="button" key={kind} disabled={rules.length >= 200} onClick={() => setRules([...rules, blankRule(kind)])}>+ {label}</button>)}</div>
          <p className="muted small">As regras valem na ordem da lista. Use os valores como aparecem na aba Navegar. Números como 1234.56 e datas como aaaa-mm-dd. Colunas com dados pessoais protegidos não podem ser corrigidas.</p>
        </div>
      )}
      <label>Justificativa (vai para o relatório)<input data-testid="corrigir-justificativa" value={reason} maxLength={500} onChange={(e) => setReason(e.target.value)} /></label>
      <div className="actions"><button type="button" className="primary" data-testid="corrigir-aplicar" disabled={busy || !changed} onClick={apply}>{busy ? "Aplicando..." : "Aplicar e refazer a análise"}</button></div>
    </section>
  );
}

function PreparationLog({ log }) {
  const lines = [
    ...(log.tipos || []).map((item) => `${item.coluna} tratada como ${PREP_TYPES[item.tipo]?.toLowerCase() || item.tipo}: ${fmt(item.convertidos)} valores convertidos${item.falhas ? `, ${fmt(item.falhas)} não convertidos (vazios)` : ""}.`),
    ...(log.duplicatas ? [`Duplicatas por ${log.duplicatas.chaves.join(" + ")}: ${fmt(log.duplicatas.removidas)} de ${fmt(log.duplicatas.linhas_antes)} registros removidos, mantido o ${log.duplicatas.manter}${log.duplicatas.ordem ? ` por ${log.duplicatas.ordem}` : ""}.`] : []),
    ...(log.calculadas || []).map((item) => `Coluna calculada ${item.nome} = ${item.formula}${item.vazios ? ` (${fmt(item.vazios)} vazios)` : ""}.`),
  ];
  if (!lines.length) return null;
  return <div className="notice"><b>Preparação do analista:</b><ul>{lines.map((line) => <li key={line}>{line}</li>)}</ul></div>;
}

function CrossingForm({ id, doc, onAdded }) {
  const labels = doc.rotulos || {};
  const columns = doc.resultado.perfil.detalhe_colunas.filter((c) => c.classe !== "protegida" && c.distintos > 0);
  const numeric = columns.filter(isNumericColumn);
  // Codigos com milhares de valores, como numero da fatura, nao formam grupos legiveis.
  const groups = columns.filter((c) => !isNumericColumn(c) && !isDateColumn(c) && c.classe !== "identificador" && c.distintos >= 2 && c.distintos <= 500);
  const dates = columns.filter(isDateColumn);
  const [form, setForm] = useState({ funcao: "contagem", coluna: "", grupo: "", grupo2: "", data: "", percentual: true });
  const { busy, error, run } = useAction();
  const set = (change) => setForm((old) => ({ ...old, ...change }));
  const option = (c) => <option key={c.nome} value={c.nome}>{labels[c.nome] || c.nome}</option>;
  const needsColumn = form.funcao !== "contagem";
  const ready = (form.grupo || form.data) && (!needsColumn || form.coluna);
  const [added, setAdded] = useState("");
  const crossings = doc.paineis.filter((p) => p.id.startsWith("c_"));
  const submit = () => run(async () => {
    const spec = { medida: { funcao: form.funcao, coluna: needsColumn ? form.coluna : null }, grupo: form.grupo || null, grupo2: form.grupo2 || null, data: form.data || null, percentual: form.percentual };
    const before = new Set(crossings.map((p) => p.id));
    const updated = await api.post(`/api/analises/${id}/cruzamentos`, { spec });
    onAdded(updated);
    setAdded(updated.paineis.find((p) => p.id.startsWith("c_") && !before.has(p.id))?.titulo || "Cruzamento");
    set({ grupo: "", grupo2: "", data: "" });
  });
  // O analista pode montar quantos cruzamentos quiser e retirar os que nao servirem.
  const remove = (panelId) => run(async () => {
    onAdded(await api.put(`/api/analises/${id}/paineis`, { paineis: doc.paineis.filter((p) => p.id !== panelId) }));
    setAdded("");
  });
  const missing = !form.grupo && !form.data ? "Escolha Cruzar por ou Ao longo do tempo para montar o cruzamento." : needsColumn && !form.coluna ? "Escolha de qual coluna calcular." : "";
  return (
    <section className="card stack">
      <div><h2>Cruzamentos específicos</h2><p className="muted small">Monte cruzamentos que não aparecem nos pontos sugeridos. Adicione quantos quiser: cada um entra no painel junto com o foco escolhido.</p></div>
      <div className="grid-form">
        <label>O que medir<select value={form.funcao} onChange={(e) => set({ funcao: e.target.value })}><option value="contagem">Quantidade de registros</option><option value="soma">Soma</option><option value="media">Média</option><option value="mediana">Mediana</option></select></label>
        {needsColumn && <label>De qual coluna<select value={form.coluna} onChange={(e) => set({ coluna: e.target.value })}><option value="">Selecione</option>{numeric.map(option)}</select></label>}
        <label>Cruzar por<select value={form.grupo} onChange={(e) => set({ grupo: e.target.value })}><option value="">Nenhuma</option>{groups.map(option)}</select></label>
        <label>E também por (opcional)<select value={form.grupo2} disabled={!form.grupo || !!form.data} onChange={(e) => set({ grupo2: e.target.value })}><option value="">Nenhuma</option>{groups.filter((c) => c.nome !== form.grupo).map(option)}</select></label>
        <label>Ao longo do tempo (opcional)<select value={form.data} onChange={(e) => set({ data: e.target.value, grupo2: "" })}><option value="">Não</option>{dates.map(option)}</select></label>
      </div>
      {["contagem", "soma"].includes(form.funcao) && form.grupo && !form.data && <label className="check"><input type="checkbox" checked={form.percentual} onChange={(e) => set({ percentual: e.target.checked })} />Mostrar como % do total</label>}
      <Notice error={error} />
      {added && <p className="notice good"><b>✓ “{added}” adicionado.</b> Monte o próximo, se quiser.</p>}
      <div className="actions start"><button type="button" className="primary" disabled={busy || !ready} onClick={submit}>{busy ? "Montando..." : crossings.length ? "Adicionar outro cruzamento" : "Adicionar cruzamento"}</button>{missing && <span className="muted small">{missing}</span>}</div>
      {!!crossings.length && (
        <div><b>Cruzamentos adicionados ({crossings.length}):</b>
          <ul className="crossing-list">{crossings.map((p) => <li key={p.id}><span>{p.titulo}</span><button type="button" disabled={busy} onClick={() => remove(p.id)}>Remover</button></li>)}</ul>
        </div>
      )}
    </section>
  );
}

function FocusPicker({ id, onDone }) {
  const [doc, setDoc] = useState(null);
  const [selected, setSelected] = useState([]);
  const { busy, error, run } = useAction();
  useEffect(() => {
    run(async () => {
      const loaded = await api.get(`/api/analises/${id}`);
      setDoc(loaded);
      setSelected(loaded.focos_escolhidos || []);
    });
  }, [id, run]);
  if (!doc) return <div className="page narrow"><Notice error={error} /><p className="muted">Carregando...</p></div>;
  const wanted = keywords(doc.objetivo);
  const related = (item) => wanted.length > 0 && keywords(`${item.titulo} ${item.por_que}`).some((word) => wanted.includes(word));
  const items = [...(doc.focos || [])].sort((x, y) => Number(related(y)) - Number(related(x)));
  const toggle = (key) => setSelected((old) => (old.includes(key) ? old.filter((item) => item !== key) : [...old, key]));
  const apply = (ids) => run(async () => { await api.post(`/api/analises/${id}/foco`, { ids }); onDone(); });
  return (
    <div className="page narrow" data-testid="tela-foco">
      <header className="page-head">
        <div>
          <span className="step-label">Base limpa e organizada</span>
          <h1>Onde focar a análise?</h1>
          <p className="muted">Conheça a base, escolha os pontos relevantes para esta entrega e, se precisar, monte cruzamentos próprios.</p>
        </div>
      </header>
      {doc.objetivo && <p className="objective"><b>Pergunta do negócio:</b> {doc.objetivo}</p>}
      <DataSummary doc={doc} />
      <h2 className="section-title">Pontos sugeridos</h2>
      <p className="muted small">Ranqueados por regras estatísticas.</p>
      <Notice error={error} />
      {!items.length && <section className="card"><p>Nenhum padrão forte foi encontrado. Siga com o painel padrão ou crie consultas próprias.</p></section>}
      {!!items.length && <div className="actions start"><button onClick={() => setSelected(items.slice(0, 3).map((item) => item.id))}>Selecionar os 3 mais relevantes</button>{!!selected.length && <button onClick={() => setSelected([])}>Limpar seleção</button>}</div>}
      <div className="focus-list">
        {items.map((item) => (
          <label className={`focus-card ${selected.includes(item.id) ? "on" : ""}`} key={item.id}>
            <input type="checkbox" checked={selected.includes(item.id)} onChange={() => toggle(item.id)} />
            <span className="focus-body">
              <span className="focus-top"><span className="kind">{item.tipo_nome}</span>{related(item) && <span className="tag good">Ligado à sua pergunta</span>}<span className="score">Relevância {relevanceLabel(item.relevancia)} · {item.relevancia}<i><b style={{ width: `${item.relevancia}%` }} /></i></span></span>
              <strong>{item.titulo}</strong>
              <span className="why">{item.por_que}</span>
            </span>
          </label>
        ))}
      </div>
      <CrossingForm id={id} doc={doc} onAdded={setDoc} />
      <div className="actions sticky-actions">
        <button data-testid="foco-padrao" disabled={busy} onClick={() => apply([])}>Usar painel padrão</button>
        <button className="primary" data-testid="foco-montar" disabled={busy || !selected.length} onClick={() => apply(selected)}>{busy ? "Montando..." : `Montar painel com ${selected.length} ${selected.length === 1 ? "ponto" : "pontos"}`}</button>
      </div>
    </div>
  );
}

// Tempo sem uso da tela ate o cofre fechar sozinho. Pedidos automaticos de fundo nao contam.
function AutoLock() {
  const [prefs, setPrefs] = useState(null);
  useEffect(() => { api.get("/api/preferencias").then(setPrefs).catch(() => {}); }, []);
  if (!prefs) return null;
  const save = (minutes) => api.put("/api/preferencias", { preferencias: { bloqueio_minutos: minutes } }).then(setPrefs).catch(() => {});
  return (
    <p className="muted small auto-lock">
      <label>Fechar o cofre sozinho depois de
        <select value={prefs.bloqueio_minutos} onChange={(e) => save(Number(e.target.value))}>{prefs.opcoes_bloqueio.map((m) => <option key={m} value={m}>{m} min</option>)}</select>
        sem uso</label>. Ao voltar, basta digitar a senha: as análises continuam salvas.
    </p>
  );
}

function Home({ onOpen, onNew }) {
  const [items, setItems] = useState(null);
  const { error, run } = useAction();
  const load = useCallback(() => run(async () => setItems(await api.get("/api/analises"))), [run]);
  useEffect(() => { load(); }, [load]);
  const remove = (item) => {
    if (window.confirm(`Excluir a análise "${item.nome}"? Esta ação não pode ser desfeita.`)) run(async () => { await api.del(`/api/analises/${item.id}`); await load(); });
  };
  return (
    <div className="page">
      <header className="page-head"><h1>Análises</h1><button className="primary" data-testid="home-nova" onClick={onNew}>Nova análise</button></header>
      <Notice error={error} />
      <AutoLock />
      <VaultBackup />
      {items && !items.length && (
        <section className="card empty"><h2>Nenhuma análise ainda</h2><p className="muted">Conecte um arquivo ou banco de dados para gerar o primeiro painel.</p><button className="primary" data-testid="home-comecar" onClick={onNew}>Começar</button></section>
      )}
      <div className="list">
        {items?.map((item) => (
          <article className="card row" key={item.id}>
            <button className="grow plain" data-testid={`home-analise-${item.nome}`} onClick={() => onOpen(item.id)}><b>{item.nome}</b><span className="muted">{fmt(item.linhas)} registros · {item.fonte === "banco" ? "Banco de dados" : item.fonte === "cruzamento" ? "Arquivos cruzados" : "Arquivo"} · {fmtDate(item.atualizado_em)}</span></button>
            {item.precisa_senha && <span className="tag warning">● requer senha</span>}
            <button className="danger" onClick={() => remove(item)}>Excluir</button>
          </article>
        ))}
      </div>
    </div>
  );
}

function Identity({ onChange }) {
  const [theme, setTheme] = useState(null);
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  useEffect(() => { run(async () => setTheme(await api.get("/api/tema"))); }, [run]);
  const persist = (changes) => run(async () => {
    const next = await api.put("/api/tema", { alteracoes: changes });
    setTheme(next);
    setSaved(true);
    onChange?.(next);
  });
  const upload = (key) => async (event) => {
    const file = event.target.files?.[0];
    if (file) persist({ [key]: await fileToBase64(file) });
    event.target.value = "";
  };
  if (!theme) return <div className="page"><Notice error={error} /></div>;
  const field = (key, label) => <label>{label}<input value={theme[key] || ""} onChange={(e) => { setSaved(false); setTheme({ ...theme, [key]: e.target.value }); }} /></label>;
  return (
    <div className="page narrow">
      <header className="page-head"><h1>Identidade visual dos relatórios</h1></header>
      <section className="card stack">
        <h2>Referência visual</h2>
        <p className="muted">Envie uma imagem da marca para extrair as cores dos relatórios. O logo do cliente é informado na identificação da análise.</p>
        <div className="actions start">
          <label className="file-btn">Extrair cores de imagem<input type="file" accept="image/png,image/jpeg,image/webp" onChange={upload("referencia")} /></label>
          <label className="file-btn">{theme.modelo_docx ? "Trocar modelo Word" : "Enviar modelo Word (.docx)"}<input type="file" accept=".docx" onChange={upload("modelo_docx")} /></label>
          {theme.modelo_docx && <button onClick={() => persist({ modelo_docx: null })}>Remover modelo</button>}
        </div>
        <div className="preview" style={{ borderTopColor: theme.cor_primaria }}>
          <h3 style={{ color: theme.cor_primaria }}>{theme.titulo}</h3>
          <p style={{ color: theme.cor_secundaria }}>Exemplo de subtítulo do relatório</p>
        </div>
      </section>
      <section className="card stack">
        <h2>Textos e cores</h2>
        <div className="grid-form">
          {field("titulo", "Título")}{field("rodape", "Rodapé")}
          <label>Cor principal<input type="color" value={theme.cor_primaria} onChange={(e) => setTheme({ ...theme, cor_primaria: e.target.value })} /></label>
          <label>Cor secundária<input type="color" value={theme.cor_secundaria} onChange={(e) => setTheme({ ...theme, cor_secundaria: e.target.value })} /></label>
        </div>
        <Notice error={error} />
        <div className="actions">{saved && <span className="tag good">✓ Salvo</span>}<button className="primary" disabled={busy} onClick={() => persist({ titulo: theme.titulo, rodape: theme.rodape, cor_primaria: theme.cor_primaria, cor_secundaria: theme.cor_secundaria })}>Salvar</button></div>
      </section>
    </div>
  );
}

function ProgressBar() {
  const [state, setState] = useState(null);
  const [, tick] = useState(0);
  useEffect(() => onProgress(setState), []);
  useEffect(() => {
    if (!state) return undefined;
    const timer = setInterval(() => tick((value) => value + 1), 1000);
    return () => clearInterval(timer);
  }, [state]);
  if (!state) return null;
  const seconds = Math.max(0, Math.round((Date.now() - state.inicio) / 1000));
  const elapsed = seconds >= 60 ? `${Math.floor(seconds / 60)} min ${seconds % 60} s` : `${seconds} s`;
  return (
    <div className="progress-overlay" role="status" aria-live="polite">
      <div className="progress-card">
        <div className="progress-head"><b>{state.etapa}</b><span>{state.percentual}%</span></div>
        <div className="progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={state.percentual} aria-label="Progresso da tarefa">
          <i style={{ width: `${Math.max(2, state.percentual)}%` }} />
        </div>
        <p className="muted small">Em andamento há {elapsed}. O programa está trabalhando; bases grandes podem levar alguns minutos.</p>
      </div>
    </div>
  );
}

export default function App() {
  return <><AppContent /><ProgressBar /></>;
}

function AppContent() {
  const [status, setStatus] = useState(null);
  const [fatal, setFatal] = useState("");
  const [view, setView] = useState({ name: "home" });
  const [closed, setClosed] = useState(false);
  const [mode, setMode] = useState(() => { try { return localStorage.getItem("modo") || "auto"; } catch { return "auto"; } });
  const [level, setLevel] = useState("analista");
  const refresh = useCallback(() => api.get("/api/estado").then(setStatus).catch((e) => setFatal(e.message)), []);
  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    window.addEventListener("cofre-bloqueado", refresh);
    // A cada minuto confere se o cofre fechou por inatividade, para a tela nao ficar exposta.
    const timer = setInterval(() => { api.get("/api/estado").then((state) => { if (!state.desbloqueado) setStatus(state); }).catch(() => {}); }, 60000);
    return () => { window.removeEventListener("cofre-bloqueado", refresh); clearInterval(timer); };
  }, [refresh]);
  useEffect(() => { if (status?.desbloqueado) api.get("/api/preferencias").then((saved) => setLevel(saved.nivel)).catch(() => {}); }, [status?.desbloqueado]);
  useEffect(() => {
    // Avisa que a janela segue aberta. Ao fechar, o programa se encerra sozinho.
    const beat = () => { api.get("/api/presenca").catch(() => {}); };
    beat();
    const timer = setInterval(beat, 15000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (mode === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", mode);
    try { localStorage.setItem("modo", mode); } catch { /* preferencia opcional */ }
  }, [mode]);
  const quit = async () => {
    if (!window.confirm("Encerrar o Safe Analytics? A atualização automática será interrompida.")) return;
    await api.post("/api/encerrar").catch(() => {});
    setClosed(true);
  };
  if (closed) return <main className="unlock"><section className="card unlock-card"><div className="brand large"><Logo /></div><h1>Programa encerrado</h1><p className="muted">Aguarde esta janela fechar antes de remover o drive com segurança.</p></section></main>;
  if (fatal) return <main className="unlock"><section className="card unlock-card"><Notice error={fatal} /></section></main>;
  if (!status) return null;
  if (!status.desbloqueado) return <Unlock exists={status.cofre_existe} idle={status.bloqueado_por_inatividade} onDone={refresh} />;
  if (!status.identificado) return <IdentityStart onDone={refresh} />;
  const nav = [["home", "Análises"], ["identidade", "Identidade visual"], ...(level === "guiado" ? [] : [["auditoria", "Auditoria"]])];
  const changeLevel = (nivel) => { setLevel(nivel); api.put("/api/preferencias", { preferencias: { nivel } }).catch(() => {}); };
  return (
    <LevelContext.Provider value={level}>
    <div className={`shell nivel-${level}`}>
      <nav className="top">
        <button className="brand plain" onClick={() => setView({ name: "home" })}><Logo /></button>
        <div className="tabs">{nav.map(([name, label]) => <button key={name} data-testid={`nav-${name}`} aria-current={view.name === name ? "page" : undefined} onClick={() => setView({ name })}>{label}</button>)}<a className="nav-link" href="/tutorial.html" target="_blank" rel="noopener">Tutorial</a></div>
        <span className="grow" />
        <button onClick={() => setStatus((old) => ({ ...old, identificado: false }))}>Trocar cliente</button>
        <span className="local"><i />Somente neste computador</span>
        <select data-testid="nivel" aria-label="Nível de experiência" title="Guiado esconde detalhes técnicos. Avançado mostra todas as ferramentas." value={level} onChange={(e) => changeLevel(e.target.value)}>{LEVELS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
        <select aria-label="Tema" value={mode} onChange={(e) => setMode(e.target.value)}><option value="auto">Sistema</option><option value="light">Claro</option><option value="dark">Escuro</option></select>
        <button data-testid="bloquear" title="Fecha o cofre agora. As análises continuam salvas e voltam com a senha." onClick={() => api.post("/api/bloquear").then(refresh).catch(() => {})}>Bloquear</button>
        <button onClick={quit}>Encerrar</button>
      </nav>
      {view.name === "home" && <Home onOpen={(id) => setView({ name: "painel", id })} onNew={() => setView({ name: "nova" })} />}
      {view.name === "nova" && <NewAnalysis key={view.modelo || "nova"} modelId={view.modelo || ""} onCancel={() => setView({ name: "home" })} onCreated={(id) => setView({ name: "colunas", id, seguir: "foco" })} />}
      {view.name === "colunas" && <ConfirmColumns id={view.id} onDone={() => setView({ name: view.seguir || "painel", id: view.id })} />}
      {view.name === "foco" && <FocusPicker id={view.id} onDone={() => setView({ name: "painel", id: view.id })} />}
      {view.name === "painel" && <Dashboard id={view.id} theme={mode} onBack={() => setView({ name: "home" })} onFocus={() => setView({ name: "foco", id: view.id })} onColumns={() => setView({ name: "colunas", id: view.id, seguir: "painel" })} onModel={(modelo) => setView({ name: "nova", modelo })} />}
      {view.name === "identidade" && <Identity />}
      {view.name === "auditoria" && <AuditPage ExportDialog={ExportDialog} />}
    </div>
    </LevelContext.Provider>
  );
}
