import axe from "axe-core";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright";

const folder = process.argv[2] || "../../work/screens";
await mkdir(folder, { recursive: true });
const browser = await chromium.launch({
  channel: "chrome",
  args: ["--disable-background-networking"],
});
console.log(await browser.version());
try {
  for (const width of [1366, 390, 320]) {
    const page = await browser.newPage({
      isMobile: width < 760,
      hasTouch: width < 760,
      viewport: { width, height: width === 320 ? 640 : 900 },
    });
    page.setDefaultTimeout(10000);
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("**/*", (route) => {
      if (new URL(route.request().url()).origin === "http://127.0.0.1:4182")
        return route.continue();
      errors.push("Requisição externa");
      return route.abort();
    });
    const click = (name) => page.getByRole("button", { name, exact: true }).click();
    const goto = async (hash) => {
      await page.goto("http://127.0.0.1:4182/#" + hash);
      await page.waitForFunction(() => document.querySelector("h1") !== null);
    };
    const capture = async (name) => {
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, name);
      if (width !== 320) {
        if (!(await page.evaluate(() => Boolean(window.axe)))) await page.evaluate(axe.source);
        const violations = await page.evaluate(async () => {
          const result = await window.axe.run({
            runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] },
          });
          return result.violations.map((v) => [v.id, v.nodes[0].target, v.nodes[0].failureSummary]);
        });
        if (violations.length) errors.push({ name, violations });
      }
      await page.screenshot({
        path: folder + "/" + width + "-" + name + ".png",
        fullPage: width > 760,
      });
    };
    const mode = async (name) => {
      await page.locator(".demo").click();
      await click(name);
    };
    await goto("inicio");
    await capture("inicio");
    await page.locator("nav .pendencias").click();
    await page.getByRole("heading", { name: "Pendências" }).waitFor();
    await capture("pendencias");
    const ana = page.locator(".row").first();
    await ana.focus();
    await page.keyboard.press("Enter");
    await page.locator(".history").waitFor();
    const history = await page.locator(".history").innerText();
    await capture("conversa");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    assert.equal(
      await page.evaluate(() => document.activeElement.textContent.trim()),
      "Assumir conversa",
    );
    await page.keyboard.press("Enter");
    await capture("assumida");
    await page.keyboard.press("Space");
    await capture("resolvida");
    assert.match(await page.locator(".person").innerText(), /IA pausada/);
    assert.equal(await page.locator("nav .count").textContent(), "2");
    await click("Devolver à Lívia");
    await page.keyboard.press("Escape");
    assert.match(await page.locator(".person").innerText(), /IA pausada/);
    await click("Devolver à Lívia");
    await click("Confirmar devolução");
    assert.equal(await page.locator(".history").innerText(), history);
    assert.match(await page.locator(".person").innerText(), /IA ativa/);
    await capture("devolvida");
    await page.locator("nav .inicio").click();
    await page.locator(".status").waitFor();
    assert.deepEqual(await page.locator("dd").allTextContents(), ["3", "2"]);
    for (const key of ["conversas", "conhecimento", "personalidade", "conexoes"]) {
      if (width < 760 && key !== "conversas") await page.locator("nav .mais").click();
      await page.locator(`a[href="#${key}"]:visible`).first().click();
      await page
        .locator(key === "conversas" ? ".row" : ".review")
        .first()
        .waitFor();
      await capture(key);
    }
    await goto("conversas/ana");
    await page.locator(".control").waitFor();
    await mode("Sem conexão");
    assert.ok(await page.locator(".control button").isDisabled());
    await capture("offline");
    await click("Reconectar");
    await mode("Erro de leitura");
    await capture("erro");
    await click("Tentar novamente");
    await mode("Carregamento");
    await capture("carregando");
    await click("Concluir simulação");
    await mode("Sem conversas");
    await page.getByRole("heading", { name: "Sem conversas" }).waitFor();
    await capture("vazio");
    if (errors.length) console.error(JSON.stringify(errors));
    assert.deepEqual(errors, []);
    console.log(width, "OK");
    await page.close();
  }
} finally {
  await browser.close();
}
