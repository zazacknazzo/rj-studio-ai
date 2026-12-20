/* Run from this clone via node checks/livia/guarded-controls.cjs after product_server.py review
 * Chromium uses one tab and one disposable session, no storage from the Mac.
 * Only explicitly named GETs for static preview assets use the isolated listener.
 * All API responses, including company commands, are fixtures inside Playwright. */
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { randomUUID, createHash } = require("node:crypto");
const origin = "http://127.0.0.1:59653";
const session = randomUUID();
const staticFiles = new Set([
  "/",
  "/manifest.webmanifest",
  "/livia.svg",
  "/app.js",
  "/operations.js",
  "/studio.js",
  "/account.js",
  "/ui.js",
  "/design.css",
  "/style.css",
  "/s1/style.css",
]);
const report = {
  mode: "Synthetic operational display only. No live service or credentials.",
  tests: [],
  mocked: {},
  commands: [],
  forwarded: [],
  rejected: [],
  errors: [],
};
const folder = process.argv[2] || ".local/controls-checks";
fs.mkdirSync(folder, { recursive: true, mode: 0o700 });
const output = (n) => path.join(folder, n);
const state = {
  company: "Aurora • Exemplo",
  operational: true,
  rehearsal: false,
  writable: true,
  chats: [],
  counts: { pending: 0, paused: 0, active: 0 },
  budget: { brl: 20, revision: 1 },
  summary: false,
  integrations: { revision: 2, whatsapp: true, model: true, audio: false },
  configRevision: 1,
  real: {
    active: true,
    locked: false,
    uncertain: 0,
    pending: 0,
    paused: false,
    revision: 10,
    monthly: {
      period: "2026-12",
      reserved: 16,
      limit: 20,
      available: true,
      alert: 80,
    },
    participant: {
      paused: false,
      handoff_active: false,
      unresolved_delivery: false,
    },
  },
};
let disconnected = false,
  blocked = false,
  revision = 1,
  extra = false,
  forceError = false;
