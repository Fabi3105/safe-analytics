// ORACULO DE SAIDA DO PAINEL HTML EXPORTADO: o texto que o painel IMPRIME, sem navegador.
//
// POR QUE ELE EXISTE. O painel exportado e o unico entregavel do produto que so existe RENDERIZADO:
// o arquivo que o cliente abre leva o dado num `<script type="application/json">` e o texto nasce
// quando o `painel.jsx` roda. Ler o payload -- que e o que `tests/pseudo_idioma.py::_produzir_painel`
// faz -- alcanca o conteudo e NAO alcanca o cromo (o rotulo "registros", a frase da fotografia, o
// rodape): esses o componente desenha em tempo de execucao. Uma PR que migra justamente o cromo
// precisa de uma testemunha que o VEJA.
//
// POR QUE NAO PLAYWRIGHT, e isto e medida e nao preferencia: o plano do pos-passo 7 previa o
// Playwright que `frontend/e2e/jornada.mjs` usa, e a E1 mediu que o CI NAO roda o e2e de proposito --
// esta escrito no proprio fluxo de trabalho que ele dirige o Edge numa tela de verdade e que no
// runner reprovaria por ambiente e nao por defeito do programa --, e a trava do CI reprova qualquer
// teste pulado. Uma testemunha de DOM presa a navegador seria vermelha ou pulada no CI, e as duas
// sao proibidas aqui.
//
// COMO: o JSX e transformado por `esbuild` e renderizado por `react-dom/server`, os dois JA
// dependencias do projeto (`frontend/package.json`) -- nenhuma toolchain nova. E o mesmo caminho de
// `frontend/prova/oraculo_da_tela.mjs`, e o motivo de ser o mesmo esta escrito la.
//
// O QUE ELE NAO ALCANCA, dito aqui para ninguem procurar no lugar errado:
//
//   1. EFEITO NAO RODA. `renderToStaticMarkup` nao executa `useEffect`, entao o grafico sai como a
//      caixa vazia que o `Chart.jsx` monta antes de o echarts desenhar. O texto de eixo, de serie e
//      de fatia continua inalcancavel -- e ele ja estava, por ser DESENHADO dentro do PNG/canvas, e
//      esta declarado assim desde o passo 5 (veja `tests/pinos_graficos.py`).
//   2. ATRIBUTO NAO E TEXTO. So o texto entre tags sai daqui. `aria-label`, `alt` e `title` sao texto
//      de leitor -- de leitor de tela, de imagem que nao carregou -- e NAO aparecem nesta medida;
//      quem os cobre e o pino de fonte de `tests/pinos_painel.py`.
//   3. INTERACAO NAO ACONTECE. O estado inicial e o unico medido: trocar o tema ou imprimir e clique,
//      e clique precisa de navegador.
//
// Uso: node oraculo_do_painel.mjs <caminho do painel.jsx> <caminho do .json do payload>
// Saida: JSON {"nos": ["painel\t<texto>", ...], "lidos": N}

