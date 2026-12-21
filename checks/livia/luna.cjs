// Disposable operator and intercepted transport from tests/test_pg_pilot.py.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const root = "http://127.0.0.1:59679";
(async () => {
  const { password, expected } = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
  try {
    const p = await browser.newPage();
    p.setDefaultTimeout(12000);
    await p.route("**/*", r => new URL(r.request().url()).origin === root ? r.continue() : r.abort());
    await p.goto(root);
    await p.fill("#email", "ana@aurora.test");
    await p.fill("#password", password);
    await p.click("#auth .primary");
    await p.locator("a[data-open]").first().click();
    await p.waitForSelector(".hintbar:not([hidden])");
    assert.equal(await p.getAttribute("#draft", "placeholder"), expected);
    await p.click("#send");
    assert.equal(await p.textContent(".reply-preview"), expected);
    const receipt = p.waitForResponse(r => r.url().endsWith("/inbox/reply"));
    await p.click("dialog .primary");
    assert.equal((await receipt).status(), 200);
    console.log("DOM, revisão e envio idênticos", JSON.stringify(expected));
  } finally {
    await browser.close();
  }
})();
