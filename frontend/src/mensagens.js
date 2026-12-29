// Catalogo de mensagens: a MESMA gramatica de `src/safe_analytics/mensagens.py`, no navegador.
//
// POR QUE ESTE ARQUIVO EXISTE AGORA, sem consumidor na tela. Gramatica que nasce de um lado so diverge
// do outro em silencio -- foi assim que `percentual` ficou com `milhar` em Python e sem em JavaScript
// por dois passos inteiros, e a comparacao de API por NOME achou os dois iguais o tempo todo. Entao a
// gramatica nasce nos dois runtimes junto com os VETORES que a medem: `tests/fixtures/mensagens_vetores.json`
// roda em Python e no `node`, vetor por vetor, inclusive os que TEM de falhar o parse.
//
// A TELA SEGUE EM PORTUGUES, e isso e declaracao e nao esquecimento: nao ha idioma de interface, nem
// preferencia nova, nem tela nova. A divida da tela esta declarada em `tests/pinos_tela.py`, com
// condicao de saida (a E5 do plano do pos-passo 7, que depende da decisao 3 do dono).
//
// O CONSUMIDOR DESTE MODULO EXISTE desde a E2a: e o painel HTML exportado (`painel.jsx`), que
// renderiza o cromo dele por `t(data.catalogo, chave, idioma, args)` com o recorte que
// `exportacao.catalogo_do_painel` embute no proprio arquivo. Ate `84b2dd1` este comentario dizia que
// o consumidor era "o passo 8 ou 9"; ele passou a ser este, e a frase foi trocada no mesmo commit que
// a tornou falsa.
//
// O CATALOGO NAO VEM DAQUI. Este modulo so sabe RENDERIZAR: quem lhe entrega as mensagens e a pagina
// (o painel HTML embute o catalogo junto do dado, sem rede). Ler um `.json` daqui exigiria `fetch`, e
// o produto nao faz chamada externa nenhuma.
//
// O QUE ELE NAO FAZ: nao formata numero nem data. `{x, number}` e `{x, date}` sao REJEITADOS, igual ao
// gemeo em Python -- numero e data entram ja formatados por `formato.js`, como string. Duas fontes de
// convencao foi o defeito que o passo 5 existiu para matar, e um `number` aqui dentro o reabriria
// dentro do catalogo, onde nenhuma varredura de `tests/test_formato_unico.py` olha.

import { inteiro, IDIOMA_PADRAO } from "./formato.js";

export { IDIOMA_PADRAO };

// Os tipos de argumento que NAO existem nesta gramatica, nomeados para a rejeicao dizer qual foi.
export const ARGUMENTOS_DE_FORMATO = ["number", "date", "time", "ordinal", "duration", "currency"];

// Montado por `new RegExp` e NAO como literal de expressao regular, de proposito, e o motivo foi
// MEDIDO. Escrito como literal, o padrao terminaria em asterisco seguido de barra -- a mesma dupla
// que fecha comentario de bloco em JavaScript. A leitura de
// `tests/test_formato_unico.py::codigo_de_js` conta aberturas e fechamentos de comentario de bloco
// para saber onde o comentario comeca e acaba (nao ha tokenizador de JavaScript na biblioteca padrao,
// e o projeto nao ganha dependencia por causa de teste); com a contagem desbalanceada, ela declara
// CEGUEIRA e o arquivo INTEIRO sai da varredura de convencao de locale. Ela reprovou exatamente assim,
// e e por isso que este comentario tambem nao escreve aquela dupla em lugar nenhum.
const NOME = new RegExp("[A-Za-z_][A-Za-z0-9_]*", "y");

export class ErroDeGramatica extends Error {}

const _nome = (texto, pos) => {
  NOME.lastIndex = pos;
  const achado = NOME.exec(texto);
  return achado ? { nome: achado[0], fim: NOME.lastIndex } : null;
};

