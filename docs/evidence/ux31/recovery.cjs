// Disposable lab, two tabs in the same browser context, distinct sessions.
const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
const url = "http://127.0.0.1:59633/";
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    const ctx = await browser.newContext({
      viewport: { width: 1366, height: 800 },
    });
    const a = await ctx.newPage(),
      b = await ctx.newPage();
    for (const p of [a, b]) {
      p.on("pageerror", (e) => {
        throw e;
      });
      await p.goto(url + (p === a ? "" : "#bia"));
      await p.waitForSelector(".bubble");
      await p.click('.row:has-text("0107")');
      await p.waitForSelector('#act:enabled:has-text("Assumir")');
    }
    await b.fill("#draft", "Texto da Bia");
    await a.fill("#draft", "Texto da Ana");
    let commands = 0,
      receipts = 0;
    await a.route("**/api/inbox/control", async (route) => {
      commands++;
      const result = await route.fetch();
      assert.equal(result.status(), 200);
      await route.abort("failed");
    });
    await a.route("**/api/inbox/receipt", async (route) => {
      receipts++;
      return route.continue();
    });
    await a.locator("#act").evaluate((node) => {
      node.click();
      node.click();
    });
    await a.waitForSelector('#act:enabled:has-text("Resolver")');
    assert.equal(commands, 1);
    assert.equal(receipts, 1);
    await b.waitForSelector('#state:has-text("Com Ana")');
    assert((await b.isHidden("#act")) && (await b.isHidden("#send")));
    assert.equal(await b.inputValue("#draft"), "Texto da Bia");
    assert.equal(await a.inputValue("#draft"), "Texto da Ana");
    await a.evaluate(() =>
      sessionStorage.setItem("livia.pilot", "X".repeat(43)),
    );
    await a.reload();
    await a.waitForURL(url + "#expired");
    await a.waitForSelector('p:has-text("Sessão encerrada")');
    assert.equal(
      await a.evaluate(() => sessionStorage.getItem("livia.drafts")),
      null,
    );
    await a.goto(url + "#bia");
    await a.waitForSelector(".bubble");
    await a.click('.row:has-text("0107")');
    await a.waitForSelector('#state:has-text("Com Ana")');
    assert.equal(await a.inputValue("#draft"), "");
    console.log(
      "OK · 2 abas, 2 operadoras, 1 comando, 1 recibo após perda, rascunhos e troca de sessão",
    );
  } finally {
    await browser.close();
  }
})();
