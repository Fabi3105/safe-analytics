// Formatacao de numero e de data por idioma. O unico lugar da interface.
//
// Gemeo de `src/safe_analytics/formato.py`, com a MESMA API, nome por nome: `numero`, `inteiro`,
// `percentual`, `data`, `data_hora` e `dialeto_csv`. Os nomes ficam em snake_case, e nao no
// camelCase usual de JavaScript, de proposito: API "igual" conferida por tradutor de nome nao e API
// igual, e `tests/test_formato.py` compara os dois conjuntos de nomes por igualdade exata.
//
// ESTA PR NAO TRADUZ NADA. `pt-BR` e o padrao e o comportamento em portugues e identico ao de
// 27d43df; `en-US` existe definido e nada o usa ainda.
//
// POR QUE O NUMERO VEM DO `Intl` E A DATA NAO. O numero usa `Intl.NumberFormat`, que e exatamente o
// que `api.js`, `AuditPage.jsx`, `App.jsx`, `Chart.jsx` e `painel.jsx` ja usavam -- trocar o motor
// mudaria o texto na tela, e esta PR nao muda texto em portugues. A data NAO usa `dateStyle`, porque
// `dateStyle: "short"` em en-US da `12/31/26`, com ano de dois digitos, e o Python da `12/31/2026`:
// seriam duas convencoes com o mesmo nome. Entao o padrao de data mora na convencao, igual ao Python,
// e `_aplicar` o escreve. `tests/test_formato.py` compara os dois motores numa tabela de
// valores, nos dois idiomas, e mede a concordancia em vez de supo-la.
//
// O QUE ESTE MODULO NAO FAZ: nao le numero digitado (o `parseNumber` de `App.jsx` e contrato de
// leitura), nao ordena (`chartRules.js` usa `localeCompare` para ORDENAR rotulo, colacao e passo 6 ou
// 7) e nao escolhe a palavra da notacao compacta ("mil", "mi", "bi"), que e texto de interface e
// entra com o catalogo de mensagens do passo 6.

export const IDIOMA_PADRAO = "pt-BR";

// `carimbo` e o carimbo TECNICO, que nao e `data_hora`: o documento imprime `2026-12-31 23:45:07 UTC`,
// e `data_hora` em pt-BR daria `31/12/2026 23:45`. IGUAL NOS DOIS IDIOMAS POR DECISAO DO DONO, de
// 2026-12-15 (ate 81b789b o campo estava declarado como provisorio): carimbo tecnico segue ISO, porque o
// `UTC` escrito ao lado ja diz que nao e hora local e porque assim ele continua ordenavel como texto.
//
// `agrupa_sempre` e O AGRUPAMENTO DE MILHAR COMO CONVENCAO DE IDIOMA, da mesma decisao. Os sitios do
// produto em Python que passam `milhar: false` existem porque a forma antiga deles nunca agrupava, e em
// ingles isso entregaria `1234.5` dentro de frase inglesa. Quem honra o campo e `agrupamento`, chamada
// de dentro de `numero`: nenhum sitio de GRANDEZA muda, o portugues fica identico e o ingles agrupa em
// toda parte. Quantos sitios sao de cada sentido nao se escreve aqui -- a contagem e derivada do fonte
// e pinada em `tests/test_formato_unico.py`; ate `d7c797c` esta linha dizia "vinte e um" e a
// derivacao mediu outro numero. Nenhuma chamada da TELA passa `milhar` hoje -- medido --, entao aqui
// ela nao muda texto nenhum; o campo nasce nos dois runtimes de proposito, pelo mesmo motivo que
// `carimbo_utc` nasceu: campo que existe de um lado so fica invisivel ate alguem medir, e foi assim
// que o `milhar` de `percentual` durou dois passos.
export const CONVENCOES = {
  "pt-BR": { milhar: ".", decimal: ",", data: "%d/%m/%Y", data_hora: "%d/%m/%Y %H:%M", carimbo: "%Y-%m-%d %H:%M:%S", csv_separador: ";", csv_decimal: ",", csv_bom: true, agrupa_sempre: false },
  // Relogio de 24 horas tambem em en-US: `%I:%M %p` imprimiria "PM", que e texto de interface em
  // ingles. So a ordem da data muda aqui.
  "en-US": { milhar: ",", decimal: ".", data: "%m/%d/%Y", data_hora: "%m/%d/%Y %H:%M", carimbo: "%Y-%m-%d %H:%M:%S", csv_separador: ",", csv_decimal: ".", csv_bom: true, agrupa_sempre: true },
};

