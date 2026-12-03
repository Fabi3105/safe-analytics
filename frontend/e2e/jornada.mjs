// Teste de tela da jornada, no Edge sem janela, com dados sinteticos. Rode por scripts/e2e.py.
// Cobre: cofre, cruzamento por campo comum com sugestao automatica, salvar e usar modelo com troca de
// arquivo, analise de um arquivo, remover e restaurar painel, perguntas com ficha tecnica, scripts
// Python e SQL, calculadora de amostra, funil, mapa e bloqueio do cofre.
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

const parts = (folder) => {
  const resolved = path.resolve(folder);
  const root = path.parse(resolved).root;
  return [root, ...resolved.slice(root.length).split(path.sep).filter(Boolean)];
};
async function goTo(folder) {
  // A janela de arquivos comeca nas unidades: entra pasta por pasta ate os dados.
  const back = page.getByRole("button", { name: "Voltar" });
  while (await back.isEnabled().catch(() => false)) { await back.click(); await page.waitForTimeout(150); }
  for (const part of parts(folder)) {
    await page.locator(".browser li button").filter({ hasText: new RegExp(`^\\s*${part.replace(/[\\^$.*+?()[\]{}|]/g, "\\$&")}`, "i") }).first().click();
    await page.waitForTimeout(250);
  }
}
async function addFile(file, label) {
  await goTo(dados);
  await page.locator(".browser li", { hasText: file }).locator("input[type=checkbox]").check();
  await page.getByRole("button", { name: label }).click();
}

async function newAnalysis() {
  await page.getByRole("link", { name: "Análises" }).or(page.getByRole("button", { name: "Análises", exact: true })).first().click();
  await page.getByRole("button", { name: "Nova análise" }).click();
}

async function untilName() {
  // Protecao de dados pessoais e demais passos ate o nome da analise.
  for (let i = 0; i < 8 && !(await page.getByLabel("Nome da análise").count()); i += 1) {
    const protect = page.getByRole("button", { name: /^Sim, proteger/ });
    if (await protect.count()) await protect.first().click();
    const next = page.getByRole("button", { name: "Continuar", exact: true }).last();
    if ((await next.count()) && (await next.isEnabled())) await next.click();
    await page.waitForTimeout(700);
  }
}