const serverState = () => ({ ...state, observedAt: Date.now() });
function queue(body) {
  const cursor = createHash("sha256")
    .update([body.view, revision].join(":"))
    .digest("hex");
  if (body.cursor === cursor) return { unchanged: true, cursor };
  const item = {
    id: "3".repeat(32),
    name: "Contato ABCDE · 0101",
    preview: extra ? "Consulta atualizada" : "Consulta de exemplo",
    at: new Date().toISOString(),
    since: new Date(Date.now() - 30 * 60000).toISOString(),
    reason: "Consulta à equipe",
  };
  const pending = Number(state.real?.participant?.handoff_active || false);
  const items = body.view === "all" || pending ? [item] : [];
  return {
    connected: !disconnected,
    active: !blocked && !!state.real?.active,
    company: state.company,
    operator: state.writable,
    snapshot: "snapshot-" + revision,
    cursor,
    items,
    pending,
    total: items.length,
    next: null,
  };
}
async function intercept(r) {
  const req = r.request(),
    url = new URL(req.url()),
    key = url.pathname,
    method = req.method();
  const reject = () => {
    report.rejected.push(method + " " + key);
    return r.abort();
  };
  if (url.origin !== origin || url.search) return reject();
  if (
    method === "GET" &&
    staticFiles.has(key) &&
    !req.headers().authorization
  ) {
    report.forwarded.push("GET " + key);
    return r.continue();
  }
  if (
    !key.startsWith("/api/") ||
    req.headers().authorization !== "Bearer " + session
  )
    return reject();
  report.mocked[key] = (report.mocked[key] || 0) + 1;
  const json = (obj, status = 200) =>
    r.fulfill({ status, json: obj, headers: { "Cache-Control": "no-store" } });
  if (key === "/api/me" && method === "GET")
    return json({
      role: state.writable ? "operator" : "reader",
      email: "equipe@aurora.test",
      company: "1".repeat(32),
    });
  if (key === "/api/state" && method === "GET") return json(serverState());
  if (key === "/api/inbox" && method === "POST") {
    const body = req.postDataJSON();
    if (!["all", "queue"].includes(body.view)) return reject();
    return forceError
      ? json({ detail: "service_unavailable" }, 503)
      : json(queue(body));
  }
  if (
    ["/api/real/pause", "/api/real/resume"].includes(key) &&
    method === "POST"
  ) {
    const body = req.postDataJSON();
    report.commands.push({ route: key, body });
    if (
      body.revision !== state.real.revision ||
      Object.keys(body).length !== 1 ||
      !state.writable ||
      state.real.locked ||
      state.real.uncertain
    )
      return json({}, 409);
    state.real.paused = key.endsWith("pause");
    state.real.active = !state.real.paused;
    state.real.revision++;
    revision++;
    return json(serverState());
  }
  return reject();
}
const result = (x) => {
  report.tests.push(x);
  console.log("OK", x);
};
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
    args: ["--disable-background-networking"],
  });
  report.chromium = browser.version();
  const page = await browser.newPage({
    viewport: { width: 1366, height: 836 },
    locale: "pt-BR",
    serviceWorkers: "block",
  });
  page.setDefaultTimeout(11000);
  page.on("pageerror", (e) => report.errors.push(e.message));
  await page.context().route("**/*", intercept);
  await page.addInitScript(
    (x) => sessionStorage.setItem("livia.pilot", x),
    session,
  );
  const click = (s) => page.locator(s).first().click();
  const read = async (s = "main") =>
    (await page.locator(s).innerText()).replaceAll(/\s+/g, " ");
  const heading = async (title) => {
    await page
      .locator(".summary-state h2")
      .filter({ hasText: title })
      .waitFor();
    assert.equal(await read(".summary-state h2"), title);
    assert.doesNotMatch(
      await read(),
      /[Ww]ebhook|localhost|token|YCloud|piloto|service_unavailable|[0-9a-f]{32}|simulaç|demonstraç|modelo de conversa/i,
    );
    assert.equal(
      await page
        .locator('[data-action="budget"], [data-action="integration"]')
        .count(),
      0,
    );
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  };
  const refresh = async (title) => {
    revision++;
    await click('[data-action="recheck"]');
    await heading(title);
  };
  const guard = async () => {
    await click("[data-action=real]");
    await page.waitForSelector("dialog[open] #proceed");
    assert.match(await read("dialog"), /Aurora .* WhatsApp restrito/);
    assert.equal(
      await page.evaluate(() => document.activeElement.textContent.trim()),
      "Cancelar",
    );
  };
  const shot = async (name) => {
    await page.evaluate(() =>
      Promise.all(
        document
          .getAnimations()
          .filter((a) => a.effect?.getTiming().iterations === 1)
          .map((a) => a.finished.catch(() => {})),
      ),
    );
    await page.screenshot({
      path: output("synthetic-" + name + ".png"),
      animations: "disabled",
    });
  };
  try {
    await page.goto(origin + "/#inicio");
    await heading("Lívia disponível");
    assert.match(await read(), /acesso restrito/);
    assert.match(await read(), /Tudo em dia/);
    assert.match(await read(), /Consulta de exemplo/);
    result("Início restrito, fila vazia confirmada, dados recentes");
    await click('nav a[href="#conexoes"]');
    await heading("Lívia disponível");
    const money = await read(".amount");
    assert.match(money, /R\$ 20,00 de limite/);
    assert.match(money, /R\$ 16,00 em reservas/);
    assert.match(money, /80%/);
    assert.match(money, /gasto final/);
    assert.match(await read(), /12\/2026/);
    result("Conexões distingue limite, reserva, gasto, período e alerta");
    await shot("restrito");
    await guard();
    assert.match(await read("dialog"), /toda a empresa/);
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("dialog[open]").count(), 0);
    assert.equal(report.commands.length, 0);
    result("Escape cancela pausa, nenhum comando");
    await guard();
    state.real.revision++;
    state.real.paused = true;
    state.real.active = false;
    revision++;
    await heading("Lívia pausada");
    await click("#proceed");
    await page
      .locator(".alert")
      .filter({ hasText: "O estado mudou" })
      .waitFor();
    assert.equal(report.commands.length, 0);
    result(
      "Mudança concorrente durante a revisão cancela a ação antiga sem inverter comando",
    );
    await click("[data-action=dismiss]");
    await guard();
    assert.match(await read("dialog"), /novas mensagens/);
    await click("dialog .decision [data-action=close]");
    assert.equal(report.commands.length, 0);
    result("Cancelar retomada não faz pedido");
    await guard();
    await click("#proceed");
    await heading("Lívia disponível");
    await guard();
    await shot("pausa");
    await click("#proceed");
    await heading("Lívia pausada");
    await guard();
    await click("#proceed");
    await heading("Lívia disponível");
    assert.deepEqual(report.commands, [
      { route: "/api/real/resume", body: { revision: 11 } },
      { route: "/api/real/pause", body: { revision: 12 } },
      { route: "/api/real/resume", body: { revision: 13 } },
    ]);
    result("Pausa e retomada confirmadas uma vez, só com revisão esperada");
    state.real.locked = true;
    await refresh("Envio bloqueado");
    assert.equal(await page.locator("[data-action=real]").count(), 0);
    result("Bloqueio de ativação sem comando");
    state.real.locked = false;
    state.real.uncertain = 1;
    state.real.participant.unresolved_delivery = true;
    await refresh("Entrega incerta");
    assert.match(
      await read(),
      /Confira a conversa no WhatsApp antes de responder novamente/,
    );
    await shot("incerta");
    result("Entrega incerta exige conferir o WhatsApp, sem reenvio");
    state.real.uncertain = 0;
    state.real.participant.unresolved_delivery = false;
    state.real.monthly.available = false;
    await refresh("Orçamento indisponível");
    state.real.monthly.reserved = 20;
    state.real.monthly.alert = 100;
    await refresh("Limite mensal atingido");
    assert.match(await read(), /Orçamento bloqueado/);
    result("Sem saldo e indisponibilidade de orçamento são distintos");
    state.real.monthly = {
      period: "2026-12",
      reserved: 3.14,
      limit: 20,
      available: true,
      alert: 0,
    };
    blocked = true;
    await refresh("Atendimento limitado");
    blocked = false;
    forceError = true;
    await refresh("Atendimento não confirmado");
    forceError = false;
    await refresh("Lívia disponível");
    result("Dependência indisponível, leitura falha e retomada");
    state.real.participant.paused = true;
    state.real.participant.handoff_active = true;
    state.real.pending = 1;
    extra = true;
    await refresh("Com a equipe");
    await click('nav a[href="#inicio"]');
    await heading("Com a equipe");
    await page.getByText("Consulta atualizada").waitFor();
    assert.equal(
      await page.locator(".first-task").getAttribute("href"),
      "/inbox.html#mais-antiga",
    );
    result(
      "Pausa individual, abertura da fila mais antiga e troca de recência ao voltar",
    );
    state.writable = false;
    revision++;
    await page.goto(origin + "/#conexoes");
    await page.reload();
    await heading("Com a equipe");
    assert.equal(await page.locator('[data-action="real"]').count(), 0);
    assert.match(await read(), /somente para leitura/i);
    result("Leitor não controla empresa ou orçamento");
    await page.setViewportSize({ width: 320, height: 700 });
    await heading("Com a equipe");
    result("Conexões de leitura sem transbordamento a 320 px");
    assert.equal(report.commands.length, 3);
    assert.deepEqual(report.errors, []);
    assert.deepEqual(report.rejected, []);
    assert.equal(page.context().pages().length, 1);
    report.ok = true;
  } catch (e) {
    report.ok = false;
    report.failure = e.message;
    console.error(e.message, await read().catch(() => ""));
    process.exitCode = 1;
  } finally {
    fs.writeFileSync(
      output("guarded-controls.json"),
      JSON.stringify(report, null, 2) + "\n",
    );
    await browser.close();
  }
})();