const _analisar = (texto, pos = 0, fimEmChave = false, plural = "") => {
  const nos = [];
  let buffer = "";
  const despejar = () => {
    if (buffer) nos.push({ tipo: "literal", texto: buffer });
    buffer = "";
  };
  while (pos < texto.length) {
    const ch = texto[pos];
    if (ch === "'") {
      // Escape de uma chave so: `'{'` e `'}'`. Aspa simples sozinha e aspa simples.
      if (pos + 2 < texto.length && (texto[pos + 1] === "{" || texto[pos + 1] === "}") && texto[pos + 2] === "'") {
        buffer += texto[pos + 1];
        pos += 3;
        continue;
      }
      buffer += ch;
      pos += 1;
      continue;
    }
    if (ch === "#" && plural) {
      despejar();
      nos.push({ tipo: "contagem", nome: plural });
      pos += 1;
      continue;
    }
    if (ch === "}") {
      if (fimEmChave) {
        despejar();
        return { nos, pos };
      }
      throw new ErroDeGramatica(`'}' sem '{' em ${JSON.stringify(texto)} (posição ${pos})`);
    }
    if (ch !== "{") {
      buffer += ch;
      pos += 1;
      continue;
    }
    despejar();
    const lido = _analisarChave(texto, pos);
    nos.push(lido.no);
    pos = lido.pos;
  }
  if (fimEmChave) throw new ErroDeGramatica(`'{' sem '}' em ${JSON.stringify(texto)}`);
  despejar();
  return { nos, pos };
};

const _analisarChave = (texto, pos) => {
  const cabeca = _nome(texto, pos + 1);
  if (!cabeca) throw new ErroDeGramatica(`nome de argumento inválido em ${JSON.stringify(texto)} (posição ${pos})`);
  const nome = cabeca.nome;
  pos = cabeca.fim;
  if (texto[pos] === "}") return { no: { tipo: "argumento", nome }, pos: pos + 1 };
  if (texto[pos] !== ",") throw new ErroDeGramatica(`esperava ',' ou '}' depois de ${nome} em ${JSON.stringify(texto)}`);
  pos += 1;
  while (texto[pos] === " ") pos += 1;
  const tipo = _nome(texto, pos);
  if (!tipo) throw new ErroDeGramatica(`tipo de argumento ausente depois de ${nome} em ${JSON.stringify(texto)}`);
  const palavra = tipo.nome;
  pos = tipo.fim;
  if (ARGUMENTOS_DE_FORMATO.includes(palavra)) {
    throw new ErroDeGramatica(
      `${palavra} não existe nesta gramática: número e data entram já formatados por formato.js, como string. Mensagem: ${JSON.stringify(texto)}`,
    );
  }
  if (palavra !== "plural" && palavra !== "select") {
    throw new ErroDeGramatica(`tipo de argumento desconhecido: ${palavra} em ${JSON.stringify(texto)}`);
  }
  const ramos = {};
  for (;;) {
    while (texto[pos] === " " || texto[pos] === ",") pos += 1;
    if (texto[pos] === "}") {
      pos += 1;
      break;
    }
    const rotulo = _nome(texto, pos);
    if (!rotulo) throw new ErroDeGramatica(`ramo inválido em ${JSON.stringify(texto)} (posição ${pos})`);
    const chave = rotulo.nome;
    pos = rotulo.fim;
    if (texto[pos] !== "{") throw new ErroDeGramatica(`ramo ${chave} sem corpo em ${JSON.stringify(texto)}`);
    const corpo = _analisar(texto, pos + 1, true, palavra === "plural" ? nome : "");
    pos = corpo.pos;
    if (texto[pos] !== "}") throw new ErroDeGramatica(`ramo ${chave} não fechou em ${JSON.stringify(texto)}`);
    pos += 1;
    if (Object.prototype.hasOwnProperty.call(ramos, chave)) {
      throw new ErroDeGramatica(`ramo ${chave} repetido em ${JSON.stringify(texto)}`);
    }
    ramos[chave] = corpo.nos;
  }
  if (!Object.prototype.hasOwnProperty.call(ramos, "other")) {
    throw new ErroDeGramatica(`falta o ramo 'other' em ${JSON.stringify(texto)}`);
  }
  if (palavra === "plural" && Object.keys(ramos).some((k) => k !== "one" && k !== "other")) {
    throw new ErroDeGramatica(
      `plural neste projeto tem só 'one' e 'other' (a regra do projeto, não a do CLDR): ${JSON.stringify(texto)}. ` +
        "Idioma que precise de 'few', 'many' ou 'zero' reprova AQUI, na leitura do catálogo, e não na escolha do ramo -- veja REGRAS_DE_PLURAL.",
    );
  }
  return { no: { tipo: palavra, nome, ramos }, pos };
};

/** A arvore de uma mensagem. Estoura `ErroDeGramatica` em qualquer forma fora das quatro. */
export const analisar = (texto) => {
  const { nos, pos } = _analisar(texto);
  if (pos !== texto.length) throw new ErroDeGramatica(`sobrou texto depois do corpo em ${JSON.stringify(texto)}`);
  return nos;
};