try {
  await step("cofre e identificacao", async () => {
    await page.goto(url);
    await page.getByLabel("Senha", { exact: true }).fill("frase-e2e-validacao-1");
    await page.getByLabel("Confirmar senha").fill("frase-e2e-validacao-1");
    await page.getByRole("button", { name: "Criar cofre" }).click();
    await page.getByLabel("Nome *", { exact: true }).first().fill("Teste");
    await page.getByLabel("Nome da empresa *").fill("Sintetica");
    await page.getByRole("button", { name: "Continuar" }).click();
    await page.getByRole("button", { name: "Começar" }).click();
  });

  await step("cruzamento por campo comum com sugestao automatica", async () => {
    await page.getByRole("tab", { name: "Cruzar arquivos" }).click();
    await page.getByRole("button", { name: /Por um campo comum/ }).click();
    for (const [index, file] of ["emprego.csv", "energia.csv", "eleicao.csv"].entries()) {
      if (index) await page.getByRole("button", { name: "+ Adicionar outra fonte" }).click();
      await addFile(file, /Adicionar fonte/);
      await page.locator(".join-sources li", { hasText: file.replace(".csv", "") }).waitFor();
    }
    await page.getByRole("button", { name: "Sugerir automaticamente" }).click();
    const hints = page.locator("ul.notice li");
    await hints.first().waitFor();
    const texts = await hints.allInnerTexts();
    if (!texts.some((t) => t.includes("traduzidos pelo cadastro de energia"))) throw new Error("sugestao sem traducao: " + texts.join(" | "));
    const eleicao = page.locator("fieldset.id-group", { hasText: "Campo comum em eleicao" });
    await eleicao.locator("summary", { hasText: "Filtrar linhas" }).click();
    await eleicao.locator("label").filter({ hasText: "Abrir em % por categoria de" }).locator("select").selectOption("NM_VOTAVEL");
    await eleicao.locator("label").filter({ hasText: "Somando a coluna" }).locator("select").selectOption("QT_VOTOS");
    await page.getByRole("button", { name: "Verificar cruzamento" }).click();
    const result = page.locator(".join-result");
    await result.waitFor();
    if (!(await result.innerText()).includes("Todas as fontes encontraram o campo comum")) throw new Error("verificacao: " + (await result.innerText()).slice(0, 200));
  });

  await step("grafia diferente: sugestao aceita pelo analista", async () => {
    const box = page.locator(".notice", { hasText: "sem tradução" });
    await box.waitFor();
    const pick = box.getByRole("checkbox").first();
    if (!(await pick.isChecked())) await pick.check();
    await box.getByRole("button", { name: "Aceitar marcadas e verificar de novo" }).click();
    await page.waitForFunction(() => !document.body.innerText.includes("sem tradução"));
    const linha = await page.locator(".join-result tr", { hasText: "eleicao" }).innerText();
    if (!linha.includes("100%")) throw new Error("cobertura depois de aceitar: " + linha);
  });

  await step("salvar modelo de cruzamento", async () => {
    await page.getByLabel("Salvar esta configuração como modelo").fill("Municipios teste");
    await page.getByRole("button", { name: "Salvar modelo" }).click();
    await page.locator(".notice", { hasText: "salvo no cofre" }).waitFor();
  });

  await step("executar a analise do cruzamento", async () => {
    await page.getByRole("button", { name: "Continuar", exact: true }).last().click();
    await page.waitForTimeout(1200);
    await untilName();
    await page.getByLabel("Nome da análise").fill("Municipios");
    await page.getByRole("button", { name: "Executar análise" }).click();
    await page.getByRole("heading", { name: /Confirme o que cada coluna significa|Onde focar a análise\?/ }).waitFor();
    if (await page.getByRole("heading", { name: "Confirme o que cada coluna significa" }).count()) await page.getByRole("button", { name: /Salvar e continuar|Está correto, continuar/ }).click();
    await page.getByRole("heading", { name: "Onde focar a análise?" }).waitFor();
    await page.getByRole("button", { name: /Montar painel com|Usar painel padrão/ }).first().click();
    await page.locator(".panel").first().waitFor();
  });

  await step("dicionario de dados", async () => {
    await page.getByRole("button", { name: "Carregar dicionário de dados" }).click();
    await goTo(dados);
    await page.locator(".browser li", { hasText: "dicionario.csv" }).locator("input[type=checkbox]").check();
    await page.getByRole("button", { name: "Usar este dicionário" }).click();
    await page.locator(".notice", { hasText: "ganharam a descrição do dicionário" }).waitFor();
    const texto = await page.locator("body").innerText();
    if (!texto.includes("Salario mensal do vinculo")) throw new Error("descricao nao apareceu nos nomes");
  });

  await step("usar o modelo e trocar um arquivo", async () => {
    await newAnalysis();
    await page.getByRole("tab", { name: "Cruzar arquivos" }).click();
    await page.getByRole("button", { name: "Usar" }).first().click();
    await page.locator(".notice", { hasText: 'Modelo "Municipios teste" carregado' }).waitFor();
    await page.getByRole("button", { name: "Trocar arquivo de emprego" }).click();
    await addFile("emprego_mes2.csv", "Usar este arquivo em emprego");
    await page.getByRole("button", { name: "Verificar cruzamento" }).click();
    const result = page.locator(".join-result");
    await result.waitFor();
    if (!(await result.innerText()).includes("Todas as fontes encontraram o campo comum")) throw new Error("verificacao do modelo falhou");
  });

  await step("analise de um arquivo, remover e restaurar painel", async () => {
    await newAnalysis();
    await page.getByRole("tab", { name: /Arquivo/ }).first().click();
    await goTo(dados);
    await page.locator(".browser li", { hasText: "vendas.csv" }).locator("input[type=checkbox]").check();
    await untilName();
    await page.getByLabel("Nome da análise").fill("Vendas");
    await page.getByRole("button", { name: "Executar análise" }).click();
    await page.getByRole("heading", { name: /Confirme o que cada coluna significa|Onde focar a análise\?/ }).waitFor();
    if (await page.getByRole("heading", { name: "Confirme o que cada coluna significa" }).count()) await page.getByRole("button", { name: /Salvar e continuar|Está correto, continuar/ }).click();
    await page.getByRole("heading", { name: "Onde focar a análise?" }).waitFor();
    await page.getByRole("button", { name: /Montar painel com|Usar painel padrão/ }).first().click();
    await page.locator(".panel").first().waitFor();
    const before = await page.locator(".panel").count();
    await page.locator(".panel").first().getByRole("button", { name: "Remover" }).click();
    await page.locator(".remove-confirm").getByRole("button", { name: "Remover", exact: true }).click();
    await page.waitForFunction((n) => document.querySelectorAll(".panel").length === n - 1, before);
    await page.getByRole("button", { name: "Ver removidos" }).click();
    await page.getByRole("button", { name: "Restaurar", exact: true }).first().click();
    await page.waitForFunction((n) => document.querySelectorAll(".panel").length === n, before);
  });

  await step("protecao de grupos pequenos", async () => {
    await page.getByLabel("Proteção de grupos pequenos nas entregas").selectOption("5");
    await page.waitForFunction(() => document.querySelector(".small-groups select")?.value === "5" && !document.querySelector(".small-groups select").disabled);
    // Sai e volta para a analise: a escolha fica guardada no cofre.
    await page.getByRole("link", { name: "Análises" }).or(page.getByRole("button", { name: "Análises", exact: true })).first().click();
    await page.getByRole("button", { name: /^Vendas/ }).first().click();
    await page.getByLabel("Proteção de grupos pequenos nas entregas").waitFor();
    if ((await page.getByLabel("Proteção de grupos pequenos nas entregas").inputValue()) !== "5") throw new Error("a escolha nao ficou salva");
  });

  await step("perguntas com modelos e graficos avancados", async () => {
    await page.getByRole("button", { name: "Perguntar aos dados" }).click();
    await page.getByRole("heading", { name: "Perguntar aos dados" }).waitFor();
    const pick = async (select, text) => {
      await select.first().waitFor();
      const texts = (await select.first().locator("option").allTextContents()).map((item) => item.trim());
      const index = texts.findIndex((item) => item.toLowerCase().startsWith(text.toLowerCase()));
      if (index < 0) throw new Error(`opção "${text}" não encontrada: ${texts.join(" | ").slice(0, 160)}`);
      await select.first().selectOption({ index });
    };
    const ask = async (type, fields) => {
      const before = await page.locator("article.answer").count();
      await pick(page.getByLabel("Tipo de pergunta"), type);
      for (const [label, option] of fields) await pick(page.getByLabel(label), option);
      await page.getByRole("button", { name: "Responder" }).click();
      await page.waitForFunction((n) => document.querySelectorAll("article.answer").length > n || document.querySelector(".notice.critical"), before);
      if (await page.locator(".notice.critical").count()) throw new Error(`${type}: ${await page.locator(".notice.critical").first().innerText()}`);
      await page.locator("article.answer").first().locator("canvas").first().waitFor();
    };
    await ask("Lei de Benford", [["Coluna de valores", "Pre"]]);
    await ask("Perfis parecidos", [["Quem agrupar", "Pedido"]]);
    await ask("Comparar grupos", [["O que medir", "Média"], ["Coluna da medida", "Nota"], ["Comparar por", "Região"]]);
    await ask("Relação entre medidas", [["O que medir", "Média"], ["Coluna da medida", "Nota"], ["Medida a relacionar", "Pre"]]);
    await ask("Concentração", [["O que medir", "Soma"], ["Coluna da medida", "Pre"], ["Comparar por", "Produto"]]);
    // Ficha tecnica e os dois scripts de reproducao (Python e SQL).
    const latest = page.locator("article.answer").first();
    await latest.getByRole("button", { name: "Ficha técnica" }).click();
    if (!(await latest.locator(".sheet").innerText()).includes("Registros")) throw new Error("ficha técnica sem contagens");
    for (const [label, ending, marker] of [["Script Python", ".py", "read_parquet"], ["Script SQL", ".sql", "CREATE OR REPLACE VIEW dados"]]) {
      const [download] = await Promise.all([page.waitForEvent("download"), latest.getByRole("button", { name: label }).click()]);
      if (!download.suggestedFilename().endsWith(ending)) throw new Error(`${label}: nome ${download.suggestedFilename()}`);
      const text = fs.readFileSync(await download.path(), "utf-8");
      if (!text.includes(marker)) throw new Error(`${label} sem a leitura da base`);
    }
    // Calculadora de tamanho de amostra: valores padrao dao um n por grupo.
    const calculator = page.locator("section", { hasText: "Tamanho de amostra para um teste A/B" }).first();
    await calculator.getByRole("button", { name: "Calcular" }).first().click();
    await calculator.getByRole("button", { name: "Calcular" }).last().click();
    await calculator.locator(".notice.good").waitFor();
    // Para conferencia visual: E2E_FOTOS aponta uma pasta que recebe a imagem das respostas.
    if (process.env.E2E_FOTOS) await page.screenshot({ path: path.join(process.env.E2E_FOTOS, "perguntas.png"), fullPage: true });
    await page.getByRole("button", { name: "‹ Voltar ao painel" }).click();
  });

  await step("funil de etapas e mapa por estado", async () => {
    await page.getByRole("button", { name: "Perguntar aos dados" }).click();
    await page.getByRole("heading", { name: "Perguntar aos dados" }).waitFor();
    const before = await page.locator("article.answer").count();
    const type = page.getByLabel("Tipo de pergunta");
    const texts = (await type.locator("option").allTextContents()).map((item) => item.trim());
    await type.selectOption({ index: texts.findIndex((item) => item.startsWith("Funil de etapas")) });
    const stages = page.locator("fieldset", { hasText: "Etapas do funil" });
    for (const [index, value] of ["1", "4"].entries()) {
      await stages.getByRole("button", { name: "+ Adicionar etapa" }).click();
      const column = stages.getByLabel("Coluna").nth(index);
      const options = (await column.locator("option").allTextContents()).map((item) => item.trim());
      await column.selectOption({ index: options.findIndex((item) => item.startsWith("Nota")) });
      await stages.getByLabel("Condição").nth(index).selectOption(">=");
      await stages.getByRole("textbox", { name: "Valor", exact: true }).nth(index).fill(value);
    }
    await page.getByRole("button", { name: "Responder" }).click();
    await page.waitForFunction((n) => document.querySelectorAll("article.answer").length > n || document.querySelector(".notice.critical"), before);
    if (await page.locator(".notice.critical").count()) throw new Error(`funil: ${await page.locator(".notice.critical").first().innerText()}`);
    const answer = page.locator("article.answer").first();
    await answer.locator("canvas").first().waitFor();
    if (!(await answer.innerText()).includes("chegam a")) throw new Error("funil sem a frase de conversão");
    if (process.env.E2E_FOTOS) await answer.screenshot({ path: path.join(process.env.E2E_FOTOS, "funil.png") });
    // Comparacao por UF vai ao painel, e no painel o tipo de grafico muda para o mapa.
    const count = await page.locator("article.answer").count();
    await type.selectOption({ index: texts.findIndex((item) => item.startsWith("Comparar grupos")) });
    const measure = page.getByLabel("O que medir");
    await measure.selectOption({ index: (await measure.locator("option").allTextContents()).findIndex((item) => item.startsWith("Quantidade")) });
    const group = page.getByLabel("Comparar por");
    await group.selectOption({ index: (await group.locator("option").allTextContents()).findIndex((item) => item.trim().toLowerCase() === "uf") });
    await page.getByRole("button", { name: "Responder" }).click();
    await page.waitForFunction((n) => document.querySelectorAll("article.answer").length > n || document.querySelector(".notice.critical"), count);
    if (await page.locator(".notice.critical").count()) throw new Error(`uf: ${await page.locator(".notice.critical").first().innerText()}`);
    await page.locator("article.answer").first().getByRole("button", { name: "Adicionar ao painel" }).click();
    await page.getByRole("button", { name: "‹ Voltar ao painel" }).click();
    const chooser = page.locator("select[aria-label^='Tipo de gráfico']").filter({ has: page.locator("option", { hasText: "Mapa do Brasil" }) }).first();
    await chooser.waitFor();
    await chooser.selectOption({ label: "Mapa do Brasil" });
    const card = page.locator("article.panel").filter({ has: page.locator("select[aria-label^='Tipo de gráfico'] option", { hasText: "Mapa do Brasil" }) }).first();
    await card.locator("canvas").first().waitFor();
    await page.waitForTimeout(800);
    if (await card.getByText("O mapa não pôde ser desenhado").count()) throw new Error("mapa não desenhado");
    if (process.env.E2E_FOTOS) await card.screenshot({ path: path.join(process.env.E2E_FOTOS, "mapa.png") });
  });

  await step("preparar dados com coluna calculada", async () => {
    await page.getByRole("button", { name: "Preparar dados" }).click();
    const card = page.locator("section", { has: page.getByRole("heading", { name: "Preparar dados" }) });
    await card.getByRole("button", { name: "+ Nova coluna calculada" }).click();
    await card.getByLabel("Nome da coluna").fill("nota_dobro");
    await card.getByLabel("Fórmula").fill("nota * 2");
    await card.getByLabel("Justificativa (vai para o relatório)").fill("Teste de tela");
    await card.getByRole("button", { name: "Aplicar e refazer a análise" }).click();
    await page.getByRole("heading", { name: "Preparar dados" }).waitFor({ state: "detached", timeout: 240000 });
    if (await page.locator(".notice.critical").count()) throw new Error(`preparo: ${await page.locator(".notice.critical").first().innerText()}`);
  });

  await step("corrigir dados por regra a partir da navegacao", async () => {
    await page.getByRole("button", { name: "Corrigir dados" }).click();
    const card = page.locator("section", { has: page.getByRole("heading", { name: "Corrigir dados" }) });
    const cell = card.locator("td.clickable").first();
    await cell.waitFor({ timeout: 120000 });
    await cell.click();
    await card.getByRole("button", { name: "Em todos os registros com este valor" }).click();
    await card.getByRole("button", { name: /^Regras \(1\)/ }).click();
    await card.getByLabel("Justificativa (vai para o relatório)").fill("Teste de tela");
    await card.getByRole("button", { name: "Aplicar e refazer a análise" }).click();
    await card.getByText(/Última aplicação/).waitFor({ timeout: 240000 });
    if (await page.locator(".notice.critical").count()) throw new Error(`correcoes: ${await page.locator(".notice.critical").first().innerText()}`);
    await card.getByRole("button", { name: "Fechar" }).click();
  });

  await step("atualizacao guiada compara as perguntas", async () => {
    await page.getByRole("button", { name: "Atualizar com dados novos" }).click();
    const card = page.locator("section", { has: page.getByRole("heading", { name: "Atualizar com dados novos" }) });
    await card.getByRole("button", { name: "Atualizar e comparar" }).click();
    await card.getByRole("heading", { name: /Última atualização/ }).waitFor({ timeout: 240000 });
    if ((await card.locator("tbody tr").count()) < 1) throw new Error("atualização sem perguntas comparadas");
    await card.getByRole("button", { name: "Fechar" }).click();
  });

  await step("bloquear o cofre e voltar com a senha", async () => {
    await page.getByRole("button", { name: "Bloquear", exact: true }).click();
    await page.getByRole("heading", { name: "Abrir o cofre" }).waitFor();
    await page.getByLabel("Senha", { exact: true }).fill("frase-e2e-validacao-1");
    await page.getByRole("button", { name: "Abrir", exact: true }).click();
    await page.getByRole("button", { name: "Bloquear", exact: true }).or(page.getByLabel("Nome *", { exact: true }).first()).first().waitFor();
  });
} catch (error) {
  await page.screenshot({ path: path.join(work, "e2e-falha.png"), fullPage: true }).catch(() => {});
} finally {
  await browser.close();
  app.kill();
}
console.log(JSON.stringify({ etapas: results, erros_de_tela: pageErrors, pedidos_externos: external }));
