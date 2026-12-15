import React, { useCallback, useEffect, useState } from "react";
import { api, fmt, fmtDate, fmtSize } from "./api.js";
import { numero, percentual } from "./formato.js";

const TABS = [
  ["sintese", "Síntese"], ["checklist", "Checklist"], ["origem", "Origem e conciliação"], ["integridade", "Integridade"], ["resultados", "Resultados"],
  ["estatistica", "Base estatística"], ["reproducao", "Reprodução"], ["amostra", "Amostra de teste"], ["trilha", "Trilha"], ["revisao", "Revisão"], ["criterios", "Critérios"],
];
// Tom por CODIGO e POR ENUM. O enum no meio nao e cerimonia: `relevancia.alta` e boa noticia,
// `severidade.alta` e ma e `faixa.alta` e outra coisa ainda. Uma tabela so, por texto, misturava os
// tres -- era o mesmo defeito do backend, escrito em CSS. Quem acrescentar enum ao dossie tem de
// acrescentar o tom aqui: tests/test_contrato_auditoria.py confere esta tabela contra
// src/safe_analytics/rotulos_auditoria.py, enum por enum e codigo por codigo.
const TOM = {
  situacao: { apta: "good", apta_com_ressalvas: "warning", nao_apta: "critical" },
  decisao: { aprovado: "good", aprovado_com_ressalvas: "warning", reprovado: "critical" },
  checklist: { conforme: "good", atencao: "warning", nao_conforme: "critical", nao_aplicavel: "neutral" },
  reproducao: { reproduzido: "good", divergente: "critical", fonte_alterada: "warning", com_erro: "critical" },
  relevancia: { alta: "good", moderada: "warning", baixa: "warning", limitacao: "warning", nao_sustentada: "critical" },
  avaliacao: { adequado: "good", atencao: "warning", insuficiente: "critical", nao_aplicavel: "neutral" },
  severidade: { alta: "critical", media: "warning" },
  faixa: { alta: "good", adequada: "warning", baixa: "warning", insuficiente: "critical" },
};
const MARCA = { good: "✓", critical: "▲", neutral: "–", warning: "●" };

// Valor GRAVADO que nenhuma tabela reconheceu. Espelha identidade.CODIGO_NAO_RECONHECIDO no
// backend, e tests/test_contrato_auditoria.py confere os dois textos contra o Python.
const NAO_RECONHECIDO = "valor_gravado_nao_reconhecido";
const AVISO_NAO_RECONHECIDO = "valor gravado não reconhecido";

// A divergencia entre o campo GRAVADO no cofre e o recalculado na leitura. Ela ja vinha no payload
// (`divergencias_do_cofre`) e NAO TINHA LEITOR, e isso era pior que a tela saber menos: o documento
// passou a imprimir o rotulo do CODIGO e a tela continuou no rotulo GRAVADO, entao os dois podiam
// afirmar vereditos DIFERENTES -- tela "Apta", PDF "Nao apta" --, e e o auditor que assina a revisao
// olhando a tela. Dois artefatos da mesma entrega discordando sem nenhum dos dois dizer que o outro
// discorda nao pode sair.
//
// O MINIMO QUE MATA A CONTRADICAO, e nada alem: a tela mostra o aviso no mesmo lugar onde mostra a
// situacao, e lista o ENDERECO de cada campo divergente. Nao imprime o valor gravado -- isso seria
// mais um campo bruto do payload virando texto no JSX, que e a classe que o passo 6 resolve com
// guarda propria --, e nao redesenha nada: o detalhe (gravado contra recalculado) esta na sintese do
// documento, que e onde a frase montada com teto mora.
const AVISO_DE_DIVERGENCIA = "O conteúdo gravado no cofre não corresponde ao recalculado na leitura. A revisão fica presa ao conteúdo gravado: confira a origem do dossiê, e veja a síntese do documento para o valor gravado e o recalculado de cada campo.";

// O pior caso de cada enum. Codigo desconhecido conta como ele, nunca como o tom mais brando: um
// ponto de severidade que ninguem sabe o que e continua sendo a pior noticia da tela, e um painel
// que ninguem sabe o que e continua bloqueando. Espelha identidade.PIOR_CASO, conferido no Python.
const PIOR_CASO = {
  situacao: "nao_apta", decisao: "reprovado", checklist: "nao_conforme", reproducao: "divergente",
  relevancia: "nao_sustentada", avaliacao: "insuficiente", severidade: "alta", faixa: "insuficiente",
};

// TOM e o registro dos codigos validos de cada enum, entao e ele que responde "este codigo e dali?".
const desconhecido = (enun, codigo) => !Object.prototype.hasOwnProperty.call(TOM[enun], codigo);