// A REGRA DE PLURAL, POR IDIOMA. Espelha `mensagens.REGRAS_DE_PLURAL` do lado Python, e a tabela de
// assinatura dos dois runtimes confere as duas por nome e por valor.
//
// AS DUAS ENTRADAS SAO IGUAIS, e isso e medida: a regra do projeto (`one` so quando o valor e
// exatamente 1) COINCIDE com a do ingles, entao nenhuma frase muda. O que a tabela conserta nao e
// comportamento, e SILENCIO -- ate ela, o ramo era escolhido por `_pluralPtBr`, chamada
// INCONDICIONALMENTE com o `idioma` ignorado. Idioma que precise de `few`/`many`/`zero` ja era alto
// (o parser recusa o ramo acima); o que ficaria calado e idioma com os mesmos dois ramos e fronteira
// diferente, como `fr-FR`, que poe `0` e `1` no `one`.
export const REGRAS_DE_PLURAL = {
  "pt-BR": { valoresDeOne: new Set([1]) },
  "en-US": { valoresDeOne: new Set([1]) },
};

export const IDIOMAS_COM_REGRA_DE_PLURAL = Object.freeze(Object.keys(REGRAS_DE_PLURAL).sort());

/** A regra de plural de um idioma. Idioma sem regra cai no portugues, como do lado Python. */
export const regraDePlural = (idioma = IDIOMA_PADRAO) => REGRAS_DE_PLURAL[idioma] || REGRAS_DE_PLURAL[IDIOMA_PADRAO];

const _ramoDePlural = (valor, idioma) => (regraDePlural(idioma).valoresDeOne.has(valor) ? "one" : "other");

const _valor = (nome, args, chave) => {
  if (!Object.prototype.hasOwnProperty.call(args, nome)) throw new Error(`${chave}: falta o argumento ${nome}`);
  const valor = args[nome];
  if (typeof valor === "number") {
    // Numero cru num argumento de texto seria convencao de locale escrita FORA de `formato.js`, dentro
    // do catalogo, onde nenhuma varredura olha. Entao ele estoura em vez de virar `String(valor)`.
    throw new Error(`${chave}: o argumento ${nome} chegou como número. Todo número entra já formatado por formato.js, como string.`);
  }
  return String(valor);
};

const _render = (nos, args, idioma, chave) => {
  let saida = "";
  for (const no of nos) {
    if (no.tipo === "literal") saida += no.texto;
    else if (no.tipo === "argumento") saida += _valor(no.nome, args, chave);
    else if (no.tipo === "contagem") saida += inteiro(args[no.nome], { idioma });
    else if (no.tipo === "plural") {
      const bruto = args[no.nome];
      if (typeof bruto !== "number") throw new Error(`${chave}: o argumento ${no.nome} de plural tem de ser número`);
      saida += _render(no.ramos[_ramoDePlural(bruto, idioma)] || no.ramos.other, args, idioma, chave);
    } else if (no.tipo === "select") {
      const codigo = String(_valor(no.nome, args, chave));
      saida += _render(no.ramos[codigo] || no.ramos.other, args, idioma, chave);
    }
  }
  return saida;
};

/**
 * O texto de uma mensagem AVULSA. Gemeo de `mensagens.renderizar` em Python.
 *
 * E por aqui que os vetores de gramatica rodam nos dois runtimes: a gramatica e o que tem de ser igual
 * nos dois lados, e pendurar cada vetor numa chave de catalogo misturaria a prova da gramatica com a
 * do catalogo.
 */
export const renderizar = (texto, idioma = IDIOMA_PADRAO, args = {}) => _render(analisar(texto), args, idioma, texto);

/**
 * O texto de uma chave de um catalogo entregue pela pagina.
 *
 * O catalogo vem por argumento, e nao de arquivo: o painel HTML e autocontido e o produto nao faz
 * chamada externa nenhuma. Chave ausente estoura -- a queda calada e o que o pseudo-idioma de
 * `tests/test_catalogo_do_resumo.py` existe para tornar visivel no artefato.
 */
export const t = (catalogo, chave, idioma = IDIOMA_PADRAO, args = {}) => {
  const texto = catalogo?.mensagens?.[chave];
  if (texto === undefined) throw new Error(`Chave de mensagem inexistente: ${chave}`);
  return _render(analisar(texto), args, idioma, chave);
};
