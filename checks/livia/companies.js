import axe from "axe-core";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdir, mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { chromium } from "playwright";

const origin = "http://127.0.0.1:4184";
const folder = process.argv[2] || "work/screens";
await mkdir(folder, { recursive: true });
const temp = await mkdtemp(join(tmpdir(), "livia-browser-"));
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-background-networking"],
});
console.log(await browser.version());
let server;
async function start(width) {
  server = spawn(
    ".venv/bin/python",
    [
      "-c",
      `
from pathlib import Path
import socket, sys, uvicorn
from rj_studio_ai.livia_local.companies import create_companies
import json
sock=socket.socket()
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("127.0.0.1",4184))
app=create_companies(Path(sys.argv[1]))
print(json.dumps(app.state.accounts.tickets),flush=True)
uvicorn.Server(uvicorn.Config(app,access_log=False,proxy_headers=False)).run(sockets=[sock])
`,
      join(temp, String(width)),
    ],
    { stdio: ["ignore", "pipe", "inherit"] },
  );
  const ticket = await Promise.race([
    once(server.stdout, "data").then(([data]) => data.toString().trim()),
    once(server, "exit").then(() => null),
  ]);
  assert.ok(ticket, "A porta 4184 precisa estar livre");
  for (let i = 0; i < 80; i++) {
    if (
      await fetch(origin)
        .then((r) => r.ok)
        .catch(() => false)
    )
      return JSON.parse(ticket);
    await delay(100);
  }
  throw new Error("Startup timeout");
}
async function stop() {
  if (server && server.exitCode === null && server.signalCode === null) {
    const ended = once(server, "exit");
    server.kill("SIGTERM");
    await ended;
  }
}

const errors = [];
const keys = ["A", "B", "C"];
const go = (page, route) =>
  page.evaluate((hash) => {
    location.hash = hash;
  }, route);
