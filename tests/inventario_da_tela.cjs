// O EXTRATOR DE LITERAIS DA TELA, e ele existe como arquivo proprio porque o parser e de JavaScript.
//
// POR QUE `@babel/parser` E NAO UM TOKENIZADOR PROPRIO: ele ja esta em `frontend/node_modules`,
// trazido por `@vitejs/plugin-react` -- o mesmo parser que COMPILA a tela e o que a inventaria, entao
// nao ha duas gramaticas de JSX neste repositorio para divergirem em silencio. O plano previa
// tokenizador proprio como alternativa SE ele nao estivesse la; ele esta, e a PR diz qual.
//
// O QUE SAI DAQUI, e cada forma tem um motivo:
//   - `StringLiteral` e `DirectiveLiteral`: a string escrita no fonte;
//   - `JSXText`: o texto ENTRE tags, que nao e string nenhuma na arvore e que um varredor de aspas
//     nao enxerga -- e ele e a maior parte da prosa da tela;
//   - `TemplateElement`: cada pedaco literal de uma crase, pelo `cooked` (o valor depois das
//     sequencias de escape). O pedaco interpolado nao e literal e nao entra.
//
// O CONTEXTO ESTRUTURAL VEM JUNTO, e nao e classificacao de conteudo: ele diz o que ENVOLVE o
// literal -- nome do atributo JSX, nome da propriedade de objeto, ou `import`. Nome de classe de
// estilo ("stat-card") e uma palavra como outra qualquer; o que o separa de prosa e ONDE ele esta.
const parser = require(process.argv[2]);
const fs = require('fs');
const path = require('path');

const IGNORAR = new Set(['loc', 'start', 'end', 'range', 'extra',
                         'leadingComments', 'trailingComments', 'innerComments']);
// Ao menos uma letra -- latina basica ou acentuada. O mesmo criterio do lado Python.
const TEM_LETRA = /[A-Za-z\u00c0-\u024f]/;

const saida = [];
for (const arquivo of process.argv.slice(3)) {
  const fonte = fs.readFileSync(arquivo, 'utf8');
  const arvore = parser.parse(fonte, {sourceType: 'module', plugins: ['jsx']});
  const nome = path.basename(arquivo);

  const visitar = (no, contexto, dono) => {
    if (no === null || typeof no !== 'object') return;
    if (Array.isArray(no)) { for (const filho of no) visitar(filho, contexto, dono); return; }
    if (typeof no.type !== 'string') return;

    let aqui = contexto;
    let agora = dono;
    if (no.type === 'FunctionDeclaration' && no.id) agora = no.id.name;
    if (no.type === 'VariableDeclarator' && no.id && no.id.name && no.init &&
        (no.init.type === 'ArrowFunctionExpression' || no.init.type === 'FunctionExpression'))
      agora = no.id.name;
    if (no.type === 'JSXAttribute' && no.name) aqui = 'atributo:' + (no.name.name || '');
    if (no.type === 'ImportDeclaration' || no.type === 'ExportNamedDeclaration') aqui = 'import';
    if (no.type === 'ObjectProperty' && no.key && (no.key.name || no.key.value))
      aqui = 'propriedade:' + (no.key.name || no.key.value);

    let texto = null;
    if (no.type === 'StringLiteral' || no.type === 'DirectiveLiteral') texto = no.value;
    else if (no.type === 'JSXText') { texto = no.value; aqui = 'texto-jsx'; }
    else if (no.type === 'TemplateElement') texto = no.value.cooked;
    if (texto !== null && TEM_LETRA.test(texto))
      saida.push([nome, no.loc.start.line, texto, aqui, agora]);

    for (const chave of Object.keys(no)) {
      if (IGNORAR.has(chave)) continue;
      // A CHAVE de uma propriedade nao herda o contexto que ela mesma acabou de nomear: senao
      // `{className: "x"}` faria o literal `className` passar por nome de estilo.
      visitar(no[chave], no.type === 'ObjectProperty' && chave === 'key' ? contexto : aqui, agora);
    }
  };
  visitar(arvore.program, '', '');
}
process.stdout.write(JSON.stringify(saida));
