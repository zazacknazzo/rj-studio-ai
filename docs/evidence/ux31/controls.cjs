// Use a disposable copy of the CP3 laboratory.
const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
const url = "http://127.0.0.1:59633/";
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 800 },
    });
    page.on("pageerror", (e) => {
      throw e;
    });
    page.on("response", (r) => {
      if (r.status() >= 400) console.log(r.url(), r.status());
    });
    await page.goto(url);
    await page.waitForSelector(".hintbar");
    await page.fill("#search", "0102");
    await page.waitForFunction(
      () => document.querySelectorAll(".row").length === 2,
    );
    const names = await page.locator(".row b").allTextContents();
    assert.notEqual(names[0], names[1]);
    await page.locator(".row").first().click();
    const wait = (label) =>
      page.waitForSelector('#act:enabled:has-text("' + label + '")');
    await wait("Assumir");
    assert.match(await page.innerText("#state"), /Aguardando/);
    await page.fill("#draft", "Minha resposta");
    await page.click("#act");
    await wait("Resolver");
    assert.match(await page.innerText("#state"), /Com você/);
    await page.click("#act");
    await wait("Devolver");
    assert.equal(await page.innerText("#count"), "5");
    assert.match(await page.innerText("#state"), /pausada/);
    await page.click("#act");
    await page.click("dialog button:first-child");
    await wait("Devolver");
    await page.click("#act");
    await page.click("dialog .primary");
    await wait("Assumir");
    assert.match(await page.innerText("#state"), /Com a Lívia/);
    assert.equal(await page.inputValue("#draft"), "Minha resposta");
    assert.equal(await page.locator(".row").count(), 2);
    console.log(
      "OK · contatos distintos, assumir, resolver, cancelar, devolver, rascunho",
    );
  } finally {
    await browser.close();
  }
})();