const visible = (page, text) => page.getByText(text).first().waitFor();
const click = (page, name) => page.getByRole("button", { name, exact: true }).click();
const login = async (page, key, role = "operator") => {
  await page.goto(origin + "/#operador=" + tickets[key + "-" + role]);
  await visible(page, "Empresa " + key + " · Sair");
  assert.ok(!page.url().includes("operador="));
};
async function capture(page, name) {
  const width = page.viewportSize().width;
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, name);
  if (!(await page.evaluate(() => !!window.axe))) await page.evaluate(axe.source);
  const violations = await page.evaluate(async () => {
    const result = await window.axe.run({
      runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] },
    });
    return result.violations.map((v) => [v.id, v.nodes[0].target, v.nodes[0].failureSummary]);
  });
  if (violations.length) errors.push({ name, violations });
  await page.screenshot({ path: join(folder, width + "-" + name + ".png"), fullPage: width > 760 });
}
async function clean(page, key) {
  const content = await page.locator("body").textContent();
  for (const other of keys.filter((k) => k !== key)) {
    assert.ok(!content.includes("marca-" + other));
    assert.ok(!content.includes("Empresa " + other));
  }
  assert.ok(!content.includes("rascunho privado"));
}
let tickets;
try {
  tickets = await start("s3");
  const context = await browser.newContext();
  const pages = await Promise.all(
    keys.map(async (key, i) => {
      const width = [1366, 390, 320][i];
      const page =
        width < 760 && process.argv.includes("--mobile")
          ? await browser.newPage({ isMobile: true, hasTouch: true })
          : await context.newPage();
      await page.setViewportSize({ width, height: width === 320 ? 700 : 900 });
      page.setDefaultTimeout(15000);
      page.on("pageerror", (e) => errors.push(e.message));
      await page.route("**/*", (route) => {
        if (new URL(route.request().url()).origin !== origin) {
          errors.push("External request");
          return route.abort();
        }
        return route.continue();
      });
      await login(page, key);
      await visible(page, "Sem conversas");
      await capture(page, "inicio");
      await page.locator("#customer").fill("marca-" + key + " Qual o horário?");
      await click(page, "Simular mensagem");
      await visible(page, "às " + (key === "B" ? "17" : "18") + "h.");
      await clean(page, key);
      await capture(page, "historico");
      return page;
    }),
  );
  const [a, b, c] = pages;
  const routeA = new URL(a.url()).hash;
  const routeB = new URL(b.url()).hash;
  await go(b, routeA);
  await visible(b, "Conversas");
  await b.locator(".row").waitFor();
  assert.equal(await b.locator(".history").count(), 0);
  await clean(b, "B");
  for (const page of pages) {
    await go(page, "personalidade");
    await visible(page, page === a ? "Direto" : "Acolhedor");
    await capture(page, "personalidade");
    await go(page, "conhecimento");
    await visible(page, page === b ? "às 17h." : "às 18h.");
    await capture(page, "conhecimento");
    await go(page, "conexoes");
    await visible(page, "Gerações utilizadas");
    assert.equal(await page.locator('[data-action="summary"]').count(), page === a ? 1 : 0);
    await capture(page, "conexoes");
  }
  await click(a, "Ver resumo de mensagens");
  await visible(a, "Recebidas de clientes · 1");
  await click(a, "Entendi");
  await a.locator('[data-action="automation"]').dblclick({ delay: 40 });
  await visible(a, "Retomar atendimento");
  await go(b, routeB);
  await b.locator("#customer").fill("marca-B continua");
  await click(b, "Simular mensagem");
  await b.locator(".bubble").nth(3).waitFor();
  await go(c, "conversas");
  await c.locator("#customer").fill("Segundo cliente C");
  await click(c, "Simular mensagem");
  await visible(c, "Cliente 2");
  await c.locator(".bubble").nth(1).waitFor();
  await go(a, routeA);
  await a.locator("#manual").fill("rascunho privado");
  let release, intercepted;
  const gate = new Promise((resolve) => {
    release = resolve;
  });
  const held = new Promise((resolve) => {
    intercepted = resolve;
  });
  await a.route(
    "**/api/action",
    async (route) => {
      const response = await route.fetch({ maxRetries: 0 });
      assert.equal(response.status(), 200);
      intercepted();
      await gate;
      await route.fulfill({ response }).catch(() => {});
    },
    { times: 1 },
  );
  await a.locator("#customer").fill("marca-A aguardando");
  await click(a, "Simular mensagem");
  await held;
  await click(a, "Empresa A · Sair");
  await visible(a, "Entre como operador");
  release();
  await login(a, "B");
  await go(a, routeB);
  await visible(a, "marca-B continua");
  assert.equal(await a.locator("#customer").inputValue(), "");
  await clean(a, "B");
  await a.locator("#customer").fill("rascunho privado");
  await login(a, "C", "reader");
  await a.locator(".row").first().click();
  await a.locator(".history").waitFor();
  assert.equal(await a.locator("textarea,.control button").count(), 0);
  await clean(a, "C");
  await a.evaluate((t) => sessionStorage.setItem("livia.operator", t), tickets["A-operator"]);
  await visible(a, "Entre como operador");
  await clean(a, "");
  await login(a, "A");
  await stop();
  await visible(b, "Sem conexão");
  tickets = await start("s3");
  await Promise.all(pages.map((page) => visible(page, "Entre como operador")));
  for (let i = 0; i < pages.length; i++) {
    const page = pages[i],
      key = keys[i];
    await login(page, key);
    await visible(page, i === 0 ? "Simulação pausada" : "Simulação ativa");
    await clean(page, key);
    await capture(page, "reinicio");
  }
  await go(a, routeA);
  await visible(a, "marca-A aguardando");
  assert.equal(await a.locator(".bubble").count(), 3);
  assert.equal(await a.locator("#manual").inputValue(), "");
  await go(b, routeB);
  await visible(b, "marca-B continua");
  assert.equal(await b.locator(".bubble").count(), 4);
  await go(c, "conversas");
  await c.locator(".row").nth(1).waitFor();
  await go(b, routeB);
  await b.locator("#customer").fill("Quero falar com uma pessoa.");
  await click(b, "Simular mensagem");
  await visible(b, "Pediu atendimento humano");
  await go(b, "pendencias");
  await b.locator(".row").waitFor();
  await capture(b, "pendencia");
  await go(c, "pendencias");
  await visible(c, "Tudo em dia");
  await b.locator(".row").click();
  await click(b, "Assumir conversa");
  await b.locator("#manual").fill("Equipe da marca-B");
  await click(b, "Responder");
  await visible(b, "Equipe da marca-B");
  await delay(500);
  await click(b, "Resolver pendência");
  await visible(b, "Pendência resolvida");
  await delay(500);
  await click(b, "Devolver à Lívia");
  await click(b, "Confirmar devolução");
  await visible(b, "IA ativa");
  await clean(b, "B");
  assert.deepEqual(errors, []);
  console.log("OK A/B/C, 1366/390/320 px, restart, delayed POST, foreign ID, reader, logout, axe");
} finally {
  await stop();
  await browser.close();
  await rm(temp, { recursive: true, force: true });
}
