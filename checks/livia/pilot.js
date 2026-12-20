// Synthetic journey through the real local API and disposable PostgreSQL databases.
import assert from "node:assert/strict";
import { spawn, execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { once } from "node:events";
import { mkdir, mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import axe from "axe-core";
import { chromium } from "playwright";

// A dedicated loopback port prevents opening an existing panel by accident.
const origin = "http://127.0.0.1:59655";
const root = await mkdtemp(join(tmpdir(), "livia-pg-browser-"));
const folder = process.argv[2] || "work/pilot";
await mkdir(folder, { recursive: true });
const errors = [];
let server, browser;
async function start() {
  server = spawn(
    ".venv/bin/python",
    [
      "-c",
      `
import socket, sys, uvicorn
from pathlib import Path
from rj_studio_ai.livia_pg import cluster, app as panel
cluster.LOCAL.update(host="127.0.0.1",port=59433)
panel.ORIGIN="http://127.0.0.1:59655"
from rj_studio_ai.livia_pg.app import create_app
sock=socket.socket()
sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
sock.bind(("127.0.0.1",59655))
app=create_app(Path(sys.argv[1]))
print("ready",flush=True)
uvicorn.Server(uvicorn.Config(app,access_log=False,proxy_headers=False)).run(sockets=[sock])
`,
      root,
    ],
    { stdio: ["ignore", "pipe", "inherit"] },
  );
  assert.ok(
    await Promise.race([
      once(server.stdout, "data"),
      once(server, "exit").then(() => null),
    ]),
    "Porta 59655 indisponível",
  );
  for (let i = 0; i < 100; i++) {
    if (
      await fetch(origin)
        .then((r) => r.ok)
        .catch(() => false)
    )
      return;
    await delay(100);
  }
  throw new Error("Startup timeout");
}
async function stop() {
  if (server && server.exitCode === null && server.signalCode === null) {
    const done = once(server, "exit");
    server.kill("SIGTERM");
    await done;
  }
}
function cleanup() {
  // This process generated all passwords inside a fresh private directory.
  execFileSync(".venv/bin/python", [
    "-c",
    `
import sys
from pathlib import Path
from psycopg import sql
from rj_studio_ai.livia_pg import cluster
cluster.LOCAL.update(host="127.0.0.1",port=59433)
from rj_studio_ai.livia_pg.cluster import credentials,owner
folder=Path(sys.argv[1])
with owner() as db:
    for path in folder.glob("db-*"):
        name,_=credentials(folder,path.name[3:])
        ident=sql.Identifier(name)
        db.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(ident))
        db.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(ident))
`,
    root,
  ]);
}
const click = (page, name) =>
  page.getByRole("button", { name, exact: true }).click();
const visible = (page, text) => page.getByText(text).first().waitFor();
const fill = (page, selector, value) => page.locator(selector).fill(value);
async function nav(page, route) {
  const target = page.locator("nav [href='#" + route + "']");
  if (await target.isVisible()) await target.click();
  else {
    await page.locator("nav [href='#mais']").click();
    await page.locator("main [href='#" + route + "']").click();
  }
}
async function capture(page, name) {
  const width = page.viewportSize().width;
  console.log(width, name);
  await page.evaluate(() => window.scrollTo(0, 0));
  assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth),
    width,
    name,
  );
  if (!(await page.evaluate(() => !!window.axe)))
    await page.evaluate(axe.source);
  const violations = await page.evaluate(async () => {
    const result = await window.axe.run({
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"],
      },
    });
    return result.violations.map((v) => [
      v.id,
      v.nodes[0].target,
      v.nodes[0].failureSummary,
    ]);
  });
  if (violations.length) {
    console.warn({ name, violations });
    errors.push({ name, violations });
  }
  if (width < 760 && ["conhecimento", "personalidade"].includes(name)) {
    await page.locator("#notice:empty").waitFor({ state: "attached" });
  }
  await page.screenshot({
    path: join(folder, width + "-" + name + ".png"),
    fullPage: width > 760,
  });
}
async function login(page, email, password) {
  await fill(page, "#auth #email", email);
  await fill(page, "#auth #password", password);
  await click(page, "Entrar");
  await page.locator("#auth").waitFor({ state: "detached" });
  await page.locator("nav a").first().waitFor();
}
async function logout(page) {
  await page.locator("[data-action=profile]").click();
  await page.locator("[data-action=logout]").click();
  await page.locator("#auth").waitFor();
  assert.equal(await page.locator(".bubble,.studio,.admin-row").count(), 0);
}
async function addItem(page, category, title, statement) {
  await page.locator("[data-action=item-new]").click();
  await page.locator("#category").selectOption(category);
  await fill(page, "#topic", title);
  await fill(page, "#statement", statement);
  await page.locator("#item .primary").click();
  await visible(page, statement);
}
async function journey(width, company, closing, foreign) {
  const mobile = width < 760;
  const page = await browser.newPage({
    viewport: { width, height: mobile ? 844 : 900 },
    isMobile: mobile,
    hasTouch: mobile,
  });
  page.setDefaultTimeout(18000);
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (!r.ok() && r.url().includes("/api/"))
      console.warn(r.status(), new URL(r.url()).pathname);
  });
  await page.route("**/*", (r) => {
    if (new URL(r.request().url()).origin !== origin) {
      errors.push("external request");
      return r.abort();
    }
    return r.continue();
  });
  await page.goto(origin);
  await page.locator("#auth").waitFor();
  await capture(page, "login");
  const [admin, initial] = (
    await readFile(join(root, "admin.txt"), "utf8")
  ).split("\n");
  await login(page, admin, initial);
  await click(page, "Nova empresa");
  await fill(page, "#company [name=name]", company);
  await page.locator("#company [name=summary]").check();
  await click(page, "Criar empresa");
  await visible(page, company);
  await capture(page, "empresas");
  await nav(page, "usuarios");
  const password = randomBytes(18).toString("hex");
  const operator = "equipe" + width + "@empresa.test",
    reader = "leitura" + width + "@empresa.test";
  for (const [email, role] of [
    [operator, "operator"],
    [reader, "reader"],
  ]) {
    await click(page, "Novo usuário");
    await fill(page, "#user [name=email]", email);
    await page.locator("#user [name=company]").selectOption({ label: company });
    await page.locator("#user [name=role]").selectOption(role);
    await fill(page, "#user [name=password]", password);
    await click(page, "Criar usuário");
    await visible(page, email);
  }
  await capture(page, "usuarios");
  await logout(page);
  await login(page, operator, password);
  await visible(page, "Sem conversas");
  if (foreign) {
    await page.evaluate((hash) => {
      location.hash = hash;
    }, foreign);
    await visible(page, "Mais recentes primeiro");
    assert.equal(await page.locator(".history,.row").count(), 0);
  }
  await nav(page, "personalidade");
  await page.locator("#tone").selectOption("acolhedor");
  await fill(
    page,
    "#strategy",
    "Responda de forma natural. Se faltar uma informação, consulte a equipe.",
  );
  await page.locator("summary").first().click();
  await fill(
    page,
    "#expressions",
    "Faça uma pergunta por vez e evite apresentações espontâneas.",
  );
  await click(page, "Exemplo");
  await fill(page, "#customerExample", "Estou com uma dúvida.");
  await fill(page, "#response", "Claro! O que você gostaria de saber?");
  await click(page, "Adicionar");
  await click(page, "Salvar rascunho");
  await visible(page, "Rascunho salvo");
  await capture(page, "personalidade");
  await nav(page, "conhecimento");
  const fact = "Atendemos das 9h às " + closing + "h.";
  await addItem(page, "hours", "Horário", fact);
  await addItem(
    page,
    "service",
    "Entrega expressa",
    "Oferecemos entrega expressa mediante consulta.",
  );
  await addItem(
    page,
    "price",
    "Entrega expressa",
    "A entrega expressa custa R$ 25,00 na região central.",
  );
  await addItem(
    page,
    "policy",
    "Alteração de pedido",
    "Para alterar um pedido confirmado, fale com a equipe.",
  );
  await click(page, "Prévia");
  await visible(page, "Prévia do rascunho");
  await click(page, "Fechar");
  await click(page, "Revisar publicação");
  await click(page, "Confirmar publicação");
  await visible(page, "Em uso");
  await capture(page, "conhecimento");
  for (const n of [1, 2]) {
    await click(page, "Histórico");
    await page.locator("[data-version='" + n + "']").click();
    await click(page, "Confirmar restauração");
    await page.locator("dialog").waitFor({ state: "hidden" });
    await page.locator(".studio:not([inert])").waitFor();
    assert.equal(await page.locator("#records .fact").count(), n === 1 ? 0 : 4);
  }
  await visible(page, fact);
  await nav(page, "conversas");
  await fill(page, "#customer", "Qual o horário?");
  await click(page, "Simular mensagem");
  await visible(page, fact);
  await visible(page, "Cliente 1");
  assert.equal(await page.locator(".bubble").count(), 2);
  const hash = new URL(page.url()).hash;
  await capture(page, "historico");
  await fill(page, "#customer", "Quero falar com uma pessoa.");
  await click(page, "Simular mensagem");
  await visible(page, "Pediu atendimento humano");
  await nav(page, "pendencias");
  await page.locator(".row").waitFor();
  await capture(page, "pendencia");
  await page.locator(".row").click();
  await click(page, "Assumir conversa");
  await fill(page, "#manual", "Olá, sou da equipe. Como posso ajudar?");
  await click(page, "Responder");
  await visible(page, "Olá, sou da equipe.");
  await capture(page, "intervencao");
  await delay(500);
  await click(page, "Resolver pendência");
  await visible(page, "Pendência resolvida");
  await visible(page, "Lívia pausada");
  const count = await page.locator(".bubble").count();
  await delay(500);
  await click(page, "Devolver à Lívia");
  await click(page, "Confirmar devolução");
  await visible(page, "Lívia disponível");
  await delay(1400);
  assert.equal(await page.locator(".bubble").count(), count);
  await nav(page, "conexoes");
  await visible(page, "Desconectado nesta demonstração");
  assert.equal(
    await page.locator("[data-module][aria-pressed=false]").count(),
    3,
  );
  for (const name of mobile ? ["model"] : ["audio", "model", "whatsapp"]) {
    await page.locator("[data-module=" + name + "]").click();
    await page
      .locator("[data-module=" + name + "][aria-pressed=true]")
      .waitFor();
  }
  await click(page, "Atualizar estado");
  await capture(page, "conexoes");
  await nav(page, "inicio");
  await visible(page, "Tudo em dia");
  await capture(page, "inicio");
  await logout(page);
  await click(page, "Esqueci minha senha");
  await fill(page, "#email", reader);
  await click(page, "Solicitar código");
  await page.locator("#code").waitFor();
  const reset = randomBytes(18).toString("hex");
  await fill(
    page,
    "#code",
    (await readFile(join(root, "mail", reader + ".txt"), "utf8")).trim(),
  );
  await fill(page, "#password", reset);
  await click(page, "Redefinir senha");
  await visible(page, "Senha alterada");
  await login(page, reader, reset);
  await page.locator(".row").first().click();
  await visible(page, fact);
  await visible(page, "Acesso somente para leitura");
  assert.equal(await page.locator("textarea,.control button").count(), 0);
  if (foreign)
    assert.ok(!(await page.locator("body").textContent()).includes("às 17h."));
  await nav(page, "conexoes");
  await visible(page, "Desconectado nesta demonstração");
  assert.equal(await page.locator("[data-module]").count(), 0);
  assert.equal(
    await page.getByText("Selecionado", { exact: true }).count(),
    mobile ? 1 : 3,
  );
  await logout(page);
  await page.close();
  return hash;
}

try {
  await start();
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
    args: ["--disable-background-networking"],
  });
  console.log(await browser.version());
  const first = await journey(1366, "Casa Horizonte", 17);
  await journey(390, "Estúdio Aurora", 18, first);
  assert.deepEqual(errors, []);
  console.log(
    "OK: empresas isoladas, publicação, restauração, intervenção, leitura, recuperação, axe",
  );
} finally {
  await browser?.close();
  await stop();
  cleanup();
  await rm(root, { recursive: true, force: true });
}