// Idioma desconhecido estoura em vez de cair no padrao: cair no padrao mostraria numero em portugues
// com aparencia plausivel para quem pediu outra lingua.
export const convencao = (idioma = IDIOMA_PADRAO) => {
  const modo = CONVENCOES[idioma];
  if (!modo) throw new Error(`Idioma sem convenção de formato: ${idioma}. Conhecidos: ${Object.keys(CONVENCOES).sort().join(", ")}.`);
  return modo;
};

// O TERCEIRO ESTADO DE `milhar`, gemeo de `formato.NUNCA`.
//
// `milhar: false` colapsava DUAS INTENCOES, e `milhar || modo.agrupa_sempre` tratava as duas como a
// primeira: (1) "a forma antiga deste sitio nao agrupava", que a convencao do idioma sobrepoe DE
// PROPOSITO em `en-US`, e (2) "agrupar isto estaria errado em qualquer idioma", que e o ano. Medido na
// PR C do passo 7: com o catalogo `en-US` no lugar, o ano saia `Jan/2,025` no documento entregue.
//
// ELE NASCE AQUI SEM CONSUMIDOR NA TELA, de proposito e pelo motivo de sempre nesta serie: o `milhar`
// de `percentual` existiu de um lado so durante dois passos inteiros, porque a comparacao de API era
// por nome. Nenhuma chamada da tela passa `milhar` hoje; quando passar, os tres estados ja estao dos
// dois lados e `tests/test_formato.py` compara os dois motores no estado novo, por valor.
export const NUNCA = "nunca";

// Os tres estados, para quem precisar enumera-los sem repetir a lista.
export const MILHAR = [true, false, NUNCA];

/**
 * Este numero agrupa o milhar? A PORTA UNICA, e o unico lugar que le `agrupa_sempre`.
 *
 * `true` agrupa sempre; `false` deixa a convencao do idioma decidir (sentido 1); `NUNCA` nao agrupa em
 * idioma nenhum (sentido 2, o ano). Valor fora dos tres ESTOURA, como idioma desconhecido estoura: sem
 * a recusa, `milhar: "nuncaa"` e verdadeiro em JavaScript e agruparia sempre, calado.
 *
 * A ordem das perguntas e a do gemeo em Python: os dois booleanos antes da comparacao com `NUNCA`.
 */
export const agrupamento = (milhar, modo) => {
  if (milhar === true) return true;
  if (milhar === false) return modo.agrupa_sempre;
  if (milhar === NUNCA) return false;
  throw new Error(`Agrupamento de milhar desconhecido: ${JSON.stringify(milhar)}. Conhecidos: true, false, ${JSON.stringify(NUNCA)}.`);
};

const dois = (valor) => String(valor).padStart(2, "0");

const _aplicar = (padrao, momento) => {
  const partes = { "%d": dois(momento.getDate()), "%m": dois(momento.getMonth() + 1), "%Y": String(momento.getFullYear()), "%H": dois(momento.getHours()), "%M": dois(momento.getMinutes()), "%S": dois(momento.getSeconds()) };
  return padrao.replace(/%[dmYHMS]/g, (chave) => partes[chave]);
};

// `Intl.NumberFormat` e caro de construir, e a tela chama `numero` por celula de tabela.
const cache = new Map();
const formatador = (idioma, minimas, maximas, milhar) => {
  const chave = `${idioma}|${minimas}|${maximas}|${milhar}`;
  if (!cache.has(chave)) cache.set(chave, new Intl.NumberFormat(idioma, { minimumFractionDigits: minimas, maximumFractionDigits: maximas, useGrouping: milhar }));
  return cache.get(chave);
};

