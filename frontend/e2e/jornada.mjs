// Teste de tela da jornada, no Edge sem janela, com dados sinteticos. Rode por scripts/e2e.py.
// Cobre: cofre, cruzamento por campo comum com sugestao automatica, salvar e usar modelo com troca de
// arquivo, analise de um arquivo, remover e restaurar painel, perguntas com ficha tecnica, scripts
// Python e SQL, calculadora de amostra, funil, mapa, bloqueio do cofre e a tela de auditoria.
// Todo localizador e data-testid, entao mudar a redacao da tela nao quebra o teste. A asercao compara
// a tela com o valor BRUTO que a API devolveu, sem traduzir e sem normalizar. Onde fica a fronteira,
// medido e nao suposto: este arquivo pega transformacao de RENDERIZACAO, ou seja, a tela mostrando
// diferente do que a API devolveu. Ele NAO pega renomeacao de IDENTIDADE: trocar o rotulo dentro da
// API move os dois lados da comparacao juntos, e o e2e segue verde. Quem pega renomeacao e
// tests/test_e2e_sem_rotulo.py, pela guarda de premissa.
// Desde o passo 4 do roteiro de i18n a identidade e independente de idioma: a tela expoe
// data-situacao, data-status e data-decisao com o CODIGO, e o dossie traz codigo em cada campo de
// enum. Entao nao ha mais nenhum rotulo em portugues escrito neste arquivo -- a divida inventariada
// do Conforme saiu junto com a linha que a exigia. Promessa em comentario nao vale: o que garante
// e o teste, e e ele que tem canario para nao ficar cego.
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright-core";

const [python, work, dados] = process.argv.slice(2);
const results = [];
const step = async (name, action) => {
  const start = Date.now();
  try {
    await action();
    results.push({ etapa: name, ok: true, segundos: Math.round((Date.now() - start) / 1000) });
  } catch (error) {
    results.push({ etapa: name, ok: false, erro: String(error.message || error).split("\n")[0].slice(0, 200) });
    throw error;
  }
};

fs.rmSync(path.join(work, "workspace"), { recursive: true, force: true });
const app = spawn(python, ["-B", "-X", "utf8", "-m", "safe_analytics.app", "--workspace", path.join(work, "workspace"), "--sem-janela"], { cwd: work });
let stderr = "";
app.stderr.on("data", (d) => { stderr += d; });
const url = await new Promise((resolve, reject) => {
  const timer = setTimeout(() => reject(new Error("o servidor nao iniciou: " + stderr.slice(-300))), 180000);
  app.stdout.on("data", (d) => { const m = String(d).match(/http:\/\/127\.0\.0\.1:\d+\/entrar\?t=\S+/); if (m) { clearTimeout(timer); resolve(m[0]); } });
});
const browser = await chromium.launch({ channel: "msedge", headless: true });
const context = await browser.newContext({ viewport: { width: 1366, height: 1000 }, acceptDownloads: true });
const page = await context.newPage();
page.setDefaultTimeout(120000);
const pageErrors = [];
page.on("pageerror", (e) => pageErrors.push(e.message.slice(0, 160)));
// Nada sai do computador: qualquer pedido que nao seja para o servidor local reprova.
const external = [];
page.on("request", (request) => { if (!request.url().startsWith("http://127.0.0.1")) external.push(request.url().slice(0, 80)); });

// Pergunta a propria API do programa, para comparar a tela com o dado que a tela deveria mostrar.
const apiGet = (endpoint) => page.evaluate((alvo) => fetch(alvo, { credentials: "same-origin" }).then((response) => response.json()), endpoint);
const REVISOR = "Auditor do teste";
let analiseId = "";

// A janela de arquivos identifica cada item pelo caminho; o caminho e dado, nao redacao da tela.
const trail = (folder) => {
  const resolved = path.resolve(folder);
  const root = path.parse(resolved).root;
  const steps = [root];
  let current = root;
  for (const part of resolved.slice(root.length).split(path.sep).filter(Boolean)) {
    current = path.join(current, part);
    steps.push(current);
  }
  return steps;
};
const marcarArquivo = (file) => page.getByTestId(`navegador-marcar-${path.join(path.resolve(dados), file).toLowerCase()}`);
async function goTo(folder) {
  // A janela de arquivos comeca nas unidades: entra pasta por pasta ate os dados.
  const back = page.getByTestId("navegador-voltar").first();
  while (await back.isEnabled().catch(() => false)) { await back.click(); await page.waitForTimeout(150); }
  for (const item of trail(folder)) {
    await page.getByTestId(`navegador-item-${item.toLowerCase()}`).first().click();
    await page.waitForTimeout(250);
  }
}
async function addFile(file) {
  await goTo(dados);
  await marcarArquivo(file).check();
  await page.getByTestId("cruzar-confirmar-fonte").click();
}

