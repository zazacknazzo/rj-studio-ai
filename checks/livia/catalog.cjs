// Offline browser probe. Real pilot modules, synthetic account and simulated API.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { existsSync } = require("node:fs");
const root = "http://127.0.0.1:4185";
async function exercise(browser, width) {
  const page = await browser.newPage({
    viewport: { width, height: 840 },
    locale: "pt-BR",
    hasTouch: width < 760,
  });
  const errors = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  page.setDefaultTimeout(6000);
  const draft = {
    personality: {
      strategy: "",
      expressions: "",
      tone: "adaptavel",
      length: "adaptavel",
      emojis: "poucos",
      examples: [],
    },
    items: [
      {
        category: "price",
        topic: "Teste anterior",
        statement: "Preço a revisar",
      },
    ],
    services: null,
  };
  const state = {
    revision: 1,
    active: 1,
    draft,
    versions: [{ version: 1, document: draft }],
  };
  await page.addInitScript(() =>
    sessionStorage.setItem("livia.pilot", "offline"),
  );
  await page.route("**/*", (route) => {
    const req = route.request();
    const { origin, pathname } = new URL(req.url());
    if (origin !== root) return route.abort();
    if (pathname === "/api/me")
      return route.fulfill({ json: { role: "operator" } });
    if (pathname === "/api/state")
      return route.fulfill({
        json: {
          observedAt: Date.now(),
          company: "Exemplo",
          counts: { pending: 0 },
          chats: [],
          writable: true,
          configRevision: state.revision,
        },
      });
    if (pathname === "/api/config") {
      if (req.method() === "POST") {
        const body = req.postDataJSON();
        assert.equal(body.revision, state.revision++);
        state.draft = body.document;
        if (body.action === "publish")
          state.versions.push({
            version: ++state.active,
            document: body.document,
          });
      }
      return route.fulfill({ json: state });
    }
    const path =
      pathname === "/s1/style.css"
        ? "preview/livia/style.css"
        : pathname === "/"
          ? "preview/pilot/index.html"
          : /^\/[a-z.-]+$/.test(pathname)
            ? "preview/pilot" + pathname
            : "";
    if (!path || !existsSync(path)) return route.abort();
    return route.fulfill({ path });
  });
  const click = (s) => page.locator(s).first().click();
  const more = async (action) => {
    await click(".service-more summary");
    await click(`[data-catalog=${action}]`);
  };
  const fit = async (key) => {
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth),
      width,
    );
    assert.equal(
      await page.evaluate(() =>
        [...document.querySelectorAll("dialog[open]")].every(
          (d) => d.scrollWidth === d.clientWidth,
        ),
      ),
      true,
    );
    if (process.argv[2])
      await page.screenshot({
        path: process.argv[2] + "/" + width + "-" + key + ".png",
      });
  };
  const nav = async (name) => {
    if (width < 760) await click('nav a[href="#mais"]');
    await click((width < 760 ? "main " : "nav ") + `a[href="#${name}"]`);
  };
  try {
    await page.goto(root + "/#servicos");
    await click("[data-catalog=review]");
    assert.equal(await page.inputValue("[name=name]"), "Teste anterior");
    assert.equal(await page.inputValue("[name=kind]"), "");
    await page.keyboard.press("Escape");
    await click("[data-catalog=new]");
    await page.fill("[name=name]", "Corte");
    await page.fill("[name=category]", "Cabelos");
    await page.selectOption("[name=availability]", "unavailable");
    assert.match(await page.innerText("#offer-help"), /indisponível/);
    await page.selectOption("[name=availability]", "consult");
    assert.match(await page.innerText("#offer-help"), /consultar a equipe/);
    await page.selectOption("[name=availability]", "available");
    assert.match(await page.innerText("#offer-help"), /conferir a profissional e a vaga/);
    await page.selectOption("[name=kind]", "variant");
    await page.fill("[name=variant]", "Curto");
    await page.fill("[name=amount]", "101,09");
    await click("#add-variant");
    await page.locator("[name=variant]").last().fill("Longo");
    await page.locator("[name=amount]").last().fill("220");
    await fit("form");
    await click("#service-form .primary");
    await fit("list");
    await more("duplicate");
    assert.match(await page.innerText("#offer-help"), /fora de novos agendamentos/);
    await page.fill("[name=name]", "Escova");
    await page.selectOption("[name=kind]", "minimum");
    await page.fill("[name=cents]", "65,10");
    await click("#service-form .primary");
    await more("active");
    await more("inactive");
    await more("archived");
    await page.selectOption("#service-status", "archived");
    assert.equal(await page.locator("#service-list article").count(), 1);
    await page.selectOption("#service-status", "draft");
    await page.fill("#search", "corte");
    assert.equal(await page.locator("#service-list article").count(), 1);
    await click("[data-catalog=edit]");
    await page.fill("[name=name]", "Corte simples");
    await click("#service-form .primary");
    await click("[data-action=save]");
    await page.waitForSelector(".studio:not([inert])");
    assert.equal(state.draft.services[0].price.cents, 6510);
    const id = state.draft.services[1].id;
    assert.equal(state.draft.services[1].price.variants[0].cents, 10109);
    await nav("personalidade");
    await click("#add-example");
    await page.fill("#customerExample", "Oi!");
    await page.fill("#response", "Olá!");
    await click("#add-turn");
    await page.fill("#customer1", "Tudo bem?");
    await page.fill("#response1", "Tudo bem e você?");
    await click("#example .primary");
    await click("[data-action=publish]");
    assert.match(await page.innerText(".changes"), /Tudo bem e você/);
    assert.match(await page.innerText(".changes"), /conferir a profissional e a vaga/);
    await fit("publish");
    await click("#apply");
    await page.waitForSelector(".publish-bar", { state: "hidden" });
    assert.equal(state.active, 2);
    assert.equal(
      state.draft.personality.examples[0].continuation[0].customer,
      "Tudo bem?",
    );
    assert.equal(state.draft.services[1].id, id);
    await nav("servicos");
    await page.waitForSelector("[data-catalog=reset]");
    assert.equal(await page.inputValue("#search"), "corte");
    assert.equal(await page.inputValue("#service-status"), "draft");
    await click("[data-catalog=reset]");
    await page.waitForSelector("#service-list article");
    await fit("published");
    assert.deepEqual(errors, []);
    console.log("Catálogo, variações, diálogo e publicação", width);
  } finally {
    await page.close();
  }
}
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    for (const width of [1440, 390, 320]) await exercise(browser, width);
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
