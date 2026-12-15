// ORACULO DE SAIDA DA TELA DE AUDITORIA.
//
// POR QUE ELE EXISTE, e por que ele e o OPOSTO da guarda que ja havia. `tests/test_idioma_por_analise.py`
// tem uma varredura por expressao regular que reprova quando o JSX le o campo BRUTO de um enum
// (`o.situacao` em vez de `o.situacao_texto`). A auditoria da PR #13 mediu o tamanho dela em quatro
// cenas, cada uma reintroduzindo a leitura do rotulo gravado: o acesso de MEMBRO fica vermelho, e
// desestruturacao (`const { situacao } = o`), chave calculada (`o["situacao"]`) e espalhamento com
// desestruturacao na assinatura (`<X {...o} />` + `function X({ situacao })`) ficam VERDES. As tres sao
// regressao completa do defeito que o passo 4 existiu para matar.
//
// Cobrir mais formas de escrita de JSX nao resolve: esse universo e ilimitado, e um analisador
// sintatico de JavaScript dentro de uma guarda de pytest custaria mais do que protege. Entao a
// pergunta muda de FORMA para SAIDA: com um dossie em que o rotulo GRAVADO difere do codigo, o que a
// tela IMPRIME tem de ser o texto derivado do CODIGO. As tres formas que passam na varredura produzem
// a saida errada sob divergencia -- um oraculo de saida pega as tres de uma vez, e pega tambem a
// quarta forma que ninguem pensou.
//
// COMO: o JSX e transformado por `esbuild` e renderizado por `react-dom/server`, os dois JA
// dependencias do projeto (`frontend/package.json`) -- nenhuma toolchain nova. Nada de navegador:
// `renderToStaticMarkup` nao roda efeito, entao a pagina inteira renderizaria so o estado de carga; o
// que se renderiza aqui sao os componentes de ABA, que recebem o dossie pronto.
//
// Uso: node oraculo_da_tela.mjs <caminho do .jsx> <caminho do .json da cena>
// Saida: JSON {"componentes": {"Nome": "texto renderizado", ...}, "lidos": N}

import { mkdirSync, readFileSync, rmSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import * as esbuild from "esbuild";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

const AQUI = dirname(fileURLToPath(import.meta.url));
const FONTE_DO_JSX = resolve(AQUI, "..", "src");

// Os componentes de aba sao DERIVADOS do proprio JSX, e nao escritos aqui: aba nova com componente
// novo entra no oraculo sozinha. Lista escrita a mao deixaria a aba nova fora da prova em silencio --
// que e a forma exata do defeito que esta serie paga ha seis rodadas.
const USO_DE_ABA = /<([A-Z]\w*)\s+d=\{dossier\}/g;
const PISO_DE_COMPONENTES = 11;

function componentesDeAba(fonte) {
  const nomes = new Set();
  for (const achado of fonte.matchAll(USO_DE_ABA)) nomes.add(achado[1]);
  return [...nomes].sort();
}

async function main() {
  const [caminhoDoJsx, caminhoDaCena] = process.argv.slice(2);
  const fonte = readFileSync(caminhoDoJsx, "utf-8");
  const cena = JSON.parse(readFileSync(caminhoDaCena, "utf-8"));
  const nomes = componentesDeAba(fonte);
  if (nomes.length < PISO_DE_COMPONENTES) {
    throw new Error(`o oraculo achou so ${nomes.length} componente(s) de aba no JSX (piso ${PISO_DE_COMPONENTES}); `
      + "a leitura perdeu o fio e renderizar menos abas deixaria a prova verde sem ter olhado");
  }
  // O JSX nao exporta os componentes de aba (sao locais do modulo). Em vez de reescrever o arquivo no
  // repositorio, a exportacao e acrescentada a uma COPIA em memoria, que e o que o esbuild compila.
  const comExportacao = `${fonte}\nexport { ${nomes.join(", ")} };\n`;
  // `react` e `react-dom` ficam EXTERNOS, e isso nao e detalhe de empacotamento: embutir uma copia de
  // React no pacote daria DUAS instancias -- a do pacote e a deste roteiro --, e o componente que usa
  // `useState` estoura com "Cannot read properties of null" porque o despachante de hooks mora na
  // outra. Medido: `Review` estourava exatamente assim.
  //
  // Com eles externos, o pacote precisa ser um ARQUIVO para o node resolver `react` subindo ate
  // `frontend/node_modules` (um modulo `data:` nao resolve especificador nu). O arquivo vai dentro do
  // proprio `node_modules`, que nao e versionado -- nada de sujeira no repositorio.
  const pasta = resolve(AQUI, "..", "node_modules", ".oraculo-da-tela");
  mkdirSync(pasta, { recursive: true });
  const saida = resolve(pasta, `pacote-${process.pid}.mjs`);
  await esbuild.build({
    stdin: { contents: comExportacao, resolveDir: FONTE_DO_JSX, loader: "jsx", sourcefile: "AuditPage.jsx" },
    bundle: true, outfile: saida, format: "esm", platform: "node", logLevel: "silent",
    external: ["react", "react-dom", "react-dom/server"],
  });
  let modulo;
  try {
    modulo = await import(pathToFileURL(saida).href);
  } finally {
    rmSync(saida, { force: true });
  }

  const componentes = {};
  for (const nome of nomes) {
    const Componente = modulo[nome];
    if (typeof Componente !== "function") {
      throw new Error(`o componente de aba ${nome} nao foi exportado pela copia compilada`);
    }
    let marcado;
    try {
      marcado = renderToStaticMarkup(React.createElement(Componente, {
        d: cena.dossie, id: cena.id || "analise-sintetica",
        onRefresh: () => {}, onSaved: () => {}, onOpenTab: () => {}, busy: false,
      }));
    } catch (erro) {
      // Componente que estoura e reportado COMO ERRO, e nao como texto vazio: texto vazio nao contem
      // a sentinela, entao um estouro silencioso deixaria o oraculo verde sem ter renderizado nada.
      throw new Error(`o componente ${nome} estourou ao renderizar: ${erro && erro.message}`);
    }
    // So o TEXTO: atributo (`data-situacao`, `title`) nao e o que a pessoa le, e o aceite fala do que
    // a tela IMPRIME. Prender atributo aqui faria o oraculo reprovar o `data-testid` que o e2e usa.
    componentes[nome] = marcado.replace(/<[^>]*>/g, "").replace(/&#x27;/g, "'")
      .replace(/&quot;/g, '"').replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">");
  }
  process.stdout.write(JSON.stringify({ componentes, lidos: nomes.length }));
}

main().catch((erro) => {
  process.stderr.write(String(erro && erro.stack ? erro.stack : erro));
  process.exit(1);
});
