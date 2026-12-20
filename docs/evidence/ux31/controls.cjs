// Use a disposable copy of the CP3 laboratory.
const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
const url = "http://127.0.0.1:59633/";
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    for (const [width, number, total] of [
      [1366, "0102", 5],
      [390, "0106", 4],
      [320, "0108", 3],
    ]) {
      const page = await browser.newPage({
        viewport: { width, height: width === 1366 ? 800 : 780 },
      });
      page.on("pageerror", (e) => {
        throw e;
      });
      page.on("response", (r) => {
        if (r.status() >= 400) console.log(r.url(), r.status());
      });
      await page.goto(url);
      if (width === 1366) {
        await page.waitForSelector(".hintbar");
        await page.fill("#search", "0102");
        await page.waitForFunction(
          () => document.querySelectorAll(".row").length === 2,
        );
        const names = await page.locator(".row b").allTextContents();
        assert.notEqual(names[0], names[1]);
      } else await page.fill("#search", number);
      await page
        .locator('.row:has-text("' + number + '")')
        .first()
        .click();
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
      assert.equal(await page.innerText("#count"), String(total));
      assert.match(await page.innerText("#state"), /pausada/);
      await page.click("#act");
      await page.click("dialog button:first-child");
      await wait("Devolver");
      await page.click("#act");
      await page.waitForSelector("#notice:empty", { state: "attached" });
      assert(
        await page.evaluate(() =>
          ["dialog", "header", "footer", "#controls", "body"].every((sel) => {
            const node = document.querySelector(sel);
            return node.scrollWidth <= node.clientWidth + 1;
          }),
        ),
      );
      await page.screenshot({ path: width + "-devolver.png" });
      await page.click("dialog .primary");
      await wait("Assumir");
      assert.match(await page.innerText("#state"), /Com a Lívia/);
      assert.equal(await page.inputValue("#draft"), "Minha resposta");
      if (width === 1366) assert.equal(await page.locator(".row").count(), 2);
      await page.close();
      console.log(width, "OK");
    }
    console.log(
      "OK · contatos distintos, assumir, resolver, cancelar, devolver, rascunho",
    );
  } finally {
    await browser.close();
  }
})();