/**
 * Numero com casas fixas e separador de milhar: 1.234,56 em pt-BR, 1,234.56 em en-US.
 *
 * `casas` e quantas casas arredondar; `minimo` e quantas sobram depois de tirar zero a direita, e
 * por padrao e `casas` (nao tira nenhum). Os dois existem porque o produto tinha tres politicas de
 * arredondamento medidas, e junta-las numa so mudaria numero na tela -- veja o gemeo em Python.
 *
 * `milhar` tem TRES estados -- veja `NUNCA`. `true` agrupa sempre; `false` diz que AQUELE SITIO nao
 * agrupa e a convencao do idioma tem a ultima palavra (`agrupa_sempre`): em pt-BR ela e falsa e o
 * sitio manda, em en-US ela e verdadeira e o numero agrupa mesmo assim; `NUNCA` nao agrupa em idioma
 * nenhum, e e o que o ano usa. Mesma regra do gemeo em Python, e `tests/test_formato.py` compara os
 * dois motores numa tabela cruzada que inclui os tres estados nos dois idiomas.
 */
export const numero = (valor, casas = 2, { milhar = true, minimo = null, idioma = IDIOMA_PADRAO } = {}) => {
  const modo = convencao(idioma);
  const minimas = minimo === null || minimo > casas ? casas : minimo;
  return formatador(idioma, minimas, casas, agrupamento(milhar, modo)).format(valor);
};

/** Inteiro com separador de milhar e nenhuma casa decimal: 97.905 em pt-BR. */
export const inteiro = (valor, { idioma = IDIOMA_PADRAO } = {}) => numero(valor, 0, { idioma });

/**
 * Percentual JA EM PONTOS PERCENTUAIS, com o sinal: 42,0%.
 *
 * Recebe 42 e nao 0,42, igual ao gemeo em Python: funcao que multiplicasse por dentro erraria por
 * cem em metade das chamadas, calada, e numero cem vezes maior tem a mesma cara de numero certo.
 *
 * `milhar` entrou no passo 6 e FECHA UMA DIVERGENCIA QUE DUROU DOIS PASSOS: o gemeo em Python tem o
 * parametro desde o passo 5 (os sitios em linha nunca agrupavam e as auxiliares sempre agrupavam) e
 * este lado nao tinha. A comparacao de API era por NOME, e por nome os dois eram iguais -- o furo so
 * apareceu quando a comparacao passou a ser por ASSINATURA. Nenhuma chamada da tela passa `milhar`
 * hoje, entao o padrao `true` mantem o texto da tela identico.
 */
export const percentual = (valor, casas = 1, { milhar = true, minimo = null, idioma = IDIOMA_PADRAO } = {}) => `${numero(valor, casas, { milhar, minimo, idioma })}%`;

/** So a data: 31/12/2026 em pt-BR, 12/31/2026 em en-US. */
export const data = (momento, { idioma = IDIOMA_PADRAO } = {}) => _aplicar(convencao(idioma).data, momento);

/** Data e hora: 31/12/2026 23:45 em pt-BR, 12/31/2026 23:45 em en-US. */
export const data_hora = (momento, { idioma = IDIOMA_PADRAO } = {}) => _aplicar(convencao(idioma).data_hora, momento);

/**
 * O carimbo tecnico de um instante UTC: 2026-12-31 23:45:07 em pt-BR.
 *
 * Gemeo de `formato.carimbo_utc`. Nasce nos DOIS runtimes de proposito, com a mesma assinatura: o
 * `milhar` de `percentual` nasceu de um lado so e ficou dois passos invisivel, porque a comparacao
 * de API era por nome. Nenhum consumidor na tela ainda -- o carimbo aparece no documento, e o painel
 * HTML e o passo 8 ou 9 --, e a dívida esta declarada no teste de assinatura.
 *
 * Aceita o texto ISO (como a API o entrega) ou um `Date`. Texto que nao e ISO sai como chegou.
 */
export const carimbo_utc = (momento, { idioma = IDIOMA_PADRAO } = {}) => {
  const padrao = convencao(idioma).carimbo;
  if (momento instanceof Date) return _aplicar(padrao, momento);
  const texto = String(momento);
  const lido = new Date(texto.slice(0, 19));
  if (Number.isNaN(lido.getTime())) return texto;
  return _aplicar(padrao, lido);
};

/**
 * As tres escolhas do CSV entregue ao cliente.
 *
 * O BOM nao muda com o idioma, e isso e decisao: ele diz ao Excel que o arquivo e UTF-8, e sem ele o
 * Excel de qualquer idioma abre acento quebrado. E marca de codificacao, nao convencao de locale.
 */
export const dialeto_csv = (idioma = IDIOMA_PADRAO) => {
  const modo = convencao(idioma);
  return { separador: modo.csv_separador, decimal: modo.csv_decimal, bom: modo.csv_bom };
};