// LEGADO: classificacoes que o backend ainda entrega como texto solto ou booleano
// (robustez.estavel, trilha.integra, conciliacao, leitura de chaves, de vazios e de Benford).
// Nenhuma delas e enum do dossie, e nenhuma pode ser, porque o valor nao vem com codigo. Sao
// trabalho do passo 6 do roteiro de i18n: o backend passa a devolver codigo ou booleano e o
// catalogo da o texto. Enquanto isso, o tom sai do texto -- e o teste de contrato garante que
// nenhum rotulo de enum voltou a se esconder aqui.
const LEGADO_BOM = new Set(["Conciliado", "Estável", "Significativo", "Íntegra", "Candidata a chave única", "Conformidade próxima", "Conformidade aceitável", "Sem concentração relevante"]);
const LEGADO_RUIM = new Set(["Alterada", "Instável", "Não conformidade", "Não significativo"]);
const LEGADO_NEUTRO = new Set(["Descritivo", "Não avaliado", "Código de referência"]);
const ACTIONS = { mascarar: "Mascarada", pseudonimizar: "Pseudonimizada", remover: "Removida" };

// Identidade e `codigo`; `rotulo` e so o texto que o auditor le, e vem do dossie. `data-status`
// expoe o codigo para o teste de tela afirmar valor sem escrever portugues nenhum.
//
// Codigo que nao e daquele enum NAO cai no tom de alerta generico: cai no tom do PIOR CASO do enum,
// e a tela escreve que o valor gravado nao foi reconhecido. O tom generico era mais brando que o
// pior caso em severidade e em reproducao -- ponto grave aparecendo como atencao -- e calar sobre
// dado estranho e a unica resposta que um dossie de auditoria nao admite.
//
// O PASSO 6 TIROU DAQUI O AVISO DE TEXTO, e isso e a divida do passo 4 sendo paga. O `rotulo` que
// chega agora e `*_texto`, o MESMO que o documento imprime (`identidade.para_documento`), e ele JA
// carrega `(valor gravado nao reconhecido)` quando e o caso. Acrescentar o aviso aqui de novo o
// imprimiria duas vezes -- e, pior, manteria DUAS fontes para a mesma frase: a tela e o documento
// podiam divergir, que e exatamente o defeito que esta mudanca fecha. O TOM continua sendo decidido
// aqui, porque tom e apresentacao e nao texto.
function Status({ enun, codigo, rotulo }) {
  const estranho = desconhecido(enun, codigo);
  const tom = TOM[enun][estranho ? PIOR_CASO[enun] : codigo];
  return (
    <span className={`tag ${tom}`} data-status={estranho ? NAO_RECONHECIDO : codigo} title={estranho ? `${AVISO_NAO_RECONHECIDO}: ${codigo ?? "campo ausente"}` : undefined}>
      {MARCA[tom]} {rotulo}
    </span>
  );
}

function StatusLegado({ value }) {
  const tom = LEGADO_NEUTRO.has(value) ? "neutral" : LEGADO_BOM.has(value) ? "good" : LEGADO_RUIM.has(value) ? "critical" : "warning";
  return <span className={`tag ${tom}`}>{MARCA[tom]} {value}</span>;
}

const pct = (value, digits = 1) => (value === null || value === undefined ? "–" : percentual(value * 100, digits));
const num = (value, digits = 3) => (value === null || value === undefined ? "–" : numero(value, digits, { minimo: 0 }));
const pValue = (value) => (value === null || value === undefined ? "Não se aplica" : value < 0.001 ? "< 0,001" : num(value));