import { mkdirSync, readFileSync, rmSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import * as esbuild from "esbuild";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

const AQUI = dirname(fileURLToPath(import.meta.url));
const FONTE_DO_JSX = resolve(AQUI, "..", "src");

// A LINHA DE MONTAGEM, congelada por IGUALDADE e nao por expressao regular larga. O modulo do painel
// termina montando a si mesmo no `document`, e montar e justamente o que nao da para fazer aqui: o
// que este roteiro quer e o COMPONENTE. Tirar a linha de uma COPIA em memoria e o mesmo recurso que o
// oraculo da tela usa para exportar componente local -- e, como la, o arquivo do repositorio nao e
// tocado. Se a linha mudar, este roteiro REPROVA ALTO em vez de renderizar outra coisa: casar por
// padrao frouxo deixaria o dia em que ela mudasse passar como "nada para remover".
const MONTAGEM = 'createRoot(document.getElementById("raiz")).render(<Viewer />);';

// O ELEMENTO DE DADO, pelo mesmo id que `exportacao.dashboard_html` escreve no HTML. O modulo do
// painel le este id NO CORPO DO MODULO (`const data = JSON.parse(...)`), antes de qualquer
// componente existir, e por isso o `document` sintetico precisa existir ANTES do import.
const ID_DOS_DADOS = "dados";

// O PISO DE NOS: abaixo disto o oraculo REPROVA em vez de devolver vazio.
//
// O numero e UM de proposito, pelo mesmo motivo de `pseudo_idioma.PISO_DE_FOLHAS`: o que este piso
// responde e "o oraculo renderizou alguma coisa?", e qualquer numero maior seria um segundo pino sem
// medida por tras. O tamanho de verdade de cada painel e pinado por igualdade pelo golden, do lado
// Python, que e onde ele tem instrumento.
const PISO_DE_NOS = 1;

// O PREFIXO `parte<tab>texto`, o mesmo do extrator do golden e o mesmo que `_produzir_painel` usa.
// A uniformidade e exigencia e nao enfeite: ela e o que deixa `pseudo_idioma.sobras` ser UMA funcao.
const PARTE = "painel";

const TAG = /<[^>]*>/g;

/** O texto entre tags, na ordem, com as cinco entidades que o React escreve desfeitas. */
function nosDeTexto(marcado) {
  return marcado
    .split(TAG)
    .map((pedaco) =>
      pedaco
        .replace(/&quot;/g, '"')
        .replace(/&#x27;/g, "'")
        .replace(/&lt;/g, "<")
        .replace(/&gt;/g, ">")
        .replace(/&amp;/g, "&"),
    )
    .filter((pedaco) => pedaco.trim() !== "")
    .map((pedaco) => `${PARTE}\t${pedaco}`);
}

async function main() {
  const [caminhoDoJsx, caminhoDoPayload] = process.argv.slice(2);
  const fonte = readFileSync(caminhoDoJsx, "utf-8");
  if (!fonte.includes(MONTAGEM)) {
    throw new Error(
      `a linha de montagem do painel mudou: ${MONTAGEM}. Este roteiro a remove de uma copia em `
        + "memoria para poder renderizar o componente; casar por padrao frouxo deixaria passar como "
        + "'nada para remover' e o oraculo renderizaria outra coisa",
    );
  }
  const payload = readFileSync(caminhoDoPayload, "utf-8");
  // O `document` SINTETICO, e so o que o modulo do painel usa dele. Nada de DOM de verdade: o
  // componente e renderizado para TEXTO, e `renderToStaticMarkup` nao toca em elemento nenhum.
  globalThis.document = {
    getElementById: (id) => (id === ID_DOS_DADOS ? { textContent: payload } : null),
    documentElement: { setAttribute() {}, removeAttribute() {} },
  };
  const comExportacao = `${fonte.replace(MONTAGEM, "")}\nexport { Viewer };\n`;
  // `react` e `react-dom` ficam EXTERNOS pelo motivo medido em `oraculo_da_tela.mjs`: embutir uma
  // copia daria DUAS instancias e o componente com `useState` estouraria no despachante de hooks.
  // E, por isso, o pacote precisa ser ARQUIVO -- um modulo `data:` nao resolve especificador nu.
  const pasta = resolve(AQUI, "..", "node_modules", ".oraculo-do-painel");
  mkdirSync(pasta, { recursive: true });
  const saida = resolve(pasta, `pacote-${process.pid}.mjs`);
  await esbuild.build({
    stdin: { contents: comExportacao, resolveDir: FONTE_DO_JSX, loader: "jsx", sourcefile: "painel.jsx" },
    bundle: true, outfile: saida, format: "esm", platform: "node", logLevel: "silent",
    external: ["react", "react-dom", "react-dom/server"],
  });
  let modulo;
  try {
    modulo = await import(pathToFileURL(saida).href);
  } finally {
    rmSync(saida, { force: true });
  }
  if (typeof modulo.Viewer !== "function") {
    throw new Error("o componente do painel nao foi exportado pela copia compilada");
  }
  let marcado;
  try {
    marcado = renderToStaticMarkup(React.createElement(modulo.Viewer));
  } catch (erro) {
    // Estouro e reportado COMO ERRO, e nao como texto vazio: texto vazio passaria em qualquer
    // comparacao que nao fosse por igualdade, e e exatamente a forma de "verde a vazio" que esta
    // serie ja pagou mais de uma vez.
    throw new Error(`o painel estourou ao renderizar: ${erro && erro.message}`);
  }
  const nos = nosDeTexto(marcado);
  if (nos.length < PISO_DE_NOS) {
    throw new Error(
      `o oraculo renderizou o painel e nao achou no de texto nenhum (piso ${PISO_DE_NOS}). `
        + "Oraculo que devolve vazio faz toda prova que depende dele passar verde sobre nada",
    );
  }
  process.stdout.write(JSON.stringify({ nos, lidos: nos.length }));
}

main().catch((erro) => {
  process.stderr.write(String(erro && erro.stack ? erro.stack : erro));
  process.exit(1);
});