async function newAnalysis() {
  await page.getByTestId("nav-home").click();
  await page.getByTestId("home-nova").click();
}

async function untilName() {
  // Protecao de dados pessoais e demais passos ate o nome da analise.
  for (let i = 0; i < 8 && !(await page.getByTestId("analise-nome").count()); i += 1) {
    const protect = page.getByTestId("privacidade-proteger");
    if (await protect.count()) await protect.first().click();
    for (const id of ["fonte-continuar", "privacidade-continuar"]) {
      const next = page.getByTestId(id);
      if ((await next.count()) && (await next.last().isEnabled())) { await next.last().click(); break; }
    }
    await page.waitForTimeout(700);
  }
}

// Escolhe a opcao de um select pelo texto do item, usado so onde o item e dado da base (nome de coluna).
const pickOption = async (select, wanted, exact = false) => {
  await select.waitFor();
  const labels = (await select.locator("option").allTextContents()).map((item) => item.trim());
  const matches = (item) => (exact ? item.toLowerCase() === wanted.toLowerCase() : item.toLowerCase().startsWith(wanted.toLowerCase()));
  const index = labels.findIndex(matches);
  if (index < 0) throw new Error(`opção "${wanted}" não encontrada: ${labels.join(" | ").slice(0, 160)}`);
  await select.selectOption({ index });
};
const errorText = async () => (await page.getByTestId("erro").first().innerText()).slice(0, 160);
const waitForAnswer = async (before) => {
  await page.waitForFunction((n) => document.querySelectorAll('[data-testid="resposta"]').length > n || document.querySelector('[data-testid="erro"]'), before);
};

