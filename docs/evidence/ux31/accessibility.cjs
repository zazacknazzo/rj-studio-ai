// Run against a clean, synthetic reception only. Do not disable the page CSP.
const { chromium } = require("playwright");
const axe = require("axe-core");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    for (const width of [1366, 390, 320]) {
      const page = await browser.newPage({ viewport: { width, height: 780 } });
      const check = async (state) => {
        const issues = await page.evaluate(async () =>
          (await axe.run()).violations.map((v) => [
            v.id,
            v.nodes.map((n) => n.target),
          ]),
        );
        assert.deepEqual(issues, [], JSON.stringify({ width, state, issues }));
        console.log(width, state, "axe", axe.version, "OK");
      };
      await page.goto("http://127.0.0.1:59633/");
      await page.waitForSelector(".row");
      await page.evaluate(axe.source);
      await check("lista");
      await page.locator(".row").first().press("Enter");
      await page.waitForSelector(".bubble");
      assert(
        await page
          .locator("#lookup")
          .evaluate((el) => el === document.activeElement),
      );
      await check("histórico");
      if (width === 1366) {
        const reads = [];
        page.on("request", (r) => {
          if (r.url().endsWith("/api/inbox")) reads.push(r.postDataJSON());
        });
        await page.waitForFunction(
          () => document.querySelector("#act").textContent === "Resolver",
        );
        await page.waitForTimeout(13500);
        assert(
          reads.length >= 2 && reads.every((q) => q.cursor && !q.conversation),
        );
        console.log("Ciclos sem mudança, somente lista", reads.length);
      }
      if (await page.isVisible("#close")) await page.press("#close", "Enter");
      await page.press("#details", "Enter");
      assert(
        await page
          .locator("#close")
          .evaluate((el) => el === document.activeElement),
      );
      await check("detalhes");
      await page.keyboard.press("Escape");
      assert(
        await page
          .locator("#details")
          .evaluate((el) => el === document.activeElement),
      );
      if (width < 850) await page.press("#back", "Enter");
      await page.press("#queue", "Enter");
      await page.waitForSelector("section.queue .row");
      await check("fila");
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.evaluate(() => {
        window.dispatchEvent(new PageTransitionEvent("pagehide"));
        document.dispatchEvent(new Event("visibilitychange"));
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
        window.dispatchEvent(new HashChangeEvent("hashchange"));
      });
      assert.equal(await page.locator("main").count(), 0);
      assert.deepEqual(errors, []);
      await page.close();
    }
  } finally {
    await browser.close();
  }
})();
