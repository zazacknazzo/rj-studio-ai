// Withdraw the reviewed record between editing and clicking. No transport.
const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    for (const width of [1366, 390, 320]) {
      const page = await browser.newPage({
        viewport: { width, height: width === 1366 ? 800 : 780 },
      });
      page.on("pageerror", (e) => {
        throw e;
      });
      await page.goto("http://127.0.0.1:59633/");
      if (width < 850) await page.click('.row:has-text("0101")');
      await page.click("#edit");
      await page.press("#draft", "End");
      await page.keyboard.type(" Hoje?");
      await page.route("**/api/inbox", async (route) => {
        const form = route.request().postDataJSON();
        const response = await route.fetch({
          postData: { ...form, cursor: null },
        });
        const json = await response.json();
        if (json.chat) json.suggestion = null;
        await route.fulfill({ response, json });
      });
      await page.click("#send");
      await page.waitForSelector('#check:has-text("desatualizada")');
      assert(await page.isDisabled("#send"));
      assert.equal(
        await page.locator('.bubble:has-text("Você · simulação")').count(),
        0,
      );
      await page.waitForSelector("#notice:empty", { state: "attached" });
      await page.screenshot({ path: width + "-bloqueio.png" });
      await page.focus("#draft");
      await page.keyboard.press("ControlOrMeta+a");
      await page.keyboard.press("Backspace");
      await page.keyboard.press("ControlOrMeta+z");
      assert(await page.isDisabled("#send"));
      await page.click("#dismiss");
      await page.keyboard.press("ControlOrMeta+z");
      assert.equal(await page.inputValue("#draft"), "");
      await page.fill("#draft", "Resposta própria.");
      await page.waitForSelector("#send:enabled");
      await page.unrouteAll({ behavior: "wait" });
      await page.close();
      console.log(width, "bloqueio, desfazer, descarte e resposta própria OK");
    }
  } finally {
    await browser.close();
  }
})();