function Grid({ head, rows, numeric = [], rowTestId }) {
  return (
    <div className="table-wrap audit-table">
      <table>
        <thead><tr>{head.map((item, index) => <th key={item} className={numeric.includes(index) ? "num" : ""}>{item}</th>)}</tr></thead>
        <tbody>{rows.map((row, r) => <tr key={r} data-testid={rowTestId}>{row.map((cell, c) => <td key={c} className={numeric.includes(c) ? "num" : ""}>{cell}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

function Block({ title, intro, children }) {
  return <section className="card stack audit-block"><div><h2>{title}</h2>{intro && <p className="muted small">{intro}</p>}</div>{children}</section>;
}

// Explica cada painel que nao repetiu o resultado: o que houve, o tamanho da diferenca e como corrigir.
function Divergences({ d, onRefresh, busy, onOpenTab }) {
  // Painel cujo valor gravado nao foi reconhecido entra TAMBEM: desconhecido conta como divergente,
  // que e o pior caso do enum. Filtrar so por `codigo === "divergente"` fazia o bloco inteiro --
  // causa provavel, tamanho da diferenca e como corrigir -- desaparecer da tela em silencio.
  const rows = d.reprodutibilidade.paineis.filter((p) => p.codigo === "divergente" || desconhecido("reproducao", p.codigo));
  if (!rows.length) return null;
  const stale = rows.some((p) => (p.diagnostico?.codigo || "desatualizado") === "desatualizado");
  return (
    <Block title="Como resolver a divergência" intro="O dossiê recalculou cada painel a partir da fonte, que não mudou. Os painéis abaixo deram um resultado diferente do que está guardado na análise. Enquanto isso não for resolvido, esses números não servem como evidência.">
      {rows.map((p) => {
        const g = p.diagnostico || {};
        return (
          <div key={p.id} className="notice critical divergence">
            {/* O AVISO DE VALOR NAO RECONHECIDO VOLTA PARA ESTE BLOCO, e ele some sem isto. Medido:
                com codigo de reproducao nao reconhecido E `diagnostico.causa` presente, `status_texto`
                -- que e quem carrega o aviso desde o passo 6 -- nao era impresso, porque `causa` ganha
                o `||`. Antes do passo 6 o bloco dizia; depois, parou de dizer. O texto continua vindo
                de UMA fonte so (o irmao `*_texto`, que sai da mesma funcao do documento): aqui ele e
                acrescentado, nunca reescrito. */}
            <p><b>{p.titulo}</b> · {g.causa || p.status_texto}{g.causa && desconhecido("reproducao", p.codigo) ? ` · ${p.status_texto}` : ""}</p>
            {g.explicacao && <p>{g.explicacao}</p>}
            {g.linhas_guardadas !== undefined && <p className="muted small">Linhas guardadas: {fmt(g.linhas_guardadas)} · linhas agora: {fmt(g.linhas_agora)} · linhas diferentes: {fmt(g.linhas_diferentes)}</p>}
            {g.correcao && <p><b>Como corrigir:</b> {g.correcao}</p>}
          </div>
        );
      })}
      <div className="actions">
        {stale && <button className="primary" disabled={busy} onClick={onRefresh}>{busy ? "Atualizando..." : "Atualizar a análise e gerar de novo"}</button>}
        <button onClick={() => onOpenTab("reproducao")}>Ver as consultas</button>
      </div>
    </Block>
  );
}

function Summary({ d, onRefresh, busy, onOpenTab }) {
  const o = d.parecer;
  const c = o.checklist_codigo;
  // Parecer com codigo nao reconhecido vale pelo pior caso, e a classe do veredito segue o pior
  // caso: `mid` seria mais brando que `bad` e esconderia um dossie que ninguem sabe se presta.
  const parecer = desconhecido("situacao", o.codigo) ? PIOR_CASO.situacao : o.codigo;
  return (
    <>
      <section className={`verdict ${parecer === "apta" ? "ok" : parecer === "nao_apta" ? "bad" : "mid"}`}>
        <span>Situação da análise</span>
        <strong data-testid="parecer-situacao" data-situacao={desconhecido("situacao", o.codigo) ? NAO_RECONHECIDO : o.codigo}>
          {o.situacao_texto}
        </strong>
        <ul>{o.motivos.map((item) => <li key={item}>{item}</li>)}</ul>
        {(d.divergencias_do_cofre || []).length > 0 && (
          <div className="notice critical" data-testid="divergencia-do-cofre">
            <p><b>▲ {AVISO_DE_DIVERGENCIA}</b></p>
            <ul>{d.divergencias_do_cofre.map((x) => <li key={x.campo}><code>{x.campo}</code></li>)}</ul>
          </div>
        )}
      </section>
      <Divergences d={d} onRefresh={onRefresh} busy={busy} onOpenTab={onOpenTab} />
      <div className="kpis">
        <article className="card kpi"><span>Aptidão dos dados</span><strong>{num(o.aptidao, 1)}</strong><small>de 100 · {d.aptidao.faixa_texto}</small></article>
        <article className="card kpi"><span>Checklist conforme</span><strong data-testid="checklist-conforme">{c.conforme} de {d.checklist.length}</strong><small>{c.atencao} em atenção · {c.nao_conforme} não conformes</small></article>
        <article className="card kpi"><span>Achados sustentados</span><strong>{o.achados_relevantes} de {o.achados_total}</strong><small>relevância alta ou moderada</small></article>
        <article className="card kpi"><span>Resultados reproduzidos</span><strong>{o.reproduzidos} de {o.paineis}</strong><small>recalculados da fonte</small></article>
      </div>
      <Block title="Pontos de auditoria" intro="Itens que pedem ação do auditor, do mais grave para o menos grave.">
        {d.pontos.length ? <Grid rowTestId="ponto" head={["Severidade", "Ponto", "Evidência", "Risco", "Recomendação"]} rows={d.pontos.map((p) => [<Status key="s" enun="severidade" codigo={p.codigo} rotulo={p.severidade_texto} />, p.ponto, p.evidencia, p.risco, p.recomendacao])} /> : <p className="notice good" data-testid="pontos-vazio"><b>✓ Nenhum ponto em aberto.</b></p>}
      </Block>
      <Block title="Relevância da análise" intro="Critérios objetivos para julgar se a análise tem base suficiente.">
        <Grid head={["Critério", "Resultado", "Avaliação", "Por que importa"]} rows={d.criterios_analise.map((c2) => [c2.criterio, c2.resultado, <Status key="s" enun="avaliacao" codigo={c2.codigo} rotulo={c2.avaliacao_texto} />, c2.porque])} />
      </Block>
    </>
  );
}

function Checklist({ d }) {
  return <Block title="Checklist do auditor" intro="Cada resposta traz a evidência que a sustenta."><Grid head={["Área", "Pergunta", "Situação", "Evidência"]} rows={d.checklist.map((c) => [c.area, c.pergunta, <Status key="s" enun="checklist" codigo={c.codigo} rotulo={c.status_texto} />, c.evidencia])} /></Block>;
}

function Origin({ d }) {
  const rec = d.conciliacao;
  const files = d.linhagem.flatMap((s) => s.arquivos.map((f) => [s.fonte, f.arquivo, fmtSize(f.bytes), f.modificado_em.replace("T", " "), <code key="h" title={f.sha256 || ""}>{f.sha256 ? `${f.sha256.slice(0, 20)}…` : "não calculado"}</code>]));
  const treatment = d.tratamento;
  const changed = treatment.colunas.filter((c) => c.ajustados || c.tipo_original !== c.tipo_final || c.observacao);
  return (
    <>
      <Block title="Inventário das fontes" intro="Quais arquivos entraram na análise, identificados por hash.">
        {files.length ? <Grid head={["Fonte", "Arquivo", "Tamanho", "Modificado (UTC)", "SHA-256"]} rows={files} /> : d.linhagem.map((s) => <p key={s.fonte}><b>{s.tipo}:</b> <code>{s.consulta}</code></p>)}
      </Block>
      <Block title="Conciliação com a fonte" intro="Totais de controle lidos da fonte bruta e comparados com a base analisada.">
        <p>Origem: <b>{fmt(rec.linhas_origem)}</b> linhas · duplicatas removidas: <b>{fmt(rec.duplicatas_removidas)}</b>{!!rec.linhas_vazias_removidas && <> · linhas vazias: <b>{fmt(rec.linhas_vazias_removidas)}</b></>}{!!rec.cabecalhos_repetidos_removidos && <> · cabeçalhos repetidos: <b>{fmt(rec.cabecalhos_repetidos_removidos)}</b></>}{!!rec.linhas_excluidas_correcao && <> · excluídos por correção: <b>{fmt(rec.linhas_excluidas_correcao)}</b></>} · base analisada: <b>{fmt(rec.linhas_final)}</b> · diferença não explicada: <b>{fmt(rec.linhas_diferenca)}</b>{!!rec.linhas_defeituosas && <> · linhas malformadas fora da leitura: <b>{fmt(rec.linhas_defeituosas)}</b></>}</p>
        {rec.materialidade !== null && <p className="muted small">Materialidade de referência: {fmt(rec.materialidade)} ({pct(rec.materialidade_pct)} de {rec.base_materialidade}). Substitua pelo critério definido para o trabalho.</p>}
        <Grid head={["Coluna", "Preench. origem", "Tratados", "Preench. final", "Soma origem", "Soma final", "Diferença", "Situação"]} numeric={[1, 2, 3, 4, 5, 6]} rows={rec.colunas.map((r) => [r.coluna, fmt(r.origem_preenchidos), fmt(r.anulados), fmt(r.final_preenchidos), fmt(r.soma_origem), fmt(r.soma_final), fmt(r.diferenca), <StatusLegado key="s" value={r.status} />])} />
      </Block>
      {!!treatment.cruzamento.length && <Block title="Cruzamento de fontes"><Grid head={["Ligação", "Encontraram", "Cobertura", "Chaves repetidas"]} numeric={[1, 2, 3]} rows={treatment.cruzamento.map((j) => [`${j.esquerda} → ${j.direita}`, `${fmt(j.com_correspondencia)} de ${fmt(j.linhas_esquerda)}`, pct(j.taxa), fmt(j.chaves_repetidas_direita)])} /></Block>}
      {!!treatment.protecao.length && <Block title="Proteção de dados pessoais"><Grid head={["Coluna", "Tratamento"]} rows={treatment.protecao.map((p) => [p.coluna, ACTIONS[p.acao] || p.acao])} /></Block>}
      {!!changed.length && <Block title="Transformações por coluna"><Grid head={["Coluna", "Tipo original", "Tipo final", "Ajustados", "Observação"]} numeric={[3]} rows={changed.map((c) => [c.final || c.original, c.tipo_original, c.tipo_final || "Removida", fmt(c.ajustados), c.observacao || "–"])} /></Block>}
    </>
  );
}

function Integrity({ d }) {
  const i = d.integridade;
  return (
    <>
      <Block title="Aptidão dos dados"><Grid head={["Dimensão", "Nota", "Leitura"]} numeric={[1]} rows={d.aptidao.dimensoes.map((x) => [x.nome, num(x.nota, 1), x.leitura])} /></Block>
      {!!i.chaves.length && <Block title="Chaves"><Grid head={["Coluna", "Preenchidos", "Distintos", "Repetidos", "Vazios", "Leitura"]} numeric={[1, 2, 3, 4]} rows={i.chaves.map((k) => [k.coluna, fmt(k.preenchidos), fmt(k.distintos), fmt(k.repetidos), fmt(k.vazios), <StatusLegado key="s" value={k.leitura} />])} /></Block>}
      <Block title="Duplicatas">
        <p>{i.duplicadas_exatas === null ? "Duplicatas exatas não calculadas em base grande." : <>Duplicatas exatas: <b>{fmt(i.duplicadas_exatas)}</b>.</>} {i.duplicadas_negocio && <>Linhas iguais, exceto por {i.duplicadas_negocio.ignorando.join(", ")}: <b>{fmt(i.duplicadas_negocio.linhas)}</b> ({pct(i.duplicadas_negocio.taxa, 2)}).</>}</p>
      </Block>
      {!!i.orfaos.length && <Block title="Registros órfãos no cruzamento"><Grid head={["Ligação", "Sem correspondência", "Taxa", "Chaves repetidas"]} numeric={[1, 2, 3]} rows={i.orfaos.map((o) => [o.ligacao, fmt(o.sem_correspondencia), pct(o.taxa, 2), fmt(o.chaves_repetidas)])} /></Block>}
      {i.periodo && <Block title="Completude temporal"><p><b>{i.periodo.meses_esperados}</b> meses esperados em {i.periodo.coluna}. Ausentes: {i.periodo.meses_ausentes.join(", ") || "nenhum"}. Queda acima de 50%: {i.periodo.meses_com_queda.join(", ") || "nenhum"}. Datas futuras: {fmt(i.periodo.datas_futuras)}.</p></Block>}
      {!!i.vazios.length && <Block title="Padrão dos valores vazios" intro="Testa se os vazios se concentram em algum grupo ou período."><Grid head={["Coluna", "Vazios", "Agrupado por", "Valor-p", "V de Cramér", "Leitura"]} numeric={[1, 3, 4]} rows={i.vazios.map((m) => [m.coluna, pct(m.taxa_vazios), m.agrupado_por, pValue(m.p), num(m.v_cramer), <StatusLegado key="s" value={m.leitura} />])} /></Block>}
      {!!i.negativos.length && <Block title="Valores negativos"><Grid head={["Coluna", "Negativos", "Taxa"]} numeric={[1, 2]} rows={i.negativos.map((n) => [n.coluna, fmt(n.negativos), pct(n.taxa, 2)])} /></Block>}
      {!!i.benford.length && <Block title="Lei de Benford" intro="Compara o primeiro dígito com o padrão esperado. Desvio é indício para investigar, não prova de erro ou fraude."><Grid head={["Coluna", "n", "MAD", "Valor-p", "Leitura"]} numeric={[1, 2, 3]} rows={i.benford.map((b) => [b.coluna, fmt(b.n), num(b.mad, 4), pValue(b.p), <StatusLegado key="s" value={b.leitura} />])} /></Block>}
    </>
  );
}

function interval(item) {
  const c = item.intervalo;
  if (!c) return "Não se aplica";
  const percent = /^(participação|proporç)/.test(c.unidade);
  return `${percent ? pct(c.inferior) : num(c.inferior, 2)} a ${percent ? pct(c.superior) : num(c.superior, 2)} (${c.unidade})`;
}

function Findings({ d }) {
  return (
    <Block title="Relevância dos resultados" intro="Cada achado com hipótese, método, significância, tamanho de efeito e intervalo de confiança.">
      <div className="findings">
        {d.resultados.map((f, index) => (
          <details key={f.id} open={index === 0}>
            <summary><span className="grow"><b>{f.titulo}</b>{f.escolhido && <span className="tag good">Foco</span>}<small>{f.tipo_nome} · valor-p ajustado {pValue(f.p_ajustado)} · efeito {f.efeito.banda.toLowerCase()}</small></span><Status enun="relevancia" codigo={f.codigo} rotulo={f.relevancia_texto} /></summary>
            <dl>
              <dt>Achado</dt><dd>{f.achado}</dd><dt>Leitura</dt><dd>{f.leitura}</dd><dt>Hipótese</dt><dd>{f.hipotese}</dd><dt>Método</dt><dd>{f.metodo}</dd>
              <dt>Observações</dt><dd>{fmt(f.n)}{f.n_total > f.n ? ` de ${fmt(f.n_total)}` : ""}</dd>
              <dt>Estatística</dt><dd>{f.estatistica ? `${f.estatistica.nome} = ${num(f.estatistica.valor)}${f.estatistica.gl !== undefined ? `, gl = ${f.estatistica.gl}` : ""}` : "Não se aplica"}</dd>
              <dt>Valor-p</dt><dd>{pValue(f.p)} · ajustado {pValue(f.p_ajustado)} <StatusLegado value={f.sustentacao} /></dd>
              <dt>Efeito</dt><dd>{f.efeito.nome}: {num(f.efeito.valor)} ({f.efeito.banda})</dd><dt>Intervalo de 95%</dt><dd>{interval(f)}</dd>
              <dt>Ressalvas</dt><dd>{f.ressalvas.join(" ")}</dd>
            </dl>
          </details>
        ))}
        {!d.resultados.length && <p className="muted">Nenhum padrão relevante foi identificado na base.</p>}
      </div>
    </Block>
  );
}

function Statistics({ d }) {
  return (
    <>
      <Block title="Estatística descritiva" intro="Quando a assimetria passa de 1, a mediana representa melhor o valor típico.">
        {d.descritivas.length ? <Grid head={["Medida", "n", "Vazios", "Média", "IC 95%", "Mediana", "Q1 a Q3", "Desvio", "CV", "Assimetria", "Usar"]} numeric={[1, 2, 3, 5, 7, 8, 9]} rows={d.descritivas.map((x) => [x.coluna, fmt(x.n), fmt(x.vazios), num(x.media, 2), `${num(x.ic_inferior, 2)} a ${num(x.ic_superior, 2)}`, num(x.mediana, 2), `${num(x.q1, 2)} a ${num(x.q3, 2)}`, num(x.desvio, 2), num(x.cv, 2), num(x.assimetria, 2), x.medida_recomendada])} /> : <p className="muted">A base não tem medidas numéricas.</p>}
      </Block>
      {!!d.sensibilidade.length && <Block title="Sensibilidade a valores extremos" intro="Quanto a média muda ao retirar valores além de 3 intervalos interquartis."><Grid head={["Medida", "Extremos", "Média", "Sem extremos", "Variação", "Leitura"]} numeric={[1, 2, 3, 4]} rows={d.sensibilidade.map((s) => [s.coluna, fmt(s.extremos), num(s.media, 2), num(s.media_sem_extremos, 2), pct(s.variacao), <StatusLegado key="s" value={s.leitura === "Estável" ? "Estável" : "Sensível a extremos"} />])} /></Block>}
      {!!d.robustez.length && <Block title="Replicação em duas metades" intro="A base é dividida em duas partes. Um achado real deve aparecer nas duas."><Grid head={["Achado", "Resultado", "Detalhe"]} rows={d.robustez.map((r) => [r.titulo, <StatusLegado key="s" value={r.estavel ? "Estável" : "Instável"} />, r.detalhe])} /></Block>}
    </>
  );
}

function Reproduction({ d }) {
  const r = d.reprodutibilidade;
  const env = d.ambiente;
  return (
    <>
      <Block title="Reprodução dos resultados" intro={r.fonte_inalterada ? "A fonte é a mesma da última atualização. Cada painel foi recalculado e comparado." : "A fonte mudou desde a última atualização da análise."}>
        <Grid head={["Painel", "Situação", "Causa provável", "Linhas", "SHA-256"]} numeric={[3]} rows={r.paineis.map((p) => [p.titulo, <Status key="s" enun="reproducao" codigo={p.codigo} rotulo={p.status_texto} />, p.diagnostico ? <span key="c" title={`${p.diagnostico.explicacao} ${p.diagnostico.correcao}`}>{p.diagnostico.causa}</span> : "–", fmt(p.linhas), <code key="h" title={p.sha256 || ""}>{(p.sha256 || "–").slice(0, 16)}…</code>])} />
        <p className="muted small">Hash da fonte: <code>{d.escopo.fonte_hash}</code><br />Ambiente: Safe Analytics {env.safe_analytics}, Python {env.python}, DuckDB {env.duckdb}, SciPy {env.scipy}, NumPy {env.numpy}</p>
      </Block>
      {!!d.alteracoes_manuais.length && <Block title="Consultas criadas ou alteradas pelo analista" intro="Merecem revisão de lógica, pois não vieram das regras automáticas."><Grid head={["Painel", "Origem"]} rows={d.alteracoes_manuais.map((m) => [m.titulo, m.origem])} /></Block>}
      <Block title="Consultas para reprodução" intro="Execute sobre a base higienizada exportada para repetir cada número.">
        {r.paineis.map((p) => <details className="sql" key={p.id}><summary>{p.titulo}</summary><pre>{p.sql}</pre></details>)}
      </Block>
    </>
  );
}

function SampleTab({ d }) {
  const s = d.amostra;
  return <Block title="Amostra para teste de detalhe" intro="Rastreie estes registros até o documento de origem. A seleção é reproduzível.">{s.disponivel ? <><p>{s.metodo} Chave: <b>{s.coluna_chave}</b>. Valor: <b>{s.coluna_valor}</b>.</p><Grid head={["Registro", "Valor", "Motivo"]} numeric={[1]} rows={s.itens.map((i) => [i.registro, fmt(i.valor), i.motivo])} /></> : <p className="notice warning">{s.motivo}</p>}</Block>;
}

function Trail({ d }) {
  const t = d.trilha;
  return <Block title="Trilha de auditoria" intro="Eventos encadeados por hash. Alterar um evento quebra a cadeia."><p><StatusLegado value={t.integra ? "Íntegra" : "Alterada"} /> {fmt(t.eventos_totais)} eventos no cofre.{t.primeiro_invalido ? ` Primeiro inválido: ${t.primeiro_invalido}.` : ""}</p><Grid head={["Quando", "Evento", "Detalhe", "Hash"]} rows={[...t.eventos].reverse().map((e) => [fmtDate(e.quando), e.evento, e.detalhe, <code key="h" title={e.hash}>{e.hash.slice(0, 12)}…</code>])} /></Block>;
}

function Review({ d, id, onSaved }) {
  const current = d.revisao;
  const [revisor, setRevisor] = useState(current?.revisor || d.revisao_anterior?.revisor || "");
  const opcoes = d.revisao_opcoes;
  const [decisao, setDecisao] = useState(current?.decisao_codigo || opcoes[0].codigo);
  const [comentario, setComentario] = useState(current?.comentario || "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const save = async () => {
    setBusy(true); setError("");
    try { onSaved((await api.put(`/api/auditoria/${id}/revisao`, { revisor, decisao, comentario })).dossie); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  return (
    <Block title="Revisão do auditor" intro="O parecer fica vinculado ao hash deste dossiê. Se a análise mudar, será preciso revisar de novo.">
      {current && <p className="notice good" data-testid="revisao-atual" data-decisao={current.decisao_codigo}><b>{current.decisao_texto}</b> por {current.revisor} em {fmtDate(current.registrado_em)}.</p>}
      {!current && d.revisao_anterior && <p className="notice warning"><b>Revisão anterior não vale para esta versão:</b> {d.revisao_anterior.decisao_texto} por {d.revisao_anterior.revisor}.</p>}
      <div className="grid-form">
        <label>Nome do revisor<input data-testid="revisao-revisor" value={revisor} maxLength={120} onChange={(e) => setRevisor(e.target.value)} /></label>
        {/* value e o codigo e o texto e o rotulo que a API trouxe: a tela nao escreve rotulo. */}
        <label>Decisão<select data-testid="revisao-decisao" value={decisao} onChange={(e) => setDecisao(e.target.value)}>{opcoes.map((item) => <option key={item.codigo} value={item.codigo}>{item.rotulo}</option>)}</select></label>
      </div>
      <label>Comentário {decisao !== "aprovado" && "(obrigatório)"}<textarea className="plain-text" rows={5} maxLength={4000} value={comentario} onChange={(e) => setComentario(e.target.value)} /></label>
      {error && <p className="notice critical"><b>Erro:</b> {error}</p>}
      <div className="actions"><button className="primary" data-testid="revisao-registrar" disabled={busy || !revisor.trim()} onClick={save}>{busy ? "Registrando..." : "Registrar revisão"}</button></div>
    </Block>
  );
}

function Criteria({ d }) {
  return <Block title="Critérios e glossário" intro="As regras usadas para classificar cada resultado."><Grid head={["Termo", "Definição"]} rows={d.glossario.map((g) => [g.termo, g.definicao])} /></Block>;
}

export default function AuditPage({ ExportDialog }) {
  const [overview, setOverview] = useState(null);
  const [id, setId] = useState("");
  const [dossier, setDossier] = useState(null);
  const [tab, setTab] = useState("sintese");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [job, setJob] = useState(null);
  const [saved, setSaved] = useState(null);
  const loadOverview = useCallback(() => api.get("/api/auditoria").then(setOverview).catch((e) => setError(e.message)), []);
  useEffect(() => { loadOverview(); }, [loadOverview]);
  const open = async (next) => {
    setId(next); setDossier(null); setSaved(null); setTab("sintese"); setError("");
    if (!next) return;
    try { setDossier((await api.get(`/api/auditoria/${next}`)).dossie); } catch (failure) { setError(failure.message); }
  };
  const generate = async () => {
    setBusy(true); setError("");
    try { await api.post(`/api/auditoria/${id}`); setDossier((await api.get(`/api/auditoria/${id}`)).dossie); await loadOverview(); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  // Recalcula a analise a partir da fonte, para o resultado guardado deixar de ser o de um calculo antigo.
  const refreshAndGenerate = async () => {
    setBusy(true); setError("");
    try {
      await api.post(`/api/analises/${id}/atualizar`, {});
      await api.post(`/api/auditoria/${id}`);
      setDossier((await api.get(`/api/auditoria/${id}`)).dossie); setTab("sintese"); await loadOverview();
    } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  };
  const item = overview?.analises.find((a) => a.id === id);
  return (
    <div className="page audit-page">
      <header className="page-head">
        <div><h1>Auditoria</h1><p className="muted">Dossiê técnico para um auditor de dados validar a origem, o tratamento, os resultados e a reprodução da análise.</p></div>
        {overview && <StatusLegado value={overview.integra ? "Íntegra" : "Alterada"} />}
      </header>
      {error && <p className="notice critical" data-testid="erro"><b>Erro:</b> {error}</p>}
      <section className="card audit-select">
        <label>Análise
          <select data-testid="auditoria-analise" value={id} onChange={(e) => open(e.target.value)}>
            <option value="">Selecione...</option>
            {overview?.analises.map((a) => <option key={a.id} value={a.id}>{a.nome}{a.empresa ? ` · ${a.empresa}` : ""}{a.situacao_texto ? ` · ${a.situacao_texto}` : ""}</option>)}
          </select>
        </label>
        {id && <div className="actions">
          <button data-testid="auditoria-gerar" className={dossier ? "" : "primary"} disabled={busy || item?.precisa_senha} onClick={generate}>{busy ? "Recalculando evidências..." : dossier ? "Gerar novamente" : "Gerar dossiê"}</button>
          {dossier && <button onClick={() => setJob({ tipo: "auditoria", formato: "pdf" })}>Salvar PDF</button>}
          {dossier && <button onClick={() => setJob({ tipo: "auditoria", formato: "docx" })}>Salvar Word</button>}
        </div>}
      </section>
      {item?.precisa_senha && <p className="notice warning">Abra a análise e reconecte o banco antes de gerar o dossiê.</p>}
      {item?.desatualizado && <p className="notice warning"><b>Dossiê desatualizado:</b> os dados mudaram depois da geração. Gere novamente.</p>}
      {busy && <p className="muted">Relendo a fonte e refazendo os testes. Em bases grandes, isso pode levar alguns minutos.</p>}
      {saved && <p className="notice good"><b>Dossiê salvo em:</b> <code>{saved.caminho}</code></p>}
      {job && <ExportDialog id={id} job={job} onClose={() => setJob(null)} onDone={(_tipo, result) => { setSaved(result); setJob(null); }} />}
      {dossier && (
        <>
          <p className="muted small" data-testid="auditoria-dossie">{dossier.identificacao.empresa} · Analista: {dossier.identificacao.analista || "–"} · {fmt(dossier.escopo.linhas)} registros · dossiê de {fmtDate(dossier.gerado_em)} · hash {dossier.sha256.slice(0, 16)}…</p>
          <div className="audit-tabs" role="tablist">{TABS.map(([key, label]) => <button key={key} data-testid={`auditoria-aba-${key}`} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{label}{key === "revisao" && dossier.revisao ? " ✓" : ""}</button>)}</div>
          {tab === "sintese" && <Summary d={dossier} onRefresh={refreshAndGenerate} busy={busy} onOpenTab={setTab} />}
          {tab === "checklist" && <Checklist d={dossier} />}
          {tab === "origem" && <Origin d={dossier} />}
          {tab === "integridade" && <Integrity d={dossier} />}
          {tab === "resultados" && <Findings d={dossier} />}
          {tab === "estatistica" && <Statistics d={dossier} />}
          {tab === "reproducao" && <Reproduction d={dossier} />}
          {tab === "amostra" && <SampleTab d={dossier} />}
          {tab === "trilha" && <Trail d={dossier} />}
          {tab === "revisao" && <Review d={dossier} id={id} onSaved={setDossier} />}
          {tab === "criterios" && <Criteria d={dossier} />}
        </>
      )}
      {id && !dossier && !busy && <section className="card empty"><h2>Dossiê ainda não gerado</h2><p className="muted">O programa vai reler a fonte, conciliar os totais e refazer os testes estatísticos.</p></section>}
    </div>
  );
}
