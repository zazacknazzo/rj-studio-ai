// Run once against a fresh disposable acceptance fixture, separately from product.cjs.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const root = "http://127.0.0.1:59654";
const password = require("node:fs")
  .readFileSync(".local/acceptance/testonly", "utf8")
  .trim();
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM,
  });
  try {
    const ctx = await browser.newContext(),
      waiting = [],
      results = [];
    await ctx.route("**/*", async (r) => {
      const u = new URL(r.request().url());
      if (u.origin !== root || u.pathname.startsWith("/api/real/"))
        return r.abort();
      if (u.pathname === "/api/inbox/control") {
        waiting.push(r);
        if (waiting.length === 2)
          await Promise.all(
            waiting.map(async (route) => {
              const response = await route.fetch();
              results.push(response.status());
              await route.fulfill({ response });
            }),
          );
        return;
      }
      return r.continue();
    });
    const tabs = [];
    for (const login of ["operator", "bia"]) {
      const p = await ctx.newPage();
      tabs.push(p);
      p.setDefaultTimeout(9000);
      await p.goto(root);
      await p.fill("#email", login + "@aurora.test");
      await p.fill("#password", password);
      await p.click("#auth .primary");
      await p.click(".first-task");
      await p.waitForSelector('#act:enabled:has-text("Assumir")');
    }
    assert.equal(
      await tabs[0].innerText("#name"),
      await tabs[1].innerText("#name"),
    );
    await Promise.all(tabs.map((p) => p.click("#act")));
    for (let i = 0; i < 80 && results.length < 2; i++)
      await tabs[0].waitForTimeout(100);
    console.log(results);
    assert.deepEqual(results.sort(), [200, 409]);
  } finally {
    await browser.close();
  }
})();