try {
  await step("cofre e identificacao", async () => {
    await page.goto(url);
    await page.getByTestId("senha").fill("frase-e2e-validacao-1");
    await page.getByTestId("senha-confirmar").fill("frase-e2e-validacao-1");
    await page.getByTestId("cofre-enviar").click();
    await page.getByTestId("identificacao-analista").first().fill("Teste");
    await page.getByTestId("identificacao-empresa").fill("Sintetica");
    await page.getByTestId("identificacao-enviar").click();
    await page.getByTestId("home-comecar").click();
  });

  await step("cruzamento por campo comum com sugestao automatica", async () => {
    await page.getByTestId("fonte-aba-cruzar").click();
    await page.getByTestId("cruzar-modo-nivel").click();
    for (const [index, file] of ["emprego.csv", "energia.csv", "eleicao.csv"].entries()) {
      if (index) await page.getByTestId("cruzar-adicionar-fonte").click();
      await addFile(file);
      await page.getByTestId(`cruzar-fonte-${file.replace(".csv", "")}`).waitFor();
    }
    await page.getByTestId("nivel-sugerir").click();
    const hints = page.getByTestId("nivel-explicacao").locator("li");
    await hints.first().waitFor();
    const lidos = await hints.allInnerTexts();
    if (!lidos.some((item) => item.includes("traduzidos pelo cadastro de energia"))) throw new Error("sugestao sem traducao: " + lidos.join(" | "));
    const eleicao = page.getByTestId("nivel-fonte-eleicao");
    await eleicao.getByTestId("nivel-filtro-abrir").click();
    await eleicao.getByTestId("nivel-abrir-coluna").selectOption("NM_VOTAVEL");
    await eleicao.getByTestId("nivel-abrir-medida").selectOption("QT_VOTOS");
    await page.getByTestId("cruzar-verificar").click();
    const result = page.getByTestId("cruzar-resultado");
    await result.waitFor();
    if (!(await result.innerText()).includes("Todas as fontes encontraram o campo comum")) throw new Error("verificacao: " + (await result.innerText()).slice(0, 200));
  });

  await step("grafia diferente: sugestao aceita pelo analista", async () => {
    const box = page.getByTestId("nivel-sem-traducao").first();
    await box.waitFor();
    const pick = box.getByTestId("nivel-equivalencia").first();
    if (!(await pick.isChecked())) await pick.check();
    await box.getByTestId("nivel-aceitar-equivalencias").click();
    await page.getByTestId("nivel-sem-traducao").first().waitFor({ state: "detached" });
    const linha = await page.getByTestId("cruzar-linha-eleicao").innerText();
    if (!linha.includes("100%")) throw new Error("cobertura depois de aceitar: " + linha);
  });

  await step("salvar modelo de cruzamento", async () => {
    await page.getByTestId("modelo-nome").fill("Municipios teste");
    await page.getByTestId("modelo-salvar").click();
    await page.getByTestId("modelo-salvo").waitFor();
  });

  await step("executar a analise do cruzamento", async () => {
    await page.getByTestId("cruzar-continuar").click();
    await page.waitForTimeout(1200);
    await untilName();
    await page.getByTestId("analise-nome").fill("Municipios");
    await page.getByTestId("analise-executar").click();
    await page.getByTestId("tela-colunas").or(page.getByTestId("tela-foco")).first().waitFor();
    if (await page.getByTestId("tela-colunas").count()) await page.getByTestId("colunas-continuar").click();
    await page.getByTestId("tela-foco").waitFor();
    await page.getByTestId("foco-padrao").click();
    await page.getByTestId("painel").first().waitFor();
  });

  await step("dicionario de dados", async () => {
    await page.getByTestId("dicionario-abrir").click();
    await goTo(dados);
    await marcarArquivo("dicionario.csv").check();
    await page.getByTestId("dicionario-aplicar").click();
    await page.getByTestId("dicionario-aviso").waitFor();
    const texto = await page.locator("body").innerText();
    if (!texto.includes("Salario mensal do vinculo")) throw new Error("descricao nao apareceu nos nomes");
  });

  await step("usar o modelo e trocar um arquivo", async () => {
    await newAnalysis();
    await page.getByTestId("fonte-aba-cruzar").click();
    await page.getByTestId("modelo-usar").first().click();
    await page.getByTestId("modelo-carregado").waitFor();
    await page.getByTestId("cruzar-trocar-emprego").click();
    await addFile("emprego_mes2.csv");
    await page.getByTestId("cruzar-verificar").click();
    const result = page.getByTestId("cruzar-resultado");
    await result.waitFor();
    if (!(await result.innerText()).includes("Todas as fontes encontraram o campo comum")) throw new Error("verificacao do modelo falhou");
  });

  await step("analise de um arquivo, remover e restaurar painel", async () => {
    await newAnalysis();
    await page.getByTestId("fonte-aba-arquivo").click();
    await goTo(dados);
    await marcarArquivo("vendas.csv").check();
    await untilName();
    await page.getByTestId("analise-nome").fill("Vendas");
    await page.getByTestId("analise-executar").click();
    await page.getByTestId("tela-colunas").or(page.getByTestId("tela-foco")).first().waitFor();
    if (await page.getByTestId("tela-colunas").count()) await page.getByTestId("colunas-continuar").click();
    await page.getByTestId("tela-foco").waitFor();
    await page.getByTestId("foco-padrao").click();
    await page.getByTestId("painel").first().waitFor();
    const before = await page.getByTestId("painel").count();
    await page.getByTestId("painel").first().getByTestId("painel-remover").click();
    await page.getByTestId("remover-confirmacao").getByTestId("remover-confirmar").click();
    await page.waitForFunction((n) => document.querySelectorAll('[data-testid="painel"]').length === n - 1, before);
    await page.getByTestId("removidos-abrir").click();
    await page.getByTestId("removidos-restaurar").first().click();
    await page.waitForFunction((n) => document.querySelectorAll('[data-testid="painel"]').length === n, before);
  });

  await step("analise em ingles: a opcao da tela chega ao que fica gravado", async () => {
    // A OPCAO E ALIMENTADA PELA API, entao a lista nao e escrita aqui: o teste pergunta quais idiomas
    // o produto oferece e escolhe um que NAO seja o padrao. Com um codigo escrito no teste, o dia em
    // que o produto parasse de oferecer `en-US` daria falha de "opcao inexistente" em vez de dizer que
    // o idioma sumiu.
    const oferecidos = await apiGet("/api/idiomas");
    const outro = oferecidos.idiomas.find((code) => code !== oferecidos.padrao);
    if (!outro) throw new Error("a API nao oferece nenhum idioma alem do padrao");

    await newAnalysis();
    await page.getByTestId("fonte-aba-arquivo").click();
    await goTo(dados);
    await marcarArquivo("vendas.csv").check();
    await untilName();
    // O NOME DA ANALISE E O MESMO NOS DOIS IDIOMAS, de proposito: ele e dado AUTORAL e nao texto do
    // produto, entao ele NAO e traduzido -- e usar o mesmo nome e o que faz a comparacao medir idioma.
    await page.getByTestId("analise-nome").fill("Vendas EN");
    await page.getByTestId("idioma").selectOption(outro);
    await page.getByTestId("analise-executar").click();
    await page.getByTestId("tela-colunas").or(page.getByTestId("tela-foco")).first().waitFor();
    if (await page.getByTestId("tela-colunas").count()) await page.getByTestId("colunas-continuar").click();
    await page.getByTestId("tela-foco").waitFor();
    await page.getByTestId("foco-padrao").click();
    await page.getByTestId("painel").first().waitFor();

    // A CONFERENCIA E PELO VALOR BRUTO DA API, e nao por texto na tela nem por dicionario: o que
    // interessa e o que ficou GRAVADO na analise. Comparar o rotulo da tela mediria a tela.
    const analises = await apiGet("/api/analises");
    const criada = analises.find((item) => item.nome === "Vendas EN");
    if (!criada) throw new Error("a analise em ingles nao aparece na lista da API");
    const gravada = await apiGet(`/api/analises/${criada.id}`);
    if (gravada.idioma !== outro) throw new Error(`a API devolveu idioma ${gravada.idioma}, esperado ${outro}`);
    // E A OUTRA DIRECAO: a analise criada sem escolher idioma ficou com o padrao. Sem isto, um
    // produto que gravasse `en-US` em tudo passaria neste passo.
    const emPortugues = analises.find((item) => item.nome === "Vendas");
    if (!emPortugues) throw new Error("nao achei a analise anterior para comparar");
    const outraGravada = await apiGet(`/api/analises/${emPortugues.id}`);
    if (outraGravada.idioma !== oferecidos.padrao) {
      throw new Error(`a analise sem escolha ficou com ${outraGravada.idioma}, esperado ${oferecidos.padrao}`);
    }

    // DEVOLVE A TELA PARA A ANALISE ANTERIOR, e isto nao e cosmetico: os passos desta jornada
    // compartilham a analise ABERTA, e o proximo deles muda o minimo de grupo e depois confere que a
    // escolha ficou salva. Sem esta volta, ele mudaria o minimo da analise INGLESA e conferiria na
    // portuguesa -- e falharia com "a escolha nao ficou salva", que e uma mensagem verdadeira sobre a
    // analise errada. Medido: foi exatamente o que aconteceu quando este passo entrou.
    await page.getByTestId("nav-home").click();
    await page.getByTestId("home-analise-Vendas").click();
    await page.getByTestId("painel").first().waitFor();
  });

  await step("protecao de grupos pequenos", async () => {
    await page.getByTestId("sigilo-minimo").selectOption("5");
    await page.waitForFunction(() => {
      const select = document.querySelector('[data-testid="sigilo-minimo"]');
      return select?.value === "5" && !select.disabled;
    });
    // Sai e volta para a analise: a escolha fica guardada no cofre.
    await page.getByTestId("nav-home").click();
    await page.getByTestId("home-analise-Vendas").click();
    await page.getByTestId("sigilo-minimo").waitFor();
    if ((await page.getByTestId("sigilo-minimo").inputValue()) !== "5") throw new Error("a escolha nao ficou salva");
  });

  await step("perguntas com modelos e graficos avancados", async () => {
    await page.getByTestId("perguntar").click();
    await page.getByTestId("tela-perguntas").waitFor();
    const ask = async (tipo, medida, campos) => {
      const before = await page.getByTestId("resposta").count();
      await page.getByTestId("pergunta-tipo").selectOption(tipo);
      if (medida) await page.getByTestId("pergunta-medida").selectOption(medida);
      for (const [campo, option] of campos) await pickOption(page.getByTestId(campo).first(), option);
      await page.getByTestId("pergunta-responder").click();
      await waitForAnswer(before);
      if (await page.getByTestId("erro").count()) throw new Error(`${tipo}: ${await errorText()}`);
      await page.getByTestId("resposta").first().locator("canvas").first().waitFor();
    };
    await ask("benford", null, [["pergunta-campo-valor", "Pre"]]);
    await ask("perfis", null, [["pergunta-campo-entidade", "Pedido"]]);
    await ask("comparar", "media", [["pergunta-medida-coluna", "Nota"], ["pergunta-campo-grupo", "Região"]]);
    await ask("relacao", "media", [["pergunta-medida-coluna", "Nota"], ["pergunta-campo-x", "Pre"]]);
    await ask("concentracao", "soma", [["pergunta-medida-coluna", "Pre"], ["pergunta-campo-grupo", "Produto"]]);
    // Ficha tecnica e os dois scripts de reproducao (Python e SQL).
    const latest = page.getByTestId("resposta").first();
    await latest.getByTestId("resposta-ficha").click();
    if (!(await latest.getByTestId("resposta-ficha-conteudo").innerText()).includes("Registros")) throw new Error("ficha técnica sem contagens");
    for (const [botao, ending, marker] of [["resposta-script-python", ".py", "read_parquet"], ["resposta-script-sql", ".sql", "CREATE OR REPLACE VIEW dados"]]) {
      const [download] = await Promise.all([page.waitForEvent("download"), latest.getByTestId(botao).click()]);
      if (!download.suggestedFilename().endsWith(ending)) throw new Error(`${botao}: nome ${download.suggestedFilename()}`);
      const conteudo = fs.readFileSync(await download.path(), "utf-8");
      if (!conteudo.includes(marker)) throw new Error(`${botao} sem a leitura da base`);
    }
    // Calculadora de tamanho de amostra: valores padrao dao um n por grupo.
    const calculator = page.getByTestId("amostra");
    await calculator.getByTestId("amostra-abrir").click();
    await calculator.getByTestId("amostra-calcular").click();
    await calculator.getByTestId("amostra-resultado").waitFor();
    // Para conferencia visual: E2E_FOTOS aponta uma pasta que recebe a imagem das respostas.
    if (process.env.E2E_FOTOS) await page.screenshot({ path: path.join(process.env.E2E_FOTOS, "perguntas.png"), fullPage: true });
    await page.getByTestId("perguntas-voltar").first().click();
  });

  await step("funil de etapas e mapa por estado", async () => {
    await page.getByTestId("perguntar").click();
    await page.getByTestId("tela-perguntas").waitFor();
    const before = await page.getByTestId("resposta").count();
    const tipo = page.getByTestId("pergunta-tipo");
    await tipo.selectOption("funil");
    const stages = page.getByTestId("funil-etapas");
    for (const [index, value] of ["1", "4"].entries()) {
      await stages.getByTestId("funil-adicionar-etapa").click();
      await pickOption(stages.getByTestId("condicao-coluna").nth(index), "Nota");
      await stages.getByTestId("condicao-op").nth(index).selectOption(">=");
      await stages.getByTestId("condicao-valor").nth(index).fill(value);
    }
    await page.getByTestId("pergunta-responder").click();
    await waitForAnswer(before);
    if (await page.getByTestId("erro").count()) throw new Error(`funil: ${await errorText()}`);
    const answer = page.getByTestId("resposta").first();
    await answer.locator("canvas").first().waitFor();
    if (!(await answer.innerText()).includes("chegam a")) throw new Error("funil sem a frase de conversão");
    if (process.env.E2E_FOTOS) await answer.screenshot({ path: path.join(process.env.E2E_FOTOS, "funil.png") });
    // Comparacao por UF vai ao painel, e no painel o tipo de grafico muda para o mapa.
    const count = await page.getByTestId("resposta").count();
    await tipo.selectOption("comparar");
    await page.getByTestId("pergunta-medida").selectOption("contagem");
    await pickOption(page.getByTestId("pergunta-campo-grupo").first(), "uf", true);
    await page.getByTestId("pergunta-responder").click();
    await waitForAnswer(count);
    if (await page.getByTestId("erro").count()) throw new Error(`uf: ${await errorText()}`);
    await page.getByTestId("resposta").first().getByTestId("resposta-adicionar-painel").click();
    await page.getByTestId("perguntas-voltar").first().click();
    const mapa = page.locator('option[value="mapa"]');
    const chooser = page.getByTestId("painel-tipo-grafico").filter({ has: mapa }).first();
    await chooser.waitFor();
    await chooser.selectOption("mapa");
    const card = page.getByTestId("painel").filter({ has: mapa }).first();
    await card.locator("canvas").first().waitFor();
    await page.waitForTimeout(800);
    if (await card.getByTestId("mapa-falhou").count()) throw new Error("mapa não desenhado");
    if (process.env.E2E_FOTOS) await card.screenshot({ path: path.join(process.env.E2E_FOTOS, "mapa.png") });
  });

  await step("preparar dados com coluna calculada", async () => {
    await page.getByTestId("preparar-abrir").click();
    const card = page.getByTestId("preparar");
    await card.getByTestId("preparar-nova-calculada").click();
    await card.getByTestId("preparar-calculada-nome").fill("nota_dobro");
    await card.getByTestId("preparar-calculada-formula").fill("nota * 2");
    await card.getByTestId("preparar-justificativa").fill("Teste de tela");
    await card.getByTestId("preparar-aplicar").click();
    await page.getByTestId("preparar").waitFor({ state: "detached", timeout: 240000 });
    if (await page.getByTestId("erro").count()) throw new Error(`preparo: ${await errorText()}`);
  });

  await step("corrigir dados por regra a partir da navegacao", async () => {
    await page.getByTestId("corrigir-abrir").click();
    const card = page.getByTestId("corrigir");
    const cell = card.getByTestId("corrigir-celula").first();
    await cell.waitFor({ timeout: 120000 });
    await cell.click();
    await card.getByTestId("corrigir-todos").click();
    const aba = card.getByTestId("corrigir-aba-regras");
    if (!(await aba.innerText()).includes("(1)")) throw new Error("a correcao nao virou uma regra: " + (await aba.innerText()));
    await aba.click();
    await card.getByTestId("corrigir-justificativa").fill("Teste de tela");
    await card.getByTestId("corrigir-aplicar").click();
    await card.getByTestId("corrigir-ultima-aplicacao").waitFor({ timeout: 240000 });
    if (await page.getByTestId("erro").count()) throw new Error(`correcoes: ${await errorText()}`);
    await card.getByTestId("corrigir-fechar").click();
  });

  await step("atualizacao guiada compara as perguntas", async () => {
    await page.getByTestId("atualizar-abrir").click();
    const card = page.getByTestId("atualizar");
    await card.getByTestId("atualizar-executar").click();
    await card.getByTestId("atualizar-resultado").waitFor({ timeout: 240000 });
    if ((await card.getByTestId("atualizar-pergunta").count()) < 1) throw new Error("atualização sem perguntas comparadas");
    await card.getByTestId("atualizar-fechar").click();
  });

  await step("bloquear o cofre e voltar com a senha", async () => {
    await page.getByTestId("bloquear").click();
    await page.getByTestId("tela-cofre").waitFor();
    await page.getByTestId("senha").fill("frase-e2e-validacao-1");
    await page.getByTestId("cofre-enviar").click();
    await page.getByTestId("bloquear").or(page.getByTestId("identificacao-analista").first()).first().waitFor();
  });

  await step("auditoria-gerar", async () => {
    // Ao reabrir o cofre o programa volta a pedir a identificacao: confirma a que ja esta no cofre.
    if (await page.getByTestId("identificacao-analista").count()) await page.getByTestId("identificacao-enviar").click();
    // A aba Auditoria so existe fora do nivel guiado: o nivel escolhido aqui fica salvo nas preferencias.
    await page.getByTestId("nivel").waitFor();
    await page.getByTestId("nivel").selectOption("avancado");
    await page.getByTestId("nav-auditoria").click();
    const resumo = await apiGet("/api/auditoria");
    const alvo = (resumo.analises || []).find((item) => item.nome === "Vendas");
    if (!alvo) throw new Error("a analise do teste nao aparece na auditoria");
    analiseId = alvo.id;
    await page.getByTestId("auditoria-analise").selectOption(analiseId);
    await page.getByTestId("auditoria-gerar").click();
    await page.getByTestId("auditoria-dossie").waitFor({ timeout: 300000 });
    if (await page.getByTestId("erro").count()) throw new Error(`dossie: ${await errorText()}`);
  });

  await step("auditoria-ler", async () => {
    // O valor esperado vem bruto da API: nada e traduzido nem normalizado aqui.
    const { dossie } = await apiGet(`/api/auditoria/${analiseId}`);
    if (!dossie) throw new Error("a API nao devolveu o dossie");
    const parecer = page.getByTestId("parecer-situacao");
    // IGUALDADE DIRETA com `situacao_texto`, e nao com `situacao`. `situacao_texto` e o MESMO texto
    // que o documento imprime (`identidade.para_documento`), e e esse o aceite do passo 6: a tela
    // imprime o que o documento imprime, pela mesma funcao. Comparar com o rotulo GRAVADO prenderia
    // o e2e ao campo cru -- o campo que a tela nao le mais --, e a divergencia entre tela e documento
    // voltaria a passar por aqui calada.
    const naTela = (await parecer.innerText()).trim();
    if (naTela !== dossie.parecer.situacao_texto) throw new Error(`parecer na tela "${naTela}" e na API "${dossie.parecer.situacao_texto}"`);
    // Identidade, e nao redacao: o atributo tem de ser o codigo que a API devolveu. Esta asercao
    // sobrevive a traducao da tela, e e ela que quebra se alguem derivar o atributo do rotulo.
    const codigoNaTela = await parecer.getAttribute("data-situacao");
    if (codigoNaTela !== dossie.parecer.codigo) throw new Error(`codigo na tela "${codigoNaTela}" e na API "${dossie.parecer.codigo}"`);
    // Contado por codigo, nao por rotulo: nenhum portugues escrito aqui.
    const conformes = dossie.checklist.filter((item) => item.codigo === "conforme").length;
    if (conformes !== dossie.parecer.checklist_codigo.conforme) throw new Error("a API conta conformes diferente do proprio checklist");
    const checklist = (await page.getByTestId("checklist-conforme").innerText()).trim();
    if (checklist !== `${conformes} de ${dossie.checklist.length}`) throw new Error(`checklist na tela "${checklist}" e na API "${conformes} de ${dossie.checklist.length}"`);
    const pontos = await page.getByTestId("ponto").count();
    if (pontos !== dossie.pontos.length) throw new Error(`${pontos} ponto(s) na tela e ${dossie.pontos.length} na API`);
    if (!pontos && !(await page.getByTestId("pontos-vazio").count())) throw new Error("sem pontos e sem o aviso de nenhum ponto em aberto");
  });

  await step("auditoria-revisar", async () => {
    await page.getByTestId("auditoria-aba-revisao").click();
    await page.getByTestId("revisao-revisor").fill(REVISOR);
    // O valor esperado sai do proprio DOM: escolhe a primeira opcao e le o value dela, sem escrever
    // nenhum rotulo aqui. Desde o passo 4 o value e o CODIGO e o texto da opcao e o rotulo, entao os
    // dois lados ficam separados e esta etapa afirma identidade, nao redacao.
    const decisao = page.getByTestId("revisao-decisao");
    await decisao.selectOption({ index: 0 });
    const escolhida = await decisao.inputValue();
    const rotuloEscolhido = (await decisao.locator(`option[value="${escolhida}"]`).innerText()).trim();
    await page.getByTestId("revisao-registrar").click();
    const atual = page.getByTestId("revisao-atual");
    await atual.waitFor();
    const { dossie } = await apiGet(`/api/auditoria/${analiseId}`);
    if (!dossie?.revisao) throw new Error("a API nao marcou a revisao como atual");
    if (dossie.revisao.decisao_codigo !== escolhida) throw new Error(`decisao na API "${dossie.revisao.decisao_codigo}" e escolhida na tela "${escolhida}"`);
    if (dossie.revisao.decisao !== rotuloEscolhido) throw new Error(`rotulo na API "${dossie.revisao.decisao}" e na opcao "${rotuloEscolhido}"`);
    if ((await atual.getAttribute("data-decisao")) !== escolhida) throw new Error("o aviso de revisao atual nao expoe o codigo escolhido");
    if (dossie.revisao.revisor !== REVISOR) throw new Error(`revisor gravado: ${dossie.revisao.revisor}`);
    const lido = await atual.innerText();
    if (!lido.includes(dossie.revisao.decisao) || !lido.includes(REVISOR)) throw new Error(`revisao na tela: ${lido.slice(0, 120)}`);
  });
} catch (error) {
  await page.screenshot({ path: path.join(work, "e2e-falha.png"), fullPage: true }).catch(() => {});
} finally {
  await browser.close();
  app.kill();
}
console.log(JSON.stringify({ etapas: results, erros_de_tela: pageErrors, pedidos_externos: external }));
