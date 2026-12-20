import axe from "axe-core";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdir, mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { chromium } from "playwright";

const origin = "http://127.0.0.1:4183";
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
from rj_studio_ai.livia_local import create_app
sock=socket.socket()
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("127.0.0.1",4183))
app=create_app(Path(sys.argv[1]))
print(app.state.ticket,flush=True)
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
  assert.ok(ticket, "A porta 4183 precisa estar livre");
  for (let i = 0; i < 80; i++) {
    if (
      await fetch(origin)
        .then((r) => r.ok)
        .catch(() => false)
    )
      return ticket;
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

try {
  for (const width of [1366, 390, 320]) {
    let ticket = await start(width);
    const context = await browser.newContext({
      viewport: { width, height: width === 320 ? 700 : 900 },
      isMobile: width < 760,
      hasTouch: width < 760,
    });
    const page = await context.newPage();
    page.setDefaultTimeout(9000);
    const errors = [];
    let fault = "loading",
      writes = 0;
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("**/*", async (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) {
        errors.push("External request");
        return route.abort();
      }
      if (url.pathname === "/api/action") {
        writes++;
        if (fault === "lost") {
          const response = await route.fetch({ maxRetries: 0 });
          assert.equal(response.status(), 200);
          fault = "";
          return route.abort();
        }
      }
      if (url.pathname === "/api/state") {
        while (fault === "loading") await delay(30);
        if (fault === "error") return route.fulfill({ status: 503, body: "" });
        if (fault === "offline") return route.abort();
      }
      return route.continue();
    });
    const login = async () => {
      await page.goto(origin + "/#operador=" + ticket);
    };
    const visible = async (text) => page.getByText(text, { exact: false }).first().waitFor();
    const click = async (name) => page.getByRole("button", { name, exact: true }).click();
    const go = async (hash) => page.evaluate((hash) => (location.hash = hash), hash);
    const customer = async (text) => {
      await page.locator("#customer").fill(text);
      await click("Simular mensagem");
      await page.locator(".bubble").getByText(text, { exact: true }).first().waitFor();
    };
    async function capture(name) {
      await page.waitForTimeout(100);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, name);
      if (!(await page.evaluate(() => Boolean(window.axe)))) await page.evaluate(axe.source);
      const issues = await page.evaluate(async () => {
        const result = await window.axe.run({
          runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] },
        });
        return result.violations.map((v) => [v.id, v.nodes[0].target, v.nodes[0].failureSummary]);
      });
      if (issues.length) errors.push({ name, issues });
      await page.screenshot({
        path: join(folder, width + "-" + name + ".png"),
        fullPage: width > 760,
      });
    }
    await login();
    await visible("Carregando conversas");
    await capture("loading");
    fault = "error";
    await visible("Não foi possível");
    await capture("erro");
    fault = "";
    await visible("Sem conversas");
    await capture("inicio");
    await customer("Qual o horário de atendimento?");
    await visible("Atendemos de segunda");
    await capture("captura");
    await customer("Quero falar com uma pessoa.");
    await visible("Pediu atendimento humano");
    await go("pendencias");
    await page.locator(".row").waitFor();
    await capture("fila");
    await page.locator(".row").click();
    const take = page.getByRole("button", { name: "Assumir conversa" });
    await take.dblclick({ delay: 40 });
    await page.locator("#manual").waitFor();
    await page.waitForTimeout(500);
    await visible("Pendência aberta");
    assert.ok(await page.locator("#manual").evaluate((el) => document.activeElement === el));
    await capture("manual");
    await page.locator("#manual").fill("Vou verificar com a equipe.");
    const before = writes;
    fault = "lost";
    await click("Responder");
    await visible("Sem confirmação");
    await visible("Vou verificar com a equipe.");
    assert.equal(writes, before + 1);
    assert.equal(await page.locator(".manual").count(), 1);
    await page.evaluate(() => scrollTo(0, 0));
    await capture("incerta");
    await click("Entendi");
    await click("Resolver pendência");
    await visible("Pendência resolvida");
    await page.evaluate(() => scrollTo(0, 0));
    await capture("resolvida");
    await stop();
    await visible("Sem conexão");
    await capture("offline");
    ticket = await start(width);
    await visible("Entre como operador");
    await login();
    await page.locator(".row").click();
    await visible("Pendência resolvida");
    await visible("IA pausada");
    assert.equal(await page.locator(".manual").count(), 1);
    await capture("reinicio");
    // Delay an actual second tab's customer command until after release.
    const other = await page.context().newPage();
    other.setDefaultTimeout(9000);
    const delayed = Promise.withResolvers();
    const resume = Promise.withResolvers();
    await other.route("**/*", async (route) => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) {
        errors.push("External request");
        return route.abort();
      }
      if (url.pathname === "/api/action") {
        delayed.resolve();
        await resume.promise;
      }
      return route.continue();
    });
    await other.goto(origin + "/#operador=" + ticket);
    await other.locator(".row").click();
    await other.locator("#customer").fill("Cheguei antes da devolução");
    const result = other.waitForResponse((res) => res.url().endsWith("/api/action"));
    await other.getByRole("button", { name: "Simular mensagem" }).click();
    await Promise.race([
      delayed.promise,
      result.then(() => {
        throw new Error("Not delayed");
      }),
    ]);
    await click("Devolver à Lívia");
    await page.keyboard.press("Escape");
    await click("Devolver à Lívia");
    await capture("confirmar");
    await click("Confirmar devolução");
    await visible("IA ativa");
    resume.resolve();
    assert.equal((await result).status(), 409);
    await other.getByText("A conversa mudou", { exact: false }).waitFor();
    await other.close();
    assert.equal(await page.locator(".bubble").count(), 5);
    await customer("E o horário?");
    await page.locator(".reply").nth(3).waitFor();
    assert.equal(await page.locator(".bubble").count(), 7);
    await page
      .locator(".bubble")
      .last()
      .evaluate((el) => el.scrollIntoView({ block: "center" }));
    await capture("devolvida");
    fault = "offline";
    await visible("Sem conexão");
    assert.ok(await page.locator("#customer").isDisabled());
    assert.equal(await page.getByText("IA ativa", { exact: false }).count(), 0);
    await go("conexoes");
    await visible("Aguardando reconexão local");
    assert.equal(await page.getByText("Simulação ativa", { exact: false }).count(), 0);
    fault = "";
    await page.locator(".alert").waitFor({ state: "detached" });
    await go("inicio");
    await visible("Simulação ativa");
    await capture("painel");
    for (const key of ["conhecimento", "personalidade", "conexoes"]) {
      await go(key);
      await page.waitForFunction(
        (k) =>
          location.hash === "#" + k &&
          document.querySelector(".review") &&
          document.title.startsWith(k.slice(0, 4).replace(/^./, (s) => s.toUpperCase())),
        key,
      );
      await capture(key);
    }
    await context.close();
    await stop();
    assert.deepEqual(errors, []);
    console.log(width, "OK", writes, "POST");
  }
} finally {
  await browser.close();
  await stop();
  await rm(temp, { recursive: true, force: true });
}
